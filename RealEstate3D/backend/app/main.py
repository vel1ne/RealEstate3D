from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.api.routers.admin_property_filters import (
    router as admin_property_filters_router,
)
from app.api.routers.admin_property_types import router as admin_property_types_router
from app.api.routers.locabiz import router as locabiz_router
from app.api.routers.map_recommendations import router as map_recommendations_router
from app.api.routers.properties import router as properties_router
from app.api.routers.property_types import router as property_types_router
from app.api.routers.recommendations import router as recommendations_router
from app.api.routers.site_data import router as site_data_router
from app.core.config import settings
from app.db.session import engine

app = FastAPI(title="RealEstate3D API", version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_methods=["GET", "POST", "PATCH", "DELETE"],
    allow_headers=["Authorization", "Content-Type"],
)


@app.get("/")
async def root():
    return {"message": "RealEstate3D API"}


@app.get("/health/db")
def check_database():
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))

        return {"database": "connected"}

    except SQLAlchemyError as exc:
        raise HTTPException(
            status_code=503,
            detail="Database connection failed",
        ) from exc


app.include_router(
    admin_property_types_router,
    prefix="/api/v1",
)
app.include_router(
    property_types_router,
    prefix="/api/v1",
)
app.include_router(
    admin_property_filters_router,
    prefix="/api/v1",
)
app.include_router(properties_router, prefix="/api/v1")
app.include_router(recommendations_router, prefix="/api/v1")
app.include_router(locabiz_router, prefix="/api/v1")
app.include_router(site_data_router, prefix="/api/v1")
app.include_router(map_recommendations_router)
