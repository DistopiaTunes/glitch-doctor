"""Análise estrutural (ESCOPO 4.3): bordas, blocos, repetição e deslocamento de canais."""

from __future__ import annotations

import numpy as np
from scipy import ndimage
from skimage.feature import canny

from glitch_core.analysis.common import center_crop, luminance
from glitch_core.schemas import StructuralFeatures

ORIENTATION_BINS = 12


def _blockiness(lum: np.ndarray, block: int) -> float:
    """Razão entre a descontinuidade nas fronteiras de bloco e fora delas. 1 = sem grade."""
    ratios = []
    for axis in (1, 0):
        d = np.abs(np.diff(lum, axis=axis)).mean(axis=1 - axis)
        if len(d) < 2 * block:
            continue
        on = (np.arange(len(d)) % block) == block - 1
        off_mean = d[~on].mean()
        if off_mean > 1e-9:
            ratios.append(d[on].mean() / off_mean)
    return float(np.mean(ratios)) if ratios else 1.0


def _highpass(a: np.ndarray, sigma: float = 2.0) -> np.ndarray:
    return a - ndimage.gaussian_filter(a, sigma)


def _xcorr(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """Correlação cruzada circular normalizada, centrada (índice central = deslocamento zero)."""
    a = (a - a.mean()) / (a.std() * a.size)
    b = (b - b.mean()) / b.std()
    return np.fft.fftshift(np.fft.ifft2(np.fft.fft2(a) * np.conj(np.fft.fft2(b))).real)


def _repetition(lum: np.ndarray, min_lag: int = 8) -> tuple[float, int, int]:
    """Autossimilaridade por translação no passa-alta da luminância: (força 0–1, dx, dy).

    O passa-alta remove a suavidade de baixa frequência, que tornaria qualquer imagem "repetitiva".
    """
    x = _highpass(lum)
    if x.std() < 1e-6:
        return 0.0, 0, 0
    ac = _xcorr(x, x)
    h, w = ac.shape
    cy, cx = h // 2, w // 2
    yy, xx = np.ogrid[:h, :w]
    r2 = (yy - cy) ** 2 + (xx - cx) ** 2
    ac[r2 < min_lag**2] = -np.inf
    # Desempate pelo menor deslocamento (estruturas 1D têm picos iguais ao longo de um eixo).
    iy, ix = np.unravel_index(np.argmax(ac - 1e-9 * np.sqrt(r2)), ac.shape)
    return float(max(ac[iy, ix], 0.0)), int(ix - cx), int(iy - cy)


def _channel_shift(rgb: np.ndarray, channel: int, max_shift: int = 32, min_gain: float = 0.05, min_peak: float = 0.1) -> tuple[float, float]:
    """Deslocamento (dx, dy) do canal em relação ao verde, buscado numa janela de ±max_shift px.

    Só é reportado se a correlação no pico for ao menos min_peak (os canais compartilham
    estrutura) e superar a correlação sem deslocamento em min_gain; caso contrário não há
    evidência de desalinhamento e o resultado é (0, 0).
    """
    ref, mov = _highpass(rgb[..., 1]), _highpass(rgb[..., channel])
    if ref.std() < 1e-6 or mov.std() < 1e-6:
        return 0.0, 0.0
    c = _xcorr(mov, ref)
    h, w = c.shape
    cy, cx = h // 2, w // 2
    m = min(max_shift, cy - 1, cx - 1)
    win = c[cy - m: cy + m + 1, cx - m: cx + m + 1]
    iy, ix = np.unravel_index(np.argmax(win), win.shape)
    if win[iy, ix] < min_peak or win[iy, ix] - c[cy, cx] < min_gain:
        return 0.0, 0.0
    return float(ix - m), float(iy - m)


def analyze_structural(rgb_work: np.ndarray, rgb_native: np.ndarray) -> StructuralFeatures:
    lum = luminance(rgb_work)
    gx = ndimage.sobel(lum, axis=1)
    gy = ndimage.sobel(lum, axis=0)
    mag = np.hypot(gx, gy)

    # Direção da BORDA (perpendicular ao gradiente), 0° = horizontal.
    edge_dir = (np.degrees(np.arctan2(gy, gx)) + 90.0) % 180.0
    hist, _ = np.histogram(edge_dir, bins=ORIENTATION_BINS, range=(0, 180), weights=mag)
    hist = hist / hist.sum() if hist.sum() > 0 else hist

    eh, ev = float((gy**2).sum()), float((gx**2).sum())

    native = center_crop(rgb_native)
    lum_native = luminance(native)
    rep, rdx, rdy = _repetition(lum)
    r_dx, r_dy = _channel_shift(native, 0)
    b_dx, b_dy = _channel_shift(native, 2)

    return StructuralFeatures(
        edge_orientation_hist=[round(float(v), 4) for v in hist],
        edge_orientation_index=(eh - ev) / (eh + ev) if eh + ev > 0 else 0.0,
        edge_density=float(canny(lum, sigma=1.0).mean()),
        blockiness_8=_blockiness(lum_native, 8),
        blockiness_16=_blockiness(lum_native, 16),
        repetition_strength=rep,
        repetition_lag=(rdx, rdy),
        channel_shift_r=(r_dx, r_dy),
        channel_shift_b=(b_dx, b_dy),
        channel_misalignment=float(max(np.hypot(r_dx, r_dy), np.hypot(b_dx, b_dy))),
    )
