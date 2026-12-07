# Glitch Doctor: manual prático

## 1. Para que serve

A dissertação perguntou **quais cores caracterizam a glitch art** e encontrou indícios de que as
cores dominantes tendem às 8 cores "puras" do RGB: preto, branco, vermelho, verde, azul,
ciano, magenta e amarelo.

O Glitch Doctor amplia essa pergunta para **como a imagem glitch se organiza**: onde as cores
ficam, se há faixas, blocos, repetições, ruído. Para isso, faz duas coisas:

| Faz | Para quê |
|-----|----------|
| **Mede** imagens | Transforma cada obra em números comparáveis (uma "impressão digital visual") |
| **Fabrica** glitches de forma controlada | Testa hipóteses mudando *uma coisa de cada vez* e medindo o efeito |

Em resumo, é um **laboratório**: você junta imagens, mede, provoca variações e compara.

```
  ACERVO  ──►  MEDIR  ──►  GERAR VARIAÇÕES  ──►  COMPARAR
 (suas obras,  (ficha de   (mudando um         (gráficos e
  referências)  cada uma)   parâmetro)          planilha CSV)
```

---

## 2. Ligar e desligar

```bash
docker compose up --build        # liga: abra http://localhost:8000
docker compose down              # desliga (os dados ficam guardados)
```

---

## 3. As três telas

### Coleções: o acervo
- Crie coleções (ex.: "Dissertação 2023", "Menkman", "Meus databends").
- **Enviar imagens**: escolha a **categoria de processo** (obrigatória):
  - **Operacional**: erro real de um sistema (arquivo corrompido, falha de vídeo)
  - **Manipulado**: feito de propósito por artista (código, edição)
  - **Sintético**: gerado por IA imitando glitch
  - **Desconhecido**: quando não se sabe
- Cada imagem é analisada sozinha em alguns segundos.
- **Exportar métricas (CSV)** gera uma planilha com todas as medidas, para Excel ou R.

### Ficha da imagem: o que o sistema "vê"
Clique numa imagem. A ficha mostra a paleta, um cubo RGB em 3D que você pode girar, onde
cada cor aparece e as medidas explicadas na seção 4.

### Gerador: o laboratório
1. Escolha uma imagem de **origem**.
2. Monte uma sequência de **operações** (ex.: faixas → deslocar canais) e ajuste os controles.
3. O **preview** mostra o efeito na hora (é uma aproximação).
4. **Gerar (canônico)** produz a versão oficial, que vai para o acervo já analisada.
   Os parâmetros ficam registrados: a mesma seed sempre produz a mesma imagem.
5. **Varredura**: escolha *um* parâmetro e um intervalo (ex.: densidade de 0 a 1 em 6 passos).
   O sistema gera as 6 imagens e desenha **um gráfico por medida**, mostrando como cada
   uma reage.

| Operação | O que faz |
|----------|-----------|
| Databend (JPEG real) | Corrompe bytes do arquivo. É um erro *de verdade* (operacional) |
| Pixel sorting | Ordena pixels por brilho/matiz em trechos de cada linha |
| Deslocamento de canais | Separa R, G e B (aberração cromática) |
| Interferência em faixas | Desloca faixas horizontais/verticais (tearing) |
| Fragmentação em blocos | Desloca blocos ou os troca por cores puras |
| Quantização | Reduz as cores a uma paleta (por padrão, as 8 puras) |
| Ruído | Granulação ou pontos |

---

## 4. Como ler as medidas (as mais úteis)

| Medida | Pergunta que responde | Como ler |
|--------|----------------------|----------|
| **Índice de vértices** | As cores tendem às 8 puras? (hipótese de 2023) | 1 = só cores puras · **0,445 = acaso** · abaixo disso = cores neutras/acinzentadas |
| **Orientação das faixas** | A imagem é organizada em faixas? | +1 = horizontais · −1 = verticais · 0 = sem direção |
| **Fragmentação** | A cor está em manchas grandes ou em cacos? | Mais alto = mais estilhaçada |
| **Grade de blocos 8×8** | Há marcas de compressão JPEG? | 1 = nenhuma · acima de 1,3 = grade visível |
| **Desalinhamento RGB** | Os canais de cor estão deslocados? | Em pixels; 0 = alinhados |
| **Repetição** | Há padrões que se repetem? | 0 a 1; mais alto = mais repetitivo |
| **Entropia** | Quanta "informação/desordem" há? | 0 a 1; mais alto = mais variada/caótica |
| **Alta frequência** | Há muito detalhe fino/ruído? | % da energia da imagem em detalhes finos |

**Atenção ao ler gráficos de varredura**: cada gráfico mostra a **amplitude**. Se ela for de
0,1%, a linha pode parecer subir muito, mas o efeito é desprezível.

---

## 5. Três experimentos prontos

**A. Testar a hipótese de 2023 num acervo maior**
1. Envie obras de vários artistas, cada um na sua coleção.
2. Exporte o CSV e compare o **índice de vértices** com 0,445 (o acaso).
3. *Já se viu:* Irion Neto (0,59) e Max Capacity (0,55) ficam acima; Menkman (0,40) fica
   abaixo. A tendência não é universal.

