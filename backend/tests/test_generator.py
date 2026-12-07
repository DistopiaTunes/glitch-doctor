import numpy as np
import pytest

from glitch_core.analysis.full import analyze_image
from glitch_core.generator import generate, process_category, with_param
from glitch_core.generator import schemas as S
from glitch_core.generator.operations import VERTICES
from glitch_core.samples import synthetic_glitch
from glitch_core.schemas import ChromaticParams


@pytest.fixture(scope="module")
def src():
    return synthetic_glitch(seed=7, size=(192, 256))


ALL_OPS = [S.ChannelShift(), S.Scanlines(), S.BlockShift(), S.PixelSort(), S.Quantize(mix=0.5), S.Noise(), S.Databend()]


@pytest.mark.parametrize("op", ALL_OPS, ids=lambda o: o.op)
def test_each_operation_is_valid_and_reproducible(src, op):
    params = S.GeneratorParams(seed=3, operations=[op])
    a, info = generate(src, params)
    b, _ = generate(src, params)
    assert a.shape == src.shape and a.dtype == np.float32
    assert 0 <= a.min() and a.max() <= 1
    assert np.array_equal(a, b), "mesma seed deve produzir a mesma imagem"
    assert info.width == src.shape[1]


@pytest.mark.parametrize("op", [o for o in ALL_OPS if o.op not in ("channel_shift", "quantize", "pixel_sort")], ids=lambda o: o.op)
def test_seed_changes_random_operations(src, op):
    a, _ = generate(src, S.GeneratorParams(seed=1, operations=[op]))
    b, _ = generate(src, S.GeneratorParams(seed=2, operations=[op]))
    assert not np.array_equal(a, b)


def test_channel_shift_moves_channels_exactly(src):
    out, _ = generate(src, S.GeneratorParams(operations=[S.ChannelShift(r_dx=5, r_dy=0, b_dx=0, b_dy=-3)]))
    assert np.array_equal(out[..., 0], np.roll(src[..., 0], 5, axis=1))
    assert np.array_equal(out[..., 1], src[..., 1])
    assert np.array_equal(out[..., 2], np.roll(src[..., 2], -3, axis=0))


def test_pixel_sort_full_range_sorts_every_row(src):
    out, _ = generate(src, S.GeneratorParams(operations=[S.PixelSort(low=0, high=1)]))
    lum = out @ np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)
    assert np.all(np.diff(lum, axis=1) >= -1e-6)
    # mesma multiset de pixels por linha
    assert np.allclose(np.sort(out.sum(-1), axis=1), np.sort(src.sum(-1), axis=1))


def test_quantize_to_vertices_uses_only_vertex_colors(src):
    out, _ = generate(src, S.GeneratorParams(operations=[S.Quantize()]))
    colors = np.unique(out.reshape(-1, 3), axis=0)
    assert all((VERTICES == c).all(1).any() for c in colors)


def test_databend_changes_image_and_is_operational(src):
    params = S.GeneratorParams(seed=5, operations=[S.Databend(corruptions=20)])
    out, info = generate(src, params)
    assert np.abs(out - src).mean() > 0.01
    assert info.process_category == "operacional"
    assert process_category(S.GeneratorParams(operations=[S.Noise()])) == "manipulado"


def test_params_roundtrip_json_and_schema():
    params = S.GeneratorParams(seed=9, operations=ALL_OPS)
    again = S.GeneratorParams.model_validate_json(params.model_dump_json())
    assert again == params
    schema = S.GeneratorParams.model_json_schema()
    assert "Databend" in schema["$defs"] or any("databend" in str(v) for v in schema["$defs"].values())


def test_with_param_changes_only_target():
    base = S.GeneratorParams(seed=1, operations=[S.Noise(), S.BlockShift(amount=0.1)])
    p = with_param(base, 1, "amount", 0.7)
    assert p.operations[1].amount == 0.7 and p.operations[0] == base.operations[0]
    with pytest.raises(ValueError):
        with_param(base, 0, "block_size", 8)  # Noise não tem block_size


def test_q4_smoke_block_fragmentation_increases_metric(src):
    """Q4 (ESCOPO): mais fragmentação no gerador → mais fragmentação medida."""
    fast = ChromaticParams(sample_size=4000, n_init=2)
    base = S.GeneratorParams(seed=0, operations=[S.BlockShift(amount=0.0, block_size=8, color_fraction=1.0)])
    vals = []
    for amount in (0.0, 0.3, 0.8):
        img, _ = generate(src, with_param(base, 0, "amount", amount))
        vals.append(analyze_image(img, params=fast).spatial.components_per_10k)
    assert vals[0] < vals[1] < vals[2]


# --- operações de erro real (fase de experimentos) -------------------------------------------------

def _img(seed=0):
    from glitch_core.samples import synthetic_glitch
    return synthetic_glitch(seed=seed)[:128, :128].astype("float32")


def test_png_bend_real_e_reprodutivel():
    from glitch_core.generator import generate
    from glitch_core.generator.schemas import GeneratorParams
    src = _img()
    p0 = GeneratorParams.model_validate({"seed": 1, "operations": [{"op": "png_bend", "corruptions": 0}]})
    out0, _ = generate(src, p0)
    assert abs(out0 - np.round(src * 255) / 255).max() < 1e-6  # sem corrupção = PNG sem perdas
    for filt in ("none", "sub", "up", "average", "paeth"):
        p = GeneratorParams.model_validate({"seed": 3, "operations": [{"op": "png_bend", "corruptions": 30, "filter": filt}]})
        a, info = generate(src, p)
        b, _ = generate(src, p)
        assert np.array_equal(a, b) and a.shape == src.shape
        assert not np.array_equal(a, out0), filt


def test_raw_misread():
    from glitch_core.generator import generate
    from glitch_core.generator.schemas import GeneratorParams
    src = _img()
    ident, _ = generate(src, GeneratorParams.model_validate({"operations": [{"op": "raw_misread", "width_error": 0}]}))
    assert abs(ident - np.round(src * 255) / 255).max() < 1e-6
    off, _ = generate(src, GeneratorParams.model_validate({"operations": [{"op": "raw_misread", "width_error": 0, "byte_offset": 1}]}))
    q = np.round(src * 255) / 255
    assert np.allclose(off[0, 0, 0], q[0, 0, 1]) and np.allclose(off[0, 0, 1], q[0, 0, 2])  # R lê o byte do G
    shear, _ = generate(src, GeneratorParams.model_validate({"operations": [{"op": "raw_misread", "width_error": 2}]}))
    assert np.allclose(shear[1, 0], q[1, 2])  # linha 1 começa 2 px adiante


def test_databend_novos_campos():
    from glitch_core.generator import generate
    from glitch_core.generator.schemas import GeneratorParams
    src = _img()
    for extra in ({"target": "tables"}, {"truncate": 0.5, "corruptions": 0}, {"progressive": True}, {"subsampling": "4:4:4"}):
        p = GeneratorParams.model_validate({"seed": 2, "operations": [{"op": "databend", **extra}]})
        a, info = generate(src, p)
        assert a.shape == src.shape and not any("falharam" in n for n in info.notes), extra
