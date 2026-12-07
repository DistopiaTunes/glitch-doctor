"""Linha de comando: `glitch analyze`, `glitch compare-r`, `glitch samples`."""

from __future__ import annotations

import csv
import json
import sys
from pathlib import Path
from typing import Annotated, Optional

import typer
from PIL import Image

from glitch_core.compare import compare_palettes, palette_arrays, read_palette_csv
from glitch_core.io import find_images, sha256_file
from glitch_core.schemas import ChromaticAnalysis, ChromaticParams

app = typer.Typer(help="Glitch Doctor: análise e geração de glitch art.", no_args_is_help=True)


@app.callback()
def _setup() -> None:
    # Consoles Windows usam cp1252 por padrão e quebram com →, Δ etc.
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")


def _rgb_triplet(value: Optional[str]) -> Optional[tuple[float, float, float]]:
    if value is None:
        return None
    parts = [float(v) for v in value.split(",")]
    if len(parts) != 3:
        raise typer.BadParameter("use três valores separados por vírgula, ex.: 0.99,0.99,0.99")
    return tuple(parts)  # type: ignore[return-value]


@app.command()
def analyze(
    paths: Annotated[list[Path], typer.Argument(help="Imagens ou pastas (busca recursiva)")],
    out: Annotated[Path, typer.Option(help="Pasta de saída")] = Path("../data/results"),
    k: int = 8,
    sample_size: int = 20000,
    seed: int = 0,
    n_init: int = 10,
    exclude_lower: Annotated[Optional[str], typer.Option(help="ex.: 0.99,0.99,0.99")] = None,
    exclude_upper: Annotated[Optional[str], typer.Option(help="ex.: 1,1,1")] = None,
    plots: Annotated[bool, typer.Option(help="Gera paleta PNG e cubo RGB (PNG + HTML)")] = True,
) -> None:
    """Análise completa (cromática, espacial, estrutural, estatística) de cada imagem."""
    import numpy as np

    from glitch_core.analysis.full import analyze_image_file
    from glitch_core.metrics import extract

    params = ChromaticParams(
        k=k, sample_size=sample_size, seed=seed, n_init=n_init,
        exclude_lower=_rgb_triplet(exclude_lower), exclude_upper=_rgb_triplet(exclude_upper),
    )
    images = find_images(paths)
    if not images:
        typer.echo("Nenhuma imagem encontrada.", err=True)
        raise typer.Exit(1)

    out.mkdir(parents=True, exist_ok=True)
    summary = []
    for img_path in images:
        sha = sha256_file(img_path)
        folder = out / f"{img_path.stem}-{sha[:8]}"
        full = analyze_image_file(img_path, params, artifacts_dir=folder)
        analysis = full.chromatic
        (folder / "analysis.json").write_text(full.model_dump_json(indent=2), encoding="utf-8")
        if plots:
            from glitch_core import plots as P

            pixels = np.array(json.loads((folder / "pixels.json").read_text())) / 255.0
            P.palette_strip(analysis, folder / "palette.png")
            P.rgb_cube_png(analysis, pixels, folder / "rgb_cube.png")
            P.rgb_cube_html(analysis, pixels, folder / "rgb_cube.html")
        pv = analysis.pixel_vertex
        summary.append({
            "image": str(img_path),
            "sha256": sha,
            **{k_: round(v, 4) for k_, v in extract(full.model_dump()).items()},
            "palette_rgb": " ".join(c.hex for c in analysis.palette_rgb.clusters),
            "result_dir": str(folder),
        })
        typer.echo(
            f"{img_path.name}: índice vértices (pixels) {pv.proximity_index:.3f} "
            f"[acaso {pv.baseline_uniform:.3f}] → {folder}"
        )

    with open(out / "summary.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(summary[0]))
        writer.writeheader()
        writer.writerows(summary)
    typer.echo(f"\n{len(summary)} imagem(ns) analisada(s). Resumo: {out / 'summary.csv'}")


@app.command("compare-r")
def compare_r(
    analysis_json: Annotated[Path, typer.Argument(help="analysis.json gerado por `glitch analyze`")],
    r_csv: Annotated[Path, typer.Argument(help="CSV exportado do R (colunas R, G, B, Pct)")],
    space: Annotated[str, typer.Option(help="Paleta Python a comparar: rgb ou lab")] = "rgb",
    tolerance: Annotated[float, typer.Option(help="ΔE2000 médio máximo aceito")] = 5.0,
) -> None:
    """Compara uma paleta do R (2023) com a paleta Python da mesma imagem."""
    raw = json.loads(analysis_json.read_text(encoding="utf-8"))
    analysis = ChromaticAnalysis.model_validate(raw.get("chromatic", raw))  # aceita v1 e v2
    pal = analysis.palette_rgb if space == "rgb" else analysis.palette_lab
    ref_rgb, ref_pct = read_palette_csv(r_csv)
    cand_rgb, cand_pct = palette_arrays(pal)
    result = compare_palettes(ref_rgb, cand_rgb, ref_pct, cand_pct, tolerance)

    typer.echo(f"{'R (2023)':>10}  {'Python':>10}  {'ΔE2000':>7}  {'%R':>6}  {'%Py':>6}")
    for p in result.pairs:
        rp = f"{p.reference_proportion:.1%}" if p.reference_proportion is not None else "-"
        cp = f"{p.candidate_proportion:.1%}" if p.candidate_proportion is not None else "-"
        typer.echo(f"{p.reference_hex:>10}  {p.candidate_hex:>10}  {p.delta_e:7.2f}  {rp:>6}  {cp:>6}")
    typer.echo(
        f"\nΔE médio {result.mean_delta_e:.2f} · máx {result.max_delta_e:.2f}"
        + (f" · ponderado {result.weighted_delta_e:.2f}" if result.weighted_delta_e is not None else "")
        + f" → {'OK' if result.passed else 'FORA DA TOLERÂNCIA'} (tolerância {tolerance})"
    )
    out = analysis_json.parent / f"compare-r-{space}.json"
    out.write_text(json.dumps(result.model_dump(), indent=2), encoding="utf-8")
    typer.echo(f"Salvo em {out}")
    if not result.passed:
        raise typer.Exit(2)


@app.command()
def generate(
    image: Annotated[Path, typer.Argument(help="Imagem de origem")],
    params_json: Annotated[Path, typer.Argument(help="JSON de parâmetros (GeneratorParams)")],
    out: Annotated[Path, typer.Option(help="Arquivo PNG de saída")] = Path("../data/generated/out.png"),
    seed: Annotated[Optional[int], typer.Option(help="Sobrescreve a seed do JSON")] = None,
) -> None:
    """Gera uma imagem com o gerador canônico e salva os parâmetros ao lado (.json)."""
    from glitch_core.generator import generate_from_file
    from glitch_core.generator.schemas import GeneratorParams
    from glitch_core.samples import to_uint8

    params = GeneratorParams.model_validate_json(params_json.read_text(encoding="utf-8"))
    if seed is not None:
        params = params.model_copy(update={"seed": seed})
    img, info = generate_from_file(image, params)
    out.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(to_uint8(img)).save(out)
    record = {"source": str(image), "source_sha256": sha256_file(image),
              "params": params.model_dump(), "info": info.model_dump()}
    out.with_suffix(".json").write_text(json.dumps(record, indent=2, ensure_ascii=False), encoding="utf-8")
    typer.echo(f"{out} ({info.width}x{info.height}, {info.process_category})")
    for n in info.notes:
        typer.echo(f"  nota: {n}")


@app.command()
def samples(
    out: Annotated[Path, typer.Option(help="Pasta de saída")] = Path("../data/samples"),
    n: int = 3,
) -> None:
    """Gera imagens sintéticas de teste (grade de vértices + glitches procedurais)."""
    from glitch_core.samples import synthetic_glitch, to_uint8, vertex_blocks

    out.mkdir(parents=True, exist_ok=True)
    Image.fromarray(to_uint8(vertex_blocks())).save(out / "vertices.png")
    for i in range(n):
        Image.fromarray(to_uint8(synthetic_glitch(seed=i))).save(out / f"synthetic-{i:02d}.png")
    typer.echo(f"{n + 1} imagens em {out}")


experiment_app = typer.Typer(help="Experimentos automáticos em lote (especificação YAML → acervo + relatório).",
                              no_args_is_help=True)
app.add_typer(experiment_app, name="experiment")


def _default_workers() -> int:
    import os

    return max(1, min(8, (os.cpu_count() or 2) - 2))


def _hms(s: float) -> str:
    s = int(round(s))
    return f"{s // 3600}h{s % 3600 // 60:02d}m" if s >= 3600 else f"{s // 60}m{s % 60:02d}s"


@experiment_app.command("run")
def experiment_run(
    spec_yaml: Annotated[Path, typer.Argument(help="Arquivo .yaml do experimento")],
    workers: Annotated[Optional[int], typer.Option(help="Processos em paralelo (padrão: núcleos − 2, até 8)")] = None,
    out_root: Annotated[Optional[Path], typer.Option(help="Pasta-mãe dos acervos (padrão: data/experiments)")] = None,
    dry_run: Annotated[bool, typer.Option("--dry-run", help="Só mostra o plano")] = False,
    yes: Annotated[bool, typer.Option("--yes", "-y", help="Não pede confirmação")] = False,
) -> None:
    """Roda um experimento. Interrompido (Ctrl+C), continua de onde parou ao rodar de novo."""
    import shutil

    from glitch_core.experiments.doc import write_parametros
    from glitch_core.experiments.report import build_report
    from glitch_core.experiments.runner import done_run_ids, make_plan, run
    from glitch_core.experiments.spec import load_spec

    spec = load_spec(spec_yaml)
    plan = make_plan(spec, out_root)
    workers = workers or _default_workers()
    done = done_run_ids(plan.out_dir / "resultados.csv")
    pending = sum(t["run_id"] not in done for t in plan.tasks)

    typer.echo(f"Experimento '{spec.nome}' → {plan.out_dir}")
    typer.echo(f"  {len(plan.images)} imagens × {len(plan.configs)} configurações × {len(spec.seed_list)} seeds"
               f" (+ originais) = {plan.n_runs} testes")
    typer.echo(f"  variáveis: {', '.join(v.key for v in plan.variables)}")
    if done:
        typer.echo(f"  já feitos: {plan.n_runs - pending}; faltam {pending}")
    typer.echo(f"  {workers} processos em prioridade baixa · tempo estimado ~{_hms(plan.estimate_seconds(workers, pending))}"
               f" · disco ~{plan.estimate_mb():.0f} MB")
    if dry_run:
        return
    if pending and not yes and not typer.confirm("Rodar agora?", default=True):
        raise typer.Exit(1)

    def progress(i: int, n: int, elapsed: float) -> None:
        if i % 5 and i != n:
            return
        eta = elapsed / i * (n - i)
        typer.echo(f"\r  {i}/{n} ({i / n:.0%}) · {_hms(elapsed)} decorridos · faltam ~{_hms(eta)}   ", nl=(i == n))

    try:
        res = run(plan, workers, progress)
    except KeyboardInterrupt:
        typer.echo("\nInterrompido. Rode o mesmo comando para continuar de onde parou.")
        raise typer.Exit(130)
    except RuntimeError as e:
        typer.echo(f"Erro: {e}", err=True)
        raise typer.Exit(2)

    dest = plan.out_dir / "experimento.yaml"
    if spec_yaml.resolve() != dest.resolve():
        shutil.copyfile(spec_yaml, dest)
    write_parametros(plan.out_dir)
    report = build_report(plan.out_dir)
    typer.echo(f"Pronto: {res['executados']} testes em {_hms(res['segundos'])}.")
    typer.echo(f"  relatório: {report}")
    typer.echo(f"  parâmetros: {plan.out_dir / 'PARAMETROS.md'}")


@experiment_app.command("report")
def experiment_report(
    out_dir: Annotated[Path, typer.Argument(help="Pasta do acervo (data/experiments/<nome>)")],
) -> None:
    """Refaz PARAMETROS.md e relatorio.html a partir dos resultados (também de um experimento parcial)."""
    from glitch_core.experiments.doc import write_parametros
    from glitch_core.experiments.report import build_report

    write_parametros(out_dir)
    typer.echo(build_report(out_dir))


@experiment_app.command("regenerate")
def experiment_regenerate(
    out_dir: Annotated[Path, typer.Argument(help="Pasta do acervo")],
    config_id: Annotated[str, typer.Argument(help="Ex.: c0042 ou base")],
    imagem: Annotated[str, typer.Argument(help="Nome do arquivo de origem, ex.: pintura.jpg")],
    seed: int = 0,
    max_side: Annotated[Optional[int], typer.Option(help="Outra resolução (deixa de ser idêntica ao teste)")] = None,
    out: Annotated[Optional[Path], typer.Option(help="Arquivo de saída (PNG)")] = None,
) -> None:
    """Refaz uma imagem de um experimento, em PNG (por exemplo, em resolução maior para impressão)."""
    from glitch_core.generator import generate_from_file
    from glitch_core.generator.schemas import GeneratorParams
    from glitch_core.samples import to_uint8

    exp = json.loads((out_dir / "experimento.json").read_text(encoding="utf-8"))
    configs = {c["config_id"]: c for c in json.loads((out_dir / "configuracoes.json").read_text(encoding="utf-8"))}
    if config_id not in configs:
        raise typer.BadParameter(f"configuração {config_id!r} não existe neste experimento")
    src = next((Path(i["caminho"]) for i in exp["imagens"] if i["arquivo"] == imagem), None)
    if src is None or not src.exists():
        raise typer.BadParameter(f"imagem {imagem!r} não encontrada")
    if sha256_file(src) != next(i["sha256"] for i in exp["imagens"] if i["arquivo"] == imagem):
        typer.echo("Aviso: a imagem de origem mudou desde o experimento; o resultado será diferente.", err=True)
    side = max_side or exp["spec"]["max_side"]
    params = GeneratorParams.model_validate({"seed": seed, "max_side": side, "operations": configs[config_id]["operations"]})
    img, _ = generate_from_file(src, params)
    out = out or out_dir / "regeneradas" / f"{config_id}_{Path(imagem).stem}_s{seed}_{side}px.png"
    out.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(to_uint8(img)).save(out)
    typer.echo(out)


if __name__ == "__main__":
    app()
