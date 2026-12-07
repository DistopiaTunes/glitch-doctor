"""Testes das features 4.2–4.4 com imagens de controle de resultado conhecido."""

import io

import numpy as np
import pytest
from PIL import Image

from glitch_core.analysis.full import analyze_image
from glitch_core.metrics import CATALOG, extract
from glitch_core.schemas import ChromaticParams

FAST = ChromaticParams(sample_size=4000, n_init=2)


def stripes(horizontal: bool, size: int = 256, period: int = 16) -> np.ndarray:
    idx = np.arange(size)
    band = ((idx // (period // 2)) % 2).astype(np.float32)
    img = np.zeros((size, size, 3), dtype=np.float32)
    if horizontal:
        img[:] = band[:, None, None] * np.array([1, 0, 1])
    else:
        img[:] = band[None, :, None] * np.array([1, 0, 1])
    return img


def jpeg_roundtrip(img: np.ndarray, quality: int) -> np.ndarray:
    buf = io.BytesIO()
    Image.fromarray((img * 255).astype(np.uint8)).save(buf, "JPEG", quality=quality)
    return np.asarray(Image.open(buf).convert("RGB"), dtype=np.float32) / 255


@pytest.fixture(scope="module")
def horiz():
    return analyze_image(stripes(True), params=FAST)


@pytest.fixture(scope="module")
def vert():
    return analyze_image(stripes(False), params=FAST)


def test_orientation_metrics_agree_on_horizontal_stripes(horiz, vert):
    for a, sign in ((horiz, 1), (vert, -1)):
        assert a.spatial.band_orientation == pytest.approx(sign, abs=0.05)
        assert a.structural.edge_orientation_index == pytest.approx(sign, abs=0.05)
        assert a.statistical.spectral_orientation_index * sign > 0.9
        assert a.spatial.coherence_anisotropy * sign > 0


def test_periodic_stripes_repeat_at_period(horiz):
    assert horiz.structural.repetition_strength > 0.9
    dx, dy = horiz.structural.repetition_lag
    assert dy % 16 == 0  # faixas horizontais: repete em qualquer dx, e em dy múltiplo do período


def test_blockiness_detects_jpeg_grid():
    rng = np.random.default_rng(0)
    smooth = np.clip(rng.normal(0.5, 0.15, (37, 37, 3)), 0, 1)
    base = np.asarray(
        Image.fromarray((smooth * 255).astype(np.uint8)).resize((256, 256), Image.Resampling.BICUBIC),
        dtype=np.float32,
    ) / 255
    clean = analyze_image(base, params=FAST).structural.blockiness_8
    jpeg = analyze_image(jpeg_roundtrip(base, 5), params=FAST).structural.blockiness_8
    assert clean == pytest.approx(1.0, abs=0.15)
    assert jpeg > 1.3


def test_channel_shift_is_measured():
    rng = np.random.default_rng(1)
    img = rng.random((128, 128, 3), dtype=np.float32)
    img[..., 0] = np.roll(img[..., 1], 6, axis=1)
    img[..., 2] = np.roll(img[..., 1], -3, axis=0)
    s = analyze_image(img, params=FAST).structural
    assert s.channel_shift_r == pytest.approx((6, 0), abs=0.5)
    assert s.channel_shift_b == pytest.approx((0, -3), abs=0.5)
    assert s.channel_misalignment == pytest.approx(6, abs=0.5)


def test_entropy_and_fragmentation_extremes():
    flat = analyze_image(np.full((128, 128, 3), 0.3, dtype=np.float32), params=FAST)
    noise = analyze_image(np.random.default_rng(2).random((128, 128, 3), dtype=np.float32), params=FAST)
    assert flat.statistical.luminance_entropy == pytest.approx(0, abs=1e-9)
    assert noise.statistical.luminance_entropy > 0.8
    assert flat.spatial.fragmented_fraction == 0
    assert noise.spatial.fragmented_fraction > 0.9


def test_artifacts_and_metric_catalog(tmp_path, horiz):
    a = analyze_image(stripes(True), params=FAST, artifacts_dir=tmp_path)
    for name in a.artifacts:
        assert (tmp_path / name).stat().st_size > 0
    m = extract(horiz.model_dump())
    assert set(m) == {x.key for x in CATALOG}
    assert all(np.isfinite(v) for v in m.values())
