from secrets import compare_digest

from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.session import get_db
from app.repositories.property_filter import PropertyFilterRepository
from app.repositories.property_type import PropertyTypeRepository
from app.services.property_filter import PropertyFilterService
from app.services.property_type import PropertyTypeService

_bearer = HTTPBearer(auto_error=False)


def get_current_admin(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
) -> None:
    token = settings.admin_token
    if token is None or not token.get_secret_value():
        raise HTTPException(status_code=403, detail="Catalog writes are disabled")
    if not credentials or not compare_digest(
        credentials.credentials.encode(), token.get_secret_value().encode()
    ):
        raise HTTPException(
            status_code=401,
            detail="Admin access is required",
            headers={"WWW-Authenticate": "Bearer"},
        )


def get_property_type_service(
    db: Session = Depends(get_db),
) -> PropertyTypeService:
    repository = PropertyTypeRepository(db)
    return PropertyTypeService(repository)


def get_property_filter_service(
    db: Session = Depends(get_db),
) -> PropertyFilterService:
    filter_repository = PropertyFilterRepository(db)
    type_repository = PropertyTypeRepository(db)

    return PropertyFilterService(
        filter_repository=filter_repository,
        type_repository=type_repository,
    )
