"""Execução de experimentos em lote: paralela, com prioridade baixa e retomável.

Cada teste = (configuração, imagem, seed). O resultado de cada teste vira uma linha de
resultados.csv; se a execução for interrompida, a próxima continua de onde parou.
"""

from __future__ import annotations

import csv
import hashlib
import json
import os
import sys
import time
from collections.abc import Callable
from concurrent.futures import ProcessPoolExecutor, as_completed
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from glitch_core import ANALYSIS_VERSION
from glitch_core.experiments.spec import ROOT, Config, ExperimentSpec, Variable, build_configs
from glitch_core.generator import GENERATOR_VERSION
from glitch_core.io import sha256_file
from glitch_core.metrics import CATALOG, VISIBILITY

# Custo medido por teste a 512 px num Core 7 240H (gerar + analisar + salvar), em segundos.
SECONDS_PER_RUN_512 = 0.85
PARALLEL_EFFICIENCY = 0.75
LOST_FLAT = 0.85  # fração da imagem numa única cor chapada a partir da qual ela é considerada perdida


def experiments_dir() -> Path:
    return ROOT / "data" / "experiments"


@dataclass
class Plan:
    spec: ExperimentSpec
    out_dir: Path
    base: list[dict]
    variables: list[Variable]
    configs: list[Config]
    images: list[Path]
    image_sha: dict[str, str]
    tasks: list[dict]

    @property
    def n_runs(self) -> int:
        return len(self.tasks)

    def estimate_seconds(self, workers: int, pending: int | None = None) -> float:
        n = self.n_runs if pending is None else pending
        scale = (self.spec.max_side / 512) ** 2 * 0.7 + 0.3  # análise escala ~ com a área
        return n * SECONDS_PER_RUN_512 * scale / max(1.0, workers * PARALLEL_EFFICIENCY if workers > 1 else 1.0)

    def estimate_mb(self) -> float:
        per = {"jpeg": 0.08, "png": 0.45, "nao": 0.0}[self.spec.salvar_imagens] * (self.spec.max_side / 512) ** 2
        return self.n_runs * per + self.n_runs * 0.001


def _run_id(config_id: str, cfg_digest: str, image_sha: str, seed: int, max_side: int) -> str:
    # config_id entra na chave: no modo um_por_vez uma configuração pode repetir a base.
    key = f"{config_id}|{cfg_digest}|{image_sha}|{seed}|{max_side}|{GENERATOR_VERSION}|{ANALYSIS_VERSION}"
    return hashlib.sha1(key.encode()).hexdigest()[:14]


def make_plan(spec: ExperimentSpec, out_root: Path | None = None) -> Plan:
    base, variables, configs = build_configs(spec)
    images = spec.image_paths()
    shas = {str(p): sha256_file(p) for p in images}
    out_dir = (out_root or experiments_dir()) / spec.nome
    ext = {"jpeg": "jpg", "png": "png", "nao": None}[spec.salvar_imagens]

    tasks = []
    # Original: a imagem sem nenhuma operação (referência de cada pintura).
    original = Config(config_id="original", valores={}, operations=[])
    for cfg in [original, *configs]:
        seeds = [0] if cfg.config_id == "original" else spec.seed_list
        for img in images:
            for seed in seeds:
                out_img = None
                if ext:
                    out_img = str(out_dir / "imagens" / cfg.config_id / f"{img.stem}_s{seed}.{ext}")
                tasks.append({
                    "run_id": _run_id(cfg.config_id, cfg.digest(), shas[str(img)], seed, spec.max_side),
                    "config_id": cfg.config_id,
                    "variavel": cfg.variavel or "",
                    "valores": cfg.valores,
                    "operations": cfg.operations,
                    "image": str(img),
                    "image_name": img.name,
                    "seed": seed,
                    "max_side": spec.max_side,
                    "out_image": out_img,
                })
    return Plan(spec, out_dir, base, variables, configs, images, shas, tasks)


# ---------------------------------------------------------------------------
# Execução de um teste (roda nos processos filhos)
# ---------------------------------------------------------------------------

_cache: dict[tuple[str, int], object] = {}


def _lower_priority() -> None:
    try:
        if sys.platform == "win32":
            import ctypes

            k = ctypes.windll.kernel32
            k.SetPriorityClass(k.GetCurrentProcess(), 0x00004000)  # BELOW_NORMAL
        else:
            os.nice(10)
    except Exception:
        pass


