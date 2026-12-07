"""Linha de comando: `glitch analyze`, `glitch compare-r`, `glitch samples`."""

from __future__ import annotations

import csv
import json
import sys
from pathlib import Path
from typing import Annotated, Optional

import typer
from PIL import Image

from glitch_core.analysis.chromatic import analyze_file
from glitch_core.compare import compare_palettes, palette_arrays, read_palette_csv
from glitch_core.io import find_images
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
    """Análise cromática (K-means RGB/CIELAB + vértices do cubo RGB) de cada imagem."""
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
        analysis, pixels = analyze_file(img_path, params)
        folder = out / f"{img_path.stem}-{analysis.image.sha256[:8]}"
        folder.mkdir(exist_ok=True)
        (folder / "analysis.json").write_text(analysis.model_dump_json(indent=2), encoding="utf-8")
        if plots:
            from glitch_core import plots as P

            P.palette_strip(analysis, folder / "palette.png")
            P.rgb_cube_png(analysis, pixels, folder / "rgb_cube.png")
            P.rgb_cube_html(analysis, pixels, folder / "rgb_cube.html")
        pv = analysis.pixel_vertex
        summary.append({
            "image": str(img_path),
            "sha256": analysis.image.sha256,
            "vertex_index_pixels": round(pv.proximity_index, 4),
            "vertex_near_fraction": round(pv.near_fraction, 4),
            "vertex_index_centroids_rgb": round(analysis.palette_rgb.vertex_proximity, 4),
            "vertex_index_centroids_lab": round(analysis.palette_lab.vertex_proximity, 4),
            "colorfulness": round(analysis.global_stats.colorfulness, 2),
            "mean_saturation": round(analysis.global_stats.mean_saturation, 4),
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
    analysis = ChromaticAnalysis.model_validate_json(analysis_json.read_text(encoding="utf-8"))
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
