# ADR 0010: a CAL entra na plataforma consumindo o pacote `cal` da Sprint 4, sem reimplementação

- Status: superada em 03/12/2026 (a CAL saiu do projeto: ver a seção "Revisão 03/12/2026" no fim)
- Data: 2026-11-26
- Decisores: Hugo Montan
- Consultados: artefato da Sprint 4 "Cálculo da Capital Allocation Line e Otimização de Portfólio" (SPEC §5, ADRs 0001–0006, `docs/evidence/resultados.md`); decisões de Hugo Montan em 26/11/2026 (a carteira ótima do cliente é a mistura de Tobin y·Tangente + (1 − y)·CDI na volatilidade-alvo do perfil; a fronteira com piso da S3 na mesma vol só como comparação; tela mínima; números só do pacote `cal`); SPEC §4.12 e §4.13 deste artefato; ADRs 0008 e 0009; Bodie, Kane & Marcus, *Investments*, cap. 6–7; Tobin (1958)
- Informados: Grupo 4
- Dados: base do BTG de 26/11/2026 (`backend/data/base_dados_inteli.xlsx`, byte a byte igual à do artefato da S4), janela derivada 30/01/2015–18/11/2026, 2.928 retornos diários, 11 séries arriscadas e CDI como r_f (9,68% a.a.), IDA IPCA com gross-up ÷ 0,85; números medidos por `tests/test_cal.py` contra `GET /cal` e `GET /cal/perfil/{id}`

## Contexto e problema
A plataforma tinha a fronteira de Markowitz com piso por ativo selecionado (ADR 0008) e as
carteiras-modelo P1–P5 do BTG (ADR 0009), mas não dizia ao banker **quanto pôr em CDI e quanto
na carteira arriscada** para um dado perfil, que é a pergunta da Capital Allocation Line
(Tobin): com um ativo livre de risco, toda carteira eficiente é uma mistura y·T + (1 − y)·CDI da
Carteira Tangente T, e o perfil só escolhe y. O artefato da Sprint 4 já calcula tudo isso em
base diária, com Solver convexo e prova KKT, conferido contra o Solver do Excel, e com os
números publicados no relatório ao parceiro. A escolha aqui é **como levar a CAL para a API e
para a tela**: reimplementar no `montecarlo` (que já tem SLSQP, μ e Σ anuais) ou consumir o
pacote `cal` como dependência. Importa para o gestor porque dois números diferentes para a
mesma Tangente (relatório × tela) destroem a confiança nos dois.

## Critérios de decisão
- Fonte única: a Tangente, a reta e os perfis na tela têm que ser os do relatório da S4, até a
  última casa, e continuar iguais quando um dos dois mudar.
- A pergunta do banker é respondida por perfil: y, % CDI, % Tangente, retorno na CAL, zona e, como
  todos os perfis caem na zona alavancada, o que ele pode de fato apresentar (sem captar).
- O que a plataforma já tem (fronteira com piso da S3, carteiras-modelo) fica como comparação,
  não some nem é recalculado.
- Tela mínima ("o básico primeiro"): gráfico, Tangente e perfil; opções do método fora da tela.
- A API fala a língua da plataforma (anual: × 252, × √252), mesmo com o `cal` em base diária.

## Opções consideradas
- Opção A: instalar o pacote `cal` da S4 no venv da plataforma (`pip install -e`) e escrever um
  adaptador fino (`montecarlo/cal.py`) que roda o `cal` sobre a base da plataforma, anualiza e
  monta as respostas; três rotas (`GET /cal`, `GET /cal/perfil/{id}`, `POST /cal/desvio`).
- Opção B: reimplementar a CAL no `montecarlo` com `fronteira_markowitz` sem piso (Tangente =
  máximo Sharpe, reta por fórmula) e os perfis por y = σ_alvo/σ_T.
- Opção C: copiar os módulos `estatisticas.py`, `tangente.py` e `linha.py` para dentro de
  `montecarlo/` (sem dependência entre artefatos).
- Opção D: não levar a CAL para a plataforma; o relatório da S4 responde sozinho.

## Decisão
Escolhemos a Opção A, porque é a única que garante a fonte única por construção: o adaptador não
tem fórmula de CAL, só chama `cal.estatisticas.preparar_mercado(precos=base_em_cache())`,
`cal.tangente.carteira_tangente`, `cal.tangente.fronteira`, `cal.linha.pontos_cal`,
`cal.linha.cal_com_captacao` e `cal.linha.perfis_na_cal`, e multiplica por 252 e √252.

