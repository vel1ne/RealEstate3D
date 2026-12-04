"""Link Saratov offers to existing OSM building outlines."""

from collections import Counter, defaultdict
import csv
from dataclasses import dataclass
import json
import re
from pathlib import Path
import sqlite3

from shapely.geometry import Point
from shapely.strtree import STRtree

from address_keys import city_key, clean, house_key, normalized_street, street_key
from data_paths import OSM_BUILDINGS, PROCESSED
from link_buildings import MAX_OFFSET_M, METRES_X, METRES_Y, outline


@dataclass(frozen=True)
class Evidence:
    status: str
    reason: str
    candidates: tuple = ()
    osm_id: int | None = None
    distance_m: float | None = None


def canonical_street(street):
    kind, name = normalized_street(street)
    # Street names can be written with or without two dotted given-name initials.
    name = re.sub(r"^[а-я] [а-я] (?=[а-я]{3})", "", name)
    return kind, name


def listing_address_key(address):
    # Map exports put district names between the city and the street.
    address = re.sub(
        r",\s*(?:район\s+[^,]+|[^,]+\s+район|микрорайон\s+[^,]+)(?=,)",
        "", clean(address),
    )
    key = city_key(address)
    return (canonical_street(key[0]), key[1]) if key else None


def load_buildings(registry):
    with sqlite3.connect(registry.as_uri() + "?mode=ro", uri=True) as db:
        addresses = {
            row[0]: [listing_address_key(address) for address in row[1:] if address]
            for row in db.execute("SELECT osm_id, address, osm_address, osm_point_address FROM buildings")
        }
    by_address = defaultdict(set)
    ids, polygons = [], []
    with OSM_BUILDINGS.open(encoding="utf-8") as stream:
        snapshot = json.load(stream)
    for osm_id, _, _, _, _, street, house, _, _, flat in snapshot["rows"]:
        if len(flat) < 8:
            continue
        polygon = outline(flat)
        if not polygon.is_valid or polygon.is_empty:
            continue
        index = len(ids)
        ids.append(osm_id)
        polygons.append(polygon)
        if osm_id not in addresses:
            continue
        # Prefer the directly tagged OSM address over alternative registry spellings.
        street_tag, house_tag = street_key(street), house_key(house)
        keys = [(canonical_street(street_tag), house_tag)] if street_tag and house_tag else addresses[osm_id]
        for key in filter(None, keys):
            by_address[key].add(index)
            (_, name), number = key
            by_address[((None, name), number)].add(index)
    return addresses, by_address, ids, STRtree(polygons)


def assess(key, lat, lon, by_address, ids, tree):
    addressed = by_address.get(key, set())
    if lat is None or lon is None:
        candidates = tuple(sorted(ids[i] for i in addressed))
        if len(candidates) == 1 and key[0][0]:
            return Evidence("linked", "unique_address_without_coordinates", candidates, candidates[0])
        return Evidence("review", "ambiguous_address" if candidates else "no_address_match", candidates)

    point = Point(lon * METRES_X, lat * METRES_Y)
    hits = set(map(int, tree.query(point, predicate="intersects")))
    candidates = tuple(sorted(ids[i] for i in addressed | hits))
    if hits:
        if len(hits) == 1 and hits <= addressed:
            return Evidence("linked", "point_and_address", candidates, ids[next(iter(hits))], 0.0)
        return Evidence("review", "overlapping_outlines" if len(hits) > 1 else "point_address_unconfirmed", candidates)

    near = [(i, tree.geometries[i].distance(point)) for i in addressed]
    near = [(i, distance) for i, distance in near if distance <= MAX_OFFSET_M]
    if len(near) == 1:
        i, distance = near[0]
        return Evidence("linked", "near_exact_address", candidates, ids[i], round(distance, 2))
    reason = "several_near_address_matches" if near else "point_too_far" if addressed else "no_address_match"
    return Evidence("review", reason, candidates)


