# ADR 0001: base do BTG com 8 séries simuláveis, CDI como r_f e janela derivada dos dados

- Status: aceito; revisado em 26/11/2026 (universo passa a ser as 12 séries da base nova: ver a seção "Revisão 26/11/2026" no fim)
- Data: 2026-11-18
- Decisores: Hugo Montan
- Consultados: SPEC §4.1, §4.13 e §9; `Base Dados Inteli.xlsx` (aba Valores), do parceiro; material do BTG Portfolio Solutions (Multiclasses nov/2026), p. 18; ADR 0001 do Otimizador (Rodrigo Ferraz); ADR 0011 do Coletor da Sprint 1 (calendário da B3); ADRs 0001 a 0003 do Módulo da Sprint 2; Escopo do projeto (06/11/2026); decisão de Hugo Montan (responsável pelo artefato) em 18/11/2026
- Informados: Grupo 4
- Dados: `Base Dados Inteli.xlsx`, aba Valores, 10 séries diárias de 16/09/2003 a 13/11/2026; janela completa derivada: 30/01/2015 a 10/11/2026, 2.922 retornos (02/02/2015 a 10/11/2026) só em pregões da B3; r_f = CDI médio da janela, 9,67% a.a.; nuvem de referência com 10.000 carteiras, Dirichlet α = 1, semente 42 (ADR 0002), recalculada para cada universo por `docs/evidence/universos_adr0001.py`

## Contexto e problema
O cliente de wealth do BTG aplica num fundo de fundos (FOF) da casa, e o gestor aloca o FOF
entre classes de ativo. A base do parceiro traz dez séries diárias: classes (CDI, IRF-M,
IMA-B5, IMA-B, IMA-B5+, IBOV, S&P BRL, BRL), um índice de fundos multimercado (IHFA) e a cota
de um fundo de ações de gestão ativa da casa (BTG ALPHA, um FIA). O motor precisa decidir
quais séries o gestor pode alocar no sorteio e na fronteira, qual é a taxa livre de risco do
Sharpe e em que período os dados valem, de um jeito que sobreviva à próxima planilha do
parceiro. Nas Sprints 1 e 2 o grupo trabalhou com 5 ações da B3; o Escopo de 06/11/2026
migrou o projeto para classes. O Otimizador da mesma sprint usa 7 classes (com IHFA e IRF-M,
sem CDI, IMA-B e BRL) e uma janela digitada (30/01/2015 a 30/10/2026).

## Critérios de decisão
- O universo do sorteio é o que o gestor de fato aloca no FOF: classes da base, sem fundo de
  terceiros e sem classe com 0% estratégico.
- O FIA da casa aparece dentro do espaço de possibilidades das classes, para o gestor
  compará-lo com as combinações.
- r_f sai dos dados do parceiro (CDI), sem fonte externa.
- Janela com preço para todas as séries, sem série ausente no começo nem preço repetido no
  fim, recalculada sozinha quando a base mudar.
- Só pregões da B3 (252 por ano), como nas sprints anteriores: feriado não vira dia de
  retorno zero.
- Nuvem no formato combinado com o Otimizador (`retorno`, `volatilidade`, `sharpe` e um peso
  por ativo).

## Opções consideradas
- Opção A: 8 séries simuláveis (CDI, IMA-B5, IMA-B, IMA-B5+, IBOV, S&P BRL, BTG ALPHA, BRL);
  IHFA e IRF-M só como referência na performance; CDI como classe Pós-fixado e r_f; BTG ALPHA
  (FIA) sorteável; janela derivada por `janela_completa()`.
- Opção B: as 7 classes do Otimizador (IRF-M, IMA-B5, IMA-B5+, IHFA, IBOV, S&P BRL,
  BTG ALPHA) e a janela digitada dele.
- Opção C: as 10 séries da base, sem exclusão.
- Opção D: 7 séries, sem o BTG ALPHA: o FIA só como ponto de referência no gráfico.
- Opção E: continuar com as 5 ações das Sprints 1 e 2.

## Decisão
Escolhemos a Opção A (decisão de Hugo Montan, responsável pelo artefato, 18/11/2026).
- **IHFA fora do sorteio**, porque é o índice Anbima de fundos multimercado: um agregado de
  fundos de terceiros que corresponde à classe Retorno absoluto do BTG (ADR 0009), mas não é
  uma série que o gestor aloque. Fica na tela de performance (papel `referencia`) e o motor
  recusa pedi-lo na simulação (`ativo_nao_simulavel`).
