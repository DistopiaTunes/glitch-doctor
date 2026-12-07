# Glitch Doctor — Escopo do Projeto

> Documento vivo. Toda funcionalidade nova deve caber em uma das fases abaixo ou entrar
> explicitamente na seção **Fora de escopo / Backlog**. Se não cabe, não entra.

Base conceitual: [glitch-doctor-inicio.md](glitch-doctor-inicio.md) e a dissertação de 2023
([raphael-francsco-dissertacao_compressed.pdf](raphael-francsco-dissertacao_compressed.pdf)).

---

## 1. Objetivo

Construir uma ferramenta de **investigação computacional da linguagem visual do glitch** com
dois motores conectados:

1. **Análise**: recebe uma coleção de imagens e produz uma "impressão digital visual" de cada
   uma (cromática, espacial, estrutural, estatística e semântica), além de um mapa da coleção.
2. **Gerador**: produz glitches de forma controlada e reprodutível (parâmetros + seed), cujos
   resultados voltam para o motor de análise.

O ciclo **gerar → analisar → comparar** é o núcleo do projeto.

### Questão central

> Construir uma **taxonomia computacional da Glitch Art**: não para dizer o que é ou não é glitch,
> mas para mapear características, recorrências, divergências e relações entre manifestações
> dessa linguagem.

### Questões derivadas (testáveis)

| # | Questão | Como o sistema responde |
|---|---------|------------------------|
| Q1 | A hipótese da dissertação (cores dominantes tendem aos 8 vértices do cubo RGB) se sustenta num corpus maior? | Índice de proximidade aos vértices, por imagem e por categoria |
| Q2 | Duas imagens com a mesma paleta podem ser composições diferentes? | Métricas espaciais/estruturais com paleta fixa |
| Q3 | Glitch operacional, manipulado e sintético são distinguíveis? | Agrupamentos (embeddings + features) vs. rótulo de processo |
| Q4 | Aumentar fragmentação aumenta entropia visual? | Varredura de parâmetros no gerador + análise automática |

---

## 2. Hardware e premissas

| Item | Valor | Observação |
|------|-------|-----------|
| Máquina detectada | Intel Core 7 240H, 10 núcleos, 16 GB RAM | Detectada nesta máquina |
| GPU | NVIDIA RTX 4050 Laptop, **6 GB VRAM**, CUDA OK | A **limitação principal** é a VRAM |
| Ambiente | Windows 11 + WSL2 (Ubuntu 24.04) + Docker | Python 3.13 e Node 24 já instalados |
| Alienware Aurora | **a confirmar** | Se for outra máquina, rever os limites de VRAM abaixo |

**Premissa de projeto:** tudo deve rodar com 6 GB de VRAM. Os modelos escolhidos (CLIP ViT-B/L,
DINOv2 ViT-S/B, difusão com offload) cabem nisso. Se a Aurora tiver mais VRAM, ela só amplia o
que já funciona.

**Interação:** sempre pelo navegador. O processamento pesado roda na máquina com GPU.

---

## 3. Stack recomendada

### 3.1 Visão geral

```
┌──────────────────────── Navegador ────────────────────────┐
│  React + Vite + TypeScript                                │
│  • Gerador interativo (WebGL/GLSL, tempo real)            │
│  • Visualizações: cubo RGB/CIELAB 3D (Three.js),          │
│    mapa da coleção (deck.gl), gráficos (Observable Plot)  │
└──────────────┬────────────────────────────────────────────┘
               │ HTTP/JSON (progresso de jobs por polling)
┌──────────────▼────────────────────────────────────────────┐
│  API — FastAPI (Python 3.12)                              │
│  • Coleções, imagens, metadados, proveniência             │
│  • Enfileira jobs pesados (progresso por polling)         │
└──────┬──────────────────────────────┬─────────────────────┘
       │                              │
┌──────▼───────┐            ┌─────────▼──────────────────────┐
│ SQLite →     │            │ Worker GPU (mesma máquina)     │
│ PostgreSQL   │◄──────────►│ • Análise clássica (OpenCV...) │
│ + pgvector   │   Redis    │ • Embeddings (CLIP/DINOv2)     │
│              │  (fila)    │ • Gerador canônico (NumPy)     │
└──────────────┘            │ • Difusão (fase 3, ComfyUI)    │
  Arquivos: disco local     └────────────────────────────────┘
  (nome = hash do conteúdo)
```

