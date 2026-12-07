# Glitch Doctor

Investigação computacional da linguagem visual do glitch: análise + gerador.
**Comece pelo [MANUAL.md](MANUAL.md)** (o que é e como usar). Escopo, stack e fases: [ESCOPO.md](ESCOPO.md).

## Estado atual: Fase 1 (MVP)

- **Análise** (`analysis_version` 0.2.0)
  - Cromática: K-means k=8 em RGB e CIELAB, índice de vértices do cubo RGB
  - Espacial: ocupação, orientação de faixas, fragmentação
  - Estrutural: bordas, grade de blocos, repetição, desalinhamento de canais
  - Estatística/frequência: entropias e FFT
- **Gerador canônico** (`generator_version` 0.2.0), reprodutível por seed, com 9 operações:
  - erro real: databend JPEG (dados, tabelas, corte, progressivo, subamostragem), databend PNG
    (por filtro) e leitura crua com geometria errada
  - simulação/intervenção (só para criação): pixel sorting, deslocamento de canais, interferência
    em faixas, fragmentação em blocos, quantização e ruído
- **Interface web**:
  - Coleções e envio com proveniência
  - Ficha da imagem com cubo RGB 3D
  - Gerador com preview WebGL
  - Varredura de parâmetros com gráficos por métrica
- **Experimentos automáticos em lote** (`glitch experiment`): especificação YAML → acervo com
  imagens, `PARAMETROS.md`, `resultados.csv` e `relatorio.html`. Paralelo, prioridade baixa,
  retomável. **Só aceita operações de erro real**; mede a visibilidade de cada parâmetro e traz
  um glossário das medidas. Ver [MANUAL.md](MANUAL.md#6-experimentos-automáticos-sem-ajustar-à-mão) e
  [docs/experimentos/](docs/experimentos/)
- Validação contra a dissertação (R, 2023): [docs/fase0-validacao.md](docs/fase0-validacao.md)

## Rodar com Docker (mais simples)

```bash
docker compose up --build
```

Abra http://localhost:8000. O compose sobe a API (que serve o frontend), o worker e o Redis. Os
dados ficam no volume `glitch-data`.

## Rodar localmente (desenvolvimento)

Requer Python, o [uv](https://docs.astral.sh/uv/) (`python -m pip install --user uv`) e Node 20+.
Sem Redis, os jobs rodam numa thread local.

```bash
# backend: API em http://localhost:8000
cd backend
python -m uv sync
python -m uv run uvicorn glitch_api.main:app --reload

# frontend: http://localhost:5173 (encaminha /api para a porta 8000)
cd frontend
npm install
npm run dev
```

Os dados locais ficam em `data/` (banco `glitch.db` e `store/`), fora do git. Também é possível
rodar `npm run build` no frontend: a API passa a servir `frontend/dist` direto na porta 8000.

Testes: `cd backend && python -m uv run pytest`

## Linha de comando

```bash
cd backend
python -m uv run glitch analyze ../data/referencia            # análise completa → data/results
python -m uv run glitch generate img.png ../docs/exemplos/params-mix.json --out ../data/generated/x.png
python -m uv run glitch compare-r <analysis.json> paleta_r.csv  # validação contra o R
python -m uv run glitch samples                                 # imagens sintéticas de teste

# experimentos em lote (saída em data/experiments/<nome>/)
python -m uv run glitch experiment run ../docs/experimentos/01-jpeg.yaml [--dry-run] [--workers N] [--yes]
python -m uv run glitch experiment report ../data/experiments/<nome>    # refaz relatório e PARAMETROS.md
python -m uv run glitch experiment regenerate ../data/experiments/<nome> <config> <imagem> --seed 0 [--max-side 2048]
```

## Variáveis de ambiente

| Variável | Padrão | Para quê |
|----------|--------|----------|
| `GLITCH_DATA_DIR` | `./data` | Banco e arquivos |
| `GLITCH_REDIS_URL` | (vazio) | Se definida, os jobs vão para o Redis e o worker arq os executa |
| `GLITCH_JOB_MODE` | `auto` | `thread`, `arq` ou `inline` (testes) |
| `GLITCH_DATABASE_URL` | SQLite em `data/` | Outro banco (fase 2: Postgres) |

Worker separado (quando `GLITCH_REDIS_URL` está definida):
`cd backend && python -m uv run arq glitch_api.worker.WorkerSettings`

## Estrutura

```
backend/glitch_core/   biblioteca: análise, gerador, métricas (sem dependência web)
backend/glitch_api/    API FastAPI, jobs, armazenamento
backend/tests/         testes (núcleo + API)
frontend/              React + Vite + TypeScript (Three.js, Observable Plot, WebGL2)
notebooks/             exploração; importa glitch_core
docs/                  protocolos, notas, exemplos de parâmetros e de experimentos
data/                  imagens, banco e resultados (fora do git)
```
