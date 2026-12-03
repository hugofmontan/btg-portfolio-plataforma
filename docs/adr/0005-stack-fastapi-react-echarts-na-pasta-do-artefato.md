# ADR 0005: API FastAPI e tela React com ECharts em canvas, tudo na pasta do artefato

- Status: aceito
- Data: 2026-11-18
- Decisores: Hugo Montan
- Consultados: SPEC §2, §4.7 e §4.9; Coletor da Sprint 1 (`backend/market_data_pipeline/api.py` em FastAPI; frontend React 18 + Vite + Recharts 2.15); Escopo do projeto do grupo de 06/11/2026, §5 ("web app próprio", três áreas; documento do grupo, não versionado nesta pasta); decisão de Hugo Montan (responsável pelo artefato) em 18/11/2026 ("backend com frontend com FastAPI no meio"; tela com o básico)
- Informados: Grupo 4
- Dados: base da ADR 0001 (8 séries simuláveis, 2.922 retornos, janela 30/01/2015–10/11/2026); carteira oficial de pesos iguais (12,5%), n = 10.000, amplitude ±5 p.p., piso de 10%, semente 42; tempos na máquina de desenvolvimento: API por `docs/evidence/tempos_api_adr0005.py` (medianas de 5 chamadas, `TestClient` no processo e `httpx` pela rede); desenho por `docs/evidence/render_adr0005.mjs` (Chrome 157 headless por CDP, ECharts 6.1.0, Recharts 2.15.0 com React 18.3.1; medianas de 3 instâncias e 60 movimentos reais do mouse)

## Contexto e problema
O gestor informa uma carteira, clica em "Gerar fronteira" e
precisa ver em poucos segundos as 10.000 variações, a fronteira de Markowitz e a borda da
nuvem; passar o mouse num ponto mostra retorno, volatilidade e Sharpe; clicar mostra os pesos
na terceira coluna, com a diferença para a carteira informada. Nada disso recalcula no
navegador: a tela desenha o que a API devolveu, e um não programador opera sem ver código. O
Escopo do projeto (06/11/2026) decidiu por um web app próprio com três áreas (Cliente,
Carteira e Acompanhamento); as duas telas desta sprint começam a área Carteira, e as Sprints
4 e 5 (Otimizador v2 e CAL; simulador com LLM) estendem a mesma casca. Três escolhas: como o
motor chega à tela, com que biblioteca desenhar 10.000 pontos com cor, hover e clique, e
onde o código vive.

## Critérios de decisão
- O motor é um pacote Python testável sozinho; a tela não recalcula nada: o gráfico é a
  resposta de uma chamada.
- 10.000 pontos com cor pelo Sharpe, hover e clique; primeiro desenho e redesenho (clicar
  num ponto, mexer na barra do Sharpe) abaixo de meio segundo.
- A mesma stack do Coletor (FastAPI + React/Vite): um jeito só de fazer API e tela no grupo.
- Erros do domínio com `code` que a tela mostra (`ativo_nao_simulavel`, `entrada_invalida`).
- A casca (header, abas, rotas) pronta para as áreas seguintes sem mover código.

## Opções consideradas
- Opção A: pacote `montecarlo` + API FastAPI em `backend/`; React 19 + Vite + TypeScript com
  ECharts em canvas em `frontend/`; tudo na pasta do artefato, no formato do Coletor.
- Opção B: o mesmo com Recharts (SVG, um componente React por ponto), a biblioteca do Coletor.
- Opção C: Streamlit: uma linguagem só, sem Node, build, CORS nem duas pastas.
- Opção D: a plataforma numa pasta neutra na raiz do repositório; o artefato só aponta.

## Decisão
Escolhemos a Opção A, decisão de Hugo Montan (responsável pelo artefato), 18/11/2026.
- **FastAPI:** a mesma API do Coletor. O Pydantic valida `MonteCarloRequest` (`pesos`,
  `amplitude`, `peso_minimo`, `n`, `semente`) e o OpenAPI em `/docs` documenta `/saude`,
  `/series`, `/janela`, `/performance`, `/perfis` e `POST /monte-carlo`. `_erro_do_dominio`
  converte `PipelineError` (a classe do Coletor, que `MotorErro` estende) em
  `{code, message, details}` com o status de `STATUS_POR_CODIGO`; a tela mostra o `code`.
- **Uma chamada, tudo pronto:** o `POST /monte-carlo` devolve nuvem (formato colunar),
  borda, fronteira, variância mínima, máximo Sharpe, melhor sorteada, comparação com a
  fronteira, classes da carteira e `tempo_ms`. O que não depende da carteira fica em
  `lru_cache` no processo: μ, Σ e r_f por conjunto de ativos (`_mercado_em_cache`) e a
  fronteira por ativos e pisos (`_fronteira_em_cache`).
- **ECharts em canvas:** `useECharts.ts` cria a instância com `renderer: "canvas"`;
  `NuvemChart.tsx` usa o `visualMap` contínuo (cor pelo Sharpe) com `hoverLink: false`, o
  clique por ponto e o modo `large` acima de 20.000 pontos; as cores vêm dos tokens por
  `cssVar()`.