def execute(task: dict) -> dict:
    import numpy as np
    from PIL import Image

    from glitch_core.analysis.common import downscale
    from glitch_core.analysis.full import analyze_image
    from glitch_core.generator import generate
    from glitch_core.generator.schemas import GeneratorParams
    from glitch_core.io import load_rgb
    from glitch_core.metrics import extract, visible_change

    t0 = time.perf_counter()
    key = (task["image"], task["max_side"])
    if key not in _cache:
        _cache[key] = downscale(load_rgb(task["image"])[0], task["max_side"])
    src = _cache[key]

    params = GeneratorParams.model_validate(
        {"seed": task["seed"], "max_side": task["max_side"], "operations": task["operations"]}
    )
    img, info = generate(src, params)
    metrics = extract(analyze_image(img).model_dump())
    metrics.update(visible_change(src, img, work_side=512))
    # Imagem perdida: o decodificador preencheu quase tudo com uma única cor chapada (ex.: cinza).
    flat = img.reshape(-1, 3)
    lost = int(float((np.abs(flat - np.median(flat, axis=0)).max(axis=1) < 0.04).mean()) >= LOST_FLAT)

    if task["out_image"]:
        p = Path(task["out_image"])
        p.parent.mkdir(parents=True, exist_ok=True)
        im = Image.fromarray((np.clip(img, 0, 1) * 255).round().astype(np.uint8))
        im.save(p, quality=90) if p.suffix == ".jpg" else im.save(p)

    return {
        "run_id": task["run_id"], "config_id": task["config_id"], "variavel": task["variavel"],
        "imagem": task["image_name"], "seed": task["seed"],
        **{f"v:{k}": v for k, v in task["valores"].items()},
        **metrics,
        "perdida": lost,
        "notas": "; ".join(info.notes + (["imagem perdida (praticamente uniforme)"] if lost else [])),
        "segundos": round(time.perf_counter() - t0, 3),
    }


# ---------------------------------------------------------------------------
# Orquestração
# ---------------------------------------------------------------------------

def _fieldnames(plan: Plan) -> list[str]:
    return (["run_id", "config_id", "variavel", "imagem", "seed"]
            + [f"v:{v.key}" for v in plan.variables]
            + [m.key for m in VISIBILITY] + [m.key for m in CATALOG] + ["perdida", "notas", "segundos"])


def done_run_ids(results: Path) -> set[str]:
    if not results.exists():
        return set()
    with open(results, newline="", encoding="utf-8") as f:
        return {r["run_id"] for r in csv.DictReader(f)}


def write_manifest(plan: Plan) -> None:
    plan.out_dir.mkdir(parents=True, exist_ok=True)
    (plan.out_dir / "experimento.json").write_text(json.dumps({
        "spec": plan.spec.model_dump(),
        "fingerprint": plan.spec.fingerprint(),
        "generator_version": GENERATOR_VERSION,
        "analysis_version": ANALYSIS_VERSION,
        "imagens": [{"arquivo": p.name, "caminho": str(p), "sha256": plan.image_sha[str(p)]} for p in plan.images],
        "pipeline_base": plan.base,
        "variaveis": [v.model_dump() for v in plan.variables],
        "criado_em": datetime.now(timezone.utc).isoformat(),
    }, indent=2, ensure_ascii=False), encoding="utf-8")
    (plan.out_dir / "configuracoes.json").write_text(
        json.dumps([c.model_dump() for c in plan.configs], indent=1, ensure_ascii=False), encoding="utf-8"
    )


def check_fingerprint(plan: Plan) -> None:
    """Impede misturar resultados de especificações diferentes na mesma pasta."""
    manifest = plan.out_dir / "experimento.json"
    if manifest.exists():
        old = json.loads(manifest.read_text(encoding="utf-8")).get("fingerprint")
        if old and old != plan.spec.fingerprint():
            raise RuntimeError(
                f"A pasta {plan.out_dir} já tem um experimento com outra especificação. "
                "Mude o campo 'nome' para criar um novo acervo (ou apague a pasta antiga)."
            )


def run(plan: Plan, workers: int, progress: Callable[[int, int, float], None] | None = None) -> dict:
    check_fingerprint(plan)
    write_manifest(plan)
    results = plan.out_dir / "resultados.csv"
    done = done_run_ids(results)
    pending = [t for t in plan.tasks if t["run_id"] not in done]
    fields = _fieldnames(plan)
    new_file = not results.exists()

    t_start = time.perf_counter()
    completed = 0
    with open(results, "a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        if new_file:
            writer.writeheader()

        def record(row: dict) -> None:
            nonlocal completed
            writer.writerow(row)
            completed += 1
            if completed % 10 == 0 or completed == len(pending):
                f.flush()
            if progress:
                progress(completed, len(pending), time.perf_counter() - t_start)

        if workers <= 1:
            for t in pending:
                record(execute(t))
        else:
            for var in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
                os.environ.setdefault(var, "1")  # um núcleo por processo
            ex = ProcessPoolExecutor(max_workers=workers, initializer=_lower_priority)
            try:
                futures = [ex.submit(execute, t) for t in pending]
                for fut in as_completed(futures):
                    record(fut.result())
            except BaseException:
                ex.shutdown(wait=False, cancel_futures=True)
                raise
            ex.shutdown()

    return {"executados": completed, "ja_existentes": len(done), "segundos": time.perf_counter() - t_start}