### 3.2 Componentes

| Camada | Escolha | Por quê |
|--------|---------|---------|
| Gerência Python | **uv** | Ambientes reprodutíveis e rápidos; lockfile |
| Python | **3.12** | Melhor compatibilidade de wheels CUDA (torch, open_clip, umap) do que 3.13 |
| API | **FastAPI** + Pydantic | Tipada, async, gera OpenAPI → cliente TS automático |
| ORM | **SQLModel** (SQLAlchemy) | Mesmo código para SQLite e Postgres |
| Banco | **SQLite** no início → **PostgreSQL + pgvector** na fase 2 | Começa sem infra; migra quando houver busca vetorial ou acesso remoto |
| Fila | **Redis + arq** (fase 1) | Jobs async integrados ao FastAPI; o worker pode ficar em outra máquina depois |
| Análise clássica | NumPy, **OpenCV**, scikit-image, SciPy, scikit-learn, colour-science | K-means, CIELAB, FFT, entropia, bordas, componentes conexos |
| Redução/agrupamento | **UMAP**, **HDBSCAN** (scikit-learn) | Mapa 2D/3D da coleção e agrupamentos não previstos |
| IA — embeddings | **PyTorch (CUDA)** + **open_clip** (CLIP/SigLIP) + **DINOv2** (transformers) | CLIP = semântica texto↔imagem; DINOv2 = estrutura visual pura |
| IA — descrição (VLM) | Interface plugável: **local** (Ollama + VLM pequeno, ~3–7B quantizado) ou **API** (ex.: Claude Sonnet 5.5) | Descrições estruturadas tratadas como hipóteses, nunca como verdade |
| Difusão (fase 3) | **ComfyUI** rodando como serviço, via API | Workflows img2img/ControlNet versionáveis em JSON; já otimizado para pouca VRAM |
| Frontend | **React + Vite + TypeScript** | Ecossistema maior para WebGL/3D |
| 3D / shaders | **Three.js** (react-three-fiber) + GLSL | Cubo RGB, espaço CIELAB, preview do gerador em tempo real |
| Gráficos | **Observable Plot** / D3; **deck.gl** para milhares de miniaturas | |
| Pesquisa exploratória | **Jupyter** (no mesmo ambiente uv) | Notebooks importam o pacote `glitch_core`; nada de lógica duplicada |
| Áudio (fase 4) | Web Audio API / Tone.js + **python-osc** → Max/MSP ou TouchDesigner | Ponte com a prática já existente na dissertação |
| Orquestração | **Docker Compose** (WSL2 com GPU) | Um comando sobe API, worker, Redis e banco |

### 3.3 Hospedagem: em três estágios

| Estágio | Onde roda | Acesso | Custo |
|---------|-----------|--------|-------|
| **A — Local** (fases 0–2) | Tudo na máquina com GPU via Docker Compose | `localhost`, ou outros dispositivos via **Tailscale** | Zero |
| **B — Compartilhar** | Igual ao A | **Cloudflare Tunnel** ou Tailscale Funnel, com login | Zero; depende da máquina estar ligada |
| **C — Público** (se necessário) | VPS barata (frontend, API, Postgres, Redis) + **worker GPU em casa** puxando jobs pela fila | Domínio próprio | VPS ~5–10 USD/mês |

