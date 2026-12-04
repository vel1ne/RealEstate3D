"""Build the Saratov integration package from local artifacts."""

from collections import Counter, defaultdict
from contextlib import closing
import csv
import hashlib
import json
from pathlib import Path
import shutil
import sqlite3
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile

from shapely import make_valid
from shapely.geometry import MultiPolygon, Polygon, mapping

from data_paths import DATA_ENGINEERING, OSM_BUILDINGS, PROCESSED

ML_OUT = DATA_ENGINEERING.parent / "ml" / "out"
TARGET = PROCESSED / "handoff" / "saratov_site_handoff.zip"
BUILDING_FIELDS = (
    "osm_id", "address", "osm_address", "osm_type", "cadastral_number", "year_built",
    "year_opened", "floors", "footprint_m2", "area_m2",
)


def write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False),
                    encoding="utf-8")


def read_csv(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def write_csv(path, rows):
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)


def backup_database(source, target):
    with closing(sqlite3.connect(source.resolve().as_uri() + "?mode=ro", uri=True)) as original:
        with closing(sqlite3.connect(target)) as backup:
            original.backup(backup)
            if backup.execute("PRAGMA quick_check").fetchone() != ("ok",):
                raise ValueError(f"Corrupt database: {source.name}")
            if backup.execute("PRAGMA foreign_key_check").fetchone():
                raise ValueError(f"Foreign key errors: {source.name}")


def listing_payload(db_path):
    with closing(sqlite3.connect(db_path)) as db:
        db.row_factory = sqlite3.Row
        query = DATA_ENGINEERING / "sql" / "05_listing_map_export.sql"
        offers = [dict(row) for row in db.execute(query.read_text(encoding="utf-8-sig"))]
    key = lambda row: (row["platform"], row["external_id"])
    scores = read_csv(ML_OUT / "commercial_rental_assessments.csv")
    by_key = {key(row): row for row in scores}
    if len(by_key) != len(scores) or set(by_key) != {key(row) for row in offers} or len(offers) != len(scores):
        raise ValueError("Offers and ML export differ. Rebuild the local map first.")

    cards = defaultdict(list)
    for offer in offers:
        score = by_key[key(offer)]
        for field in ("osm_id", "observed_on", "source_period", "deal"):
            if str(offer[field] or "") != score[field]:
                raise ValueError(f"Assessment snapshot differs for {key(offer)}: {field}")
        details = json.loads(score["details_json"])
        value = details.get("score")
        if score["score"] != (str(value) if value is not None else "") or (
                value is not None and (not 0 <= value <= 100 or offer["deal"] != "rent")):
            raise ValueError(f"Invalid assessment for {key(offer)}")
        public_fields = ("platform", "external_id", "deal", "listing_status", "area_m2", "price_total_rub",
                         "price_per_m2_rub", "price_period", "observed_on", "source_period")
        public = {field: offer[field] for field in public_fields}
        public["category"] = score["category"]
        if "expert_review" in details:
            details["expert_review"] = {"verdict": details["expert_review"]["verdict"]}
        public["assessment"] = {**details, "version": score["assessment_version"],
                                "score": value, "coverage": details.get("coverage")}
        cards[offer["osm_id"]].append(public)
    return offers, scores, cards


def polygon_parts(geometry):
    if geometry.geom_type == "Polygon":
        return [geometry]
    if geometry.geom_type in {"GeometryCollection", "MultiPolygon"}:
        return [part for child in geometry.geoms for part in polygon_parts(child)]
    return []


