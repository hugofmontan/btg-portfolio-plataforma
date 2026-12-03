# ADR 0008: fronteira de Markowitz na tela com piso de 10% por ativo selecionado

- Status: aceito
- Data: 2026-11-18
- Decisores: Hugo Montan
- Consultados: SPEC §4.12 e §5.3; decisão de Hugo Montan em 18/11/2026 (regra de alocação: "sem restrição além de alocação mínima de 10% em todo ativo selecionado"); ADRs 0002 (SLSQP, Rodrigo Ferraz) e 0003 (50 retornos-alvo, Erik Taquemori Vieira) do Otimizador do grupo; ADRs 0004, 0007 e 0009 deste artefato
- Informados: Grupo 4
- Dados: base da ADR 0001 (janela completa de 30/01/2015 a 10/11/2026, 2.922 retornos, 8 séries simuláveis, r_f 9,67%); fronteira com 50 retornos-alvo; carteira oficial de pesos iguais (12,5%); subconjunto IBOV + S&P BRL + BTG ALPHA; carteira "moderada" (CDI 35%, IMA-B5 25%, IMA-B5+ 10%, IBOV 10%, S&P BRL 15%, BTG ALPHA 5%); nuvem de 10.000 variações, semente 42

## Contexto e problema
A nuvem de estresse (ADR 0007) mostra o que acontece com a carteira do gestor quando os
pesos se movem; a borda dela (ADR 0004) é só a borda dos sorteios. O gestor quer ver o melhor
possível com os ativos dele: a fronteira de Markowitz (para cada retorno-alvo, a carteira de
menor variância com Σw = 1 e w ≥ 0). Dois fatos mostraram que a fronteira "de livro" não
serve na tela: (1) com só ativos de risco (IBOV, S&P BRL, BTG ALPHA), a carteira de máximo
Sharpe sem restrição fica **100% no S&P BRL** (Sharpe 0,6124), e um gestor de FOF não aloca
assim; (2) uma fronteira restrita sobre uma nuvem sem a mesma restrição **corta a nuvem**
(com ±10 p.p., a nuvem sem piso chega a 2,00% de volatilidade contra 5,67% da variância
mínima com piso), e a curva perde o sentido de "melhor possível". A regra de alocação foi
definida por Hugo Montan (responsável pelo artefato) em 18/11/2026: nenhuma restrição além
de **alocação mínima de 10% em todo ativo que o gestor selecionou**; um ativo com 0% fica
fora. Para a regra funcionar na tela, nuvem e fronteira têm que obedecer ao mesmo conjunto
{wᵢ ≥ pisoᵢ, Σw = 1}.

## Critérios de decisão
- A fronteira na tela é a de Markowitz (otimização), não uma aproximação por sorteio.
- A regra de alocação vem do gestor: piso de 10% em cada ativo selecionado, sem limite
  máximo, nenhum número que não esteja no material ou na regra do parceiro.
- Nuvem e fronteira no **mesmo conjunto viável**: a fronteira domina a nuvem, sempre.
- A carteira informada é sempre viável: se o gestor informou 5% num ativo, o piso dele é 5%.
- Sem piso, o mesmo problema sobre o mesmo μ/Σ de 8 séries dá os mesmos números do
  `otimizar()` do Otimizador do grupo (os universos dos dois artefatos ainda diferem).
- Leitura numérica da distância até a fronteira (ganho de retorno no mesmo risco, redução
  de risco no mesmo retorno).

## Opções consideradas
- Opção A: SLSQP próprio com limites pisoᵢ ≤ wᵢ ≤ pisoᵢ + (1 − Σpiso), piso = mín(10%, peso
  informado) por ativo com peso, e a nuvem de estresse **projetada** no mesmo conjunto.
- Opção B: máximo de 40% por ativo na fronteira, nuvem sem limite.
- Opção C: máximo de 40% por ativo na fronteira **e** na nuvem.
- Opção D: fronteira sem restrição (`otimizar()` do Otimizador) e nuvem sem restrição.
- Opção E: bandas por classe por perfil do BTG (mínimo e máximo por classe, ADR 0009).

