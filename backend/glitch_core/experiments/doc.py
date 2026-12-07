"""PARAMETROS.md: o documento legível dos parâmetros de um experimento."""

from __future__ import annotations

import json
from pathlib import Path

from glitch_core.experiments.spec import OP_TYPES

MODOS = {
    "um_por_vez": "um por vez (cada variável muda sozinha; as outras ficam no valor base)",
    "grade": "grade (todas as combinações dos valores)",
    "aleatorio": "aleatório (combinações sorteadas dentro dos intervalos)",
}
SALVAR = {"jpeg": "JPEG (qualidade 90)", "png": "PNG (sem perdas)", "nao": "não salvas (só métricas)"}


def _fmt(v) -> str:
    if isinstance(v, float):
        return f"{v:.4g}"
    if isinstance(v, list):
        return ", ".join(_fmt(x) for x in v) if v else "—"
    return str(v)


def _op_title(op: str) -> str:
    return OP_TYPES[op].model_config.get("title", op)


def _field_title(op: str, field: str) -> str:
    return OP_TYPES[op].model_json_schema()["properties"].get(field, {}).get("title", field)


def write_parametros(out_dir: Path) -> Path:
    exp = json.loads((out_dir / "experimento.json").read_text(encoding="utf-8"))
    configs = json.loads((out_dir / "configuracoes.json").read_text(encoding="utf-8"))
    spec, base, variables = exp["spec"], exp["pipeline_base"], exp["variaveis"]
    seeds = spec["seeds"]
    seed_list = list(range(seeds)) if isinstance(seeds, int) else seeds
    n_runs = len(exp["imagens"]) * (len(configs) * len(seed_list) + 1)

    L: list[str] = []
    L += [f"# Experimento: {spec['nome']}", ""]
    if spec.get("descricao"):
        L += [spec["descricao"], ""]
    if spec.get("pergunta"):
        L += [f"**Pergunta:** {spec['pergunta']}", ""]

    L += ["## Resumo", "", "| Item | Valor |", "|------|-------|"]
    L += [
        f"| Criado em | {exp['criado_em'][:19].replace('T', ' ')} UTC |",
        f"| Modo | {MODOS[spec['modo']]} |",
        f"| Imagens | {len(exp['imagens'])} (pasta `{spec['imagens']}`) |",
        f"| Resolução | lado máximo {spec['max_side']} px |",
        f"| Seeds por configuração | {len(seed_list)} ({_fmt(seed_list)}) |",
        f"| Configurações | {len(configs)} (incluindo `base`) |",
        f"| Testes | {n_runs} (configurações × imagens × seeds + 1 original por imagem) |",
        f"| Imagens salvas | {SALVAR[spec['salvar_imagens']]} |",
        "| Regra de método | só erro real (decodificador lendo bytes corrompidos); nenhuma cor é escolhida pelo gerador |",
        f"| Versões | gerador {exp['generator_version']} · análise {exp['analysis_version']} |",
        f"| Impressão digital da especificação | `{exp['fingerprint']}` |",
    ]
    if spec["modo"] == "aleatorio":
        L.append(f"| Sorteio | {spec['amostras']} amostras, semente {spec['semente_sorteio']} |")
    L.append("")

    L += ["## Pipeline base", "",
          "Ponto de partida de todas as configurações. As operações são aplicadas nesta ordem.", ""]
    for i, op in enumerate(base, 1):
        params = ", ".join(f"{_field_title(op['op'], k)} = {_fmt(v)}" for k, v in op.items() if k != "op" and v != [])
        L.append(f"{i}. **{_op_title(op['op'])}** (`{op['op']}`): {params}")
    L.append("")

    L += ["## Variáveis testadas", "", "| Chave | Parâmetro | Valor base | Valores testados |",
          "|-------|-----------|-----------:|------------------|"]
    for v in variables:
        base_val = base[v["op_index"]][v["field"]]
        if v.get("values") is not None:
            tested = _fmt(v["values"])
        else:
            tested = f"intervalo {_fmt(v['low'])} a {_fmt(v['high'])}"
            if spec["modo"] != "aleatorio":
                tested += f" em {spec['passos_padrao']} passos"
        L.append(f"| `{v['key']}` | {_op_title(base[v['op_index']]['op'])}: {v['title']} | {_fmt(base_val)} | {tested} |")
    L.append("")

    L += ["## Configurações", "",
          "Cada linha é um conjunto de parâmetros. O pipeline completo de cada uma está em "
          "`configuracoes.json`.", ""]
    keys = [v["key"] for v in variables]
    show = keys if len(keys) <= 8 else None
    if show:
        L += ["| Config | " + " | ".join(f"`{k}`" for k in show) + " |",
              "|--------|" + "|".join("---:" for _ in show) + "|"]
        for c in configs:
            vals = [_fmt(c["valores"][k]) for k in show]
            if c.get("variavel"):  # destaca o valor que muda no modo um por vez
                vals = [f"**{x}**" if k == c["variavel"] else x for k, x in zip(show, vals)]
            L.append(f"| `{c['config_id']}` | " + " | ".join(vals) + " |")
    else:
        L += ["| Config | Valores |", "|--------|---------|"]
        for c in configs:
            L.append(f"| `{c['config_id']}` | " + "; ".join(f"{k}={_fmt(c['valores'][k])}" for k in keys) + " |")
    L.append("")

    L += ["## Imagens de origem", "", "| Arquivo | sha256 (início) |", "|---------|-----------------|"]
    L += [f"| {im['arquivo']} | `{im['sha256'][:16]}` |" for im in exp["imagens"]]
    L.append("")

    L += ["## Como reproduzir", "",
          "Mesma imagem + mesma configuração + mesma seed + mesmas versões = mesma imagem, byte a byte "
          f"(na mesma resolução de {spec['max_side']} px). Para refazer um teste:", "",
          "```bash",
          "cd backend",
          f"python -m uv run glitch experiment regenerate ../data/experiments/{spec['nome']} <config> <arquivo> --seed 0",
          "```", "",
          "Para refazer o experimento inteiro: `glitch experiment run "
          f"../data/experiments/{spec['nome']}/experimento.yaml` (testes já feitos são pulados).", "",
          "## Arquivos", "",
          "- `resultados.csv`: uma linha por teste; colunas `v:<chave>` = valores das variáveis, "
          "depois uma coluna por métrica",
          "- `relatorio.html`: visibilidade, sensibilidade, gráficos, folhas de contato e glossário das medidas",
          "- colunas `visible_change` e `delta_e`: quanto o teste difere da obra original; `perdida` = 1 quando o "
          "decodificador preencheu 85% ou mais da imagem com uma única cor chapada",
          "- `imagens/<config>/<arquivo>_s<seed>.jpg`: imagens geradas; `imagens/original/` = as obras sem glitch",
          ""]

    path = out_dir / "PARAMETROS.md"
    path.write_text("\n".join(L), encoding="utf-8")
    return path
