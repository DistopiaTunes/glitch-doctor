"""Implementação canônica das operações do gerador.

Cada operação recebe RGB float32 (H, W, 3) em [0, 1] e um gerador aleatório próprio, e devolve
um novo array do mesmo shape. Nenhuma operação altera a entrada.
"""

from __future__ import annotations

import io
import zlib
from collections.abc import Callable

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


def _decode_with_retries(
    make_corrupt: Callable[[], bytes], size: tuple[int, int], fallback: np.ndarray, name: str, notes: list[str]
) -> np.ndarray:
    """Corrompe e decodifica com o decodificador real (Pillow). Se ele recusar o arquivo, tenta de novo.

    Arquivos truncados são aceitos (a parte que falta fica cinza, como em qualquer visualizador).
    """
    last_error: Exception | None = None
    previous = ImageFile.LOAD_TRUNCATED_IMAGES
    ImageFile.LOAD_TRUNCATED_IMAGES = True
    try:
        for attempt in range(1, 11):
            data = make_corrupt()
            try:
                with Image.open(io.BytesIO(data)) as im:
                    im.load()
                    out = im.convert("RGB")
                if out.size != size:
                    out = out.resize(size)
                if attempt > 1:
                    notes.append(f"{name}: decodificado na tentativa {attempt}")
                return np.asarray(out, dtype=np.float32) / 255.0
            except Exception as exc:  # o decodificador pode recusar o arquivo corrompido
                last_error = exc
        notes.append(f"{name}: 10 tentativas falharam ({last_error}); imagem mantida")
        return fallback.copy()
    finally:
        ImageFile.LOAD_TRUNCATED_IMAGES = previous


def _corrupt_bytes(data: bytearray, lo: int, hi: int, n: int, mode: str, rng: np.random.Generator) -> None:
    """Corrompe n bytes em data[lo:hi] (hi exclusivo), no lugar."""
    for _ in range(n):
        pos = int(rng.integers(lo, max(lo + 1, hi)))
        if mode == "replace":
            data[pos] = int(rng.integers(0, 255))  # nunca 0xFF: evita criar marcadores JPEG
        elif mode == "insert":
            data.insert(pos, int(rng.integers(0, 255)))
            hi += 1
        elif hi > lo + 1:
            del data[pos]
            hi -= 1


def _jpeg_dqt_positions(data: bytes) -> list[int]:
    """Posições dos valores das tabelas de quantização (segmentos FF DB) antes do início da imagem."""
    pos, i, sos = [], 2, data.find(SOS_MARKER)
    while 0 <= i < (sos if sos > 0 else len(data)) - 4:
        if data[i] != 0xFF:
            break
        marker, seg = data[i + 1], int.from_bytes(data[i + 2:i + 4], "big")
        if marker == 0xDB:
            j, end = i + 4, i + 2 + seg
            while j < end:
                precision = data[j] >> 4
                n = 128 if precision else 64
                pos.extend(range(j + 1, min(j + 1 + n, end)))
                j += 1 + n
        i += 2 + seg
    return pos


def databend(img: np.ndarray, p: S.Databend, rng: np.random.Generator, notes: list[str]) -> np.ndarray:
    h, w = img.shape[:2]
    buf = io.BytesIO()
    kw = {"quality": p.quality}
    if p.progressive:
        kw["progressive"] = True
    if p.subsampling == "4:4:4":
        kw["subsampling"] = 0
    Image.fromarray((np.clip(img, 0, 1) * 255).round().astype(np.uint8)).save(buf, "JPEG", **kw)
    clean = buf.getvalue()
    start = _jpeg_scan_start(clean)  # preserva os cabeçalhos; os 2 últimos bytes (EOI) também
    tables = _jpeg_dqt_positions(clean) if p.target == "tables" else []

    def corrupt() -> bytes:
        data = bytearray(clean)
        if p.target == "tables" and tables:
            # Tabelas têm tamanho fixo: só substituição faz sentido (valor 0 é inválido no padrão).
            for _ in range(p.corruptions):
                data[tables[int(rng.integers(0, len(tables)))]] = int(rng.integers(1, 256))
        else:
            _corrupt_bytes(data, start, len(data) - 2, p.corruptions, p.mode, rng)
        if p.truncate > 0:
            data = data[: start + int((len(data) - start) * (1 - p.truncate))]
        return bytes(data)

    return _decode_with_retries(corrupt, (w, h), img, "databend", notes)


