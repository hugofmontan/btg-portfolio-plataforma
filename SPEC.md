# SPEC — Motor de Simulação de Monte Carlo e base da plataforma

Artefato da Sprint 3 · Grupo 4 · Inteli × BTG Pactual · Responsável: Hugo Montan.
Escrita antes do código: o histórico do repositório mostra o commit desta SPEC antes de
qualquer `.py` ou `.tsx` do artefato.

### Histórico de versões

| Versão | Data | O que mudou |
|---|---|---|
| 1.13 | 2026-12-03 | **Clientes como lista de escolha (03/12/2026):** a pedido do responsável, as áreas da barra passam a se chamar **Clientes** e **Simulação carteiras**, e a 1.1 Carteira de clientes troca os cartões grandes pela versão "A · Lista" do artifact de propostas (uma versão integradora, com risco × retorno entre clientes, foi recusada): uma linha por cliente com o retorno recente da carteira de hoje em 1 mês, 3 meses, no ano, 12 e 24 meses e a diferença para o CDI embaixo, a linha do CDI fixa como régua, a base 100 de 12 meses contra o CDI e os alertas; clicar na linha põe o cliente em sessão, "Abrir ficha" leva à 1.2, o cabeçalho ordena. Backend: `GET /clientes` ganha `recente` por cliente (`demo_clientes/performance.recente_da_carteira`, testado contra a conta à mão). Na 2.2, botão "Exemplo": carteira P4 com fronteira suave (um só ativo de caixa, IBOV no lugar do S&P BRL) |
| 1.12 | 2026-12-03 | **Área 2. Carteira em tela de terminal (03/12/2026):** proposta aprovada pelo responsável. As telas ficam em tela cheia, sem rolagem a partir de 1.100 px, com painéis de código curto (`components/Painel.tsx`, `styles/painel.css`). **2.1 Mercado** (antes "Performance dos ativos"): base 100 compacto (escala log por padrão, período desde 2015), tabela de métricas densa e ordenável, risco × retorno e a correlação dos retornos diários (rota nova `GET /correlacao`, a mesma Σ do motor); clicar numa série a destaca nos quatro painéis. **2.2 Monte Carlo:** carteira (com as sugeridas) \| nuvem enquadrada na própria nuvem, com "Fronteira inteira" para abrir a fronteira toda \| carteira selecionada + painel novo de estresse (percentis P5/P50/P95, frações e distância à fronteira) |
| 1.11 | 2026-12-03 | **CAL fora do projeto (03/12/2026):** a pedido do responsável ("não quero cal"), saem `montecarlo/cal.py`, as rotas `/cal`, `tests/test_cal.py`, a tela `/carteira/cal` e o alerta `desvio_otima` da demo de clientes; a API deixa de depender do pacote `cal` da Sprint 4. A seção 4.14 fica como registro histórico (ADR 0010, superada) |
| 1.10 | 2026-11-26 | **CAL na plataforma (26/11/2026):** o pacote `cal` do artefato da Sprint 4 entra como dependência (`pip install -e`) e `montecarlo/cal.py` o roda sobre a mesma base, anualizando (× 252, × √252); rotas `GET /cal`, `GET /cal/perfil/{id}` e `POST /cal/desvio`; a carteira ótima de um perfil é a mistura de Tobin y·Tangente + (1 − y)·CDI na vol-alvo (decisão do responsável), com a alternativa sem alavancagem e a fronteira com piso da S3 só como comparação; tela `/carteira/cal` com três blocos e bloco "Carteira ótima pelo perfil" na página do cliente (seção 4.14, ADR 0010); 230 testes |
| 1.9 | 2026-11-26 | **Revisão 26/11/2026:** base nova do BTG com **12 séries** (as 10 da S3 mais IDA IPCA e IDA DI, crédito privado) e a tabela de classes do parceiro; **todas as 12 entram na simulação** (`NAO_SIMULAVEIS` vazio; IHFA e IRF-M voltam), decisão do responsável; **gross-up** do IDA IPCA (retorno diário ÷ 0,85, instrução do BTG) em `retornos_periodo`; perfis P1–P5 mapeados em IDA DI (crédito CDI+), IDA IPCA (crédito IPCA+) e IHFA (Retorno absoluto); janela derivada passa a 30/01/2015–18/11/2026 (2.928 retornos); caso oficial e evidência recalculados (seção 5.3); a evidência usa piso de 5% porque 12 × mín(10%, 8,33%) = 100%; 203 testes |
| 1.0 | 2026-11-18 | Primeira versão, antes da implementação. Números da seção 5.3 vêm da exploração da base com o calendário da B3 e o `analyze()` da Sprint 2 |
| 1.1 | 2026-11-18 | Valores da seção 5.3 confirmados pelo código (`tests/test_caso_oficial.py`); tamanho real do JSON colunar (−35%, não "um terço"); tempos medidos da API; 177 testes |
| 1.8 | 2026-11-19 | Botões P1–P5 saem da tela a pedido do responsável: as carteiras-modelo do BTG ficam só em `GET /perfis` e em `perfis.carteira_do_perfil()`; a tabela continua agrupada por classe |
| 1.7 | 2026-11-18 | Regimes de covariância e cenários de Cholesky saem do artefato (decisão do responsável: o produto avalia a carteira na janela completa; cenários ficam para a Sprint 5): `regimes.py` vira `mercado.py` (`preparar_mercado()`), `cenarios.py`, `/regimes` e `/cenarios` apagados, `regime` sai do `/monte-carlo`; ADRs 0005 e 0006 retiradas e as seguintes renumeradas (0007→0005 … 0011→0009); seções 4.6 e 4.7 retiradas e as seguintes renumeradas; 159 testes |
| 1.6 | 2026-11-18 | IRF-M sai da simulação (8 séries simuláveis); BTG ALPHA é um **FIA** (renda variável), não o FOF; fronteira com **piso por ativo selecionado** (10% por padrão, `peso_minimo` na API e em "Opções avançadas"), sem teto, por SLSQP próprio conferido contra o `otimizar()` do Otimizador, e a nuvem projetada no mesmo conjunto viável (ADR 0008); classes e perfis P1–P5 do BTG Portfolio Solutions na tela e em `GET /perfis` (ADR 0009); valores da seção 5.3 recalculados; 212 testes |
| 1.5 | 2026-11-18 | Fronteira de Markowitz na tela por cima da nuvem, via `otimizar()` do Otimizador do grupo, sobre os ativos com peso (ADR 0008); `/monte-carlo` devolve `fronteira`, `variancia_minima`, `maximo_sharpe` e `comparacao_fronteira`; pacote `otimizador` no `requirements.txt` |
| 1.4 | 2026-11-18 | Tela de Monte Carlo simplificada a pedido do responsável: tabela de pesos, fronteira eficiente aproximada e pesos da carteira clicada; amplitude, regime, n e semente em "Opções avançadas"; comparação de regimes, diagnóstico, leitura e gaveta de cenários saem da tela (continuam na API e na CLI); sem mudança no backend |
| 1.3 | 2026-11-18 | A nuvem passa a partir de uma carteira informada: `estressar_carteira()` com ruído aditivo nos pesos e amplitude em p.p. (ADR 0007); a Dirichlet da ADR 0002 fica como exploração de referência; `/monte-carlo` recebe `pesos` e `amplitude` e devolve `carteira_base` e `estresse`; editor de carteira na tela; caso oficial do estresse na seção 5.3 |
| 1.2 | 2026-11-18 | IHFA sai da simulação (fica na performance); janela derivada da completude dos dados (`janela_completa()`, 30/01/2015 a 10/11/2026, 2.922 retornos); alerta `poucos_pregoes` com 10 × k; valores da seção 5.3 recalculados e confirmados; header com o logo do BTG e abas; 177 testes |

## 1. Problema

O BTG oferece aos clientes de wealth um **fundo de fundos (FOF)** administrado pela própria
casa. O gestor decide quanto do fundo vai para cada classe de ativo. A base que o parceiro
entregou (`Base Dados Inteli.xlsx`, dados Bloomberg) tem as séries diárias dessas classes e a
cota de um fundo de ações de gestão ativa da casa (BTG ALPHA, um FIA). O material do BTG
Portfolio Solutions (nov/2026) define as classes e cinco perfis de alocação (seção 4.13).

Antes de otimizar, o gestor precisa **enxergar o espaço de possibilidades**:

1. Com as mesmas classes, quanto o risco e o retorno mudam só pela escolha dos pesos?
2. Onde ficam as melhores combinações, e por que a melhor carteira sorteada **não** é a ótima?

Ele também precisa ver como cada classe e o FIA da casa se comportaram ao longo do tempo.

Até aqui o grupo só tinha módulos Python e planilhas. O Escopo do projeto (06/11/2026) decidiu
por um **web app próprio** com três áreas: Cliente, Carteira e Acompanhamento. Esta entrega
começa esse web app pela área Carteira.

## 2. Solução

Um backend Python com API FastAPI e um frontend React, na identidade visual do BTG:

- **Motor de Monte Carlo:** parte de uma **carteira informada** pelo gestor (um peso por
  série, somando 100%) e sorteia 10.000 variações dos pesos dela, com ruído de amplitude
  escolhida em pontos percentuais, truncado em zero e renormalizado; calcula retorno,
  volatilidade e Índice de Sharpe de cada variação, de forma vetorizada. Aceita de 2 a 20
  ativos com peso e roda em milissegundos. A exploração do espaço inteiro (Dirichlet) fica
  como referência na evidência.
- **Fronteira de Markowitz:** por cima da nuvem, a fronteira eficiente verdadeira, resolvida
  por SLSQP com a regra de alocação do gestor (**mínimo de 10% em todo ativo selecionado**,
  sem teto) sobre os ativos com peso na carteira, com a nuvem projetada no mesmo conjunto
  viável, conferida contra o Otimizador do grupo, e a distância da carteira informada até
  ela (ganho de retorno no mesmo risco; redução de risco no mesmo retorno).
- **Classes e perfis do BTG:** as séries agrupadas nas classes do BTG Portfolio Solutions,
  os perfis P1–P5 como carteiras-modelo na API. A tela fica só com os ativos: nenhum alvo de
  perfil no gráfico (18/11/2026) nem botão de perfil na tabela (19/11/2026), a pedido do
  responsável.
