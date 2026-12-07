"""Comparação de paletas, usada para validar o Python contra os resultados em R de 2023.

As paletas são pareadas cluster a cluster pelo algoritmo húngaro, minimizando a soma de
ΔE2000 (diferença perceptual em CIELAB). ΔE2000 ≈ 2.3 é a diferença mínima perceptível.
"""

from __future__ import annotations

import csv
from pathlib import Path

import numpy as np
from pydantic import BaseModel
from scipy.optimize import linear_sum_assignment
from skimage.color import deltaE_ciede2000, rgb2lab

from glitch_core.schemas import Palette


class MatchedPair(BaseModel):
    reference_hex: str
    candidate_hex: str
    delta_e: float
    reference_proportion: float | None
    candidate_proportion: float | None


class PaletteComparison(BaseModel):
    pairs: list[MatchedPair]
    mean_delta_e: float
    max_delta_e: float
    weighted_delta_e: float | None
    tolerance: float
    passed: bool


def _hex(rgb: np.ndarray) -> str:
    return "#{:02x}{:02x}{:02x}".format(*(int(round(c * 255)) for c in rgb))


def read_palette_csv(path: str | Path) -> tuple[np.ndarray, np.ndarray | None]:
    """Lê uma paleta exportada do R: colunas R, G, B e, opcionalmente, Pct (sem diferenciar maiúsculas).

    Aceita escala 0–1 ou 0–255 (detectada automaticamente).
    """
    with open(path, newline="", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    if not rows:
        raise ValueError(f"CSV vazio: {path}")
    keys = {k.strip().strip('"').lower(): k for k in rows[0]}
    missing = {"r", "g", "b"} - keys.keys()
    if missing:
        raise ValueError(f"Colunas ausentes em {path}: {sorted(missing)}")
    rgb = np.array([[float(r[keys[c]]) for c in "rgb"] for r in rows])
    if rgb.max() > 1.0:
        rgb = rgb / 255.0
    pct = None
    for name in ("pct", "proportion", "size"):
        if name in keys:
            pct = np.array([float(r[keys[name]]) for r in rows])
            pct = pct / pct.sum()
            break
    return rgb, pct


def compare_palettes(
    ref_rgb: np.ndarray,
    cand_rgb: np.ndarray,
    ref_pct: np.ndarray | None = None,
    cand_pct: np.ndarray | None = None,
    tolerance: float = 5.0,
) -> PaletteComparison:
    """Pareia e compara duas paletas RGB (N, 3) em [0, 1]."""
    ref_lab = rgb2lab(ref_rgb.reshape(-1, 1, 3)).reshape(-1, 3)
    cand_lab = rgb2lab(cand_rgb.reshape(-1, 1, 3)).reshape(-1, 3)
    cost = deltaE_ciede2000(ref_lab[:, None, :], cand_lab[None, :, :])
    rows, cols = linear_sum_assignment(cost)

    pairs = [
        MatchedPair(
            reference_hex=_hex(ref_rgb[i]),
            candidate_hex=_hex(cand_rgb[j]),
            delta_e=float(cost[i, j]),
            reference_proportion=None if ref_pct is None else float(ref_pct[i]),
            candidate_proportion=None if cand_pct is None else float(cand_pct[j]),
        )
        for i, j in zip(rows, cols)
    ]
    des = np.array([p.delta_e for p in pairs])
    weighted = None
    if ref_pct is not None:
        w = ref_pct[rows]
        weighted = float(np.average(des, weights=w))
    mean = float(des.mean())
    return PaletteComparison(
        pairs=sorted(pairs, key=lambda p: -(p.reference_proportion or 0)),
        mean_delta_e=mean,
        max_delta_e=float(des.max()),
        weighted_delta_e=weighted,
        tolerance=tolerance,
        passed=(weighted if weighted is not None else mean) <= tolerance,
    )


def palette_arrays(pal: Palette) -> tuple[np.ndarray, np.ndarray]:
    return (
        np.array([c.rgb for c in pal.clusters]),
        np.array([c.proportion for c in pal.clusters]),
    )