- **Carteira ótima do perfil** (`GET /cal/perfil/{id}`): a mistura de Tobin na volatilidade-alvo
  do perfil, y = σ_alvo/σ_T, pesos por série com CDI = 1 − y (negativo quando capta); a
  **alternativa sem alavancagem** é o ponto da fronteira na mesma vol
  (`cal.tangente.ponto_fronteira_por_vol`, já calculado por `perfis_na_cal`); e, só para
  comparação, o ponto da **fronteira com piso da S3** (`fronteira_markowitz`) na mesma vol.
- **Piso da S3 com 12 séries:** o piso padrão de 10% em 12 séries soma 120% e nenhuma carteira
  respeita todos os pisos (`_pisos` da ADR 0008 recusa). Nesse caso o adaptador calcula a
  fronteira da S3 **sem piso** e diz isso no campo `observacao` da resposta (`pisos_aplicados:
  false`), em vez de inventar outro piso. O ponto é a interpolação linear entre os dois vizinhos
  da fronteira de 50 pontos, como `comparar_com_fronteira` faz.
- **Desvio da ótima** (`POST /cal/desvio`): diferença por classe do BTG (`CLASSE_DA_SERIE`) entre
  a carteira informada e a ótima sem alavancagem do perfil, com `fora_da_banda` quando |desvio| >
  5 p.p. (banda ajustável). A referência é a carteira sem alavancagem, porque é a que um cliente
  que não toma crédito pode ter; a mistura com CDI negativo não serve de régua para uma carteira
  comprada.
- **Erros:** `perfil_desconhecido` (404), `entrada_invalida` (400: pesos malformados, negativos,
  soma ≠ 1, banda fora de (0, 1]), `ativo_desconhecido` (404) para séries fora da base; os
  `CalErro` do pacote (`tangente_inexistente`, `solver_falhou`, `alvo_inviavel`) saem no mesmo
  formato `{code, message, details}`.
- **Tela** (`/carteira/cal`, aba "CAL"): três blocos: (1) retorno × volatilidade anual com as 12
  séries rotuladas, a fronteira dos 11 arriscados, a reta da CAL (completa fina; até 200% na
  Tangente grossa), Tangente, PMV e P1–P5 na reta; (2) a Carteira Tangente; (3) o perfil
  escolhido (y, % CDI, % Tangente, retorno na CAL, zona) e a carteira sem alavancagem. Spread de
  captação e passo da reta ficam só na API. Na página do cliente, o bloco "Carteira ótima pelo
  perfil" mostra a mistura do perfil declarado, a sem alavancagem e o desvio por classe.

## Consequências
- Bom, porque relatório e tela mostram o mesmo número: a Tangente da plataforma é a do artefato
  até 10⁻¹² (`test_adaptador_usa_o_pacote_da_sprint_4_como_fonte_unica`), e a base é a mesma
  (byte a byte).
- Bom, porque a plataforma ganha a resposta de Tobin por perfil sem uma linha de otimização
  nova; o adaptador tem 300 linhas e nenhuma fórmula além de × 252 e × √252.
- Ruim, porque a plataforma passa a depender de um segundo artefato instalado em modo editável
  (`pip install -e` da pasta da S4), e o `requirements.txt` não o lista: a pasta da S4 ainda não
  está neste checkout. O README traz o comando.
- Ruim, porque o `cal` recalcula μ e Σ (diários) em paralelo ao `preparar_mercado()` do motor
  (anuais, via `analyze()` da S2). São a mesma base e a mesma janela, e `tests/test_cal.py`
  confere que o `rf` e a fronteira coincidem (fronteira da S3 sem piso na vol de cada perfil =
  ponto do `cal` até 3 × 10⁻⁵), mas são dois caminhos de código.
- Ruim, porque o ponto da "fronteira com piso" é sempre sem piso na base de 12 séries (o piso de
  10% degenera): o campo existe para quando o piso couber (menos séries ou piso menor), e a
  resposta diz isso.

### Impacto numérico
Base de 26/11/2026, janela completa, anualizado (× 252, × √252):