- **IRF-M fora do sorteio**, porque o Pré-fixado tem 0% estratégico em todos os perfis do BTG
  (material do parceiro, p. 18): o gestor não registra posição nele. Mesmo mecanismo do IHFA
  (`NAO_SIMULAVEIS`).
- **CDI** é a classe Pós-fixado e a taxa livre de risco do Sharpe: é a referência de "sem
  risco" do mercado brasileiro (volatilidade de 0,25% a.a.) e já está na base.
- **BTG ALPHA** é um **FIA** (fundo de ações de gestão ativa do BTG, classe Renda variável
  Brasil), confirmado pelo responsável; os dados concordam: correlação 0,88 com o IBOV e beta
  0,8. Entra como ativo sorteável e aparece no gráfico com o selo "FIA". Não é a cota do FOF:
  o FOF é o produto que o gestor aloca entre as classes.
- **IMA-B e BRL** entram porque são classes da base; a quase redundância do IMA-B
  (correlação 0,993 com o IMA-B5+) fica registrada na SPEC §9.
- **Janela derivada, não digitada:** `janela_completa()` começa no primeiro pregão em que
  todas as 8 séries têm preço (30/01/2015, primeiro dia do S&P BRL) e termina no último
  pregão em que todas ainda têm valor novo (10/11/2026; depois disso o BTG ALPHA repete o
  preço). `preparar_mercado()` usa essa janela para qualquer subconjunto de ativos, para duas
  nuvens serem comparáveis. **Feriados:** só pregões da B3, pelo calendário oficial que o
  Coletor da Sprint 1 já usa.

## Consequências
- Bom, porque a nuvem mostra o FIA da casa contra as combinações possíveis das classes:
  83,4% das carteiras sorteadas têm Sharpe maior que ele.
- Bom, porque r_f e janela saem da base do parceiro: quando a planilha for atualizada, o fim
  da janela avança sozinho e os testes avisam que os números oficiais mudaram.
- Ruim, porque o BTG ALPHA no sorteio puxa a nuvem para baixo: Sharpe isolado de 0,190 e, em
  média, 12,5% do peso de cada carteira nele (média da Dirichlet com 8 ativos, 1/8).
- Ruim, porque o universo e a janela diferem do Otimizador (7 classes, até 30/10/2026): a
  nuvem só entra no gráfico final dele quando os dois artefatos coincidirem.
- Neutro: 26/10/2026 (dia seguinte ao 2º turno) é o pior dia da janela para o BTG ALPHA
  (−16,8%) e o IMA-B5+ (−9,8%), com IBOV −13,9% e dólar +8,8%. É mercado, não erro de dado,
  e fica na base (`tests/test_dados.py::test_dia_seguinte_ao_segundo_turno_fica_na_base`).

### Impacto numérico
A mesma nuvem (10.000 carteiras, α = 1, semente 42) sobre cada recorte da base, na mesma
janela (2.922 retornos). Saída de `docs/evidence/universos_adr0001.py`:

| Universo | Sharpe máximo da nuvem | Vol. mínima | Vol. média | Melhor sorteada |
|---|---:|---:|---:|---|
| A: 8 séries simuláveis (decisão) | 0,6199 | 1,481% | 8,34% | IMA-B5 53%, S&P BRL 27%, BRL 9%, CDI 6% |
| A′: 9 séries (as 8 e o IRF-M) | 0,6153 | 1,472% | 7,67% | S&P BRL 41%, IMA-B5 31%, BRL 11% |
| B: 7 classes do Otimizador (com IHFA e IRF-M; sem CDI, IMA-B e BRL) | 0,6020 | 3,505% | 10,33% | S&P BRL 61%, IMA-B5 24%, IRF-M 6% |
| C: 10 séries da base | 0,6010 | 2,126% | 7,27% | S&P BRL 66%, IMA-B 10%, CDI 8%, BRL 6% |
| D: 7 séries (as 8 sem o FIA) | 0,6410 | 1,372% | 7,03% | IMA-B5 50%, S&P BRL 23%, CDI 21% |

