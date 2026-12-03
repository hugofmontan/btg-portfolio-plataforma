# Motor de Simulação de Monte Carlo e base da plataforma

Artefato da Sprint 3 · Grupo 4 · Inteli × BTG Pactual · Responsável: Hugo Montan.

> **Repositório público.** Esta cópia traz a plataforma (backend, frontend, demo de clientes fictícios,
> docs e SPEC) sem a base de dados do parceiro: as planilhas `backend/data/base_dados_inteli*.xlsx`
> têm séries da Bloomberg cedidas pelo BTG para uso acadêmico e não são redistribuídas. Para rodar, ponha
> a planilha em `backend/data/base_dados_inteli.xlsx`; sem ela a API e a maior parte dos testes não sobem.
> Os pacotes das sprints anteriores do grupo estão em [`vendor/`](vendor/README.md). A chave da OpenAI do
> assistente vai em `backend/.env` (`OPENAI_API_KEY`), que não é versionado.

Um motor que parte de uma **carteira informada** pelo gestor (um peso por classe da base do
BTG) e sorteia 10.000 variações dos pesos dela, mapeando o espaço risco × retorno em volta
da carteira, dentro de uma plataforma web (backend FastAPI + frontend React) na identidade
do BTG. A nuvem mostra ao gestor quanto risco e retorno mudam quando a alocação se
move, e por que a melhor carteira sorteada **não** é a ótima.

- [SPEC.md](SPEC.md): especificação escrita antes do código, com plano de testes.
- [docs/leitura_nuvem.md](docs/leitura_nuvem.md): leitura analítica da nuvem.
- [docs/evidence/resultados_oficiais.md](docs/evidence/resultados_oficiais.md) e
  [docs/figures/nuvem.png](docs/figures/nuvem.png): evidência gerada pela linha de comando.
- [docs/adr/](docs/adr/): ADRs 0001 a 0010.

**Revisão 26/11/2026.** O BTG mandou a base com **12 séries** (as 10 da S3 mais **IDA IPCA** e
**IDA DI**, crédito privado) e a tabela de classes dele. Decisões do responsável: todas as 12
entram na simulação (IHFA e IRF-M voltam; `NAO_SIMULAVEIS` vazio) e o retorno do IDA IPCA é
dividido por 0,85 (gross-up: ativos isentos comparados na mesma base, instrução do BTG). Os
perfis P1–P5 passam a usar IDA DI (crédito CDI+), IDA IPCA (crédito IPCA+) e IHFA (Retorno
absoluto). A janela derivada vai a 30/01/2015–18/11/2026 (2.928 retornos) e a evidência foi
regenerada (piso de 5%: com 12 séries a 8,33%, o piso padrão de 10% deixaria só a carteira
informada viável). Detalhes: SPEC §4.1, §4.13 e §5.3; seções "Revisão 26/11/2026" das ADRs
0001 e 0009 e de `docs/leitura_nuvem.md`. A base da S3 fica em
`backend/data/base_dados_inteli_S3.xlsx` só para consulta; nada a lê.

## Como rodar

Pré-requisitos: Python ≥ 3.11 e Node ≥ 20. Nada usa a rede; a base do parceiro fica em
`backend/data/base_dados_inteli.xlsx` (não vem neste repositório, ver o aviso acima).

**Backend (API e testes)**

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate            # Windows; no macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt   # instala o Coletor (S1), o risk_return (S2) e o otimizador (S3) de vendor/ em modo editável
pytest -q                         # 230 testes
uvicorn montecarlo.api:app --reload --port 8000
```

A API fica em `http://127.0.0.1:8000`, com a documentação OpenAPI em `/docs`. A CAL, que entrou em
26/11/2026 pelo pacote `cal` da Sprint 4, saiu do projeto em 03/12/2026 (ADR 0010): a API não depende
mais desse pacote.

**Frontend (plataforma)**

```bash
cd frontend
npm install
npm run dev                       # http://127.0.0.1:5173
```

O frontend lê `VITE_API_URL` (padrão `http://127.0.0.1:8000`; ver `.env.example`).

**Evidência sem o frontend**

```bash
cd backend
python -m montecarlo --saida ../docs
```

Gera `docs/figures/nuvem.png` e `docs/evidence/resultados_oficiais.md` (janela completa,
carteira oficial de pesos iguais nas 12 séries simuláveis estressada em ±5 p.p. com o piso
de 5% (`--peso-minimo`; a tela usa 10%), a fronteira com piso, os perfis do BTG, n = 10.000,
semente 42, mais a exploração do espaço inteiro como referência). O teste
`tests/test_evidencia.py` confere que a evidência versionada é igual à gerada.

