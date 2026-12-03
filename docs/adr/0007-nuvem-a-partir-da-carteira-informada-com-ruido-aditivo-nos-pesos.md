# ADR 0007: a nuvem estressa os pesos da carteira informada com ruído aditivo em p.p.

- Status: aceito (substitui a ADR 0002 como sorteio da tela; a 0002 fica como exploração de referência)
- Data: 2026-11-18
- Decisores: Hugo Montan
- Consultados: SPEC §4.3 e §5.3; ADR 0002 (Dirichlet sobre o espaço inteiro); decisão de Hugo Montan em 18/11/2026 (a nuvem parte da carteira informada e estressa os pesos dela; ruído aditivo e renormalização)
- Informados: Grupo 4
- Dados: base da ADR 0001 (janela completa de 30/01/2015 a 10/11/2026, 2.922 retornos, 8 séries simuláveis, r_f 9,67%); carteira oficial = 12,5% em cada série; n = 10.000, semente 42; amplitudes de ±2, ±5, ±10 e ±20 p.p.; números sem o piso da ADR 0008 (`peso_minimo = 0`), salvo onde indicado; carteira-exemplo "moderada" (CDI 35%, IMA-B5 25%, IMA-B5+ 10%, IBOV 10%, S&P BRL 15%, BTG ALPHA 5%) medida no universo dos 6 ativos com peso, como a API faz

## Contexto e problema
A exploração da ADR 0002 sorteia carteiras sobre todas as alocações possíveis e responde
"que carteiras existem com estes ativos". O gestor faz outra pergunta: ele já tem a alocação
do FOF entre as classes e quer saber quanto o risco e o retorno dela mudam se os pesos se
moverem, por rebalanceamento, por deriva de mercado ou por uma decisão de alocação. A nuvem
precisa partir da carteira informada e sacudir os pesos dela. A escolha é **como** sacudir: a
forma do ruído define o que "amplitude" significa na tela e quais efeitos colaterais aparecem
(pesos que vão a zero, média deslocada do informado).

## Critérios de decisão
- A amplitude do estresse é legível na unidade em que o gestor pensa um rebalanceamento:
  pontos percentuais por ativo ("cada peso varia ±5 p.p.").
- Pesos ≥ 0 somando 1 (sem venda a descoberto nem alavancagem); ativos com 0% ficam fora: o
  estresse é sobre o que a carteira tem.
- Mesma semente, mesma nuvem; mesmo formato de saída da exploração (o combinado com o
  Otimizador).
- Os efeitos colaterais do método aparecem como números na API e na tela, não escondidos.

## Opções consideradas
- Opção A: ruído aditivo normal, wᵢ = max(w₀ᵢ + εᵢ, 0) com εᵢ ~ N(0, amplitude²) nos ativos
  com w₀ᵢ > 0, depois dividido pela soma.
- Opção B: Dirichlet centrada, W ~ Dirichlet(κ · w₀), com κ escolhido para dar o mesmo
  desvio-padrão por peso.
- Opção C: dois modos na tela ("explorar o espaço" e "estressar a carteira").
- Opção D: manter a nuvem do espaço inteiro (ADR 0002) e só marcar a carteira informada.

## Decisão
Escolhemos a Opção A, porque a amplitude é literalmente "±X p.p. em cada peso", a unidade em
que o gestor pensa um rebalanceamento. A Dirichlet centrada tem média exata e nunca zera um
peso, mas o parâmetro κ não é uma amplitude: para ±5 p.p. em pesos de 12,5%, κ = w(1 − w)/amp²
− 1 = 0,125 · 0,875 / 0,05² − 1 = 42,75, um número que depende do peso e que o gestor não lê.
Registro: decisão de Hugo Montan (responsável pelo artefato), 18/11/2026. Os efeitos
colaterais da Opção A são medidos por `resumo_estresse` (pesos zerados, pesos no piso, desvio
médio e média por ativo), devolvidos pela API e avisados na tela.

- **Amplitude:** desvio-padrão do ruído em unidades de peso; atalhos ±2, ±5 (padrão), ±10 e
  ±20 p.p.; máximo 100 p.p.
- **Universo:** os ativos com peso > 0 na carteira informada; μ e Σ de `preparar_mercado()`
  sobre esses ativos, na janela completa.
- **Com o piso da ADR 0008** (padrão da tela), cada variação é projetada em {wᵢ ≥ pisoᵢ,
  Σw = 1}: nada é truncado em zero; o ruído que levaria o peso abaixo do piso deixa o peso
  exatamente no piso.
- **Exploração de referência:** a Dirichlet uniforme da ADR 0002 continua em
  `simular_carteiras` e na evidência; a tela usa só o estresse.

