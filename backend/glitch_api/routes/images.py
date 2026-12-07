from __future__ import annotations

import csv
import io
import json
from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse, StreamingResponse
from sqlmodel import Session, func, select

from glitch_api import storage
from glitch_api.config import get_settings
from glitch_api.db import get_session
from glitch_api.jobs import create_job, dispatch
from glitch_api.models import PROCESS_CATEGORIES, Analysis, Collection, Generation, Image
from glitch_api.schemas import (
    AnalysisOut,
    CollectionIn,
    CollectionOut,
    GenerationOut,
    ImageDetail,
    ImageOut,
    ImagePatch,
    JobOut,
    UploadResult,
)
from glitch_api.routes.jobs import job_out
from glitch_core.metrics import CATALOG

router = APIRouter()
SessionDep = Annotated[Session, Depends(get_session)]


# ---------------------------------------------------------------------------
# Coleções
# ---------------------------------------------------------------------------

@router.get("/collections", response_model=list[CollectionOut])
def list_collections(session: SessionDep):
    counts = dict(session.exec(select(Image.collection_id, func.count()).where(Image.origin != "sweep").group_by(Image.collection_id)).all())
    return [
        CollectionOut(**_fields(c), image_count=counts.get(c.id, 0))
        for c in session.exec(select(Collection).order_by(Collection.id)).all()
    ]


@router.post("/collections", response_model=CollectionOut, status_code=201)
def create_collection(body: CollectionIn, session: SessionDep):
    c = Collection(**body.model_dump())
    session.add(c)
    session.commit()
    session.refresh(c)
    return CollectionOut(**_fields(c))


# ---------------------------------------------------------------------------
# Imagens
# ---------------------------------------------------------------------------

def _latest_analyses(session: Session, image_ids: list[int]) -> dict[int, Analysis]:
    if not image_ids:
        return {}
    sub = (
        select(Analysis.image_id, func.max(Analysis.id).label("mid"))
        .where(Analysis.image_id.in_(image_ids))
        .group_by(Analysis.image_id)
        .subquery()
    )
    rows = session.exec(select(Analysis).join(sub, Analysis.id == sub.c.mid)).all()
    return {a.image_id: a for a in rows}


def _fields(row) -> dict:
    """Atributos da linha via getattr: recarrega instâncias expiradas após commit (model_dump não)."""
    return {f: getattr(row, f) for f in type(row).model_fields}


def image_out(img: Image, analysis: Analysis | None, cls=ImageOut, **extra) -> ImageOut:
    return cls(
        **_fields(img),
        file_url=f"/api/images/{img.id}/file",
        thumb_url=f"/api/images/{img.id}/thumb",
        analysis_id=analysis.id if analysis else None,
        metrics=json.loads(analysis.metrics_json) if analysis else None,
        **extra,
    )


def _get_image(session: Session, image_id: int) -> Image:
    img = session.get(Image, image_id)
    if img is None:
        raise HTTPException(404, "Imagem não encontrada")
    return img


@router.get("/images", response_model=list[ImageOut])
def list_images(
    session: SessionDep,
    collection_id: int | None = None,
    category: str | None = None,
    origin: Annotated[list[str] | None, Query()] = None,
    limit: int = Query(200, le=1000),
    offset: int = 0,
):
    q = select(Image)
    if collection_id is not None:
        q = q.where(Image.collection_id == collection_id)
    if category:
        q = q.where(Image.process_category == category)
    q = q.where(Image.origin.in_(origin or ["upload", "generated"]))
    images = session.exec(q.order_by(Image.id.desc()).offset(offset).limit(limit)).all()
    latest = _latest_analyses(session, [i.id for i in images])
    return [image_out(i, latest.get(i.id)) for i in images]


