# ADR 0009: classes e perfis P1–P5 do BTG como carteiras-modelo sobre as 8 séries

- Status: aceito; revisado em 26/11/2026 (tabela de classes do BTG e séries próprias de crédito e Retorno absoluto: ver a seção "Revisão 26/11/2026" no fim; nuvem factível por regime de volatilidade do perfil: ver "Revisão 03/12/2026")
- Data: 2026-11-18
- Decisores: Hugo Montan
- Consultados: `PortfolioSolutions - Multiclasses Nov26.pdf` (BTG Portfolio Solutions; p. 18, alocação estratégica local por perfil, target e volatilidade esperada; p. 27–39, instrumentos de cada perfil; não versionado); decisão de Hugo Montan em 18/11/2026 (manter as 8 séries sem o IHFA e o IRF-M; o BTG ALPHA é um FIA; classes e perfis-modelo na tabela; gráfico só com os ativos); SPEC §4.13; ADRs 0001 e 0008
- Informados: Grupo 4
- Dados: tabela da p. 18 do material; base da ADR 0001 (janela completa de 30/01/2015 a 10/11/2026, 2.922 retornos, 8 séries simuláveis, r_f 9,67%); carteiras-modelo medidas com μ e Σ de `preparar_mercado()`; perfis contra a fronteira medidos como a API faz (universo = ativos com peso; piso = mín(10%, peso))

## Contexto e problema
A tela de Monte Carlo tinha 8 séries numa lista plana e nenhuma referência do que o BTG
considera uma carteira: o gestor digitava pesos do zero. O material do BTG Portfolio
Solutions organiza a alocação em **classes** (Renda fixa pós-fixado, inflação e pré-fixado;
Moedas; Retorno absoluto; Renda variável) e define **cinco perfis** com alocação estratégica,
target de retorno e volatilidade esperada (p. 18):

| Perfil | Pós-fixado | Inflação | Pré | Moedas | Retorno absoluto | Renda variável | Target | Vol. esperada |
|---|---:|---:|---:|---:|---:|---:|---|---:|
| P1 | 65% | 25% | 0% | 0% | 10% | 0% | CDI + 1,0 | 1,0% |
| P2 | 42,5% | 30% | 0% | 0% | 20% | 7,5% | CDI + 1,5 | 2,5% |
| P3 | 35% | 30% | 0% | 0% | 20% | 15% | CDI + 2,0 | 4,0% |
| P4 | 25% | 32,5% | 0% | 0% | 20% | 22,5% | CDI + 3,0 | 5,5% |
| P5 | 15% | 35% | 0% | 0% | 20% | 30% | CDI + 3,5 | 7,0% |

Sub-buckets: Pós-fixado = liquidez + crédito privado CDI+; Inflação = duration curta +
duration longa + crédito privado IPCA+; Renda variável = global em BRL + Brasil. Dois fatos
do material mudaram o entendimento das séries: o **BTG ALPHA é um FIA** (fundo de ações de
gestão ativa, Renda variável Brasil), não a cota do FOF como a primeira versão da ADR 0001
supunha (a 0001 foi corrigida); e o **IRF-M tem 0% estratégico** em todos os perfis. A
escolha desta ADR é como levar classes e perfis para as 8 séries simuláveis, que não têm
série de crédito privado nem de Retorno absoluto (o IHFA está fora).

## Critérios de decisão
- A noção de alocação vem do parceiro: classes e perfis do material, com os números dele.
- Cada série da base tem uma classe e um sub-bucket, para a tabela agrupar e somar.
- Cada perfil vira uma carteira sobre as 8 séries somando 100%, com mapeamento explícito e
  testado; a volatilidade da carteira-modelo na base tem que ficar perto da esperada pelo
  BTG, que é o que valida o mapeamento.
- O que o material tem e a base não tem fica registrado como limitação, não escondido.
- A tela continua o básico: classes como agrupamento da tabela; perfis como cinco botões; o
  gráfico só com os ativos (decisão de Hugo Montan, responsável pelo artefato, 18/11/2026:
  "tire da fronteira os P's de perfis, quero apenas os ativos").

