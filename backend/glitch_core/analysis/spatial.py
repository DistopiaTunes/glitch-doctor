"""Análise espacial (ESCOPO 4.2): onde as cores aparecem e como se distribuem."""

from __future__ import annotations

import numpy as np
from scipy import ndimage

from glitch_core.analysis.common import luminance, shannon
from glitch_core.schemas import SpatialFeatures


def analyze_spatial(rgb: np.ndarray, labels: np.ndarray, grid: int = 8) -> SpatialFeatures:
    """rgb (H, W, 3) na resolução de trabalho; labels (H, W) = cluster da paleta RGB de cada pixel."""
    h, w = labels.shape
    k = int(labels.max()) + 1
    n = h * w

    # Ocupação: fração de cada célula da grade coberta por cada cluster.
    ys = np.minimum(np.arange(h) * grid // h, grid - 1)
    xs = np.minimum(np.arange(w) * grid // w, grid - 1)
    cell = (ys[:, None] * grid + xs[None, :]).ravel()
    counts = np.zeros((k, grid * grid))
    np.add.at(counts, (labels.ravel(), cell), 1)
    occupancy = counts / np.bincount(cell, minlength=grid * grid)[None, :]

    # Espalhamento: entropia da distribuição de cada cluster pelas células (1 = uniforme, 0 = uma célula).
    spread = [
        shannon(counts[i]) / np.log2(grid * grid) if counts[i].sum() else 0.0 for i in range(k)
    ]

    # Coerência: probabilidade de o vizinho (direita/abaixo) ter o mesmo cluster.
    h_coh = float((labels[:, 1:] == labels[:, :-1]).mean())
    v_coh = float((labels[1:, :] == labels[:-1, :]).mean())

    # Faixas: variância das médias das linhas vs. das colunas (+1 = faixas horizontais).
    lum = luminance(rgb)
    rv, cv = lum.mean(axis=1).var(), lum.mean(axis=0).var()

    # Fragmentação: componentes conexos (4-vizinhança) de cada cluster.
    small = max(1, int(0.001 * n))
    n_comp, small_px = 0, 0
    for i in range(k):
        lab, c = ndimage.label(labels == i)
        if c:
            sizes = np.bincount(lab.ravel())[1:]
            n_comp += c
            small_px += int(sizes[sizes < small].sum())

    return SpatialFeatures(
        grid=grid,
        occupancy=occupancy.round(4).reshape(k, grid, grid).tolist(),
        cluster_spread=[round(float(s), 4) for s in spread],
        horizontal_coherence=h_coh,
        vertical_coherence=v_coh,
        coherence_anisotropy=(h_coh - v_coh) / (h_coh + v_coh) if h_coh + v_coh else 0.0,
        band_orientation=float((rv - cv) / (rv + cv)) if rv + cv > 1e-12 else 0.0,
        components_per_10k=n_comp / n * 1e4,
        fragmented_fraction=small_px / n,
        work_size=(w, h),
    )
