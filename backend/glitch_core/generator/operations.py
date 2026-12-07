"""Implementação canônica das operações do gerador.

Cada operação recebe RGB float32 (H, W, 3) em [0, 1] e um gerador aleatório próprio, e devolve
um novo array do mesmo shape. Nenhuma operação altera a entrada.
"""

from __future__ import annotations

import io

import numpy as np
from PIL import Image, ImageFile
from skimage.color import rgb2hsv

from glitch_core.analysis.common import luminance
from glitch_core.generator import schemas as S

VERTICES = np.array(
    [[0, 0, 0], [1, 0, 0], [0, 1, 0], [0, 0, 1], [0, 1, 1], [1, 0, 1], [1, 1, 0], [1, 1, 1]],
    dtype=np.float32,
)


def channel_shift(img: np.ndarray, p: S.ChannelShift, rng: np.random.Generator, notes: list[str]) -> np.ndarray:
    out = img.copy()
    for c, (dx, dy) in enumerate(((p.r_dx, p.r_dy), (p.g_dx, p.g_dy), (p.b_dx, p.b_dy))):
        out[..., c] = np.roll(img[..., c], (dy, dx), axis=(0, 1))
    return out


def scanlines(img: np.ndarray, p: S.Scanlines, rng: np.random.Generator, notes: list[str]) -> np.ndarray:
    out = img if p.orientation == "horizontal" else img.transpose(1, 0, 2)
    out = out.copy()
    h, w = out.shape[:2]
    y = 0
    while y < h:
        band = int(rng.integers(1, p.max_height + 1))
        if rng.random() < p.density:
            shift = int(rng.choice((-1, 1)) * rng.random() * p.max_shift * w)
            out[y:y + band] = np.roll(out[y:y + band], shift, axis=1)
        y += band
    return out if p.orientation == "horizontal" else out.transpose(1, 0, 2)