- **Na pasta do artefato:** `backend/` e `frontend/` ao lado da SPEC, das ADRs e das
  evidências, como no Coletor. A pasta neutra (Opção D) fica para quando a segunda área existir.

## Consequências
- Bom, porque cada camada roda sozinha: `python -m montecarlo` gera figura e resultados sem
  tela; a API roda sem frontend; e `test_monte_carlo_bate_com_a_funcao` prova que o
  `POST /monte-carlo` devolve o mesmo Sharpe que `estressar_carteira()`.
- Bom, porque com 10.000 pontos o ECharts desenha em 221 ms e recolore em 189 ms; o
  Recharts, em 1.144 ms e 1.026 ms, e nele cada clique que marca a "Selecionada" é um redesenho.
- Bom, porque a casca já existe (rotas em `App.tsx`, abas em `Casca.tsx`).
- Ruim, porque são dois runtimes (Python e Node), duas pastas, CORS e um build.
- Ruim, porque a resposta do `/monte-carlo` é dominada pelo que não é a nuvem:
  `preparar_mercado()` (μ, Σ e r_f pelo `analyze()` da Sprint 2) custava 143 ms por chamada e
  a fronteira custa 453 ms na primeira; a nuvem são 8,8 ms, 3% da segunda chamada. Por isso os
  dois ficam em cache: com `_mercado_em_cache`, a segunda chamada cai de 279 ms para 142 ms.
- Ruim, porque a barra do Sharpe não marca o valor do ponto sob o mouse: com `hoverLink`
  ligado (padrão do ECharts, que redesenha a série a cada movimento) o hover com 10.000
  pontos custava 85,75 ms por movimento, mais de cinco frames; desligado, 0,67 ms.

### Impacto numérico
**API** (`tempos_api_adr0005.py`; medianas de 5 chamadas no processo):

| O quê | Tempo |
|---|---:|
| `estressar_carteira` (a nuvem; campo `tempo_ms`) | 8,8 ms |
| `preparar_mercado` (roda a cada `POST`) | 143 ms |
| fronteira fora do cache (SLSQP, 50 pontos com piso) | 453 ms |
| `POST /monte-carlo`, 1ª chamada (fronteira fora do cache) | 702 ms |
| `POST /monte-carlo`, 2ª chamada (fronteira em cache) | 279 ms |
| `POST /monte-carlo` com n = 1 (o que não depende da nuvem) | 291 ms |
| `GET /performance` (histórico inteiro das 10 séries) | 77 ms |

Pela rede (`httpx`, fronteira em cache): `POST /monte-carlo` 359 ms (`tempo_ms` 10,2 ms);
`GET /performance` 51 ms. O motor é 3% da segunda chamada; o resto é custo fixo.

**Desenho** (`render_adr0005.mjs`; a mesma nuvem da API nas três bibliotecas; hover = média
por movimento real do mouse, já descontada a linha-base do CDP de 16,61 ms):

| Pontos | Biblioteca | Primeiro desenho | Um hover | Tarefas > 50 ms | Recolorir tudo |
|---:|---|---:|---:|---:|---:|
| 1.000 | ECharts canvas (decisão) | 38 ms | 0,10 ms | 0 | 36 ms |
| 1.000 | ECharts svg | 57 ms | 0,46 ms | 0 | 53 ms |
| 1.000 | Recharts 2.15 (Opção B) | 160 ms | 0,00 ms | 0 | 124 ms |
| 10.000 | ECharts canvas, `hoverLink` padrão | 221 ms | 85,75 ms | 60 (5.303 ms) | 189 ms |
| 10.000 | ECharts canvas, `hoverLink: false` (decisão) | 185 ms | 0,67 ms | 0 | 157 ms |
| 10.000 | ECharts svg | 297 ms | 76,18 ms | 58 (5.287 ms) | 328 ms |
| 10.000 | Recharts 2.15 (Opção B) | 1.144 ms | 44,29 ms | 0 | 1.026 ms |

Com 10.000 pontos, o Recharts leva 5,2× o ECharts canvas no primeiro desenho e 5,4× para
recolorir (20.053 nós no SVG, um `<Cell>` por ponto); trocar o renderer do ECharts para svg
muda 1,3× e 1,7×. O hover era o único critério em que o Recharts ganhava, e só com o
`hoverLink` ligado; desligado, o canvas responde em 0,67 ms.

### Quando revisar
- O fato: uma segunda área (Cliente ou Acompanhamento) ganha tela. A plataforma sai da pasta
  do artefato (Opção D). Mecanismo: `Casca.tsx::ABAS` tem só as duas abas da área Carteira e
  `App.tsx` as duas rotas; a terceira aba é o sinal (conferência manual, não há teste).
- O fato: a Sprint 5 exigir Streamlit para o simulador. O pacote importa sem FastAPI:
  `grep -L fastapi backend/montecarlo/*.py` lista todos os módulos menos `api.py`
  (conferência manual, reproduzível), e `test_monte_carlo_bate_com_a_funcao` garante que a
  API não tem lógica própria.
