"""Transparent suitability rubric for historical commercial rental offers."""

from collections import Counter, defaultdict
import csv
import json
from statistics import median

import numpy as np
from sklearn.neighbors import KDTree

from paths import ML, OUT
from retail_listing_features_pilot import COMMERCE_RADIUS_M, SCALE, floor_flag, osm_features

VERSION = "commercial-rental-rubric-v3"
WEIGHTS = {
    "warehouse": {"price": 25, "route": 40, "ceiling": 20, "area": 15},
    "retail": {"price": 30, "floor": 25, "entrance": 25, "commerce": 20},
    "office": {"price": 35, "floor": 15, "parking": 20, "transit": 30},
    "production": {"price": 20, "route": 25, "power": 35, "area": 20},
}
LABELS = {
    "price": "Арендная ставка относительно похожих предложений",
    "route": "Грузовой маршрут",
    "ceiling": "Высота потолков",
    "area": "Площадь для выбранного сценария",
    "floor": "Этаж",
    "entrance": "Отдельный вход",
    "commerce": "Торговые точки в радиусе 300 м",
    "parking": "Парковка",
    "transit": "Пешая доступность остановок",
    "power": "Электрическая мощность",
}


def bounded(value):
    return min(100, max(0, value))


def flag(value):
    text = str(value or "").strip().casefold()
    if text in {"да", "есть", "yes", "true", "1", "отдельный", "отдельный вход"}:
        return 100
    if text in {"нет", "no", "false", "0", "общий", "общий вход"}:
        return 0
    return None


def assess(item, price_peers, route, commerce):
    category = item["category"]
    if item["deal"] != "rent" or category not in WEIGHTS:
        return {"status": "unavailable", "reason": "Оценка предусмотрена для аренды в основных категориях."}
    weights = WEIGHTS[category]
    area, rate = item["area_m2"], item["price_per_m2_rub"]
    peers = [p for p, size, osm_id in price_peers if osm_id != item["osm_id"] and area
             and 0.5 * area <= size <= 2 * area]
    price = bounded(125 - 50 * rate / median(peers)) if rate and len(peers) >= 5 else None
    floor = floor_flag(item["floor"])
    route_minutes = route.get("minutes")
    ceiling, power = item["ceiling_m"], item["power_kw"]
    values = {
        "price": (price, f"Сопоставимых предложений: {len(peers)}" +
                  (f". Медиана {median(peers):.0f} ₽/м²/мес." if price is not None else "")),
        "route": (bounded(110 - 2 * route_minutes) if route_minutes is not None else None,
                  f"До выезда в среднем туда и обратно: {route_minutes:.1f} мин" if route_minutes is not None else ""),
        "ceiling": (bounded(ceiling / 6 * 100) if ceiling else None, f"{ceiling:g} м" + (" · из описания" if "ceiling_m" in item.get("description_features", []) else "") if ceiling else ""),
        "area": (bounded(area / 200 * 100) if area else None, f"{area:g} м²" if area else ""),
        "floor": (((100 if floor == 1 else 40) if floor != 2 else None) if category == "retail"
                  else (100 if floor == 1 else None), str(item["floor"] or "")),
        "entrance": (flag(item["entrance"]), str(item["entrance"] or "")),
        "commerce": (bounded(commerce / 20 * 100) if commerce is not None else None,
                     f"Точек OSM: {commerce}" if commerce is not None else ""),
        "parking": (flag(item["parking"]), str(item["parking"] or "")),
        "transit": (None, ""),
        "power": (bounded(power / 50 * 100) if power else None, f"{power:g} кВт" + (" · из описания" if "power_kw" in item.get("description_features", []) else "") if power else ""),
    }
    # For offices an upper floor alone does not establish accessibility without lift data.
    factors = [{"name": LABELS[key], "weight": weight,
                "value": round(values[key][0]) if values[key][0] is not None else None,
                "detail": values[key][1]} for key, weight in weights.items()]
    coverage = sum(f["weight"] for f in factors if f["value"] is not None)
    warnings = []
    if category in {"warehouse", "production"}:
        if route.get("closed"):
            warnings.append(f"Ограничение на ближайшей дороге по данным графа: {route['closed']}. Проверьте фактический въезд.")
        if route_minutes is None:
            warnings.append("Маршрут фуры до выезда не подтверждён расчётом. Нужна проверка подъезда.")
        if category == "warehouse":
            warnings.append("Габариты ворот и фактический въезд требуют сверки.")
    truck_blocked = item.get("truck_access_blocked", False)
    if truck_blocked:
        warnings.append("По описанию объявления въезд фуры запрещён, невозможен или отсутствует.")
    score = None
    if coverage >= 50 and price is not None and (category not in {"warehouse", "production"} or route_minutes is not None) and not route.get("closed", "") and not truck_blocked:
        score = round(sum(f["value"] * f["weight"] for f in factors if f["value"] is not None) / coverage)
    return {
        "status": "preliminary" if score is not None else "unavailable",
        "score": score, "coverage": coverage, "factors": factors, "warnings": warnings,
        "reason": ("По объявлению подъезд фуры исключён для этого сценария." if truck_blocked
                   else "Для оценки нужны сопоставимая ставка и достаточное покрытие критериев."),
    }


