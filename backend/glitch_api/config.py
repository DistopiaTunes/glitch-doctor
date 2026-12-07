from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    """Configuração via variáveis de ambiente com prefixo GLITCH_ (ex.: GLITCH_DATA_DIR)."""

    model_config = SettingsConfigDict(env_prefix="GLITCH_", env_file=".env", extra="ignore")

    data_dir: Path = ROOT / "data"
    database_url: str | None = None          # padrão: SQLite em data_dir/glitch.db
    redis_url: str | None = None             # se definido e job_mode=auto, usa arq + Redis
    job_mode: Literal["auto", "thread", "inline", "arq"] = "auto"
    frontend_dist: Path = ROOT / "frontend" / "dist"
    max_upload_mb: int = 50
    max_sweep_steps: int = 50

    @property
    def store_dir(self) -> Path:
        return self.data_dir / "store"

    @property
    def db_url(self) -> str:
        return self.database_url or f"sqlite:///{(self.data_dir / 'glitch.db').as_posix()}"

    @property
    def effective_job_mode(self) -> str:
        if self.job_mode != "auto":
            return self.job_mode
        return "arq" if self.redis_url else "thread"


@lru_cache
def get_settings() -> Settings:
    return Settings()
