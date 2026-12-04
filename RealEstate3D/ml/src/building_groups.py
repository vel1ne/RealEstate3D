"""Find nearby OSM sections that can display a neighbouring cadastral record."""
from collections import defaultdict
import csv
import json
import math
import re

import numpy as np
from shapely import affinity
from shapely.geometry import LineString, Polygon
from shapely.ops import split
from shapely.strtree import STRtree
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import GroupShuffleSplit

from osm_data import decode_poly
from paths import OSM_BUILDINGS
from address_keys import city_key, house_key, normalized_street, street_key
from data_paths import MANUAL

WEST, SOUTH = 46.0, 51.55
MX, MY = 111320 * math.cos(math.radians(SOUTH)), 110574
RESIDENTIAL = {"apartments", "residential", "dormitory"}
COMMERCIAL = {"retail", "commercial", "office", "supermarket", "restaurant", "cafe"}
POSSIBLE_PART = RESIDENTIAL | COMMERCIAL | {"yes"}
REVIEW_REASONS = {
    "address_conflict": "По адресу несколько кадастровых записей",
    "different_numbers": "У контуров разные кадастровые номера",
    "different_addresses": "Адреса контуров различаются",
    "missing_address": "У одной или обеих частей отсутствует полный адрес",
    "no_number": "У обеих частей отсутствует собственный кадастровый номер",
    "no_registry_match": "Адрес не подтверждён локальным кадастровым реестром",
    "weak_geometry": "Примыкание требует проверки",
    "consistent": "Один номер по совпадающему адресу",
    "probable_mixed": "Вероятная торговая пристройка жилого дома",
    "confirmed": "Связь подтверждена пользователем",
}


def project(flat):
    return Polygon([((lon - WEST) * MX, (lat - SOUTH) * MY) for lon, lat in decode_poly(flat)])


def shape_data(geometry):
    points = np.asarray(geometry.minimum_rotated_rectangle.exterior.coords)
    segments = np.diff(points, axis=0)
    lengths = np.linalg.norm(segments, axis=1)
    longest = segments[lengths.argmax()]
    width = lengths.min()
    angle = math.atan2(longest[1], longest[0]) % math.pi
    return width, angle


def features(a, b, sa, sb):
    boundary_a, boundary_b = a.boundary, b.boundary
    shared = boundary_a.intersection(boundary_b).length
    near = min(boundary_a.intersection(boundary_b.buffer(.45)).length,
               boundary_b.intersection(boundary_a.buffer(.45)).length)
    shortest = min(a.length, b.length)
    smaller = min(a.area, b.area)
    orientation = abs(sa[1] - sb[1])
    return [a.distance(b), shared, shared / shortest, near, near / shortest,
            a.intersection(b).area / smaller, smaller / max(a.area, b.area),
            min(sa[0], sb[0]) / max(sa[0], sb[0]), min(orientation, math.pi - orientation)]


def artificial_cut(geometry, angle, offset, bend):
    rotated = affinity.rotate(geometry, angle, origin="centroid", use_radians=True)
    x0, y0, x1, y1 = rotated.bounds
    x = x0 + (x1 - x0) * offset
    cut = LineString([(x, y0 - 2), (x, y0 + (y1 - y0) * .4),
                      (x + bend, y0 + (y1 - y0) * .6), (x + bend, y1 + 2)])
    parts = list(split(rotated, cut).geoms)
    if len(parts) != 2 or min(p.area for p in parts) < 70:
        return None
    return [affinity.rotate(p, -angle, origin=geometry.centroid, use_radians=True) for p in parts]


