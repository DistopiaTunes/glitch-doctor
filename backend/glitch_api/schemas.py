"""Modelos de entrada/saída da API."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

from glitch_core.generator.schemas import GeneratorParams

Category = Literal["operacional", "manipulado", "sintetico", "desconhecido"]


class CollectionIn(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    description: str = ""


class CollectionOut(CollectionIn):
    id: int
    created_at: datetime
    image_count: int = 0


class ImagePatch(BaseModel):
    title: str | None = None
    author: str | None = None
    year: int | None = None
    source_url: str | None = None
    license: str | None = None
    rights_notes: str | None = None
    process_category: Category | None = None
    collection_id: int | None = None
    is_reference_holdout: bool | None = None


class ImageOut(BaseModel):
    id: int
    sha256: str
    width: int
    height: int
    collection_id: int | None
    title: str
    author: str
    year: int | None
    source_url: str
    license: str
    rights_notes: str
    process_category: str
    origin: str
    is_reference_holdout: bool
    created_at: datetime
    file_url: str
    thumb_url: str
    analysis_id: int | None = None
    metrics: dict[str, float] | None = None


class GenerationOut(BaseModel):
    source_image_id: int | None
    params: dict[str, Any]
    seed: int
    generator_version: str
    notes: list[str]
    created_at: datetime


class ImageDetail(ImageOut):
    generation: GenerationOut | None = None
    derived_count: int = 0


class AnalysisOut(BaseModel):
    id: int
    image_id: int
    analysis_version: str
    created_at: datetime
    metrics: dict[str, float]
    features: dict[str, Any]
    artifacts: dict[str, str] = Field(description="nome → URL")


class JobOut(BaseModel):
    id: str
    kind: str
    status: str
    progress: float
    message: str
    result: dict[str, Any] | None = None
    error: str | None = None
    created_at: datetime
    updated_at: datetime


class UploadResult(BaseModel):
    images: list[ImageOut]
    existing: list[int] = Field(description="ids de imagens que já existiam (mesmo sha256)")
    job_id: str | None


class GenerateIn(BaseModel):
    source_image_id: int
    params: GeneratorParams
    collection_id: int | None = None


class SweepIn(GenerateIn):
    op_index: int = Field(ge=0, description="Índice da operação a variar (ignorado se field = seed)")
    field: str
    values: list[float | int | str | bool] = Field(min_length=2)
