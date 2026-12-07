# Fase 0: Validação contra a dissertação (R, 2023)

Objetivo: garantir que o pipeline Python reproduz as paletas obtidas em 2022–2023 com o pacote
R `colordistance` antes de construir qualquer coisa em cima dele.

## 1. O código R original (Figura 4)

```r
baixo <- c(1,1,1)
alto  <- c(0.99,0.99,0.99)
kmeans <- colordistance::getKMeanColors("imagens/dalle2-01.png",
                                        lower = baixo, upper = alto, n = 8)
extracion <- colordistance::extractClusters(getKMeansListObject = kmeans,
                                            ordering = TRUE, normalize = FALSE)
```

No `colordistance`, `lower`/`upper` definem o intervalo de cor do **fundo a ser removido**.
No script original os limites estão **invertidos** (lower = 1 > upper = 0.99), então nenhum
pixel cai no intervalo e **nada é excluído**. O efeito prático confirma o que a dissertação
diz ("não ignorar nenhuma cor"), mesmo que por um caminho indireto.

Portanto, **o padrão do Python (sem exclusão) reproduz 2023**. As opções `--exclude-lower` e
`--exclude-upper` continuam disponíveis para quem quiser remover um fundo de propósito.

Outros parâmetros do R que importam para a comparação:
- `getKMeanColors` amostra 20 000 pixels aleatórios e roda `kmeans` uma vez, então
  execuções diferentes podem cair em ótimos locais diferentes.
- O Python usa `n_init=10` (10 reinícios, fica com o melhor), o que é mais estável.

## 2. Material disponível: imagens e paletas dentro do PDF

O script [backend/scripts/fase0_referencias.py](../backend/scripts/fase0_referencias.py)
extrai do PDF:

| Arquivo | Origem |
|---------|--------|
| `fig05-databend-autoral.jpeg` | Figura 5, composição autoral em databend |
| `fig08-jose-irion-neto.jpeg` | Figura 8, "Sem título" |
| `fig09-mathieu-st-pierre.jpeg` | Figura 9, "Red Sun" |
| `fig10-max-capacity.jpeg` | Figura 10, "Bring back the 80's" |
| `fig11-rosa-menkman.jpeg` | Figura 11, "Glitch studies manifesto" |
| `r-palettes/fig06-r-clusters.csv` | Figura 6, barra de 8 clusters do R, **com proporções** |
| `r-palettes/form-q1-{1..5}.csv` | Questão 1 do formulário (Apêndice A), 5 tabelas de 8 cores |

```bash
cd backend
python -m uv run python scripts/fase0_referencias.py ../raphael-francsco-dissertacao_compressed.pdf
python -m uv run glitch analyze ../data/referencia/dissertacao --out ../data/results/dissertacao
```

**Limitação:** o PDF é a versão comprimida. As imagens foram recomprimidas e reduzidas, e as
paletas R foram lidas de figuras JPEG. Não são os arquivos que o R analisou em 2022.

## 3. Resultados (2026-12-07, analysis_version 0.1.0)

### 3.1 Tabelas do formulário × obras

ΔE2000 médio entre a paleta Python (K-means RGB, k=8) de cada obra e cada tabela do
formulário (pareamento húngaro, sem pesos, já que as tabelas não têm proporções):

| Obra | T1 | T2 | T3 | T4 | T5 |
|------|----|----|----|----|----|
| José Irion Neto | **9.5** | 24.1 | 24.8 | 18.7 | 22.4 |
| Mathieu St-Pierre | 19.3 | 23.6 | 21.6 | 17.3 | **15.7** |
| Max Capacity | 22.1 | **6.3** | 30.5 | 24.6 | 24.1 |
| Rosa Menkman | 19.2 | 26.5 | 22.9 | **1.1** | 21.8 |

A tabela 3 é a dos vértices puros do cubo RGB (alternativa C).

Leitura:
- **Rosa Menkman, ΔE 1.1**: reprodução praticamente exata. O pipeline Python é
  equivalente ao R quando a imagem é estável para o K-means.
- **Max Capacity (6.3) e Irion Neto (9.5)**: correspondência clara, com diferenças
  compatíveis com a recompressão das imagens e a variação do K-means.
