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

| Operação | O que faz | Tipo |
|----------|-----------|------|
| Databend JPEG | Corrompe bytes de um JPEG real (dados ou tabelas), corta o arquivo, muda o formato | **erro real** |
| Databend PNG | Corrompe os dados de um PNG real; o filtro do PNG espalha o erro | **erro real** |
| Leitura crua errada | Lê os bytes da imagem com largura de linha ou alinhamento errados | **erro real** |
| Pixel sorting | Ordena pixels por brilho/matiz em trechos de cada linha | intervenção |
| Deslocamento de canais | Separa R, G e B (aberração cromática) | simulação |
| Interferência em faixas | Desloca faixas horizontais/verticais (tearing) | simulação |
| Fragmentação em blocos | Desloca blocos ou **pinta blocos com as 8 cores puras** | simulação |
| Quantização | Reduz as cores a uma paleta (por padrão, **as 8 puras**) | intervenção |
| Ruído | Granulação ou pontos | simulação |

**Erro real** = um decodificador de verdade lendo bytes corrompidos: as cores e formas saem do
erro, ninguém as escolhe. Simulações e intervenções servem para criar, mas **não valem como
evidência**: a fragmentação e a quantização colocam as cores do cubo RGB na imagem, ou seja,
injetam a própria hipótese que se quer testar. Por isso os experimentos automáticos (seção 6)
aceitam só erro real.

---

## 4. Glossário: o que cada medida significa

**Palavras que aparecem muito**

| Palavra | Quer dizer |
|---------|-----------|
| **Entropia** | Medida de variedade ou imprevisibilidade. Pouca entropia = poucos valores, previsível (uma área chapada). Muita = muitos valores, misturados por igual |
| **Anisotropia** | "Ter uma direção preferida". Uma imagem de listras horizontais é anisotrópica; uma de manchas redondas, não |
| **Frequência / espectro** | A imagem decomposta em ondas (análise de Fourier). Alta frequência = variações de poucos pixels (grão, serrilhado); baixa = mudanças lentas e amplas |
| **K-means** | O método que agrupa os pixels nas 8 cores principais da imagem (a paleta) |
| **ΔE (CIELAB)** | Diferença entre duas cores numa escala feita para acompanhar o olho: ~2 mal se nota, ~10 é evidente |
| **Seed** | O número que fixa o sorteio de uma operação. Mesma seed, mesma imagem; outra seed, outro sorteio com os mesmos parâmetros |

**As medidas**