- O fato: o gestor precisar de mais de 20.000 variações com cor. O ECharts entra no modo
  `large` e a nuvem fica numa cor só. Mecanismo: `NuvemChart.tsx::LIMIAR_LARGE` e o aviso no
  rodapé do gráfico ("acima de 20.000 variações a nuvem fica numa cor só").
- O fato: o hover ou o "Gerar fronteira" ficarem lentos na máquina do gestor. Mecanismo:
  `render_adr0005.mjs` e `tempos_api_adr0005.py` reproduzem as duas tabelas (manuais; o que
  sobrou de custo fixo é a fronteira na primeira chamada e a serialização de 1,8 MB);
  `tests/test_api.py::test_monte_carlo_carteira_oficial` prende só `tempo_ms < 10_000`.

## Confirmação
`backend/montecarlo/api.py` (`app`, `MonteCarloRequest`, `_erro_do_dominio`,
`STATUS_POR_CODIGO`, `_fronteira_em_cache`, formato colunar em `monte_carlo()`);
`backend/montecarlo/erros.py::MotorErro`; `backend/pyproject.toml` e `requirements.txt`;
`backend/montecarlo/__main__.py`; `frontend/package.json` (react 19, echarts 6,
react-router-dom 7, vite 8); `frontend/src/hooks/useECharts.ts` (`renderer: "canvas"`);
`frontend/src/components/NuvemChart.tsx` (`visualMap`, `LIMIAR_LARGE`, clique por ponto),
`Casca.tsx` (abas) e `Estado.tsx` (o `code` na tela); `frontend/src/App.tsx` (rotas). Testes:
`tests/test_api.py::test_monte_carlo_bate_com_a_funcao`, `::test_monte_carlo_carteira_oficial`,
`::test_monte_carlo_ativo_desconhecido`, `::test_monte_carlo_parametros_invalidos`.
Evidência: `docs/evidence/tempos_api_adr0005.py` e `docs/evidence/render_adr0005.mjs`.
Capturas: `docs/figures/tela-monte-carlo*.png` (4) e `tela-performance.png`.

## Prós e contras das opções
### Opção A: FastAPI + React/Vite + ECharts em canvas, na pasta do artefato
- Bom, porque reaproveita a stack do grupo, desenha e recolore 10.000 pontos em 0,2 s e cada
  camada é testável sozinha.
- Ruim, porque exige dois runtimes, e a barra do Sharpe não acompanha o mouse (com ela
  acompanhando, o hover custa 85,75 ms).
### Opção B: Recharts (SVG)
- Bom, porque é a biblioteca do Coletor, declarativa e tipada em React; com 1.000 pontos
  desenha em 160 ms, e com 10.000 o hover é o mais barato das três (44,29 ms, sem tarefa
  longa), porque só o React re-renderiza.
- Ruim, porque não tem escala de cor contínua (um `<Cell>` por ponto, 20.053 nós no SVG) e
  cada redesenho com 10.000 pontos leva 1,0 s: marcar a "Selecionada" seria um segundo de espera.
### Opção C: Streamlit
- Bom, porque um não programador mexe num slider e vê a nuvem em segundos; uma linguagem só,
  sem Node, build, CORS nem duas pastas; o pacote `montecarlo` entraria sem mudança.
- Ruim, porque cada clique que muda a tela (escolher um ponto e ver os pesos) é uma nova
  execução do script no servidor, não um evento no navegador, e a casca com abas e rotas
  para as três áreas do Escopo não é o modelo do Streamlit.
### Opção D: pasta neutra na raiz
- Bom, porque a plataforma deixa de ser "de um artefato", que é o estado final certo.
- Ruim, porque o grupo ainda não decidiu a estrutura das outras áreas: mover agora é mover
  duas vezes.

## Mais informações
[SPEC §2, §4.7, §4.9, §4.10 e §7](../../SPEC.md).
[ADR 0006](0006-identidade-visual-do-btg-com-tokens-inter-e-logo-oficial.md) (identidade
visual). [ADR 0008](0008-fronteira-de-markowitz-na-tela-com-piso-por-ativo-selecionado.md)
(cache da fronteira). [ADR 0003](0003-dez-mil-carteiras-vetorizadas-com-einsum.md) (tempo do
motor). Evidência: [tempos da API](../evidence/tempos_api_adr0005.py),
[desenho](../evidence/render_adr0005.mjs). Coletor da Sprint 1:
`../../../../Sprint 01/Artefatos/Coletor e Processador de Dados de Mercado/` (`backend/market_data_pipeline/api.py`,
`frontend/package.json`). Escopo do projeto (06/11/2026), §5: documento do grupo, não
versionado nesta pasta. O barema desta sprint aceita notebook ou módulo `.py`: o pacote
`montecarlo` e `python -m montecarlo` atendem a isso sem a tela ([SPEC §6](../../SPEC.md)).

Histórico: a primeira versão desta ADR citava 521 ms de resposta, 6 ms de simulação, JSON de
2,61 MB contra 4,05 MB e um endpoint de cenários de Cholesky de 774 ms; os cenários e os
regimes de covariância saíram do artefato na SPEC 1.7, e os tempos foram remedidos pelos
dois scripts desta versão.