## Decisão
Escolhemos a Opção A, porque é a única que usa a regra do gestor (piso, sem limite máximo) e
ao mesmo tempo mantém a fronteira dominando a nuvem.

- **Piso por ativo selecionado:** `pisos_por_ativo(pesos, peso_minimo)` dá piso = mín(10%,
  peso informado) por ativo com peso > 0 e zero para os demais; `peso_minimo` é parâmetro do
  `POST /monte-carlo` (padrão 0,10) e campo de "Opções avançadas"; 0 desliga a regra.
- **Fronteira:** `fronteira_markowitz(mu, cov, rf, n_pontos=50, pisos=...)` resolve variância
  mínima, máximo Sharpe e um ponto por retorno-alvo com `bounds = (pisoᵢ, pisoᵢ + livre)`,
  `livre = 1 − Σpiso`: 51 chamadas do SLSQP; o 50º ponto (maior retorno viável) é analítico,
  "os pisos, mais todo o resto no ativo de maior μ". O universo é o da nuvem (ativos com
  peso > 0); a fronteira depende só dos ativos e dos pisos (`_fronteira_em_cache(ativos,
  pisos)`) e não é recalculada quando só a amplitude, n ou a semente mudam.
- **Nuvem no mesmo conjunto:** `estressar_carteira(..., pisos=...)` sorteia como na ADR 0007 e
  `projetar_nos_pisos()` leva cada variação para {wᵢ ≥ pisoᵢ, Σw = 1}; nenhuma fica com menos
  risco que a variância mínima nem com Sharpe maior que o máximo Sharpe da fronteira.
- **Na tela:** fronteira em linha sólida com o piso na legenda, variância mínima (▲) e máximo
  Sharpe (★) clicáveis; a borda (ADR 0004) vira tracejado fino; o rodapé diz a distância.

## Consequências
- Bom, porque a regra é do produto e é visível: nenhuma carteira da fronteira concentra, e
  todo ativo que o gestor escolheu continua na carteira ótima.
- Bom, porque a fronteira domina a nuvem: a curva é "o melhor possível" dentro das mesmas
  regras que a nuvem obedece; sem piso (`peso_minimo = 0`) ela bate com o Otimizador.
- Ruim, porque com 8 ativos a 10% sobram só 20% para otimizar: a fronteira fica curta (5,67% a
  8,87% de volatilidade) e o máximo Sharpe cai de 0,6647 para 0,4603. É o preço de ter 10%
  obrigatórios em bolsa e em dólar.
- Ruim, porque a projeção acumula variações nos pisos: 29,7% dos pesos ficam exatamente em
  10% com ±5 p.p. O truncamento em zero da ADR 0007 deixa de acontecer com a regra ligada.
- Ruim, porque o SLSQP próprio e o do Otimizador são dois códigos para o mesmo problema; o
  teste de equivalência é o que impede divergência. O tempo da fronteira depende da carga da
  máquina (`docs/evidence/fronteira_adr0008.py` mede três vezes); as 51 chamadas, não.

### Impacto numérico
Janela completa, 8 séries simuláveis, carteira de pesos iguais (12,5%), piso de 10%:

| | Sem piso (= Otimizador) | Piso de 10% por ativo selecionado |
|---|---|---|
| Variância mínima | 0,25% de vol., 9,68% a.a.: CDI 99,4% | 5,67% de vol., 11,32% a.a.: BRL 24%, CDI 16%, 10% nos outros seis |
| Máximo Sharpe | **0,6647**, 4,74% de vol., 12,83% a.a.: IMA-B5 66,3%, S&P BRL 25,2%, BRL 8,5% | **0,4603**, 8,87% de vol., 13,76% a.a.: S&P BRL 30%, 10% nos outros sete |
| Alcance da fronteira | vol. 0,25%–17,50%, retorno até 20,39% | vol. 5,67%–8,87%, retorno até 13,76% |
| Pesos iguais × fronteira | +2,54 p.p. no mesmo risco (14,63%); −3,99 p.p. no mesmo retorno (3,65%) | **+0,88 p.p.** no mesmo risco (12,97%); **−1,15 p.p.** no mesmo retorno (6,48%) |