## Opções consideradas
- Opção A: mapeamento série → classe; perfis P1–P5 como carteiras-modelo sobre as 8 séries;
  Retorno absoluto vai para a liquidez (CDI); RV Brasil em partes iguais entre IBOV e BTG
  ALPHA; alvos dos perfis e "perfil mais próximo" só na API.
- Opção B: o mesmo, mas Retorno absoluto redistribuído na proporção das outras classes.
- Opção C: o mesmo, com o IHFA de volta à simulação para representar Retorno absoluto.
- Opção D: bandas por classe por perfil como restrição da fronteira (mínimo e máximo).
- Opção E: só o mapeamento série → classe, sem carteiras-modelo.

## Decisão
Escolhemos a Opção A, porque usa os números do parceiro e, entre os mapeamentos medidos, é
o que deixa a volatilidade de cada carteira-modelo mais perto da esperada pelo BTG.

- **Classe de cada série** (`CLASSE_DA_SERIE`): CDI → Pós-fixado (liquidez); IMA-B5, IMA-B5+ e
  IMA-B → Inflação (duration curta, duration longa, agregado como proxy do crédito IPCA+);
  IBOV, BTG ALPHA (FIA) e S&P BRL → Renda variável (Brasil passivo, Brasil gestão ativa,
  global em BRL); BRL → Moedas; IHFA → Retorno absoluto e IRF-M → Pré-fixado (referência).
- **Carteira-modelo de cada perfil** (`carteira_do_perfil`): Pós-fixado inteiro → CDI (não há
  série de crédito privado na base); duration curta → IMA-B5; duration longa → IMA-B5+;
  crédito IPCA+ → IMA-B; RV global → S&P BRL; RV Brasil → metade IBOV, metade BTG ALPHA;
  **Retorno absoluto → CDI**, porque o IHFA está fora da simulação por decisão do responsável
  e a liquidez é o vizinho mais conservador dele (μ 9,90%, σ 4,70% na janela). IRF-M e BRL
  ficam com zero.
- **Alvos dos perfis e perfil mais próximo: só na API.** `GET /perfis` devolve classes, classe
  de cada série, perfis (alocação por classe, sub-buckets, carteira-modelo) e alvos (vol.
  esperada × CDI + target); `POST /monte-carlo` devolve `perfil_proximo` (pela volatilidade
  esperada), `classes_da_carteira` e `alvos_perfis`. Nada disso está na tela.
- **Na tela:** tabela de pesos agrupada por classe com subtotal; subtotal por classe na
  carteira clicada; nenhum botão de perfil; gráfico sem alvo nem
  rótulo de perfil. Sem bandas por classe na fronteira (Opção D): só o piso da ADR 0008.

## Consequências
- Bom, porque a alocação ganha a linguagem do parceiro (classes, perfis, target e volatilidade
  esperada) e um clique dá ao gestor a carteira de partida de onde a nuvem e a fronteira saem.
- Bom, porque as carteiras-modelo na base ficam a até 0,6 p.p. da volatilidade esperada pelo
  BTG, o que valida o mapeamento.
- Ruim, porque o Retorno absoluto (10% do P1, 20% dos demais) vira liquidez: as carteiras-
  modelo rendem CDI + 0,2 a + 2,0 contra o target de + 1,0 a + 3,5. Parte é o mapeamento;
  parte é a janela.
- Ruim, porque o crédito privado não tem série na base e vira CDI ou IMA-B: no P1 ele é 50%
  da carteira (35% CDI+ e 15% IPCA+), no P2, 45% (25% e 20%); o mapeamento subestima o prêmio
  de crédito.
- Ruim, porque o "perfil mais próximo" da API usa só a volatilidade, não a composição.

### Impacto numérico
Carteiras-modelo sobre as 8 séries simuláveis, μ e Σ da janela completa (evidência, seção
"Perfis do BTG"):

