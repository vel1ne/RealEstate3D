from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.dependencies import get_db
from app.models.site_data import SiteBuildingCard
from app.schemas.site_data import BuildingCard, OSMId

router = APIRouter(tags=["site data"])


@router.get("/buildings/{osm_id}", response_model=BuildingCard)
def get_building_card(osm_id: OSMId, db: Annotated[Session, Depends(get_db)]):
    record = db.get(SiteBuildingCard, osm_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Building card not found")
    return record.card
