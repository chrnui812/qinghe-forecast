"""数据库引擎与会话管理（SQLite + SQLAlchemy 2.0）。"""

from __future__ import annotations

from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker, Session


class Base(DeclarativeBase):
    pass


DEFAULT_DB_URL = "sqlite:///qinghe.db"


def make_engine(url: str | None = None):
    return create_engine(
        url or DEFAULT_DB_URL,
        connect_args={"check_same_thread": False},
        future=True,
    )


engine = make_engine()
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def init_db(url: str | None = None) -> None:
    """建表。"""
    from . import models  # noqa: F401  确保模型被注册

    if url is not None:
        global engine, SessionLocal
        engine = make_engine(url)
        SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    Base.metadata.create_all(engine)


def get_session() -> Session:
    return SessionLocal()