| Perfil | Carteira-modelo | μ | σ | CDI + | σ esperada (BTG) | Target (BTG) |
|---|---|---:|---:|---:|---:|---:|
| P1 | CDI 75%, IMA-B5 10%, IMA-B 15% | 9,88% | 1,40% | 0,21 p.p. | 1,0% | CDI + 1,0 |
| P2 | CDI 62,5%, IMA-B5 7,5%, IMA-B 20%, IMA-B5+ 2,5%, IBOV 2,5%, S&P BRL 2,5%, BTG ALPHA 2,5% | 10,39% | 2,94% | 0,72 p.p. | 2,5% | CDI + 1,5 |
| P3 | CDI 55%, IMA-B5 5%, IMA-B 20%, IMA-B5+ 5%, IBOV 5%, S&P BRL 5%, BTG ALPHA 5% | 10,86% | 4,33% | 1,19 p.p. | 4,0% | CDI + 2,0 |
| P4 | CDI 45%, IMA-B5 5%, IMA-B 20%, IMA-B5+ 7,5%, IBOV 8,75%, S&P BRL 5%, BTG ALPHA 8,75% | 11,19% | 6,07% | 1,52 p.p. | 5,5% | CDI + 3,0 |
| P5 | CDI 35%, IMA-B5 5%, IMA-B 20%, IMA-B5+ 10%, IBOV 11,25%, S&P BRL 7,5%, BTG ALPHA 11,25% | 11,68% | 7,58% | 2,01 p.p. | 7,0% | CDI + 3,5 |

- **Onde põe o Retorno absoluto (A × B):** proporcional às outras classes (B) dá σ de 1,55 /
  3,68 / 5,41 / 7,58 / 9,47% (até 2,5 p.p. acima da esperada); tudo em liquidez (A) dá 1,40 /
  2,94 / 4,33 / 6,07 / 7,58% (até 0,6 p.p.). O IHFA na janela tem μ 9,90% e σ 4,70%: fica
  entre o CDI e a inflação, e a liquidez é o vizinho mais conservador.
- **BTG ALPHA como FIA:** correlação de 0,88 com o IBOV e beta 0,8 na janela; 13,73% a.a. com
  21,31% de volatilidade (Sharpe 0,190). É Renda variável Brasil, não um agregado de classes.
- **Carteira de pesos iguais (12,5% em cada série):** 7,64% de volatilidade → `perfil_proximo`
  P5 (7,0%); 37,5% em Inflação, 37,5% em Renda variável, 12,5% em Pós-fixado e 12,5% em
  Moedas, fora de qualquer perfil do BTG (Moedas é 0% em todos).
- **Perfis contra a fronteira com piso (ADR 0008), como a API calcula:** Sharpe máximo da
  fronteira 0,272 (P1), 0,591 (P2), 0,566 (P3), 0,519 (P4) e 0,494 (P5); no mesmo risco, a
  fronteira rende +0,08 p.p. (P1), +0,50 (P2), +0,44 (P3), +0,46 (P4) e +0,76 p.p. (P5) a mais
  que a carteira-modelo.

### Quando revisar
- Quando a base ou a janela mudar e a volatilidade de alguma carteira-modelo se afastar mais
  de 1 p.p. da esperada pelo BTG: o mapeamento (Retorno absoluto → CDI) deixa de valer.
  Mecanismo: `tests/test_perfis.py::test_perfis_sobem_em_risco_e_retorno_na_base` quebra.
- Quando o parceiro mandar séries de crédito privado (IDA-DI, IDA-IPCA) ou o IHFA voltar a
  `SIMULAVEIS`: `carteira_do_perfil()` já mapeia o IHFA quando simulável
  (`test_carteira_sem_ihfa_ou_sem_alpha`); crédito entra como sub-bucket novo em `Perfil` e
  `CLASSE_DA_SERIE`, e `test_toda_serie_tem_classe_do_btg` quebra se a série nova ficar sem classe.
