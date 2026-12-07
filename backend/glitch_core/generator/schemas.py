"""Contrato de parâmetros do gerador (ESCOPO 5).

O mesmo JSON alimenta a versão canônica (Python, gera os arquivos oficiais) e o preview no
navegador (GLSL). O frontend constrói os controles a partir do JSON Schema destes modelos:
`title` vira o rótulo, `minimum`/`maximum` viram os limites do slider.
"""

from __future__ import annotations

from typing import Annotated, Literal, Union

from pydantic import BaseModel, Field

CATEGORY = "x-process-category"  # categoria de processo produzida pela operação (ESCOPO 4)


class ChannelShift(BaseModel):
    """Desloca os canais R, G e B independentemente (aberração cromática)."""

    model_config = {"title": "Deslocamento de canais", "json_schema_extra": {CATEGORY: "manipulado"}}
    op: Literal["channel_shift"] = "channel_shift"
    r_dx: int = Field(8, ge=-128, le=128, title="R: x (px)")
    r_dy: int = Field(0, ge=-128, le=128, title="R: y (px)")
    g_dx: int = Field(0, ge=-128, le=128, title="G: x (px)")
    g_dy: int = Field(0, ge=-128, le=128, title="G: y (px)")
    b_dx: int = Field(-8, ge=-128, le=128, title="B: x (px)")
    b_dy: int = Field(0, ge=-128, le=128, title="B: y (px)")


class Scanlines(BaseModel):
    """Faixas deslocadas lateralmente (interferência / tearing)."""

    model_config = {"title": "Interferência em faixas", "json_schema_extra": {CATEGORY: "manipulado"}}
    op: Literal["scanlines"] = "scanlines"
    orientation: Literal["horizontal", "vertical"] = Field("horizontal", title="Orientação")
    density: float = Field(0.15, ge=0, le=1, title="Densidade")
    max_shift: float = Field(0.2, ge=0, le=1, title="Deslocamento máximo (fração)")
    max_height: int = Field(12, ge=1, le=128, title="Altura máxima da faixa (px)")


class BlockShift(BaseModel):
    """Blocos deslocados ou substituídos por cores puras (macroblocos corrompidos)."""

    model_config = {"title": "Fragmentação em blocos", "json_schema_extra": {CATEGORY: "manipulado"}}
    op: Literal["block_shift"] = "block_shift"
    block_size: int = Field(16, ge=4, le=128, title="Tamanho do bloco (px)")
    amount: float = Field(0.1, ge=0, le=1, title="Fragmentação (fração de blocos)")
    max_offset: float = Field(0.25, ge=0, le=1, title="Deslocamento máximo (fração)")
    color_fraction: float = Field(0.3, ge=0, le=1, title="Fração de blocos com cor de vértice")
    max_run: int = Field(4, ge=1, le=32, title="Blocos por fragmento (máx.)")


class PixelSort(BaseModel):
    """Ordena pixels em intervalos de cada linha/coluna cujo critério está entre os limiares."""

    model_config = {"title": "Pixel sorting", "json_schema_extra": {CATEGORY: "manipulado"}}
    op: Literal["pixel_sort"] = "pixel_sort"
    direction: Literal["horizontal", "vertical"] = Field("horizontal", title="Direção")
    key: Literal["luminance", "hue", "saturation"] = Field("luminance", title="Critério")
    low: float = Field(0.25, ge=0, le=1, title="Limiar inferior")
    high: float = Field(0.8, ge=0, le=1, title="Limiar superior")
    reverse: bool = Field(False, title="Inverter ordem")


class Quantize(BaseModel):
    """Reduz as cores a uma paleta (por padrão, os 8 vértices do cubo RGB)."""

    model_config = {"title": "Quantização de paleta", "json_schema_extra": {CATEGORY: "manipulado"}}
    op: Literal["quantize"] = "quantize"
    palette: Literal["rgb_vertices", "custom"] = Field("rgb_vertices", title="Paleta")
    colors: list[str] = Field(default_factory=list, title="Cores (hex) se paleta = custom")
    mix: float = Field(1.0, ge=0, le=1, title="Mistura com o original")


class Noise(BaseModel):
    """Ruído aditivo (granulação) ou sal e pimenta."""

    model_config = {"title": "Ruído", "json_schema_extra": {CATEGORY: "manipulado"}}
    op: Literal["noise"] = "noise"
    mode: Literal["gaussian", "salt_pepper"] = Field("gaussian", title="Tipo")
    amount: float = Field(0.08, ge=0, le=1, title="Intensidade")
    monochrome: bool = Field(False, title="Monocromático")


class Databend(BaseModel):
    """Corrompe bytes reais de um JPEG e decodifica: falha real do decodificador."""

    model_config = {"title": "Databend (JPEG real)", "json_schema_extra": {CATEGORY: "operacional"}}
    op: Literal["databend"] = "databend"
    quality: int = Field(60, ge=5, le=95, title="Qualidade JPEG")
    corruptions: int = Field(10, ge=0, le=300, title="Bytes corrompidos")
    mode: Literal["replace", "insert", "delete"] = Field("replace", title="Modo")
    target: Literal["scan", "tables"] = Field(
        "scan", title="Onde corromper", description="scan = dados da imagem; tables = tabelas de quantização (DQT)"
    )
    truncate: float = Field(0.0, ge=0, le=0.95, title="Arquivo cortado (fração final perdida)")
    progressive: bool = Field(False, title="JPEG progressivo")
    subsampling: Literal["4:2:0", "4:4:4"] = Field("4:2:0", title="Subamostragem de cor")


class PngBend(BaseModel):
    """Corrompe os dados filtrados de um PNG real; o decodificador propaga o erro pelo filtro."""

    model_config = {"title": "Databend (PNG real)", "json_schema_extra": {CATEGORY: "operacional"}}
    op: Literal["png_bend"] = "png_bend"
    corruptions: int = Field(20, ge=0, le=5000, title="Bytes corrompidos")
    mode: Literal["replace", "insert", "delete"] = Field("replace", title="Modo")
    filter: Literal["none", "sub", "up", "average", "paeth"] = Field(
        "paeth", title="Filtro PNG", description="Define como o erro se espalha: sub = na linha, up/paeth = para baixo"
    )


class RawMisread(BaseModel):
    """Lê os bytes crus da imagem com a geometria errada (largura de linha ou alinhamento de bytes)."""

    model_config = {"title": "Leitura crua errada", "json_schema_extra": {CATEGORY: "operacional"}}
    op: Literal["raw_misread"] = "raw_misread"
    width_error: int = Field(3, ge=-64, le=64, title="Erro na largura da linha (px)")
    byte_offset: int = Field(0, ge=0, le=2, title="Bytes deslocados no início")


Operation = Annotated[
    Union[ChannelShift, Scanlines, BlockShift, PixelSort, Quantize, Noise, Databend, PngBend, RawMisread],
    Field(discriminator="op"),
]
OPERATION_TYPES = [ChannelShift, Scanlines, BlockShift, PixelSort, Quantize, Noise, Databend, PngBend, RawMisread]


class GeneratorParams(BaseModel):
    seed: int = Field(0, ge=0, title="Seed")
    max_side: int = Field(1024, ge=64, le=4096, title="Lado máximo da imagem (px)")
    operations: list[Operation] = Field(default_factory=list)


class GenerationInfo(BaseModel):
    generator_version: str
    width: int
    height: int
    notes: list[str] = Field(default_factory=list, description="Ocorrências (ex.: tentativas de databend)")
    process_category: Literal["operacional", "manipulado", "sintetico", "desconhecido"]