- **Performance dos ativos:** retorno acumulado, retorno anualizado, volatilidade, Sharpe e
  drawdown máximo de cada série da base.
- **Plataforma:** casca do web app na identidade do BTG (logo e header no azul da marca),
  com a área Carteira do Escopo: as telas "Performance dos ativos" e "Monte Carlo" (tabela
  de pesos, fronteira e pesos da carteira clicada: o básico, por decisão do responsável). As
  áreas Cliente e Acompanhamento entram nas próximas sprints.

Monte Carlo aqui é **argumento visual, não otimização**. A otimização formal é do Otimizador
(Sprint 3) e da Sprint 4.

## 3. Histórias de usuário

**Gestor do FOF**

1. Como gestor, quero informar a carteira do FOF (um peso por classe, somando 100%) e ver a
   nuvem das 10.000 variações dos pesos dela no plano risco × retorno, colorida pelo Sharpe,
   para entender quanto risco e retorno mudam quando a alocação se move.
1b. Como gestor, quero escolher a amplitude do estresse em pontos percentuais e ver a faixa
    (P5–P95) de risco, retorno e Sharpe das variações, para saber quão robusta é a carteira.
2. Como gestor, quero ver onde fica a borda superior esquerda da nuvem, para saber em que
   região a fronteira eficiente vai se formar.
3. Como gestor, quero ver a melhor carteira sorteada marcada como "melhor entre as sorteadas,
   não a ótima", para não confundir a simulação com a otimização.
4. Como gestor, quero ver o BTG ALPHA (FIA) e cada classe isolada como pontos no gráfico,
   para comparar o fundo com as combinações possíveis.
4b. Como gestor, quero ver a tabela de pesos agrupada nas classes do BTG, para alocar na
    linguagem do produto.
5. Como gestor, quero clicar numa carteira da nuvem e ver os pesos dela e a diferença para a
   minha carteira, para saber o que mudar na alocação.
6. Como gestor, quero ver a performance de todas as séries da base em base 100, com tabela de
   métricas e seletor de período, para conhecer as classes antes de simular.
7. Como gestor, quero saber quando uma série parou de ser atualizada na base, para não ler um
   dado velho como atual.

**Especialista de alocação**

10. Como especialista, quero ver quantos pesos o ruído truncou em zero e quanto a média dos
    pesos se deslocou, para julgar se a amplitude escolhida faz sentido para esta carteira.
11. Como especialista, quero repetir uma simulação com a mesma semente, para que o número
    discutido numa reunião seja o mesmo depois.

**Equipe e próximas sprints**

12. Como membro da equipe, quero a nuvem no formato combinado com o Otimizador (`retorno`,
    `volatilidade`, `sharpe` e um peso por ativo), para que ela entre no `grafico_final()`
    dele quando os universos coincidirem.
13. Como membro da equipe, quero o motor separado da API e da tela, para reaproveitá-lo no
    simulador da Sprint 5.
14. Como avaliador, quero gerar a figura da nuvem e a leitura por linha de comando, sem subir
    o frontend.

## 4. Decisões de implementação

### 4.1 Base de dados (ADR 0001)

- **Fonte:** `Base Dados Inteli.xlsx`, aba "Valores", versionada em
  `backend/data/base_dados_inteli.xlsx`. É o mesmo arquivo do Otimizador (SHA-256 idêntico).
  Nenhuma etapa usa a rede.
- **Séries da base (12), nesta ordem:** CDI, IRF-M, IMA-B5, IMA-B, IMA-B5+, IHFA, IBOV,
  S&P BRL, BTG ALPHA, BRL, IDA IPCA e IDA DI. Todas aparecem na tela de performance.
- **Séries simuláveis (12): todas.** Revisão 26/11/2026, decisão do responsável ("tudo") com a
  base nova do BTG: `NAO_SIMULAVEIS` fica vazio e o mecanismo (`papel` `referencia`, código
  `ativo_nao_simulavel`) continua no código para a próxima exclusão. Na S3 (18/11/2026) o
  universo era de 8 séries, sem o IHFA (índice de fundos multimercado: a classe Retorno
  absoluto do BTG, sem série alocável) e sem o IRF-M (prefixado, 0% estratégico nos perfis do
  BTG); os dois voltam como classes Retorno absoluto e Renda fixa pré-fixado.
  - **IDA IPCA e IDA DI** (índices Anbima de debêntures, crédito privado IPCA+ e CDI+) são as
    séries novas. **Gross-up (instrução do BTG, 26/11/2026):** o IDA IPCA é composto de ativos
    isentos de IR; para comparar na mesma base das séries tributadas, o retorno diário dele é
    dividido por 0,85 (`dados.GROSS_UP = {"IDA IPCA": 0.85}`), só em `retornos_periodo` (μ, Σ,
    nuvem e fronteira); os preços e a tela de performance seguem como vieram da base.
  - **CDI** é a classe Pós-fixado e também a taxa livre de risco do Sharpe;
  - **BTG ALPHA** é um **FIA** (fundo de ações de gestão ativa do BTG, classe Renda variável
    Brasil), confirmado pelo responsável; não é a cota do FOF, como a primeira versão desta
    SPEC supunha. Entra como ativo sorteável e aparece no gráfico com o selo "FIA".
- **Feriados:** a base repete o preço do dia anterior nos feriados da B3. Ficam só os pregões
  da B3, pelo calendário oficial do Coletor da Sprint 1 (`expected_sessions`).
- **Retorno diário:** Pₜ ÷ Pₜ₋₁ − 1, sobre os preços já filtrados. Vazio da Bloomberg
  (`#N/A N/A`) vira NaN.
- **Janela da simulação: derivada da completude dos dados, não digitada.**
  `janela_completa()` começa no primeiro pregão em que todas as séries simuláveis têm preço
  (30/01/2015, primeiro dia do S&P BRL; o IDA IPCA começa em 05/01/2015 e o IDA DI em
  02/01/2009, antes dele) e termina no último pregão em que todas ainda têm valor novo
  (18/11/2026 na base de 26/11/2026: IHFA e BTG ALPHA repetem o preço em 19/11). São 2.928
  retornos (02/02/2015 a 18/11/2026). Na base da S3 a janela ia até 10/11/2026 (2.922
  retornos). Quando a base for atualizada, a janela acompanha sozinha.
- **Performance:** cada série usa o próprio histórico, desde o primeiro preço até o último
  pregão da base (19/11/2026). A tela mostra a data do último valor novo de cada série.

### 4.2 Fórmulas

Com P = 252 pregões por ano, w o vetor de pesos e k o número de ativos:

| O quê | Fórmula |
|---|---|
| Retorno esperado de cada ativo | μᵢ = média dos retornos diários × P (ADR 0002 da Sprint 2) |
| Covariância | Σ = covariância amostral diária × P (ADR 0003 da Sprint 2) |
| Taxa livre de risco | r_f = média do retorno diário do CDI no período × P |
| Retorno da carteira | Rp = wᵀμ |
| Volatilidade da carteira | σp = √(wᵀΣw) |
| Índice de Sharpe | (Rp − r_f) ÷ σp; indefinido (NaN) se σp = 0 |
| Restrições | Σwᵢ = 1 e wᵢ ≥ 0 para todo i |

μ e Σ saem do `analyze()` da Sprint 2. Os alertas dele foram pensados para ações da B3
(ticker sem `.SA`, por exemplo). Com esta base eles aparecem, mas não bloqueiam nada. O README
explica cada um.

### 4.3 Estresse da carteira informada (ADR 0007) e exploração de referência (ADR 0002)

**Estresse da carteira informada (o que a tela faz):**

- O gestor informa a carteira: um peso por série simulável, ≥ 0, somando 1 (100%), com pelo
  menos 2 e no máximo 20 séries com peso > 0. A tela abre com a carteira vazia e obrigatória.
- Para cada uma das n variações: wᵢ = max(w₀ᵢ + εᵢ, 0), com εᵢ ~ N(0, amplitude²)
  independente por ativo, só nos ativos com w₀ᵢ > 0; depois w é dividido pela soma. Se todos
  os pesos forem truncados (amplitude muito maior que os pesos), a variação volta a ser w₀.
- **Amplitude** é o desvio-padrão do ruído em unidades de peso (0,05 = ±5 p.p.). Atalhos na
  tela: ±2, ±5 (padrão), ±10 e ±20 p.p. Máximo 1 (100 p.p.).
- **Ativos com 0% ficam fora** do sorteio: o estresse é sobre o que a carteira tem.
- **Semente padrão:** 42. Mesma semente e mesma carteira, mesma nuvem.
- **Efeitos colaterais medidos** (`resumo_estresse`): fração dos pesos truncados em zero (sem
  piso), fração dos pesos exatamente no piso (com o piso da seção 4.12), desvio médio
  |wᵢ − w₀ᵢ| e peso médio sorteado por ativo (que se desloca do informado para pesos
  pequenos). A tela avisa quando mais de 10% dos pesos vão a zero ou mais de 50% ficam no
  piso: a amplitude é alta para a carteira.
- **Resumo do estresse:** métricas da carteira informada; percentis 5, 50 e 95 de retorno,
  volatilidade e Sharpe das variações; fração com Sharpe maior que a informada; fração que a
  domina (menos risco e mais retorno).

**Exploração de referência (evidência e testes, não a tela):**

- Dirichlet(α, …, α) sobre todas as alocações, com α = 1 (uniforme no simplex); α < 1 favorece
  carteiras concentradas. É a nuvem da ADR 0002, usada para o argumento "nem sorteando o
  espaço inteiro a melhor sorteada chega à ótima" (seção 5.3) e mantida em
  `simular_carteiras()`.

### 4.4 Tamanho da simulação e vetorização (ADR 0003)

- **n = 10.000 por padrão**, como o barema pede. Aceita de 1 a 200.000.
- **Vetorizado:** `W` tem forma (n, k). Retornos = `W @ μ`. Variâncias =
  `einsum('ij,jk,ik->i', W, Σ, W)`. Nenhum laço em Python sobre as carteiras.
- **Desempenho:** 20 ativos × 10.000 carteiras em cerca de 20 ms na máquina de
  desenvolvimento. O teste exige menos de 10 s.

### 4.5 Região eficiente e melhor sorteada (ADR 0004)

