from __future__ import annotations

import json
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import Session, select

from glitch_api.config import get_settings
from glitch_api.db import get_session
from glitch_api.jobs import create_job, dispatch
from glitch_api.models import Image, Job
from glitch_api.schemas import GenerateIn, JobOut, SweepIn

router = APIRouter()
SessionDep = Annotated[Session, Depends(get_session)]


def job_out(job: Job) -> JobOut:
    return JobOut(
        id=job.id, kind=job.kind, status=job.status, progress=job.progress, message=job.message,
        result=json.loads(job.result_json) if job.result_json else None,
        error=job.error, created_at=job.created_at, updated_at=job.updated_at,
    )


@router.get("/jobs", response_model=list[JobOut])
def list_jobs(session: SessionDep, limit: int = 30):
    return [job_out(j) for j in session.exec(select(Job).order_by(Job.created_at.desc()).limit(limit)).all()]


@router.get("/jobs/{job_id}", response_model=JobOut)
def get_job(job_id: str, session: SessionDep):
    job = session.get(Job, job_id)
    if job is None:
        raise HTTPException(404, "Job não encontrado")
    return job_out(job)


def _check_source(session: Session, image_id: int) -> None:
    if session.get(Image, image_id) is None:
        raise HTTPException(404, "Imagem de origem não encontrada")


@router.post("/generate", response_model=JobOut, status_code=202)
async def generate(body: GenerateIn, session: SessionDep):
    _check_source(session, body.source_image_id)
    if not body.params.operations:
        raise HTTPException(422, "Inclua ao menos uma operação")
    job = create_job(session, "generate", body.model_dump(mode="json"))
    await dispatch(job.id)
    session.refresh(job)
    return job_out(job)


@router.post("/sweep", response_model=JobOut, status_code=202)
async def sweep(body: SweepIn, session: SessionDep):
    _check_source(session, body.source_image_id)
    if len(body.values) > get_settings().max_sweep_steps:
        raise HTTPException(422, f"No máximo {get_settings().max_sweep_steps} valores por varredura")
    if body.field != "seed":
        if body.op_index >= len(body.params.operations):
            raise HTTPException(422, "op_index fora do intervalo")
        if body.field not in body.params.operations[body.op_index].model_fields:
            raise HTTPException(422, f"A operação {body.op_index} não tem o campo {body.field!r}")
    job = create_job(session, "sweep", body.model_dump(mode="json"))
    await dispatch(job.id)
    session.refresh(job)
    return job_out(job)