- Quando sair uma versão mensal do material com outra p. 18: `PERFIS` em `montecarlo/perfis.py`
  é a fonte única. `test_alocacao_por_classe_bate_com_o_material` compara `PERFIS` com números
  fixos no próprio teste: detecta edição acidental de `PERFIS`, não um PDF novo; o PDF novo
  exige atualizar os dois juntos.
- Quando o BTG definir bandas por classe na fronteira (Opção D): a soma por classe já existe
  (`classe_total`); a restrição no SLSQP está apontada na ADR 0008.

## Confirmação
`montecarlo/perfis.py` (`CLASSES`, `CLASSE_DA_SERIE`, `Perfil`, `PERFIS`, `carteira_do_perfil`,
`perfil_mais_proximo`, `alvos_dos_perfis`, `classe_total`, `pisos_por_ativo`);
`montecarlo/api.py::perfis` (`GET /perfis`) e os campos `perfil_proximo`, `classes_da_carteira`
e `alvos_perfis` do `POST /monte-carlo`; `montecarlo/dados.py::PAPEL` (`fia`). Testes:
`tests/test_perfis.py::test_toda_serie_tem_classe_do_btg`, `::test_alocacao_por_classe_bate_com_o_material`,
`::test_carteira_do_perfil_sobre_as_simulaveis`, `::test_carteiras_modelo_numeros`,
`::test_perfis_sobem_em_risco_e_retorno_na_base`, `::test_perfil_mais_proximo_e_alvos`,
`::test_retorno_absoluto_em_liquidez_fica_mais_perto_da_vol_esperada_que_proporcional` (A × B),
`::test_perfis_na_fronteira_com_piso_como_a_api_calcula` (perfis × fronteira); `tests/test_api.py::test_perfis`
e `::test_monte_carlo_carteira_oficial` (`perfil_proximo` P5, `classes_da_carteira`). Evidência:
`docs/evidence/resultados_oficiais.md` (seção "Perfis do BTG") e `docs/evidence/perfis_adr0009.py`
(A × B, IHFA, BTG ALPHA, perfis × fronteira). Tela: `PainelControle.tsx` (tabela por classe com
subtotal), `CarteiraSelecionada.tsx` (subtotal por classe); `NuvemChart.tsx` não usa os perfis.

## Prós e contras das opções
### Opção A: classes, carteiras-modelo com Retorno absoluto em liquidez, alvos só na API
- Bom, porque usa os números do parceiro e fica a até 0,6 p.p. da volatilidade esperada.
- Ruim, porque subestima o retorno dos perfis (Retorno absoluto e crédito viram CDI).
### Opção B: Retorno absoluto proporcional às outras classes
- Bom, porque não privilegia uma classe e mantém a proporção entre as demais.
- Ruim, porque empurra parte dos 20% para renda variável nos perfis altos e a volatilidade
  passa até 2,5 p.p. da esperada.
### Opção C: IHFA de volta como Retorno absoluto
- Bom, porque é o proxy natural da classe e `carteira_do_perfil()` já o usa quando simulável.
- Ruim, porque contraria a decisão do responsável de simular só as 8 séries.
### Opção D: bandas por classe na fronteira
- Bom, porque fecha a noção de alocação do produto com a regra por classe.
- Ruim, porque o material não traz mínimo e máximo por classe e o responsável pediu sem
  restrição além do piso.
### Opção E: só classes, sem carteiras-modelo
- Bom, porque não embute um mapeamento discutível (Retorno absoluto → CDI, crédito → CDI ou
  IMA-B) em carteiras que o gestor pode tomar como recomendação oficial do BTG.
- Ruim, porque não dá ao gestor uma carteira de partida com a referência do BTG; o mapeamento
  fica registrado aqui e nos testes, não escondido.

