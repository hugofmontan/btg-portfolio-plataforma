# Resultados oficiais — Motor de Simulação de Monte Carlo

Gerado por `python -m montecarlo`. Janela completa (2015-01-30 a 2026-11-18, janela derivada da completude dos dados), 2.928 retornos, 12 séries simuláveis (base do BTG de 26/11/2026; IDA IPCA com retorno ÷ 0,85), n = 10.000, amplitude ±5%, piso de 5% por ativo selecionado (o padrão da tela, 10%, com 12 séries a 8,33% deixaria só a carteira informada viável), semente 42. Tempo da simulação: 37.7 ms (linha ignorada pelo teste).

## Entrada (analyze() da Sprint 2)

- Taxa livre de risco (CDI médio): 9,68% a.a.
- Número de condição de Σ: 2.243e+04

| Série | μ anual | σ anual | Sharpe isolado |
|---|---:|---:|---:|
| CDI | 9,68% | 0,25% | 0,000 |
| IRF-M | 10,14% | 4,17% | 0,110 |
| IMA-B5 | 10,61% | 2,97% | 0,314 |
| IMA-B | 10,43% | 7,40% | 0,102 |
| IMA-B5+ | 10,30% | 10,88% | 0,057 |
| IHFA | 9,88% | 4,70% | 0,043 |
| IBOV | 13,73% | 23,43% | 0,173 |
| S&P BRL | 20,14% | 17,51% | 0,597 |
| BTG ALPHA (FIA) | 13,74% | 21,29% | 0,191 |
| BRL | 8,06% | 16,19% | -0,100 |
| IDA IPCA | 11,18% | 6,56% | 0,229 |
| IDA DI | 10,63% | 0,88% | 1,079 |

## Carteira oficial (pesos iguais) e estresse (ADR 0007)

- Carteira informada: 8,33% em cada uma das 12 séries → retorno 11,54%, volatilidade 6,02%, Sharpe 0,3097
- Nuvem (±5%): volatilidade de 4,73% a 7,54% (P5–P95), retorno de 11,04% a 12,16%, Sharpe de 0,249 a 0,387
- Sharpe máximo (melhor sorteada): 0,4685
- Variações com Sharpe maior que a informada: 42,9%; que a dominam (menos risco e mais retorno): 11,8%
- Pesos truncados em zero: 0,00%; desvio médio dos pesos: 2,64%
- Borda eficiente: 20 pontos

### Amplitude do estresse

| Amplitude | Vol. P5–P95 | Retorno P5–P95 | Sharpe máximo | Sharpe > informada | Dominam | Pesos no piso | Desvio médio dos pesos | Maior desvio da média de um peso |
|---|---|---|---:|---:|---:|---:|---:|---:|
| ±2% | 5,22%–6,87% | 11,21%–11,88% | 0,4071 | 47,9% | 12,9% | 4,27% | 1,49% | 0,03% |
| ±5% | 4,73%–7,54% | 11,04%–12,16% | 0,4685 | 42,9% | 11,8% | 24,79% | 2,64% | 0,05% |
| ±10% | 4,44%–8,01% | 10,95%–12,38% | 0,5152 | 38,8% | 10,6% | 39,06% | 3,31% | 0,06% |
| ±20% | 4,28%–8,38% | 10,89%–12,54% | 0,5391 | 36,2% | 9,3% | 48,53% | 3,76% | 0,06% |

### Amplitude do estresse sem piso (ADR 0007)

| Amplitude | Vol. P5–P95 | Retorno P5–P95 | Sharpe máximo | Sharpe > informada | Dominam | Pesos zerados | Desvio médio dos pesos | Maior desvio da média de um peso |
|---|---|---|---:|---:|---:|---:|---:|---:|
| ±2% | 5,18%–6,92% | 11,19%–11,89% | 0,4099 | 48,2% | 12,8% | 0,00% | 1,54% | 0,04% |
| ±5% | 4,20%–8,28% | 10,69%–12,39% | 0,5518 | 45,7% | 11,7% | 4,89% | 3,77% | 0,09% |
| ±10% | 3,60%–9,71% | 10,34%–12,94% | 0,6572 | 40,7% | 10,5% | 20,31% | 6,02% | 0,11% |
| ±20% | 3,29%–10,89% | 10,13%–13,43% | 0,7044 | 36,6% | 8,9% | 34,05% | 7,68% | 0,14% |

## Fronteira de Markowitz (ADR 0008), piso de 5% em cada ativo selecionado

- Variância mínima: 10,67% a.a., 3,29% de volatilidade, Sharpe 0,3026 (CDI 33,0%, IRF-M 5,0%, IMA-B5 5,0%, IMA-B 5,0%, IMA-B5+ 5,0%, IHFA 5,0%, IBOV 5,0%, S&P BRL 5,0%, BTG ALPHA 5,0%, BRL 14,3%, IDA IPCA 5,0%, IDA DI 7,7%)
- Máximo Sharpe: 14,53% a.a., 8,86% de volatilidade, Sharpe 0,5474 (CDI 5,0%, IRF-M 5,0%, IMA-B5 5,0%, IMA-B 5,0%, IMA-B5+ 5,0%, IHFA 5,0%, IBOV 5,0%, S&P BRL 41,2%, BTG ALPHA 5,0%, BRL 8,8%, IDA IPCA 5,0%, IDA DI 5,0%)
- Fronteira: 50 pontos, volatilidade de 3,29% a 9,71%, retorno até 14,98%
- Carteira informada × fronteira: no mesmo risco, a fronteira rende +1,34 p.p. (12,88%); no mesmo retorno, tem −2,04 p.p. (3,98%) de volatilidade

### Sem piso (referência: o problema do Otimizador do grupo)