- **St-Pierre (15.7)**: correspondência fraca. Vale conferir se a imagem do PDF é a
  mesma (recorte, versão) que foi analisada.

> **A confirmar:** o texto da dissertação (seção 8) atribui as alternativas A, B, D e E a
> Irion Neto, St-Pierre, Max Capacity e Menkman, nessa ordem. Os dados indicam
> **A = Irion Neto, B = Max Capacity, D = Menkman, E = St-Pierre**. Ou a ordem citada no texto
> não segue as letras, ou houve troca na redação.

### 3.2 Figura 5 × Figura 6 (com proporções)

| Métrica | Valor |
|---------|-------|
| ΔE ponderado | 9.4 (6 de 8 clusters com ΔE entre 1.9 e 6.4) |
| Clusters divergentes | verde #039e02 (5.8%) e azul-marinho #003b74 (2.7%) do R não aparecem no Python |
| Erro (SSE) dos centros R sobre a imagem do PDF | 0.067 |
| SSE do Python (n_init=10) | 0.038 |
| SSE de 30 execuções "estilo R" (1 início, 20k px) | 0.038 a 0.080 (mediana 0.042) |

Leitura: aplicados à imagem do PDF, os centros do R produzem proporções bem diferentes das
registradas na Figura 6 (o azul-marinho passaria de 2.7% para 17%). Isso indica que **o R
analisou uma versão diferente da imagem** (original, sem recompressão, talvez com outro
recorte), somada à instabilidade de um K-means com um único início. Não é uma
divergência de implementação. Repare também que o código da Figura 4 carrega
`dalle2-01.png`, então o script mostrado foi reutilizado entre imagens.

### 3.3 Índice de proximidade aos vértices (pixels)

| Imagem | Índice | vs. acaso (0.445) |
|--------|--------|-------------------|
| Databend autoral (Fig. 5) | 0.616 | acima |
| José Irion Neto | 0.589 | acima |
| Max Capacity | 0.549 | acima |
| Mathieu St-Pierre | 0.460 | ≈ acaso |
| Rosa Menkman | 0.404 | **abaixo** |

Primeira observação para a Q1 do ESCOPO: a tendência aos vértices **não é uniforme** entre
os artistas. A obra de Menkman fica abaixo do acaso, com cores mais neutras e
dessaturadas. Ressalva: a recompressão JPEG tende a reduzir levemente a saturação. Um corpus
maior e com arquivos originais é necessário.

## 4. Status e próximos passos

- [x] Pipeline equivalente ao R (Menkman ΔE 1.1)
- [x] Parâmetros do R original identificados (sem exclusão de fundo; k=8; 20k px)
- [ ] Se existirem os **arquivos originais** de 2022 (pasta `imagens/` do projeto R): rodar
      R e Python sobre eles para fechar a validação com o critério abaixo
- [ ] Confirmar a atribuição das alternativas B/D/E do formulário

### Critério de aceite com arquivos originais

| Métrica | Limite |
|---------|--------|
| ΔE2000 médio ponderado | ≤ 5.0, ou ≤ a variação R × R (5 execuções do R com seeds diferentes) |
| Vértice mais próximo dos clusters dominantes (> 10%) | igual em R e Python |

### Exportar uma paleta do R para comparar

```r
library(colordistance)
km <- getKMeanColors("imagem.png", n = 8, plotting = FALSE)
centros <- extractClusters(km, ordering = TRUE)   # colunas R, G, B, Pct
write.csv(centros, "imagem_r.csv", row.names = FALSE)
```

```bash
python -m uv run glitch compare-r ../data/results/<pasta>/analysis.json imagem_r.csv
```

## 5. Como ler o índice de proximidade aos vértices

- **1.0**: todas as cores exatamente nos 8 vértices do cubo RGB.
- **0.0**: todas no centro do cubo (cinza médio).
- **≈ 0.445**: valor esperado para cores **uniformemente aleatórias** (linha de base do acaso).

Calculado de duas formas:
- **pixels**: média sobre os pixels amostrados. É a medida principal para a hipótese.
- **centróides**: média sobre os centros do K-means, ponderada pela proporção. Os centróides
  são médias, então são puxados para o interior do cubo e subestimam a proximidade.
