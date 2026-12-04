"""Combine the Saratov GKO register and a dated NSPD check by cadastral number."""
import argparse
from collections import Counter, defaultdict
from datetime import date
import json
from pathlib import Path
import re
import sqlite3
from zipfile import ZipFile

from openpyxl import load_workbook
from openpyxl.reader.strings import read_string_table
from shapely.geometry import Point
from shapely.strtree import STRtree

from data_paths import GKO_BUILDINGS, OSM_BUILDINGS
from enrich_city_buildings import CITY_DATABASE, city_key, gko_category, normalized_street, numeric_area, year
from link_buildings import METRES_X, METRES_Y, house_key, outline, street_key


def cadastral_key(value):
    text = str(value or "").strip()
    if not re.fullmatch(r"\d+:\d+:\d+:\d+", text):
        raise ValueError(f"Некорректный кадастровый номер: {text!r}")
    return ":".join(str(int(part)) for part in text.split(":"))


def coordinates(value):
    if value:
        try:
            lat, lon = map(float, str(value).split(","))
        except ValueError:
            return None
        if -90 <= lat <= 90 and -180 <= lon <= 180:
            return lat, lon
    return None


def point_counts(path):
    """Count shared NSPD points in the entire regional workbook."""
    pattern = re.compile(rb'<c r="CT\d+"[^>]* t="s"[^>]*><v>(\d+)</v></c>')
    ids = Counter()
    with ZipFile(path) as archive:
        with archive.open("xl/sharedStrings.xml") as stream:
            strings = read_string_table(stream)
        with archive.open("xl/worksheets/sheet1.xml") as stream:
            tail = b""
            while chunk := stream.read(4 * 1024 * 1024):
                tail, _, rest = (tail + chunk).rpartition(b"</row>")
                ids.update(int(i) for i in pattern.findall(tail))
                tail = rest
    counts = Counter()
    for i, n in ids.items():
        if point := coordinates(strings[i]):
            counts[point] += n
    return counts


def read_city(path):
    book = load_workbook(path, read_only=True, data_only=True)
    try:
        rows = book["Все здания Саратова"].values
        columns = {value: i for i, value in enumerate(next(rows))}
        fields = {
            "number": "Кадастровый номер", "wall": "Материал наружных стен",
            "basement": "Количество подземных этажей", "point": "Координаты НСПД (широта, долгота)",
            "date": "Дата проверки НСПД, UTC", "status": "Результат проверки НСПД",
        }
        result = {}
        for row in rows:
            values = {key: row[columns[label]] for key, label in fields.items()}
            key = cadastral_key(values.pop("number"))
            if key in result:
                raise ValueError(f"Повтор кадастрового номера в городской книге: {key}")
            result[key] = values
        return result
    finally:
        book.close()


def osm_address(street, house):
    street, house = street_key(street), house_key(house)
    return (normalized_street(street), house) if street and street[1] and house else None


def choose_links(buildings, records, snapshot, counts, exclude):
    polys, ids, addresses = [], [], {}
    with OSM_BUILDINGS.open(encoding="utf-8") as stream:
        for osm_id, _, _, _, _, street, house, _, _, flat in json.load(stream)["rows"]:
            polygon = outline(flat)
            if polygon.is_empty or not polygon.is_valid:
                continue
            ids.append(osm_id)
            polys.append(polygon)
            if osm_id in buildings:
                addresses[osm_id] = {osm_address(street, house)}
                point_address = buildings[osm_id]["osm_point_address"]
                if point_address:
                    street, _, house = point_address.rpartition(" ")
                    addresses[osm_id].add(osm_address(street, house))
    tree = STRtree(polys)
    candidates = defaultdict(list)
    linked = {cadastral_key(b["cadastral_number"]) for b in buildings.values() if b["cadastral_number"]}
    for key, checked in snapshot.items():
        if key in linked or checked["status"] != "ТОЧКА НСПД; КОНТУР НЕ ПРОВЕРЕН":
            continue
        point = coordinates(checked["point"])
        if not point or counts[point] != 1:
            continue
        lat, lon = point
        hits = tree.query(Point(lon * METRES_X, lat * METRES_Y), predicate="covered_by")
        if len(hits) != 1:
            continue
        osm_id = ids[hits[0]]
        if osm_id in buildings and not buildings[osm_id]["cadastral_number"]:
            candidates[osm_id].append(key)
    matches = {}
    for osm_id, keys in candidates.items():
        if len(keys) != 1 or keys[0] in exclude:
            continue
        key = keys[0]
        address = city_key(records[key]["city_address"])
        if address and address in addresses[osm_id]:
            matches[osm_id] = key
    return matches


def valid_year(value):
    parsed = year(value)
    return parsed if parsed and 1700 <= parsed <= date.today().year else None


def merge(database, city, region, gko=GKO_BUILDINGS):
    merge_snapshot(database, read_city(city), point_counts(region), gko)