No estágio C a GPU não fica exposta à internet: o worker apenas **puxa** jobs da fila remota.
É por isso que a fila (Redis/arq) entra cedo, ainda na fase 1.

### 3.4 Alternativas consideradas

| Alternativa | Por que não agora |
|-------------|-------------------|
| Streamlit/Gradio como UI principal | Ótimos para protótipos rápidos, mas limitados para o gerador em tempo real e a visualização 3D. **Gradio pode ser usado na fase 0** para testar análises. |
| GPU na nuvem (RunPod, Modal) | Custo recorrente sem necessidade: a GPU local resolve. Fica como plano B se faltar VRAM para difusão. |
| Treinar modelo próprio | Exige muitos dados e desvia da contribuição artística (ver recomendação no .md de origem). |
| Manter R | O pipeline novo é Python. O R entra **apenas** para validar que o K-means em Python reproduz os resultados de 2023. |

---

## 4. Motor de Análise: a "impressão digital visual"

Cada imagem gera um vetor de features versionado (`analysis_version`) e salvo no banco.

### 4.1 Cromática
- K-means **k=8** em RGB (comparável com a dissertação) **e** em CIELAB (perceptual)
- Proporção de cada cluster; paleta exportável (HEX/RGB/LAB)
- **Índice de proximidade aos vértices do cubo RGB**: distância média, ponderada por proporção,
  de cada centróide ao vértice mais próximo (preto, branco, R, G, B, C, M, Y). Responde à Q1.
- Saturação/croma médios, histograma HSV, *colorfulness* (Hasler–Süsstrunk)

### 4.2 Espacial
- Mapa de ocupação de cada cluster numa grade (ex.: 8×8)
- **Anisotropia**: variância entre linhas vs. entre colunas (faixas horizontais/verticais)
- Dispersão: número e tamanho de componentes conexos por cor (contínuo vs. fragmentado)

### 4.3 Estrutural
- Histograma de orientação de bordas (Sobel/Canny)
- Detecção de grade de blocos 8×8/16×16 (macroblocos de compressão)
- Linhas horizontais dominantes (Hough); repetição via autocorrelação 2D
- **Deslocamento entre canais RGB** (correlação cruzada R×G×B), para medir aberração cromática

### 4.4 Estatística / frequência
- Entropia de Shannon global, por canal e local (mapa de entropia)
- **FFT 2D**: energia por banda de frequência e por orientação; picos de periodicidade

### 4.5 Semântica (IA)
- Embeddings CLIP e DINOv2 → UMAP → mapa da coleção → HDBSCAN
- Descrição estruturada por VLM em JSON com esquema fixo (estrutura, geometria, cromatismo,
  distribuição, ruído), armazenada como **hipótese**, com o modelo e o prompt registrados

---

## 5. Gerador

### 5.1 Princípios
- **Reprodutível**: toda imagem gerada guarda `params + seed + generator_version + imagem_de_origem`.
- **Duas implementações, um contrato**: a versão **canônica** em Python/NumPy (gera os arquivos
  oficiais) e um **preview** em GLSL no navegador (tempo real). Ambas leem o mesmo JSON de
  parâmetros; a canônica é a referência.
- Toda saída do gerador passa automaticamente pelo motor de análise.

### 5.2 Operações (pipeline composta)

| Operação | Categoria de processo |
|----------|----------------------|
| **Databend real** (corromper bytes de JPEG/PNG/BMP) | Operacional (falha real do decodificador) |
| **Leitura crua com geometria errada** (largura de linha, alinhamento de bytes) | Operacional |
| Pixel sorting (por luminância, matiz, intervalo) | Manipulado |
| Deslocamento de canais RGB | Manipulado |
| Deslocamento de blocos / macroblocos | Manipulado |
| Scanlines / interferência horizontal | Manipulado |
| Quantização para paleta extraída (ex.: vértices RGB) | Manipulado |
| Ruído / granulação | Manipulado |
| img2img / ControlNet via ComfyUI (fase 3) | Sintético |

