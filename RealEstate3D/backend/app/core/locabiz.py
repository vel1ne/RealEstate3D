from dataclasses import dataclass
from typing import Literal

from app.core.property_filters import FilterType

Rule = tuple[Literal["eq", "gte", "lte", "prefer"], bool | int | str]


@dataclass(frozen=True)
class ProfileField:
    slug: str
    name: str
    kind: FilterType
    options: dict[str, Rule | None]


@dataclass(frozen=True)
class SearchCategory:
    type_slugs: tuple[str, ...]
    fields: tuple[ProfileField, ...]


CATEGORIES = (
    SearchCategory(
        ("retail", "food-service"),
        (
            ProfileField(
                "pedestrian_traffic_level",
                "Пешеходный трафик",
                "number",
                {"Высокий": ("gte", 2), "Средний": ("gte", 1), "Любой": None},
            ),
            ProfileField(
                "power_kw",
                "Мощность электросети, кВт",
                "number",
                {
                    "от 15 кВт": ("gte", 15),
                    "от 30 кВт": ("gte", 30),
                    "от 60 кВт": ("gte", 60),
                },
            ),
            ProfileField(
                "display_windows",
                "Витринные окна",
                "boolean",
                {
                    "Обязательно": ("eq", True),
                    "Желательно": ("prefer", True),
                    "Любые": None,
                },
            ),
            ProfileField(
                "first_line_entrance",
                "Отдельный вход с первой линии",
                "boolean",
                {"Да": ("eq", True), "Любой": None},
            ),
            ProfileField(
                "kitchen_exhaust",
                "Вытяжка для кухни",
                "text",
                {"Любая": None, "Отдельный канал": ("eq", "separate")},
            ),
        ),
    ),
    SearchCategory(
        ("office",),
        (
            ProfileField(
                "office_class",
                "Класс БЦ",
                "text",
                {"Любой": None, "A": ("eq", "A"), "B": ("eq", "B")},
            ),
            ProfileField(
                "office_layout",
                "Планировка",
                "text",
                {
                    "Любая": None,
                    "Открытая": ("eq", "open"),
                    "Кабинетная": ("eq", "cabinet"),
                },
            ),
            ProfileField(
                "minutes_to_stop",
                "До остановки, мин",
                "number",
                {"до 10 мин": ("lte", 10), "до 5 мин": ("lte", 5)},
            ),
            ProfileField(
                "on_site_parking",
                "Парковка на территории",
                "boolean",
                {"Любая": None, "На территории": ("eq", True)},
            ),
        ),
    ),
    SearchCategory(
        ("warehouse",),
        (
            ProfileField(
                "truck_access_count",
                "Подъезды для фур",
                "number",
                {"от 1": ("gte", 1), "от 2": ("gte", 2), "от 4": ("gte", 4)},
            ),
            ProfileField(
                "ceiling_height_m",
                "Высота потолка, м",
                "number",
                {"от 4 м": ("gte", 4), "от 6 м": ("gte", 6), "от 8 м": ("gte", 8)},
            ),
            ProfileField(
                "loading_ramp",
                "Погрузочный пандус",
                "boolean",
                {"Обязательно": ("eq", True), "Любой": None},
            ),
            ProfileField(
                "temperature_mode",
                "Температурный режим",
                "text",
                {
                    "Любой": None,
                    "Отапливаемый": ("eq", "heated"),
                    "Холодильный": ("eq", "refrigerated"),
                },
            ),
        ),
    ),
    SearchCategory(
        ("industrial",),
        (
            ProfileField(
                "power_kw",
                "Мощность электросети, кВт",
                "number",
                {
                    "от 30 кВт": ("gte", 30),
                    "от 60 кВт": ("gte", 60),
                    "от 100 кВт": ("gte", 100),
                },
            ),
            ProfileField(
                "ventilation",
                "Вентиляция",
                "text",
                {"Приточно-вытяжная": ("eq", "supply_exhaust"), "Любая": None},
            ),
            ProfileField(
                "ceiling_height_m",
                "Высота потолка, м",
                "number",
                {"от 3 м": ("gte", 3), "от 5 м": ("gte", 5)},
            ),
            ProfileField(
                "truck_access",
                "Подъезд грузовика",
                "boolean",
                {"Да": ("eq", True), "Любой": None},
            ),
        ),
    ),
)

DISTRICT_FILTER = ("district", "Район Саратова", "text")
