"""relatorio.html: o relatório de um experimento (autocontido, abre sem internet).

Seções:
1. Resumo e pergunta
2. Ponto de partida: as métricas das obras originais (sem glitch)
3. Sensibilidade: correlação de Spearman entre cada variável e cada métrica
4. Ruído de seed: quanto a mesma configuração varia só por mudar a seed
5. Uma seção por variável: as métricas mais afetadas, em pequenos múltiplos
6. Folhas de contato: como as imagens ficam nos extremos
"""

from __future__ import annotations

import html
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.offline import get_plotlyjs
from plotly.subplots import make_subplots

from glitch_core.metrics import ALL_BY_KEY, CATALOG, VISIBILITY

# Paleta clara (skill dataviz): série única, divergente azul–cinza–vermelho, texto e grade.
SERIES = "#257de0"
BAND = "rgba(37,125,224,0.14)"
DIV = [[0.0, "#257de0"], [0.5, "#efefef"], [1.0, "#ec4647"]]
SEQ = [[0.0, "#eef4fc"], [1.0, "#1a5bb0"]]
INK, MUTED, GRID = "#1f2329", "#5b6470", "#e6e8eb"
CHANCE_VERTEX = 0.4454
TOP_N = 6

MLABEL = {k: m.label for k, m in ALL_BY_KEY.items()}
VIS_KEYS = [m.key for m in VISIBILITY]
INVISIBLE, SUBTLE, NO_DIFF = 0.02, 0.10, 0.05  # frações da imagem com mudança perceptível


def _layout(fig: go.Figure, height: int) -> go.Figure:
    fig.update_layout(
        template="plotly_white", height=height, margin=dict(l=50, r=20, t=50, b=40),
        font=dict(family="system-ui, -apple-system, Segoe UI, sans-serif", size=12, color=INK),
        showlegend=False, hoverlabel=dict(bgcolor="white", font_color=INK),
    )
    fig.update_xaxes(gridcolor=GRID, zeroline=False, linecolor=GRID)
    fig.update_yaxes(gridcolor=GRID, zeroline=False, linecolor=GRID)
    return fig


def _div(fig: go.Figure) -> str:
    return fig.to_html(full_html=False, include_plotlyjs=False, config={"displaylogo": False, "responsive": True})


def _f(x, nd=3) -> str:
    if x is None or (isinstance(x, float) and not math.isfinite(x)):
        return "—"
    return f"{x:.{nd}g}" if abs(x) >= 1000 or (x != 0 and abs(x) < 0.001) else f"{x:.{nd}f}".rstrip("0").rstrip(".")


# ---------------------------------------------------------------------------
# Cálculos
# ---------------------------------------------------------------------------

def load(out_dir: Path) -> tuple[dict, list[dict], pd.DataFrame]:
    exp = json.loads((out_dir / "experimento.json").read_text(encoding="utf-8"))
    configs = json.loads((out_dir / "configuracoes.json").read_text(encoding="utf-8"))
    df = pd.read_csv(out_dir / "resultados.csv")
    df = df.drop_duplicates("run_id", keep="last")
    df["variavel"] = df["variavel"].fillna("").astype(str)  # vazio em base/original
    df["imagem"] = df["imagem"].astype(str)
    return exp, configs, df


def _subset(df: pd.DataFrame, mode: str, key: str) -> pd.DataFrame:
    """Linhas que informam sobre a variável: no modo um por vez, só as que a variam (+ base)."""
    runs = df[df.config_id != "original"]
    if mode == "um_por_vez":
        runs = runs[(runs.variavel == key) | (runs.config_id == "base")]
    return runs


def _eta(groups: pd.Series, y: pd.Series) -> float:
    """Razão de correlação η (0 a 1): quanto da variação de y é explicada pelo grupo. Sem direção."""
    y = y.astype(float)
    total = ((y - y.mean()) ** 2).sum()
    if groups.nunique() < 2 or total <= 0:
        return np.nan
    means = y.groupby(groups).transform("mean")
    return float(np.sqrt(((means - y.mean()) ** 2).sum() / total))


