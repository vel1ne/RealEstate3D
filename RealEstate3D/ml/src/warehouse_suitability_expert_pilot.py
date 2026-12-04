"""Measure how much the first warehouse expert batch can teach a model."""

import json
from contextlib import closing
import sqlite3

import numpy as np
from sklearn.compose import ColumnTransformer
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import LeaveOneGroupOut, cross_val_predict
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from commercial_rental_assessment import warehouse_reviews
from listings_recurrence_pilot import metrics
from paths import OUT, PROCESSED


def evaluate():
    reviews = list(warehouse_reviews().values())
    path = PROCESSED / "saratov_city_buildings.sqlite"
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as db:
        building_types = dict(db.execute("SELECT osm_id, osm_type FROM buildings"))
    binary = [r for r in reviews if r["verdict"] in {"подходит", "не подходит"}]
    x = np.empty((len(binary), 3), dtype=object)
    x[:, :2] = np.log1p([[float(r["area_m2"]), float(r["price_per_m2_rub"])] for r in binary])
    x[:, 2] = [building_types.get(int(r["osm_id"])) or "unknown" for r in binary]
    labels = np.array([int(r["verdict"] == "подходит") for r in binary])
    groups = [r["osm_id"] for r in binary]
    report = {
        "target": "expert suitability for warehouse rental",
        "sample": len(binary), "buildings": len(set(groups)), "positive": int(labels.sum()),
        "conditional_excluded": len(reviews) - len(binary),
        "status": "exploratory_selected_sample_not_independently_validated",
        "metrics": {},
    }
    for name, transforms in {
        "area_and_price": [("numeric", StandardScaler(), [0, 1])],
        "add_osm_building_type": [
            ("numeric", StandardScaler(), [0, 1]),
            ("osm_type", OneHotEncoder(handle_unknown="ignore"), [2]),
        ],
    }.items():
        model = make_pipeline(ColumnTransformer(transforms), LogisticRegression())
        prob = cross_val_predict(model, x, labels, groups=groups,
                                 cv=LeaveOneGroupOut(), method="predict_proba")[:, 1]
        report["metrics"][name] = metrics(labels, prob)
    out = json.dumps(report, indent=2)
    (OUT / "warehouse_suitability_expert_pilot.json").write_text(out + "\n", encoding="utf-8")
    print(out)


if __name__ == "__main__":
    evaluate()
