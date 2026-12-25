"""Фабрика застосунку. Запуск: python -m uvicorn app.main:create_app --factory --host 127.0.0.1"""
import json
import os
from pathlib import Path

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, Response

from app.database import Database
from app.routes import router
from app.services import Conflict, Forbidden, NotFound, RequestService
from app.triage import advisor_from_env

DEFAULT_DB = Path(__file__).resolve().parent.parent / "data" / "app.db"


def create_app(db_path=None, advisor=None):
    """Тести передають db_path і advisor явно; інакше WAREHOUSE_DB або data/app.db та змінні TRIAGE_*."""
    db = Database(db_path or os.environ.get("WAREHOUSE_DB") or DEFAULT_DB)
    db.init()
    app = FastAPI(title="Облік запитів волонтерського складу")
    app.state.service = RequestService(db)
    app.state.advisor = advisor or advisor_from_env()
    app.include_router(router)

    # відмови -> коди HTTP (docs/requirements.md, розділ 7)
    @app.exception_handler(RequestValidationError)
    def invalid(request, exc):
        # лише loc, msg і type за контрактом: значення клієнта у відповідь не повертається
        detail = [{k: e[k] for k in ("loc", "msg", "type")} for e in exc.errors()]
        return Response(json.dumps({"detail": detail}), 422, media_type="application/json")

    @app.exception_handler(NotFound)
    def not_found(request, exc):
        return JSONResponse({"detail": str(exc)}, 404)

    @app.exception_handler(Forbidden)
    def forbidden(request, exc):
        return JSONResponse({"detail": str(exc)}, 403)

    @app.exception_handler(Conflict)
    def conflict(request, exc):
        return JSONResponse({"detail": str(exc)}, 409)

    return app
