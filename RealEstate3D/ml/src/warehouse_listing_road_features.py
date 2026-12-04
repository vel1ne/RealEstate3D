"""Calculate truck-network features for the warehouse recurrence pilot."""

from collections import Counter
from contextlib import closing
import csv
import json
from math import isfinite
import sqlite3

import numpy as np
from shapely import STRtree
from shapely.geometry import LineString, Point, Polygon

from features import edge_lastmile, find_exits
from listings_recurrence_pilot import PERIODS, read_captures
from osm_data import decode_poly, to_xy
from paths import CONFIG, DE_SQLITE, OSM_BUILDINGS, OUT, PROCESSED
from truck_network import TruckNetwork

POINT_MAX_SNAP_M = 50
POINT_CONTOUR_TOLERANCE_M = 15


def load_anchors(rows):
    path = PROCESSED / "saratov_listings.sqlite"
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as db:
        links = dict(db.execute("""
            SELECT external_id, osm_id FROM listings
            WHERE platform='cian' AND osm_id IS NOT NULL
        """))
    wanted = {links[row["external_id"]] for _, row in rows if row["external_id"] in links}
    with OSM_BUILDINGS.open(encoding="utf-8") as file:
        contours = {
            row[0]: Polygon([to_xy(lon, lat) for lon, lat in decode_poly(row[9])])
            for row in json.load(file)["rows"] if row[0] in wanted and len(row[9]) >= 8
        }
    for split, row in rows:
        point = Point(to_xy(row["lon"], row["lat"]))
        osm_id = links.get(row["external_id"])
        polygon = contours.get(osm_id)
        use_contour = polygon is not None and polygon.is_valid and polygon.distance(point) <= POINT_CONTOUR_TOLERANCE_M
        yield split, row, polygon if use_contour else point, osm_id if use_contour else None


def route_features(net, anchors, cfg):
    lines = STRtree([LineString([to_xy(*xy) for xy in piece["coords"]]) for piece in net.pieces])
    empty_mask = np.zeros(len(net.pieces), dtype=bool)
    # The yard and width masks affect ancillary metrics only, which this export does not use.
    arterial = edge_lastmile(net, empty_mask, empty_mask)
    exits = find_exits(net, cfg["exits"]["names"])
    to_exit = {name: net.tree_to(exit_data["nodes"])[0] for name, exit_data in exits.items()}
    for split, row, geometry, osm_id in anchors:
        piece = int(lines.nearest(geometry))
        gap = geometry.distance(lines.geometries[piece])
        max_gap = cfg["lastmile"]["max_snap_m"] if osm_id is not None else POINT_MAX_SNAP_M
        way = net.ways[net.pieces[piece]["way"]]
        result = {
            "split": split, "platform": row["platform"], "external_id": row["external_id"],
            "source_period": row["source_period"], "observed_on": row["observed_on"],
            "anchor": "osm_contour" if osm_id is not None else "listing_point",
            "osm_id": osm_id, "road_osm_way_id": way["id"], "road_highway": way["highway"],
            "snap_distance_m": round(gap, 2), "max_snap_m": max_gap,
            "arterial_time_min": None, "arterial_network_length_m": None,
            "exit_name": None, "exit_time_min": None, "route_status": "snap_too_far",
        }
        if gap <= max_gap:
            edges = net.piece_edges[piece]
            reachable = [edge for edge in edges if arterial["ok"][edge]]
            if reachable:
                edge = min(reachable, key=lambda e: arterial["time"][e])
                result["arterial_time_min"] = round(float(arterial["time"][edge]), 4)
                result["arterial_network_length_m"] = round(float(arterial["len"][edge]), 2)
            name, travel_time = min(
                ((name, min(cost[e] for e in edges)) for name, cost in to_exit.items()),
                key=lambda pair: pair[1],
            )
            if isfinite(travel_time):
                result["exit_name"] = name
                result["exit_time_min"] = round(float(travel_time), 4)
            result["route_status"] = ("complete" if reachable and isfinite(travel_time) else
                                      "partial" if reachable or isfinite(travel_time) else "no_route")
        yield result


def build():
    captured, eligible = read_captures()
    train, test, _ = PERIODS
    rows = [("train", row) for row in eligible[train, "warehouse"].values()]
    rows.extend(("test", row) for key, row in eligible[test, "warehouse"].items() if key not in captured[train])
    net = TruckNetwork(DE_SQLITE)
    config = json.loads(CONFIG.read_text(encoding="utf-8"))
    results = list(route_features(net, load_anchors(rows), config))
    assert len({(row["platform"], row["external_id"]) for row in results}) == len(rows)
    for result in results:
        for column in ("arterial_time_min", "arterial_network_length_m", "exit_time_min"):
            value = result[column]
            assert value is None or (isfinite(value) and value >= 0)
    target = OUT / "warehouse_listing_road_features.csv"
    with target.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, results[0].keys())
        writer.writeheader()
        writer.writerows(results)
    print("Road dataset", net.dataset_key)
    print(Counter((row["split"], row["anchor"], row["route_status"]) for row in results))


if __name__ == "__main__":
    build()