def sensitivity(df: pd.DataFrame, exp: dict, metrics: list[str]) -> pd.DataFrame:
    """Força do efeito de cada variável sobre cada métrica.

    Numéricas: Spearman ρ (−1 a 1, com direção). Categóricas (escolhas como filtro ou modo, cuja ordem
    é arbitrária): razão de correlação η (0 a 1, sem direção).
    """
    mode = exp["spec"]["modo"]
    rows = {}
    for v in exp["variaveis"]:
        col = f"v:{v['key']}"
        sub = _subset(df, mode, v["key"])
        if v["kind"] == "categorical":
            g = sub[col].astype(str)
            rows[v["key"]] = {m: _eta(g, sub[m]) for m in metrics}
            continue
        x = pd.to_numeric(sub[col], errors="coerce")
        rows[v["key"]] = {
            m: (x.corr(sub[m], method="spearman") if x.nunique() > 1 and sub[m].nunique() > 1 else np.nan)
            for m in metrics
        }
    return pd.DataFrame(rows).T.reindex(columns=metrics)


def seed_noise(df: pd.DataFrame, metrics: list[str]) -> pd.Series:
    """Mediana do desvio entre seeds (mesma config e imagem) ÷ desvio total. ~0 = seed irrelevante."""
    runs = df[df.config_id != "original"]
    within = runs.groupby(["config_id", "imagem"])[metrics].std().median()
    total = runs[metrics].std()
    return (within / total.replace(0, np.nan)).reindex(metrics)


def _curve(sub: pd.DataFrame, col: str, metric: str, kind: str, binned: bool, order: list | None):
    """Média entre seeds por (valor, imagem); depois média, mínimo e máximo entre as imagens."""
    d = sub[[col, "imagem", metric]].dropna(subset=[metric]).copy()
    if binned and kind != "categorical" and d[col].nunique() > 8:
        q = pd.qcut(d[col].astype(float), 8, duplicates="drop")
        d[col] = q.map(lambda iv: round(float(iv.mid), 4)).astype(float)
    per_img = d.groupby([col, "imagem"])[metric].mean().reset_index()
    g = per_img.groupby(col)[metric].agg(["mean", "min", "max"]).reset_index()
    if kind == "categorical":
        pos = {str(v): i for i, v in enumerate(order or [])}
        g["_o"] = g[col].astype(str).map(pos)
        g = g.sort_values("_o")
        g[col] = g[col].astype(str)
    else:
        g = g.sort_values(col)
    return g


# ---------------------------------------------------------------------------
# Figuras
# ---------------------------------------------------------------------------

def _wrap(text: str, width: int = 60) -> str:
    import textwrap

    return "<br>".join(textwrap.wrap(html.escape(text), width))


def visibility_table(df: pd.DataFrame, exp: dict) -> pd.DataFrame:
    """Para cada parâmetro: a menor e a maior mudança visível média ao longo dos valores testados."""
    mode, rows = exp["spec"]["modo"], []
    for v in exp["variaveis"]:
        sub = _subset(df, mode, v["key"])
        g = _curve(sub, f"v:{v['key']}", "visible_change", v["kind"], mode == "aleatorio", v.get("values"))
        lo, hi = float(g["mean"].min()), float(g["mean"].max())
        if hi < INVISIBLE:
            verdict = "invisível"
        elif hi - lo < NO_DIFF:
            verdict = "não faz diferença"  # a imagem muda, mas igual para qualquer valor
        elif hi < SUBTLE:
            verdict = "sutil"
        else:
            verdict = "visível"
        lost = float(sub.groupby(f"v:{v['key']}")["perdida"].mean().max()) if "perdida" in sub else 0.0
        rows.append({"parâmetro": v["key"], "descrição": v["title"], "mínimo": lo, "máximo": hi,
                     "variação": hi - lo, "imagens perdidas (pior valor)": lost, "veredito": verdict})
    return pd.DataFrame(rows)