### 5.3 Varreduras experimentais
O usuário fixa todos os parâmetros menos um (ex.: fragmentação de 0 a 100 em 20 passos), gera
o lote e recebe os gráficos de parâmetro × métrica (ex.: fragmentação × entropia). Responde à Q4.

**Em lote, fora da interface** (`glitch experiment`): uma especificação YAML descreve o
pipeline, as variáveis e o desenho (um por vez, grade ou aleatório). Cada experimento vira um
acervo próprio em `data/experiments/<nome>/` (imagens, `PARAMETROS.md`, `resultados.csv`,
`relatorio.html`) e **não** entra no banco da aplicação web.

**Regra de método (decidida em 2026-12-07): experimentos usam só erro real.** Operações
simuladas ou estéticas ficam de fora, porque algumas injetam a própria hipótese: a fragmentação
pintava blocos com as 8 cores do cubo RGB, e a quantização projeta as cores nesses vértices.
Elas continuam na interface web, para criação. Cada teste também mede a mudança visível em
relação à obra (ΔE CIELAB após desfoque de 2 px) e sinaliza as imagens perdidas (o decodificador
devolve um campo uniforme).

---

## 6. Modelo de dados (mínimo)

```
Collection   id, nome, descrição
Image        id, sha256, caminho, largura, altura, collection_id,
             process_category  [operacional | manipulado | sintetico | desconhecido],
             author, source_url, license, rights_notes, year,
             is_reference_holdout (bool), created_at
Generation   id, image_id (saída), source_image_id, params_json, seed,
             generator_version, created_at
Analysis     id, image_id, analysis_version, features_json, created_at
Embedding    id, image_id, model_name, vector
Description  id, image_id, model_name, prompt_version, output_json  (hipótese)
```

---

## 7. Regras metodológicas (inegociáveis)

1. **Proveniência obrigatória**: nenhuma imagem entra sem `process_category`, autoria/origem e
   situação de direitos (mesmo que seja "desconhecido").
2. **Sintético nunca se mistura com histórico**: imagens geradas por IA ficam marcadas e
   filtráveis em todas as visualizações.
3. **Conjunto de referência separado** (`is_reference_holdout`): não é usado para ajustar
   parâmetros nem métricas.
4. **Saídas de IA são hipóteses**: descrições de VLM e agrupamentos são confrontados com métricas
   e com a interpretação do artista; nunca viram rótulo automaticamente.
5. **Versionamento**: mudou o algoritmo, muda `analysis_version`/`generator_version`. Resultados
   antigos não são sobrescritos.
6. **Métricas independentes do juízo subjetivo**: avaliações estéticas ficam em campo próprio.

---

## 8. Fases e entregáveis

### Fase 0: Fundação e linha de base
- [x] Repositório, `uv`, estrutura de pastas
- [x] Pacote `glitch_core` com K-means k=8 (RGB e CIELAB) + índice de vértices RGB
- [x] CLI `glitch analyze` / `compare-r` / `samples`; testes; notebook de exploração
- [x] **Validação com o material do PDF**: pipeline equivalente ao R (Menkman ΔE 1.1);
  resultados em [docs/fase0-validacao.md](docs/fase0-validacao.md)
- [ ] Validação final com os arquivos originais de 2022, se existirem
- O Docker Compose passou para a fase 1: na fase 0 ainda não há serviços para orquestrar
- **Pronto quando**: a análise cromática de uma pasta de imagens gera JSON e o gráfico do cubo
  RGB, e os resultados batem com os de 2023 dentro de uma tolerância documentada

### Fase 1: MVP (Análise + Gerador procedural)
- [x] API FastAPI: upload de coleção, metadados/proveniência, jobs com progresso
- [x] Features completas das seções 4.1–4.4 (`analysis_version` 0.2.0)
- [x] Gerador canônico (operações da 5.2, exceto difusão) + preview GLSL no navegador
- [x] Frontend: galeria, ficha da imagem (paleta, cubo RGB 3D, mapas espaciais, FFT), gerador
  interativo com "copiar parâmetros", varredura de 1 parâmetro
