# ADR 0002: pesos por Dirichlet com α = 1 como exploração de referência do espaço inteiro

- Status: aceito (exploração de referência; na tela, substituída pela ADR 0007)
- Data: 2026-11-18
- Decisores: Hugo Montan
- Consultados: SPEC §4.3 e §5.3; ADR 0003 do Otimizador (Erik Taquemori Vieira: nuvem provisória "uniforme ÷ soma"); documentação de `numpy.random.Generator.dirichlet`; decisão de Hugo Montan (responsável pelo artefato) em 18/11/2026 (a tela estressa a carteira informada, ADR 0007)
- Informados: Grupo 4
- Dados: base da ADR 0001 (8 séries simuláveis, janela completa com 2.922 retornos, r_f 9,67%); 10.000 carteiras, semente 42; ótimo sem piso pelo SLSQP (`tests/test_caso_oficial.py::_otimo_slsqp`, oráculo dos testes); números em `docs/evidence/resultados_oficiais.md` ("Exploração do espaço inteiro")

## Contexto e problema
Para o argumento "a melhor carteira sorteada não é a ótima" o motor precisa de uma nuvem
sobre **todas** as alocações possíveis das 8 séries, e há mais de um jeito de sortear "pesos
aleatórios que somam 1". Cada um desenha uma nuvem diferente: se o sorteio favorecer
carteiras parecidas com pesos iguais, a nuvem esconde as carteiras concentradas e o gestor
conclui que o espaço é menor do que é, e que a melhor sorteada está mais perto do ótimo do
que está.

A nuvem provisória do Otimizador sorteia um número entre 0 e 1 por ativo e divide pela
soma. Isso dá pesos ≥ 0 somando 1, mas não é uniforme sobre as alocações: concentra perto
dos pesos iguais.

A tela não mostra esta nuvem. O gestor parte da carteira que já tem e estressa os pesos
dela (ADR 0007), com o piso da ADR 0008. Esta exploração fica no pacote
(`simular_carteiras`), na evidência e nos testes, como referência do espaço inteiro.

## Critérios de decisão
- Nenhuma alocação favorecida: toda combinação de pesos com a mesma chance.
- A nuvem alcança as carteiras concentradas, para o argumento valer também nas bordas.
- Pesos ≥ 0 somando 1 em toda carteira.
- Mesma semente, mesma nuvem: o número discutido numa reunião é o mesmo depois.
- Mesmo formato de saída da nuvem de estresse (`retorno`, `volatilidade`, `sharpe` e um
  peso por ativo), para a borda, a figura e os testes servirem às duas.

## Opções consideradas
- Opção A: Dirichlet(α, …, α) com α = 1 (uniforme no simplex) por padrão; α < 1 disponível
  no pacote para olhar as bordas na evidência.
- Opção B: uniforme ÷ soma, como a nuvem provisória do Otimizador.
- Opção C: Dirichlet com α < 1 fixo (0,3, por exemplo), para a nuvem sempre chegar aos cantos.

## Decisão
Escolhemos a Opção A.
- **α = 1** é a distribuição uniforme sobre o simplex: o único padrão em que "pesos
  aleatórios" não carrega preferência escondida.
- **α < 1** é parâmetro de `simular_carteiras()`; `python -m montecarlo` percorre α = 1, 0,3
  e 0,1 para a tabela da evidência. Serve para mostrar que nem com carteiras concentradas o
  sorteio chega ao ótimo. Não existe na API nem na tela.
- Com a mesma semente e o mesmo número de ativos, a Dirichlet sorteia os mesmos pesos para
  qualquer μ e Σ: a diferença entre duas nuvens com a mesma semente é só do mercado.
- **Na tela** a nuvem é a de estresse (ADR 0007): parte da carteira informada, com ruído
  aditivo nos pesos e projeção no piso (ADR 0008). A Dirichlet é só a referência.

## Consequências
- Bom, porque a nuvem com α = 1 é honesta: nenhuma região do espaço é super-representada,
  e o Sharpe máximo sorteado (0,6199) mede o que o sorteio alcança, sem viés do gerador.
- Bom, porque a evidência mostra, com α = 0,3 e 0,1, a melhor sorteada se aproximando do
  ótimo (0,6647) sem alcançá-lo.
- Ruim, porque com α = 1 e 8 ativos a nuvem fica longe dos cantos (o maior peso de uma
  carteira é em média 0,34): a volatilidade mínima sorteada é 1,481%, contra 0,25% do ótimo
  de variância mínima.
- Ruim, porque α < 1 produz muitas carteiras quase 100% num ativo só, que o gestor nunca
  recomendaria; por isso não é o padrão.
- Ruim, porque o pacote tem dois sorteios (exploração e estresse). O cálculo das métricas
  (`metricas_carteiras`) e o formato de saída são os mesmos.

### Impacto numérico
Dados da ADR 0001, 10.000 carteiras, semente 42. Ótimo sem piso (SLSQP): Sharpe 0,6647,
volatilidade mínima 0,25%. Tabela de `docs/evidence/resultados_oficiais.md`:

| Sorteio | Vol. mínima | Vol. máxima | Vol. média | Sharpe máximo | Maior peso (média) |
|---|---:|---:|---:|---:|---:|
| B: uniforme ÷ soma | 3,102% | 16,74% | 7,90% | 0,6171 | 0,23 |
| A: Dirichlet α = 1 (padrão) | 1,481% | 19,29% | 8,34% | 0,6199 | 0,34 |
| A: Dirichlet α = 0,3 | 0,282% | 23,30% | 9,41% | 0,6511 | 0,51 |
| A: Dirichlet α = 0,1 | 0,250% | 23,45% | 10,78% | 0,6601 | 0,71 |