@router.post("/images", response_model=UploadResult, status_code=201)
async def upload_images(
    session: SessionDep,
    files: Annotated[list[UploadFile], File()],
    process_category: Annotated[str, Form()],
    author: Annotated[str, Form()] = "desconhecido",
    license: Annotated[str, Form()] = "desconhecida",
    collection_id: Annotated[int | None, Form()] = None,
    title: Annotated[str, Form()] = "",
    year: Annotated[int | None, Form()] = None,
    source_url: Annotated[str, Form()] = "",
    rights_notes: Annotated[str, Form()] = "",
    is_reference_holdout: Annotated[bool, Form()] = False,
):
    """Envio com proveniência obrigatória (ESCOPO 7.1): categoria sempre; autor/licença podem ser 'desconhecido'."""
    if process_category not in PROCESS_CATEGORIES:
        raise HTTPException(422, f"process_category deve ser um de {PROCESS_CATEGORIES}")
    if collection_id is not None and session.get(Collection, collection_id) is None:
        raise HTTPException(404, "Coleção não encontrada")
    max_bytes = get_settings().max_upload_mb * 1024 * 1024

    created, existing = [], []
    for f in files:
        data = await f.read()
        if len(data) > max_bytes:
            raise HTTPException(413, f"{f.filename}: maior que {get_settings().max_upload_mb} MB")
        try:
            sha, ext, w, h = storage.save_image_bytes(data)
        except ValueError as exc:
            raise HTTPException(422, f"{f.filename}: {exc}") from exc
        dup = session.exec(select(Image).where(Image.sha256 == sha)).first()
        if dup:
            existing.append(dup.id)
            continue
        img = Image(
            sha256=sha, ext=ext, width=w, height=h, collection_id=collection_id,
            title=title or (f.filename or "").rsplit(".", 1)[0], author=author or "desconhecido",
            year=year, source_url=source_url, license=license or "desconhecida",
            rights_notes=rights_notes, process_category=process_category,
            origin="upload", is_reference_holdout=is_reference_holdout,
        )
        session.add(img)
        session.commit()
        session.refresh(img)
        created.append(img)

    job_id = None
    if created:
        job = create_job(session, "analyze", {"image_ids": [i.id for i in created]})
        job_id = job.id
        await dispatch(job.id)
    return UploadResult(images=[image_out(i, None) for i in created], existing=existing, job_id=job_id)


@router.get("/images/{image_id}", response_model=ImageDetail)
def get_image(image_id: int, session: SessionDep):
    img = _get_image(session, image_id)
    gen = session.exec(select(Generation).where(Generation.image_id == img.id)).first()
    derived = session.exec(select(func.count()).select_from(Generation).where(Generation.source_image_id == img.id)).one()
    generation = None
    if gen:
        generation = GenerationOut(
            source_image_id=gen.source_image_id, params=json.loads(gen.params_json), seed=gen.seed,
            generator_version=gen.generator_version, notes=json.loads(gen.notes_json), created_at=gen.created_at,
        )
    return image_out(img, _latest_analyses(session, [img.id]).get(img.id), ImageDetail,
                     generation=generation, derived_count=derived)


@router.patch("/images/{image_id}", response_model=ImageOut)
def patch_image(image_id: int, body: ImagePatch, session: SessionDep):
    img = _get_image(session, image_id)
    for k, v in body.model_dump(exclude_unset=True).items():
        setattr(img, k, v)
    session.add(img)
    session.commit()
    session.refresh(img)
    return image_out(img, _latest_analyses(session, [img.id]).get(img.id))


@router.delete("/images/{image_id}", status_code=204)
def delete_image(image_id: int, session: SessionDep):
    img = _get_image(session, image_id)
    analyses = session.exec(select(Analysis).where(Analysis.image_id == img.id)).all()
    for g in session.exec(select(Generation).where(Generation.source_image_id == img.id)).all():
        g.source_image_id = None  # gerações derivadas perdem a referência, mas os parâmetros ficam
        session.add(g)
    for g in session.exec(select(Generation).where(Generation.image_id == img.id)).all():
        session.delete(g)
    for a in analyses:
        session.delete(a)
    session.delete(img)
    session.commit()
    storage.delete_image_files(img.sha256, img.ext, [a.id for a in analyses])


