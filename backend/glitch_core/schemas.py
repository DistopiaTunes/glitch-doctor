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


# ---------------------------------------------------------------------------
# Análise completa (fase 1): seções 4.2–4.4 do ESCOPO
# ---------------------------------------------------------------------------

class SpatialFeatures(BaseModel):
    grid: int
    occupancy: list[list[list[float]]] = Field(
        description="[cluster][linha][coluna]: fração da célula coberta pelo cluster (paleta RGB)"
    )
    cluster_spread: list[float] = Field(description="Por cluster: 1 = espalhado por toda a imagem, 0 = concentrado")
    horizontal_coherence: float = Field(description="P(vizinho à direita tem o mesmo cluster)")
    vertical_coherence: float = Field(description="P(vizinho abaixo tem o mesmo cluster)")
    coherence_anisotropy: float = Field(description="+1 = continuidade horizontal, -1 = vertical")
    band_orientation: float = Field(description="+1 = faixas horizontais, -1 = verticais (variância linhas × colunas)")
    components_per_10k: float = Field(description="Componentes conexos de cor por 10 mil pixels")
    fragmented_fraction: float = Field(description="Fração dos pixels em fragmentos < 0,1% da imagem")
    work_size: tuple[int, int] = Field(description="(largura, altura) da resolução de trabalho")


class StructuralFeatures(BaseModel):
    edge_orientation_hist: list[float] = Field(description="Energia de bordas por direção, 12 faixas de 15° (0° = horizontal)")
    edge_orientation_index: float = Field(description="+1 = bordas horizontais, -1 = verticais")
    edge_density: float = Field(description="Fração de pixels de borda (Canny)")
    blockiness_8: float = Field(description="Grade de blocos 8×8: 1 = ausente, >1 = presente")
    blockiness_16: float = Field(description="Grade de blocos 16×16: 1 = ausente, >1 = presente")
    repetition_strength: float = Field(description="Autossimilaridade por translação: pico secundário da autocorrelação 2D (0–1)")
    repetition_lag: tuple[int, int] = Field(description="(dx, dy) do pico de repetição, em pixels de trabalho")
    channel_shift_r: tuple[float, float] = Field(description="(dx, dy) do canal R em relação ao G, px nativos")
    channel_shift_b: tuple[float, float] = Field(description="(dx, dy) do canal B em relação ao G, px nativos")
    channel_misalignment: float = Field(description="Maior deslocamento entre canais (px), aberração cromática")


class StatisticalFeatures(BaseModel):
    luminance_entropy: float = Field(description="Entropia de Shannon da luminância, 0–1")
    channel_entropy: list[float] = Field(description="Entropia por canal R, G, B, 0–1")
    palette_entropy: float = Field(description="Entropia da distribuição entre clusters, 0–1 (1 = equilibrada)")
    local_entropy_mean: float = Field(description="Entropia local média (disco r=4), 0–1")
    local_entropy_std: float
    spectral_bands: dict[str, float] = Field(description="Fração da potência em baixa/média/alta frequência")
    spectral_angle_hist: list[float] = Field(description="Potência espectral por ângulo, 12 faixas de 15°")
    spectral_orientation_index: float = Field(description="+1 = estruturas horizontais, -1 = verticais (FFT)")
    periodicity_peak: float = Field(description="log10 do pico espectral / mediana: periodicidade")


class FullAnalysis(BaseModel):
    schema_version: str
    analysis_version: str
    chromatic: ChromaticAnalysis
    spatial: SpatialFeatures
    structural: StructuralFeatures
    statistical: StatisticalFeatures
    artifacts: list[str] = Field(default_factory=list, description="Arquivos auxiliares gerados (PNG/JSON)")
