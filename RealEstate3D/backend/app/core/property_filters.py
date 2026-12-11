from math import isfinite
from typing import Literal

FilterType = Literal["number", "boolean", "text"]
FILTER_TYPE_ALIASES = {
    "number": "number",
    "float": "number",
    "int": "number",
    "integer": "number",
    "boolean": "boolean",
    "bool": "boolean",
    "text": "text",
    "str": "text",
    "string": "text",
}

STANDARD_FILTERS = [
    ("area_m2", "Площадь, м²", "number"),
    ("rent_month_rub", "Аренда, ₽ в месяц", "number"),
    ("ceiling_height_m", "Высота потолков, м", "number"),
    ("floor_load_t_m2", "Нагрузка на пол, т/м²", "number"),
    ("power_kw", "Электрическая мощность, кВт", "number"),
    ("truck_access", "Грузовой подъезд", "boolean"),
    ("osm_id", "Идентификатор здания OSM", "number"),
]

_STANDARD_NUMERIC_FIELDS = {
    slug for slug, _, kind in STANDARD_FILTERS if kind == "number" and slug != "osm_id"
}
_POSITIVE_FIELDS = {"area_m2", "ceiling_height_m"}


def value_matches_filter(filter_type: str, value: object, *, slug: str = "") -> bool:
    kind = FILTER_TYPE_ALIASES.get(filter_type)
    if (
        kind == "number"
        and isinstance(value, (int, float))
        and not isinstance(value, bool)
    ):
        try:
            if not isfinite(value):
                return False
        except OverflowError:
            return False
        if slug in _POSITIVE_FIELDS:
            return value > 0
        if slug in _STANDARD_NUMERIC_FIELDS or slug == "minutes_to_stop":
            return value >= 0
        if slug == "truck_access_count":
            return value >= 0 and float(value).is_integer()
        if slug == "pedestrian_traffic_level":
            return value in (0, 1, 2)
        if slug == "osm_id":
            return 0 < abs(value) < 2**53 and float(value).is_integer()
        return True
    if kind == "boolean":
        return type(value) is bool
    return kind == "text" and type(value) is str
