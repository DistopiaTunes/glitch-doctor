"""Modelo de dados (ESCOPO 6). Embeddings e descrições entram na fase 2."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlmodel import Field, SQLModel

PROCESS_CATEGORIES = ("operacional", "manipulado", "sintetico", "desconhecido")
ORIGINS = ("upload", "generated", "sweep")


def now() -> datetime:
    return datetime.now(timezone.utc)


class Collection(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    name: str
    description: str = ""
    created_at: datetime = Field(default_factory=now)


class Image(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    sha256: str = Field(index=True, unique=True)
    ext: str
    width: int
    height: int
    collection_id: int | None = Field(default=None, foreign_key="collection.id", index=True)
    # Proveniência (obrigatória, mesmo que "desconhecido": ESCOPO 7.1)
    title: str = ""
    author: str = "desconhecido"
    year: int | None = None
    source_url: str = ""
    license: str = "desconhecida"
    rights_notes: str = ""
    process_category: str = Field(default="desconhecido", index=True)
    origin: str = Field(default="upload", index=True)
    is_reference_holdout: bool = False
    created_at: datetime = Field(default_factory=now)


class Generation(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    image_id: int = Field(foreign_key="image.id", index=True)
    source_image_id: int | None = Field(default=None, foreign_key="image.id")
    params_json: str
    seed: int
    generator_version: str
    notes_json: str = "[]"
    job_id: str | None = None
    created_at: datetime = Field(default_factory=now)


class Analysis(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    image_id: int = Field(foreign_key="image.id", index=True)
    analysis_version: str
    features_json: str
    metrics_json: str
    created_at: datetime = Field(default_factory=now)


class Job(SQLModel, table=True):
    id: str = Field(default_factory=lambda: uuid.uuid4().hex, primary_key=True)
    kind: str
    status: str = Field(default="queued", index=True)  # queued | running | done | error
    progress: float = 0.0
    message: str = ""
    payload_json: str = "{}"
    result_json: str | None = None
    error: str | None = None
    created_at: datetime = Field(default_factory=now)
    updated_at: datetime = Field(default_factory=now)