- **Borda eficiente aproximada:** divide a volatilidade da nuvem em 40 faixas de mesma
  largura. Em cada faixa, pega a carteira de maior retorno. Depois mantém só os pontos em que
  o retorno cresce com o risco (a parte de cima da borda).
- **Destaque:** as 5% de carteiras com maior Sharpe ficam marcadas.
- **Carteira informada:** aparece como anel preto no gráfico, com o Sharpe no rótulo.
- **Borda por segmentos:** `borda_eficiente()` devolve também a `faixa` de cada ponto e
  `segmentos_da_borda()` interrompe a linha onde há mais de duas faixas vazias entre pontos
  vizinhos. Com o ruído truncado (ADR 0007), uma variação pode cair isolada (ex.: 100% CDI);
  a borda não atravessa o vazio até ela. Os rótulos da carteira informada e da melhor
  sorteada ficam junto aos pontos, sem linhas-guia.
- **Melhor sorteada:** a carteira de maior Sharpe da nuvem. O rótulo é sempre "melhor entre as
  sorteadas, não a ótima".
- A borda é **descrição da nuvem**, não fronteira. A fronteira de verdade é do Otimizador.

### 4.6 Performance dos ativos

Para cada série, no período pedido (padrão: o histórico inteiro da série):

| Métrica | Cálculo |
|---|---|
| Base 100 | 100 × Pₜ ÷ P₀, reduzida a no máximo 600 pontos para o gráfico (mantém o primeiro e o último) |
| Retorno acumulado | P_fim ÷ P_início − 1 |
| Retorno anualizado | (1 + acumulado)^(P ÷ nº de retornos) − 1 |
| Volatilidade | desvio-padrão dos retornos diários × √P |
| Sharpe | (média diária × P − r_f) ÷ volatilidade, com r_f = CDI médio nas mesmas datas da série |
| Drawdown máximo | maior queda de um pico até um vale seguinte, em % |
| Último valor novo | último pregão em que o preço mudou |

- **Atalhos de período:** 12 meses, 36 meses, 60 meses, desde 2015 e máximo.
- Uma série que começa depois do início pedido usa o próprio início e leva a marca
  "histórico parcial".

### 4.7 Arquitetura e stack (ADR 0005)

```
backend/data/base_dados_inteli.xlsx
   │
   ▼
montecarlo.dados        carregar_precos() · retornos_periodo()      (calendário B3 do Coletor)
   ├─► montecarlo.performance   desempenho()
   └─► montecarlo.mercado       preparar_mercado() → analyze() S2 → μ, Σ, r_f + diagnóstico
            ▼
       montecarlo.motor         simular_carteiras()
       montecarlo.regiao        borda_eficiente() · melhor_sorteada()
       montecarlo.estresse      estressar_carteira() · fronteira.fronteira_markowitz()
            ▼
       montecarlo.api           FastAPI (/series, /janela, /performance, /perfis, /monte-carlo)
            ▼
frontend/  React 19 + Vite + TypeScript + ECharts
           casca BTG → /carteira/performance · /carteira/monte-carlo
```

- **Camadas separadas:** o motor não conhece planilha nem HTTP. Recebe μ, Σ e r_f e devolve
  tabelas.
- **Backend:** Python ≥ 3.11, pandas, NumPy, FastAPI, Uvicorn e Matplotlib (só para a figura de
  evidência). O Coletor (Sprint 1) e o Módulo da Sprint 2 entram em modo editável pelo
  `requirements.txt`, como no Otimizador.
- **Frontend:** React 19 + Vite + TypeScript (a mesma linha do frontend do Coletor, que usa React 18). Gráficos em
  **ECharts** (canvas), porque 10.000 pontos em SVG travam a tela.
- **Tudo na pasta deste artefato**, no formato do Coletor (`backend/` e `frontend/`). Mover a
  plataforma para uma pasta neutra é decisão do grupo na Sprint 4 (gatilho na ADR 0005).
- **Cache:** a base é lida uma vez por processo (`functools.lru_cache`); a fronteira fica em
  cache por conjunto de ativos e pisos. A nuvem não fica em cache.

### 4.8 Identidade visual (ADR 0006)

- **Cores** tiradas do CSS público do site do BTG e do tema da apresentação da Sprint 2 do
  grupo:
  - base escura `#05132A`;
  - escala de azuis `#001E61`, `#0B2859`, `#10408D`, `#195AB4`, `#2B74DF`, `#549CFF`, `#6BAAFF`;
  - neutros `#E6E7EA`, `#B4B8BF`, `#233446`, `#323335`;
  - alerta `#C0392B` (apresentação S2).
- **Fonte:** Inter (licença aberta, algarismos tabulares). O site do BTG usa a Moderat, que é
  comercial e não pode ser redistribuída.
- **Header:** no azul BTG `#001E61` (`--btg-900`, a cor de marca mais frequente no CSS do
  site), com o **logo oficial** do BTG em branco (arquivo fornecido pelo responsável em
  18/11/2026, convertido para fundo transparente em `frontend/public/logo-btg.png`) e as
  abas de navegação dentro do próprio header. O uso do logo fica restrito a este protótipo
  feito para o parceiro.
- **Escala do Sharpe:** sequencial em azul, do claro (Sharpe baixo) ao escuro (Sharpe alto).
- Todas as cores ficam como tokens CSS em `frontend/src/styles/tokens.css`.

### 4.9 Interfaces

**Python (`montecarlo`)**

| Função | Retorna |
|---|---|
| `SERIES` · `SIMULAVEIS` | As 10 séries da base e as 8 que entram na simulação (sem o IHFA e o IRF-M) |
| `carregar_precos(caminho=None)` | DataFrame de preços: 10 colunas na ordem da seção 4.1, índice de pregões da B3, NaN antes do início de cada série |
| `janela_completa(precos, ativos=None)` | `(inicio, fim)`: primeiro pregão em que todas as séries pedidas têm preço e último em que todas ainda têm valor novo (padrão: as simuláveis) |
| `retornos_periodo(precos, inicio, fim, ativos=None)` | DataFrame de retornos diários do período, sem NaN, só os ativos pedidos (padrão: as simuláveis) |
| `preparar_mercado(ativos=None)` | `Mercado(ativos, mu, cov, rf, pregoes, inicio, fim, janela_inicio, janela_fim, condicao, alertas)`: μ, Σ e r_f da janela completa via `analyze()` da Sprint 2, com o número de condição de Σ e o alerta `covariancia_mal_condicionada` (> 10⁶) |
| `estressar_carteira(pesos_base, mu, cov, rf, n=10000, amplitude=0.05, semente=42, pisos=None)` · `projetar_nos_pisos(W, pisos)` | Nuvem de variações da carteira informada: DataFrame com `retorno`, `volatilidade`, `sharpe` e um peso por ativo, na ordem de `mu`; com `pisos`, cada variação projetada em {wᵢ ≥ pisoᵢ, Σw = 1} |
| `resumo_estresse(nuvem, pesos_base, mu, cov, rf, pisos=None)` | `ResumoEstresse(base, percentis, frac_sharpe_maior, frac_domina, frac_pesos_zerados, frac_pesos_no_piso, desvio_medio_pesos, media_pesos)`; com `pisos`, `frac_pesos_no_piso` é a fração dos pesos que ficaram exatamente no piso |
| `simular_carteiras(mu, cov, rf, n=10000, alpha=1.0, semente=42)` | Exploração de referência: DataFrame no mesmo formato, pesos Dirichlet sobre o espaço inteiro |
| `borda_eficiente(nuvem, faixas=40)` · `segmentos_da_borda(borda)` | DataFrame com `volatilidade`, `retorno`, `indice` e `faixa` dos pontos da borda; lista de segmentos sem faixas vazias no meio |
| `melhor_sorteada(nuvem)` | Series da carteira de maior Sharpe |
| `fronteira_markowitz(mu, cov, rf, n_pontos=50, pisos=None)` · `comparar_com_fronteira(retorno, volatilidade, fronteira)` | `Fronteira(pontos, variancia_minima, maximo_sharpe, pisos)` no formato da nuvem, por SLSQP com piso por ativo (conferido contra `otimizar()` do Otimizador sem pisos); `ComparacaoFronteira` com ganho de retorno no mesmo risco e redução de volatilidade no mesmo retorno |
| `CLASSES` · `CLASSE_DA_SERIE` · `PERFIS` · `carteira_do_perfil(perfil_id)` · `perfil_mais_proximo(vol)` · `alvos_dos_perfis(rf)` · `classe_total(pesos)` · `pisos_por_ativo(pesos, peso_minimo)` | Classes e perfis do BTG (seção 4.13): carteira-modelo de cada perfil sobre as simuláveis, perfil mais próximo pela volatilidade e alvos (só na API), soma por classe e os pisos da seção 4.12 |
| `desempenho(precos, inicio=None, fim=None)` | `Desempenho(metricas, base100)` |
| `cal.mercado_cal()` · `cal.tangente()` · `cal.pmv()` · `cal.fronteira(n=50)` · `cal.reta(y_max=2, passo=0.05)` · `cal.reta_completa()` · `cal.captacao(spread=0.03)` · `cal.perfis()` · `cal.carteira_otima(perfil_id)` · `cal.desvio_da_otima(pesos, perfil_id, banda=0.05)` | Adaptador do pacote `cal` da Sprint 4 (seção 4.14): dicionários anuais (× 252, × √252) com o diário do `cal` em `diario`; `carteira_otima` → `mistura` (pesos com CDI = 1 − y), `sem_alavancagem`, `fronteira_com_piso` (com `observacao` quando o piso degenera) e `custo_da_restricao`; `desvio_da_otima` → desvio por classe do BTG com `fora_da_banda` |

**Linha de comando**

`python -m montecarlo --saida ../docs` gera `docs/figures/nuvem.png` (janela completa, α = 1,
semente 42) e `docs/evidence/resultados_oficiais.md` com os números da seção 5.3.

**API (FastAPI, documentação automática em `/docs`)**

