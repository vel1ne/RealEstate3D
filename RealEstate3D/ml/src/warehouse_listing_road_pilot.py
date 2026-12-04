"""Compare warehouse recurrence models on the same route-covered offers."""

import csv
import json

import numpy as np
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from listings_recurrence_pilot import PERIODS, metrics, read_captures, road_index, sample
from paths import OUT

ROUTE_COLUMNS = ("arterial_time_min", "arterial_network_length_m", "exit_time_min")
FEATURE_SETS = {
    "price_area": [0, 1],
    "straight_line": [0, 1, 2],
    "truck_routes": [0, 1, 3, 4, 5],
}


def route_covered_rows(rows, split, route_rows):
    matching = {}
    for offer_id, row in rows.items():
        route = route_rows[split, row["platform"], offer_id]
        if (route["source_period"], route["observed_on"]) != (row["source_period"], row["observed_on"]):
            raise ValueError(f"Stale road features for {offer_id}")
        if route["route_status"] == "complete":
            matching[offer_id] = row
    if not matching:
        raise ValueError(f"No route-covered offers for {split}")
    return matching


def align(rows, split, route_rows, next_capture, roads):
    matching = route_covered_rows(rows, split, route_rows)
    base, labels = sample(matching, next_capture, roads)
    features = np.array([
        [float(route_rows[split, row["platform"], i][column]) for column in ROUTE_COLUMNS]
        for i, row in matching.items()
    ])
    if not np.all(np.isfinite(features) & (features >= 0)):
        raise ValueError(f"Invalid route distances or times for {split}")
    return np.column_stack((base, np.log1p(features))), labels


def paired_auc_delta(labels, baseline, alternative):
    rng = np.random.default_rng(42)
    positive = np.flatnonzero(labels == 1)
    negative = np.flatnonzero(labels == 0)
    deltas = []
    for _ in range(1000):
        indices = np.r_[rng.choice(positive, len(positive)), rng.choice(negative, len(negative))]
        y = labels[indices]
        deltas.append(roc_auc_score(y, alternative[indices]) - roc_auc_score(y, baseline[indices]))
    return {
        "delta": round(roc_auc_score(labels, alternative) - roc_auc_score(labels, baseline), 4),
        "test_bootstrap_95_interval": np.quantile(deltas, [0.025, 0.975]).round(4).tolist(),
    }


def load_route_rows():
    with (OUT / "warehouse_listing_road_features.csv").open(encoding="utf-8", newline="") as file:
        records = list(csv.DictReader(file))
    route_rows = {(row["split"], row["platform"], row["external_id"]): row for row in records}
    if len(records) != len(route_rows):
        raise ValueError("Duplicate route features for an offer")
    return route_rows


def evaluate():
    route_rows = load_route_rows()
    captured, eligible = read_captures()
    first, second, third = PERIODS
    train = eligible[first, "warehouse"]
    test = {i: row for i, row in eligible[second, "warehouse"].items() if i not in captured[first]}
    assert train.keys().isdisjoint(test)
    expected_routes = {(split, row["platform"], i) for split, rows in (("train", train), ("test", test))
                       for i, row in rows.items()}
    if expected_routes != route_rows.keys():
        raise ValueError("Route file does not match the pilot sample. Rebuild route features.")
    roads = road_index()
    x_train, y_train = align(train, "train", route_rows, captured[second], roads)
    x_test, y_test = align(test, "test", route_rows, captured[third], roads)
    report = {
        "target": "same Cian warehouse rental ID in the next quarterly export",
        "train_transition": [first, second],
        "test_transition": [second, third],
        "train": {"available": len(train), "used": len(y_train), "positive": int(y_train.sum())},
        "test": {"available": len(test), "used": len(y_test), "positive": int(y_test.sum())},
        "metrics": {},
        "paired_delta_vs_price_area": {},
    }
    for name, model in {
        "logistic": make_pipeline(StandardScaler(), LogisticRegression()),
        "hist_gradient_boosting": HistGradientBoostingClassifier(
            max_iter=60, max_leaf_nodes=5, min_samples_leaf=10, random_state=42,
        ),
    }.items():
        predictions = {}
        for variant, columns in FEATURE_SETS.items():
            model.fit(x_train[:, columns], y_train)
            probability = model.predict_proba(x_test[:, columns])[:, 1]
            predictions[variant] = probability
            report["metrics"][f"{name}_{variant}"] = metrics(y_test, probability)
        for variant in ("straight_line", "truck_routes"):
            report["paired_delta_vs_price_area"][f"{name}_{variant}"] = paired_auc_delta(
                y_test, predictions["price_area"], predictions[variant],
            )
    rendered = json.dumps(report, indent=2)
    (OUT / "warehouse_listing_road_pilot.json").write_text(rendered + "\n", encoding="utf-8")
    print(rendered)


if __name__ == "__main__":
    evaluate()
