from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.locabiz import LocabizSearchRequest
from app.schemas.recommendation import RecommendationResponse
from app.services.locabiz import search_locabiz

router = APIRouter(prefix="/locabiz", tags=["Locabiz"])


@router.post("/search", response_model=RecommendationResponse)
def search(
    request: LocabizSearchRequest, db: Session = Depends(get_db)
) -> RecommendationResponse:
    return search_locabiz(db, request)
