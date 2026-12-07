"""Leitura de imagens e amostragem de pixels."""

from __future__ import annotations

import hashlib
from pathlib import Path

import numpy as np
from PIL import Image

IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".bmp", ".gif", ".tif", ".tiff", ".webp"}


def sha256_file(path: str | Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load_rgb(path: str | Path) -> tuple[np.ndarray, np.ndarray]:
    """Carrega uma imagem como RGB float32 em [0, 1].

    Retorna (rgb, mask): rgb tem shape (H, W, 3); mask (H, W) é True para pixels
    válidos (pixels totalmente transparentes ficam de fora).
    """
    with Image.open(path) as im:
        im.load()
        if im.mode in ("RGBA", "LA") or (im.mode == "P" and "transparency" in im.info):
            rgba = np.asarray(im.convert("RGBA"), dtype=np.float32) / 255.0
            return rgba[..., :3], rgba[..., 3] > 0
        rgb = np.asarray(im.convert("RGB"), dtype=np.float32) / 255.0
    return rgb, np.ones(rgb.shape[:2], dtype=bool)


def exclusion_mask(
    rgb: np.ndarray,
    lower: tuple[float, float, float] | None,
    upper: tuple[float, float, float] | None,
) -> np.ndarray:
    """True para pixels que DEVEM ser excluídos (todos os canais em [lower, upper]).

    Reproduz a remoção de fundo do pacote R `colordistance` (argumentos lower/upper).
    """
    if lower is None or upper is None:
        return np.zeros(rgb.shape[:-1], dtype=bool)
    lo = np.asarray(lower, dtype=np.float32)
    hi = np.asarray(upper, dtype=np.float32)
    return np.all((rgb >= lo) & (rgb <= hi), axis=-1)


def sample_pixels(
    rgb: np.ndarray, mask: np.ndarray, n: int, seed: int
) -> np.ndarray:
    """Amostra até n pixels válidos (sem reposição), de forma reprodutível. Shape (n, 3)."""
    pixels = rgb[mask]
    if len(pixels) == 0:
        raise ValueError("Nenhum pixel válido após máscaras de transparência/exclusão.")
    if len(pixels) <= n:
        return pixels
    rng = np.random.default_rng(seed)
    idx = rng.choice(len(pixels), size=n, replace=False)
    return pixels[idx]


def find_images(paths: list[Path]) -> list[Path]:
    """Expande arquivos e diretórios (recursivo) em uma lista ordenada de imagens."""
    found: list[Path] = []
    for p in paths:
        if p.is_dir():
            found.extend(
                f for f in sorted(p.rglob("*")) if f.suffix.lower() in IMAGE_EXTENSIONS
            )
        elif p.suffix.lower() in IMAGE_EXTENSIONS:
            found.append(p)
    return found
