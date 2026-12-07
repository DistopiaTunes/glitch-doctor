"""Contratos de dados (JSON) da análise. Compartilhados por CLI, notebooks e, na fase 1, pela API."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

RGB = tuple[float, float, float]


class ChromaticParams(BaseModel):
    k: int = Field(8, ge=1, description="Número de clusters (8, como na dissertação)")
    sample_size: int = Field(20000, ge=100, description="Pixels amostrados por imagem")
    seed: int = 0
    n_init: int = Field(10, ge=1, description="Reinicializações do K-means")
    exclude_lower: RGB | None = Field(
        None, description="Limite inferior (0–1) de pixels excluídos, como `lower` no colordistance"
    )
    exclude_upper: RGB | None = Field(
        None, description="Limite superior (0–1) de pixels excluídos, como `upper` no colordistance"
    )
    near_radius: float = Field(
        0.25, gt=0, description="Raio (no cubo RGB 0–1) para considerar um pixel 'próximo' de um vértice"
    )


class ImageInfo(BaseModel):
    path: str
    sha256: str
    width: int
    height: int
    valid_pixels: int = Field(description="Pixels após transparência e exclusão")
    excluded_pixels: int


class Cluster(BaseModel):
    rgb: RGB = Field(description="Centróide em RGB 0–1")
    rgb255: tuple[int, int, int]
    hex: str
    lab: RGB = Field(description="Centróide em CIELAB (D65)")
    proportion: float
    nearest_vertex: str
    vertex_distance: float = Field(description="Distância euclidiana (RGB 0–1) ao vértice mais próximo")


class Palette(BaseModel):
    color_space: Literal["rgb", "lab"] = Field(description="Espaço em que o K-means rodou")
    k: int
    clusters: list[Cluster] = Field(description="Ordenados por proporção, decrescente")
    vertex_proximity: float = Field(
        description="1 = centróides exatamente nos vértices; 0 = no centro do cubo (ponderado por proporção)"
    )


class VertexStats(BaseModel):
    """Proximidade aos vértices medida pixel a pixel (mais robusta que pelos centróides)."""

    proximity_index: float = Field(description="Média de 1 - d/d_max sobre os pixels amostrados")
    baseline_uniform: float = Field(description="Valor esperado do índice para cores uniformemente aleatórias")
    near_radius: float
    near_fraction: float = Field(description="Fração de pixels a até near_radius de algum vértice")
    distribution: dict[str, float] = Field(description="Fração de pixels por vértice mais próximo")
    near_distribution: dict[str, float] = Field(description="Fração de pixels próximos (raio) de cada vértice")


class GlobalColorStats(BaseModel):
    mean_saturation: float = Field(description="Saturação HSV média (0–1)")
    mean_chroma: float = Field(description="Croma CIELAB médio")
    colorfulness: float = Field(description="Métrica de Hasler & Süsstrunk (2003), escala 0–255")


class ChromaticAnalysis(BaseModel):
    schema_version: str
    analysis_version: str
    created_at: datetime
    image: ImageInfo
    params: ChromaticParams
    palette_rgb: Palette
    palette_lab: Palette
    pixel_vertex: VertexStats
    global_stats: GlobalColorStats