## Consequências
- Bom, porque a nuvem responde à pergunta do gestor sobre a carteira dele, que aparece como
  anel no meio da nuvem, com a faixa P5–P95 de risco e retorno.
- Bom, porque a amplitude é um número que o gestor entende sem tradução.
- Ruim, porque o truncamento acumula pesos em zero: sem piso, com pesos de 12,5%, 10,66% dos
  pesos sorteados vão a zero com ±10 p.p. e 26,64% com ±20 p.p. Com o piso ligado o acúmulo
  muda de lugar: nada vai a zero, mas 29,7% dos pesos ficam exatamente no piso com ±5 p.p.
  (9,2% / 41,1% / 49,7% com ±2 / ±10 / ±20). A tela avisa acima de 10% zerados ou 50% no piso.
- Ruim, porque o truncamento desloca a média dos pesos pequenos: um peso de 5% estressado em
  ±5 p.p. fica em média em 5,32% (o ruído negativo é cortado, o positivo não). Com pesos
  iguais o efeito é simétrico: maior desvio da média, 0,06 p.p.
- Ruim, porque a nuvem é local: a melhor sorteada é a melhor **perto da carteira**, não do
  espaço. O rótulo "não a ótima" continua, e a fronteira da ADR 0008 mostra o ótimo.

