"""Catálogo de métricas escalares: usado em resumos, varreduras, relatórios e no glossário.

Cada métrica aponta para um caminho dentro de FullAnalysis (notação com pontos; índices numéricos
para listas/tuplas). Para adicionar uma métrica nova, basta incluí-la aqui, com a explicação.

`explain` (o que mede) e `read` (como ler) são escritos para leitores sem formação técnica: são o
glossário exibido no relatório e na interface.
"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel


class Metric(BaseModel):
    key: str
    path: str
    label: str
    group: str
    description: str = ""   # resumo curto (legado; usado em dicas da interface)
    explain: str = ""       # o que mede, em linguagem simples
    read: str = ""          # como ler os valores


CATALOG: list[Metric] = [
    # --- cor -----------------------------------------------------------------------------------
    Metric(key="vertex_index", path="chromatic.pixel_vertex.proximity_index", group="cromática",
           label="Índice de vértices RGB (pixels)", description="1 = vértices; 0.445 = acaso",
           explain="O quanto as cores da imagem estão perto das 8 cores puras do cubo RGB (preto, branco, "
                   "vermelho, verde, azul, ciano, magenta, amarelo). É a hipótese da dissertação.",
           read="1 = só cores puras. 0,445 = o que se espera de cores sorteadas ao acaso. "
                "Abaixo de 0,445 = cores intermediárias, acinzentadas ou terrosas."),
    Metric(key="vertex_near", path="chromatic.pixel_vertex.near_fraction", group="cromática",
           label="Fração de pixels próximos a vértices",
           explain="Que parte dos pixels está praticamente em cima de uma das 8 cores puras.",
           read="0 a 1. 0,2 = um quinto da imagem é cor pura (ou quase)."),
    Metric(key="colorfulness", path="chromatic.global_stats.colorfulness", group="cromática",
           label="Intensidade de cor (colorfulness)",
           explain="Quão vivas e variadas são as cores no conjunto (medida de Hasler e Süsstrunk, 2003).",
           read="0 = cinza. ~30 = pouco colorida. ~60 = bem colorida. Acima de ~100 = extremamente colorida."),
    Metric(key="saturation", path="chromatic.global_stats.mean_saturation", group="cromática",
           label="Saturação média",
           explain="Em média, quão 'puras' são as cores: o oposto de acinzentadas ou desbotadas.",
           read="0 a 1. 0 = só tons de cinza; perto de 1 = cores puras."),
    # --- organização no espaço -------------------------------------------------------------------
    Metric(key="band_orientation", path="spatial.band_orientation", group="espacial",
           label="Orientação das faixas", description="+1 horizontal, -1 vertical",
           explain="Se a imagem é organizada em faixas: compara o quanto o brilho muda de uma linha para "
                   "outra com o quanto muda de uma coluna para outra.",
           read="+1 = faixas horizontais. −1 = faixas verticais. Perto de 0 = sem faixas dominantes."),
    Metric(key="coherence_anisotropy", path="spatial.coherence_anisotropy", group="espacial",
           label="Direção da continuidade da cor",
           explain="'Anisotropia' quer dizer 'ter uma direção preferida'. Mede se a mesma cor continua mais "
                   "para o lado (horizontal) ou mais para baixo (vertical) entre pixels vizinhos.",
           read="Positivo = a cor se estende na horizontal; negativo = na vertical; 0 = sem direção. "
                "Os valores costumam ser pequenos: ±0,05 já indica direção clara."),
    Metric(key="fragmentation", path="spatial.fragmented_fraction", group="espacial",
           label="Fragmentação (fração em cacos)",
           explain="Que parte da imagem é feita de 'cacos': manchas de cor muito pequenas (menos de 0,1% da "
                   "imagem), separadas das áreas maiores da mesma cor.",
           read="0 = cores em áreas grandes e contínuas. Perto de 1 = imagem toda estilhaçada."),
    Metric(key="components", path="spatial.components_per_10k", group="espacial",
           label="Manchas de cor / 10 mil px",
           explain="Quantas manchas de cor separadas existem a cada 10 mil pixels.",
           read="Mais = imagem mais picotada. Compare entre imagens; o valor absoluto depende da resolução."),
    # --- estrutura -------------------------------------------------------------------------------
    Metric(key="edge_orientation", path="structural.edge_orientation_index", group="estrutural",
           label="Orientação das bordas", description="+1 horizontal, -1 vertical",
           explain="Se os contornos (onde o brilho muda bruscamente) correm mais na horizontal ou na vertical.",
           read="+1 = contornos horizontais. −1 = verticais. 0 = sem direção preferida."),
    Metric(key="edge_density", path="structural.edge_density", group="estrutural",
           label="Densidade de bordas",
           explain="Que parte dos pixels está sobre um contorno nítido.",
           read="0,05 = poucos contornos (imagem lisa). 0,3 ou mais = imagem muito recortada."),
    Metric(key="blockiness_8", path="structural.blockiness_8", group="estrutural",
           label="Grade de blocos 8×8",
           explain="Se há uma grade de quadradinhos de 8 px, como a que a compressão JPEG deixa: compara as "
                   "quebras exatamente nas fronteiras da grade com as quebras fora delas.",
           read="1 = sem grade. Acima de 1,3 = grade visível. Acima de 3 = blocos dominam a imagem."),
    Metric(key="repetition", path="structural.repetition_strength", group="estrutural",
           label="Força de repetição",
           explain="O quanto a imagem se parece com uma cópia deslocada de si mesma: trechos duplicados, "
                   "listras regulares, blocos repetidos.",
           read="0 = nada se repete. 1 = repetição perfeita."),
    Metric(key="channel_misalignment", path="structural.channel_misalignment", group="estrutural",
           label="Desalinhamento dos canais (px)",
           explain="Quantos pixels o vermelho ou o azul estão deslocados em relação ao verde (o efeito de "
                   "'óculos 3D' ou aberração cromática).",
           read="0 = canais alinhados. Medido até 32 px."),
    # --- estatística e frequência ------------------------------------------------------------------
    Metric(key="luminance_entropy", path="statistical.luminance_entropy", group="estatística",
           label="Variedade de tons (entropia de luminância)",
           explain="'Entropia' é uma medida de variedade ou imprevisibilidade. Aqui: quantos tons de claro a "
                   "escuro a imagem usa, e com que equilíbrio. Não diz nada sobre onde os tons estão.",
           read="0 = um único tom. 1 = todos os 256 tons de cinza usados por igual. Quedas grandes indicam "
                "áreas chapadas ou tons perdidos."),
    Metric(key="local_entropy", path="statistical.local_entropy_mean", group="estatística",
           label="Textura fina (entropia local)",
           explain="A mesma ideia de variedade, mas medida em janelinhas de ~9 px espalhadas pela imagem: "
                   "há textura e granulação em toda parte, ou áreas lisas e chapadas?",
           read="Alta = textura/grão por toda a imagem. Baixa = áreas lisas, chapadas, de cor uniforme."),
    Metric(key="palette_entropy", path="statistical.palette_entropy", group="estatística",
           label="Equilíbrio da paleta (entropia)",
           explain="Se as 8 cores principais (encontradas pelo K-means) ocupam áreas parecidas, ou se uma "
                   "ou duas dominam.",
           read="1 = as 8 cores dividem a imagem por igual. Perto de 0 = uma cor domina."),
    Metric(key="high_freq", path="statistical.spectral_bands.high", group="frequência",
           label="Detalhe fino (alta frequência)",
           explain="Que parte da 'energia' visual está em variações de poucos pixels: ruído, grão, "
                   "serrilhado, bordas muito finas (análise de Fourier).",
           read="0 a 1. Mais alto = mais detalhe fino e ruído; mais baixo = imagem mais suave."),
    Metric(key="spectral_orientation", path="statistical.spectral_orientation_index", group="frequência",
           label="Orientação espectral", description="+1 horizontal, -1 vertical",
           explain="Outra forma de detectar faixas, pela análise de frequência (Fourier): as estruturas são "
                   "mais horizontais ou verticais? Mais sensível a listras finas e regulares.",
           read="+1 = estruturas horizontais. −1 = verticais. 0 = sem direção."),
    Metric(key="periodicity", path="statistical.periodicity_peak", group="frequência",
           label="Ritmo regular (periodicidade)",
           explain="Se há um padrão que se repete em intervalos regulares (listras, grade, trama): mede o "
                   "quanto a frequência mais forte se destaca das outras.",
           read="Escala logarítmica e relativa: compare com a obra original. Mais alto = ritmo mais "
                "regular. (Imagens comuns já ficam em torno de 4, por causa da estrutura natural.)"),
]
BY_KEY = {m.key: m for m in CATALOG}

# Visibilidade: comparam o teste com a obra original (só existem nos experimentos em lote).
VISIBILITY: list[Metric] = [
    Metric(key="visible_change", path="", group="visibilidade", label="Mudança visível (fração da imagem)",
           explain="Que parte da imagem mudou a ponto de se notar, em relação à obra original na mesma "
                   "resolução. As duas são levemente desfocadas antes da comparação (como o olho vê à "
                   "distância), para que a simples compressão não conte como mudança.",
           read="0 = nada mudou. Abaixo de 0,02 (2%) = praticamente invisível. 0,5 = metade da imagem mudou."),
    Metric(key="delta_e", path="", group="visibilidade", label="Diferença média de cor (ΔE)",
           explain="Diferença média de cor entre o teste e a obra original, na escala CIELAB (feita para "
                   "acompanhar a percepção humana).",
           read="~2 = limite do perceptível. ~10 = diferença evidente. Acima de 30 = outra imagem."),
]
ALL_BY_KEY = {m.key: m for m in CATALOG + VISIBILITY}


def get_path(data: Any, path: str) -> Any:
    for part in path.split("."):
        data = data[int(part)] if isinstance(data, (list, tuple)) else data[part]
    return data


def extract(analysis_dict: dict) -> dict[str, float]:
    """Todas as métricas do catálogo a partir de FullAnalysis.model_dump()."""
    return {m.key: float(get_path(analysis_dict, m.path)) for m in CATALOG}


def visible_change(original, generated, work_side: int = 512) -> dict[str, float]:
    """Mudança perceptível entre duas imagens RGB [0, 1] do mesmo tamanho.

    Desfoque gaussiano de 2 px (na escala de 512 px) nos canais CIELAB antes de comparar: elimina as
    diferenças de compressão (que o olho integra) e preserva blocos, faixas e trocas de cor.
    """
    import numpy as np
    from scipy import ndimage
    from skimage.color import rgb2lab

    if original.shape != generated.shape:
        from PIL import Image

        h, w = original.shape[:2]
        im = Image.fromarray((np.clip(generated, 0, 1) * 255).round().astype(np.uint8)).resize((w, h))
        generated = np.asarray(im, dtype=np.float32) / 255.0
    sigma = 2.0 * max(original.shape[:2]) / work_side
    a = ndimage.gaussian_filter(rgb2lab(original), (sigma, sigma, 0))
    b = ndimage.gaussian_filter(rgb2lab(generated), (sigma, sigma, 0))
    d = np.linalg.norm(a - b, axis=-1)
    return {"visible_change": float((d > 10).mean()), "delta_e": float(d.mean())}