def block_shift(img: np.ndarray, p: S.BlockShift, rng: np.random.Generator, notes: list[str]) -> np.ndarray:
    out = img.copy()
    h, w = img.shape[:2]
    bs = p.block_size
    ny, nx = max(1, h // bs), max(1, w // bs)
    n_blocks = int(round(p.amount * ny * nx))
    for _ in range(n_blocks):
        by, bx = int(rng.integers(0, ny)) * bs, int(rng.integers(0, nx)) * bs
        bw = min(w - bx, bs * int(rng.integers(1, p.max_run + 1)))
        if rng.random() < p.color_fraction:
            out[by:by + bs, bx:bx + bw] = VERTICES[rng.integers(0, 8)]
        else:
            off = int(rng.choice((-1, 1)) * rng.random() * p.max_offset * w)
            sx = int(np.clip(bx + off, 0, w - bw))
            out[by:by + bs, bx:bx + bw] = img[by:by + bs, sx:sx + bw]
    return out


def _sort_key(img: np.ndarray, key: str) -> np.ndarray:
    if key == "luminance":
        return luminance(img)
    hsv = rgb2hsv(img)
    return hsv[..., 0] if key == "hue" else hsv[..., 1]


def pixel_sort(img: np.ndarray, p: S.PixelSort, rng: np.random.Generator, notes: list[str]) -> np.ndarray:
    work = img if p.direction == "horizontal" else img.transpose(1, 0, 2)
    h, w = work.shape[:2]
    key = _sort_key(work, p.key)
    lo, hi = min(p.low, p.high), max(p.low, p.high)
    mask = (key >= lo) & (key <= hi)

    # Grupos: cada pixel fora da máscara é um grupo próprio; cada intervalo contínuo na máscara
    # (dentro da linha) é um grupo. Ordenar por (grupo, chave) ordena só dentro dos intervalos.
    prev = np.zeros_like(mask)
    prev[:, 1:] = mask[:, :-1]
    new_group = ~mask | (mask & ~prev)
    group = np.cumsum(new_group.ravel())
    k = key.ravel() * (-1 if p.reverse else 1)
    order = np.lexsort((k, group))
    out = work.reshape(-1, 3)[order].reshape(h, w, 3)
    return out if p.direction == "horizontal" else out.transpose(1, 0, 2)


def _hex_to_rgb(colors: list[str]) -> np.ndarray:
    return np.array([[int(c.lstrip("#")[i:i + 2], 16) / 255 for i in (0, 2, 4)] for c in colors], dtype=np.float32)


def quantize(img: np.ndarray, p: S.Quantize, rng: np.random.Generator, notes: list[str]) -> np.ndarray:
    palette = VERTICES
    if p.palette == "custom":
        if p.colors:
            palette = _hex_to_rgb(p.colors)
        else:
            notes.append("quantize: paleta custom vazia, usando vértices RGB")
    flat = img.reshape(-1, 3)
    idx = ((flat[:, None, :] - palette[None]) ** 2).sum(-1).argmin(1)
    q = palette[idx].reshape(img.shape)
    return (p.mix * q + (1 - p.mix) * img).astype(np.float32)


def noise(img: np.ndarray, p: S.Noise, rng: np.random.Generator, notes: list[str]) -> np.ndarray:
    h, w = img.shape[:2]
    if p.mode == "gaussian":
        shape = (h, w, 1) if p.monochrome else (h, w, 3)
        out = img + rng.normal(0, p.amount * 0.5, shape).astype(np.float32)
    else:
        out = img.copy()
        hit = rng.random((h, w)) < p.amount * 0.5
        if p.monochrome:
            out[hit] = rng.integers(0, 2, (int(hit.sum()), 1)).astype(np.float32)
        else:
            out[hit] = VERTICES[rng.integers(0, 8, int(hit.sum()))]
    return np.clip(out, 0, 1).astype(np.float32)


def _jpeg_scan_start(data: bytes) -> int:
    """Posição do primeiro byte de dados de imagem após o marcador SOS (FF DA)."""
    i = data.find(b"\xff\xda")
    if i < 0:
        return len(data) // 2
    seg_len = int.from_bytes(data[i + 2:i + 4], "big")
    return i + 2 + seg_len


def databend(img: np.ndarray, p: S.Databend, rng: np.random.Generator, notes: list[str]) -> np.ndarray:
    h, w = img.shape[:2]
    buf = io.BytesIO()
    Image.fromarray((np.clip(img, 0, 1) * 255).round().astype(np.uint8)).save(buf, "JPEG", quality=p.quality)
    clean = buf.getvalue()
    start = _jpeg_scan_start(clean)  # preserva os cabeçalhos; os 2 últimos bytes (EOI) também
    last_error: Exception | None = None

    previous = ImageFile.LOAD_TRUNCATED_IMAGES
    ImageFile.LOAD_TRUNCATED_IMAGES = True
    try:
        for attempt in range(1, 11):
            data = bytearray(clean)
            for _ in range(p.corruptions):
                pos = int(rng.integers(start, max(start + 1, len(data) - 2)))
                if p.mode == "replace":
                    data[pos] = int(rng.integers(0, 255))  # nunca 0xFF: evita criar marcadores
                elif p.mode == "insert":
                    data.insert(pos, int(rng.integers(0, 255)))
                elif len(data) - 2 > start + 1:
                    del data[pos]
            try:
                with Image.open(io.BytesIO(bytes(data))) as im:
                    im.load()
                    out = im.convert("RGB")
                if out.size != (w, h):
                    out = out.resize((w, h))
                if attempt > 1:
                    notes.append(f"databend: decodificado na tentativa {attempt}")
                return np.asarray(out, dtype=np.float32) / 255.0
            except Exception as exc:  # o decodificador pode recusar o arquivo corrompido
                last_error = exc
        notes.append(f"databend: 10 tentativas falharam ({last_error}); imagem mantida")
        return img.copy()
    finally:
        ImageFile.LOAD_TRUNCATED_IMAGES = previous


OPERATIONS = {
    "channel_shift": channel_shift,
    "scanlines": scanlines,
    "block_shift": block_shift,
    "pixel_sort": pixel_sort,
    "quantize": quantize,
    "noise": noise,
    "databend": databend,
}
