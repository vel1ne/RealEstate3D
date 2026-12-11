"""LocaBiz query suitability rubric. This module has no runtime dependencies."""

from math import isfinite

VERSION = "locabiz-rating-v1"
COMMON = {"rent_month_rub": 20, "area_m2": 20, "district": 10}
PROFILE = {
    "retail": {
        "pedestrian_traffic_level": 15, "power_kw": 10, "display_windows": 5,
        "first_line_entrance": 10, "kitchen_exhaust": 10,
    },
    "office": {"office_class": 10, "office_layout": 15, "minutes_to_stop": 15, "on_site_parking": 10},
    "warehouse": {"truck_access_count": 20, "ceiling_height_m": 10, "loading_ramp": 10, "temperature_mode": 10},
    "industrial": {"power_kw": 20, "ventilation": 10, "ceiling_height_m": 10, "truck_access": 10},
}
TRAVEL = {
    "minutes_to_center": (10, 30),
    "minutes_to_arterial": (5, 15),
    "minutes_to_city_exit": (15, 35),
}
OPTIONAL_TRAVEL = {
    "retail": (),
    "office": ("minutes_to_center",),
    "warehouse": ("minutes_to_arterial", "minutes_to_city_exit"),
    "industrial": ("minutes_to_arterial", "minutes_to_city_exit"),
}


def fraction(value):
    return min(1.0, max(0.0, value))


def number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and isfinite(value)


def partial_match(field, checks, district_distance_km):
    check = checks[0]
    actual, target = check["actual"], check["target"]
    if field == "district":
        return fraction(1 - district_distance_km / 2.5) if number(district_distance_km) and district_distance_km >= 0 else None
    if field == "office_class":
        return 0.5 if target == "A" and actual == "B" else 0
    if field == "pedestrian_traffic_level" and number(target) and number(actual):
        return fraction(1 - 0.5 * (target - actual))
    if not number(actual) or actual < 0:
        return 0
    if field == "area_m2":
        boundaries = {c["operator"]: c["target"] for c in checks}
        low, high = boundaries.get("gte"), boundaries.get("lte")
        if any(not number(v) for v in boundaries.values()):
            return 0
        distance = max(0, (low if low is not None else actual) - actual,
                       actual - (high if high is not None else actual))
        width = high - low if low is not None and high is not None else 0
        scale = width if width > 0 else max(low or 0, high or 0)
        return fraction(1 - distance / scale) if scale > 0 else 0
    if not number(target) or target <= 0:
        return 0
    if field == "rent_month_rub":
        return fraction(1 - 2 * (actual / target - 1))
    if field == "minutes_to_stop":
        return fraction(2 - actual / target)
    if field in {"power_kw", "ceiling_height_m", "truck_access_count"}:
        return fraction(actual / target)
    return 0


def score_listing(category, criteria, *, soft_fields=(), travel=None, district_distance_km=None):
    """Score one candidate from API criterion dictionaries before sorting and limiting.

    Pass both area bounds as separate checks. Travel is an optional mapping of
    selected criteria to minutes, including None when the route is unknown.
    """
    category = "retail" if category == "food-service" else category
    weights = COMMON | PROFILE[category]
    travel = travel or {}
    if set(travel) - set(OPTIONAL_TRAVEL[category]) or (category == "warehouse" and len(travel) > 1):
        raise ValueError("Invalid travel preferences for the category")
    grouped = {}
    for check in criteria:
        field = check["field"]
        if field not in weights:
            raise ValueError(f"No weight for criterion: {field}")
        grouped.setdefault(field, []).append(check)

    factors = []
    excluded = needs_verification = False
    for field, checks in grouped.items():
        required = field not in soft_fields and any(c["kind"] == "requirement" for c in checks)
        known_failure = any(c["actual"] is not None and c["status"] not in {"unknown", "met"} for c in checks)
        unknown = any(c["actual"] is None or c["status"] == "unknown" for c in checks)
        if required and known_failure:
            excluded = True
        elif required and unknown:
            needs_verification = True
        ratio = None if unknown else 1 if not known_failure else (
            0 if required else partial_match(field, checks, district_distance_km)
        )
        status = "unknown" if ratio is None else "partial" if 0 < ratio < 1 else "met" if ratio == 1 else "unmet"
        factors.append({
            "field": field, "required": required, "status": status, "weight": weights[field],
            "earned": round((ratio or 0) * weights[field], 4),
            "checks": [dict(c) for c in checks],
            **({"distance_km": district_distance_km} if field == "district" and not required else {}),
        })
    for field, minutes in travel.items():
        start, zero = TRAVEL[field]
        if minutes is not None and (not number(minutes) or minutes < 0):
            raise ValueError(f"Invalid route time: {field}")
        ratio = fraction((zero - minutes) / (zero - start)) if minutes is not None else None
        status = "unknown" if ratio is None else "met" if ratio == 1 else "partial" if ratio > 0 else "unmet"
        factors.append({"field": field, "required": False, "status": status, "weight": 10,
                        "earned": round((ratio or 0) * 10, 4), "actual_minutes": minutes,
                        "full_points_through_minutes": start})

    weight = sum(f["weight"] for f in factors)
    known = sum(f["weight"] for f in factors if f["status"] != "unknown")
    earned = sum(f["earned"] for f in factors)
    return {
        "version": VERSION,
        "status": "excluded" if excluded else "needs_verification" if needs_verification else "eligible",
        "score": round(100 * earned / weight, 1) if weight and not excluded else None,
        "coverage": round(100 * known / weight, 1) if weight else None,
        "factors": factors,
    }
