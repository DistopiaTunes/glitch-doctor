import csv

import numpy as np
import pytest
from PIL import Image

from glitch_core.experiments.doc import write_parametros
from glitch_core.experiments.report import build_report
from glitch_core.experiments.runner import make_plan, run
from glitch_core.experiments.spec import ExperimentSpec, build_configs
from glitch_core.samples import synthetic_glitch, to_uint8


@pytest.fixture
def images(tmp_path):
    d = tmp_path / "imgs"
    d.mkdir()
    for i in range(2):
        Image.fromarray(to_uint8(synthetic_glitch(seed=i))).resize((96, 96)).save(d / f"img{i}.png")
    return d


def spec(images, **kw):
    data = dict(nome="teste", imagens=str(images), max_side=96, seeds=2, base=["databend"],
                modo="um_por_vez", variar={"databend.corruptions": [0, 1, 3], "databend.quality": [30, 60]})
    data.update(kw)
    return ExperimentSpec.model_validate(data)


def test_configs_um_por_vez(images):
    base, variables, configs = build_configs(spec(images))
    assert [v.key for v in variables] == ["databend.corruptions", "databend.quality"]
    assert len(configs) == 1 + 3 + 2  # base + uma por valor
    assert configs[0].config_id == "base"
    c = configs[1]
    assert c.variavel == "databend.corruptions" and c.operations[0]["corruptions"] == 0
    assert c.operations[0]["quality"] == base[0]["quality"]


def test_configs_grade_intervalo_e_todos(images):
    s = spec(images, modo="grade", variar={"databend.truncate": {"de": 0, "ate": 0.5, "passos": 3},
                                           "databend.quality": [30, 60]})
    _, _, configs = build_configs(s)
    assert len(configs) == 1 + 3 * 2
    s = spec(images, modo="aleatorio", variar="todos", amostras=5, base=["databend", "png_bend"])
    _, variables, configs = build_configs(s)
    assert {"databend.quality", "databend.corruptions", "png_bend.corruptions"} <= {v.key for v in variables}
    assert len(configs) == 6
    assert all(0 <= c.operations[0]["corruptions"] <= 300 for c in configs)


def test_variavel_invalida(images):
    with pytest.raises(ValueError, match="não está no pipeline"):
        build_configs(spec(images, variar={"png_bend.corruptions": [0, 1]}))
    with pytest.raises(ValueError, match="não tem o parâmetro"):
        build_configs(spec(images, variar={"databend.xyz": [0, 1]}))


@pytest.mark.parametrize("op", ["block_shift", "quantize", "noise", "scanlines", "channel_shift", "pixel_sort"])
def test_so_erro_real(images, op):
    with pytest.raises(ValueError, match="não é um erro real"):
        build_configs(spec(images, base=[op], variar="todos"))


def test_run_retoma_e_gera_relatorio(images, tmp_path):
    plan = make_plan(spec(images), tmp_path / "out")
    n_expected = 2 * (6 * 2) + 2  # imagens × configs × seeds + originais
    assert plan.n_runs == n_expected
    # Interrompe "no meio": roda só parte das tarefas
    full = plan.tasks
    plan.tasks = full[:7]
    assert run(plan, workers=1)["executados"] == 7
    plan.tasks = full
    res = run(plan, workers=1)
    assert res["executados"] == n_expected - 7 and res["ja_existentes"] == 7

    with open(plan.out_dir / "resultados.csv", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == n_expected
    assert len({r["run_id"] for r in rows}) == n_expected  # c0005 (qualidade 60) repete a base, mas tem id próprio
    assert {"v:databend.corruptions", "vertex_index", "visible_change", "delta_e", "segundos"} <= set(rows[0])
    orig = [r for r in rows if r["config_id"] == "original"]
    assert all(float(r["visible_change"]) == 0 for r in orig)
    assert (plan.out_dir / "imagens" / "original" / "img0_s0.jpg").exists()
    assert (plan.out_dir / "imagens" / "c0001" / "img1_s1.jpg").exists()

    md = write_parametros(plan.out_dir).read_text(encoding="utf-8")
    assert "databend.corruptions" in md and "Como reproduzir" in md
    html = build_report(plan.out_dir).read_text(encoding="utf-8")
    assert "Sensibilidade" in html and "imagens/c0001/img0_s0.jpg" in html
    assert "Glossário" in html and "Visibilidade" in html


def test_reprodutivel(images, tmp_path):
    from glitch_core.experiments.runner import execute

    plan = make_plan(spec(images, salvar_imagens="nao"), tmp_path / "o")
    t = plan.tasks[5]
    a, b = execute(t), execute(t)
    assert {k: v for k, v in a.items() if k != "segundos"} == {k: v for k, v in b.items() if k != "segundos"}


def test_especificacao_mudou(images, tmp_path):
    plan = make_plan(spec(images, salvar_imagens="nao"), tmp_path / "o")
    plan.tasks = plan.tasks[:1]
    run(plan, workers=1)
    other = make_plan(spec(images, salvar_imagens="nao", seeds=3), tmp_path / "o")
    with pytest.raises(RuntimeError, match="outra especificação"):
        run(other, workers=1)


def test_paralelo(images, tmp_path):
    plan = make_plan(spec(images, salvar_imagens="nao", seeds=1), tmp_path / "p")
    assert run(plan, workers=2)["executados"] == plan.n_runs
    assert np.isfinite(plan.n_runs)
