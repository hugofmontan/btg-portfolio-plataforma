# ADR 0004: borda da nuvem por faixas e melhor sorteada rotulada "não a ótima"

- Status: aceito (borda secundária desde a ADR 0008)
- Data: 2026-11-18
- Decisores: Hugo Montan
- Consultados: SPEC §4.5 e §9; ADRs 0002, 0003, 0007 e 0008; ADR 0003 do Otimizador (Erik Taquemori Vieira: fronteira com 50 pontos); pergunta do parceiro ("se 10.000 tentativas não bastam para achar a melhor carteira, o que basta?")
- Informados: Grupo 4
- Dados: base da ADR 0001 (8 séries, 2.922 retornos, r_f 9,67%); nuvem de referência (10.000 carteiras, α = 1, semente 42) e nuvem da tela (estresse da carteira de pesos iguais, ±5 p.p., piso de 10%, semente 42); fronteira de Markowitz com piso (ADR 0008); ótimo sem piso (0,6647) como referência; tempo da borda por `docs/evidence/tempos_adr0003.py`

## Contexto e problema
A pergunta que o parceiro faz é "se 10.000 tentativas não bastam para achar a melhor
carteira, o que basta?". A resposta é a otimização: a fronteira de Markowitz (ADR 0008). Para
a nuvem fazer sentido ao lado da fronteira, a tela precisa marcar até onde o sorteio chegou
(o contorno superior esquerdo da nuvem) e deixar claro que a melhor carteira sorteada é só a
melhor entre as sorteadas. Sem o contorno, o gestor não vê a distância entre o que o sorteio
achou e o que a otimização achou; sem o rótulo, ele leva a melhor sorteada como "a carteira".

## Critérios de decisão
- O contorno é feito de carteiras sorteadas de verdade (descrição da nuvem): a distância até
  a fronteira é a distância que o sorteio deixa.
- Nenhum ponto da nuvem fica acima do contorno na mesma faixa de risco.
- Com a fronteira presente, o contorno não compete com ela: traço fino, secundário.
- O gestor nunca lê a melhor sorteada como a carteira ótima.
- Barato (da ordem de 1 ms) e o mesmo na figura da evidência e na tela.

## Opções consideradas
- Opção A: dividir a volatilidade da nuvem em 40 faixas de mesma largura, pegar a carteira
  de maior retorno em cada faixa e manter só o trecho em que o retorno cresce com o risco.
  Melhor sorteada = maior Sharpe, com rótulo fixo "não a ótima".
- Opção B: casco convexo superior da nuvem.
- Opção C: marcar só os k melhores pontos por Sharpe, sem traço.
- Opção D: desenhar a fronteira sobre a nuvem, sem borda.

## Decisão
Escolhemos a Opção A, e a Opção D virou a ADR 0008: a fronteira de Markowitz (SLSQP, piso de
10% por ativo selecionado) é a resposta e é desenhada por cima da nuvem; a borda continua
como descrição do que o sorteio alcançou, em tracejado fino, e a melhor sorteada continua
rotulada "não a ótima".
- `borda_eficiente(nuvem, faixas=40)` devolve volatilidade, retorno, índice e `faixa` de cada
  ponto; cada ponto é uma carteira sorteada.
- `segmentos_da_borda()` interrompe a linha onde há mais de duas faixas vazias entre pontos
  vizinhos: com o ruído truncado (ADR 0007) uma variação pode cair isolada, e ligá-la ao
  resto por uma reta desenharia uma "borda" sobre uma região sem carteiras.
- `melhor_sorteada()` é a de maior Sharpe. O rótulo é fixo no código: "Melhor variação
  sorteada (Sharpe x), não a ótima", na figura (`figura.py`) e no losango da tela.
- Na tela, a borda é "Borda da nuvem" (tracejado fino) e a fronteira é a linha sólida com a
  variância mínima e o máximo Sharpe clicáveis. O destaque dos 5% de maior Sharpe
  (`limiar_destaque`) e o texto de leitura ficam só na API.