| O quê | Com a decisão (pacote `cal`) | Sem ela |
|---|---|---|
| Carteira Tangente | IDA DI 89,67%, IMA-B5 6,54%, S&P BRL 2,75%, BRL 1,04%; retorno 10,86% a.a., vol 0,91% a.a., Sharpe 1,296 (diário 0,0816); r_f 9,68% | Máximo Sharpe da fronteira da S3 **sem piso** sobre as 12 séries: Sharpe 1,2960 (`test_monte_carlo_sem_piso_na_fronteira`), o mesmo ponto; **com o piso de 5%** da evidência (12 × 5% = 60%): Sharpe 0,5474, S&P BRL no máximo e 5% em tudo (`test_monte_carlo_carteira_oficial`); com o piso padrão de 10%: inviável (120%) |
| P3 (vol 4%) | y = 4,39: CDI −339,2%, Tangente 439,2%, retorno na CAL 14,86%; sem alavancagem (fronteira em 4%): IDA DI 75,8%, S&P BRL 23,1%, BRL 1,1%, retorno 12,79%; custo de não alavancar 2,07 p.p. | Carteira-modelo P3 do BTG mapeada na base (ADR 0009): μ 11,22%, σ 4,92%; a sem alavancagem rende +1,57 p.p. com 0,9 p.p. menos de vol |
| P1 a P5 | y = 1,10 / 2,74 / 4,39 / 6,04 / 7,69, todos em borrowing; retorno na CAL 10,98 / 12,92 / 14,86 / 16,81 / 18,75%; sem alavancagem 10,96 / 11,95 / 12,79 / 13,62 / 14,44% | Carteiras-modelo da ADR 0009: μ 10,35 / 10,81 / 11,22 / 11,44 / 11,83% com σ 1,64 / 3,54 / 4,92 / 6,65 / 8,16% |
| Captação a CDI + 3 p.p. | r_b 12,68%; tangente de captação 100% S&P BRL; inclinação alavancada 0,426 contra 1,296 na zona lending | A CAL teórica (mesma taxa para aplicar e captar) superestima o retorno alavancado: P3 renderia 14,86% em vez de ficar na fronteira (12,79%) |
| Desvio do cliente P1 da demo (CDI 55%, IMA-B5 10%, IMA-B 15%, IBOV 20%) | Contra a ótima sem alavancagem do P1 (IDA DI 90,2%, IMA-B5 5,0%, S&P BRL 3,8%, BRL 1,0%): pós-fixado −35,2 p.p., inflação +20,0 p.p., renda variável +16,2 p.p. fora da banda de 5 p.p. | Contra a carteira-modelo P1 da ADR 0009 (pós-fixado 65%, inflação 25%, retorno absoluto 10%): −10 / 0 / +20 p.p. |

Tempo (medido com `curl` na API em `uvicorn`, processo recém-subido): `GET /cal` frio (Tangente,
PMV, fronteira de 50 pontos, perfis com 5 pontos da fronteira por vol, captação com 15 pontos)
1,8 s; quente, 55 ms. `GET /cal/perfil/P3` frio 3,1 s (a fronteira de Markowitz da S3 sobre as 12
séries, 50 pontos de SLSQP, só para a comparação); depois, 16 ms, e os outros perfis reaproveitam
a mesma fronteira (13 ms). `POST /cal/desvio` 14 ms. Tudo em cache por processo: a base não muda
com a API de pé.

### Quando revisar
- Quando a base da plataforma e a do artefato da S4 divergirem (byte a byte hoje): o adaptador
  roda o `cal` sobre a base da plataforma, então a tela segue a plataforma, e
  `test_adaptador_usa_o_pacote_da_sprint_4_como_fonte_unica` (que compara com a base do próprio
  `cal`) quebra. Aí a decisão é qual base vale, não o adaptador.
- Quando o pacote `cal` mudar de contrato (`preparar_mercado(precos=…)`, `perfis_na_cal`,
  `pontos_cal`, `cal_com_captacao`): `tests/test_cal.py` quebra na importação ou nos valores.
- Quando a Tangente passar a ter vol maior que a de algum perfil (outra janela, IDA DI
  dessuavizado como na ADR 0006 da S4): o perfil cai em lending, `sem_alavancagem` vira a própria
  mistura (CDI ≥ 0) e `test_cal_perfis_todos_em_borrowing` quebra de propósito.
- Quando o piso da S3 couber (menos de 10 séries, ou piso ≤ 8,33%): `fronteira_com_piso` passa a
  vir com `pisos_aplicados: true` e sem `observacao`; `test_cal_perfil_p3_carteira_otima` fixa o
  caso degenerado de hoje e quebra.