def merge_snapshot(database, snapshot, counts, gko=GKO_BUILDINGS):
    with gko.open(encoding="utf-8") as stream:
        rows = json.load(stream)
    records = {cadastral_key(r["cadastral_number"]): r for r in rows}
    snapshot = {cadastral_key(number): row for number, row in snapshot.items()}
    if len(records) != len(rows) or set(snapshot) != set(records):
        raise ValueError("Городская книга должна содержать тот же перечень кадастровых номеров, что и ГКО")
    city_counts = Counter(p for record in snapshot.values() if (p := coordinates(record["point"])))
    if city_counts - counts:
        raise ValueError("Городские точки не совпадают с областной выгрузкой НСПД")
    db = sqlite3.connect(database.resolve().as_uri() + "?mode=rw", uri=True)
    db.row_factory = sqlite3.Row
    try:
        with db:
            db.execute("BEGIN IMMEDIATE")
            buildings = {r["osm_id"]: r for r in db.execute("SELECT * FROM buildings")}
            latest = snapshot.copy()
            prior_points = {}
            if db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='cadastral_catalog'").fetchone():
                for old in db.execute("""SELECT cadastral_key, nspd_status, nspd_point, nspd_check_date,
                                        nspd_point_count FROM cadastral_catalog WHERE nspd_status IS NOT NULL"""):
                    key = old["cadastral_key"]
                    if key not in snapshot:
                        continue
                    new = snapshot[key]
                    if not new["status"] or str(new["date"] or "") < str(old["nspd_check_date"] or ""):
                        latest.pop(key, None)
                        snapshot[key] = dict(new, status=old["nspd_status"], point=old["nspd_point"],
                                             date=old["nspd_check_date"])
                        prior_points[key] = old["nspd_point_count"]
            excluded = {cadastral_key(r[0]) for r in db.execute(
                "SELECT cadastral_number FROM manual_review WHERE reason LIKE 'Спорное сопоставление%'"
            )}
            matches = choose_links(buildings, records, latest, counts, excluded)
            for osm_id, key in matches.items():
                r = records[key]
                kind, label = gko_category(r)
                db.execute("""UPDATE buildings SET cadastral_number=?, address=?, area_m2=?,
                    year_built=?, year_opened=?, floors=?, purpose=?, category_gko=COALESCE(category_gko,?),
                    type_detail=COALESCE(type_detail,?), gko_source_row=?, match_method=?
                    WHERE osm_id=? AND cadastral_number IS NULL""",
                    (r["cadastral_number"], r["city_address"], numeric_area(r["area_m2"]),
                     valid_year(r["year_built"]), valid_year(r["year_opened"]), r["floors"], r["purpose"],
                     kind, label, r["source_row"], "НСПД: точка и адрес совпадают с OSM", osm_id))
                db.execute("DELETE FROM manual_review WHERE cadastral_number=?", (r["cadastral_number"],))
            db.execute("DROP TABLE IF EXISTS cadastral_catalog")
            db.execute("""CREATE TABLE cadastral_catalog (
                cadastral_key TEXT PRIMARY KEY, cadastral_number TEXT NOT NULL, osm_id INTEGER UNIQUE,
                address TEXT, name TEXT, subgroup TEXT, purpose TEXT, area_m2 REAL,
                built TEXT, opened TEXT, floors TEXT, underground TEXT, wall_material TEXT,
                nspd_check_date TEXT, nspd_status TEXT, nspd_point TEXT, nspd_point_count INTEGER,
                review_reason TEXT)""")
            known = {cadastral_key(r["cadastral_number"]): r for r in db.execute(
                "SELECT * FROM buildings WHERE cadastral_number IS NOT NULL"
            )}
            review = {cadastral_key(r[0]): r[1] for r in db.execute("SELECT cadastral_number,reason FROM manual_review")}
            values = []
            for key, r in records.items():
                check, b = snapshot[key], known.get(key)
                values.append((key, r["cadastral_number"], b["osm_id"] if b else None, r["city_address"],
                               r["name"], r["subgroup"], r["purpose"], numeric_area(r["area_m2"]),
                               r["year_built"], r["year_opened"], r["floors"], check["basement"], check["wall"],
                               check["date"], check["status"], check["point"],
                               prior_points.get(key, counts.get(coordinates(check["point"]))),
                               review.get(key) if not b else None))
            for key in known.keys() - records.keys():
                b = known[key]
                values.append((key, b["cadastral_number"], b["osm_id"], b["address"] or b["osm_address"],
                               b["osm_name"], None, b["purpose"], b["area_m2"] or b["gis_area_m2"],
                               b["year_built"] or b["gis_year_built"] or b["osm_start_year"], b["year_opened"],
                               b["floors"] or b["osm_levels"], b["underground_floors"], b["wall_material"],
                               None, None, None, None, None))
            db.executemany("INSERT INTO cadastral_catalog VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", values)
        print(f"Записей в реестре: {len(values):,}. Новых привязок: {len(matches):,}. "
              f"Результатов НСПД: {sum(bool(r['status']) for r in snapshot.values()):,}.")
    finally:
        db.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("city", nargs="?", type=Path)
    parser.add_argument("region", nargs="?", type=Path)
    parser.add_argument("--snapshot-json", type=Path, help="Снимок НСПД с полями snapshot и point_counts")
    parser.add_argument("--database", type=Path, default=CITY_DATABASE)
    args = parser.parse_args()
    if args.snapshot_json:
        if args.city or args.region:
            parser.error("--snapshot-json передаётся отдельно от книг")
        with args.snapshot_json.open(encoding="utf-8") as stream:
            package = json.load(stream)
        counts = Counter()
        for value, n in package["point_counts"].items():
            if point := coordinates(value):
                counts[point] += n
        merge_snapshot(args.database, package["snapshot"], counts)
    elif args.city and args.region:
        merge(args.database, args.city, args.region)
    else:
        parser.error("Укажите обе книги или --snapshot-json")
