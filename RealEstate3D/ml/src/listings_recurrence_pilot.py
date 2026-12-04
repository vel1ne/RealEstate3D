"""Evaluate next-capture recurrence for two Saratov rental categories."""

from collections import defaultdict
from contextlib import closing
import json
import sqlite3

import numpy as np
from shapely import STRtree, transform
from shapely.geometry import Point, shape
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, brier_score_loss, roc_auc_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from paths import DE_SQLITE, OUT, PROCESSED
from link_buildings import METRES_X, METRES_Y

PERIODS = ("2025-Q1", "2025-Q2", "2025-Q3")
CATEGORIES = ("retail", "warehouse")
SCALE = np.array([METRES_X, METRES_Y])


def read_captures():
    captured, eligible = defaultdict(set), defaultdict(dict)
    path = PROCESSED / "saratov_listings.sqlite"
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as db:
        db.row_factory = sqlite3.Row
        rows = db.execute("""
            SELECT * FROM listing_observations
            WHERE platform='cian' AND source_period IN (?, ?, ?) AND observed_on IS NOT NULL
            ORDER BY observed_on DESC, source_file, source_sheet, source_row
        """, PERIODS)
        for row in rows:
            period, offer_id, category = row["source_period"], row["external_id"], row["category"]
            if row["deal"] == "rent":
                captured[period].add(offer_id)
            if (row["deal"] == "rent" and category in CATEGORIES and row["address_scope"] == "saratov"
                    and row["area_m2"] and row["price_per_m2_rub"] and row["lat"] is not None
                    and row["lon"] is not None):
                eligible[period, category].setdefault(offer_id, row)
    return captured, eligible


def road_index():
    with closing(sqlite3.connect(DE_SQLITE.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        return STRtree([
            transform(shape(json.loads(geometry)), lambda points: points * SCALE)
            for (geometry,) in db.execute("""
                SELECT geometry_geojson FROM road_segment
                WHERE highway IN ('motorway', 'trunk', 'primary')
            """)
        ])


def sample(rows, next_capture, roads):
    features, labels = [], []
    for offer_id, row in rows.items():
        point = Point(row["lon"] * METRES_X, row["lat"] * METRES_Y)
        distance = roads.geometries[roads.nearest(point)].distance(point)
        features.append(np.log1p([row["area_m2"], row["price_per_m2_rub"], distance]))
        labels.append(int(offer_id in next_capture))
    return np.asarray(features), np.asarray(labels)


def metrics(y, probabilities):
    return {
        "auc_roc": round(roc_auc_score(y, probabilities), 4),
        "average_precision": round(average_precision_score(y, probabilities), 4),
        "brier": round(brier_score_loss(y, probabilities), 4),
    }


def evaluate():
    captured, eligible = read_captures()
    roads = road_index()
    first, second, third = PERIODS
    report = {
        "target": "same Cian rental ID observed in the next quarterly export",
        "platform": "cian",
        "train_transition": [first, second],
        "test_transition": [second, third],
        "road_feature": "straight-line metres to nearest OSM motorway, trunk or primary",
        "categories": {},
    }
    for category in CATEGORIES:
        train = eligible[first, category]
        test = {i: row for i, row in eligible[second, category].items() if i not in captured[first]}
        assert train.keys().isdisjoint(test)
        x_train, y_train = sample(train, captured[second], roads)
        x_test, y_test = sample(test, captured[third], roads)
        category_report = {
            "train_count": len(train), "train_positive": int(y_train.sum()),
            "test_before_id_exclusion": len(eligible[second, category]),
            "test_count": len(test), "test_positive": int(y_test.sum()),
            "metrics": {"constant_train_rate": metrics(y_test, np.full(len(test), y_train.mean()))},
        }
        for name, estimator in {
            "logistic": make_pipeline(StandardScaler(), LogisticRegression()),
            "hist_gradient_boosting": HistGradientBoostingClassifier(
                max_iter=60, max_leaf_nodes=5, min_samples_leaf=10, random_state=42,
            ),
        }.items():
            for n, suffix in ((2, "price_area"), (3, "price_area_road")):
                estimator.fit(x_train[:, :n], y_train)
                probability = estimator.predict_proba(x_test[:, :n])[:, 1]
                category_report["metrics"][f"{name}_{suffix}"] = metrics(y_test, probability)
        report["categories"][category] = category_report
    output = OUT / "listings_recurrence_pilot.json"
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(output)
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    evaluate()
