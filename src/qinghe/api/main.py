"""FastAPI 应用入口。"""

from __future__ import annotations

import asyncio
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
    app.state.area_km2 = 2000.0
    app.state.dt_hours = settings.dt_hours
    app.state.warning_level = None
    app.state.guarantee_level = None
    app.state.scenarios = []

    # 自动导入：raw 目录存在官方数据包且数据库为空时，启动即入库
    raw_dir = Path(settings.raw_dir)
    if (raw_dir / "events_index.csv").exists():
        from ..db import repository as repo
        from ..db.database import get_session
        from .routers.data import apply_basin_state, import_package
        try:
            with get_session() as db:
                if not repo.list_events(db):
                    pkg, imported, _ = import_package(db, str(raw_dir))
                    apply_basin_state(app.state, pkg)
                    print(f"[auto-import] 已自动导入 {imported} 场洪水: {raw_dir}")
        except Exception as exc:  # 自动导入失败不阻断启动，可手动导入
            print(f"[auto-import] 自动导入失败（可在 Web 界面手动导入）: {exc}")

    # 定时起报（M2）：间隔由 QINGHE_SCHEDULE_HOURS 配置，0 表示禁用
    stop_event = asyncio.Event()
    schedule_task = None
    if settings.schedule_hours > 0:
        from ..services import scheduler
        schedule_task = asyncio.create_task(
            scheduler.scheduled_loop(app.state, settings.schedule_hours, stop_event)
        )

    yield

    # 关闭时停止定时起报
    if schedule_task is not None:
        stop_event.set()
        schedule_task.cancel()
        try:
            await schedule_task
        except (asyncio.CancelledError, Exception):
            pass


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
