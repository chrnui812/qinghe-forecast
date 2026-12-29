"""FastAPI 应用入口。"""

from __future__ import annotations

import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles

from ..config import settings
from ..db.database import init_db
from .routers import audit, calibration, data, forecast, plans, product, results

WEB_DIR = Path(__file__).resolve().parent.parent / "web"


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db(settings.db_url)
    app.state.area_km2 = 1240.0
    app.state.dt_hours = settings.dt_hours
    app.state.warning_level = None

    # 若 raw 目录为空且有示例数据，则自动导入示例，保证开箱即用
    raw_dir = Path(settings.raw_dir)
    if not (raw_dir / "basin.json").exists():
        sample_dir = Path(settings.data_dir) / "sample"
        if (sample_dir / "basin.json").exists():
            app.state.default_source = str(sample_dir)
    yield


def create_app() -> FastAPI:
    app = FastAPI(
        title=settings.app_name,
        version="0.1.0",
        description="青河流域洪水预报系统 —— 新安江模型引擎 + 预报工作台（领域软件工程大作业）",
        lifespan=lifespan,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_methods=["*"],
        allow_headers=["*"],
    )

    for r in (data.router, forecast.router, results.router, product.router, plans.router, audit.router, calibration.router):
        app.include_router(r)

    # 前端预报工作台
    static_dir = WEB_DIR / "static"
    if static_dir.exists():
        app.mount("/static", StaticFiles(directory=str(static_dir)), name="static")

    @app.get("/", include_in_schema=False)
    def index():
        return RedirectResponse(url="/static/index.html")

    @app.get("/health", tags=["系统"])
    def health():
        return {"status": "ok", "app": settings.app_name}

    return app


app = create_app()