## Mais informações
[SPEC §4.13, §4.9, §5.3 e §9](../../SPEC.md). [ADR 0001](0001-base-do-btg-com-oito-series-simulaveis-e-janela-derivada.md)
(universo e papel das séries; corrigida para o BTG ALPHA como FIA), [ADR 0008](0008-fronteira-de-markowitz-na-tela-com-piso-por-ativo-selecionado.md)
(piso por ativo e bandas como "quando revisar"). [Evidência](../evidence/resultados_oficiais.md)
e [script](../evidence/perfis_adr0009.py). Material do parceiro: `PortfolioSolutions -
Multiclasses Nov26.pdf`, p. 18 e p. 27–39; não versionado, está com o responsável.

**Histórico.** A primeira versão desta ADR desenhava os alvos dos perfis no gráfico e mostrava
o "perfil mais próximo" no rodapé; os dois saíram da tela a pedido do responsável em
18/11/2026 e ficaram só na API. Em 19/11/2026 saíram também os botões P1–P5 da tabela, que
preenchiam os pesos com a carteira-modelo: as carteiras-modelo ficam em `GET /perfis`.

## Revisão 26/11/2026: tabela de classes do BTG e séries próprias para crédito e Retorno absoluto

O texto acima é a decisão da S3 e fica como está. Com a base de 12 séries (ADR 0001, revisão) o
BTG mandou a classe de cada série; a Opção C desta ADR (IHFA de volta) e o "quando revisar"
sobre crédito privado (IDA-DI, IDA-IPCA) aconteceram juntos. Decisões de Hugo Montan em
26/11/2026:

- **Classe de cada série = tabela do BTG** (`CLASSE_DA_SERIE`, com a observação do parceiro):

| Série | Classe do BTG | Observação do BTG |
|---|---|---|
| CDI | Renda fixa pós-fixado | risco soberano |
| IDA DI | Renda fixa pós-fixado | crédito privado |
| IRF-M | Renda fixa pré-fixado | soberano, duration curta |
| IMA-B5 | Renda fixa inflação | soberano, duration curta |
| IMA-B | Renda fixa inflação | soberano, duration média |
| IMA-B5+ | Renda fixa inflação | soberano, duration longa |
| IDA IPCA | Renda fixa inflação | crédito privado |
| IHFA | Retorno absoluto | fundos multimercados |
| IBOV | Renda variável | índice |
| BTG ALPHA | Renda variável | fundos de ações de gestão ativa (FIA) |
| S&P BRL | Renda variável internacional | S&P 500 com hedge cambial |
| BRL | Câmbio | dólar-real |

  "Renda variável internacional" e "Câmbio" entram nas classes `renda_variavel` e `moedas` já
  existentes (a p. 18 do material não as separa).
- **Carteira-modelo de cada perfil** (`carteira_do_perfil`): liquidez → CDI; **crédito CDI+ →
  IDA DI**; duration curta → IMA-B5; duration longa → IMA-B5+; **crédito IPCA+ → IDA IPCA**;
  **Retorno absoluto → IHFA**; RV global → S&P BRL; RV Brasil → metade IBOV, metade BTG ALPHA;
  Pré-fixado e Moedas 0%. O IMA-B deixa de representar o crédito e fica só como fallback. Os
  fallbacks da S3 (IDA DI → CDI; IDA IPCA → IMA-B → IMA-B5; IHFA → CDI) continuam no código.

### Impacto numérico da revisão
Carteiras-modelo nas 12 séries, μ e Σ da janela de 2.928 retornos (evidência, "Perfis do BTG"):