def resolve(rows, by_address, ids, tree):
    offers = [row for row in rows if row["deal"] in {"rent", "sale"}]
    local = [row for row in offers if row["address_scope"] == "saratov"]
    if not local:
        return Evidence("excluded", "no_saratov_address" if offers else "not_offer")
    if any(row["category"] == "land" for row in local):
        return Evidence("excluded", "land_listing")
    if any(row["address_scope"] == "other_or_unclear" for row in offers):
        return Evidence("review", "conflicting_address_scope")

    inputs = {(listing_address_key(row["address"]), row["lat"], row["lon"]) for row in local}
    keys = {key for key, _, _ in inputs if key}
    has_coordinates = any(lat is not None for _, lat, _ in inputs)
    # A missing point on one capture cannot override evidence from a capture with a point.
    evidence = [
        assess(key, lat, lon, by_address, ids, tree)
        for key, lat, lon in inputs if lat is not None or not has_coordinates
    ]
    linked = {item.osm_id for item in evidence if item.osm_id is not None}
    candidates = tuple(sorted({candidate for item in evidence for candidate in item.candidates}))
    if len(linked) > 1 or len({(key[0][1], key[1]) for key in keys}) > 1:
        return Evidence("review", "conflicting_observations", candidates)
    if linked:
        osm_id = next(iter(linked))
        if any(osm_id not in {ids[i] for i in by_address.get(key, ())} for key in keys):
            return Evidence("review", "conflicting_observations", candidates)
        if all(item.status == "linked" for item in evidence):
            return min(evidence, key=lambda item: item.distance_m if item.distance_m is not None else float("inf"))
        return Evidence("review", "conflicting_observations", candidates)
    reasons = {item.reason for item in evidence}
    return Evidence("review", next(iter(reasons)) if len(reasons) == 1 else "multiple_review_reasons", candidates)


def link(database):
    city_ids, by_address, ids, tree = load_buildings(PROCESSED / "saratov_city_buildings.sqlite")
    review = []
    counts = Counter()
    with sqlite3.connect(database.as_uri() + "?mode=rw", uri=True) as db:
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys = ON")
        db.execute("BEGIN IMMEDIATE")
        db.execute("""
            CREATE TABLE IF NOT EXISTS listing_osm_matches (
                platform TEXT NOT NULL,
                external_id TEXT NOT NULL,
                status TEXT NOT NULL,
                reason TEXT NOT NULL,
                candidate_osm_ids TEXT NOT NULL,
                osm_id INTEGER,
                distance_m REAL,
                PRIMARY KEY (platform, external_id),
                FOREIGN KEY (platform, external_id) REFERENCES listings(platform, external_id)
            )
        """)
        observations = defaultdict(list)
        for row in db.execute("""
            SELECT platform, external_id, address, address_scope, category, deal, lat, lon, observed_on
            FROM listing_observations
            ORDER BY observed_on DESC, source_file, source_sheet, source_row
        """):
            observations[row["platform"], row["external_id"]].append(row)
        listings = db.execute("""
            SELECT l.platform, l.external_id, l.osm_id, m.osm_id AS previous_auto
            FROM listings AS l
            LEFT JOIN listing_osm_matches AS m
              ON m.platform=l.platform AND m.external_id=l.external_id AND m.status='linked'
            ORDER BY l.platform, l.external_id
        """).fetchall()
        for platform, external_id, current, previous_auto in listings:
            rows = observations[platform, external_id]
            result = resolve(rows, by_address, ids, tree)
            if current is not None and current != previous_auto:
                result = Evidence("manual", "existing_link_preserved", result.candidates, current)
            if result.osm_id is not None and result.osm_id not in city_ids:
                raise ValueError(f"Unknown OSM ID: {result.osm_id}")
            encoded = json.dumps(result.candidates)
            db.execute("UPDATE listings SET osm_id=? WHERE platform=? AND external_id=?",
                       (result.osm_id, platform, external_id))
            db.execute("INSERT OR REPLACE INTO listing_osm_matches VALUES (?, ?, ?, ?, ?, ?, ?)",
                       (platform, external_id, result.status, result.reason, encoded, result.osm_id, result.distance_m))
            counts[(result.status, result.reason)] += 1
            if result.status == "review":
                row = next(r for r in rows if r["address_scope"] == "saratov")
                address = row["address"] or ""
                if address.startswith(("=", "+", "-", "@", "\t", "\n", "\r")):
                    address = "'" + address
                review.append((platform, external_id, row["category"], address, row["lat"], row["lon"],
                               result.reason, encoded))
        if db.execute("PRAGMA foreign_key_check").fetchone():
            raise ValueError("Invalid listing references")
    target = database.with_name("saratov_listing_osm_review.csv")
    temporary = target.with_suffix(".csv.tmp")
    with temporary.open("w", newline="", encoding="utf-8-sig") as file:
        writer = csv.writer(file, delimiter=";")
        writer.writerow(("platform", "external_id", "category", "address", "lat", "lon", "reason", "candidate_osm_ids"))
        writer.writerows(review)
    temporary.replace(target)
    for (status, reason), count in sorted(counts.items()):
        print(status, reason, count)


if __name__ == "__main__":
    link(PROCESSED / "saratov_listings.sqlite")

