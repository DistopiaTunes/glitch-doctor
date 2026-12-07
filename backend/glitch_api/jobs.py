"""Fila de jobs com três modos de execução.

- inline: executa na hora, dentro da requisição (testes)
- thread: executor local de 1 thread, sem dependências (padrão local)
- arq:    Redis + worker separado (`arq glitch_api.worker.WorkerSettings`), que pode rodar em
          outra máquina: é o caminho para o estágio C de hospedagem (ESCOPO 3.3)

Em todos os modos o estado do job fica no banco; o frontend consulta GET /api/jobs/{id}.
"""

from __future__ import annotations

import json
import logging
import traceback
from concurrent.futures import ThreadPoolExecutor
from typing import Any

from sqlmodel import Session

from glitch_api.config import get_settings
from glitch_api.db import get_engine
from glitch_api.models import Job, now

log = logging.getLogger("glitch.jobs")
_executor: ThreadPoolExecutor | None = None
_arq_pool = None


def create_job(session: Session, kind: str, payload: dict[str, Any]) -> Job:
    job = Job(kind=kind, payload_json=json.dumps(payload))
    session.add(job)
    session.commit()
    session.refresh(job)
    return job


async def dispatch(job_id: str) -> None:
    mode = get_settings().effective_job_mode
    if mode == "inline":
        run_job(job_id)
    elif mode == "thread":
        global _executor
        if _executor is None:
            _executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="glitch-job")
        _executor.submit(run_job, job_id)
    else:
        global _arq_pool
        if _arq_pool is None:
            from arq import create_pool
            from arq.connections import RedisSettings

            _arq_pool = await create_pool(RedisSettings.from_dsn(get_settings().redis_url))
        await _arq_pool.enqueue_job("run", job_id)


def update_job(job_id: str, **fields: Any) -> None:
    with Session(get_engine()) as s:
        job = s.get(Job, job_id)
        if job is None:
            return
        for k, v in fields.items():
            setattr(job, k, v)
        job.updated_at = now()
        s.add(job)
        s.commit()


class Progress:
    """Passado às tarefas para reportar andamento."""

    def __init__(self, job_id: str):
        self.job_id = job_id

    def __call__(self, fraction: float, message: str = "") -> None:
        update_job(self.job_id, progress=round(min(max(fraction, 0.0), 1.0), 4), message=message)


def run_job(job_id: str) -> None:
    from glitch_api.tasks import TASKS

    with Session(get_engine()) as s:
        job = s.get(Job, job_id)
        if job is None:
            log.error("job %s não encontrado", job_id)
            return
        kind, payload = job.kind, json.loads(job.payload_json)

    update_job(job_id, status="running", progress=0.0, message="iniciando")
    try:
        result = TASKS[kind](payload, Progress(job_id), job_id)
        update_job(job_id, status="done", progress=1.0, message="concluído", result_json=json.dumps(result))
    except Exception as exc:
        log.exception("job %s falhou", job_id)
        update_job(job_id, status="error", message=str(exc), error=traceback.format_exc())