| Medida | O que mede | Como ler |
|--------|-----------|----------|
| **Índice de vértices RGB (pixels)** | O quanto as cores da imagem estão perto das 8 cores puras do cubo RGB (preto, branco, vermelho, verde, azul, ciano, magenta, amarelo). É a hipótese da dissertação. | 1 = só cores puras. 0,445 = o que se espera de cores sorteadas ao acaso. Abaixo de 0,445 = cores intermediárias, acinzentadas ou terrosas. |
| **Fração de pixels próximos a vértices** | Que parte dos pixels está praticamente em cima de uma das 8 cores puras. | 0 a 1. 0,2 = um quinto da imagem é cor pura (ou quase). |
| **Intensidade de cor (colorfulness)** | Quão vivas e variadas são as cores no conjunto (medida de Hasler e Süsstrunk, 2003). | 0 = cinza. ~30 = pouco colorida. ~60 = bem colorida. Acima de ~100 = extremamente colorida. |
| **Saturação média** | Em média, quão 'puras' são as cores: o oposto de acinzentadas ou desbotadas. | 0 a 1. 0 = só tons de cinza; perto de 1 = cores puras. |
| **Orientação das faixas** | Se a imagem é organizada em faixas: compara o quanto o brilho muda de uma linha para outra com o quanto muda de uma coluna para outra. | +1 = faixas horizontais. −1 = faixas verticais. Perto de 0 = sem faixas dominantes. |
| **Direção da continuidade da cor** | 'Anisotropia' quer dizer 'ter uma direção preferida'. Mede se a mesma cor continua mais para o lado (horizontal) ou mais para baixo (vertical) entre pixels vizinhos. | Positivo = a cor se estende na horizontal; negativo = na vertical; 0 = sem direção. Os valores costumam ser pequenos: ±0,05 já indica direção clara. |
| **Fragmentação (fração em cacos)** | Que parte da imagem é feita de 'cacos': manchas de cor muito pequenas (menos de 0,1% da imagem), separadas das áreas maiores da mesma cor. | 0 = cores em áreas grandes e contínuas. Perto de 1 = imagem toda estilhaçada. |
| **Manchas de cor / 10 mil px** | Quantas manchas de cor separadas existem a cada 10 mil pixels. | Mais = imagem mais picotada. Compare entre imagens; o valor absoluto depende da resolução. |
| **Orientação das bordas** | Se os contornos (onde o brilho muda bruscamente) correm mais na horizontal ou na vertical. | +1 = contornos horizontais. −1 = verticais. 0 = sem direção preferida. |
| **Densidade de bordas** | Que parte dos pixels está sobre um contorno nítido. | 0,05 = poucos contornos (imagem lisa). 0,3 ou mais = imagem muito recortada. |
| **Grade de blocos 8×8** | Se há uma grade de quadradinhos de 8 px, como a que a compressão JPEG deixa: compara as quebras exatamente nas fronteiras da grade com as quebras fora delas. | 1 = sem grade. Acima de 1,3 = grade visível. Acima de 3 = blocos dominam a imagem. |
| **Força de repetição** | O quanto a imagem se parece com uma cópia deslocada de si mesma: trechos duplicados, listras regulares, blocos repetidos. | 0 = nada se repete. 1 = repetição perfeita. |
| **Desalinhamento dos canais (px)** | Quantos pixels o vermelho ou o azul estão deslocados em relação ao verde (o efeito de 'óculos 3D' ou aberração cromática). | 0 = canais alinhados. Medido até 32 px. |
| **Variedade de tons (entropia de luminância)** | 'Entropia' é uma medida de variedade ou imprevisibilidade. Aqui: quantos tons de claro a escuro a imagem usa, e com que equilíbrio. Não diz nada sobre onde os tons estão. | 0 = um único tom. 1 = todos os 256 tons de cinza usados por igual. Quedas grandes indicam áreas chapadas ou tons perdidos. |
| **Textura fina (entropia local)** | A mesma ideia de variedade, mas medida em janelinhas de ~9 px espalhadas pela imagem: há textura e granulação em toda parte, ou áreas lisas e chapadas? | Alta = textura/grão por toda a imagem. Baixa = áreas lisas, chapadas, de cor uniforme. |
| **Equilíbrio da paleta (entropia)** | Se as 8 cores principais (encontradas pelo K-means) ocupam áreas parecidas, ou se uma ou duas dominam. | 1 = as 8 cores dividem a imagem por igual. Perto de 0 = uma cor domina. |
| **Detalhe fino (alta frequência)** | Que parte da 'energia' visual está em variações de poucos pixels: ruído, grão, serrilhado, bordas muito finas (análise de Fourier). | 0 a 1. Mais alto = mais detalhe fino e ruído; mais baixo = imagem mais suave. |
| **Orientação espectral** | Outra forma de detectar faixas, pela análise de frequência (Fourier): as estruturas são mais horizontais ou verticais? Mais sensível a listras finas e regulares. | +1 = estruturas horizontais. −1 = verticais. 0 = sem direção. |
| **Ritmo regular (periodicidade)** | Se há um padrão que se repete em intervalos regulares (listras, grade, trama): mede o quanto a frequência mais forte se destaca das outras. | Escala logarítmica e relativa: compare com a obra original. Mais alto = ritmo mais regular. (Imagens comuns já ficam em torno de 4, por causa da estrutura natural.) |
| **Mudança visível (fração da imagem)** | Que parte da imagem mudou a ponto de se notar, em relação à obra original na mesma resolução. As duas são levemente desfocadas antes da comparação (como o olho vê à distância), para que a simples compressão não conte como mudança. | 0 = nada mudou. Abaixo de 0,02 (2%) = praticamente invisível. 0,5 = metade da imagem mudou. |
| **Diferença média de cor (ΔE)** | Diferença média de cor entre o teste e a obra original, na escala CIELAB (feita para acompanhar a percepção humana). | ~2 = limite do perceptível. ~10 = diferença evidente. Acima de 30 = outra imagem. |

As duas últimas (visibilidade) só existem nos experimentos automáticos, porque comparam o teste
com a obra original. No relatório de cada experimento, o glossário mostra também a faixa de cada
medida **nas suas obras originais**, para servir de referência.

**Atenção ao ler gráficos de varredura**: cada gráfico mostra a **amplitude**. Se ela for de
0,1%, a linha pode parecer subir muito, mas o efeito é desprezível.

---

## 5. Três experimentos prontos

