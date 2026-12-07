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

## 6. Três regras de ouro

1. **Sempre informe a procedência** (categoria, autoria, licença), mesmo que seja "desconhecido".
2. **Não misture sintético com histórico.** A categoria existe para separar os dois nas análises.
3. **Os números são pistas, não veredictos.** Confronte sempre com a imagem e com o seu olhar.

---

## 7. O que ainda não faz (próximas fases)

| Fase | O que vem |
|------|-----------|
| 2 | IA que agrupa imagens por semelhança visual e desenha um mapa do acervo |
| 3 | Glitch sintético com IA generativa, comparado com os operacionais e os manipulados |
| 4 | Tradução para pintura e **som** (Max/MSP, TouchDesigner) |

Detalhes técnicos: [README.md](README.md) · Escopo completo: [ESCOPO.md](ESCOPO.md)