def fig_heatmap(sens: pd.DataFrame, categorical: bool = False) -> go.Figure:
    z = sens.values.astype(float)
    sym = "η" if categorical else "ρ"
    fmt = "{:.2f}" if categorical else "{:+.2f}"
    text = [[("s/ var." if not math.isfinite(c) else fmt.format(c)) for c in row] for row in z]
    expl = [[_wrap(ALL_BY_KEY[m].explain) for m in sens.columns] for _ in sens.index]
    height = max(240, 160 + 34 * len(sens))
    fig = go.Figure(go.Heatmap(
        z=z, x=[MLABEL[m] for m in sens.columns], y=list(sens.index),
        colorscale=SEQ if categorical else DIV, zmin=0 if categorical else -1, zmax=1,
        text=text, texttemplate="%{text}", textfont=dict(size=10, color=INK), xgap=2, ygap=2, customdata=expl,
        colorbar=dict(title=sym, thickness=12, lenmode="pixels", len=min(200, height - 170),
                      tickvals=[0, 0.5, 1] if categorical else [-1, 0, 1]),
        hovertemplate=f"<b>%{{y}}</b> × <b>%{{x}}</b><br>{sym} = %{{z:.2f}}<br><br>%{{customdata}}<extra></extra>",
    ))
    fig.update_xaxes(tickangle=-35, showgrid=False)
    fig.update_yaxes(autorange="reversed", showgrid=False)
    _layout(fig, height)
    fig.update_layout(plot_bgcolor="#f7f7f8", margin=dict(l=180, r=20, t=20, b=150))  # NaN = neutro
    return fig


def fig_multiples(sub: pd.DataFrame, var: dict, metrics: list[str], binned: bool) -> go.Figure:
    col = f"v:{var['key']}"
    cols = 3
    rows = math.ceil(len(metrics) / cols)
    curves = [_curve(sub, col, m, var["kind"], binned, var.get("values")) for m in metrics]
    titles = []
    for m, g in zip(metrics, curves):
        amp = (g["mean"].max() - g["mean"].min()) if len(g) else float("nan")
        titles.append(f"{MLABEL[m]}<br><span style='font-size:11px;color:{MUTED}'>amplitude {_f(amp)}</span>")
    fig = make_subplots(rows=rows, cols=cols, subplot_titles=titles, vertical_spacing=0.16 if rows > 1 else 0.1,
                        horizontal_spacing=0.07)
    for i, (m, g) in enumerate(zip(metrics, curves)):
        r, c = i // cols + 1, i % cols + 1
        x = g[col].tolist()
        if len(g) > 1:
            fig.add_trace(go.Scatter(x=x + x[::-1], y=g["max"].tolist() + g["min"].tolist()[::-1], fill="toself", mode="lines",
                                     fillcolor=BAND, line=dict(width=0), hoverinfo="skip"), row=r, col=c)
        fig.add_trace(go.Scatter(
            x=x, y=g["mean"], mode="lines+markers", line=dict(color=SERIES, width=2),
            marker=dict(size=8, color=SERIES, line=dict(color="white", width=2)),
            customdata=np.stack([g["min"], g["max"]], axis=-1),
            hovertemplate=f"{html.escape(var['key'])} = %{{x}}<br>média %{{y:.4g}}"
                          "<br>faixa entre obras %{customdata[0]:.4g} – %{customdata[1]:.4g}<extra></extra>",
        ), row=r, col=c)
        if m == "vertex_index":
            fig.add_hline(y=CHANCE_VERTEX, line=dict(color=MUTED, width=1, dash="dot"), row=r, col=c,
                          annotation_text="acaso", annotation_font_color=MUTED, annotation_position="bottom right")
        lo, hi = g["min"].min(), g["max"].max()
        if len(g) and math.isfinite(lo) and hi - lo < 1e-9:  # série constante: abre o eixo
            pad = max(abs(lo) * 0.05, 1e-3)
            fig.update_yaxes(range=[lo - pad, hi + pad], row=r, col=c)
    fig.update_annotations(font_size=12)
    return _layout(fig, 300 * rows + 40)


def fig_grid2(df: pd.DataFrame, v1: dict, v2: dict, metric: str) -> go.Figure:
    runs = df[~df.config_id.isin(["original", "base"])]  # base costuma cair fora da grade
    p = runs.groupby([f"v:{v1['key']}", f"v:{v2['key']}"])[metric].mean().unstack()
    fig = go.Figure(go.Heatmap(
        z=p.values, x=[str(c) for c in p.columns], y=[str(i) for i in p.index], colorscale=SEQ, xgap=2, ygap=2,
        colorbar=dict(thickness=12), hovertemplate=f"{v1['key']}=%{{y}}<br>{v2['key']}=%{{x}}<br>%{{z:.4g}}<extra></extra>",
    ))
    fig.update_layout(title=dict(text=MLABEL[metric], font_size=13))
    fig.update_xaxes(title=v2["key"], type="category", showgrid=False)
    fig.update_yaxes(title=v1["key"], type="category", showgrid=False)
    return _layout(fig, 360)


