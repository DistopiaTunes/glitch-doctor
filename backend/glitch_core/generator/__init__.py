"""Gerador canônico de glitch: pipeline reprodutível de operações (ESCOPO 5).

Reprodutibilidade: mesma imagem de origem + mesmos parâmetros (incluindo seed) +
mesma GENERATOR_VERSION = mesma imagem, byte a byte.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np

from glitch_core.analysis.common import downscale
from glitch_core.generator.operations import OPERATIONS
from glitch_core.generator.schemas import GenerationInfo, GeneratorParams
from glitch_core.io import load_rgb

# Mude sempre que uma operação mudar de comportamento para a mesma seed.
GENERATOR_VERSION = "0.1.0"


def process_category(params: GeneratorParams) -> str:
    """Operacional se houver falha real de decodificação (databend); senão manipulado."""
    if not params.operations:
        return "desconhecido"
    return "operacional" if any(op.op == "databend" for op in params.operations) else "manipulado"


def generate(rgb: np.ndarray, params: GeneratorParams) -> tuple[np.ndarray, GenerationInfo]:
    img = downscale(rgb, params.max_side)
    notes: list[str] = []
    for i, op in enumerate(params.operations):
        rng = np.random.default_rng([params.seed, i])  # cada etapa com fluxo aleatório próprio
        img = OPERATIONS[op.op](img, op, rng, notes)
    info = GenerationInfo(
        generator_version=GENERATOR_VERSION,
        width=int(img.shape[1]),
        height=int(img.shape[0]),
        notes=notes,
        process_category=process_category(params),
    )
    return np.clip(img, 0, 1).astype(np.float32), info


def generate_from_file(path: str | Path, params: GeneratorParams) -> tuple[np.ndarray, GenerationInfo]:
    rgb, _ = load_rgb(path)
    return generate(rgb, params)


def with_param(params: GeneratorParams, op_index: int, field: str, value) -> GeneratorParams:
    """Cópia dos parâmetros com um único valor alterado (base das varreduras)."""
    data = params.model_dump()
    if field == "seed":
        data["seed"] = value
    else:
        if field not in data["operations"][op_index]:
            raise ValueError(f"Operação {op_index} não tem o campo {field!r}")
        data["operations"][op_index][field] = value
    return GeneratorParams.model_validate(data)
