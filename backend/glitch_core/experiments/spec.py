"""Especificação de experimento (arquivo YAML) e expansão em configurações de teste.

Exemplo mínimo:

    nome: databend-bytes
    imagens: data/referencia/compositions
    base: [databend]
    variar:
      databend.corruptions: [0, 1, 3, 10, 30]
"""

from __future__ import annotations

import hashlib
import itertools
import json
from pathlib import Path
from typing import Any, Literal

import numpy as np
import yaml
from pydantic import BaseModel, Field, field_validator

from glitch_core.generator.schemas import CATEGORY, OPERATION_TYPES, GeneratorParams
from glitch_core.io import find_images

ROOT = Path(__file__).resolve().parents[3]
OP_TYPES = {t.model_fields["op"].default: t for t in OPERATION_TYPES}

# Regra do projeto: experimentos usam só ERRO REAL (um decodificador lendo bytes corrompidos).
# Simulações de artefato e intervenções estéticas (ex.: pintar blocos ou quantizar para as cores do
# cubo RGB) injetariam a própria hipótese nas imagens testadas. Elas seguem disponíveis na interface web.
REAL_ERROR_OPS = sorted(
    op for op, t in OP_TYPES.items() if (t.model_config.get("json_schema_extra") or {}).get(CATEGORY) == "operacional"
)


class Intervalo(BaseModel):
    de: float
    ate: float
    passos: int | None = Field(None, ge=2, le=100)


ValueSpec = list[Any] | Intervalo


class ExperimentSpec(BaseModel):
    nome: str = Field(pattern=r"^[\w\-]+$", description="Vira o nome da pasta do acervo")
    descricao: str = ""
    pergunta: str = Field("", description="Pergunta de pesquisa, exibida no relatório")
    imagens: str = Field(description="Pasta (ou arquivo) de imagens, relativa à raiz do projeto")
    max_side: int = Field(512, ge=64, le=4096)
    seeds: int | list[int] = Field(3, description="Número de repetições (0..n-1) ou lista de seeds")
    base: list[str | dict[str, Any]] = Field(min_length=1, description="Pipeline de partida")
    modo: Literal["um_por_vez", "grade", "aleatorio"] = "um_por_vez"
    variar: dict[str, ValueSpec] | Literal["todos"] = "todos"
    passos_padrao: int = Field(6, ge=2, le=100)
    amostras: int = Field(200, ge=2, le=100_000, description="Só no modo aleatorio")
    semente_sorteio: int = 0
    salvar_imagens: Literal["jpeg", "png", "nao"] = "jpeg"
    destaque: list[str] = Field(default_factory=list, description="Métricas sempre mostradas no relatório")

    @field_validator("seeds")
    @classmethod
    def _seeds(cls, v):
        if isinstance(v, int) and not 1 <= v <= 100:
            raise ValueError("seeds deve estar entre 1 e 100")
        return v

    @property
    def seed_list(self) -> list[int]:
        return list(range(self.seeds)) if isinstance(self.seeds, int) else list(self.seeds)

    def image_paths(self) -> list[Path]:
        p = Path(self.imagens)
        p = p if p.is_absolute() else ROOT / p
        imgs = find_images([p])
        if not imgs:
            raise ValueError(f"Nenhuma imagem encontrada em {p}")
        return imgs

    def fingerprint(self) -> str:
        return hashlib.sha1(self.model_dump_json().encode()).hexdigest()[:12]


def load_spec(path: str | Path) -> ExperimentSpec:
    data = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    return ExperimentSpec.model_validate(data)


# ---------------------------------------------------------------------------
# Pipeline base e variáveis
# ---------------------------------------------------------------------------

def resolve_base(spec: ExperimentSpec) -> list[dict[str, Any]]:
    ops = []
    for item in spec.base:
        d = {"op": item} if isinstance(item, str) else dict(item)
        if d.get("op") not in OP_TYPES:
            raise ValueError(f"Operação desconhecida: {d.get('op')!r}. Opções: {REAL_ERROR_OPS}")
        if d["op"] not in REAL_ERROR_OPS:
            raise ValueError(
                f"A operação {d['op']!r} não é um erro real (é simulação ou intervenção estética). "
                f"Experimentos aceitam só: {REAL_ERROR_OPS}."
            )
        ops.append(OP_TYPES[d["op"]].model_validate(d).model_dump())
    return ops


class Variable(BaseModel):
    key: str            # identificador estável, ex.: "block_shift.amount" ou "2.scanlines.density"
    op_index: int
    field: str
    title: str          # rótulo em português (do schema)
    kind: Literal["integer", "number", "categorical"]
    values: list[Any] | None = None   # valores explícitos (grade/um_por_vez, ou escolhas no aleatorio)
    low: float | None = None
    high: float | None = None


def _field_schema(op: str, field: str) -> dict:
    props = OP_TYPES[op].model_json_schema()["properties"]
    if field not in props or field == "op":
        raise ValueError(f"A operação {op!r} não tem o parâmetro {field!r}. Opções: {[k for k in props if k != 'op']}")
    return props[field]