# ---------------------------------------------------------------------------
# HTML
# ---------------------------------------------------------------------------

def _img_rel(exp: dict, config_id: str, imagem: str, seed: int) -> str | None:
    fmt = exp["spec"]["salvar_imagens"]
    if fmt == "nao":
        return None
    ext = "jpg" if fmt == "jpeg" else "png"
    return f"imagens/{config_id}/{Path(imagem).stem}_s{int(seed)}.{ext}"


def _thumb(src: str | None, caption: str) -> str:
    if not src:
        return f"<figure class='t'><div class='noimg'>sem imagem</div><figcaption>{caption}</figcaption></figure>"
    return (f"<figure class='t'><a href='{src}' target='_blank'><img loading='lazy' src='{src}'></a>"
            f"<figcaption>{caption}</figcaption></figure>")


def _table(df: pd.DataFrame, fmt=_f) -> str:
    head = "".join(f"<th>{html.escape(str(c))}</th>" for c in df.columns)
    body = "".join(
        "<tr>" + "".join(f"<td>{v if isinstance(v, str) else fmt(v)}</td>" for v in row) + "</tr>"
        for row in df.itertuples(index=False)
    )
    return f"<div class='tw'><table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>"


CSS = f"""
*{{box-sizing:border-box}} body{{margin:0;font:14px/1.5 system-ui,-apple-system,'Segoe UI',sans-serif;color:{INK};background:#fff}}
main{{max-width:1180px;margin:0 auto;padding:32px 24px 80px}} h1{{font-size:26px;margin:0 0 4px}}
h2{{font-size:19px;margin:48px 0 8px;padding-top:12px;border-top:1px solid {GRID}}} h3{{font-size:15px;margin:28px 0 6px}}
p.lead,.muted{{color:{MUTED}}} .q{{font-size:16px;padding:10px 14px;border-left:3px solid {SERIES};background:#f6f9fd;margin:14px 0}}
.stats{{display:flex;flex-wrap:wrap;gap:12px;margin:16px 0}} .stat{{border:1px solid {GRID};border-radius:8px;padding:10px 14px;min-width:130px}}
.stat b{{display:block;font-size:20px}} .stat span{{color:{MUTED};font-size:12px}}
.tw{{overflow-x:auto}} table{{border-collapse:collapse;font-size:12.5px;font-variant-numeric:tabular-nums}}
th,td{{padding:5px 9px;border-bottom:1px solid {GRID};text-align:right;white-space:nowrap}} th{{color:{MUTED};font-weight:600}}
td:first-child,th:first-child{{text-align:left}} td img{{height:44px;border-radius:3px;vertical-align:middle}}
.sheet{{display:flex;flex-wrap:wrap;gap:10px}} figure.t{{margin:0;width:150px}} figure.t img{{width:150px;height:150px;object-fit:cover;border-radius:4px;display:block;background:#f2f3f5}}
figure.t figcaption{{font-size:11px;color:{MUTED};line-height:1.3;margin-top:3px}} .noimg{{width:150px;height:150px;background:#f2f3f5;display:grid;place-items:center;color:{MUTED};font-size:11px}}
nav a{{margin-right:14px;color:{SERIES}}}
.warn{{padding:8px 12px;border-left:3px solid #c98a00;background:#fdf7e8;margin:6px 0 10px;font-size:13px}}
.gloss td{{white-space:normal;text-align:left;vertical-align:top;max-width:380px}} .gloss td:last-child{{white-space:nowrap}} .row-label{{font-size:12px;color:{MUTED};margin:12px 0 4px}}
"""


