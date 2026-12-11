from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.recommendation import RecommendationRequest, RecommendationResponse
from app.services.property import InvalidPropertyFilterError
from app.services.property_type import PropertyTypeNotFoundError
from app.services.recommendation import RecommendationService

router = APIRouter(tags=["Recommendations"])


@router.post("/recommendations", response_model=RecommendationResponse)
def recommend(
    request: RecommendationRequest, db: Session = Depends(get_db)
) -> RecommendationResponse:
    try:
        return RecommendationService(db).recommend(request)
    except PropertyTypeNotFoundError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    except InvalidPropertyFilterError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