| Endpoint | Entrada | Saída |
|---|---|---|
| `GET /series` | — | nome, ticker Bloomberg, papel (`classe`, `classe_e_rf`, `fia`, `referencia`), `simulavel`, primeiro pregão, último pregão e último valor novo de cada série |
| `GET /perfis` | — | classes do BTG, classe e sub-bucket de cada série, perfis P1–P5 (alocação por classe, sub-buckets, target, vol. esperada e carteira-modelo sobre as simuláveis), alvos (vol. esperada × CDI + target) e r_f |
| `GET /janela` | — | `inicio`, `fim` e `ativos` da janela completa das séries simuláveis |
| `GET /performance` | `inicio`, `fim` opcionais | `metricas` por série e `base100` por série (datas e valores) |
| `POST /monte-carlo` | `pesos` (série → peso decimal, somando 1; 2 a 20 séries simuláveis com peso > 0), `amplitude` (decimal, padrão 0,05), `peso_minimo` (piso por ativo selecionado, decimal, padrão 0,1), `n`, `semente` | `carteira_base` (métricas e pesos da informada), `estresse` (percentis, frações, pesos zerados, desvio médio, pesos médios), `fronteira` (50 pontos de Markowitz, colunar, com pesos e os `pisos` usados), `variancia_minima`, `maximo_sharpe`, `comparacao_fronteira`, `perfil_proximo`, `classes_da_carteira`, `alvos_perfis`, nuvem em formato colunar (`retorno`, `volatilidade`, `sharpe`, `pesos` por ativo), `borda`, `melhor_sorteada`, `ativos_isolados`, `rf`, diagnóstico, alertas, leitura e `tempo_ms` |
| `GET /cal` | `spread` opcional (custo de captação acima do CDI, decimal, padrão 0,03) | `janela`, `rf` (anual e diário), `ativos` (retorno, vol e Sharpe anuais por série), `tangente`, `pmv`, `fronteira` (50 pontos dos 11 arriscados sem piso, colunar), `reta` (y de 0 a 200%, passo 5%), `reta_completa` (extremos de σ = 0 à maior vol da fronteira), `captacao` (r_b, tangente de captação, inclinações, pontos por trecho), `perfis` (P1–P5: y, % CDI, % Tangente, retorno, zona, `sem_alavancagem`) |
| `GET /cal/perfil/{id}` | perfil P1–P5 na rota | `perfil`, `rf`, `mistura` (pesos com CDI = 1 − y, retorno, vol, Sharpe, y, zona), `sem_alavancagem` (pesos ≥ 0 na vol-alvo), `fronteira_com_piso` (ponto da fronteira da S3 na mesma vol; `pisos_aplicados: false` e `observacao` quando 12 × 10% degenera), `custo_da_restricao` |
| `POST /cal/desvio` | `pesos` (série → peso decimal ≥ 0, somando 1), `perfil` (P1–P5), `banda` (decimal, padrão 0,05) | `por_classe` (carteira, ótima sem alavancagem, desvio, `fora_da_banda`), `fora_da_banda` (lista de classes), `por_serie`, métricas anuais da `carteira` e da `otima` |

**Formato da nuvem:** o mesmo combinado com o Otimizador (SPEC dele, §4.5): uma linha por
carteira, colunas `retorno`, `volatilidade`, `sharpe` e um peso por ativo com o nome exato da
base, valores anuais em decimal. Na API, as mesmas colunas viram listas (formato colunar):
2,61 MB em vez de 4,05 MB para 10.000 carteiras com 10 ativos (−35%). A resposta completa do
`/monte-carlo` leva cerca de 520 ms, dos quais 6 ms são a simulação.

**Telas**

- **Casca:** header no azul BTG com o logo oficial, o nome do produto ("Portfolio") e as abas
  "Performance dos ativos" e "Monte Carlo" na mesma linha; sem menu lateral. As áreas Cliente
  e Acompanhamento do Escopo entram como abas quando existirem (Sprints 4 e 5).
- **Performance dos ativos (`/carteira/performance`):** atalhos de período; gráfico de linhas
  em base 100 com escala log opcional e séries liga/desliga; tabela ordenável com as métricas
  da seção 4.6; selos "FIA" (BTG ALPHA) e "taxa livre de risco" (CDI); aviso das séries sem
  valor novo.
- **Monte Carlo (`/carteira/monte-carlo`), tela básica em três colunas:**
  1. **Carteira:** tabela com uma linha
     por série simulável agrupada por classe do BTG com o subtotal da classe, e o peso em %
     (soma 100%, ao menos 2 séries com peso; atalhos "pesos iguais" e "zerar"; abre vazia) e
     o botão **Gerar fronteira**. Abaixo, "Opções avançadas" fechado por padrão: amplitude
     do estresse em p.p. (±2, ±5 padrão, ±10, ±20), peso mínimo por ativo selecionado
     (padrão 10%), n (padrão 10.000) e semente (padrão 42).
  2. **Gráfico:** a nuvem das variações (volatilidade em X, retorno em Y, cor pelo Sharpe),
     a **fronteira eficiente de Markowitz** (linha sólida, com o piso na legenda e os pontos
     de variância mínima e máximo Sharpe marcados e clicáveis), a borda da nuvem como linha
     fina tracejada, a
     carteira informada como anel, a melhor variação como losango com o rótulo "não é a
     ótima" e a linha do CDI. Uma linha discreta abaixo do gráfico resume o estresse (n,
     amplitude, % com Sharpe maior que a informada, % com menos risco e mais retorno), diz a
     distância até a fronteira ("no mesmo risco, +X p.p.; no mesmo retorno, −Y p.p. de
     volatilidade") e avisa quando mais de 10% dos pesos foram truncados em zero (só com o
     piso desligado). Nada de perfil no gráfico nem no resumo: só os ativos e as classes.
  3. **Carteira selecionada:** ao clicar num ponto (variação, ponto da fronteira, variância
     mínima, máximo Sharpe, melhor variação ou carteira informada), mostra retorno,
     volatilidade, Sharpe, os pesos em barras, a diferença em p.p. para a carteira informada
     e o subtotal por classe.
  Fora da tela, por decisão de simplicidade do responsável (18/11/2026): destaque dos 5%
  melhores, ativos isolados, diagnóstico (pregões, condição de Σ, alertas) e leitura em
  texto. Tudo isso continua disponível pela API (`/monte-carlo` devolve `diagnostico`,
  `leitura` e `ativos_isolados`) e pela linha de comando.
- **Estados de tela:** vazio (antes de gerar a fronteira), carregando e erro (mensagem do
  `code` da API); o aviso de pesos truncados aparece na linha de resumo abaixo do gráfico.

### 4.10 Erros

Entrada fora do contrato levanta `MotorErro`, subclasse do `PipelineError` do Coletor (como o
`RiskInputError` da Sprint 2 e o `OtimizadorErro`), com um `code`. A API devolve
`{code, message, details}`.

| Código | Quando | HTTP |
|---|---|---|
| `base_nao_encontrada` | Arquivo da base inexistente ou sem a aba "Valores" | 500 |
| `serie_ausente` | Falta alguma das 10 séries na base | 500 |
| `ativo_desconhecido` | Ativo pedido que não está na base | 404 |
| `ativo_nao_simulavel` | Ativo da base que não entra na simulação (IHFA, IRF-M) | 400 |
| `perfil_desconhecido` | Perfil fora de P1–P5 | 404 |
| `perfil_sem_serie` | Perfil que precisa de uma série fora das simuláveis | 400 |
| `ativos_fora_do_limite` | Menos de 2 ou mais de 20 ativos | 400 |
| `entrada_invalida` | μ não é Series, Σ não é DataFrame, NaN ou infinito, n fora de 1–200.000, α ≤ 0, semente negativa, pisos somando mais de 1, período sem pregões | 400 |
| `ativos_divergentes` | μ e Σ sem os mesmos ativos na mesma ordem, ou Σ não quadrada | 400 |
| `covariancia_invalida` | Σ não simétrica ou com variância negativa | 400 |
| `pesos_invalidos` | Peso negativo, soma diferente de 1 (tolerância 10⁻⁶) ou ativo fora de μ (carteira informada) | 400 |

### 4.11 Ordem de construção

Cada linha é uma ADR ou um bloco testado antes do próximo. O barema vem primeiro.

| Ordem | Entrega | ADR |
|---|---|---|
| 1 | Esta SPEC | — |
| 2 | `carregar_precos()`, `retornos_periodo()` e a base versionada | 0001 |
| 3 | `simular_carteiras()` | 0002, 0003 |
| 4 | `borda_eficiente()`, `melhor_sorteada()`, figura e linha de comando, leitura analítica | 0004 |
| 5 | `preparar_mercado()` (μ, Σ e r_f da janela completa) | 0001 |
| 6 | API: `/series`, `/janela`, `/monte-carlo` | 0005 |
| 7 | Frontend: casca, tokens e tela de Monte Carlo | 0005, 0006 |
| 8 | (retirado na 1.7: cenários de Cholesky) | — |
| 9 | `desempenho()`, `/performance` e a tela de performance | — |
| 10 | README, evidência oficial e SPEC 1.1 com os valores confirmados | — |
| 11 | `estressar_carteira()`, `resumo_estresse()`, `/monte-carlo` com carteira informada e editor na tela | 0007 |
| 12 | `fronteira_markowitz()` por SLSQP com piso por ativo selecionado, `projetar_nos_pisos()`, `comparar_com_fronteira()`, fronteira na tela | 0008 |
| 13 | `perfis.py` (classes, perfis P1–P5), `GET /perfis`, classes na tela | 0009 |
| 14 | `cal.py` (adaptador do pacote `cal` da S4), `GET /cal`, `GET /cal/perfil/{id}`, `POST /cal/desvio`, tela `/carteira/cal` e bloco na página do cliente | 0010 |

### 4.12 Fronteira de Markowitz na tela, com piso por ativo selecionado (ADR 0008)

- A fronteira **não** é a borda da nuvem: é a solução de Markowitz (minimizar wᵀΣw para cada
  retorno-alvo, com Σw = 1 e pisoᵢ ≤ wᵢ), resolvida por SLSQP (`scipy.optimize.minimize`),
  50 retornos-alvo da variância mínima ao maior retorno viável com os pisos.
- **Regra de alocação (do responsável, 18/11/2026):** nenhuma restrição além de **alocação
  mínima em todo ativo selecionado**: piso = mín(`peso_minimo`, peso informado) para cada
  ativo com peso > 0 (`peso_minimo` = 10% por padrão, ajustável em "Opções avançadas"; 0
  desliga). Impede a carteira ótima de concentrar tudo num ativo e nunca invalida a carteira
  informada. Sem teto.