**A. Testar a hipótese de 2023 num acervo maior**
1. Envie obras de vários artistas, cada um na sua coleção.
2. Exporte o CSV e compare o **índice de vértices** com 0,445 (o acaso).
3. *Já se viu:* Irion Neto (0,59) e Max Capacity (0,55) ficam acima; Menkman (0,40) fica
   abaixo. A tendência não é universal.

**B. Mesma paleta, composições diferentes** (exercício de criação, não evidência)
1. No gerador, use **Quantização** (8 cores puras) e gere duas versões: uma com
   **faixas**, outra com **blocos**.
2. Compare as fichas: a paleta é a mesma, mas a **orientação** e a **fragmentação** mudam.
   É o que o K-means sozinho não enxergava.

**C. O erro real puxa as cores para o cubo RGB?**
1. Rode os experimentos `01-jpeg` e `02-png` (seção 6).
2. Compare o **índice de vértices** dos testes com o das obras originais.
3. *Primeira leitura (13 pinturas):* ver o relatório de cada experimento. Uma versão anterior
   deste manual dizia que "fragmentar baixa a entropia"; esse resultado foi descartado, porque a
   fragmentação pintava blocos com cores puras e o efeito vinha dessa pintura, não do erro.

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
python -m uv run glitch experiment run ../docs/experimentos/01-jpeg.yaml --dry-run   # só mostra o plano e o tempo
python -m uv run glitch experiment run ../docs/experimentos/01-jpeg.yaml             # roda
```

- Usa vários núcleos em **prioridade baixa**: dá para continuar usando o PC.
- **Ctrl+C** interrompe; rodar o mesmo comando de novo **continua de onde parou**.
- Para refazer uma imagem em alta resolução (ex.: para impressão):
  `glitch experiment regenerate ../data/experiments/<nome> c0004 obra.jpeg --seed 0 --max-side 2048`

**Só erro real.** Os experimentos aceitam apenas `databend`, `png_bend` e `raw_misread`; outras
operações são recusadas com uma explicação (seção 3).

**Quatro modelos prontos** em `docs/experimentos/`, para copiar e editar (13 pinturas a 512 px; o
tempo dobra se o PC estiver em uso, porque o experimento cede a vez):

| Arquivo | O que testa | Desenho | Tempo |
|---------|-------------|---------|-------|
| `01-jpeg.yaml` | Databend JPEG: bytes, qualidade, modo, tabelas, corte, progressivo, subamostragem | um por vez | 4 a 8 min |
| `02-png.yaml` | Databend PNG: bytes, filtro, modo | um por vez | 3 a 5 min |
| `03-leitura-crua.yaml` | Largura de linha e alinhamento de bytes errados | um por vez | < 1 min |
| `04-jpeg-grade.yaml` | Bytes corrompidos × qualidade JPEG, todas as combinações | grade | 4 a 8 min |

**Os campos do arquivo:**

```yaml
nome: meu-teste              # nome da pasta do acervo (sem espaços)
pergunta: "..."              # opcional; aparece no relatório e no PARAMETROS.md
imagens: data/referencia/compositions
max_side: 512                # resolução dos testes
seeds: 3                     # repetições com acaso diferente (mostra o que é efeito e o que é sorte)
base:                                  # pipeline de partida (só erro real)
  - {op: databend, corruptions: 3}
modo: um_por_vez                       # um_por_vez | grade | aleatorio
variar:
  databend.corruptions: [0, 1, 3, 10]           # lista de valores
  databend.truncate: {de: 0, ate: 0.75, passos: 4}   # intervalo
  databend.mode: [replace, insert, delete]      # escolhas
destaque: [vertex_index]               # medidas que sempre aparecem no relatório
```

**Como ler o relatório** (nesta ordem):
1. **Dá para ver?** Para cada parâmetro, quanto da imagem muda de forma perceptível. Parâmetros
   marcados como **invisível**, **sutil** ou **não faz diferença** não devem ser interpretados.
   **Imagens perdidas** (o decodificador desistiu e devolveu tudo cinza) acima de 20% também
   pedem cautela.
2. **Sensibilidade**: o resumo. Parâmetros numéricos: vermelho = a medida sobe com o parâmetro,
   azul = desce. Parâmetros de escolha (filtro, modo): força do efeito de 0 a 1, sem direção.
   Passe o mouse para ler o que cada medida significa.
3. **Ruído de seed**: medidas acima de 0,5 variam mais por acaso (onde o byte foi corrompido) do
   que pelo parâmetro.
4. **Efeito de cada parâmetro**: curvas com a faixa entre a obra mais baixa e a mais alta, e
   folhas de contato com 3 obras. Confira sempre a **amplitude**.
5. **Extremos** e **glossário**, no fim.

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