def _locate(key: str, base: list[dict]) -> tuple[int, str]:
    """'block_shift.amount' (primeira ocorrência) ou '2.amount' / '2.block_shift.amount' (posição 1-based)."""
    parts = key.split(".")
    field = parts[-1]
    head = parts[:-1]
    if head and head[0].isdigit():
        idx = int(head[0]) - 1
        if not 0 <= idx < len(base):
            raise ValueError(f"{key}: posição fora do pipeline (1..{len(base)})")
        return idx, field
    if len(head) != 1:
        raise ValueError(f"{key}: use 'operacao.parametro' ou 'posicao.parametro'")
    for i, op in enumerate(base):
        if op["op"] == head[0]:
            return i, field
    raise ValueError(f"{key}: a operação {head[0]!r} não está no pipeline base")


def resolve_variables(spec: ExperimentSpec, base: list[dict]) -> list[Variable]:
    names = [o["op"] for o in base]
    label = lambda i, f: f"{names[i]}.{f}" if names.count(names[i]) == 1 else f"{i + 1}.{names[i]}.{f}"  # noqa: E731

    if spec.variar == "todos":
        out = []
        for i, op in enumerate(base):
            for f, p in OP_TYPES[op["op"]].model_json_schema()["properties"].items():
                if p.get("type") in ("integer", "number") and "minimum" in p and "maximum" in p:
                    out.append(Variable(key=label(i, f), op_index=i, field=f, title=p.get("title", f),
                                        kind=p["type"], low=p["minimum"], high=p["maximum"]))
        return out

    out = []
    for key, vs in spec.variar.items():
        i, f = _locate(key, base)
        p = _field_schema(base[i]["op"], f)
        kind = p.get("type") if p.get("type") in ("integer", "number") else "categorical"
        v = Variable(key=label(i, f), op_index=i, field=f, title=p.get("title", f), kind=kind)
        if isinstance(vs, Intervalo):
            if kind == "categorical":
                raise ValueError(f"{key}: parâmetro categórico, use uma lista de valores")
            v.low, v.high = vs.de, vs.ate
            if vs.passos:
                v.values = _steps(vs.de, vs.ate, vs.passos, kind == "integer")
        else:
            v.values = list(vs)
        out.append(v)
    return out


def _steps(a: float, b: float, n: int, integer: bool) -> list:
    vals = np.linspace(a, b, n)
    vals = [int(round(x)) for x in vals] if integer else [round(float(x), 6) for x in vals]
    return list(dict.fromkeys(vals))


def _values_for_grid(v: Variable, n: int) -> list:
    return v.values if v.values is not None else _steps(v.low, v.high, n, v.kind == "integer")


def _sample(v: Variable, rng: np.random.Generator):
    if v.values is not None:
        return v.values[int(rng.integers(0, len(v.values)))]
    x = rng.uniform(v.low, v.high)
    return int(round(x)) if v.kind == "integer" else round(float(x), 6)


# ---------------------------------------------------------------------------
# Configurações
# ---------------------------------------------------------------------------

class Config(BaseModel):
    config_id: str
    variavel: str | None = None          # modo um_por_vez: qual variável este teste varia
    valores: dict[str, Any]              # valor de cada variável neste teste
    operations: list[dict[str, Any]]

    def params(self, seed: int, max_side: int) -> GeneratorParams:
        return GeneratorParams.model_validate({"seed": seed, "max_side": max_side, "operations": self.operations})

    def digest(self) -> str:
        return hashlib.sha1(json.dumps(self.operations, sort_keys=True).encode()).hexdigest()[:10]


def build_configs(spec: ExperimentSpec) -> tuple[list[dict], list[Variable], list[Config]]:
    base = resolve_base(spec)
    variables = resolve_variables(spec, base)
    base_vals = {v.key: base[v.op_index][v.field] for v in variables}

    def make(cid: str, values: dict, variavel: str | None = None) -> Config:
        ops = json.loads(json.dumps(base))
        for v in variables:
            ops[v.op_index][v.field] = values[v.key]
        cfg = Config(config_id=cid, variavel=variavel, valores=values, operations=ops)
        cfg.params(0, spec.max_side)  # valida limites agora, não no meio da execução
        return cfg

    configs = [make("base", dict(base_vals))]
    n = 0
    if spec.modo == "um_por_vez":
        for v in variables:
            for val in _values_for_grid(v, spec.passos_padrao):
                n += 1
                configs.append(make(f"c{n:04d}", {**base_vals, v.key: val}, v.key))
    elif spec.modo == "grade":
        grids = [_values_for_grid(v, spec.passos_padrao) for v in variables]
        for combo in itertools.product(*grids):
            n += 1
            configs.append(make(f"c{n:04d}", {**base_vals, **{v.key: c for v, c in zip(variables, combo)}}))
    else:
        rng = np.random.default_rng(spec.semente_sorteio)
        for _ in range(spec.amostras):
            n += 1
            configs.append(make(f"c{n:04d}", {**base_vals, **{v.key: _sample(v, rng) for v in variables}}))
    return base, variables, configs