- Variância mínima: 9,69% a.a., 0,25% de volatilidade, Sharpe 0,0473 (CDI 98,9%, IDA DI 0,5%)
- Máximo Sharpe: 10,86% a.a., 0,91% de volatilidade, Sharpe 1,2960 (IMA-B5 6,5%, S&P BRL 2,8%, BRL 1,0%, IDA DI 89,7%)
- Carteira informada × fronteira: no mesmo risco, a fronteira rende +2,36 p.p. (13,90%); no mesmo retorno, tem −4,20 p.p. (1,82%) de volatilidade

## Perfis do BTG nas séries simuláveis (ADR 0009)

| Perfil | Carteira-modelo | μ | σ | CDI + | σ esperada (BTG) | Target (BTG) |
|---|---|---:|---:|---:|---:|---:|
| P1 | CDI 30,0%, IMA-B5 10,0%, IHFA 10,0%, IDA IPCA 15,0%, IDA DI 35,0% | 10,35% | 1,64% | 0,67 p.p. | 1,0% | CDI + 1,0 |
| P2 | CDI 17,5%, IMA-B5 7,5%, IMA-B5+ 2,5%, IHFA 20,0%, IBOV 2,5%, S&P BRL 2,5%, BTG ALPHA 2,5%, IDA IPCA 20,0%, IDA DI 25,0% | 10,81% | 3,54% | 1,13 p.p. | 2,5% | CDI + 1,5 |
| P3 | CDI 15,0%, IMA-B5 5,0%, IMA-B5+ 5,0%, IHFA 20,0%, IBOV 5,0%, S&P BRL 5,0%, BTG ALPHA 5,0%, IDA IPCA 20,0%, IDA DI 20,0% | 11,22% | 4,92% | 1,54 p.p. | 4,0% | CDI + 2,0 |
| P4 | CDI 15,0%, IMA-B5 5,0%, IMA-B5+ 7,5%, IHFA 20,0%, IBOV 8,8%, S&P BRL 5,0%, BTG ALPHA 8,8%, IDA IPCA 20,0%, IDA DI 10,0% | 11,44% | 6,65% | 1,76 p.p. | 5,5% | CDI + 3,0 |
| P5 | CDI 15,0%, IMA-B5 5,0%, IMA-B5+ 10,0%, IHFA 20,0%, IBOV 11,2%, S&P BRL 7,5%, BTG ALPHA 11,2%, IDA IPCA 20,0% | 11,83% | 8,16% | 2,15 p.p. | 7,0% | CDI + 3,5 |

## Exploração do espaço inteiro (referência: ADRs 0002 e 0003)

Nuvem sem carteira informada, pesos sorteados sobre todas as alocações possíveis.

| Sorteio | Vol. mínima | Vol. máxima | Vol. média | Sharpe máximo | Maior peso (média) |
|---|---:|---:|---:|---:|---:|
| Uniforme ÷ soma | 2,421% | 11,45% | 6,16% | 0,5916 | 0,16 |
| Dirichlet α = 1,0 | 1,769% | 16,09% | 6,43% | 0,6664 | 0,26 |
| Dirichlet α = 0,3 | 0,386% | 21,16% | 7,13% | 1,0744 | 0,42 |
| Dirichlet α = 0,1 | 0,250% | 23,43% | 8,00% | 1,2667 | 0,63 |

### Convergência do Sharpe máximo (Dirichlet α = 1)

- n = 100: 0,5263
- n = 1.000: 0,5781
- n = 10.000: 0,6664
- n = 100.000: 0,7821
- Carteira ótima (SLSQP, oráculo dos testes): 1,2960

## Leitura

**Estresse da carteira informada:** A carteira informada tem 11,54% a.a. de retorno esperado com 6,02% de volatilidade (Sharpe 0,310), em 12 ativos. Sacudindo os pesos com ±5% de amplitude em 10.000 sorteios, a volatilidade vai de 4,73% a 7,54% e o retorno de 11,04% a 12,16% (faixa de 5% a 95%). 42,9% das variações têm Sharpe maior que a carteira informada e 11,8% têm ao mesmo tempo menos risco e mais retorno: há folga para melhorar a alocação sem trocar os ativos. O ruído truncou 0,0% dos pesos em zero e deslocou cada peso, em média, 2,6% do valor informado. O BTG ALPHA (FIA) entra com peso na carteira; isolado, tem Sharpe 0,191. A melhor variação sorteada é só a melhor entre as sorteadas: achar a carteira ótima exige resolver o problema de otimização (Otimizador e Sprint 4).

**Espaço inteiro (referência):** As 10.000 carteiras vão de 1,77% a 16,09% de volatilidade e de 9,32% a 16,80% de retorno esperado, com os mesmos ativos: só os pesos mudam. A borda superior esquerda é onde a fronteira eficiente vai se formar; abaixo dela, toda carteira tem outra com mais retorno para o mesmo risco. A melhor sorteada tem Sharpe 0,666 (12,23% a.a. com 3,82% de volatilidade), concentrada em IDA DI 42%, S&P BRL 18%, IDA IPCA 10%. O melhor ativo isolado pelo Sharpe é IDA DI (1,079); a nuvem não chega a ele: o sorteio uniforme espalha peso em todos os ativos, e só a otimização concentra onde o Sharpe está. O BTG ALPHA (FIA) tem Sharpe 0,191: 88,3% das carteiras sorteadas superam esse Sharpe, e 1,8% têm ao mesmo tempo menos risco e mais retorno. A carteira ótima (otimização formal) tem Sharpe 1,296: nenhuma das 10.000 sorteadas chega lá. Sortear encontra boas carteiras; achar a melhor exige resolver o problema de otimização.
