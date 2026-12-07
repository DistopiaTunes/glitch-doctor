"""Análise estatística e de frequência (ESCOPO 4.4): entropia e FFT 2D."""

from __future__ import annotations

import numpy as np
from skimage.filters.rank import entropy as rank_entropy
from skimage.morphology import disk

from glitch_core.analysis.common import luminance, shannon
from glitch_core.schemas import StatisticalFeatures

ANGLE_BINS = 12
# Bandas de frequência em ciclos/pixel (máximo 0.5 no eixo, Nyquist).
BANDS = {"low": (0.0, 0.05), "mid": (0.05, 0.2), "high": (0.2, 0.75)}


def spectrum(lum: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Espectro de potência centrado (janela de Hann). Retorna (P, fx, fy) em ciclos/pixel."""
    h, w = lum.shape
    win = np.outer(np.hanning(h), np.hanning(w))
    P = np.abs(np.fft.fftshift(np.fft.fft2((lum - lum.mean()) * win))) ** 2
    fy = np.fft.fftshift(np.fft.fftfreq(h))[:, None]
    fx = np.fft.fftshift(np.fft.fftfreq(w))[None, :]
    return P, fx, fy


def local_entropy_map(lum: np.ndarray, radius: int = 4) -> np.ndarray:
    u8 = (np.clip(lum, 0, 1) * 255).astype(np.uint8)
    return rank_entropy(u8, disk(radius)) / 8.0  # normalizado 0–1


def analyze_statistical(rgb: np.ndarray, labels: np.ndarray) -> StatisticalFeatures:
    lum = luminance(rgb)
    u8 = (np.clip(rgb, 0, 1) * 255).astype(np.uint8)
    k = int(labels.max()) + 1

    ent_map = local_entropy_map(lum)

    P, fx, fy = spectrum(lum)
    r = np.hypot(fx, fy)
    P_nodc = P.copy()
    P_nodc[r == 0] = 0
    total = P_nodc.sum()
    bands = {
        name: float(P_nodc[(r >= lo) & (r < hi)].sum() / total) if total > 0 else 0.0
        for name, (lo, hi) in BANDS.items()
    }

    # Distribuição angular da potência (ignora baixíssimas frequências).
    sel = r > 0.02
    ang = (np.degrees(np.arctan2(fy, fx)) % 180.0)
    ang = np.broadcast_to(ang, P.shape)
    ang_hist, _ = np.histogram(ang[sel], bins=ANGLE_BINS, range=(0, 180), weights=P[sel])
    ang_hist = ang_hist / ang_hist.sum() if ang_hist.sum() > 0 else ang_hist

    # Estruturas horizontais concentram potência no eixo vertical do espectro (fx ≈ 0).
    h, w = lum.shape
    on_v = (np.abs(fx) <= 1.0 / w) & sel
    on_h = (np.abs(fy) <= 1.0 / h) & sel
    pv, ph = float(P[np.broadcast_to(on_v, P.shape)].sum()), float(P[np.broadcast_to(on_h, P.shape)].sum())

    # Periodicidade: pico do espectro relativo à mediana (log10).
    peak = 0.0
    if sel.any() and P[sel].max() > 1e-12:
        peak = float(np.log10(P[sel].max() / max(np.median(P[sel]), 1e-12)))

    return StatisticalFeatures(
        luminance_entropy=shannon(np.bincount((np.clip(lum, 0, 1) * 255).astype(np.uint8).ravel(), minlength=256)) / 8.0,
        channel_entropy=[shannon(np.bincount(u8[..., c].ravel(), minlength=256)) / 8.0 for c in range(3)],
        palette_entropy=shannon(np.bincount(labels.ravel(), minlength=k)) / np.log2(k) if k > 1 else 0.0,
        local_entropy_mean=float(ent_map.mean()),
        local_entropy_std=float(ent_map.std()),
        spectral_bands=bands,
        spectral_angle_hist=[round(float(v), 4) for v in ang_hist],
        spectral_orientation_index=(pv - ph) / (pv + ph) if pv + ph > 0 else 0.0,
        periodicity_peak=peak,
    )