@router.get("/images/{image_id}/file")
def image_file(image_id: int, session: SessionDep):
    img = _get_image(session, image_id)
    return FileResponse(storage.image_path(img.sha256, img.ext), headers={"Cache-Control": "public, max-age=31536000, immutable"})


@router.get("/images/{image_id}/thumb")
def image_thumb(image_id: int, session: SessionDep):
    img = _get_image(session, image_id)
    return FileResponse(storage.thumb_path(img.sha256), headers={"Cache-Control": "public, max-age=31536000, immutable"})


@router.post("/images/{image_id}/analyze", response_model=JobOut, status_code=202)
async def reanalyze(image_id: int, session: SessionDep):
    _get_image(session, image_id)
    job = create_job(session, "analyze", {"image_ids": [image_id]})
    await dispatch(job.id)
    session.refresh(job)
    return job_out(job)


# ---------------------------------------------------------------------------
# Análises
# ---------------------------------------------------------------------------

@router.get("/images/{image_id}/analysis", response_model=AnalysisOut)
def image_analysis(image_id: int, session: SessionDep):
    _get_image(session, image_id)
    a = _latest_analyses(session, [image_id]).get(image_id)
    if a is None:
        raise HTTPException(404, "Imagem ainda não analisada")
    return analysis_out(a)


@router.get("/analyses/{analysis_id}", response_model=AnalysisOut)
def get_analysis(analysis_id: int, session: SessionDep):
    a = session.get(Analysis, analysis_id)
    if a is None:
        raise HTTPException(404, "Análise não encontrada")
    return analysis_out(a)


def analysis_out(a: Analysis) -> AnalysisOut:
    features = json.loads(a.features_json)
    return AnalysisOut(
        id=a.id, image_id=a.image_id, analysis_version=a.analysis_version, created_at=a.created_at,
        metrics=json.loads(a.metrics_json), features=features,
        artifacts={n: f"/api/analyses/{a.id}/artifacts/{n}" for n in features.get("artifacts", [])},
    )


@router.get("/analyses/{analysis_id}/artifacts/{name}")
def analysis_artifact(analysis_id: int, name: str):
    base = storage.analysis_dir(analysis_id).resolve()
    path = (base / name).resolve()
    if path.parent != base or not path.is_file():
        raise HTTPException(404, "Artefato não encontrado")
    return FileResponse(path)


# ---------------------------------------------------------------------------
# Exportação
# ---------------------------------------------------------------------------

@router.get("/export/metrics.csv")
def export_metrics(session: SessionDep, collection_id: int | None = None, include_sweeps: bool = False):
    q = select(Image)
    if collection_id is not None:
        q = q.where(Image.collection_id == collection_id)
    if not include_sweeps:
        q = q.where(Image.origin != "sweep")
    images = session.exec(q.order_by(Image.id)).all()
    latest = _latest_analyses(session, [i.id for i in images])
    buf = io.StringIO()
    cols = ["id", "sha256", "title", "author", "year", "process_category", "origin",
            "is_reference_holdout", "collection_id", "analysis_version"] + [m.key for m in CATALOG]
    w = csv.DictWriter(buf, fieldnames=cols)
    w.writeheader()
    for i in images:
        a = latest.get(i.id)
        row = {c: getattr(i, c, "") for c in cols[:9]}
        row["analysis_version"] = a.analysis_version if a else ""
        row.update(json.loads(a.metrics_json) if a else {})
        w.writerow(row)
    return StreamingResponse(iter([buf.getvalue()]), media_type="text/csv",
                             headers={"Content-Disposition": "attachment; filename=glitch-metrics.csv"})