- **Nuvem no mesmo conjunto viável:** cada variação sorteada (seção 4.3) é projetada em
  {wᵢ ≥ pisoᵢ, Σw = 1} (`projetar_nos_pisos`). É o que garante que a fronteira domina a
  nuvem; sem isso a fronteira "corta" a nuvem (versão 1.5).
- **Conferência com o Otimizador do grupo:** sem pisos o problema é o do `otimizar()` do
  Otimizador (instalado como dependência de teste), e `tests/test_fronteira.py` confere que
  os números coincidem.
- **Universo:** os ativos com peso > 0 na carteira informada (os mesmos da nuvem). Um ativo
  com 0% não entra na nuvem nem na fronteira.
- **Cache:** a fronteira depende do conjunto de ativos e dos pisos; fica em cache
  no processo da API.
- **Comparação com a carteira informada** (interpolação linear entre os 50 pontos): retorno da
  fronteira no mesmo risco (e o ganho em p.p.) e volatilidade da fronteira no mesmo retorno
  (e a redução em p.p.). `None` fora do alcance da fronteira.
- **Erros** (`poucos_ativos`, `sharpe_indefinido`, `nao_convergiu`, pisos somando mais de 1 →
  `entrada_invalida`) passam pela API como os demais; `nao_convergiu` é 500.

### 4.13 Classes e perfis do BTG Portfolio Solutions (ADR 0009)

- **Fonte:** `PortfolioSolutions - Multiclasses Nov26.pdf`, p. 18 (alocação estratégica por
  perfil, target e volatilidade esperada) e p. 27–39 (instrumentos). Os números ficam em
  `montecarlo/perfis.py::PERFIS` e são conferidos por teste.
- **Classe de cada série (tabela do BTG, 26/11/2026):** CDI → Renda fixa pós-fixado (risco
  soberano) e IDA DI → pós-fixado (crédito privado); IRF-M → Renda fixa pré-fixado (soberano,
  duration curta); IMA-B5, IMA-B e IMA-B5+ → Renda fixa inflação (soberano, duration curta,
  média e longa) e IDA IPCA → inflação (crédito privado); IHFA → Retorno absoluto (fundos
  multimercados); IBOV (índice), BTG ALPHA (fundos de ações de gestão ativa, FIA) e S&P BRL
  (renda variável internacional: S&P 500 com hedge cambial) → Renda variável; BRL → Moedas
  (câmbio dólar-real). Na S3, sem as séries de crédito, o IMA-B fazia as vezes do crédito
  IPCA+ e IHFA e IRF-M eram só referência.
- **Perfis P1–P5 como carteiras-modelo** sobre as 12 séries simuláveis (revisão 26/11/2026):
  liquidez → CDI; crédito CDI+ → IDA DI; duration curta → IMA-B5; duration longa → IMA-B5+;
  crédito IPCA+ → IDA IPCA; **Retorno absoluto → IHFA**; RV global → S&P BRL; RV Brasil →
  metade IBOV, metade BTG ALPHA; Pré-fixado e Moedas 0% (IRF-M e BRL com zero; o IMA-B só
  como fallback). Os fallbacks da S3 (crédito → CDI e IMA-B; Retorno absoluto → CDI) ficam
  em `carteira_do_perfil()` para o caso de a série própria sair de `SIMULAVEIS`. Na base nova
  as carteiras-modelo ficam com σ de 1,64 / 3,54 / 4,92 / 6,65 / 8,16%, de 0,6 a 1,2 p.p.
  acima da esperada pelo BTG (1 / 2,5 / 4 / 5,5 / 7%); com o Retorno absoluto em liquidez
  seriam 1,32 / 2,77 / 4,14 / 5,88 / 7,39%. O responsável manteve as séries próprias.
- **Alvo de cada perfil e perfil mais próximo:** só na API (`alvos_perfis`, `perfil_proximo`).
  O responsável pediu o gráfico só com os ativos: nenhum ponto de perfil nele.
- **Na tela:** tabela de pesos agrupada por classe com subtotal; subtotal por classe na
  carteira clicada. As carteiras-modelo P1–P5 ficam só na API (sem botões na tabela, pedido
  do responsável em 19/11/2026). **Sem bandas por
  classe na fronteira** nesta versão (decisão do responsável: só o piso da seção 4.12).

### 4.14 CAL na plataforma (26/11/2026) (ADR 0010) — removida em 03/12/2026

> **Removida em 03/12/2026** (versão 1.11): a CAL saiu do projeto. O texto abaixo fica como registro do que
> existiu entre 26/11 e 03/12/2026; nenhum módulo, rota, tela ou teste atual o implementa.