def train(geometries, shape, keys, types):
    rng = np.random.default_rng(42)
    residential = [i for i, t in enumerate(types) if t in RESIDENTIAL]
    samples, labels, blocks = [], [], []

    def add(a, b, sa, sb, label, geom):
        x, y = geom.centroid.coords[0]
        samples.append(features(a, b, sa, sb))
        labels.append(label)
        blocks.append(f"{math.floor(x / 2000)}:{math.floor(y / 2000)}")

    parents = rng.permutation(residential)[:1200]
    for i in parents:
        geometry = geometries[i]
        parts = artificial_cut(geometry, shape[i][1] + rng.choice([0, math.pi / 2]),
                               rng.uniform(.26, .74), rng.uniform(-3, 3))
        if parts:
            a, b = parts
            add(a, b, shape_data(a), shape_data(b), 1, geometry)
    tree = STRtree(geometries)
    negatives = 0
    for i in rng.permutation(residential):
        a = geometries[i]
        for j in tree.query(a, predicate="dwithin", distance=4):
            if j <= i or not keys[i] or not keys[j] or keys[i] == keys[j]:
                continue
            # Keep each training pair inside one geographic block.
            b = geometries[j]
            if tuple(np.floor(np.array(a.centroid.coords[0]) / 2000)) != tuple(np.floor(np.array(b.centroid.coords[0]) / 2000)):
                continue
            add(a, b, shape[i], shape[j], 0, a)
            negatives += 1
            if negatives >= 1400:
                break
        if negatives >= 1400:
            break
    x, y = np.asarray(samples), np.asarray(labels)
    if len(set(y)) != 2 or len(set(blocks)) < 2:
        return None, {}
    folds = GroupShuffleSplit(n_splits=20, test_size=.25, random_state=42).split(x, y, blocks)
    fold = next(((tr, te) for tr, te in folds if len(set(y[tr])) == len(set(y[te])) == 2), None)
    if fold is None:
        return None, {}
    training, test = fold
    model = RandomForestClassifier(n_estimators=160, min_samples_leaf=4, max_depth=13,
                                   class_weight="balanced", random_state=42, n_jobs=2)
    model.fit(x[training], y[training])
    threshold = .70
    selected = model.predict_proba(x[test])[:, 1] >= threshold
    stats = {"train": len(training), "test": len(test), "selected_test": int(sum(selected)),
             "correct_test": int(sum(selected & (y[test] == 1)))}
    model.fit(x, y)
    return model, stats


def review_address(value):
    return city_key(re.sub(r",\s*по\s+", ", ", value or "", flags=re.I))


def catalogue_by_address(catalogue):
    by_address = defaultdict(set)
    if not catalogue["fields"]:
        return by_address
    address = catalogue["fields"].index("address")
    number = catalogue["fields"].index("cadastral_number")
    for row in catalogue["records"].values():
        if key := review_address(row[address]):
            by_address[key].add(row[number])
    return by_address


def find_cadastral_sources(on_map, cards, catalogue):
    if not OSM_BUILDINGS.exists():
        return {}, []
    ids, geometries, keys, types, addresses = [], [], [], [], []
    with OSM_BUILDINGS.open(encoding="utf-8") as stream:
        for osm_id, _, _, area, kind, street, house, _, _, flat in json.load(stream)["rows"]:
            if osm_id not in on_map or kind not in POSSIBLE_PART or not 70 <= area <= 20000:
                continue
            polygon = project(flat)
            if polygon.is_valid and not polygon.is_empty and polygon.area > 0:
                ids.append(osm_id)
                geometries.append(polygon)
                card = cards.get(osm_id, {})
                street_norm, house_norm = street_key(street), house_key(house)
                key = (normalized_street(street_norm), house_norm) if street_norm and house_norm else None
                keys.append(key or review_address(card.get("address")))
                addresses.append(" ".join(filter(None, (street, house))) or card.get("address") or "")
                types.append("residential" if card.get("category_gko") == "residential" else kind)
    shape = [shape_data(g) for g in geometries]
    model, _ = train(geometries, shape, keys, types)
    known = [cards.get(i, {}).get("cadastral_number") for i in ids]
    by_address = catalogue_by_address(catalogue)
    residential_addresses = {key for key, kind in zip(keys, types) if key and kind in RESIDENTIAL}
    tree = STRtree(geometries)
    edges = []
    for i, geometry in enumerate(geometries):
        for j in sorted(map(int, tree.query(geometry, predicate="dwithin", distance=.45))):
            if j <= i:
                continue
            same_residential_address = keys[i] == keys[j] and keys[i] in residential_addresses
            if types[i] not in RESIDENTIAL and types[j] not in RESIDENTIAL and not same_residential_address:
                continue
            if not (keys[i] or keys[j] or known[i] or known[j]):
                continue
            f = features(geometry, geometries[j], shape[i], shape[j])
            if f[3] >= 6 and f[4] >= .07 and f[5] <= .04:
                edges.append((i, j, f))
    scores = model.predict_proba([f for _, _, f in edges])[:, 1] if model is not None and edges else np.zeros(len(edges))
    nearby_numbers = defaultdict(set)
    for i, j, _ in edges:
        if known[i]:
            nearby_numbers[j].add(known[i])
        if known[j]:
            nearby_numbers[i].add(known[j])
    sources = defaultdict(set)
    review = []
    for (i, j, f), score in zip(edges, scores):
        address_numbers = by_address[keys[i]] | by_address[keys[j]]
        observed_numbers = {n for n in (known[i], known[j]) if n}
        numbers = address_numbers | observed_numbers
        reason = pair_reason(keys[i], keys[j], known[i], known[j], address_numbers, f, score)
        target, source = (j, i) if known[i] else (i, j)
        mixed = (types[i] in RESIDENTIAL and types[j] in COMMERCIAL
                 or types[j] in RESIDENTIAL and types[i] in COMMERCIAL)
        if (reason == "missing_address" and mixed and not keys[target] and keys[source]
                and types[source] in RESIDENTIAL and known[source]
                and address_numbers == nearby_numbers[target] == {known[source]}
                and f[1] >= 15 and f[2] >= .18 and score >= .8):
            reason = "probable_mixed"
        if reason in {"consistent", "probable_mixed"}:
            sources[ids[target]].add(ids[source])
        a, b = sorted((i, j), key=lambda k: ids[k])
        review.append({
            "a": ids[a], "b": ids[b], "address_a": addresses[a], "address_b": addresses[b],
            "number_a": known[a], "number_b": known[b], "numbers": sorted(numbers),
            "mixed_use": mixed,
            "reason": reason, "distance": round(f[0], 2), "shared": round(f[1], 2),
            "near": round(f[3], 2), "score": round(float(score), 3),
        })
    unique = {i: next(iter(candidates)) for i, candidates in sources.items() if len(candidates) == 1}
    for row in review:
        if row["reason"] in {"consistent", "probable_mixed"} and row["a"] not in unique and row["b"] not in unique:
            row["reason"] = "address_conflict"
    apply_confirmed_sections(review, unique, cards)
    return unique, review


