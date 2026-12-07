"""Armazenamento em disco endereçado por conteúdo (sha256)."""

from __future__ import annotations

import hashlib
import io
import shutil
from pathlib import Path

import numpy as np
from PIL import Image as PILImage

from glitch_api.config import get_settings

THUMB_SIDE = 360
ALLOWED_FORMATS = {"PNG": "png", "JPEG": "jpg", "BMP": "bmp", "GIF": "gif", "TIFF": "tif", "WEBP": "webp"}


def _store() -> Path:
    return get_settings().store_dir


def image_path(sha: str, ext: str) -> Path:
    return _store() / "images" / sha[:2] / f"{sha}.{ext}"


def thumb_path(sha: str) -> Path:
    return _store() / "thumbs" / sha[:2] / f"{sha}.jpg"


def analysis_dir(analysis_id: int) -> Path:
    return _store() / "analyses" / str(analysis_id)


def save_image_bytes(data: bytes) -> tuple[str, str, int, int]:
    """Valida e grava a imagem. Retorna (sha256, ext, largura, altura)."""
    try:
        with PILImage.open(io.BytesIO(data)) as im:
            fmt = im.format
            im.verify()
        with PILImage.open(io.BytesIO(data)) as im:
            width, height = im.size
            ext = ALLOWED_FORMATS.get(fmt or "")
            if ext is None:
                raise ValueError(f"Formato não suportado: {fmt}")
            sha = hashlib.sha256(data).hexdigest()
            path = image_path(sha, ext)
            if not path.exists():
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(data)
            _write_thumb(im, sha)
    except PILImage.UnidentifiedImageError as exc:
        raise ValueError("Arquivo não é uma imagem válida") from exc
    return sha, ext, width, height


def save_array_png(img: np.ndarray) -> tuple[str, str, int, int]:
    buf = io.BytesIO()
    PILImage.fromarray((np.clip(img, 0, 1) * 255).round().astype(np.uint8)).save(buf, "PNG")
    return save_image_bytes(buf.getvalue())


def _write_thumb(im: PILImage.Image, sha: str) -> None:
    path = thumb_path(sha)
    if path.exists():
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    t = im.convert("RGB")
    t.thumbnail((THUMB_SIDE, THUMB_SIDE), PILImage.Resampling.LANCZOS)
    t.save(path, "JPEG", quality=88)


def delete_image_files(sha: str, ext: str, analysis_ids: list[int]) -> None:
    for p in (image_path(sha, ext), thumb_path(sha)):
        p.unlink(missing_ok=True)
    for aid in analysis_ids:
        shutil.rmtree(analysis_dir(aid), ignore_errors=True)
