"""Tarefas pesadas executadas pelos jobs. Usam apenas glitch_core + banco + storage."""

from __future__ import annotations

import json
from typing import Any, Callable

from sqlmodel import Session, select

from glitch_api import storage
from glitch_api.db import get_engine
from glitch_api.models import Analysis, Generation, Image
from glitch_core import ANALYSIS_VERSION
from glitch_core.analysis.full import analyze_image
from glitch_core.generator import generate, with_param
from glitch_core.generator.schemas import GeneratorParams
from glitch_core.io import load_rgb
from glitch_core.metrics import extract

ProgressFn = Callable[[float, str], None]


def _load(image: Image):
    return load_rgb(storage.image_path(image.sha256, image.ext))


def analyze_and_store(session: Session, image: Image, rgb=None, mask=None) -> Analysis:
    if rgb is None:
        rgb, mask = _load(image)
    row = Analysis(image_id=image.id, analysis_version=ANALYSIS_VERSION, features_json="{}", metrics_json="{}")
    session.add(row)
    session.flush()  # obtém o id para a pasta de artefatos
    full = analyze_image(
        rgb, mask,
        image_path=f"image:{image.id}",
        image_sha256=image.sha256,
        artifacts_dir=storage.analysis_dir(row.id),
    )
    data = full.model_dump(mode="json")
    row.features_json = json.dumps(data)
    row.metrics_json = json.dumps(extract(data))
    session.add(row)
    session.commit()
    session.refresh(row)
    return row


def store_generated(
    session: Session, img, info, params: GeneratorParams, source: Image,
    collection_id: int | None, origin: str, job_id: str,
) -> tuple[Image, bool]:
    """Grava a imagem gerada + registro de geração. Retorna (imagem, criada_agora)."""
    sha, ext, w, h = storage.save_array_png(img)
    existing = session.exec(select(Image).where(Image.sha256 == sha)).first()
    if existing:
        return existing, False
    image = Image(
        sha256=sha, ext=ext, width=w, height=h,
        collection_id=collection_id if collection_id is not None else source.collection_id,
        title=f"Gerada de #{source.id}",
        author="Glitch Doctor (gerador)",
        license="própria",
        process_category=info.process_category,
        origin=origin,
    )
    session.add(image)
    session.flush()
    session.add(Generation(
        image_id=image.id, source_image_id=source.id, params_json=params.model_dump_json(),
        seed=params.seed, generator_version=info.generator_version,
        notes_json=json.dumps(info.notes, ensure_ascii=False), job_id=job_id,
    ))
    session.commit()
    session.refresh(image)
    return image, True


def _latest_analysis(session: Session, image_id: int) -> Analysis | None:
    return session.exec(
        select(Analysis).where(Analysis.image_id == image_id).order_by(Analysis.id.desc())
    ).first()


# ---------------------------------------------------------------------------

def task_analyze(payload: dict[str, Any], progress: ProgressFn, job_id: str) -> dict:
    ids: list[int] = payload["image_ids"]
    done = []
    with Session(get_engine()) as s:
        for i, image_id in enumerate(ids):
            image = s.get(Image, image_id)
            if image is None:
                continue
            progress(i / len(ids), f"analisando {i + 1}/{len(ids)}")
            done.append({"image_id": image_id, "analysis_id": analyze_and_store(s, image).id})
    return {"analyses": done}


def task_generate(payload: dict[str, Any], progress: ProgressFn, job_id: str) -> dict:
    params = GeneratorParams.model_validate(payload["params"])
    with Session(get_engine()) as s:
        source = s.get(Image, payload["source_image_id"])
        if source is None:
            raise ValueError("Imagem de origem não encontrada")
        progress(0.1, "gerando")
        rgb, _ = _load(source)
        img, info = generate(rgb, params)
        image, created = store_generated(s, img, info, params, source, payload.get("collection_id"), "generated", job_id)
        progress(0.5, "analisando")
        analysis = _latest_analysis(s, image.id) if not created else None
        analysis = analysis or analyze_and_store(s, image)
        return {"image_id": image.id, "analysis_id": analysis.id, "notes": info.notes, "reused": not created}


def task_sweep(payload: dict[str, Any], progress: ProgressFn, job_id: str) -> dict:
    params = GeneratorParams.model_validate(payload["params"])
    op_index, field, values = payload["op_index"], payload["field"], payload["values"]
    points = []
    with Session(get_engine()) as s:
        source = s.get(Image, payload["source_image_id"])
        if source is None:
            raise ValueError("Imagem de origem não encontrada")
        source_id = source.id
        rgb, _ = _load(source)
        for i, value in enumerate(values):
            progress(i / len(values), f"{field} = {value} ({i + 1}/{len(values)})")
            p = with_param(params, op_index, field, value)
            img, info = generate(rgb, p)
            image, created = store_generated(s, img, info, p, source, payload.get("collection_id"), "sweep", job_id)
            analysis = (None if created else _latest_analysis(s, image.id)) or analyze_and_store(s, image)
            points.append({
                "value": value, "image_id": image.id, "analysis_id": analysis.id,
                "metrics": json.loads(analysis.metrics_json),
            })
    return {"op_index": op_index, "field": field, "source_image_id": source_id, "points": points}


TASKS: dict[str, Callable[[dict, ProgressFn, str], dict]] = {
    "analyze": task_analyze,
    "generate": task_generate,
    "sweep": task_sweep,
}