- **Nuvem com a regra (±5 p.p.):** volatilidade de 6,56% a 8,82% e retorno de 11,67% a
  12,61% (P5–P95); Sharpe máximo sorteado 0,4225 (contra 0,5130 sem piso); 43,6% das
  variações com Sharpe maior que a informada e 12,5% que a dominam; nenhum peso abaixo de
  10%. Com ±20 p.p. o Sharpe máximo sorteado chega a 0,4603, o próprio máximo da fronteira:
  a projeção acumula sorteios no vértice "30% S&P BRL".
- **O problema que motivou a regra (IBOV, S&P BRL, BTG ALPHA):** sem piso, máximo Sharpe 0,6124
  com **100% S&P BRL**; com piso de 10%, **0,5605 com S&P BRL 80%, IBOV 10%, BTG ALPHA 10%**.
- **Carteira com um peso abaixo do piso** (moderada): pisos de 10% em cinco ativos e **5% no
  BTG ALPHA**; a carteira continua dentro do alcance da fronteira.
- **Fronteira × nuvem sem a mesma regra:** a nuvem sem piso desce a 3,61% de volatilidade com
  ±5 p.p. e a 2,00% com ±10 p.p., abaixo dos 5,67% da variância mínima com piso: é a
  fronteira "cortando a nuvem".
- **Conferência com o Otimizador (sem piso):** Sharpe máximo 0,6647 nos dois; variância mínima
  0,250% nos dois; maior diferença de retorno entre as curvas abaixo de 5 × 10⁻⁴ (tolerância
  do teste; 1,9 × 10⁻⁵ na rodada de `docs/evidence/fronteira_adr0008.py`).

### Quando revisar
- Quando os pisos somarem 1: a fronteira degenera. Com 8 séries a 10% sobram 20%; se a base
  ganhar séries simuláveis e o gestor selecionar 10 a 10%, `livre = 0` e a fronteira vira um
  ponto só. Mecanismo: o ramo `livre <= TOLERANCIA` de `fronteira_markowitz()` e
  `test_pisos_que_somam_um_dao_um_ponto_so`; acima de 1, `entrada_invalida` (`test_pisos_invalidos`).
- Quando o material do parceiro trouxer mínimo e máximo por classe (o de nov/2026 só traz a
  alocação estratégica, p. 18): o piso único vira bandas por classe (Opção E). Mecanismo: um
  máximo por classe é uma restrição linear a mais no SLSQP, e `projetar_nos_pisos()` precisa de
  uma projeção com limite máximo que mantenha `test_fronteira_domina_a_nuvem_no_mesmo_conjunto`.
- Quando o Otimizador do grupo passar a aceitar limites por ativo: voltar a reaproveitar
  `otimizar()` e apagar o SLSQP daqui. Mecanismo: `test_sem_piso_bate_com_o_otimizador_do_grupo`
  já compara as duas implementações.

## Confirmação
`montecarlo/fronteira.py::fronteira_markowitz` (`pisos`, `PESO_MINIMO_PADRAO = 0.10`) e
`::comparar_com_fronteira`; `montecarlo/perfis.py::pisos_por_ativo`;
`montecarlo/estresse.py::projetar_nos_pisos` e o parâmetro `pisos` de `estressar_carteira` e
`resumo_estresse`; `montecarlo/api.py::_fronteira_em_cache` e os campos `fronteira` (com
`pisos`), `variancia_minima`, `maximo_sharpe`, `comparacao_fronteira` e `janela` do
`POST /monte-carlo` (parâmetro `peso_minimo`). Testes: `tests/test_fronteira.py::test_sem_piso_bate_com_o_otimizador_do_grupo`,
`::test_piso_mantem_todos_os_ativos_selecionados`, `::test_fronteira_domina_a_nuvem_no_mesmo_conjunto`,
`::test_quanto_a_nuvem_sem_piso_desce_abaixo_da_variancia_minima_com_piso`, `::test_so_ativos_de_risco_nao_vira_cem_por_cento_num_ativo`,
`::test_comparacao_da_carteira_de_pesos_iguais`, `::test_fronteira_resolve_51_problemas_e_o_ultimo_ponto_e_analitico`;
`tests/test_estresse.py::test_pisos_levam_a_nuvem_para_o_conjunto_da_fronteira`;
`tests/test_caso_oficial.py::test_estresse_da_carteira_oficial_com_o_piso_da_tela` (29,7%);
`tests/test_api.py::test_monte_carlo_carteira_oficial`, `::test_monte_carlo_sem_piso_na_fronteira`
e `::test_piso_respeita_o_peso_informado_quando_menor`. Evidência: `docs/evidence/resultados_oficiais.md`
(seção "Fronteira de Markowitz (ADR 0008)") e `docs/evidence/fronteira_adr0008.py`. Tela: fronteira,
▲, ★ e rodapé em `NuvemChart.tsx`; campo "Peso mínimo por ativo selecionado" em `PainelControle.tsx`.

