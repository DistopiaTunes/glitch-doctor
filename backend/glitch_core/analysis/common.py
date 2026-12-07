"""Utilidades compartilhadas pelas análises."""

from __future__ import annotations

import numpy as np
from PIL import Image

# Resolução de trabalho para métricas espaciais/estruturais. Métricas que dependem de escala
# (componentes conexos, densidade de bordas) só são comparáveis na mesma resolução.
WORK_SIDE = 512
# Lado máximo para métricas que precisam de resolução nativa (grade de blocos, canais RGB).
NATIVE_MAX_SIDE = 2048

LUMA = np.array([0.2126, 0.7152, 0.0722])


def downscale(rgb: np.ndarray, max_side: int = WORK_SIDE) -> np.ndarray:
    h, w = rgb.shape[:2]
    s = max_side / max(h, w)
    if s >= 1:
        return rgb.astype(np.float32)
    im = Image.fromarray((np.clip(rgb, 0, 1) * 255).round().astype(np.uint8))
    im = im.resize((max(1, round(w * s)), max(1, round(h * s))), Image.Resampling.BOX)
    return np.asarray(im, dtype=np.float32) / 255.0


def center_crop(a: np.ndarray, max_side: int = NATIVE_MAX_SIDE) -> np.ndarray:
    """Recorte central sem reamostrar (preserva a grade de pixels original)."""
    h, w = a.shape[:2]
    y0, x0 = max(0, (h - max_side) // 2), max(0, (w - max_side) // 2)
    return a[y0:y0 + max_side, x0:x0 + max_side]


def luminance(rgb: np.ndarray) -> np.ndarray:
    return rgb @ LUMA


def assign_labels(rgb: np.ndarray, centers: np.ndarray) -> np.ndarray:
    """Rótulo do centróide mais próximo (RGB) para cada pixel de (H, W, 3)."""
    flat = rgb.reshape(-1, 3)
    d = ((flat[:, None, :] - centers[None, :, :]) ** 2).sum(-1)
    return d.argmin(1).reshape(rgb.shape[:2])


def shannon(counts: np.ndarray) -> float:
    p = counts[counts > 0] / counts.sum()
    return float(-(p * np.log2(p)).sum())