- Quando o BTG revisar as volatilidades esperadas dos perfis: `montecarlo/perfis.py::PERFIS` e
  `cal.linha.PERFIS` têm que mudar juntos; o teste da fonte única compara os dois.

## Confirmação
`backend/montecarlo/cal.py` (`mercado_cal`, `tangente`, `pmv`, `fronteira`, `reta`,
`reta_completa`, `captacao`, `perfis`, `carteira_otima`, `desvio_da_otima`);
`backend/montecarlo/api.py` (`GET /cal`, `GET /cal/perfil/{perfil_id}`, `POST /cal/desvio`,
handler de `CalErro`); `backend/tests/test_cal.py` (25 testes: números do artefato com tolerância
10⁻³, cinco perfis em borrowing, soma 1 e CDI negativo na mistura, sem alavancagem viável na
vol-alvo, dominância da CAL sobre a fronteira, banda do desvio, códigos de erro, fonte única);
`frontend/src/pages/CAL.tsx`, `components/CALChart.tsx`, `clientes/CarteiraOtima.tsx`,
`clientes/apiCal.ts`; SPEC §4.14; README ("Como rodar", "Interfaces").

## Prós e contras das opções
### Opção A: pacote `cal` instalado + adaptador fino
- Bom, porque a fonte única é garantida por construção e os números do relatório ao parceiro
  são os da tela, sem conferência manual.
- Ruim, porque cria dependência entre artefatos (instalação editável de outra pasta) e dois
  caminhos para μ e Σ (diário no `cal`, anual no motor).
### Opção B: reimplementar no `montecarlo`
- Bom, porque a fronteira sem piso da S3 já dá a mesma Tangente (Sharpe 1,2960) e a reta é uma
  fórmula de uma linha; nenhuma dependência nova.
- Ruim, porque a CAL do relatório e a da tela passam a ser dois códigos: a próxima mudança num
  deles (gross-up, janela, dessuavização) abre diferença sem ninguém notar.
### Opção C: copiar os módulos
- Bom, porque não há dependência de instalação e o código fica visível no artefato.
- Ruim, porque cópia é a pior forma de dependência: diverge em silêncio e a conferência contra o
  Excel (ADR 0003 da S4) deixa de valer para a cópia.
### Opção D: só o relatório
- Bom, porque a resposta ao barema já existe e a plataforma fica menor.
- Ruim, porque o banker não vê a mistura CDI × Tangente do perfil nem o desvio do cliente até
  ela; a plataforma é onde isso vira alerta (próximo passo do grupo).

## Mais informações
[SPEC §4.14, §4.9 e §4.10](../../SPEC.md). [ADR 0008](0008-fronteira-de-markowitz-na-tela-com-piso-por-ativo-selecionado.md)
(piso e a degeneração com 12 séries), [ADR 0009](0009-classes-e-perfis-do-btg-portfolio-solutions-nas-series-da-base.md)
(perfis e classes). Artefato da Sprint 4: `Sprint 04/Artefatos/Cálculo da Capital Allocation Line e
Otimização de Portfólio/` (SPEC §5 "Pacote `cal`", ADR 0005 "Recomendação por perfil P1–P5 na
CAL", `docs/evidence/resultados.md`). Tobin (1958), *Liquidity preference as behavior towards
risk*; Bodie, Kane & Marcus, *Investments*, cap. 6–7.

## Revisão 03/12/2026: a CAL sai do projeto

Decisão de Hugo Montan em 03/12/2026: "não faz sentido no projeto, não quero cal". Saem da plataforma
`montecarlo/cal.py`, as rotas `GET /cal`, `GET /cal/perfil/{id}` e `POST /cal/desvio`, o tratamento de
`CalErro` na API, `tests/test_cal.py`, a tela `/carteira/cal` (aba 2.3) e o bloco "Carteira ótima pelo perfil"
da ficha do cliente; na demo de clientes sai o alerta `desvio_otima` e a seção correspondente do contexto do
assistente. A API deixa de depender do pacote `cal` da Sprint 4, o que também acaba com a quebra de 02/12
(o pacote perdeu os perfis P1–P5 e `/clientes` passou a responder 500). A referência de carteira para o
cliente passa a ser a carteira sugerida do perfil (`montecarlo/sugeridas.py`, ADR 0009, revisão de 03/12).

