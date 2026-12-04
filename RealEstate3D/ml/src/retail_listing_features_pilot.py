"""Evaluate preliminary retail features on the existing time-based Cian split."""

import json

import numpy as np
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.neighbors import KDTree
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from listings_recurrence_pilot import PERIODS, SCALE, metrics, read_captures
from paths import OSM, OUT

COMMERCE_RADIUS_M = 300
SURFACE_MODES = ("bus", "tram", "trolleybus")


def osm_features():
    points, stops = set(), set()
    for path in (OSM.parent / "saratov_osm.json", OSM / "osm_poi.json", OSM / "osm_objects.json"):
        with path.open(encoding="utf-8") as file:
            elements = json.load(file)["elements"]
        for element in elements:
            tags = element.get("tags", {})
            center = element.get("center", element)
            if "lon" not in center or "lat" not in center:
                continue
            point = (center["lon"], center["lat"])
            if tags.get("shop") not in (None, "no", "vacant") or tags.get("amenity") in {
                "cafe", "restaurant", "fast_food", "pharmacy", "marketplace",
            }:
                points.add(point)
            if (tags.get("highway") == "bus_stop" or tags.get("railway") == "tram_stop"
                or (tags.get("public_transport") in {"platform", "stop_position"}
                    and any(tags.get(mode) == "yes" for mode in SURFACE_MODES))):
                stops.add(point)
    return points, stops


def floor_flag(value):
    try:
        floor = float(value)
    except (TypeError, ValueError):
        return 2
    return int(floor == 1) if np.isfinite(floor) and floor.is_integer() else 2


def make_sample(rows, next_capture, commerce):
    observations = list(rows.values())
    locations = np.array([(row["lon"], row["lat"]) for row in observations]) * SCALE
    counts = commerce.query_radius(locations, r=COMMERCE_RADIUS_M, count_only=True)
    values = np.log1p([[row["area_m2"], row["price_per_m2_rub"]] for row in observations])
    floors = np.array([floor_flag(row["floor"]) for row in observations])
    x = np.column_stack((values, floors == 1, floors == 2, np.log1p(counts)))
    y = np.array([int(key in next_capture) for key in rows])
    summary = {
        "used": len(rows),
        "positive": int(y.sum()),
        "floor": {name: int((floors == i).sum())
                               for i, name in enumerate(("other_floor", "first_floor", "unknown"))},
        "entrance_raw_present": sum(bool(row["entrance"]) for row in observations),
        "commerce_count_median": float(np.median(counts)),
        "zero_commerce_points": int((counts == 0).sum()),
    }
    return x, y, summary


def evaluate():
    captured, eligible = read_captures()
    first, second, third = PERIODS
    train = eligible[first, "retail"]
    test = {i: row for i, row in eligible[second, "retail"].items() if i not in captured[first]}
    assert train.keys().isdisjoint(test)
    points, stops = osm_features()
    if not points:
        raise ValueError("No compatible commerce points in local OSM inputs")
    commerce = KDTree(np.array(sorted(points)) * SCALE)
    x_train, y_train, train_summary = make_sample(train, captured[second], commerce)
    x_test, y_test, test_summary = make_sample(test, captured[third], commerce)
    report = {
        "target": "same Cian retail rental ID observed in next quarterly export",
        "train_transition": [first, second],
        "test_transition": [second, third],
        "train": train_summary, "test": test_summary,
        "commerce_osm_unique_coordinates": len(points),
        "commerce_radius_m": COMMERCE_RADIUS_M,
        "surface_stop_points_found": len(stops),
        "walking_stop_access_tested": False,
        "metrics": {},
    }
    for model_name, model in {
        "logistic": make_pipeline(StandardScaler(), LogisticRegression()),
        "hist_gradient_boosting": HistGradientBoostingClassifier(
            max_iter=60, max_leaf_nodes=5, min_samples_leaf=10, random_state=42,
        ),
    }.items():
        for variant, columns in (
            ("price_area", [0, 1]),
            ("floor", [0, 1, 2, 3]),
            ("commerce", [0, 1, 4]),
            ("floor_commerce", [0, 1, 2, 3, 4]),
        ):
            model.fit(x_train[:, columns], y_train)
            probability = model.predict_proba(x_test[:, columns])[:, 1]
            report["metrics"][f"{model_name}_{variant}"] = metrics(y_test, probability)
    output = json.dumps(report, indent=2)
    (OUT / "retail_listing_features_pilot.json").write_text(output + "\n", encoding="utf-8")
    print(output)


if __name__ == "__main__":
    evaluate()