def building_payload(db_path, offered_ids):
    with closing(sqlite3.connect(db_path)) as db:
        db.row_factory = sqlite3.Row
        buildings = {r["osm_id"]: dict(r) for r in db.execute(f"SELECT {', '.join(BUILDING_FIELDS)} FROM buildings")}
    if not offered_ids <= buildings.keys():
        raise ValueError("Offers refer to missing building records")
    with OSM_BUILDINGS.open(encoding="utf-8") as stream:
        snapshot = json.load(stream)
    features, repaired = {}, 0
    for osm_id, _, _, _, _, _, _, _, _, flat in snapshot["rows"]:
        if osm_id not in buildings or len(flat) < 8:
            continue
        x = y = 0
        points = []
        for dx, dy in zip(flat[::2], flat[1::2]):
            x, y = x + dx, y + dy
            points.append((x / 1e6, y / 1e6))
        polygon = Polygon(points)
        if not polygon.is_valid:
            parts = polygon_parts(make_valid(polygon))
            if not parts:
                continue
            polygon = parts[0] if len(parts) == 1 else MultiPolygon(parts)
            repaired += 1
        if not polygon.is_empty and polygon.is_valid and polygon.area > 0:
            features[osm_id] = {"type": "Feature", "id": osm_id, "properties": {"osm_id": osm_id},
                                "geometry": mapping(polygon)}
    return buildings, features, repaired


def feature_collection(features):
    return {"type": "FeatureCollection", "features": list(features)}


def checksum(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def build():
    TARGET.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=TARGET.parent) as temp:
        stage = Path(temp)
        for directory in ("backend", "frontend"):
            (stage / directory).mkdir()
        for filename in ("saratov_city_buildings.sqlite", "saratov_listings.sqlite", "saratov_roads.sqlite"):
            backup_database(PROCESSED / filename, stage / "backend" / filename)
        offers, scores, cards = listing_payload(stage / "backend" / "saratov_listings.sqlite")
        buildings, features, repaired = building_payload(stage / "backend" / "saratov_city_buildings.sqlite", set(cards))
        write_csv(stage / "backend" / "listings.csv", offers)
        write_csv(stage / "backend" / "assessments.csv", scores)
        write_json(stage / "backend" / "city_buildings.geojson", feature_collection(features.values()))
        for name in ("roads.geojson", "point_constraints.geojson", "turn_restrictions.json"):
            shutil.copyfile(PROCESSED / name, stage / "backend" / name)
        write_json(stage / "frontend" / "building_cards.json", {
            str(osm_id): {"building": buildings[osm_id], "offers": items} for osm_id, items in cards.items()
        })
        write_json(stage / "frontend" / "listing_buildings.geojson", feature_collection(
            features[osm_id] for osm_id in cards if osm_id in features
        ))
        shutil.copyfile(DATA_ENGINEERING / "docs" / "09_site_handoff.md", stage / "README.md")
        scored = [row for row in scores if row["score"] != ""]
        manifest = {
            "schema_version": 1,
            "offer_rows": len(offers), "buildings_with_offers": len(cards), "scored_offers": len(scored),
            "buildings_with_score": len({row["osm_id"] for row in scored}),
            "scored_offers_by_category": dict(Counter(row["category"] for row in scored)),
            "registry_buildings": len(buildings), "city_geometries": len(features),
            "missing_city_geometries": len(buildings.keys() - features.keys()),
            "listing_buildings_without_geometry": sorted(cards.keys() - features.keys()),
            "geometries_repaired": repaired,
            "files": {p.relative_to(stage).as_posix(): {"bytes": p.stat().st_size, "sha256": checksum(p)}
                      for p in sorted(stage.rglob("*")) if p.is_file()},
        }
        write_json(stage / "manifest.json", manifest)
        temp_zip = stage / TARGET.name
        with ZipFile(temp_zip, "w", compression=ZIP_DEFLATED, compresslevel=5) as archive:
            for path in sorted(stage.rglob("*")):
                if path.is_file() and path != temp_zip:
                    archive.write(path, path.relative_to(stage).as_posix())
        with ZipFile(temp_zip) as archive:
            if archive.testzip() is not None:
                raise ValueError("ZIP verification failed")
        temp_zip.replace(TARGET)
    print(TARGET)
    print(json.dumps({k: v for k, v in manifest.items() if k != "files"}, ensure_ascii=False))


if __name__ == "__main__":
    build()
