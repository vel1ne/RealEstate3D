"""Пути проекта. Все расчёты ML живут в папке ml/, дороги берутся у дата-инженера (только чтение)."""
import os
import sys
from pathlib import Path

ML = Path(__file__).resolve().parents[1]
REPO = ML.parent
DE_SCRIPTS = REPO / "data_engineering" / "scripts"
sys.path.insert(0, str(DE_SCRIPTS))
from data_paths import CACHE, GKO_BUILDINGS, OSM, OSM_BUILDINGS, PROCESSED  # noqa: E402

# база дорог дата-инженера (data_engineering) — читаем, не меняем
DE_SQLITE = Path(os.environ.get("WAREHOUSE_ROADS_SQLITE",
                                PROCESSED / "saratov_roads.sqlite"))

CONFIG = ML / "config" / "warehouse_config.json"
MODELS = ML / "models"        # обученные модели (в git не попадают)
OUT = ML / "out"              # карта, Excel, отчёты (в git не попадают)

for p in (MODELS, OUT):
    p.mkdir(parents=True, exist_ok=True)
