
from fastapi import FastAPI

from app.core.config import settings

from sqlalchemy import text

from app.db.session import engine

app = FastAPI(
    title=settings.APP_NAME,
    description="Intelligent University Sports Ecosystem",
    version="1.0.0",
)


@app.get("/")
def root():
    return {
        "message": "Welcome to UniSport AI!",
        "status": "running",
    }


@app.get("/health")
def health_check():
    return {
        "status": "healthy",
        "application": settings.APP_NAME,
        "environment": settings.APP_ENV,
    }

@app.get("/health/db")
def database_health_check():
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))

        return {
            "status": "healthy",
            "database": "connected",
        }

    except Exception:
        return {
            "status": "unhealthy",
            "database": "disconnected",
        }