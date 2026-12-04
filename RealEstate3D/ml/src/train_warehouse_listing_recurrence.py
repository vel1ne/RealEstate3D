"""Save the historical warehouse recurrence pilot and its held-out scores."""

import argparse
import csv
from datetime import date
import json

import joblib
import numpy as np
import sklearn
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import FunctionTransformer, StandardScaler

from listings_recurrence_pilot import PERIODS, metrics, read_captures
from paths import MODELS, OUT
from warehouse_listing_road_pilot import load_route_rows, route_covered_rows

VERSION = "warehouse_listing_recurrence_v1"
FEATURES = ("area_m2", "price_per_m2_rub")
TARGET = "same Cian warehouse rental ID observed in the next quarterly export"


def feature_matrix(rows):
    values = np.asarray([[row[field] for field in FEATURES] for row in rows.values()], dtype=float)
    if not np.all(np.isfinite(values) & (values > 0)):
        raise ValueError("Warehouse area and monthly price per square metre must be positive")
    return values


def run(scored_on):
    captured, eligible = read_captures()
    routes = load_route_rows()
    first, second, third = PERIODS
    train = route_covered_rows(eligible[first, "warehouse"], "train", routes)
    test = route_covered_rows(
        {key: row for key, row in eligible[second, "warehouse"].items() if key not in captured[first]},
        "test", routes,
    )
    if test.keys() & captured[first]:
        raise ValueError("A held-out ID was already observed in the training quarter")

    x_train, x_test = feature_matrix(train), feature_matrix(test)
    y_train = np.asarray([int(key in captured[second]) for key in train])
    y_test = np.asarray([int(key in captured[third]) for key in test])
    model = make_pipeline(FunctionTransformer(np.log1p), StandardScaler(), LogisticRegression())
    model.fit(x_train, y_train)
    probabilities = model.predict_proba(x_test)[:, 1]
    report = {
        "model_version": VERSION,
        "sklearn_version": sklearn.__version__,
        "status": "historical_pilot",
        "target": TARGET,
        "features": FEATURES,
        "cohort": "route-covered rows from the warehouse road pilot",
        "scored_on": scored_on,
        "train_transition": [first, second],
        "test_transition": [second, third],
        "train_count": len(train),
        "test_count": len(test),
        "test_positive": int(y_test.sum()),
        "metrics": metrics(y_test, probabilities),
    }
    # Keep the scored snapshot identifiable even if the listing is observed again.
    rows = [{
        "platform": row["platform"],
        "external_id": offer_id,
        "observed_on": row["observed_on"],
        "source_period": row["source_period"],
        "target_period": third,
        "area_m2": row["area_m2"],
        "price_per_m2_rub": row["price_per_m2_rub"],
        "scored_on": scored_on,
        "probability": float(probability),
        "model_version": VERSION,
        "status": "historical_pilot",
    } for (offer_id, row), probability in zip(test.items(), probabilities, strict=True)]

    joblib.dump({"model": model, "metadata": report}, MODELS / f"{VERSION}.joblib")
    with (OUT / f"{VERSION}_predictions.csv").open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)
    rendered = json.dumps(report, indent=2)
    (OUT / f"{VERSION}_metrics.json").write_text(rendered + "\n", encoding="utf-8")
    print(rendered)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scored-on", type=date.fromisoformat, default=date.today())
    run(parser.parse_args().scored_on.isoformat())
