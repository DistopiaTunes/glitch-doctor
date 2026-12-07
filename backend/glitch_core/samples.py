"""Imagens sintéticas para testes e notebooks, sem questões de direitos autorais.

NÃO são o gerador do projeto (fase 1): servem apenas como material de teste reprodutível.
"""

from __future__ import annotations

import numpy as np


def vertex_blocks(size: int = 256) -> np.ndarray:
    """Grade 4×2 com as 8 cores puras dos vértices do cubo RGB. Float [0, 1], (H, W, 3)."""
    colors = [
        (0, 0, 0), (1, 0, 0), (0, 1, 0), (0, 0, 1),
        (0, 1, 1), (1, 0, 1), (1, 1, 0), (1, 1, 1),
    ]
    h, w = size // 2, size // 4
    img = np.zeros((size, size, 3), dtype=np.float32)
    for i, c in enumerate(colors):
        r, col = divmod(i, 4)
        img[r * h:(r + 1) * h, col * w:(col + 1) * w] = c
    return img


def synthetic_glitch(seed: int = 0, size: tuple[int, int] = (384, 512)) -> np.ndarray:
    """Composição procedural com faixas, deslocamento de blocos e de canais. Float [0, 1]."""
    rng = np.random.default_rng(seed)
    h, w = size
    y, x = np.mgrid[0:h, 0:w] / np.array([h, w])[:, None, None]

    # Base: gradiente suave com uma forma, como uma "imagem de origem".
    base = np.stack([x, y, 1 - x * y], axis=-1)
    cy, cx, rad = rng.uniform(0.3, 0.7), rng.uniform(0.3, 0.7), rng.uniform(0.15, 0.3)
    disk = (y - cy) ** 2 + (x - cx) ** 2 < rad**2
    base[disk] = rng.uniform(0, 1, 3)

    img = base.copy()
    # Faixas horizontais deslocadas (interferência / scanline).
    for _ in range(rng.integers(6, 14)):
        y0 = rng.integers(0, h - 4)
        y1 = min(h, y0 + rng.integers(2, h // 8))
        img[y0:y1] = np.roll(img[y0:y1], rng.integers(-w // 3, w // 3), axis=1)
    # Blocos 16×16 substituídos por cores saturadas (macroblocos corrompidos).
    bs = 16
    for _ in range(rng.integers(10, 40)):
        by, bx = rng.integers(0, h // bs) * bs, rng.integers(0, w // bs) * bs
        bw = bs * rng.integers(1, 6)
        img[by:by + bs, bx:bx + bw] = rng.integers(0, 2, 3)
    # Deslocamento de canais RGB (aberração cromática).
    img[..., 0] = np.roll(img[..., 0], rng.integers(3, 12), axis=1)
    img[..., 2] = np.roll(img[..., 2], -rng.integers(3, 12), axis=1)
    return np.clip(img, 0, 1).astype(np.float32)


def to_uint8(img: np.ndarray) -> np.ndarray:
    return (np.clip(img, 0, 1) * 255).round().astype(np.uint8)
