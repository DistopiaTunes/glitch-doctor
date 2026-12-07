# Fase 0: Protocolo de validação contra a dissertação (R, 2023)

Objetivo: garantir que o pipeline Python reproduz as paletas obtidas em 2023 com o pacote R
`colordistance` antes de construir qualquer coisa em cima dele.

## Um detalhe importante sobre o código de 2023

Na dissertação, a análise usava `lower = 0.99` e `upper = 1`, descritos como forma de
"não ignorar nenhuma cor". No `colordistance`, porém, `lower`/`upper` definem o intervalo de
cor do **fundo a ser removido**: pixels com os três canais entre 0.99 e 1 (branco quase
puro) eram **excluídos** da análise.

O efeito tende a ser pequeno, mas existe: o branco puro fica sub-representado nas paletas
de 2023. Para reproduzir fielmente, use `--exclude-lower 0.99,0.99,0.99 --exclude-upper 1,1,1`.
Para as análises novas, o padrão é **não excluir nada**.

> A confirmar com o script R original (Figura 4 da dissertação).

## Passo 1: exportar a paleta no R

Para cada imagem de referência (as obras usadas no formulário e na Figura 5/6):

```r
library(colordistance)

km <- getKMeanColors("imagem.jpg", n = 8, sample.size = 20000,
                     lower = c(0.99, 0.99, 0.99), upper = c(1, 1, 1),
                     plotting = FALSE)
centros <- extractClusters(km, ordering = TRUE)   # colunas R, G, B, Pct
write.csv(centros, "imagem_r.csv", row.names = FALSE)
```

Se os argumentos do script original forem diferentes, use os originais e anote aqui.

## Passo 2: analisar a mesma imagem em Python

```bash
cd backend
python -m uv run glitch analyze ../data/referencia/imagem.jpg \
    --exclude-lower 0.99,0.99,0.99 --exclude-upper 1,1,1
```

## Passo 3: comparar

```bash
python -m uv run glitch compare-r ../data/results/imagem-XXXXXXXX/analysis.json imagem_r.csv
```

As paletas são pareadas cluster a cluster (algoritmo húngaro sobre ΔE2000) e a saída mostra o
ΔE de cada par e a média ponderada pela dominância.

## Critério de aceite (provisório)

| Métrica | Limite | Justificativa |
|---------|--------|---------------|
| ΔE2000 médio ponderado | ≤ 5.0 | ΔE ≈ 2.3 é o limiar perceptível; o K-means sobre amostras aleatórias varia entre execuções, inclusive no próprio R |
| Vértice mais próximo dos clusters dominantes (> 10%) | igual em R e Python | É o que sustenta a hipótese da dissertação |

Antes de fixar a tolerância, rode o R 5 vezes na mesma imagem (seeds diferentes) e meça a
variação R × R. A tolerância R × Python não precisa ser mais rígida que isso.

## Registro de resultados

| Imagem | ΔE ponderado | Vértices iguais? | Observações |
|--------|-------------|------------------|-------------|
| | | | |

## Como ler o índice de proximidade aos vértices

- **1.0**: todas as cores exatamente nos 8 vértices do cubo RGB.
- **0.0**: todas no centro do cubo (cinza médio).
- **≈ 0.445**: valor esperado para cores **uniformemente aleatórias** (linha de base do acaso).

O índice é calculado de duas formas:
- **pixels**: média sobre os pixels amostrados. É a medida principal para a hipótese.
- **centróides**: média sobre os centros do K-means, ponderada pela proporção. Os centróides
  são médias, então são puxados para o interior do cubo e subestimam a proximidade.
