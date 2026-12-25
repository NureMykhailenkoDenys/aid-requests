"""Фабрика застосунку. Запуск: python -m uvicorn app.main:create_app --factory --host 127.0.0.1"""
import os
from pathlib import Path

from fastapi import FastAPI

from app.database import Database
from app.routes import router
from app.services import RequestService

DEFAULT_DB = Path(__file__).resolve().parent.parent / "data" / "app.db"


def create_app(db_path=None):
    """Тести передають db_path явно (tmp_path); інакше WAREHOUSE_DB або data/app.db."""
    db = Database(db_path or os.environ.get("WAREHOUSE_DB") or DEFAULT_DB)
    db.init()
    app = FastAPI(title="Облік запитів волонтерського складу")
    app.state.service = RequestService(db)
    app.include_router(router)
    return app