- **Fonte única.** Todo número da Capital Allocation Line (Carteira Tangente, PMV, fronteira dos
  11 arriscados sem piso, reta, custo de captação, perfis P1–P5 e alternativa sem alavancagem)
  vem do pacote `cal` do artefato da Sprint 4 ("Cálculo da Capital Allocation Line e Otimização
  de Portfólio"), instalado no venv da plataforma em modo editável e rodando sobre a **mesma
  base** (`cal.estatisticas.preparar_mercado(precos=mercado.base_em_cache())`; o
  `base_dados_inteli.xlsx` é byte a byte o do artefato). `montecarlo/cal.py` não tem fórmula de
  CAL: anualiza o diário do `cal` (retorno × 252, volatilidade × √252, Sharpe × √252) e monta as
  respostas. Com isso a Tangente da tela é a do relatório da S4 até a última casa: IDA DI
  89,67%, IMA-B5 6,54%, S&P BRL 2,75%, BRL 1,04%; retorno 10,86% a.a., vol 0,91% a.a., Sharpe
  anual 1,296 (diário 0,0816); r_f = CDI médio 9,68% a.a.
- **Carteira ótima do perfil** (decisão do responsável, 26/11/2026): a mistura de Tobin
  **y·Tangente + (1 − y)·CDI na volatilidade-alvo do perfil**, y = σ_alvo/σ_T, com os pesos por
  série (CDI = 1 − y, negativo quando o perfil capta). Os cinco perfis do BTG caem na zona
  **borrowing** (y = 1,10 / 2,74 / 4,39 / 6,04 / 7,69), porque a Tangente tem 0,91% de vol. Por
  isso a resposta traz também a **alternativa sem alavancagem**: o ponto da fronteira na mesma
  vol (`cal.tangente.ponto_fronteira_por_vol`; P3: IDA DI 75,8%, S&P BRL 23,1%, BRL 1,1%,
  retorno 12,79% contra 14,86% na CAL) e, **só como comparação**, o ponto da fronteira de
  Markowitz com piso da S3 (seção 4.12) na mesma vol. Com 12 séries o piso padrão de 10% soma
  120% e degenera; nesse caso a fronteira da S3 é calculada sem piso e a resposta diz isso em
  `observacao` (`pisos_aplicados: false`).
- **Custo de captação:** a CAL com captação a CDI + 3 p.p. (`cal.linha.cal_com_captacao`,
  `spread` na API): r_b 12,68%, tangente de captação 100% S&P BRL, inclinação alavancada 0,426
  contra 1,296 na zona lending. Na tela só o rodapé do gráfico a cita; o spread fica na API.
- **Desvio da ótima** (`POST /cal/desvio`): diferença por classe do BTG (`CLASSE_DA_SERIE`) entre
  uma carteira informada e a ótima **sem alavancagem** do perfil, com `fora_da_banda` quando
  |desvio| > 5 p.p. (banda ajustável). Base dos alertas da página do cliente.
- **Rotas:** `GET /cal` (janela, rf, ativos, tangente, pmv, fronteira, reta, reta_completa,
  captacao, perfis), `GET /cal/perfil/{id}` (mistura, sem_alavancagem, fronteira_com_piso,
  custo_da_restricao) e `POST /cal/desvio` ({pesos, perfil, banda}). Erros no formato da seção
  4.10: `perfil_desconhecido` 404; `entrada_invalida` 400 (pesos malformados, negativos ou que não
  somam 1; banda fora de (0, 1]; spread fora de [0; 0,5]); `ativo_desconhecido` 404; os `CalErro`
  do pacote (`tangente_inexistente`, `solver_falhou`, `alvo_inviavel`) saem como
  `{code, message, details}`.
- **Tela `/carteira/cal`** (aba "CAL", ao lado de "Monte Carlo"), três blocos: (1) retorno ×
  volatilidade anual com as 12 séries rotuladas, a fronteira dos 11 arriscados, a reta da CAL
  (completa fina, até 200% na Tangente grossa), Tangente, PMV e P1–P5 na reta (clicáveis); (2) a
  Carteira Tangente (pesos > 0, retorno, vol, Sharpe); (3) o perfil escolhido (y, % CDI,
  % Tangente, retorno na CAL, zona) e a carteira sem alavancagem (pesos > 1%, retorno, vol).
  Nenhuma opção do método na tela. Cores só dos tokens (`tema.ts`, ADR 0006).
- **Página do cliente:** bloco "Carteira ótima pelo perfil" (`clientes/CarteiraOtima.tsx`):
  mistura do perfil declarado, carteira sem alavancagem ao lado da atual e o desvio por classe
  com as classes fora da banda marcadas.

## 5. Decisões de teste

### 5.1 O que é um bom teste aqui

- Testa o que o gestor vê: os pesos, os números e o que o gráfico mostra. Não testa como o
  NumPy chegou lá.
- Confere com um cálculo independente sempre que possível: laço em Python puro carteira por
  carteira, fórmula fechada de 2 ativos e o SLSQP do SciPy como oráculo do ótimo (só nos
  testes).
- Casos-limite e injeção de falhas em toda entrada pública.
- Roda sem rede e só grava em pasta temporária.
- Execução: `pytest -q`, dentro de `backend/`.

### 5.2 Plano de testes

**Dados (`carregar_precos`, `retornos_periodo`)**

| Caso | Esperado |
|---|---|
| Base versionada | 10 colunas na ordem da seção 4.1; datas crescentes e sem repetição |
| Feriados | Nenhuma data fora dos pregões da B3 (ex.: Carnaval de 03 e 04/03/2025 e Tiradentes de 21/04/2025 não aparecem) |
| Janela completa | `janela_completa()` devolve 30/01/2015 (S&P BRL manda no início) e 10/11/2026 (BTG ALPHA manda no fim); com outras séries, a janela muda |
| Retornos na janela | 2.922 retornos, de 02/02/2015 a 10/11/2026, sem NaN, 8 colunas |
| IHFA | `ativo_nao_simulavel` na simulação; aceito na performance |
| `#N/A N/A` da Bloomberg | Vira NaN e não quebra a leitura |
| Arquivo inexistente ou sem a aba | `base_nao_encontrada` |
| Série faltando | `serie_ausente` |
| Ativo pedido fora da base | `ativo_desconhecido` |

**Motor (`simular_carteiras`)**

| Caso | Esperado |
|---|---|
| Pesos | Todos ≥ 0; cada linha soma 1 (tolerância 10⁻¹²) |
| Corretude | Retorno, volatilidade e Sharpe de 200 carteiras sorteadas iguais ao laço em Python puro (`sum(w*mu)`, `sqrt(sum(w_i w_j Σ_ij))`) até 10⁻¹² |
| 2 ativos | σp igual à fórmula fechada √(w₁²σ₁² + w₂²σ₂² + 2w₁w₂σ₁₂) |
| Formato | Colunas `retorno`, `volatilidade`, `sharpe` + pesos na ordem de μ; n linhas |
| Semente | Mesma semente → mesma nuvem; semente diferente → nuvem diferente |
| μ e Σ não entram no sorteio | Pesos idênticos para dois pares (μ, Σ) com a mesma semente |
| α | α = 0,1 produz maior peso médio que α = 1 |
| Desempenho | 20 ativos × 10.000 carteiras em menos de 10 s; 2 ativos funciona |
| Limites | 1 ou 21 ativos → `ativos_fora_do_limite`; n = 0, α = 0, NaN em μ → `entrada_invalida`; μ e Σ com ordens diferentes → `ativos_divergentes`; Σ não simétrica → `covariancia_invalida` |
| σp = 0 | Sharpe NaN, sem divisão por zero |
| Ótimo | Com os dados do grupo, o Sharpe máximo da nuvem é menor que o do SLSQP e nenhuma carteira tem volatilidade menor que a variância mínima do SLSQP |

**Estresse (`estressar_carteira`, `resumo_estresse`)**

| Caso | Esperado |
|---|---|
| Formato e pesos | Mesmas colunas de `simular_carteiras`; pesos ≥ 0 somando 1 (tolerância 10⁻¹²) |
| Ativo com 0% | Continua 0 em todas as variações |
| Amplitude mínima | Com amplitude 10⁻⁶, as variações ficam coladas na carteira informada |
| Amplitude maior | Espalha mais (P95 − P5 da volatilidade cresce), desvio médio dos pesos cresce e a fração de pesos zerados cresce |
| Truncamento desloca a média | Peso de 5% com ±10 p.p.: média sorteada acima de 5% e mais de 10% dos pesos zerados |
| Corretude | Retorno e volatilidade de 100 variações iguais ao laço em Python puro até 10⁻¹² |
| Resumo | Métricas da carteira informada iguais a wᵀμ e √(wᵀΣw); P5 ≤ P50 ≤ P95; frações em [0, 1]; pesos médios somam 1 |
| Semente | Mesma semente → mesma nuvem |
| Desempenho | 20 ativos × 10.000 variações em menos de 10 s |
| Limites | Pesos que não somam 1, negativos ou NaN → `pesos_invalidos`; 1 ativo com peso → `ativos_fora_do_limite`; amplitude ≤ 0 ou > 1, n = 0, semente negativa → `entrada_invalida` |

**Fronteira (`fronteira_markowitz`, `comparar_com_fronteira`)**

| Caso | Esperado |
|---|---|
| Formato | 50 pontos; colunas da nuvem; volatilidade e retorno crescentes; pesos ≥ 0 somando 1 |
| Sem piso bate com o Otimizador | Sharpe máximo 0,6647 e variância mínima 0,25% iguais aos de `otimizar()`; curva igual até 5 × 10⁻⁴ |
| Piso de 10% | Nenhum peso abaixo de 10% em nenhum ponto; máximo Sharpe 0,4603 (S&P BRL 30%, 10% nos demais); variância mínima 5,67% |
| Piso menor que o peso informado | Peso informado de 3% → piso de 3% (`pisos_por_ativo`); a carteira informada fica no alcance da fronteira |
| Domina a nuvem | No mesmo conjunto viável (sem piso × sem piso; piso × nuvem projetada), nenhuma carteira da nuvem domina um ponto da fronteira; Sharpe máximo da nuvem ≤ máximo Sharpe. Nuvem sem piso × fronteira com piso: a nuvem tem variações abaixo da variância mínima (a fronteira "corta" a nuvem) |
| Comparação | Pesos iguais: +0,88 p.p. no mesmo risco e −1,15 p.p. no mesmo retorno (piso 10%); +2,54 e −3,99 sem piso; fora do alcance → `None` |
| Só ativos de risco | IBOV, S&P BRL, BTG ALPHA: sem piso 100% S&P BRL; com piso de 10%, 10/80/10 (Sharpe 0,5605) |
| Pisos somando 1 | 2 ativos com piso 50% → fronteira = um ponto (50/50) |
| Perfis do BTG | Alocação por classe de P1–P5 igual à p. 18 do material; carteiras-modelo somam 1, BRL 0, CDI = pós-fixado + retorno absoluto; risco e retorno crescem de P1 a P5 e a volatilidade fica a até 1 p.p. da esperada |

**CAL (`montecarlo/cal.py`, `GET /cal`, `GET /cal/perfil/{id}`, `POST /cal/desvio`; `tests/test_cal.py`)**

| Caso | Esperado |
|---|---|
| Números do artefato da S4 | Tangente IDA DI 89,67%, IMA-B5 6,54%, S&P BRL 2,75%, BRL 1,04% (tolerância 10⁻³); retorno 10,86%, vol 0,91%, Sharpe 1,296 (10⁻³); r_f 9,68%; janela 30/01/2015–18/11/2026, 2.928 retornos |
| Fonte única | Tangente da plataforma igual à do `cal` sobre a base do próprio artefato até 10⁻¹²; vol-alvo e target dos perfis iguais em `cal.linha.PERFIS` e `perfis.PERFIS` |
| Fronteira e reta | 50 pontos crescentes, do PMV ao ativo de maior μ; a CAL domina a fronteira em toda vol; reta com 41 pontos (y de 0 a 2), zonas lending/tangente/borrowing, `peso_cdi + peso_tangente = 1`; reta completa de σ = 0 à maior vol da fronteira com inclinação = Sharpe |
| Captação | spread 0,03 → r_b 12,68%, tangente de captação 100% S&P BRL, inclinação 0,426 < 1,296, trechos lending/fronteira/borrowing com vol crescente; spread 0 → só lending/borrowing; spread negativo → `entrada_invalida` |
| Perfis | P1–P5 com y = 1,10 / 2,74 / 4,39 / 6,04 / 7,69 (5 × 10⁻³), todos borrowing, CDI negativo; `sem_alavancagem` com pesos ≥ 0 somando 1 e vol = alvo (10⁻⁴), retorno ≤ o da CAL |
| Carteira ótima do P3 | Mistura soma 1 com CDI = 1 − y < 0 e IDA DI = y × 89,67%; retorno 14,86%, vol 4%, Sharpe 1,296; sem alavancagem IDA DI 75,8%, S&P BRL 23,1%, retorno 12,79%; `fronteira_com_piso` com `pisos_aplicados: false`, `observacao` citando o piso e retorno igual ao sem alavancagem até 10⁻³; `custo_da_restricao` = diferença |
| Desvio | Cliente CDI 55% / IMA-B5 10% / IMA-B 15% / IBOV 20% contra o P3: pós-fixado e inflação fora da banda de 5 p.p., renda variável (−3 p.p.) e moedas (−1 p.p.) dentro; desvios somam 0; a própria ótima dá desvio 0; banda de 0,5 p.p. marca moedas |
| Erros | `perfil_desconhecido` 404 (rota e corpo); `entrada_invalida` 400 (soma ≠ 1, negativo, vazio, lista, texto, sem `pesos`, banda 0); `ativo_desconhecido` 404 |
| Limites | 1 ativo → `poucos_ativos`; pisos negativos, com NaN, de tamanho errado ou somando mais de 1 → `entrada_invalida`; perfil P9 → `perfil_desconhecido` |

**Região (`borda_eficiente`, `melhor_sorteada`)**

| Caso | Esperado |
|---|---|
| Borda | Volatilidade e retorno crescentes; todo ponto da borda pertence à nuvem; nenhuma carteira da nuvem fica acima da borda na mesma faixa |
| Melhor sorteada | É a linha de maior Sharpe |
| Convergência | Com os dados do grupo, o Sharpe máximo cresce de n = 100 a n = 100.000 e continua abaixo do ótimo |

**Mercado (`preparar_mercado`)**

| Caso | Esperado |
|---|---|
| Janela completa | μ, Σ e r_f da janela derivada; 2.922 pregões; condição de Σ 2,0 × 10⁴; sem alertas |
| Subconjunto | Só os ativos pedidos, na ordem pedida, com a mesma janela |
| r_f | Vem do CDI mesmo quando o CDI não está entre os ativos |
| Σ mal condicionada | Série quase idêntica a outra → alerta `covariancia_mal_condicionada`, sem bloqueio |
| IHFA e IRF-M | `ativo_nao_simulavel` |

**Frontend**

| Caso | Esperado |
|---|---|
| Tipos e build | `tsc -b` e `vite build` sem erro |
| Verificação no navegador | As duas telas abertas com a API rodando: nuvem e fronteira desenhadas, clique mostra os pesos, estados vazio e erro aparecem |

**Evidência**

| Caso | Esperado |
|---|---|
| Linha de comando | `python -m montecarlo --saida <tmp>` gera a figura e o arquivo de resultados |
| Evidência versionada | Igual ao que a linha de comando gera hoje |
| Números nas ADRs e na leitura | Iguais aos que o código calcula (teste por documento) |

### 5.3 Caso com os dados do grupo

**Revisão 26/11/2026 (versão 1.9): base de 12 séries.** Janela completa derivada dos dados
(30/01/2015 a 18/11/2026, 2.928 retornos de 02/02/2015 a 18/11/2026), 12 séries simuláveis,
IDA IPCA com gross-up (÷ 0,85), n = 10.000, semente 42. Valores confirmados pelo código
(`tests/test_caso_oficial.py`, `tests/test_fronteira.py`, `tests/test_perfis.py`,
`tests/test_mercado.py`, `tests/test_api.py`) e reproduzidos em `docs/evidence/resultados_oficiais.md`.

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
| BRL | 8,06% | 16,19% | −0,100 |
| IDA IPCA (÷ 0,85) | 11,18% | 6,56% | 0,229 |
| IDA DI | 10,63% | 0,88% | 1,079 |

- r_f (CDI médio) = 9,68% a.a.; número de condição de Σ = 2,2 × 10⁴; correlação IBOV × S&P BRL
  0,53; IMA-B × IMA-B5+ 0,993.
- **O IDA DI muda o ótimo:** com Sharpe isolado de 1,08 (σ 0,88%), o máximo Sharpe sem piso
  (SLSQP, igual ao `otimizar()` do Otimizador) vai a **1,2960** com IDA DI 89,7%, IMA-B5 6,5%,
  S&P BRL 2,8% e BRL 1,0% (vol. 0,91%); a variância mínima continua no CDI (0,25%, CDI 98,9%).
- **Exploração do espaço inteiro (ADR 0002):** Dirichlet α = 1: Sharpe máximo 0,6664, vol. de
  1,769% a 16,09% (média 6,43%); melhor sorteada com IDA DI 42%, S&P BRL 18%, IDA IPCA 10% (12,23%
  a.a., 3,82% de vol.). Uniforme ÷ soma 0,5916; α = 0,3: 1,0744; α = 0,1: 1,2667. Convergência:
  0,5263 (n = 100), 0,5781 (1.000), 0,6664 (10.000), 0,7821 (100.000): nenhum chega a 1,2960. A
  nuvem fica **abaixo** do melhor ativo isolado (IDA DI, 1,079): o sorteio uniforme espalha peso
  em todos os ativos (`leitura.py` diz isso em vez de "combinar ativos levou a nuvem além dele").
  Σ diagonal: vol. média 4,60% contra 6,43%. FIA: 88,3% das sorteadas têm Sharpe maior que o
  BTG ALPHA (0,191).
- **Carteira oficial (pesos iguais, 8,33% em cada uma das 12) e estresse sem piso (ADR 0007):**
  retorno 11,54%, vol. 6,02%, Sharpe 0,3097; com ±5 p.p.: vol. de 4,20% a 8,28% (P5–P95),
  Sharpe máximo 0,5518, 45,7% com Sharpe maior e 11,7% dominam; 4,89% dos pesos zerados
  (20,31% com ±10 p.p., 34,05% com ±20 p.p.); desvio médio 3,77 p.p. `perfil_proximo` P4.
- **Piso da ADR 0008 com 12 séries:** mín(10%, 8,33%) = 8,33% em todas, soma 100%: só a carteira
  informada é viável; a API responde (nuvem e fronteira = a própria carteira; `frac_pesos_no_piso`
  = 1) e a evidência usa **piso de 5%** (`python -m montecarlo --peso-minimo`, padrão 0,05).
  Com 5%: vol. de 4,73% a 7,54%, Sharpe máximo sorteado 0,4685, 42,9% com Sharpe maior, 24,8%
  dos pesos no piso; fronteira com variância mínima de 3,29% (CDI 33%, BRL 14%, IDA DI 8%, 5%
  nos demais) e máximo Sharpe **0,5474** (S&P BRL 41,2%, BRL 8,8%, 5% nos demais; 8,86% de vol.);
  pesos iguais × fronteira: +1,34 p.p. no mesmo risco (12,88%), −2,04 p.p. no mesmo retorno
  (3,98%). Sem piso: +2,36 p.p. e −4,20 p.p. Só ativos de risco (IBOV, S&P BRL, BTG ALPHA) com
  piso de 10%: S&P BRL 80%, Sharpe 0,5469.
- **Perfis do BTG (ADR 0009) nas 12 séries:** P1 CDI 30%, IDA DI 35%, IMA-B5 10%, IDA IPCA 15%,
  IHFA 10% → μ 10,35%, σ 1,64% (esperada 1,0%); P2 σ 3,54% (2,5%); P3 4,92% (4,0%); P4 6,65%
  (5,5%); P5 CDI 15%, IMA-B5 5%, IMA-B5+ 10%, IDA IPCA 20%, IHFA 20%, IBOV 11,25%, S&P BRL 7,5%,
  BTG ALPHA 11,25% → μ 11,83%, σ 8,16% (7,0%). Contra a fronteira com piso (como a API): Sharpe
  máximo 0,593 / 0,576 / 0,534 / 0,460 / 0,451 e ganho no mesmo risco de +0,19 / +0,82 / +0,75 /
  +0,77 / +0,88 p.p.
- CDI médio por subperíodo: 8,42% em 2015–2020 e 10,94% em 2021–2026.

**Valores da S3 (versão 1.6 a 1.8, base de 10 séries com 8 simuláveis), mantidos para histórico.**
Base do BTG, janela completa derivada dos dados (30/01/2015 a 10/11/2026,
2.922 retornos de 02/02/2015 a 10/11/2026), 8 séries simuláveis, n = 10.000, semente 42.
**Valores confirmados pelo código na versão 1.6** (`tests/test_caso_oficial.py`,
`tests/test_fronteira.py`, `tests/test_perfis.py`, `tests/test_mercado.py`) e reproduzidos
na evidência daquela versão (a evidência versionada hoje é a da 1.9).

| Série | μ anual | σ anual | Sharpe isolado |
|---|---:|---:|---:|
| CDI | 9,67% | 0,25% | 0,000 |
| IMA-B5 | 10,61% | 2,97% | 0,317 |
| IMA-B | 10,45% | 7,40% | 0,105 |
| IMA-B5+ | 10,33% | 10,89% | 0,061 |
| IBOV | 13,95% | 23,45% | 0,182 |
| S&P BRL | 20,39% | 17,50% | 0,612 |
| BTG ALPHA (FIA) | 13,73% | 21,31% | 0,190 |
| BRL | 7,63% | 16,17% | −0,126 |

- r_f (CDI médio) = 9,67% a.a.; número de condição de Σ = 2,0 × 10⁴.
- **Ótimos sem piso (SLSQP, oráculo):** volatilidade mínima 0,25% (100% CDI); Sharpe máximo
  0,6647 (66,3% IMA-B5, 25,2% S&P BRL, 8,5% BRL).

**Exploração do espaço inteiro (referência, ADR 0002):**

| Sorteio | Vol mínima | Vol máxima | Vol média | Sharpe máximo | Maior peso (média) |
|---|---:|---:|---:|---:|---:|
| Uniforme ÷ soma | 3,102% | 16,74% | 7,90% | 0,6171 | 0,23 |
| Dirichlet α = 1 (padrão) | 1,481% | 19,29% | 8,34% | 0,6199 | 0,34 |
| Dirichlet α = 0,3 | 0,282% | 23,30% | 9,41% | 0,6511 | 0,51 |
| Dirichlet α = 0,1 | 0,250% | 23,45% | 10,78% | 0,6601 | 0,71 |

- **Melhor sorteada (α = 1):** Sharpe 0,6199, 13,06% a.a. com 5,46% de volatilidade; IMA-B5
  53%, S&P BRL 27%, BRL 9%, CDI 6%.
- **Convergência (α = 1):** Sharpe máximo 0,5826 com n = 100; 0,5929 com 1.000; 0,6199 com
  10.000; 0,6289 com 100.000. Nenhum chega a 0,6647.
- **Correlação:** volatilidade média da nuvem (α = 1) de 8,34% com Σ completa e 6,71% com Σ
  diagonal.
- **FIA:** 83,4% das carteiras sorteadas têm Sharpe maior que o BTG ALPHA (0,190); 10,4% têm
  ao mesmo tempo menos risco e mais retorno.

**Carteira oficial e estresse (ADR 0007, sem piso):** pesos iguais (12,5% em cada uma das 8
séries) → retorno 12,10% a.a., volatilidade 7,64%, Sharpe 0,3173. Com ±5 p.p. e 10.000
variações (semente 42): volatilidade de 5,76% a 9,89% e retorno de 11,21% a 12,98% (P5–P95);
Sharpe máximo sorteado 0,5130; 47,9% das variações com Sharpe maior que a informada e 12,6%
que a dominam; 0,66% dos pesos truncados em zero; desvio médio dos pesos 3,80 p.p. Com
±10 p.p. os pesos zerados sobem para 10,66% e com ±20 p.p. para 26,64%.

**Estresse com o piso de 10% (ADR 0008, o que a tela mostra por padrão):** volatilidade de
6,56% a 8,82% e retorno de 11,67% a 12,61% (P5–P95); Sharpe máximo sorteado 0,4225; 43,6%
das variações com Sharpe maior que a informada e 12,5% que a dominam; nenhum peso abaixo
de 10% (29,7% dos pesos exatamente no piso); desvio médio dos pesos 2,14 p.p. Com ±2, ±10 e
±20 p.p. o Sharpe máximo sorteado é 0,3815, 0,4422 e 0,4603.

**Fronteira de Markowitz (ADR 0008), 8 séries:**

| | Sem piso (= Otimizador do grupo) | Piso de 10% por ativo selecionado (padrão) |
|---|---|---|
| Variância mínima | 0,25% de vol., 9,68% a.a.: CDI 99,4% | 5,67% de vol., 11,32% a.a.: BRL 24%, CDI 16%, 10% nos outros seis |
| Máximo Sharpe | 0,6647, 4,74% de vol., 12,83% a.a.: IMA-B5 66,3%, S&P BRL 25,2%, BRL 8,5% | 0,4603, 8,87% de vol., 13,76% a.a.: S&P BRL 30%, 10% nos outros sete |
| Pesos iguais × fronteira | +2,54 p.p. no mesmo risco (14,63%); −3,99 p.p. no mesmo retorno (3,65%) | +0,88 p.p. no mesmo risco (12,97%); −1,15 p.p. no mesmo retorno (6,48%) |

- Tempo: 457 ms para 50 pontos com piso (299 ms sem). Só ativos de risco (IBOV, S&P BRL,
  BTG ALPHA): sem piso, 100% S&P BRL (Sharpe 0,6124); com piso de 10%, S&P BRL 80%, IBOV
  10%, BTG ALPHA 10% (0,5605).
- **Perfis do BTG (ADR 0009)** nas 8 séries, μ e Σ da janela completa:

| Perfil | Carteira-modelo | μ | σ | CDI + | σ esperada (BTG) | Target (BTG) |
|---|---|---:|---:|---:|---:|---:|
| P1 | CDI 75%, IMA-B5 10%, IMA-B 15% | 9,88% | 1,40% | 0,21 p.p. | 1,0% | CDI + 1,0 |
| P2 | CDI 62,5%, IMA-B5 7,5%, IMA-B 20%, IMA-B5+ 2,5%, IBOV 2,5%, S&P BRL 2,5%, BTG ALPHA 2,5% | 10,39% | 2,94% | 0,72 p.p. | 2,5% | CDI + 1,5 |
| P3 | CDI 55%, IMA-B5 5%, IMA-B 20%, IMA-B5+ 5%, IBOV 5%, S&P BRL 5%, BTG ALPHA 5% | 10,86% | 4,33% | 1,19 p.p. | 4,0% | CDI + 2,0 |
| P4 | CDI 45%, IMA-B5 5%, IMA-B 20%, IMA-B5+ 7,5%, IBOV 8,75%, S&P BRL 5%, BTG ALPHA 8,75% | 11,19% | 6,07% | 1,52 p.p. | 5,5% | CDI + 3,0 |
| P5 | CDI 35%, IMA-B5 5%, IMA-B 20%, IMA-B5+ 10%, IBOV 11,25%, S&P BRL 7,5%, BTG ALPHA 11,25% | 11,68% | 7,58% | 2,01 p.p. | 7,0% | CDI + 3,5 |

- **Janela completa (8 séries):** 2.922 pregões, r_f 9,67%, condição de Σ 2,0 × 10⁴, correlação IBOV × S&P BRL
  0,53 e IBOV × IMA-B5+ 0,57. Para referência da seção 9: em 2015–2020 o CDI médio foi 8,42% e em
  2021–2026, 10,93%; no estresse da Covid (46 pregões) a correlação IBOV × S&P BRL foi 0,88.

## 6. Mapa do barema

| O que o barema pede | Onde está |
|---|---|
| 10.000 carteiras com pesos aleatórios normalizados (soma 1) | `estressar_carteira()` (tela, a partir da carteira informada) e `simular_carteiras()` (referência) · seção 4.3 · testes de pesos |
| Retorno, volatilidade e Sharpe de cada carteira, corretos | Seção 4.2 · teste contra o laço em Python puro e a fórmula de 2 ativos |
| Aceita de 2 a 20 ativos, menos de 10 s, vetorizado | Seção 4.4 · testes de limite e de desempenho |
| Dispersão legível, cor por Sharpe, região eficiente identificável | `docs/figures/nuvem.png` · tela de Monte Carlo · seção 4.5 |
| Leitura escrita da nuvem e por que a simulação não substitui a otimização | `docs/leitura_nuvem.md` · seção 5.3 (convergência e distância ao ótimo) |
| Integrado às funções da Sprint 2 | `analyze()` em `preparar_mercado()` · calendário da B3 do Coletor (Sprint 1) |
| SPEC antes do código, com plano de testes, casos-limite e caso com os dados do grupo | Esta SPEC (primeiro commit) · seções 5.2 e 5.3 |
| README com instruções de execução; docstrings | `README.md` · docstrings em `montecarlo/` |
| ADRs individuais em `docs/adr/` | ADRs 0001 a 0009, autor Hugo Montan |

## 7. Fora de escopo

- Otimização além da fronteira com piso: a Capital Allocation Line fica para a Sprint 4; o
  SLSQP daqui é conferido contra o `otimizar()` do Otimizador (Sprint 3).
- Venda a descoberto, alavancagem, custos de transação e **bandas por classe por perfil**
  (mínimo e máximo por classe): o responsável pediu só o piso por ativo por enquanto
  (ADR 0008, "Quando revisar").
- Áreas Cliente e Acompanhamento da plataforma: não têm tela nesta sprint; a casca recebe
  as abas delas quando existirem.
- Interpretação por LLM (Sprint 5). A leitura curta da tela é um modelo de texto com números.
- Autenticação, persistência de análises e deploy: a plataforma roda localmente.
- Atualizar a base: a análise usa a planilha entregue pelo parceiro.
- Cenários de 1 ano para uma carteira (trajetórias correlacionadas, VaR, CVaR, chance de
  bater o CDI) e regimes de covariância (μ e Σ de períodos diferentes): existiram até a
  versão 1.6 e saíram por decisão do responsável; ficam para o simulador da Sprint 5.

## 8. Decisões registradas

| ADR | Decisão |
|---|---|
| 0001 | Base do BTG com 8 séries simuláveis (sem IHFA e IRF-M), BTG ALPHA como FIA e ativo, CDI como classe e r_f, pregões da B3, janela derivada da completude dos dados |
| 0002 | Pesos por Dirichlet com α = 1 (exploração de referência; substituída pela 0007 na tela) |
| 0003 | n = 10.000 e vetorização com `einsum` |
| 0004 | Borda eficiente por faixas de volatilidade e rótulo da melhor sorteada |
| 0005 | Stack FastAPI + React/Vite + ECharts em canvas, tudo na pasta do artefato |
| 0006 | Identidade visual do BTG: tokens de cor, Inter e logo oficial no header |
| 0007 | Nuvem a partir da carteira informada: ruído aditivo nos pesos, truncado em zero e renormalizado, amplitude em p.p. |
| 0008 | Fronteira de Markowitz na tela com piso por ativo selecionado (10%), nuvem projetada no mesmo conjunto, SLSQP conferido contra o Otimizador, distância da carteira informada |
| 0009 | Classes e perfis P1–P5 do BTG Portfolio Solutions nas séries da base; Retorno absoluto em liquidez; alvos só na API |
| 0010 | CAL na plataforma pelo pacote `cal` da Sprint 4 (fonte única, sem reimplementação); carteira ótima do perfil = mistura de Tobin na vol-alvo, alternativa sem alavancagem e fronteira com piso da S3 só como comparação; desvio por classe com banda de 5 p.p. |

Todas de Hugo Montan, no modelo do gist do professor (o mesmo `0000-template.md` das sprints
anteriores): contexto, critérios, opções, decisão, impacto numérico nos dados do grupo,
quando revisar e confirmação.

## 9. Limitações

- **A nuvem não é a fronteira.** Mesmo com 100.000 sorteios sobre o espaço inteiro o Sharpe
  máximo (0,6289) fica abaixo do ótimo (0,6647); a nuvem de estresse é local à carteira
  informada e chega ainda menos longe (0,5130 com ±5 p.p. sem piso; 0,4225 com o piso). Por
  isso a tela desenha a fronteira de Markowitz por cima da nuvem (ADR 0008).
- **A fronteira da tela é sobre os ativos com peso e com o piso de 10% por ativo.** Com 8
  ativos sobram 20% para otimizar e a fronteira fica curta (5,67% a 8,87% de volatilidade,
  máximo Sharpe 0,4603 contra 0,6647 sem piso). Não é a fronteira do Otimizador (7 classes
  com IHFA e IRF-M, sem piso).
- **Os perfis-modelo do BTG rendem menos que o target** (CDI + 0,2 a + 2,0 contra + 1,0 a
  + 3,5): Retorno absoluto (20%) e crédito privado viram CDI ou IMA-B, porque a base não tem
  essas séries (ADR 0009).
- **O ruído aditivo trunca pesos em zero e desloca a média dos pesos pequenos** (ADR 0007):
  10,66% dos pesos zerados com ±10 p.p. em pesos de 12,5%, sem o piso. Com o piso ligado
  (padrão) nada é truncado em zero, mas 29,7% dos pesos ficam exatamente no piso. Achar o ótimo exige resolver o problema de otimização.
- **μ e Σ são médias históricas da janela inteira** (2015–2026). São estimativas ruidosas do
  futuro e mudam com a janela: o CDI médio foi 8,42% em 2015–2020 e 10,93% em 2021–2026, e
  na Covid (20/02 a 30/04/2020) a correlação IBOV × S&P BRL subiu de 0,53 para 0,88. O motor
  não oferece outros regimes nesta versão.
- **IMA-B é quase a combinação de IMA-B5 e IMA-B5+** (correlação de 0,993 com o IMA-B5+).
  Entra porque a decisão foi usar todas as séries. Isso piora o condicionamento de Σ.
- **BTG ALPHA é um FIA, não o FOF.** A primeira versão desta SPEC o tratava como a cota do
  fundo de fundos; o responsável corrigiu em 18/11/2026. É renda variável Brasil (correlação
  0,88 com o IBOV).
- **Dados parados:** IHFA e BTG ALPHA sem valor novo desde 18/11/2026 (base de 26/11/2026; na
  da S3, desde 10/11/2026).
- **O Otimizador usa outro universo** (7 classes, com IHFA e sem CDI, IMA-B e BRL) e termina
  em 30/10/2026. A nuvem deste motor só entra no `grafico_final()` dele quando os universos e
  as janelas coincidirem.
- **Revisão 26/11/2026, o que a base de 12 séries traz de limitação:** (i) o IDA DI (σ 0,88%,
  Sharpe 1,08) domina o ótimo sem piso (89,7%) e deixa a nuvem de exploração abaixo do melhor
  ativo isolado; (ii) com 12 séries a 8,33% o piso padrão de 10% da ADR 0008 degenera (soma 100%)
  e a evidência usa 5%; (iii) as carteiras-modelo com IHFA ficam 0,6 a 1,2 p.p. acima da σ
  esperada pelo BTG, e `perfil_mais_proximo` das carteiras-modelo P2–P4 cai no perfil seguinte;
  (iv) o gross-up de 0,85 do IDA IPCA é uma regra fixa do parceiro, não calculada da base.
  O IHFA voltou à simulação como proxy de Retorno absoluto (decisão do responsável).
