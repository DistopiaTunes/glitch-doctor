# Glitch Doctor

Investigação computacional da linguagem visual do glitch: análise + gerador.
Escopo, stack e fases: **[ESCOPO.md](ESCOPO.md)**.

## Estado atual: Fase 0 (linha de base)

- Análise cromática: K-means k=8 em RGB e CIELAB, paletas, colorfulness
- **Índice de proximidade aos vértices do cubo RGB** (hipótese da dissertação de 2023), com
  linha de base do acaso (≈ 0.445)
- Gráficos: faixa de paleta, cubo RGB (PNG e HTML interativo)
- Comparação com paletas exportadas do R: [docs/fase0-validacao.md](docs/fase0-validacao.md)

## Instalação

Requer Python e o [uv](https://docs.astral.sh/uv/) (`python -m pip install --user uv`).
O uv baixa o Python 3.12 automaticamente.

```bash
cd backend
python -m uv sync
python -m uv run pytest
```

## Uso

```bash
cd backend

# imagens sintéticas de teste
python -m uv run glitch samples

# analisar arquivos ou pastas → data/results/<imagem>-<hash>/
python -m uv run glitch analyze ../data/samples ../data/referencia

# comparar com uma paleta do R (2023)
python -m uv run glitch compare-r ../data/results/<pasta>/analysis.json paleta_r.csv
```

Cada imagem gera `analysis.json`, `palette.png`, `rgb_cube.png` e `rgb_cube.html`, além de um
`summary.csv` por execução.

Notebooks:

```bash
cd backend && python -m uv run jupyter lab ../notebooks
```

## Estrutura

```
backend/glitch_core/   biblioteca (análise, gerador; sem dependência web)
backend/tests/         testes
notebooks/             exploração; importa glitch_core
docs/                  protocolos e notas
data/                  imagens e resultados (fora do git)
```