| Perfil | Carteira-modelo | μ | σ | CDI + | σ esperada (BTG) | σ com Retorno absoluto em CDI | σ do mapeamento da S3 na base nova |
|---|---|---:|---:|---:|---:|---:|---:|
| P1 | CDI 30%, IDA DI 35%, IMA-B5 10%, IDA IPCA 15%, IHFA 10% | 10,35% | 1,64% | 0,67 p.p. | 1,0% | 1,32% | 1,40% |
| P2 | CDI 17,5%, IDA DI 25%, IMA-B5 7,5%, IMA-B5+ 2,5%, IDA IPCA 20%, IHFA 20%, IBOV 2,5%, S&P BRL 2,5%, BTG ALPHA 2,5% | 10,81% | 3,54% | 1,13 p.p. | 2,5% | 2,77% | 2,94% |
| P3 | CDI 15%, IDA DI 20%, IMA-B5 5%, IMA-B5+ 5%, IDA IPCA 20%, IHFA 20%, IBOV 5%, S&P BRL 5%, BTG ALPHA 5% | 11,22% | 4,92% | 1,54 p.p. | 4,0% | 4,14% | 4,33% |
| P4 | CDI 15%, IDA DI 10%, IMA-B5 5%, IMA-B5+ 7,5%, IDA IPCA 20%, IHFA 20%, IBOV 8,75%, S&P BRL 5%, BTG ALPHA 8,75% | 11,44% | 6,65% | 1,76 p.p. | 5,5% | 5,88% | 6,07% |
| P5 | CDI 15%, IMA-B5 5%, IMA-B5+ 10%, IDA IPCA 20%, IHFA 20%, IBOV 11,25%, S&P BRL 7,5%, BTG ALPHA 11,25% | 11,83% | 8,16% | 2,15 p.p. | 7,0% | 7,39% | 7,58% |

- **As séries próprias afastam a σ da esperada:** o IHFA (σ 4,70%) no lugar da liquidez e o IDA
  IPCA (6,56%) no lugar do IMA-B sobem a volatilidade de cada perfil; todas ficam de 0,6 a 1,2
  p.p. **acima** da esperada pelo BTG (na S3 ficavam a até 0,6 p.p.). Consequência: o
  `perfil_mais_proximo` das próprias carteiras-modelo P2, P3 e P4 cai no perfil seguinte
  (3,54% está mais perto de 4% que de 2,5%). O mapeamento da S3 medido na base nova dá os
  mesmos 1,40 / 2,94 / 4,33 / 6,07 / 7,58% da tabela original: a janela a mais não mexeu neles.
  O responsável manteve as séries próprias: é o que o produto do BTG aloca.
- **Retorno:** com crédito e IHFA, os perfis rendem CDI + 0,7 a + 2,2 (contra + 0,2 a + 2,0 na
  S3), mais perto do target de + 1,0 a + 3,5.
- **Perfis contra a fronteira com piso (como a API):** Sharpe máximo 0,593 / 0,576 / 0,534 /
  0,460 / 0,451 e ganho no mesmo risco de +0,19 / +0,82 / +0,75 / +0,77 / +0,88 p.p.
- **Testes:** `tests/test_perfis.py::test_toda_serie_tem_classe_do_btg` (tabela),
  `::test_carteira_do_perfil_sobre_as_simulaveis`, `::test_carteiras_modelo_numeros`,
  `::test_perfis_mapeiam_credito_e_retorno_absoluto_nas_series_novas`,
  `::test_carteira_sem_ihfa_ou_sem_alpha` (fallbacks da S3),
  `::test_mapeamento_novo_contra_o_da_s3_na_base_de_26_11` (tabela acima),
  `::test_perfis_sobem_em_risco_e_retorno_na_base` (até 1,25 p.p. acima da esperada),
  `::test_perfis_na_fronteira_com_piso_como_a_api_calcula`; `tests/test_api.py::test_perfis`.

### Quando revisar (revisão)
- Quando o BTG quiser as carteiras-modelo mais perto da σ esperada: a alternativa medida é o
  Retorno absoluto em liquidez (coluna "σ com Retorno absoluto em CDI"); muda uma linha de
  `carteira_do_perfil` (`por("IHFA", ...)` → `por("CDI", ...)`).
- Quando "Renda variável internacional" e "Câmbio" precisarem de classe própria na tabela da
  tela: entram em `CLASSES` e em `frontend/src/classes.ts`.

## Revisão 03/12/2026: nuvem factível por regime de volatilidade do perfil

Pedido de Hugo Montan (03/12/2026): dado o perfil do cliente, só parte da nuvem é carteira
possível, a que respeita o regime de volatilidade do perfil. Proposta aprovada por ele no mesmo
dia (artifact "Nuvem factível por perfil"), com a regra recomendada.