## Consequências
- Bom, porque o gestor vê os dois contornos: a borda (sorteio) e a fronteira (otimização), e
  a distância entre eles é a que 10.000 sorteios deixam.
- Bom, porque a borda leva da ordem de 1 ms (1 a 4 ms medidos) e a mesma função serve à
  nuvem de estresse e à de referência.
- Ruim, porque a borda é serrilhada e depende da resolução: com 20 faixas sobre a nuvem de
  referência a melhor sorteada (0,6199) fica fora da borda, cujo maior Sharpe é 0,6037.
- Ruim, porque a borda não chega ao canto de menor risco: a nuvem de referência começa em
  1,48% de volatilidade, e a volatilidade mínima verdadeira sem piso é 0,25%.
- Ruim, porque na nuvem da tela (estresse com piso) a borda é curta (5,89% a 8,50% de
  volatilidade) e fica abaixo da fronteira em todo o alcance: até 0,35 p.p. de retorno a
  menos no mesmo risco.

### Impacto numérico
**Com e sem a fronteira sobre a borda** (nuvem da tela: estresse da carteira de pesos
iguais, ±5 p.p., piso de 10%, 40 faixas; `tests/test_caso_oficial.py::test_borda_da_nuvem_da_tela_fica_abaixo_da_fronteira`):
a borda tem 22 pontos e o maior Sharpe nela é 0,4225 (a melhor sorteada). A fronteira de
Markowitz no mesmo conjunto viável tem máximo Sharpe 0,4603 e fica acima da borda nos 22
pontos: de 0 a 0,35 p.p. de retorno no mesmo risco (média 0,10 p.p.). A carteira informada
fica a +0,88 p.p. da fronteira no mesmo risco (evidência). Lendo a borda como se fosse a
fronteira, o gestor pararia em 0,4225 e deixaria 0,038 de Sharpe na mesa.

**Resolução da borda** (nuvem de referência, α = 1;
`tests/test_caso_oficial.py::test_borda_da_exploracao_por_faixas`):

| Faixas | Pontos na borda | Volatilidade da borda | Sharpe máximo na borda | Melhor sorteada (0,6199) na borda? |
|---|---:|---|---:|---|
| 20 | 15 | 2,06% a 15,11% | 0,6037 | não |
| 40 (padrão) | 26 | 1,48% a 15,11% | 0,6199 | sim |
| 80 | 36 | 1,48% a 15,11% | 0,6199 | sim |

- A melhor sorteada da referência tem 13,06% a.a. com 5,46% de volatilidade (IMA-B5 53%,
  S&P BRL 27%, BRL 9%, CDI 6%); o ótimo sem piso (0,6647) é IMA-B5 66%, S&P BRL 25%, BRL 9%.
  Parecida na composição e 0,045 abaixo no Sharpe: é o que o rótulo evita que o gestor leve
  como "a carteira".
- O FIA (BTG ALPHA) fica abaixo da borda: 83,4% das carteiras sorteadas têm Sharpe maior.

### Quando revisar
- Se um ponto da borda ficar acima da fronteira no mesmo conjunto viável:
  `tests/test_fronteira.py::test_fronteira_domina_a_nuvem_no_mesmo_conjunto` e
  `tests/test_caso_oficial.py::test_borda_da_nuvem_da_tela_fica_abaixo_da_fronteira` quebram.
  Significa que nuvem e fronteira deixaram de viver no mesmo conjunto (ADR 0008).
- Se a resolução de 40 faixas deixar a melhor sorteada fora da borda ou mudar o número de
  pontos (outra nuvem padrão, outro n): `tests/test_caso_oficial.py::test_borda_da_exploracao_por_faixas`
  (15, 26 e 36 pontos; 0,6037 e 0,6199) e `tests/test_regiao.py::test_mais_faixas_mais_pontos`
  (monotonia) quebram.
- Se a borda atravessar faixas vazias (variação isolada ligada por reta):
  `tests/test_regiao.py::test_segmentos_quebram_onde_ha_faixas_vazias`.

