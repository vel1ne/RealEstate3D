import logging
import sqlite3
from contextlib import closing
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException, Query

from app.core.config import settings

logger = logging.getLogger(__name__)
router = APIRouter(tags=["map"])
Profile = Literal["universal", "transit", "city"]
SCORE_COLUMNS = {
    "universal": "total_universal",
    "transit": "total_transit",
    "city": "total_city",
}


@router.get("/recommendations")
def map_recommendations(
    profile: Profile = "universal",
    limit: Annotated[int, Query(ge=1, le=1000)] = 200,
    min_score: Annotated[float, Query(ge=0, le=100)] = 0,
):
    result = {
        "type": "FeatureCollection",
        "profile": profile,
        "generated_at": None,
        "data_status": "not_loaded",
        "features": [],
    }
    path = settings.warehouse_results_path
    if not path.is_file():
        return result

    score_column = SCORE_COLUMNS[profile]
    try:
        with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as db:
            run = db.execute("SELECT created_at FROM wh_run LIMIT 1").fetchone()
            rows = db.execute(
                f"""SELECT osm_id, lon, lat, address, name, building_type, {score_column}
                    FROM wh_building_score
                    WHERE {score_column} BETWEEN ? AND 100 AND osm_id IS NOT NULL
                      AND lon BETWEEN -180 AND 180 AND lat BETWEEN -90 AND 90
                    ORDER BY {score_column} DESC, osm_id ASC
                    LIMIT ?""",
                (min_score, limit),
            ).fetchall()
    except sqlite3.Error as exc:
        logger.exception("Could not read warehouse model results")
        raise HTTPException(status_code=503, detail="Warehouse results unavailable") from exc

    return {
        **result,
        "generated_at": run[0] if run else None,
        "data_status": "ready",
        "features": [
            {
                "type": "Feature",
                "id": osm_id,
                "geometry": {"type": "Point", "coordinates": [lon, lat]},
                "properties": {
                    "osm_id": osm_id,
                    "address": address,
                    "name": name,
                    "building_type": building_type,
                    "score": score,
                },
            }
            for osm_id, lon, lat, address, name, building_type, score in rows
        ],
    }
