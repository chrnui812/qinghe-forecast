"""FastAPI 依赖注入。"""

from __future__ import annotations

from fastapi import Request

from ..db.database import get_session


def get_db():
    db = get_session()
    try:
        yield db
    finally:
        db.close()


def get_app_state(request: Request):
    return request.app.state