def apply_confirmed_sections(pairs, sources, cards):
    path = MANUAL / "shared_building_numbers.json"
    if not path.is_file():
        return
    pair_index = {(row["a"], row["b"]): row for row in pairs}
    for entry in json.loads(path.read_text(encoding="utf-8")):
        source, section = entry["source_osm_id"], entry["section_osm_id"]
        row = pair_index.get(tuple(sorted((source, section))))
        if (row is None or cards.get(section, {}).get("cadastral_number") or
                cards.get(source, {}).get("cadastral_number") != entry["cadastral_number"]):
            print(f"Связь {source} / {section} требует повторной проверки", flush=True)
            continue
        sources[section] = source
        row.update(reason="confirmed", confirmed_section=section, note=entry["note"])


def pair_reason(a, b, first, second, indexed_numbers, feature, score):
    if first and second:
        return "different_numbers"
    if a and b and a != b:
        return "different_addresses"
    if len(indexed_numbers | {n for n in (first, second) if n}) > 1:
        return "address_conflict"
    if not a or not b:
        return "missing_address"
    if not (first or second):
        return "no_number"
    if not indexed_numbers:
        return "no_registry_match"
    if score >= .70 or (feature[1] >= 22 and feature[2] >= .20):
        return "consistent"
    return "weak_geometry"


def export_review(path, pairs):
    """Keep human labels across map builds, keyed by stable OSM pairs."""
    saved = {}
    if path.exists():
        with path.open(encoding="utf-8-sig", newline="") as stream:
            saved = {(r["osm_a"], r["osm_b"]): (r["label"], r["comment"])
                     for r in csv.DictReader(stream, delimiter=";") if r["label"] or r["comment"]}
    path.parent.mkdir(parents=True, exist_ok=True)
    buckets = defaultdict(list)
    for row in sorted(pairs, key=lambda r: (-r["shared"], -r["near"], r["a"], r["b"])):
        buckets[(row["reason"], row["mixed_use"])].append(row)
    queue = []
    buckets = dict(sorted(buckets.items(), key=lambda item: (not item[0][1], item[0][0])))
    while buckets:
        for reason in list(buckets):
            part = buckets[reason]
            queue.append(part.pop(0))
            if not part:
                del buckets[reason]
    fields = ("osm_a", "osm_b", "address_a", "address_b", "number_a", "number_b", "registry_numbers",
              "reason", "mixed_use", "gap_m", "shared_wall_m", "near_boundary_m", "ml_score", "first_batch", "label", "comment")
    temporary = path.with_suffix(".tmp")
    with temporary.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields, delimiter=";")
        writer.writeheader()
        batch_size = 0
        for row in queue:
            key = str(row["a"]), str(row["b"])
            label, comment = saved.pop(key, ("", ""))
            if row["reason"] == "confirmed":
                label, comment = "same", comment or row["note"]
            first_batch = not label and batch_size < 80
            batch_size += int(first_batch)
            writer.writerow(dict(
                osm_a=row["a"], osm_b=row["b"], address_a=row["address_a"], address_b=row["address_b"],
                number_a=row["number_a"], number_b=row["number_b"], registry_numbers=" | ".join(row["numbers"]),
                reason=REVIEW_REASONS[row["reason"]], mixed_use=int(row["mixed_use"]),
                gap_m=row["distance"], shared_wall_m=row["shared"],
                near_boundary_m=row["near"], ml_score=row["score"], first_batch=int(first_batch),
                label=label, comment=comment,
            ))
        for (a, b), (label, comment) in saved.items():
            writer.writerow(dict(osm_a=a, osm_b=b, label=label, comment=comment))
    temporary.replace(path)
