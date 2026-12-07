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
    data = dict(nome="teste", imagens=str(images), max_side=96, seeds=2, base=["block_shift"],
                modo="um_por_vez", variar={"block_shift.amount": [0, 0.5, 1], "block_shift.block_size": [8, 16]})
    data.update(kw)
    return ExperimentSpec.model_validate(data)


def test_configs_um_por_vez(images):
    base, variables, configs = build_configs(spec(images))
    assert [v.key for v in variables] == ["block_shift.amount", "block_shift.block_size"]
    assert len(configs) == 1 + 3 + 2  # base + uma por valor
    assert configs[0].config_id == "base"
    c = configs[1]
    assert c.variavel == "block_shift.amount" and c.operations[0]["amount"] == 0
    assert c.operations[0]["block_size"] == base[0]["block_size"]


def test_configs_grade_intervalo_e_todos(images):
    s = spec(images, modo="grade", variar={"block_shift.amount": {"de": 0, "ate": 1, "passos": 3},
                                           "block_shift.block_size": [8, 16]})
    _, _, configs = build_configs(s)
    assert len(configs) == 1 + 3 * 2
    s = spec(images, modo="aleatorio", variar="todos", amostras=5, base=["scanlines", "noise"])
    _, variables, configs = build_configs(s)
    assert {"scanlines.density", "scanlines.max_height", "noise.amount"} <= {v.key for v in variables}
    assert len(configs) == 6
    lo, hi = 1, 128
    assert all(lo <= c.operations[0]["max_height"] <= hi for c in configs)


def test_variavel_invalida(images):
    with pytest.raises(ValueError, match="não está no pipeline"):
        build_configs(spec(images, variar={"noise.amount": [0, 1]}))
    with pytest.raises(ValueError, match="não tem o parâmetro"):
        build_configs(spec(images, variar={"block_shift.xyz": [0, 1]}))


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
    assert len({r["run_id"] for r in rows}) == n_expected  # c0005 (bloco 16) repete a base, mas tem id próprio
    assert {"v:block_shift.amount", "vertex_index", "segundos"} <= set(rows[0])
    assert (plan.out_dir / "imagens" / "original" / "img0_s0.jpg").exists()
    assert (plan.out_dir / "imagens" / "c0001" / "img1_s1.jpg").exists()

    md = write_parametros(plan.out_dir).read_text(encoding="utf-8")
    assert "block_shift.amount" in md and "Como reproduzir" in md
    html = build_report(plan.out_dir).read_text(encoding="utf-8")
    assert "Sensibilidade" in html and "imagens/c0001/img0_s0.jpg" in html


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
