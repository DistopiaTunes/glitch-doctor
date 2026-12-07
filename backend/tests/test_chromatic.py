import math

import numpy as np
import pytest

from glitch_core.analysis.chromatic import (
    MAX_VERTEX_DISTANCE,
    UNIFORM_BASELINE,
    analyze_chromatic,
    nearest_vertex,
)
from glitch_core.compare import compare_palettes, palette_arrays
from glitch_core.samples import synthetic_glitch, vertex_blocks
from glitch_core.schemas import ChromaticParams

FAST = ChromaticParams(sample_size=5000, n_init=3)


def test_max_vertex_distance_is_cube_center():
    _, d = nearest_vertex(np.array([[0.5, 0.5, 0.5]]))
    assert d[0] == pytest.approx(MAX_VERTEX_DISTANCE)
    assert MAX_VERTEX_DISTANCE == pytest.approx(math.sqrt(3) / 2)


def test_pure_vertices_give_index_one_and_find_all_eight():
    analysis, _ = analyze_chromatic(vertex_blocks(), params=FAST)
    for pal in (analysis.palette_rgb, analysis.palette_lab):
        assert pal.k == 8
        assert {c.nearest_vertex for c in pal.clusters} == {
            "preto", "vermelho", "verde", "azul", "ciano", "magenta", "amarelo", "branco"
        }
        assert all(c.vertex_distance < 0.02 for c in pal.clusters)
        assert all(c.proportion == pytest.approx(1 / 8, abs=0.03) for c in pal.clusters)
    assert analysis.pixel_vertex.proximity_index == pytest.approx(1.0)
    assert analysis.pixel_vertex.near_fraction == pytest.approx(1.0)


def test_mid_gray_gives_index_zero():
    gray = np.full((64, 64, 3), 0.5, dtype=np.float32)
    analysis, _ = analyze_chromatic(gray, params=FAST)
    assert analysis.pixel_vertex.proximity_index == pytest.approx(0.0, abs=1e-6)
    assert analysis.palette_rgb.k == 1  # uma única cor: k é reduzido automaticamente


def test_uniform_noise_matches_baseline():
    rng = np.random.default_rng(1)
    noise = rng.random((400, 400, 3), dtype=np.float32)
    analysis, _ = analyze_chromatic(noise, params=ChromaticParams(sample_size=100_000, n_init=1))
    assert analysis.pixel_vertex.proximity_index == pytest.approx(UNIFORM_BASELINE, abs=0.005)


def test_same_seed_is_reproducible():
    img = synthetic_glitch(seed=3)
    a, _ = analyze_chromatic(img, params=FAST)
    b, _ = analyze_chromatic(img, params=FAST)
    assert [c.hex for c in a.palette_rgb.clusters] == [c.hex for c in b.palette_rgb.clusters]
    assert a.pixel_vertex == b.pixel_vertex


def test_exclusion_mask_removes_near_white():
    img = vertex_blocks()
    params = FAST.model_copy(update={"exclude_lower": (0.99, 0.99, 0.99), "exclude_upper": (1, 1, 1)})
    analysis, _ = analyze_chromatic(img, params=params)
    assert analysis.image.excluded_pixels == img.shape[0] * img.shape[1] // 8
    assert "branco" not in {c.nearest_vertex for c in analysis.palette_rgb.clusters}


def test_compare_identical_palettes_in_any_order():
    analysis, _ = analyze_chromatic(synthetic_glitch(seed=0), params=FAST)
    rgb, pct = palette_arrays(analysis.palette_rgb)
    perm = np.random.default_rng(0).permutation(len(rgb))
    result = compare_palettes(rgb[perm], rgb, pct[perm], pct)
    assert result.mean_delta_e == pytest.approx(0.0, abs=1e-6)
    assert result.passed