### Impacto numérico
Carteira oficial (pesos iguais, 8 séries): retorno 12,10% a.a., volatilidade 7,64%, Sharpe
0,3173. Nuvem de 10.000 variações, semente 42, **sem piso** (evidência, tabela "Amplitude do
estresse sem piso"):

| Amplitude | Vol. P5–P95 | Retorno P5–P95 | Sharpe máximo sorteado | Sharpe > informada | Dominam a informada | Pesos zerados | Desvio médio dos pesos | Maior desvio da média |
|---|---|---|---:|---:|---:|---:|---:|---:|
| ±2 p.p. | 6,84%–8,49% | 11,75%–12,45% | 0,3916 | 49,7% | 13,2% | 0,00% | 1,50 p.p. | 0,03 p.p. |
| ±5 p.p. (padrão) | 5,76%–9,89% | 11,21%–12,98% | 0,5130 | 47,9% | 12,6% | 0,66% | 3,80 p.p. | 0,06 p.p. |
| ±10 p.p. | 4,85%–11,80% | 10,56%–13,75% | 0,6473 | 43,9% | 11,4% | 10,66% | 7,00 p.p. | 0,15 p.p. |
| ±20 p.p. | 4,33%–13,89% | 10,05%–14,54% | 0,6483 | 39,2% | 9,5% | 26,64% | 10,13 p.p. | 0,24 p.p. |

- **Com e sem a escolha (A × B) em ±5 p.p. equivalentes:** a Dirichlet centrada (κ = 42,75,
  mesmo desvio-padrão de 5 p.p. por peso) dá volatilidade de 5,73% a 10,01% (P5–P95), **0% de
  pesos zerados**, maior desvio da média 0,13 p.p. (só ruído amostral), Sharpe máximo
  sorteado 0,5202 e 44,5% das variações acima da informada; o ruído aditivo dá 5,76% a 9,89%,
  0,66% zerados, 0,06 p.p., 0,5130 e 47,9%. Nessa amplitude a diferença é pequena; em ±10 p.p.
  é a diferença entre 0% e 10,66% de pesos zerados
  (`tests/test_estresse.py::test_dirichlet_centrada_na_carteira_oficial_e_a_alternativa_da_adr_0007`).
- **Carteira moderada, ±5 p.p., sem piso, no universo dos 6 ativos com peso:** 12,21% a.a.,
  6,30% de volatilidade, Sharpe 0,403; 47,2% das variações superam o Sharpe e 12,3% dominam;
  3,43% dos pesos zerados; o BTG ALPHA (5%) fica em média em 5,32%
  (`tests/test_estresse.py::test_carteira_moderada_sem_piso_no_universo_dos_seis_ativos_com_peso`).
- **O que a tela mostra por padrão (±5 p.p. com o piso de 10%):** volatilidade de 6,56% a
  8,82%, Sharpe máximo sorteado 0,4225, 43,6% com Sharpe maior e 12,5% que dominam, 0% de
  pesos zerados e 29,7% no piso
  (`tests/test_caso_oficial.py::test_estresse_da_carteira_oficial_com_o_piso_da_tela`).
- **Cerca de 12% das variações dominam a carteira de pesos iguais** (menos risco e mais retorno
  ao mesmo tempo), com e sem piso: há folga para melhorar a alocação sem trocar os ativos.

### Quando revisar
- Quando a amplitude padrão deixar mais de 10% dos pesos em zero (piso desligado) ou mais de
  50% no piso (piso ligado) nas carteiras reais do parceiro: o truncamento passa a dominar o
  sorteio e a Opção B (Dirichlet centrada) fica melhor. Mecanismo: `frac_pesos_zerados` e
  `frac_pesos_no_piso` em `ResumoEstresse`, no campo `estresse` do `POST /monte-carlo` e no
  aviso do rodapé da tela; `tests/test_estresse.py::test_pisos_acumulam_pesos_no_piso_em_vez_de_zerar`,
  `tests/test_caso_oficial.py::test_estresse_da_carteira_oficial_com_o_piso_da_tela` (29,7%)
  e `tests/test_api.py::test_monte_carlo_carteira_oficial` fixam os valores atuais. Com o
  piso ligado o gatilho de 10% zerados nunca dispara: a projeção substitui o truncamento.
- Quando a base ou a janela mudar: os números desta ADR deixam de valer. Mecanismo:
  `tests/test_caso_oficial.py::test_estresse_da_carteira_oficial` e
  `::test_truncamento_cresce_com_a_amplitude` quebram.
- "Quando o Otimizador entregar a fronteira sobre o mesmo universo": atendido pela ADR 0008
  (fronteira de Markowitz por cima da nuvem e distância até ela no rodapé).

## Confirmação
`montecarlo/estresse.py::estressar_carteira` e `::resumo_estresse` (`ResumoEstresse` com
`frac_pesos_zerados`, `frac_pesos_no_piso`, `desvio_medio_pesos`, `media_pesos`);
`montecarlo/api.py::monte_carlo` (`POST /monte-carlo`: `pesos`, `amplitude`, campo `estresse`);
`montecarlo/leitura.py::texto_estresse`; `montecarlo/__main__.py` (tabelas de amplitude da
evidência). Testes: `tests/test_estresse.py::test_ativo_com_peso_zero_fica_fora`,
`::test_mesma_semente_mesma_nuvem`, `::test_truncamento_desloca_a_media_do_peso_pequeno`,
`::test_dirichlet_centrada_na_carteira_oficial_e_a_alternativa_da_adr_0007`,
`::test_carteira_moderada_sem_piso_no_universo_dos_seis_ativos_com_peso`;
`tests/test_caso_oficial.py::test_estresse_da_carteira_oficial`, `::test_truncamento_cresce_com_a_amplitude`,
`::test_estresse_da_carteira_oficial_com_o_piso_da_tela`; `tests/test_api.py::test_monte_carlo_carteira_oficial`,
`::test_monte_carlo_carteira_com_zeros_so_sorteia_os_ativos_com_peso`. Evidência:
`docs/evidence/resultados_oficiais.md` (tabelas "Amplitude do estresse" e "Amplitude do
estresse sem piso"). Tela: amplitude em "Opções avançadas" (`PainelControle.tsx`); anel da
carteira informada e rodapé com n, amplitude, % com Sharpe maior, % que dominam e os avisos
de amplitude alta (`NuvemChart.tsx`).

## Prós e contras das opções
### Opção A: ruído aditivo truncado e renormalizado
- Bom, porque a amplitude é literalmente "±X p.p. em cada peso" e o gestor entende na hora.
- Ruim, porque acumula pesos em zero (ou no piso) e desloca a média dos pesos pequenos.
### Opção B: Dirichlet centrada
- Bom, porque a média é exatamente a carteira informada e nenhum peso vai a zero, sem
  projeção nem truncamento.
- Ruim, porque κ não é uma amplitude em p.p.: a tradução depende de cada peso e confunde.
### Opção C: dois modos na tela
- Bom, porque atende às duas perguntas (explorar o espaço e estressar a carteira).
- Ruim, porque são duas narrativas e o dobro de tela para manter; a exploração já está na
  evidência e nos testes.
### Opção D: nuvem do espaço inteiro com a carteira marcada
- Bom, porque mostra onde a carteira está no espaço todo, sem mudar o motor.
- Ruim, porque não responde "o que acontece se os meus pesos se moverem".

## Mais informações
[SPEC §4.3, §4.9 e §5.3](../../SPEC.md). [ADR 0002](0002-pesos-por-dirichlet-com-alpha-ajustavel.md)
(exploração de referência). [ADR 0004](0004-borda-eficiente-por-faixas-e-rotulo-da-melhor-sorteada.md)
(borda da nuvem e rótulo "não a ótima": a borda ficou secundária desde a ADR 0008, como
tracejado fino sob a fronteira). [ADR 0008](0008-fronteira-de-markowitz-na-tela-com-piso-por-ativo-selecionado.md)
(piso e projeção da nuvem). [Evidência](../evidence/resultados_oficiais.md).