- **Só a janela (8 séries):** até 30/10/2026 (data digitada do Otimizador) são 2.916 retornos
  e o Sharpe máximo da nuvem é 0,6141; até 10/11/2026 são 2.922 retornos e 0,6199. O r_f é
  9,67% nos dois casos.
- **IRF-M fora (A′ × A):** o Sharpe máximo sobe de 0,6153 para 0,6199 e a volatilidade média
  de 7,67% para 8,34%: o IRF-M (Sharpe isolado 0,12) era um diversificador fraco.
- **IHFA fora (C × A′):** o Sharpe máximo sobe de 0,6010 para 0,6153 e a volatilidade mínima
  cai de 2,126% para 1,472%: o IHFA ocupava 10% do peso médio por carteira com Sharpe isolado
  de 0,05 e correlação 0,71 com o IBOV, sem acrescentar diversificação.
- **FIA no sorteio (D × A):** o Sharpe máximo cai de 0,6410 para 0,6199 e a volatilidade
  média sobe de 7,03% para 8,34%: o BTG ALPHA isolado rende 13,73% a.a. com 21,31% de
  volatilidade. Em troca, 83,4% das carteiras da nuvem têm Sharpe maior que ele e 10,4% têm
  menos risco e mais retorno ao mesmo tempo: é o argumento visual para o gestor.
- **Sem CDI, IMA-B e BRL (B × A):** a nuvem perde o trecho de baixo risco: a volatilidade
  mínima sobe de 1,481% para 3,505% e a média de 8,34% para 10,33%.

### Quando revisar
- Quando o parceiro mandar a base atualizada: `janela_completa()` muda o fim sozinha, e
  `tests/test_dados.py::test_janela_completa_derivada_dos_dados`,
  `tests/test_caso_oficial.py::test_janela_e_numeros_de_entrada` e
  `tests/test_evidencia.py::test_evidencia_versionada_bate` quebram: a SPEC §5.3, a evidência
  e a tabela acima (`universos_adr0001.py`) são recalculadas.
- Quando uma série parar de ser atualizada antes das outras (na base atual, o BTG ALPHA e o
  IHFA, em 10/11/2026): a janela encolhe no fim. Mecanismo: `ultimo_valor_novo()`
  (`tests/test_dados.py::test_ultimo_valor_novo`) e o campo `ultimo_valor_novo` do `GET /performance`.
- Quando o parceiro quiser o IHFA como proxy de Retorno absoluto, ou mandar séries de crédito
  privado: a série sai de `NAO_SIMULAVEIS` (fonte única, em `montecarlo/dados.py`) e
  `carteira_do_perfil()` já a usa (`tests/test_perfis.py::test_carteira_sem_ihfa_ou_sem_alpha`).
  Mecanismo: `tests/test_dados.py::test_oito_series_simulaveis_sem_ihfa_e_irfm` e
  `::test_referencias_nao_sao_simulaveis` quebram e são reescritos com a linha A da tabela.
- Quando o grupo unificar o universo com o Otimizador (7 classes × 8 séries): a linha B da
  tabela diz o que muda; `universos_adr0001.py` recalcula.

## Confirmação
`montecarlo/dados.py` (`SERIES`, `NAO_SIMULAVEIS`, `SIMULAVEIS`, `PAPEL`, `FIA`,
`carregar_precos`, `janela_completa`, `retornos_periodo`, `ultimo_valor_novo`,
`conferir_ativos`) e `montecarlo/mercado.py::preparar_mercado` (janela e r_f). Testes em
`tests/test_dados.py` (`::test_oito_series_simulaveis_sem_ihfa_e_irfm`,
`::test_janela_completa_derivada_dos_dados`, `::test_janela_comum_tem_2922_retornos_sem_nan`,
`::test_referencias_nao_sao_simulaveis`, `::test_feriados_da_b3_nao_aparecem`),
`tests/test_mercado.py::test_rf_vem_do_cdi_mesmo_sem_cdi_nos_ativos`, `tests/test_caso_oficial.py`
(`::test_janela_e_numeros_de_entrada`, `::test_fia_fica_abaixo_da_maior_parte_da_nuvem`) e
`tests/test_api.py` (`::test_series`, `::test_janela`, `::test_monte_carlo_recusa_ihfa`).
Evidência: `docs/evidence/resultados_oficiais.md` e a tabela de `docs/evidence/universos_adr0001.py`.