- **Com e sem a escolha (A × B):** "uniforme ÷ soma" não passa de 16,74% de volatilidade,
  mesmo com o IBOV isolado a 23,45%: a nuvem dela nunca chega perto de "100% num ativo". A
  Dirichlet α = 1 chega a 19,29% e começa em 1,481% (contra 3,102%), e o Sharpe máximo
  sorteado vai de 0,6171 para 0,6199.
- O Sharpe máximo sobe com a concentração (0,6171 → 0,6199 → 0,6511 → 0,6601) e nenhum
  chega ao ótimo (0,6647); com α = 0,1 a nuvem alcança a volatilidade mínima do ótimo
  (0,25%), e só.
- Para comparação, a nuvem da tela (estresse da carteira de pesos iguais, ±5 p.p., piso de
  10%) tem Sharpe máximo sorteado de 0,4225: é local à carteira informada e chega menos
  longe (evidência, "Carteira oficial").

### Quando revisar
- Restrições de alocação por ativo (gatilho da primeira versão desta ADR): atendido pela
  ADR 0008 (piso de 10% por ativo selecionado) sobre a nuvem da tela, que é a de estresse
  (ADR 0007). A Dirichlet continua sem restrição, como referência do espaço inteiro.
- Quando a Dirichlet deixar de cobrir o espaço melhor que "uniforme ÷ soma" (outro gerador,
  outra semente padrão, outra base):
  `tests/test_caso_oficial.py::test_uniforme_dividido_pela_soma_fica_mais_longe` quebra (exige
  0,6171 abaixo do Sharpe máximo da Dirichlet), e `::test_nuvem_nao_alcanca_o_otimo` quebra
  se alguma nuvem (α = 1, 0,3 ou 0,1) passar do ótimo ou da variância mínima dele.
- Quando a melhor sorteada da exploração mudar (semente, n ou base):
  `::test_sharpe_maximo_da_exploracao` (0,6199; 1,481%; 19,29%) e
  `tests/test_evidencia.py::test_evidencia_versionada_bate` quebram; a tabela acima e a SPEC
  §5.3 são recalculadas por `python -m montecarlo`.

## Confirmação
`montecarlo/motor.py::simular_carteiras` (`rng.dirichlet(np.full(k, a), size=total)`, padrão
`alpha=1.0`); `montecarlo/__main__.py` (tabela de sorteios e convergência da evidência).
Testes em `tests/test_motor.py` (`::test_pesos_nao_negativos_e_somam_1`,
`::test_mesma_semente_mesma_nuvem`, `::test_pesos_iguais_para_qualquer_mu_e_cov_com_a_mesma_semente`,
`::test_alpha_menor_concentra`) e em `tests/test_caso_oficial.py`
(`::test_sharpe_maximo_da_exploracao`, `::test_nuvem_nao_alcanca_o_otimo`,
`::test_uniforme_dividido_pela_soma_fica_mais_longe`). Evidência:
`docs/evidence/resultados_oficiais.md` ("Exploração do espaço inteiro") e `docs/figures/nuvem.png`.

## Prós e contras das opções
### Opção A: Dirichlet com α = 1 por padrão
- Bom, porque é uniforme de verdade e, com α < 1 na evidência, mostra as bordas quando o
  argumento precisa delas.
- Ruim, porque exige explicar o que é a Dirichlet, e com α = 1 não chega aos cantos.
### Opção B: uniforme ÷ soma
- Bom, porque é o mais simples de explicar ("sorteia e normaliza") e é o que o Otimizador já
  usa: as duas nuvens do grupo seriam iguais.
- Ruim, porque concentra as carteiras perto dos pesos iguais (volatilidade de 3,102% a
  16,74%) e subestima o espaço.
### Opção C: Dirichlet com α < 1 fixo
- Bom, porque a nuvem sempre cobre o espaço inteiro, até os cantos (α = 0,1 chega a 0,25% de
  volatilidade).
- Ruim, porque enche a nuvem de carteiras 100% num ativo (maior peso médio 0,71), que ninguém
  recomendaria, e o Sharpe máximo sorteado vira um artefato do α escolhido.

## Mais informações
[SPEC §4.3 e §5.3](../../SPEC.md). [ADR 0007](0007-nuvem-a-partir-da-carteira-informada-com-ruido-aditivo-nos-pesos.md)
(nuvem da tela). [ADR 0008](0008-fronteira-de-markowitz-na-tela-com-piso-por-ativo-selecionado.md)
(piso). [ADR 0003](0003-dez-mil-carteiras-vetorizadas-com-einsum.md) (n e vetorização) e
[ADR 0004](0004-borda-eficiente-por-faixas-e-rotulo-da-melhor-sorteada.md) (borda e melhor
sorteada). [ADR 0003 do Otimizador](<../../../Otimizador de Carteira com Fronteira Eficiente/docs/adr/0003-fronteira-com-50-alvos-e-nuvem-provisoria.md>)
(Erik Taquemori Vieira: nuvem provisória). [Evidência](../evidence/resultados_oficiais.md).
Documentação do `numpy.random.Generator.dirichlet`.

**Histórico.** A primeira versão desta ADR previa α ajustável na tela (atalhos 1 · 0,3 · 0,1)
e um gatilho "quando o gestor pedir peso máximo ou mínimo por classe". Com a ADR 0007 a tela
passou a estressar a carteira informada, com a ADR 0008 o piso por ativo entrou nessa nuvem,
e α ficou só no pacote e na evidência.
