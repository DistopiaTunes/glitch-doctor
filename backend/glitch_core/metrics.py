"""Catálogo de métricas escalares: usado em resumos, varreduras e gráficos.

Cada métrica aponta para um caminho dentro de FullAnalysis (notação com pontos; índices numéricos
para listas/tuplas). Para adicionar uma métrica nova, basta incluí-la aqui.
"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel


class Metric(BaseModel):
    key: str
    path: str
    label: str
    group: str
    description: str = ""


CATALOG: list[Metric] = [
    Metric(key="vertex_index", path="chromatic.pixel_vertex.proximity_index", group="cromática",
           label="Índice de vértices RGB (pixels)", description="1 = vértices; 0.445 = acaso"),
    Metric(key="vertex_near", path="chromatic.pixel_vertex.near_fraction", group="cromática",
           label="Fração de pixels próximos a vértices"),
    Metric(key="colorfulness", path="chromatic.global_stats.colorfulness", group="cromática",
           label="Colorfulness"),
    Metric(key="saturation", path="chromatic.global_stats.mean_saturation", group="cromática",
           label="Saturação média"),
    Metric(key="band_orientation", path="spatial.band_orientation", group="espacial",
           label="Orientação das faixas", description="+1 horizontal, -1 vertical"),
    Metric(key="coherence_anisotropy", path="spatial.coherence_anisotropy", group="espacial",
           label="Anisotropia de coerência"),
    Metric(key="fragmentation", path="spatial.fragmented_fraction", group="espacial",
           label="Fragmentação (fração em fragmentos)"),
    Metric(key="components", path="spatial.components_per_10k", group="espacial",
           label="Componentes de cor / 10k px"),
    Metric(key="edge_orientation", path="structural.edge_orientation_index", group="estrutural",
           label="Orientação das bordas", description="+1 horizontal, -1 vertical"),
    Metric(key="edge_density", path="structural.edge_density", group="estrutural",
           label="Densidade de bordas"),
    Metric(key="blockiness_8", path="structural.blockiness_8", group="estrutural",
           label="Grade de blocos 8×8"),
    Metric(key="repetition", path="structural.repetition_strength", group="estrutural",
           label="Força de repetição"),
    Metric(key="channel_misalignment", path="structural.channel_misalignment", group="estrutural",
           label="Desalinhamento de canais (px)"),
    Metric(key="luminance_entropy", path="statistical.luminance_entropy", group="estatística",
           label="Entropia de luminância"),
    Metric(key="local_entropy", path="statistical.local_entropy_mean", group="estatística",
           label="Entropia local média"),
    Metric(key="palette_entropy", path="statistical.palette_entropy", group="estatística",
           label="Entropia da paleta"),
    Metric(key="high_freq", path="statistical.spectral_bands.high", group="frequência",
           label="Potência em alta frequência"),
    Metric(key="spectral_orientation", path="statistical.spectral_orientation_index", group="frequência",
           label="Orientação espectral", description="+1 horizontal, -1 vertical"),
    Metric(key="periodicity", path="statistical.periodicity_peak", group="frequência",
           label="Periodicidade (pico espectral)"),
]
BY_KEY = {m.key: m for m in CATALOG}


def get_path(data: Any, path: str) -> Any:
    for part in path.split("."):
        data = data[int(part)] if isinstance(data, (list, tuple)) else data[part]
    return data


def extract(analysis_dict: dict) -> dict[str, float]:
    """Todas as métricas do catálogo a partir de FullAnalysis.model_dump()."""
    return {m.key: float(get_path(analysis_dict, m.path)) for m in CATALOG}