def _png_filter(x: np.ndarray, kind: str) -> np.ndarray:
    """Filtros PNG (RFC 2083, seção 6) aplicados linha a linha a x (H, W*3) uint8, 3 bytes por pixel."""
    x = x.astype(np.int16)
    a = np.zeros_like(x); a[:, 3:] = x[:, :-3]          # esquerda
    b = np.zeros_like(x); b[1:] = x[:-1]                # acima
    c = np.zeros_like(x); c[1:, 3:] = x[:-1, :-3]       # acima-esquerda
    if kind == "none":
        f = x
    elif kind == "sub":
        f = x - a
    elif kind == "up":
        f = x - b
    elif kind == "average":
        f = x - (a + b) // 2
    else:  # paeth
        pp = a + b - c
        pa, pb, pc = np.abs(pp - a), np.abs(pp - b), np.abs(pp - c)
        pred = np.where((pa <= pb) & (pa <= pc), a, np.where(pb <= pc, b, c))
        f = x - pred
    return (f & 0xFF).astype(np.uint8)


PNG_FILTER_CODE = {"none": 0, "sub": 1, "up": 2, "average": 3, "paeth": 4}
PNG_SIGNATURE = bytes([0x89, 0x50, 0x4E, 0x47, 0x0D, 0x0A, 0x1A, 0x0A])
SOS_MARKER = bytes([0xFF, 0xDA])


def _png_chunk(kind: bytes, data: bytes) -> bytes:
    return len(data).to_bytes(4, "big") + kind + data + zlib.crc32(kind + data).to_bytes(4, "big")


def png_bend(img: np.ndarray, p: S.PngBend, rng: np.random.Generator, notes: list[str]) -> np.ndarray:
    h, w = img.shape[:2]
    u8 = (np.clip(img, 0, 1) * 255).round().astype(np.uint8).reshape(h, w * 3)
    rows = np.concatenate([np.full((h, 1), PNG_FILTER_CODE[p.filter], np.uint8), _png_filter(u8, p.filter)], axis=1)
    clean = rows.tobytes()
    ihdr = _png_chunk(b"IHDR", w.to_bytes(4, "big") + h.to_bytes(4, "big") + bytes([8, 2, 0, 0, 0]))

    def corrupt() -> bytes:
        data = bytearray(clean)
        _corrupt_bytes(data, 0, len(data), p.corruptions, p.mode, rng)
        return PNG_SIGNATURE + ihdr + _png_chunk(b"IDAT", zlib.compress(bytes(data), 6)) + _png_chunk(b"IEND", b"")

    return _decode_with_retries(corrupt, (w, h), img, "png_bend", notes)


def raw_misread(img: np.ndarray, p: S.RawMisread, rng: np.random.Generator, notes: list[str]) -> np.ndarray:
    """Os bytes RGB são lidos como se cada linha tivesse (largura + erro) pixels, a partir de um deslocamento.

    É o que um leitor faz quando o cabeçalho informa a geometria errada. Bytes além do fim do arquivo = preto.
    """
    h, w = img.shape[:2]
    flat = (np.clip(img, 0, 1) * 255).round().astype(np.uint8).ravel()
    stride = (w + p.width_error) * 3
    idx = (p.byte_offset + np.arange(h)[:, None, None] * stride
           + np.arange(w)[None, :, None] * 3 + np.arange(3)[None, None, :])
    out = np.zeros((h, w, 3), np.uint8)
    ok = (idx >= 0) & (idx < flat.size)
    out[ok] = flat[idx[ok]]
    return out.astype(np.float32) / 255.0


OPERATIONS = {
    "channel_shift": channel_shift,
    "scanlines": scanlines,
    "block_shift": block_shift,
    "pixel_sort": pixel_sort,
    "quantize": quantize,
    "noise": noise,
    "databend": databend,
    "png_bend": png_bend,
    "raw_misread": raw_misread,
}