def warehouse_reviews():
    path = ML / "labels" / "warehouse_rental_review.csv"
    if not path.is_file():
        return {}
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return {(r["platform"], r["external_id"]): r for r in csv.DictReader(stream)}


def apply_warehouse_review(item, osm_id, result, reviews):
    review = reviews.get((item["platform"], item["external_id"]))
    if not review or item["category"] != "warehouse" or item["deal"] != "rent":
        return
    if (str(osm_id) != review["osm_id"] or item["source_period"] != review["source_period"]
            or (item["observed_on"] or "") != review["observed_on"]
            or item["area_m2"] != float(review["area_m2"])
            or item["price_per_m2_rub"] != float(review["price_per_m2_rub"])):
        return
    verdict = review["verdict"]
    result["expert_review"] = {"verdict": verdict, "comment": review["comment"]}
    if verdict == "не подходит":
        result.update(status="expert_unsuitable", score=None)
    elif verdict in {"частично подходит", "подходит, с оговорками"}:
        result.update(status="expert_conditional", score=None)


def attach_assessments(cards, roads, building_points):
    reviews = warehouse_reviews()
    points, _ = osm_features()
    tree = KDTree(np.array(sorted(points)) * SCALE) if points else None
    benchmarks = defaultdict(list)
    for osm_id, offers in cards.items():
        for item in offers:
            if item["deal"] == "rent" and item["area_m2"] and item["price_per_m2_rub"]:
                benchmarks[item["category"], item["source_period"]].append(
                    (item["price_per_m2_rub"], item["area_m2"], osm_id))
    for osm_id, offers in cards.items():
        commerce = None
        if tree is not None and osm_id in building_points and any(o["category"] == "retail" for o in offers):
            commerce = int(tree.query_radius(np.array([building_points[osm_id]]) * SCALE,
                                             r=COMMERCE_RADIUS_M, count_only=True)[0])
        for item in offers:
            peers = benchmarks[item["category"], item["source_period"]]
            result = assess({**item, "osm_id": osm_id}, peers, roads.get(osm_id, {}), commerce)
            apply_warehouse_review(item, osm_id, result, reviews)
            result["category_source"] = item.get("category_source", "source_category")
            result["description_features"] = item.get("description_features", [])
            item["assessment"] = result
    return cards


def export_assessments(cards, out=OUT):
    coverage = defaultdict(Counter)
    rows = []
    for osm_id, offers in cards.items():
        for item in offers:
            result = item["assessment"]
            group = coverage[f"{item['category']}:{item['deal']}"]
            group["offers"] += 1
            group[result["status"]] += 1
            for key in ("area_m2", "price_per_m2_rub", "floor", "entrance", "ceiling_m", "power_kw", "parking"):
                group[key] += item[key] is not None
            rows.append({
                "osm_id": osm_id, "platform": item["platform"], "external_id": item["external_id"],
                "category": item["category"], "deal": item["deal"],
                "observed_on": item["observed_on"], "source_period": item["source_period"],
                "assessment_version": VERSION, "assessment_status": result["status"],
                "score": result.get("score"), "coverage": result.get("coverage"),
                "details_json": json.dumps(result, ensure_ascii=False),
            })
    if rows:
        with (out / "commercial_rental_assessments.csv").open("w", encoding="utf-8", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=rows[0].keys())
            writer.writeheader()
            writer.writerows(rows)
    (out / "commercial_rental_coverage.json").write_text(json.dumps(coverage, indent=2) + "\n", encoding="utf-8")
    print(f"Оценка помещений: {sum(c['preliminary'] for c in coverage.values())} из {len(rows)} предложений", flush=True)
