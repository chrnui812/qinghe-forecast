"""应用配置（pydantic-settings，环境变量可覆盖）。"""

from __future__ import annotations

from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="QINGHE_", env_file=".env", extra="ignore")

    app_name: str = "青河流域洪水预报系统"
    data_dir: str = str(Path(__file__).resolve().parents[2] / "data")
    raw_dir: str = ""          # 留空则用 data/raw
    db_url: str = "sqlite:///qinghe.db"
    dt_hours: float = 6.0
    schedule_hours: float = 0.0  # 定时起报间隔（小时），0 表示禁用


settings = Settings()
if not settings.raw_dir:
    settings.raw_dir = str(Path(settings.data_dir) / "raw")
