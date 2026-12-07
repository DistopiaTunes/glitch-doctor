"""Análise cromática: K-means (RGB e CIELAB) e proximidade aos vértices do cubo RGB.

Corresponde à seção 4.1 do ESCOPO.md e é a linha de base da dissertação (2023), que usava
K-means com k=8 no R (pacote colordistance) e levantou a hipótese de que as cores
dominantes da glitch art tendem aos 8 vértices do cubo RGB.
"""

from __future__ import annotations

import math
import warnings
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
from skimage.color import lab2rgb, rgb2hsv, rgb2lab
from sklearn.cluster import KMeans
from sklearn.exceptions import ConvergenceWarning

from glitch_core import ANALYSIS_VERSION, SCHEMA_VERSION
from glitch_core.io import exclusion_mask, load_rgb, sample_pixels, sha256_file
from glitch_core.schemas import (
    ChromaticAnalysis,
    ChromaticParams,
    Cluster,
    GlobalColorStats,
    ImageInfo,
    Palette,
    VertexStats,
)

# Vértices do cubo RGB, indexados por (r, g, b) binário -> nome.
RGB_VERTICES: dict[tuple[int, int, int], str] = {
    (0, 0, 0): "preto",
    (1, 0, 0): "vermelho",
    (0, 1, 0): "verde",
    (0, 0, 1): "azul",
    (0, 1, 1): "ciano",
    (1, 0, 1): "magenta",
    (1, 1, 0): "amarelo",
    (1, 1, 1): "branco",
}
VERTEX_NAMES = list(RGB_VERTICES.values())

# Maior distância possível de um ponto do cubo até o vértice mais próximo (o centro).
MAX_VERTEX_DISTANCE = math.sqrt(3) / 2

# E[1 - d/d_max] para cores uniformemente distribuídas no cubo (Monte Carlo, 2·10^6 amostras).
# Um índice acima disso indica cores mais "puras" do que o acaso; abaixo, cores mais neutras.
UNIFORM_BASELINE = 0.4454


# ---------------------------------------------------------------------------
# Vértices
# ---------------------------------------------------------------------------