- [x] Fila Redis/arq e worker separado; Docker Compose (API + worker + Redis)
- [ ] Teste de uso real com ~50 imagens do corpus (critério abaixo)
- Decisões de implementação: o progresso dos jobs é consultado por *polling* (`GET /api/jobs/{id}`),
  mais simples que WebSocket e suficiente para o caso; sem Redis, os jobs rodam numa thread
  local (`GLITCH_JOB_MODE=thread`), então o Docker é opcional no desenvolvimento
- **Pronto quando**: o fluxo "subir 50 imagens → ver as fichas → gerar variações → comparar as
  métricas" funciona inteiro pelo navegador

### Fase 2: Camada de IA e mapa da coleção
- Embeddings CLIP + DINOv2, migração para Postgres + pgvector
- Mapa UMAP interativo com miniaturas, colorido por categoria, cluster ou métrica
- Busca por similaridade (imagem→imagem, texto→imagem via CLIP)
- Descrições VLM estruturadas (provedor plugável)
- **Pronto quando**: com cerca de 500 imagens, o mapa mostra agrupamentos e as perguntas Q1–Q3
  podem ser exploradas com filtros

### Fase 3: Experimentação generativa (glitch sintético)
- ComfyUI como serviço; workflows img2img/ControlNet versionados no repositório
- Lotes sintéticos com prompt/seed registrados → análise → comparação com os operacionais e
  manipulados
- **Pronto quando**: há um relatório comparando as três categorias nas mesmas métricas

### Fase 4: Tradução (som e matéria)
- Exportação de paletas/manuais para pintura (continuidade do "manual para composição")
- Ponte OSC → Max/MSP / TouchDesigner; mapeamentos imagem→som como hipóteses configuráveis
  (fragmentação→granularidade, repetição→ritmo, entropia→densidade espectral,
  deslocamento RGB→multicanal)

---

## 9. Estrutura de repositório proposta

```
glitch-doctor/
├── ESCOPO.md
├── docker-compose.yml
├── backend/
│   ├── pyproject.toml            # uv
│   ├── glitch_core/              # biblioteca pura, sem web: análise + gerador
│   │   ├── analysis/             # chromatic, spatial, structural, stats, embeddings
│   │   ├── generator/            # operações + pipeline + databend
│   │   └── schemas.py            # contratos JSON (params, features)
│   ├── api/                      # FastAPI (rotas, modelos, DB)
│   └── worker/                   # jobs arq
├── frontend/                     # React + Vite + TS
│   └── src/shaders/              # GLSL do preview do gerador
├── notebooks/
├── comfy-workflows/              # fase 3
├── data/                         # NÃO versionado (imagens, banco, cache de modelos)
└── docs/
    └── dissertacao/              # PDF e notas de referência
```

`glitch_core` não depende de FastAPI: notebooks, API e worker usam a mesma biblioteca.

---

## 10. Fora de escopo / Backlog

- Treinar ou ajustar (fine-tune) modelos próprios
- Contas de usuário, multiusuário e permissões (além de um login simples no estágio B)
- Vídeo/glitch temporal (pode virar fase futura)
- Hardware/circuit bending
- App mobile
- Raspagem automática de imagens da web (coleta é curada e documentada manualmente)

---

## 11. Decisões em aberto

- [ ] Specs da Alienware Aurora (é esta máquina ou outra? quanta VRAM?)
- [ ] VLM: local (Ollama) vs. API, a decidir na fase 2 com base em qualidade e custo
- [ ] Corpus inicial: quais artistas/obras e com que direitos de uso
- [ ] Nome final dos eixos da taxonomia (após a fase 2, a partir dos dados)