**B. Mesma paleta, composições diferentes**
1. No gerador, use **Quantização** (8 cores puras) e gere duas versões: uma com
   **faixas**, outra com **blocos**.
2. Compare as fichas: a paleta é a mesma, mas a **orientação** e a **fragmentação** mudam.
   É o que o K-means sozinho não enxergava.

**C. Mais fragmentação gera mais desordem?**
1. Gerador → **Fragmentação em blocos** → Varredura em "Fragmentação" de 0 a 1.
2. Observe o gráfico de **entropia**.
3. *Já se viu:* no databend da Fig. 5 a entropia **caiu** (0,89 → 0,74), porque blocos de cor
   pura apagam textura. Fragmentar não é o mesmo que desordenar.

---

## 6. Experimentos automáticos (sem ajustar à mão)

Em vez de mexer nos controles um a um, você descreve o teste num arquivo `.yaml` e o
computador roda todas as combinações sozinho. Cada experimento vira um **acervo próprio**
em `data/experiments/<nome>/`, separado das coleções da interface web:

| Arquivo | O que é |
|---------|---------|
| `PARAMETROS.md` | Documento do teste: pergunta, pipeline, valores testados, lista de configurações |
| `relatorio.html` | Relatório com gráficos: abra no navegador (funciona sem internet) |
| `resultados.csv` | Uma linha por imagem gerada, com todas as medidas (Excel, R) |
| `imagens/` | As imagens geradas, uma pasta por configuração; `imagens/original/` = suas obras |

**Como rodar** (no terminal, dentro de `backend/`):

```bash
python -m uv run glitch experiment run ../docs/experimentos/02-um-por-vez.yaml --dry-run   # só mostra o plano e o tempo
python -m uv run glitch experiment run ../docs/experimentos/02-um-por-vez.yaml             # roda
```

- Usa vários núcleos em **prioridade baixa**: dá para continuar usando o PC.
- **Ctrl+C** interrompe; rodar o mesmo comando de novo **continua de onde parou**.
- Para refazer uma imagem em alta resolução (ex.: para impressão):
  `glitch experiment regenerate ../data/experiments/<nome> c0004 obra.jpeg --seed 0 --max-side 2048`

**Três modelos prontos** em `docs/experimentos/`, para copiar e editar (tempos medidos nas 13
pinturas a 512 px):

| Arquivo | Desenho | Quando usar | Tempo |
|---------|---------|-------------|-------|
| `01-triagem.yaml` | **aleatório**: sorteia combinações de todos os parâmetros | Primeiro passo: descobrir quais parâmetros importam | ~13 min |
| `02-um-por-vez.yaml` | **um por vez**: cada parâmetro muda sozinho | Ver o efeito isolado de cada parâmetro (o mais fácil de ler) | ~1,5 min |
| `03-grade.yaml` | **grade**: todas as combinações de 2 parâmetros | Ver se dois parâmetros interagem | ~1,5 min |

**Os campos do arquivo:**

```yaml
nome: meu-teste              # nome da pasta do acervo (sem espaços)
pergunta: "..."              # opcional; aparece no relatório e no PARAMETROS.md
imagens: data/referencia/compositions
max_side: 512                # resolução dos testes
seeds: 3                     # repetições com acaso diferente (mostra o que é efeito e o que é sorte)
base: [quantize, block_shift]          # pipeline de partida (valores padrão, ou {op: ..., campo: valor})
modo: um_por_vez                       # um_por_vez | grade | aleatorio
variar:
  block_shift.amount: {de: 0, ate: 1, passos: 6}   # intervalo
  block_shift.block_size: [8, 16, 32, 64]          # lista de valores
destaque: [luminance_entropy]          # medidas que sempre aparecem no relatório
```

**Como ler o relatório:**
1. **Sensibilidade** (mapa de cores): vermelho = a medida sobe com o parâmetro; azul = desce;
   cinza = não muda. É o resumo do experimento.
2. **Ruído de seed**: medidas acima de 0,5 variam mais por acaso do que pelo parâmetro.
3. **Efeito de cada parâmetro**: curvas com a faixa entre a obra mais baixa e a mais alta.
   Confira sempre a **amplitude**.
4. **Folhas de contato e extremos**: as imagens, para confrontar número e olhar.

Mudou o `.yaml`? Mude também o `nome`: o sistema se recusa a misturar resultados de testes
diferentes na mesma pasta.

---

## 7. Três regras de ouro

1. **Sempre informe a procedência** (categoria, autoria, licença), mesmo que seja "desconhecido".
2. **Não misture sintético com histórico.** A categoria existe para separar os dois nas análises.
3. **Os números são pistas, não veredictos.** Confronte sempre com a imagem e com o seu olhar.

---

## 8. O que ainda não faz (próximas fases)

| Fase | O que vem |
|------|-----------|
| 2 | IA que agrupa imagens por semelhança visual e desenha um mapa do acervo |
| 3 | Glitch sintético com IA generativa, comparado com os operacionais e os manipulados |
| 4 | Tradução para pintura e **som** (Max/MSP, TouchDesigner) |

Detalhes técnicos: [README.md](README.md) · Escopo completo: [ESCOPO.md](ESCOPO.md)