## Confirmação
`montecarlo/regiao.py::borda_eficiente` (coluna `faixa`), `::segmentos_da_borda`,
`::melhor_sorteada`, `::limiar_destaque`; `montecarlo/figura.py::figura_nuvem` (borda em
tracejado fino quando há fronteira; rótulo "Melhor variação sorteada (Sharpe x), não a
ótima"); `montecarlo/api.py` (campos `borda`, `melhor_sorteada` e `limiar_destaque` do
`POST /monte-carlo`). Tela: `frontend/src/components/NuvemChart.tsx` (`NOME_BORDA = "Borda da nuvem"`;
losango da melhor variação). Testes em `tests/test_regiao.py`
(`::test_borda_crescente_e_pertence_a_nuvem`, `::test_nenhum_ponto_acima_da_borda_na_mesma_faixa`,
`::test_segmentos_quebram_onde_ha_faixas_vazias`, `::test_mais_faixas_mais_pontos`,
`::test_melhor_sorteada_e_o_maior_sharpe`, `::test_limiar_destaque_separa_cinco_por_cento`) e em
`tests/test_caso_oficial.py` (`::test_borda_da_exploracao_por_faixas`,
`::test_borda_da_nuvem_da_tela_fica_abaixo_da_fronteira`). Evidência: `docs/figures/nuvem.png`,
`docs/evidence/resultados_oficiais.md` ("Borda eficiente: 22 pontos") e o tempo em
`docs/evidence/tempos_adr0003.py`.

## Prós e contras das opções
### Opção A: borda por faixas
- Bom, porque é simples, rápida e feita só de carteiras reais da nuvem: a distância até a
  fronteira é a distância do sorteio.
- Ruim, porque é serrilhada e depende do número de faixas.
### Opção B: casco convexo superior
- Bom, porque dá uma curva lisa, definida matematicamente, sem parâmetro de resolução.
- Ruim, porque a fronteira de Markowitz é côncava no plano σ × μ e o casco convexo "pula"
  trechos reais da nuvem; e exige `scipy.spatial`.
### Opção C: só os k melhores por Sharpe
- Bom, porque é o que o gestor olha primeiro, e `limiar_destaque` já calcula os 5% melhores
  (na API).
- Ruim, porque não desenha a região: a fronteira passa por carteiras de Sharpe baixo também
  (as de menor risco).
### Opção D: fronteira sobre a nuvem, sem borda
- Bom, porque mostra a resposta verdadeira; é o que a ADR 0008 fez, com SLSQP próprio e
  piso, porque o universo do Otimizador é outro (7 classes).
- Ruim, porque sem a borda o gestor não vê até onde o sorteio chegou nem a distância que
  separa o sorteio da otimização.

## Mais informações
[SPEC §4.5 e §9](../../SPEC.md). [ADR 0008](0008-fronteira-de-markowitz-na-tela-com-piso-por-ativo-selecionado.md)
(fronteira; a Opção D desta ADR). [ADR 0007](0007-nuvem-a-partir-da-carteira-informada-com-ruido-aditivo-nos-pesos.md)
(nuvem de estresse). [ADR 0002](0002-pesos-por-dirichlet-com-alpha-ajustavel.md) e
[ADR 0003](0003-dez-mil-carteiras-vetorizadas-com-einsum.md) (nuvem de referência e n).
[ADR 0003 do Otimizador](<../../../Otimizador de Carteira com Fronteira Eficiente/docs/adr/0003-fronteira-com-50-alvos-e-nuvem-provisoria.md>)
(Erik Taquemori Vieira: fronteira com 50 pontos). [Leitura da nuvem](../leitura_nuvem.md).
[Evidência](../evidence/resultados_oficiais.md).

**Histórico.** A primeira versão desta ADR dizia que o motor não otimiza e que a fronteira
era só do Otimizador; a borda era o traço principal (contínuo, rotulado "aproximada") e a
Opção D ficava para depois. Com a ADR 0008 a fronteira entrou na tela e a borda virou o
tracejado fino "Borda da nuvem".