## Prós e contras das opções
### Opção A: piso por ativo selecionado, nuvem projetada no mesmo conjunto
- Bom, porque é a regra do gestor, a fronteira domina a nuvem e a carteira informada é
  sempre viável.
- Ruim, porque a fronteira fica curta com muitos ativos e a nuvem se acumula nos pisos.
### Opção B: máximo de 40% por ativo só na fronteira
- Bom, porque impede a concentração com uma linha de código e deixa a nuvem livre para
  mostrar tudo o que o sorteio produz.
- Ruim, porque 40% é um número sem base no material do parceiro e a fronteira corta a nuvem.
### Opção C: máximo de 40% por ativo na fronteira e na nuvem
- Bom, porque resolve o corte e ainda impede a concentração.
- Ruim, porque mantém um número que não veio do parceiro.
### Opção D: sem restrição
- Bom, porque integra os dois artefatos sem código novo: é a fronteira de livro e a do
  Otimizador.
- Ruim, porque concentra tudo num ativo quando a carteira só tem ativos de risco.
### Opção E: bandas por classe por perfil do BTG
- Bom, porque é o desenho final do produto: a alocação por classe do material (ADR 0009).
- Ruim, porque o material de nov/2026 não traz mínimo e máximo por classe, e o responsável
  pediu "sem restrição por enquanto" além do piso.

## Mais informações
[SPEC §4.12, §4.9, §5.3 e §9](../../SPEC.md). [ADR 0007](0007-nuvem-a-partir-da-carteira-informada-com-ruido-aditivo-nos-pesos.md)
(nuvem de estresse), [ADR 0004](0004-borda-eficiente-por-faixas-e-rotulo-da-melhor-sorteada.md)
(borda da nuvem, secundária desde esta ADR), [ADR 0009](0009-classes-e-perfis-do-btg-portfolio-solutions-nas-series-da-base.md).
Otimizador do grupo: [ADR 0002 (SLSQP, Rodrigo Ferraz)](../../../Otimizador%20de%20Carteira%20com%20Fronteira%20Eficiente/docs/adr/0002-slsqp-minimizando-a-volatilidade-com-sharpe-sobre-o-cdi.md)
e [ADR 0003 (50 alvos, Erik Taquemori Vieira)](../../../Otimizador%20de%20Carteira%20com%20Fronteira%20Eficiente/docs/adr/0003-fronteira-com-50-alvos-e-nuvem-provisoria.md);
ele usa 7 classes (com IHFA e IRF-M; sem CDI, IMA-B e BRL) até 30/10/2026, por isso a conferência
é sobre o mesmo μ/Σ de 8 séries. [Evidência](../evidence/resultados_oficiais.md) e [script](../evidence/fronteira_adr0008.py).

**Histórico.** Três versões em 18/11/2026: (1) fronteira sem restrição reaproveitando o
`otimizar()` do Otimizador, que deu 100% S&P BRL com só ativos de risco; (2) teto de 40% por
ativo, escolhido sem base no material do parceiro, que impediu a concentração mas deixou a
fronteira cortando a nuvem sem teto; (3) a regra do responsável, piso de 10% por ativo
selecionado e nuvem projetada no mesmo conjunto, que é esta ADR.
