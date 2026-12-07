"""Fase 0: extrai da dissertação (PDF) as imagens de referência e as paletas geradas em R.

Uso (a partir de backend/):
    python -m uv run python scripts/fase0_referencias.py ../raphael-francsco-dissertacao_compressed.pdf

Saída em data/referencia/dissertacao/:
    figXX-*.jpg               imagens das obras (como estão no PDF, recomprimidas)
    r-palettes/*.csv          paletas R lidas das figuras (colunas R, G, B[, Pct])

ATENÇÃO: o PDF é a versão comprimida. As imagens não são os arquivos originais usados no R
em 2022, e as paletas são lidas de figuras JPEG. A comparação é aproximada por natureza.
"""

from __future__ import annotations

import csv
import io
import sys
from pathlib import Path

import numpy as np
import pymupdf
from PIL import Image

# xref das imagens no PDF comprimido -> nome. Mapeamento conferido visualmente e pelas legendas.
FIGURES = {
    300: "fig05-databend-autoral",          # Figura 5: composição em databend (analisada no R)
    317: "fig08-jose-irion-neto",           # Figura 8: "Sem título", José Irion Neto
    321: "fig09-mathieu-st-pierre",         # Figura 9: "Red Sun", Mathieu St-Pierre
    324: "fig10-max-capacity",              # Figura 10: "Bring back the 80's", Max Capacity
    328: "fig11-rosa-menkman",              # Figura 11: "Glitch studies manifesto", Rosa Menkman
}
FIG06_CLUSTERS = 303                         # Figura 6: barra "KMeans color clusters (8 clusters)" do R
# Questão 1 do formulário (Apêndice A, p. 99): 5 tabelas de 8 cores, em ordem de aparição.
FORM_PALETTES = {563: "form-q1-1", 566: "form-q1-2", 569: "form-q1-3", 572: "form-q1-4", 575: "form-q1-5"}


def extract(doc: pymupdf.Document, xref: int) -> Image.Image:
    info = doc.extract_image(xref)
    return Image.open(io.BytesIO(info["image"])).convert("RGB")


def read_bar_palette(img: Image.Image, min_width: int = 3) -> list[tuple[np.ndarray, float]]:
    """Lê a barra de clusters do colordistance: segmentos contíguos com largura proporcional ao Pct."""
    a = np.asarray(img, dtype=np.float64) / 255.0
    nonwhite = (a.min(axis=2) < 0.9).mean(axis=1)
    rows = np.where(nonwhite > 0.8)[0]
    band = a[rows[len(rows) // 4]: rows[3 * len(rows) // 4]]   # miolo vertical da barra
    line = np.median(band, axis=0)                              # (W, 3)
    cols = np.where(line.min(axis=1) < 0.95)[0]
    line = line[cols.min(): cols.max() + 1]

    segments: list[list[int]] = [[0, 0]]
    for x in range(1, len(line)):
        if np.abs(line[x] - line[x - 1]).max() > 0.15:
            segments.append([x, x])
        else:
            segments[-1][1] = x
    segments = [s for s in segments if s[1] - s[0] + 1 >= min_width]   # descarta bordas JPEG
    total = sum(s[1] - s[0] + 1 for s in segments)
    return [
        (np.median(line[s[0] + 1: s[1]], axis=0), (s[1] - s[0] + 1) / total) for s in segments
    ]


def read_swatch_grid(img: Image.Image, cols: int = 4, rows: int = 2) -> list[np.ndarray]:
    """Lê uma grade de amostras de cor, evitando o círculo numerado no centro inferior de cada célula."""
    a = np.asarray(img, dtype=np.float64) / 255.0
    h, w = a.shape[0] / rows, a.shape[1] / cols
    colors = []
    for r in range(rows):
        for c in range(cols):
            y0, x0 = int(r * h), int(c * w)
            patch = a[y0 + int(0.12 * h): y0 + int(0.40 * h), x0 + int(0.12 * w): x0 + int(0.88 * w)]
            colors.append(np.median(patch.reshape(-1, 3), axis=0))
    return colors


def write_csv(path: Path, colors, pcts=None) -> None:
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["R", "G", "B"] + (["Pct"] if pcts is not None else []))
        for i, col in enumerate(colors):
            w.writerow([f"{v:.4f}" for v in col] + ([f"{pcts[i]:.4f}"] if pcts is not None else []))


def main(pdf: Path) -> None:
    out = Path(__file__).resolve().parents[2] / "data" / "referencia" / "dissertacao"
    pal_dir = out / "r-palettes"
    pal_dir.mkdir(parents=True, exist_ok=True)
    doc = pymupdf.open(pdf)

    for xref, name in FIGURES.items():
        info = doc.extract_image(xref)
        (out / f"{name}.{info['ext']}").write_bytes(info["image"])
        print(f"imagem  {name}.{info['ext']}  {info['width']}x{info['height']}")

    bar = read_bar_palette(extract(doc, FIG06_CLUSTERS))
    write_csv(pal_dir / "fig06-r-clusters.csv", [c for c, _ in bar], [p for _, p in bar])
    print(f"paleta  fig06-r-clusters.csv  ({len(bar)} clusters)")
    if len(bar) != 8:
        print("  AVISO: esperados 8 clusters na Figura 6", file=sys.stderr)

    for xref, name in FORM_PALETTES.items():
        write_csv(pal_dir / f"{name}.csv", read_swatch_grid(extract(doc, xref)))
        print(f"paleta  {name}.csv  (8 cores, sem proporções)")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
