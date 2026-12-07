"""Análise completa: cromática + espacial + estrutural + estatística, com artefatos visuais."""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.cm as cm  # noqa: E402
import numpy as np  # noqa: E402
from PIL import Image  # noqa: E402

from glitch_core import ANALYSIS_VERSION, SCHEMA_VERSION  # noqa: E402
from glitch_core.analysis.chromatic import analyze_chromatic  # noqa: E402
from glitch_core.analysis.common import assign_labels, downscale, luminance  # noqa: E402
from glitch_core.analysis.spatial import analyze_spatial  # noqa: E402
from glitch_core.analysis.statistical import analyze_statistical, local_entropy_map, spectrum  # noqa: E402
from glitch_core.analysis.structural import analyze_structural  # noqa: E402
from glitch_core.io import load_rgb, sha256_file  # noqa: E402
from glitch_core.schemas import ChromaticParams, FullAnalysis  # noqa: E402


def _save_u8(a: np.ndarray, path: Path) -> None:
    Image.fromarray((np.clip(a, 0, 1) * 255).round().astype(np.uint8)).save(path)


def _write_artifacts(
    out: Path, rgb_work: np.ndarray, labels: np.ndarray, centers: np.ndarray, pixels: np.ndarray, seed: int
) -> list[str]:
    out.mkdir(parents=True, exist_ok=True)
    lum = luminance(rgb_work)

    # Imagem recolorida pela paleta (o que o K-means "vê").
    _save_u8(centers[labels], out / "quantized.png")

    # Espectro de potência (log), colormap magma.
    P, _, _ = spectrum(lum)
    logp = np.log10(P + 1e-12)
    lo, hi = np.percentile(logp, [1, 99.9])
    _save_u8(cm.magma(np.clip((logp - lo) / (hi - lo + 1e-12), 0, 1))[..., :3], out / "spectrum.png")

    # Mapa de entropia local.
    _save_u8(cm.viridis(local_entropy_map(lum))[..., :3], out / "entropy_map.png")

    # Amostra de pixels para o cubo RGB 3D do frontend (0–255).
    rng = np.random.default_rng(seed)
    sample = pixels[rng.choice(len(pixels), min(3000, len(pixels)), replace=False)]
    (out / "pixels.json").write_text(json.dumps((sample * 255).round().astype(int).tolist()))
    return ["quantized.png", "spectrum.png", "entropy_map.png", "pixels.json"]


def analyze_image(
    rgb: np.ndarray,
    mask: np.ndarray | None = None,
    params: ChromaticParams | None = None,
    image_path: str = "<array>",
    image_sha256: str = "",
    artifacts_dir: Path | None = None,
) -> FullAnalysis:
    params = params or ChromaticParams()
    chromatic, pixels = analyze_chromatic(rgb, mask, params, image_path, image_sha256)

    rgb_work = downscale(rgb)
    centers = np.array([c.rgb for c in chromatic.palette_rgb.clusters])
    labels = assign_labels(rgb_work, centers)

    artifacts = (
        _write_artifacts(artifacts_dir, rgb_work, labels, centers, pixels, params.seed)
        if artifacts_dir is not None
        else []
    )
    return FullAnalysis(
        schema_version=SCHEMA_VERSION,
        analysis_version=ANALYSIS_VERSION,
        chromatic=chromatic,
        spatial=analyze_spatial(rgb_work, labels),
        structural=analyze_structural(rgb_work, rgb),
        statistical=analyze_statistical(rgb_work, labels),
        artifacts=artifacts,
    )


def analyze_image_file(
    path: str | Path, params: ChromaticParams | None = None, artifacts_dir: Path | None = None
) -> FullAnalysis:
    path = Path(path)
    rgb, mask = load_rgb(path)
    return analyze_image(rgb, mask, params, str(path), sha256_file(path), artifacts_dir)