## O que a plataforma faz

**Tela Monte Carlo** (`/carteira/monte-carlo`), o básico em três colunas: a **tabela de
pesos** da carteira informada, agrupada nas classes do BTG com subtotal (soma 100%, de 2 a 20 séries com peso), o **gráfico** com a
nuvem das variações colorida pelo Sharpe, a **fronteira eficiente de Markowitz** (SLSQP com
piso de 10% em cada ativo selecionado, sobre os ativos com peso; variância mínima e máximo
Sharpe marcados), a borda da nuvem tracejada, a carteira informada (anel) e a melhor variação ("não
é a ótima"), e a **carteira selecionada**: ao clicar num ponto da nuvem ou da fronteira, os
pesos dele e a diferença para a informada. Abaixo do gráfico, a distância da carteira até a
fronteira (+X p.p. de retorno no mesmo risco; −Y p.p. de volatilidade no mesmo retorno).
Amplitude do estresse, piso por ativo,
n e semente ficam em "Opções avançadas".

**Tela Performance dos ativos** (`/carteira/performance`): base 100 de cada série da base
com seletor de período, escala log e tabela ordenável com retorno acumulado, anualizado,
volatilidade, Sharpe e drawdown máximo. Avisa as séries sem valor novo.

A casca é a base da plataforma: header no azul BTG com o logo oficial e as abas de
navegação. As áreas **Cliente** e **Acompanhamento** do Escopo entram como abas nas próximas
sprints.

## Interfaces

**Pacote `montecarlo`** (todas com docstring)

| Função | O que faz |
|---|---|
| `dados.carregar_precos(caminho=None)` | Preços das 12 séries nos pregões da B3 (calendário do Coletor) |
| `dados.janela_completa(precos)` | Janela em que todas as séries simuláveis têm dados completos (30/01/2015 a 18/11/2026), derivada da base |
| `dados.retornos_periodo(precos, inicio, fim, ativos=None)` | Retornos diários do período, sem NaN; IDA IPCA com gross-up (÷ 0,85, `GROSS_UP`) |
| `mercado.preparar_mercado(ativos=None)` | μ, Σ (via `analyze()` da Sprint 2), r_f e diagnóstico da janela completa |
| `estresse.estressar_carteira(pesos_base, mu, cov, rf, n=10000, amplitude=0.05, semente=42)` | A nuvem de variações da carteira informada: `retorno`, `volatilidade`, `sharpe` e um peso por ativo (ADR 0007) |
| `estresse.resumo_estresse(nuvem, pesos_base, mu, cov, rf, pisos=None)` | Métricas da informada, percentis das variações, frações, pesos zerados ou no piso e desvio médio |
| `fronteira.fronteira_markowitz(mu, cov, rf, n_pontos=50, pisos=None)` · `fronteira.comparar_com_fronteira(...)` | A fronteira de Markowitz por SLSQP com piso por ativo, conferida contra o `otimizar()` do Otimizador (ADR 0008), e a distância da carteira até ela |
| `perfis.carteira_do_perfil("P3")` · `perfis.perfil_mais_proximo(vol)` · `perfis.pisos_por_ativo(pesos, 0.10)` | Classes e perfis P1–P5 do BTG Portfolio Solutions (ADR 0009) e os pisos da fronteira |
| `motor.simular_carteiras(mu, cov, rf, n=10000, alpha=1.0, semente=42)` | Exploração de referência: nuvem Dirichlet sobre o espaço inteiro (ADR 0002) |
| `regiao.borda_eficiente(nuvem, faixas=40)` · `regiao.melhor_sorteada(nuvem)` · `regiao.ativos_isolados(mu, cov, rf)` | Descrição da nuvem |
| `performance.desempenho(precos, inicio=None, fim=None)` | Métricas e base 100 por série |
| `leitura.texto_leitura(...)` · `figura.figura_nuvem(...)` | Leitura em texto e figura da evidência |

**API** (`backend/montecarlo/api.py`)

| Endpoint | Entrada | Saída |
|---|---|---|
| `GET /series` | — | as 12 séries com papel (`classe`, `classe_e_rf`, `fia`, `referencia`), se é simulável, ticker e último valor novo |
| `GET /perfis` | — | classes do BTG, classe de cada série, perfis P1–P5 com carteira-modelo, alvos (só na API) e r_f |
| `GET /correlacao` | — | correlação dos retornos diários das 12 séries simuláveis na janela comum (a mesma Σ do motor), para o painel CORR da tela 2.1 Mercado |
| `GET /janela` | — | a janela completa das séries simuláveis, derivada da base |
| `GET /performance?inicio&fim` | período opcional | métricas e base 100 por série |
| `POST /monte-carlo` | `pesos` (carteira informada, decimais somando 1), `amplitude` (0,05 = ±5 p.p.), `peso_minimo` (piso por ativo selecionado, 0,1 = 10%), `n`, `semente` | carteira informada, resumo do estresse, fronteira de Markowitz (50 pontos, variância mínima, máximo Sharpe, comparação), nuvem (colunar), borda, melhor sorteada, ativos isolados, diagnóstico, leitura, tempo |

Erros do domínio voltam como `{code, message, details}` (SPEC §4.10).

## Estrutura

```
SPEC.md                                   especificação (antes do código)
README.md                                 este arquivo
docs/adr/0000-template.md … 0010-*.md     decisões (todas de Hugo Montan)
docs/leitura_nuvem.md                     leitura analítica
docs/evidence/resultados_oficiais.md      números oficiais gerados pela CLI
docs/figures/nuvem.png                    figura da nuvem
backend/
  data/base_dados_inteli.xlsx             base do parceiro (12 séries, 26/11/2026); _S3.xlsx = a anterior, só consulta
  montecarlo/
    dados.py        carga da base, pregões da B3, retornos por período       (ADR 0001)
    entrada.py      validação de μ, Σ, r_f e parâmetros                     (SPEC §4.10)
    estresse.py     estressar_carteira(): ruído nos pesos da carteira informada (ADR 0007)
    fronteira.py    fronteira_markowitz(): SLSQP com piso por ativo selecionado      (ADR 0008)
    perfis.py       classes e perfis P1-P5 do BTG, pisos_por_ativo()            (ADR 0009)
    motor.py        simular_carteiras(): Dirichlet + einsum (referência)      (ADRs 0002, 0003)
    regiao.py       borda eficiente, melhor sorteada, ativos isolados        (ADR 0004)
    mercado.py      μ, Σ e r_f da janela completa, com diagnóstico de Σ      (ADR 0001)
    performance.py  métricas e base 100 por série                            (SPEC §4.6)
    leitura.py      texto da leitura a partir dos números
    figura.py       figura da evidência (Matplotlib)
    api.py          FastAPI                                                  (ADR 0005)
    __main__.py     linha de comando da evidência
  tests/            230 testes (pytest)
docs/figures/tela-*.png                   capturas das telas
frontend/                                 React 19 + Vite + TypeScript + ECharts (ADR 0005)
  src/styles/tokens.css, src/tema.ts      identidade visual                 (ADR 0006)
  src/api.ts, types.ts, format.ts         cliente da API, tipos, formatação com vírgula
  src/parametros.ts                       formulário e validação da tela de Monte Carlo
  src/components/Casca.tsx                casca: header com logo e abas
  public/logo-btg.png                     logo oficial com fundo transparente
  src/components/PainelControle.tsx, NuvemChart.tsx, CarteiraSelecionada.tsx
  src/components/PerformanceChart.tsx, TabelaMetricas.tsx, Estado.tsx
  src/components/CALChart.tsx             gráfico da CAL (séries, fronteira, reta, Tangente, PMV, P1-P5)
  src/pages/MonteCarlo.tsx                tela de Monte Carlo
  src/pages/Performance.tsx               tela de performance
  src/pages/CAL.tsx                       tela da CAL (ADR 0010)
  src/clientes/CarteiraOtima.tsx, apiCal.ts   bloco "Carteira ótima pelo perfil" na página do cliente
```

Capturas das telas (Chrome 1440×1000, API local):

| Monte Carlo (carteira informada, ±5 p.p.) | Ponto selecionado: pesos | Performance |
|---|---|---|
| ![](docs/figures/tela-monte-carlo.png) | ![](docs/figures/tela-monte-carlo-selecionada.png) | ![](docs/figures/tela-performance.png) |

| Estado inicial (carteira vazia) | Opções avançadas abertas | CAL (P3 escolhido) |
|---|---|---|
| ![](docs/figures/tela-monte-carlo-vazia.png) | ![](docs/figures/tela-monte-carlo-avancado.png) | ![](docs/figures/tela-cal.png) |

## Mapa do barema

| O que o barema pede | Onde está |
|---|---|
| 10.000 carteiras com pesos aleatórios normalizados | `estresse.py::estressar_carteira` (tela) e `motor.py::simular_carteiras` (referência) · `tests/test_estresse.py` · `tests/test_motor.py::test_pesos_nao_negativos_e_somam_1` |
| Retorno, volatilidade e Sharpe corretos por carteira | `motor.py::metricas_carteiras` · testes contra laço em Python puro e fórmula de 2 ativos · caso oficial em `tests/test_caso_oficial.py` |
| 2 a 20 ativos, 10.000 simulações em menos de 10 s, vetorizado | `entrada.py` (limites) · `tests/test_motor.py::test_vinte_ativos_em_menos_de_dez_segundos` (20 ms) |
| Dispersão legível, cor por Sharpe, região eficiente | `docs/figures/nuvem.png` · tela de Monte Carlo · `regiao.py::borda_eficiente` |
| Leitura escrita e por que a simulação não substitui a otimização | `docs/leitura_nuvem.md` · `leitura.py` · convergência 0,5826 → 0,6289 contra 0,6647 do ótimo |
| Integrado às funções da Sprint 2 | `mercado.py` chama `risk_return.analyze()`; `dados.py` usa o calendário da B3 do Coletor |
| SPEC antes de codar, README, docstrings | `SPEC.md` (primeiro commit do artefato) · este README · docstrings em `montecarlo/` |
| ADRs individuais | `docs/adr/0001` a `0009`, autor e commits de Hugo Montan |

## Alertas do `analyze()` da Sprint 2

O `analyze()` emite alertas de revisão pensados para ações da B3 (ticker sem `.SA`, eixo
comum dos histogramas, correlação de Spearman). Com a base do BTG eles aparecem em
`diagnostico.alertas_s2`, mas não bloqueiam nada: μ e Σ são calculados do mesmo jeito. A
tela mostra esses alertas num bloco colapsado.

## Passagem para as próximas sprints

- **Otimizador (Sprint 3) e Sprint 4:** este artefato confere a sua fronteira contra o
  `otimizar()` do Otimizador nos testes (sem piso os números coincidem); a nuvem tem o formato combinado (`retorno`, `volatilidade`,
  `sharpe` + um peso por ativo) e entra em `grafico_final(resultado, nuvem)` quando os
  universos coincidirem.
- **Simulador com LLM (Sprint 5):** `estressar_carteira()` e `texto_leitura()` são a fonte
  dos números; a LLM escreve a narrativa.
- **Áreas Cliente e Acompanhamento:** cada área vira uma aba em `Casca.tsx` (lista `ABAS`)
  e uma rota em `App.tsx`.

## Limitações

- A nuvem não é a fronteira: mesmo com 100.000 sorteios sobre o espaço inteiro o Sharpe
  máximo (0,7821 na base de 12 séries) fica abaixo do ótimo (1,2960, com 89,7% em IDA DI); a
  nuvem de estresse é local à carteira. Na base da S3 eram 0,6289 contra 0,6647.
- O ruído aditivo trunca pesos em zero (20,31% com ±10 p.p. em pesos de 8,33%, sem piso) e desloca a
  média dos pesos pequenos; a tela mostra e avisa (ADR 0007).
- Com 12 séries a 8,33% cada, o piso padrão de 10% (ADR 0008) vale 8,33% em todas e soma 100%:
  a nuvem e a fronteira viram a própria carteira informada. A API responde; a evidência usa 5%.
- As carteiras-modelo P1–P5 na base nova ficam 0,6 a 1,2 p.p. acima da volatilidade esperada
  pelo BTG; o "perfil mais próximo" das carteiras-modelo P2–P4 cai no perfil seguinte.
- A janela de análise (30/01/2015 a 18/11/2026) é derivada da completude dos dados; quando a
  base for atualizada, ela muda e os números oficiais precisam ser regenerados.
- O BTG ALPHA é um FIA (renda variável Brasil), não o FOF (ADR 0001, corrigida em 18/11).
- μ e Σ são da janela inteira (2015–2026); não há outros regimes nesta versão.
- IHFA e BTG ALPHA estão sem valor novo na base desde 18/11/2026.
- O Otimizador usa outro universo (7 classes); a nuvem só entra no gráfico dele com os
  mesmos ativos.