def build_report(out_dir: Path) -> Path:
    out_dir = Path(out_dir)
    exp, configs, df = load(out_dir)
    spec = exp["spec"]
    mode = spec["modo"]
    variables = exp["variaveis"]
    metrics = [m.key for m in VISIBILITY + CATALOG if m.key in df.columns]
    has_vis = "visible_change" in metrics
    runs = df[df.config_id != "original"]
    orig = df[df.config_id == "original"]
    n_seeds = runs.seed.nunique()

    sens = sensitivity(df, exp, metrics)
    noise = seed_noise(df, metrics) if n_seeds > 1 else None
    absmax = sens.drop(columns=[k for k in VIS_KEYS if k in sens]).abs().max(axis=0)
    absmax = absmax.sort_values(ascending=False)  # só métricas de análise (sem as de visibilidade)

    parts: list[str] = []
    P = parts.append

    # 1. Cabeçalho
    P(f"<h1>{html.escape(spec['nome'])}</h1>")
    if spec.get("descricao"):
        P(f"<p class='lead'>{html.escape(spec['descricao'])}</p>")
    if spec.get("pergunta"):
        P(f"<div class='q'><b>Pergunta:</b> {html.escape(spec['pergunta'])}</div>")
    total_s = df.segundos.sum()
    stats = [
        (len(df), "testes"), (len(configs), "configurações"), (df.imagem.nunique(), "obras"),
        (n_seeds, "seeds"), (len(variables), "variáveis"), (f"{spec['max_side']} px", "resolução"),
        (f"{total_s / 60:.0f} min", "CPU somada"),
    ]
    P("<div class='stats'>" + "".join(f"<div class='stat'><b>{a}</b><span>{b}</span></div>" for a, b in stats) + "</div>")
    P(f"<p class='muted'>Modo: {mode.replace('_', ' ')} · gerador {exp['generator_version']} · análise "
      f"{exp['analysis_version']} · criado em {exp['criado_em'][:16].replace('T', ' ')} UTC</p>")
    P("<nav><a href='PARAMETROS.md'>PARAMETROS.md</a><a href='resultados.csv'>resultados.csv</a>"
      "<a href='configuracoes.json'>configuracoes.json</a><a href='#glossario'>glossário das medidas</a></nav>")

    # 2. Originais
    P("<h2>1. Ponto de partida: as obras sem glitch</h2>")
    P("<p class='muted'>Métricas de cada obra original (na mesma resolução). Servem de referência para "
      "ler o efeito das operações.</p>")
    key_metrics = [m for m in ["vertex_index", "band_orientation", "fragmentation", "edge_density",
                               "blockiness_8", "channel_misalignment", "luminance_entropy", "high_freq"] if m in metrics]
    if len(orig):
        t = orig.sort_values("imagem")
        tab = pd.DataFrame({"obra": [
            (f"<img src='{_img_rel(exp, 'original', r.imagem, 0)}'> " if _img_rel(exp, "original", r.imagem, 0) else "")
            + html.escape(r.imagem) for r in t.itertuples()]})
        for m in key_metrics:
            tab[MLABEL[m]] = t[m].values
        P(_table(tab))

    # Visibilidade
    if has_vis:
        P("<h2>2. Dá para ver? Visibilidade de cada parâmetro</h2>")
        P(f"<p class='muted'>{html.escape(ALL_BY_KEY['visible_change'].explain)} Mínimo e máximo = média "
          f"entre as obras, no valor do parâmetro que menos e que mais muda a imagem. "
          f"<b>Invisível</b>: nunca passa de {INVISIBLE:.0%} da imagem; <b>sutil</b>: até {SUBTLE:.0%}; "
          f"<b>não faz diferença</b>: a imagem muda, mas quase igual (variação abaixo de {NO_DIFF:.0%}) "
          "para qualquer valor do parâmetro. "
          "Parâmetros invisíveis ou sutis não devem ser interpretados nas seções seguintes. "
          "<b>Imagens perdidas</b>: testes em que o decodificador desistiu e preencheu quase toda a imagem com "
          "uma cor chapada (todo cinza, por exemplo). É erro real, mas não tem composição para analisar, e puxa as "
          "médias de cor e entropia: acima de 20%, desconfie das curvas daquele parâmetro.</p>")
        vt = visibility_table(df, exp)
        vtf = vt.copy()
        for c in ("mínimo", "máximo", "variação", "imagens perdidas (pior valor)"):
            vtf[c] = [f"{x:.1%}" for x in vt[c]]
        P(_table(vtf))

    # 3. Sensibilidade
    P("<h2>3. Sensibilidade: o que cada parâmetro muda</h2>")
    cat_keys = [v["key"] for v in variables if v["kind"] == "categorical"]
    num = sens.drop(index=cat_keys)
    if len(num):
        P("<p class='muted'><b>Parâmetros numéricos.</b> Correlação de Spearman (ρ) entre o valor do parâmetro "
          "e a medida, usando todos os testes. <b>Vermelho</b>: a medida sobe quando o parâmetro sobe; "
          "<b>azul</b>: desce; cinza: sem relação. |ρ| acima de 0,5 é um efeito forte; abaixo de 0,2, "
          "desprezível. Passe o mouse sobre uma célula para ler o que a medida significa.</p>")
        P(_div(fig_heatmap(num)))
    if cat_keys:
        P("<p class='muted'><b>Parâmetros de escolha</b> (filtro, modo, sim/não): aqui não existe \"subir\" "
          "ou \"descer\", então a medida é a força do efeito, η, de 0 (a escolha não muda a medida) a 1 "
          "(a escolha explica toda a variação). Acima de 0,5 = efeito forte. Para ver <i>como</i> cada opção "
          "muda a medida, use os gráficos da seção 5.</p>")
        P(_div(fig_heatmap(sens.loc[cat_keys], categorical=True)))
    P("<details><summary>Tabela</summary>" + _table(
        sens.reset_index(names="variável").rename(columns=MLABEL), lambda x: _f(x, 2)) + "</details>")
    if len(absmax):
        top = [f"<b>{MLABEL[m]}</b> ({absmax[m]:.2f}, por <code>{sens[m].abs().idxmax()}</code>)"
               for m in absmax.index[:5] if math.isfinite(absmax[m])]
        P("<p>Métricas mais afetadas: " + "; ".join(top) + ".</p>")

    # 4. Ruído de seed
    if noise is not None:
        P("<h2>4. Ruído de seed</h2>")
        P("<p class='muted'>Quanto a mesma configuração, na mesma obra, varia só por trocar a seed, em relação "
          "à variação total. Perto de 0: a seed quase não importa. Acima de 0,5: a métrica é dominada pelo "
          "acaso e as curvas abaixo devem ser lidas com cautela.</p>")
        nt = pd.DataFrame({"métrica": [MLABEL[m] for m in noise.index], "ruído de seed": noise.values})
        P(_table(nt.sort_values("ruído de seed", ascending=False), lambda x: _f(x, 2)))

    # 5. Por variável
    P("<h2>5. Efeito de cada parâmetro</h2>")
    P("<p class='muted'>Para cada parâmetro, as métricas mais sensíveis a ele. Linha = média entre as obras "
      "(cada obra já com a média das seeds); faixa = da obra mais baixa à mais alta. Sempre confira a "
      "<b>amplitude</b>: uma curva íngreme com amplitude minúscula é um efeito desprezível."
      + (" No modo aleatório, os valores são agrupados em 8 faixas (os outros parâmetros variam juntos, "
         "por isso as curvas são mais achatadas)." if mode == "aleatorio" else "") + "</p>")
    for v in variables:
        ranked = sens.loc[v["key"]].drop(VIS_KEYS, errors="ignore").abs().sort_values(ascending=False)
        chosen = (["visible_change"] if has_vis else []) + [m for m in ranked.index if math.isfinite(ranked[m])][:TOP_N]
        chosen += [m for m in spec.get("destaque", []) if m in metrics and m not in chosen]
        if not chosen:
            continue
        P(f"<h3 id='v-{html.escape(v['key'])}'>{html.escape(v['key'])} <span class='muted'>· "
          f"{html.escape(v['title'])}</span></h3>")
        if has_vis:
            row = vt.set_index("parâmetro").loc[v["key"]]
            if row["veredito"] != "visível":
                why = (f"trocar o valor muda no máximo {row['variação']:.1%} da imagem"
                       if row["veredito"] == "não faz diferença" else f"no máximo {row['máximo']:.1%} da imagem muda")
                P(f"<div class='warn'>Atenção: <b>{row['veredito']}</b> ({why}). As curvas abaixo medem "
                  "diferenças que o olho mal percebe.</div>")
        P(_div(fig_multiples(_subset(df, mode, v["key"]), v, chosen, mode == "aleatorio")))

        if mode == "um_por_vez" and len(orig):
            sub = [c for c in configs if c.get("variavel") == v["key"]]
            sub.sort(key=lambda c: (str(c["valores"][v["key"]]) if v["kind"] == "categorical" else c["valores"][v["key"]]))
            seed0 = int(runs.seed.min())
            for obra in sorted(df.imagem.unique())[:3]:
                P(f"<div class='row-label'>{html.escape(obra)}, seed {seed0}</div><div class='sheet'>"
                  + _thumb(_img_rel(exp, "original", obra, 0), "original")
                  + "".join(_thumb(_img_rel(exp, c["config_id"], obra, seed0),
                                   f"{html.escape(str(c['valores'][v['key']]))} · {c['config_id']}") for c in sub)
                  + "</div>")

    # Grade de 2 variáveis
    if mode == "grade" and len(variables) == 2:
        P("<h2>6. Interação entre os dois parâmetros</h2>")
        P("<p class='muted'>Média de cada combinação (todas as obras e seeds). Mais escuro = valor maior.</p>")
        for m in absmax.index[:4]:
            P(_div(fig_grid2(df, variables[0], variables[1], m)))

    # 6. Extremos
    P("<h2>Extremos: como ficam as imagens</h2>")
    P("<p class='muted'>Para as métricas mais afetadas, os 5 testes com menor e maior valor. Ajuda a ver o "
      "que o número está capturando.</p>")
    vkeys = [f"v:{v['key']}" for v in variables]
    for m in [m for m in absmax.index[:4] if math.isfinite(absmax[m])] + [
            m for m in spec.get("destaque", []) if m in metrics and m not in absmax.index[:4]]:
        P(f"<h3>{MLABEL[m]}</h3>")
        r = runs.dropna(subset=[m]).sort_values(m)
        for label, sel in (("menores", r.head(5)), ("maiores", r.tail(5).iloc[::-1])):
            cells = []
            for _, row in sel.iterrows():
                cap = f"<b>{_f(row[m])}</b> · {row.config_id} · {html.escape(row.imagem)}"
                if mode != "um_por_vez" and len(vkeys) <= 4:
                    cap += "<br>" + ", ".join(
                        f"{html.escape(k[2:])}={_f(row[k]) if isinstance(row[k], float) else html.escape(str(row[k]))}"
                        for k in vkeys if k in row)
                elif row.variavel:
                    k = f"v:{row.variavel}"
                    cap += f"<br>{html.escape(row.variavel)}={html.escape(str(row[k]))}"
                cells.append(_thumb(_img_rel(exp, row.config_id, row.imagem, row.seed), cap))
            P(f"<div class='row-label'>{label}</div><div class='sheet'>" + "".join(cells) + "</div>")

    # Glossário
    P("<h2 id='glossario'>Glossário: o que cada medida significa</h2>")
    P("<p class='muted'>A última coluna mostra a faixa das suas obras originais (sem glitch), como "
      "referência.</p>")
    gl = []
    for k in metrics:
        m = ALL_BY_KEY[k]
        ref = f"{_f(orig[k].min())} a {_f(orig[k].max())}" if len(orig) and k not in VIS_KEYS else "—"
        gl.append({"medida": f"<b>{html.escape(m.label)}</b>", "o que mede": html.escape(m.explain),
                   "como ler": html.escape(m.read), "nas obras originais": ref})
    P("<div class='gloss'>" + _table(pd.DataFrame(gl)) + "</div>")

    doc = (f"<!DOCTYPE html><html lang='pt-BR'><head><meta charset='utf-8'><meta name='viewport' "
           f"content='width=device-width,initial-scale=1'><title>{html.escape(spec['nome'])}: relatório</title>"
           f"<style>{CSS}</style><script>{get_plotlyjs()}</script></head><body><main>"
           + "\n".join(parts) + "</main></body></html>")
    path = out_dir / "relatorio.html"
    path.write_text(doc, encoding="utf-8")
    return path