## Prós e contras das opções
### Opção A: 8 séries simuláveis, IHFA e IRF-M como referência, janela derivada
- Bom, porque é o produto do BTG (classes mais o FIA da casa) com uma janela que se mantém
  sozinha.
- Ruim, porque o FIA sorteado puxa a nuvem para baixo e o IMA-B é quase redundante.
### Opção B: 7 classes do Otimizador
- Bom, porque a nuvem entraria direto no gráfico final do Otimizador, com os mesmos números
  nas duas entregas da sprint.
- Ruim, porque inclui duas séries que o gestor não aloca (IHFA e IRF-M) e perde o trecho de
  baixo risco (volatilidade mínima 3,505% contra 1,481%).
### Opção C: 10 séries da base
- Bom, porque é a base inteira, sem decisão de exclusão a defender.
- Ruim, porque o IHFA ocupa 10% do peso médio com Sharpe isolado de 0,05: é o menor Sharpe
  máximo da tabela (0,6010).
### Opção D: 7 séries, FIA só como referência
- Bom, porque separa o que é classe do que é fundo e dá a nuvem de maior Sharpe (0,6410).
- Ruim, porque o FIA é alocação em bolsa (correlação 0,88 com o IBOV) e o gestor o aloca como
  aloca o IBOV; fora do sorteio, ele some da comparação que a tela existe para mostrar.
### Opção E: 5 ações das Sprints 1 e 2
- Bom, porque mantém a cadeia Coletor → Módulo sem troca de base.
- Ruim, porque o cliente não compra ações: compra o FOF, e o gestor aloca classes.

## Mais informações
[SPEC §4.1, §4.13 e §9](../../SPEC.md). [ADR 0009](0009-classes-e-perfis-do-btg-portfolio-solutions-nas-series-da-base.md)
(classes e perfis do BTG). [ADR 0002](0002-pesos-por-dirichlet-com-alpha-ajustavel.md) (nuvem de
referência usada na tabela). [ADR 0001 do Otimizador](<../../../Otimizador de Carteira com Fronteira Eficiente/docs/adr/0001-base-do-parceiro-com-7-classes-e-pregoes-da-b3.md>)
(Rodrigo Ferraz: 7 classes, janela até 30/10/2026). [ADR 0011 do Coletor](<../../../../../Sprint 01/Artefatos/Coletor e Processador de Dados de Mercado/docs/adr/0011-calendario-oficial-b3.md>)
(calendário da B3). [Evidência](../evidence/resultados_oficiais.md) e
[`universos_adr0001.py`](../evidence/universos_adr0001.py). Material do parceiro:
`PortfolioSolutions - Multiclasses Nov26.pdf`, p. 18 (não versionado; com o responsável).
Escopo do projeto (06/11/2026), §3.2 e §4.

**Histórico.** A primeira versão desta ADR, do mesmo dia, usava as 10 séries (Opção C) e
tratava o BTG ALPHA como a cota do FOF; o responsável corrigiu as duas coisas em 18/11/2026
(IHFA fora; "fundo alpha é um FIA, alocação em bolsa"). Uma versão intermediária tinha 9 séries
(linha A′); o IRF-M saiu em seguida ("tira o IRF-M da opção de bookar"). A janela foi digitada
(até 30/10/2026, como no Otimizador) até a SPEC 1.2.

## Revisão 26/11/2026: base de 12 séries, tudo simulável, gross-up do IDA IPCA

O texto acima é a decisão da S3 e fica como está. Em 26/11/2026 o BTG mandou a base atualizada
(`Base Dados Inteli (3).xlsx`, 16/09/2003 a 19/11/2026) com **12 séries**: as 10 da S3 mais
**IDA IPCA** (`IDADINF Index`, desde 05/01/2015) e **IDA DI** (`IDADDI Index`, desde 02/01/2009),
os índices Anbima de debêntures (crédito privado IPCA+ e CDI+), e a tabela de classes dele (ADR
0009). Decisões de Hugo Montan, responsável pelo artefato, em 26/11/2026:

- **Universo = as 12 séries ("tudo").** `NAO_SIMULAVEIS` fica vazio: o IHFA volta como a classe
  Retorno absoluto e o IRF-M como Renda fixa pré-fixado. As razões da exclusão da S3 (fundo de
  terceiros; 0% estratégico) não mudaram, mas com a base nova o parceiro pediu a comparação com
  a base inteira. O mecanismo (`NAO_SIMULAVEIS`, papel `referencia`, `ativo_nao_simulavel`)
  continua no código para a próxima exclusão.
- **Gross-up do IDA IPCA (instrução do BTG):** "dividir o retorno por 0,85". O IDA IPCA é composto
  de ativos isentos de IR; para comparar na mesma base das séries tributadas, o retorno diário
  dele é dividido por 0,85 em `retornos_periodo` (`dados.GROSS_UP = {"IDA IPCA": 0.85}`): vale
  para μ, Σ, nuvem e fronteira, não para os preços nem para a tela de performance. É uma regra
  fixa do parceiro, não calculada da base.
- **Janela derivada (sem mudança de regra):** 30/01/2015 (S&P BRL continua mandando no início)
  a 18/11/2026 (IHFA e BTG ALPHA repetem o preço em 19/11): **2.928 retornos**, r_f 9,68%.
- **Carteira oficial:** pesos iguais nas 12 (8,33%). Com o piso da ADR 0008, mín(10%, 8,33%) =
  8,33% em todas e a soma dá 100%: só a carteira informada é viável. A API responde (nuvem e
  fronteira = a própria carteira; `tests/test_api.py::test_monte_carlo_piso_padrao_com_doze_pesos_iguais_degenera`)
  e a evidência usa piso de 5% (`python -m montecarlo --peso-minimo`, padrão 0,05).

### Impacto numérico da revisão
Mesma nuvem (10.000 carteiras, α = 1, semente 42), janela de 2.928 retornos:

| Universo | Sharpe máximo da nuvem | Vol. mínima | Vol. média | Melhor sorteada | Ótimo sem piso (SLSQP) |
|---|---:|---:|---:|---|---:|
| 12 séries (decisão de 26/11/2026) | 0,6664 | 1,769% | 6,43% | IDA DI 42%, S&P BRL 18%, IDA IPCA 10%, BRL 10% | 1,2960 (IDA DI 89,7%) |
| 8 séries da S3, na base nova | ≈ 0,62 | ≈ 1,5% | ≈ 8,3% | (os números da tabela acima mudam pouco: as séries da S3 ganharam 6 pregões) | 0,66 |

- **IDA DI muda o problema:** Sharpe isolado 1,079 (μ 10,63%, σ 0,88%). O ótimo sem piso vai de
  0,6647 para 1,2960, com 89,7% nele; a nuvem de exploração (0,6664) fica **abaixo** do melhor
  ativo isolado, o oposto da S3, e `leitura.py` passou a dizer qual dos dois casos ocorre
  (`tests/test_regiao.py::test_leitura_diz_se_a_nuvem_passa_ou_nao_do_melhor_ativo_isolado`).
  Convergência: 0,5263 / 0,5781 / 0,6664 / 0,7821 (n = 100 a 100.000) contra 1,2960.
- **IDA IPCA com gross-up:** μ 11,18%, σ 6,56%, Sharpe 0,229 (sem o gross-up seria μ ≈ 9,5%).
- **IHFA e IRF-M de volta:** Sharpe isolado 0,043 e 0,110; nos perfis, o IHFA é o Retorno
  absoluto (ADR 0009, revisão).
- **FIA:** 88,3% das sorteadas têm Sharpe maior que o BTG ALPHA (0,191).
- **Testes:** `tests/test_dados.py::test_todas_as_doze_series_sao_simulaveis`,
  `::test_gross_up_do_ida_ipca`, `::test_ihfa_irfm_e_idas_entram_na_simulacao`,
  `::test_janela_comum_tem_2928_retornos_sem_nan`; `tests/test_caso_oficial.py` e
  `tests/test_api.py` recalculados; evidência regenerada.

### Quando revisar (revisão)
- Quando o BTG mudar a alíquota do gross-up ou pedir gross-up noutra série: `GROSS_UP` é a fonte
  única; `test_gross_up_do_ida_ipca` quebra.
- Quando o responsável quiser tirar uma série do sorteio: ela entra em `NAO_SIMULAVEIS` e
  `test_todas_as_doze_series_sao_simulaveis` é reescrito.