- **Regra (faixa do regime):** uma variação é factível no perfil P_k quando a volatilidade dela
  está mais perto da volatilidade esperada de P_k do que da de qualquer outro perfil, a mesma
  regra de `perfil_mais_proximo` (que já dá o "perfil próximo" da informada). Limites no ponto
  médio entre vizinhos: P1 < 1,75% · P2 1,75–3,25% · P3 3,25–4,75% · P4 4,75–6,25% · P5 ≥ 6,25%.
  Rejeitada: teto de vol (σ ≤ vol esperada), que segue a lógica de suitability mas faz os
  grupos se sobreporem (o factível no P3 também seria no P4 e no P5).
- **Tela (`NuvemChart.tsx`, `regime.ts`):** perfil de referência P1–P5 acima do gráfico; começa
  no perfil do cliente em sessão, senão no perfil próximo da informada, e o banker pode trocar.
  Factíveis ficam com a escala do Sharpe; as demais em cinza (`--neutro-300`), com o filtro
  "Mostrar fora do perfil". Faixa do regime sombreada no eixo da volatilidade e linhas nas
  volatilidades esperadas de P1–P5. Fronteira sólida no regime e tracejada fora; a estrela passa
  a ser o maior Sharpe da fronteira dentro do regime, e o losango a melhor variação factível
  (ADR 0004: continua rotulada "não a ótima"). O painel da carteira selecionada ganha o selo
  "Factível no P3" ou "Fora do P3", com o perfil em que ela age.
- **Sem mudança no backend:** a resposta de `POST /monte-carlo` já traz `nuvem.volatilidade` e
  `alvos_perfis`.
- **Estado vazio:** com a carteira do Carlos Almeida (P1) e piso de 10% em 6 ativos, a menor
  volatilidade possível da nuvem é 3,3%; nenhuma variação cabe no P1 nem no P2. A tela mostra a
  nuvem toda em cinza e um aviso com o motivo e as saídas (menos ativos, piso menor, ativos de
  menor volatilidade).

### Carteiras sugeridas por perfil (03/12/2026)

No mesmo dia ele pediu carteiras pré-definidas "mais factíveis ante aos perfis" para a tela de Carteira. As
carteiras-modelo do BTG não servem: na base de 12 séries a vol delas fica 0,6–1,2 p.p. acima da esperada (a do
P2, 3,5%, cai no regime do P3), e ajustá-las à vol esperada mantendo as mesmas séries ainda deixa só 24–40% da
nuvem de ±5 p.p. no regime em P2–P4, porque posições de 2,5% em renda variável ganham peso com o ruído.

- **Busca** (`montecarlo/sugeridas.py`): para cada subconjunto de 3 a 5 séries, sem IRF-M e BRL (0% estratégico
  no BTG), a carteira de maior Sharpe com vol igual à esperada do perfil, piso de 10% por série e teto de 40% fora
  o CDI (o limiar do alerta de concentração da demo); em ordem de Sharpe, a primeira cujos pesos arredondados a
  0,5 p.p. deixam ≥ 90% da nuvem do motor (±5 p.p., piso 10%, n = 1.000, semente 42) no regime do perfil.
- A busca leva minutos: roda pela CLI (`python -m montecarlo.sugeridas`), grava `data/carteiras_sugeridas.json`,
  e `GET /perfis` devolve o arquivo em `sugeridas`. `tests/test_sugeridas.py` confere que o arquivo continua
  valendo para a base (regras, vol na esperada, nuvem ≥ 90% no regime).
- **Tela:** linha "Carteiras sugeridas por perfil" P1–P5 acima da tabela de pesos; o clique preenche os pesos e
  muda o perfil de referência da nuvem para o mesmo perfil.
- **Limite:** são carteiras de maior Sharpe, não carteiras-modelo do BTG: não seguem a divisão por classes do
  material do BTG (ex.: sem renda variável Brasil) e usam o IDA DI, cuja vol é subestimada (cota suavizada).