def nearest_vertex(points: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Para pontos RGB (N, 3) em [0, 1], retorna (vértice binário (N, 3), distância (N,))."""
    vertices = np.rint(np.clip(points, 0, 1)).astype(np.int8)
    dist = np.linalg.norm(points - vertices, axis=1)
    return vertices, dist


def vertex_name(v: np.ndarray) -> str:
    return RGB_VERTICES[(int(v[0]), int(v[1]), int(v[2]))]


def proximity(dist: np.ndarray, weights: np.ndarray | None = None) -> float:
    """Índice de proximidade aos vértices: 1 = sobre os vértices, 0 = no centro do cubo."""
    return float(1.0 - np.average(dist / MAX_VERTEX_DISTANCE, weights=weights))


def pixel_vertex_stats(pixels: np.ndarray, near_radius: float) -> VertexStats:
    vertices, dist = nearest_vertex(pixels)
    codes = vertices[:, 0] * 4 + vertices[:, 1] * 2 + vertices[:, 2]
    near = dist <= near_radius
    n = len(pixels)
    distribution, near_distribution = {}, {}
    for (r, g, b), name in RGB_VERTICES.items():
        sel = codes == (r * 4 + g * 2 + b)
        distribution[name] = float(sel.sum() / n)
        near_distribution[name] = float((sel & near).sum() / n)
    return VertexStats(
        proximity_index=proximity(dist),
        baseline_uniform=UNIFORM_BASELINE,
        near_radius=near_radius,
        near_fraction=float(near.mean()),
        distribution=distribution,
        near_distribution=near_distribution,
    )


# ---------------------------------------------------------------------------
# K-means
# ---------------------------------------------------------------------------

def _to_lab(rgb: np.ndarray) -> np.ndarray:
    return rgb2lab(rgb.reshape(-1, 1, 3)).reshape(-1, 3)


def _to_rgb(lab: np.ndarray) -> np.ndarray:
    return np.clip(lab2rgb(lab.reshape(-1, 1, 3)).reshape(-1, 3), 0, 1)


def kmeans_palette(
    pixels: np.ndarray, k: int, space: str, seed: int, n_init: int
) -> Palette:
    """K-means sobre pixels RGB (N, 3) em [0, 1], no espaço 'rgb' ou 'lab'."""
    X = _to_lab(pixels) if space == "lab" else pixels
    k_eff = min(k, len(np.unique(X, axis=0)))
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", ConvergenceWarning)
        km = KMeans(n_clusters=k_eff, n_init=n_init, random_state=seed).fit(X)

    counts = np.bincount(km.labels_, minlength=k_eff)
    if space == "lab":
        centers_lab = km.cluster_centers_
        centers_rgb = _to_rgb(centers_lab)
    else:
        centers_rgb = np.clip(km.cluster_centers_, 0, 1)
        centers_lab = _to_lab(centers_rgb)

    proportions = counts / counts.sum()
    vertices, dist = nearest_vertex(centers_rgb)
    order = np.argsort(-proportions, kind="stable")

    clusters = []
    for i in order:
        rgb = centers_rgb[i]
        rgb255 = tuple(int(round(c * 255)) for c in rgb)
        clusters.append(
            Cluster(
                rgb=tuple(float(c) for c in rgb),
                rgb255=rgb255,
                hex="#{:02x}{:02x}{:02x}".format(*rgb255),
                lab=tuple(float(c) for c in centers_lab[i]),
                proportion=float(proportions[i]),
                nearest_vertex=vertex_name(vertices[i]),
                vertex_distance=float(dist[i]),
            )
        )
    return Palette(
        color_space=space,
        k=k_eff,
        clusters=clusters,
        vertex_proximity=proximity(dist, weights=proportions),
    )


# ---------------------------------------------------------------------------
# Estatísticas globais
# ---------------------------------------------------------------------------

def global_color_stats(pixels: np.ndarray) -> GlobalColorStats:
    hsv = rgb2hsv(pixels.reshape(-1, 1, 3)).reshape(-1, 3)
    lab = _to_lab(pixels)
    chroma = np.hypot(lab[:, 1], lab[:, 2])
    # Hasler & Süsstrunk (2003), "Measuring colourfulness in natural images".
    p = pixels * 255.0
    rg = p[:, 0] - p[:, 1]
    yb = 0.5 * (p[:, 0] + p[:, 1]) - p[:, 2]
    colorfulness = math.hypot(rg.std(), yb.std()) + 0.3 * math.hypot(rg.mean(), yb.mean())
    return GlobalColorStats(
        mean_saturation=float(hsv[:, 1].mean()),
        mean_chroma=float(chroma.mean()),
        colorfulness=float(colorfulness),
    )


# ---------------------------------------------------------------------------
# Pontos de entrada
# ---------------------------------------------------------------------------

def analyze_chromatic(
    rgb: np.ndarray,
    mask: np.ndarray | None = None,
    params: ChromaticParams | None = None,
    image_path: str = "<array>",
    image_sha256: str = "",
) -> tuple[ChromaticAnalysis, np.ndarray]:
    """Analisa um array RGB (H, W, 3) em [0, 1].

    Retorna (análise, pixels amostrados); os pixels servem para os gráficos.
    """
    params = params or ChromaticParams()
    if mask is None:
        mask = np.ones(rgb.shape[:2], dtype=bool)
    excluded = exclusion_mask(rgb, params.exclude_lower, params.exclude_upper) & mask
    valid = mask & ~excluded

    pixels = sample_pixels(rgb, valid, params.sample_size, params.seed).astype(np.float64)

    analysis = ChromaticAnalysis(
        schema_version=SCHEMA_VERSION,
        analysis_version=ANALYSIS_VERSION,
        created_at=datetime.now(timezone.utc),
        image=ImageInfo(
            path=image_path,
            sha256=image_sha256,
            width=int(rgb.shape[1]),
            height=int(rgb.shape[0]),
            valid_pixels=int(valid.sum()),
            excluded_pixels=int(excluded.sum()),
        ),
        params=params,
        palette_rgb=kmeans_palette(pixels, params.k, "rgb", params.seed, params.n_init),
        palette_lab=kmeans_palette(pixels, params.k, "lab", params.seed, params.n_init),
        pixel_vertex=pixel_vertex_stats(pixels, params.near_radius),
        global_stats=global_color_stats(pixels),
    )
    return analysis, pixels


def analyze_file(
    path: str | Path, params: ChromaticParams | None = None
) -> tuple[ChromaticAnalysis, np.ndarray]:
    path = Path(path)
    rgb, mask = load_rgb(path)
    return analyze_chromatic(
        rgb, mask, params, image_path=str(path), image_sha256=sha256_file(path)
    )
