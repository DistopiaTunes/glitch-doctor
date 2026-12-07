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


if __name__ == "__main__":
    app()
