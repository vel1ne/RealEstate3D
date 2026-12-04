"""Shared paths for source data, intermediate datasets and local caches."""
from pathlib import Path

DATA_ENGINEERING = Path(__file__).resolve().parents[1]
DATA = DATA_ENGINEERING / "data"
RAW = DATA / "raw"
STAGING = DATA / "staging"
PROCESSED = DATA / "processed"
CACHE = DATA / "cache"
MANUAL = DATA / "manual"
OSM = RAW / "osm"
OSM_BUILDINGS = STAGING / "osm" / "buildings.json"
GKO_BUILDINGS = STAGING / "gko" / "saratov_buildings_gko.json"
