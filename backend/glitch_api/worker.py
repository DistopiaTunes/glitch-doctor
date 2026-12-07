"""Worker arq. Uso: `arq glitch_api.worker.WorkerSettings` (requer GLITCH_REDIS_URL)."""

from __future__ import annotations

import asyncio

from arq.connections import RedisSettings

from glitch_api.config import get_settings
from glitch_api.db import init_db
from glitch_api.jobs import run_job


async def run(ctx, job_id: str) -> None:
    await asyncio.to_thread(run_job, job_id)


async def startup(ctx) -> None:
    init_db()


class WorkerSettings:
    functions = [run]
    on_startup = startup
    redis_settings = RedisSettings.from_dsn(get_settings().redis_url or "redis://localhost:6379")
    max_jobs = 1          # GPU/CPU pesados: um job por vez
    job_timeout = 3600
