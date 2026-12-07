"""Visualizações da análise cromática: faixa de paleta e cubo RGB (PNG e HTML interativo).

O cubo RGB retoma o gráfico de dispersão 3D (scatter3dClusters) usado na dissertação.
"""

from __future__ import annotations

import itertools
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

from glitch_core.analysis.chromatic import RGB_VERTICES  # noqa: E402
from glitch_core.schemas import ChromaticAnalysis, Palette  # noqa: E402

CUBE_EDGES = [
    (a, b)
    for a, b in itertools.combinations(RGB_VERTICES.keys(), 2)
    if sum(x != y for x, y in zip(a, b)) == 1
]


def _subsample(pixels: np.ndarray, n: int, seed: int = 0) -> np.ndarray:
    if len(pixels) <= n:
        return pixels
    return pixels[np.random.default_rng(seed).choice(len(pixels), n, replace=False)]


def palette_strip(analysis: ChromaticAnalysis, out: Path) -> Path:
    """Duas faixas (K-means em RGB e em CIELAB), com largura proporcional à dominância."""
    fig, axes = plt.subplots(2, 1, figsize=(10, 2.6))
    for ax, pal in zip(axes, (analysis.palette_rgb, analysis.palette_lab)):
        _draw_strip(ax, pal)
    fig.suptitle(Path(analysis.image.path).name, fontsize=10)
    fig.tight_layout()
    fig.savefig(out, dpi=150)
    plt.close(fig)
    return out


def _draw_strip(ax, pal: Palette) -> None:
    x = 0.0
    for c in pal.clusters:
        ax.barh(0, c.proportion, left=x, color=c.rgb, edgecolor="none")
        if c.proportion > 0.06:
            lum = 0.299 * c.rgb[0] + 0.587 * c.rgb[1] + 0.114 * c.rgb[2]
            ax.text(
                x + c.proportion / 2, 0, f"{c.hex}\n{c.proportion:.0%}",
                ha="center", va="center", fontsize=7,
                color="black" if lum > 0.5 else "white",
            )
        x += c.proportion
    ax.set_xlim(0, 1)
    ax.set_yticks([])
    ax.set_xticks([])
    ax.set_ylabel(f"K-means\n{pal.color_space.upper()}", rotation=0, ha="right", va="center", fontsize=8)
    ax.set_title(f"proximidade aos vértices (centróides): {pal.vertex_proximity:.3f}", fontsize=8, loc="right")


def rgb_cube_png(
    analysis: ChromaticAnalysis, pixels: np.ndarray, out: Path, n_points: int = 2048
) -> Path:
    pts = _subsample(pixels, n_points)
    fig = plt.figure(figsize=(7, 7))
    ax = fig.add_subplot(projection="3d")
    for a, b in CUBE_EDGES:
        ax.plot(*zip(a, b), color="0.6", lw=0.6)
    ax.scatter(pts[:, 0], pts[:, 1], pts[:, 2], c=pts, s=4, alpha=0.5, depthshade=False)
    centers = np.array([c.rgb for c in analysis.palette_rgb.clusters])
    sizes = np.array([c.proportion for c in analysis.palette_rgb.clusters])
    ax.scatter(
        centers[:, 0], centers[:, 1], centers[:, 2],
        c=centers, s=80 + 2400 * sizes, edgecolors="black", linewidths=1, depthshade=False,
    )
    for v, name in RGB_VERTICES.items():
        ax.text(*v, f" {name}", fontsize=7, color="0.3")
    ax.set_xlabel("R")
    ax.set_ylabel("G")
    ax.set_zlabel("B")
    ax.set_title(
        f"{Path(analysis.image.path).name}\n"
        f"índice de vértices (pixels): {analysis.pixel_vertex.proximity_index:.3f}"
        f"  ·  acaso: {analysis.pixel_vertex.baseline_uniform:.3f}",
        fontsize=9,
    )
    fig.tight_layout()
    fig.savefig(out, dpi=150)
    plt.close(fig)
    return out


def rgb_cube_html(
    analysis: ChromaticAnalysis, pixels: np.ndarray, out: Path, n_points: int = 4096
) -> Path:
    """Cubo RGB interativo (Plotly). Requer internet para carregar plotly.js da CDN."""
    import plotly.graph_objects as go

    pts = _subsample(pixels, n_points)
    to_css = lambda c: f"rgb({int(c[0]*255)},{int(c[1]*255)},{int(c[2]*255)})"  # noqa: E731
    fig = go.Figure()
    for a, b in CUBE_EDGES:
        fig.add_trace(go.Scatter3d(
            x=[a[0], b[0]], y=[a[1], b[1]], z=[a[2], b[2]], mode="lines",
            line=dict(color="#999", width=2), hoverinfo="skip", showlegend=False,
        ))
    fig.add_trace(go.Scatter3d(
        x=pts[:, 0], y=pts[:, 1], z=pts[:, 2], mode="markers", name="pixels",
        marker=dict(size=2, color=[to_css(p) for p in pts], opacity=0.6),
        hoverinfo="skip",
    ))
    cl = analysis.palette_rgb.clusters
    fig.add_trace(go.Scatter3d(
        x=[c.rgb[0] for c in cl], y=[c.rgb[1] for c in cl], z=[c.rgb[2] for c in cl],
        mode="markers", name="centróides (K-means RGB)",
        marker=dict(
            size=[8 + 60 * c.proportion for c in cl], color=[c.hex for c in cl],
            line=dict(color="black", width=2),
        ),
        text=[f"{c.hex} · {c.proportion:.1%} · → {c.nearest_vertex} (d={c.vertex_distance:.2f})" for c in cl],
        hoverinfo="text",
    ))
    fig.update_layout(
        title=f"{Path(analysis.image.path).name}: cubo RGB",
        scene=dict(xaxis_title="R", yaxis_title="G", zaxis_title="B", aspectmode="cube"),
        margin=dict(l=0, r=0, t=40, b=0),
    )
    fig.write_html(out, include_plotlyjs="cdn")
    return out
