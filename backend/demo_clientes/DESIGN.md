# DEMO — Clientes fictícios, base de conhecimento por cliente e chatbot do banker

**Status:** prévia para a Sprint Review 3 (19/11/2026). **Não versionada** (`.git/info/exclude`), fora
do escopo da Sprint 3 (SPEC §9; `leitura.py`: "não usa LLM nesta sprint"). Antecipa o que o
`Projeto/Escopo - BTG Pactual.md` põe na S4 (clientes sintéticos, esquema da KB, suitability) e na S5
(agente, interpretação por LLM). Responsável: Hugo Montan.

**Revisão de 26/11/2026:** a KB passou a notas tipadas + índice + memória (§10) e o chat a "ferramentas
primeiro, prefixo estável, Responses API com `previous_response_id`, resumo rolante, dois modelos e log de
tokens" (§11). As seções 2 a 8 descrevem a demo de 19/11; onde §10/§11 divergem, valem §10/§11.

## 1. Objetivo

O banker abre um cliente fictício, vê o resumo dele (perfil, objetivos, carteira por classe contra o
perfil, alertas), abre a carteira no Monte Carlo e conversa com um assistente que:
1. **responde** sobre o cliente a partir da base de conhecimento (KB) e dos números do motor;
2. **simula** "e se" chamando o motor (`simular_carteira`); todo número vem do motor, nunca da LLM;
3. **anota**: propõe uma nota para a KB, que só é gravada quando o banker clica em "Salvar".

Critério de sucesso: em 2 minutos de demo, para qualquer um dos 5 clientes, o chat explica o problema
plantado daquele cliente com números conferidos, roda uma simulação pedida em linguagem natural e
grava uma nota aprovada.

## 2. Decisões (Hugo, 19/11/2026)

| Decisão | Escolha |
|---|---|
| Quem usa o chat | Banker (o cliente não acessa a ferramenta; Escopo L19-23) |
| Clientes | 5, um por perfil P1–P5; Carlos (P1) e Rafael (P5) das personas da S02 + 3 novos |
| Capacidades | Responder, simular (motor como ferramenta) e anotar (com confirmação) |
| O que vai para a OpenAI | Tudo, inclusive alocações e descrições dos perfis P1–P5 do PDF do BTG (decisão do responsável; o Contrato de Convivência §11 pede anonimização — registrar na apresentação) |
| Provedor | OpenAI (Escopo L93), chave em `backend/.env`, nunca no frontend; desde 26/11 dois modelos: `OPENAI_MODEL_CHAT` (conversa, padrão gpt-5.5) e `OPENAI_MODEL_AUX` (resumo rolante, memória, resumos de nota; padrão gpt-5.4-mini); `OPENAI_MODEL` segue como reserva para os dois (§11.4) |
| KB | 19/11: arquivos carregados inteiros no contexto. **26/11:** notas tipadas + índice + memória; só o cabeçalho vai no prompt e o resto vem por ferramentas (§10, §11) |
| Commit | Nenhum; arquivos novos no exclude, 3 arquivos existentes com edições marcadas `DEMO` |

## 3. Arquitetura

```
backend/
  .env                         OPENAI_API_KEY, OPENAI_MODEL_CHAT, OPENAI_MODEL_AUX (OPENAI_MODEL = reserva) (excluído do git)
  demo_clientes/               (excluído do git)
    app.py                     importa montecarlo.api.app e inclui o router; carrega .env
    rotas.py                   routers /clientes (inclui /clientes/{id}/suitability*) e /acompanhamento
    suitability.py             dois eixos (capacidade × tolerância) → perfil; pares com números do motor; extrair (LLM propõe) e confirmar (banker) (§4.1)
    acompanhamento.py          pilar 4: uma linha por cliente (alertas, severidade, última nota, notas por tipo) (§12)
    kb.py                      KB em dados/<id>/: ficha, notas tipadas (frontmatter), indice.json, memoria.md; notas_de_registros; lê o legado (§10)
    memoria.py                 memoria.md, a linha `resumo` das notas e resumo_suitability (modelo auxiliar ou regra)
    migrar_kb.py               python -m demo_clientes.migrar_kb: historico/ + anotacoes.jsonl → notas + índice + memória (só KB antiga)
    gerador.py                 python -m demo_clientes.gerador [--narrativa] [--manter-narradas] [--llm-aux]: ficha + 3 notas + índice + memória
    contexto.py                ficha + perfil BTG + resumo do motor + desvio da ótima (CAL) + alertas derivados; perdas_dos_perfis; kb_completa
    llm.py                     adaptador: responder (Responses API, previous_response_id), auxiliar (modelo barato), completar (reserva); Uso
    chat.py                    cabeçalho estável + 5 ferramentas + conversas (previous_response_id) + resumo rolante (§11)
    uso.py                     log de tokens logs/tokens.jsonl e `python -m demo_clientes.uso`
    prompt.md                  regras do assistente (faz parte do produto); explicações dos dados ficam nas ferramentas
    verificacao.py             todo percentual da resposta precisa existir no contexto/simulações
    ensaio.py                  grava/reproduz respostas para apresentar sem rede
    dados/<id>/ficha.json, notas/AAAA-MM-DD-<slug>.md, indice.json, memoria.md
    ensaio/<id>.json
    logs/tokens.jsonl          (criado no 1º uso)
    docs/medicao_tokens.md     medição antes × depois de 26/11 (+ JSONL brutos e scripts)
    tests/                     pytest próprio (pytest demo_clientes/tests)
frontend/src/
  clientes/                    (excluído do git)
    apiClientes.ts, apiCal.ts, tipos.ts, ClientesPage.tsx, ClientePage.tsx, Assistente.tsx, CarteiraOtima.tsx,
    Suitability.tsx (§4.1), AcompanhamentoPage.tsx (§12), clientes.css
  App.tsx        DEMO: rotas /clientes, /clientes/:id e /acompanhamento
  components/Casca.tsx  DEMO: abas "Clientes" e "Acompanhamento"
  pages/MonteCarlo.tsx  DEMO: ?cliente=<id> preenche a carteira
```

Execução: `cd backend; .venv\Scripts\python -m uvicorn demo_clientes.app:app --port 8000` (a API atual
continua inteira; só ganha `/clientes`). Frontend inalterado: `npm run dev`.

## 4. Clientes e KB

### 4.1 Suitability em dois eixos (26/11/2026; regra do grupo, não do BTG — o questionário O5 não foi recebido)

Base: material Portfolio Solutions do BTG, p. 8 (o perfil nasce de horizonte, necessidade de liquidez,
tolerância a risco e retorno esperado) e p. 18 (P1–P5: vol. esperada 1 / 2,5 / 4 / 5,5 / 7% a.a.; target
CDI + 1 / 1,5 / 2 / 3 / 3,5). Substitui as 6 perguntas somadas de 19/11. `suitability.py`.

**Capacidade (objetiva)** — cinco itens, cada um de 1 a 5; quatro saem da própria ficha (`respostas_da_ficha`):

| Item | 1 | 2 | 3 | 4 | 5 |
|---|---|---|---|---|---|
| horizonte (anos) | < 2 | 2–4 | 5–9 | 10–14 | ≥ 15 |
| liquidez: fração do investido que pode sair (valor ÷ patrimônio investido) | > 50% | 25–50% | 10–25% | ≤ 10% | nada |
| … ajuste pelo prazo | +0 se ≤ 12 meses; +1 se 13–36; +2 se > 36 (teto 5) | | | | |
| fatia do patrimônio investida aqui | > 75% | 50–75% | 25–50% | 10–25% | < 10% |
| dependência da renda dos investimentos | total | alta | parcial | baixa | nenhuma |
| idade | ≥ 70 | 60–69 | 50–59 | 40–49 | < 40 |

Nível = média dos pontos arredondada (meio para cima): < 1,5 P1; < 2,5 P2; < 3,5 P3; < 4,5 P4; senão P5.

**Tolerância (subjetiva)** — reação a uma queda de 10% e a uma de 20% (vende tudo 1 / reduz 2 / mantém 4 /
aporta 5), experiência com renda variável (1–5) e a **escolha entre pares de carteiras-modelo** "P_k × P_k+1"
(1 = fica no P1 … 5 = aceita o P5 em vez do P4). Nível = o par mais arrojado aceito, limitado pelo **teto das
reações**: vende tudo em 10% ou em 20% → P1; reduz em 10% → P2; reduz em 20% → P3; experiência nenhuma → P2,
pouca → P3, alguns anos → P4. Cada lado do par é descrito com números do motor (`contexto.perdas_dos_perfis`,
`GET /clientes/{id}/suitability` → `pares`): alvo do BTG (CDI da janela + target) e **perda histórica da
carteira-modelo** (`perfis.carteira_do_perfil`, rebalanceada diariamente na janela da base): pior retorno em 12
meses (252 pregões) e queda máxima do pico ao vale. Escolhido por ser o mais barato e exato (uma passagem pelos
retornos, sem sorteio); o estresse do motor varia pesos, não o tempo, e não mede perda. Medido em 26/11 (janela
30/01/2015–18/11/2026, CDI 9,68%): P1 CDI + 1,0 → pior 12 m +2,5%, queda máx. −4,3%; P2 CDI + 1,5 → −0,5% /
−9,3%; P3 CDI + 2,0 → −2,8% / −12,9%; P4 CDI + 3,0 → −5,3% / −16,8%; P5 CDI + 3,5 → −7,6% / −20,3% (todos em
março–abril de 2020). Histórico, não previsão.

**Perfil = min(capacidade, tolerância)**, com `eixo_limitante` (capacidade | tolerancia | ambos) e
`inconsistencias`, nesta ordem: `perfil_declarado` (declarado ≠ calculado), `eixos_distantes` (|capacidade −
tolerância| ≥ 2 níveis), `liquidez_curta` (prazo ≤ 12 meses com tolerância ≥ P4), `horizonte_curto` (horizonte
< 2 anos com tolerância ≥ P3).

**IA assiste, regra decide, banker confirma.** `POST /clientes/{id}/suitability/extrair`: os itens da ficha
saem da ficha (origem `ficha`, confiança 1); os outros cinco o modelo auxiliar (`llm.auxiliar`, JSON) propõe a
partir da ficha + notas, com `evidencia` (trecho e id da nota) e `confianca`; item sem evidência volta vazio e
pontos fora das opções são descartados, não corrigidos. `POST /clientes/{id}/suitability` recebe as respostas
confirmadas (`{respostas: {item: pontos}, aplicar_perfil}`), calcula, grava o bloco em `ficha.json`
(`confirmado_em`, `confirmado_por: "banker"`), muda `perfil_declarado` só com `aplicar_perfil` e grava uma nota
`decisao` ("Perfil confirmado P3: capacidade P4, tolerância P3, limitante tolerância", origem `banker`) pelo
`kb.gravar_nota`, regenerando índice e memória. `GET /clientes/{id}/suitability` devolve o estado. A LLM nunca
define o perfil. Na tela e no prompt: "perfil pela regra de suitability do grupo".

Os 5 clientes (gerador; itens objetivos da ficha + respostas subjetivas da semente, conferidos contra
`eixos_esperados` e `inconsistencias_esperadas`):

| Cliente | Capacidade | Tolerância | Perfil | Limitante | Inconsistências |
|---|---|---|---|---|---|
| Carlos (P1) | P2 (horizonte 3, liquidez 5, fatia 1, dependência 1, idade 2) | P1 (vende tudo; sem experiência; fica no P1) | P1 | tolerância | — |
| Marina (P2) | P3 (4, 3, 1, 5, 4) | P2 (reduz; pouca experiência; aceita P2) | P2 | tolerância | — |
| Bruno (P3) | P4 (4, 4, 2, 5, 4) | P3 (mantém em 10%, reduz em 20%; aceita P3) | P3 | tolerância | — |
| Patrícia (P4) | P4 (5, 4, 2, 5, 3) | P5 (mantém; anos de experiência; aceita P5) | P4 | capacidade | — |
| Rafael (P5) | P4 (5, 2, 2, 5, 5) | P5 (aporta; aceita P5) | **P4** | capacidade | declarado P5 ≠ calculado P4; liquidez em 6 meses com tolerância P5 |

Rafael é o caso em que a regra discorda do declarado: 37,5% do investido precisam sair em 6 meses e 62% do
patrimônio está aqui. O declarado fica P5 (história plantada) e a tela mostra a divergência; o banker pode
confirmar com `aplicar_perfil`.

### 4.2 Os 5 clientes e o problema plantado
A carteira atual de cada um é `carteira_do_perfil(Pk)` com um desvio proposital. O gerador **verifica**
que o desvio aparece nos alertas derivados (§5.2); se não aparecer, falha.

| Perfil declarado | Cliente | Problema plantado (alerta esperado) |
|---|---|---|
| P1 | Carlos Almeida, 64, Porto Alegre, R$ 25 mi, sucessão (S02) | Risco acima do perfil: ~20% IBOV → volatilidade de perfil P3+ (`fora_do_perfil`) |
| P2 | Marina Teles, 47, médica, Recife, R$ 12 mi | Alinhada ao perfil, mas ineficiente: ganho ≥ 1 p.p. no mesmo risco (`longe_da_fronteira`) |
| P3 | Bruno Okada, 41, engenheiro e executivo, Campinas, R$ 9 mi | Concentração em duration longa: IMA-B5+ ≥ 40% (`concentracao`) |
| P4 | Patrícia Lemos, 52, diretora financeira, Belo Horizonte, R$ 30 mi, temporada nos EUA prevista | Exposição a dólar (BRL ≥ 10%) contra Moedas = 0% nos perfis do BTG (`moedas`) |
| P5 | Rafael Moreira, 32, SP, R$ 6,5 mi, sócio de startup (S02) | BTG ALPHA ≥ 40% e precisa de liquidez para aportes (`concentracao` + `liquidez`) |

Nomes novos claramente fictícios; faixa "Dados fictícios" visível em toda tela de cliente.

### 4.3 Esquema da KB
`ficha.json`: `id`, `nome`, `idade`, `profissao`, `cidade`, `familia`, `patrimonio_total`,
`patrimonio_investido_btg`, `horizonte_anos`, `liquidez` ({`necessidade` (texto), `prazo_meses`, `valor` em R$}), `objetivos[]`,
`restricoes[]`, `suitability` (§4.1: {`regra`, `capacidade` {`itens` [{id, nome, pergunta, opcao, pontos}],
`nivel`}, `tolerancia` {`itens`, `nivel`, `nivel_pares`, `teto_reacoes`}, `perfil`, `eixo_limitante`,
`inconsistencias` [{id, texto}], `confirmado_em`, `confirmado_por` ∈ {gerador, banker}}),
`perfil_declarado` ("P1".."P5"), `carteira` ({série simulável: peso decimal, soma 1, 2–8 séries > 0}),
`banker`, `cliente_desde`, `problema_plantado` (texto curto, só para o README da demo, não vai ao prompt).

Até 26/11: `historico/AAAA-MM-DD-<slug>.md` (3 registros por cliente, `# título` e `data:`; **sem números
novos**, só os da ficha) e `anotacoes.jsonl` (uma linha por nota aprovada). Desde 26/11 os dois viraram
notas tipadas (§10) e o `gerador` grava as 3 notas direto em `notas/` (`kb.notas_de_registros`, o mesmo
construtor da migração), mais `indice.json` e `memoria.md`; `migrar_kb` fica só para KBs no formato antigo.

## 5. Contexto e chat

### 5.1 Contexto numérico
`contexto_do_cliente(id)` chama `montecarlo.api.monte_carlo(MonteCarloRequest(pesos=ficha.carteira,
n=2000, semente=42))` e guarda só: `carteira_base`, `perfil_proximo`, `classes_da_carteira`,
`comparacao_fronteira`, `maximo_sharpe`, `variancia_minima`, `estresse` (percentis e frações),
`leitura`, `janela`, `rf`, `diagnostico.alertas`. Remove `nuvem`, `borda`, arrays da `fronteira`.
Soma o perfil declarado do BTG (classes do PDF, classes na base, sub-buckets, target CDI+, vol esperada,
carteira-modelo) e o desvio por classe (carteira − perfil **mapeado na base**: o Retorno absoluto do PDF vai
para o CDI, então comparar com as classes do PDF daria ±10 p.p. para todo cliente). Cache por cliente no processo. Alvo: < 15 KB de JSON.

### 5.2 Alertas derivados (código, não LLM)
`fora_do_perfil` (perfil pela volatilidade ≠ declarado), `desvio_classe` (|desvio| > 5 p.p. em alguma
classe), `concentracao` (algum ativo que não seja o CDI > 40%), `moedas` (BRL > 0), `longe_da_fronteira` (ganho ≥ 1 p.p. no mesmo
risco; medido em 19/11: as carteiras-modelo P1–P5 já ficam 0,08–0,76 p.p. abaixo da fronteira, então 0,5 p.p.
dispararia sem desvio), `liquidez` (`liquidez.prazo_meses` ≤ 12 e peso do CDI × `patrimonio_investido_btg` <
`liquidez.valor`) e, desde 26/11, `desvio_otima` (`montecarlo.cal.desvio_da_otima(carteira, perfil_declarado)`:
classes a mais de 5 p.p. da ótima **sem alavancagem** do perfil na CAL; o detalhe lista as classes e os p.p.;
severidade **baixa**, porque a ótima concentra em IDA DI e S&P BRL e até as carteiras-modelo do BTG ficam 25–43
p.p. fora em pós-fixado — dispara para os 5 clientes; o `contexto_numerico` ganha a seção `desvio_otima`, que a
ferramenta `desvio_classes` devolve). Cada um com `id`, `titulo`, `detalhe` (com os números) e `severidade`
(alta | media | baixa).

### 5.3 Prompt (prompt.md) — regras
Português, tom de colega para o banker; usa só números do contexto ou de `simular_carteira`; cita a
unidade e a janela (30/01/2015–10/11/2026); separa **alvo do BTG (CDI + target, prospectivo)** de
**retorno histórico da janela** (as carteiras-modelo ficam 0,8–1,5 p.p. abaixo do alvo no histórico —
não chamar isso de "abaixo do alvo" sem essa ressalva); o piso de 10% é regra do grupo; o perfil
"mais próximo" compara só volatilidade; nunca recomenda produto, só apoia a conversa do banker
(ressalva CVM 20/2021 quando sugerir mudança); quando o banker pedir para registrar algo, usa
`propor_nota`; respostas curtas (≤ 8 linhas) com no máximo 1 lista.

### 5.4 Ferramentas (function calling)
- `simular_carteira(pesos: {série: peso})` → normaliza para soma 1, valida (séries simuláveis, 2–20 com
  peso) e devolve o mesmo resumo de §5.1 para a carteira nova + diferença para a atual. Erro do motor
  volta como texto para a LLM corrigir.
- `propor_nota(titulo, texto, tipo)` → não grava; devolve a proposta para a tela.
- Desde 26/11, mais `ler_nota`, `buscar_kb` e `contexto_numerico` (§11.2).
Máximo de 4 rodadas de ferramenta por mensagem.

### 5.5 Verificação de números
`verificacao.numeros_sem_fonte(resposta, fontes)`: extrai percentuais e p.p. da resposta, compara
(tolerância 0,05 p.p.) com todos os números do contexto, da ficha e das simulações (em %, decimal e p.p.).
A resposta volta com `numeros_sem_fonte` e a tela mostra "números conferidos" ou "N números sem fonte".

### 5.6 Ensaio
`DEMO_ENSAIO=gravar` grava `{pergunta normalizada → resposta}` por cliente; se a OpenAI falhar (ou
`DEMO_ENSAIO=reproduzir`), a rota devolve a gravada com `origem: "ensaio"`.

## 6. API (contrato para o frontend)

| Método e rota | Corpo | Resposta |
|---|---|---|
| `GET /clientes` | — | `{clientes: [{id, nome, idade, profissao, cidade, patrimonio_total, perfil_declarado, perfil_carteira, alertas: [{id, titulo, severidade}], recente: {fim, janelas: [{id: mes\|m3\|ano\|m12\|m24, nome, desde, carteira, cdi}], doze_meses: {datas, carteira, cdi}}}], llm: {configurado, modelo}}` (`recente` desde 03/12/2026: retorno da carteira de hoje e do CDI em cada janela; `null` sem histórico até o início) |
| `GET /clientes/{id}` | — | `{ficha, historico: [{arquivo, data, titulo, texto}], anotacoes: [{id, tipo, data, titulo, texto, origem}], indice: [{id, tipo, data, titulo, resumo}], memoria: str, contexto: {carteira_base, perfil_proximo, classes_da_carteira, perfil_btg: {id, nome, classes, target_cdi_mais, vol_esperada, pesos}, desvio_classes, comparacao_fronteira, estresse, leitura, janela, rf}, alertas: [...]}` |
| `POST /clientes/{id}/chat` | `{mensagens: [{papel: "banker"\|"assistente", texto}], conversa_id?: str}` | `{resposta, simulacoes: [{pesos, carteira_base, perfil_proximo, classes_da_carteira, comparacao_fronteira, diferenca: {retorno, volatilidade, sharpe}}], nota_proposta: {titulo, texto, tipo} \| null, numeros_sem_fonte: [str], origem: "openai"\|"ensaio", modelo, conversa_id, uso: {chamadas, tokens_entrada, tokens_cache, tokens_saida, modelo} \| null}` |
| `POST /clientes/{id}/anotacoes` | `{titulo, texto, tipo?: "anotacao"}` | a nota gravada `{id, tipo, data, titulo, texto, origem}`; regenera `memoria.md` |
| `GET /clientes/{id}/suitability` (26/11) | — | `{suitability (bloco da ficha), perfil_declarado, itens: [{id, nome, eixo, pergunta, opcoes: [{texto, pontos}]}], pares: [{id, pontos, opcao, de, para}], fonte_pares}` |
| `POST /clientes/{id}/suitability/extrair` | — | `{itens: [{…, proposta: {pontos, opcao, origem: ficha\|notas, evidencia: {trecho, nota}, confianca} \| null}], pares, fonte_pares, aviso}`; nada gravado |
| `POST /clientes/{id}/suitability` | `{respostas: {item: pontos}, aplicar_perfil?: false}` | o mesmo de GET + `nota` (a `decisao` gravada); `entrada_invalida` 400 se faltar item ou pontos sem opção |
| `GET /acompanhamento` (§12) | — | `{clientes: [{id, nome, perfil_declarado, perfil_carteira, banker, alertas: [{id, titulo, severidade, detalhe}], severidade_maxima, ultima_nota: {id, data, tipo, titulo} \| null, notas_por_tipo, total_notas, indice: [{id, data, tipo, titulo}]}]}`, da severidade mais alta para a mais baixa |

Erros no padrão da API (`{code, message, details}`): `cliente_desconhecido` 404, `chave_ausente` 503,
`llm_indisponivel` 502, `entrada_invalida` 400.

## 7. Telas (o básico primeiro)

- **Aba "Clientes"** (primeira aba): tabela/lista com os 5: nome, idade · profissão · cidade, patrimônio,
  perfil declarado → perfil pela carteira, selos dos alertas. Clique abre o cliente.
- **Cliente** (`/clientes/:id`), duas colunas:
  - Esquerda, "Resumo": faixa "Dados fictícios"; perfil (suitability) e patrimônio; objetivos e
    liquidez; carteira por classe × perfil (barras pareadas); alertas; botão **"Abrir no Monte Carlo"**;
    "Histórico e anotações" recolhido (`<details>`).
  - Direita, "Assistente": mensagens; 3 sugestões de pergunta por cliente; caixa de texto; simulação
    mostrada como mini-tabela (retorno, vol., Sharpe, antes → depois); nota proposta como cartão
    "Salvar na base do cliente? [Salvar] [Descartar]"; selo "números conferidos"/"N números sem fonte";
    estado sem chave: "Assistente indisponível: configure OPENAI_API_KEY".
- **Monte Carlo**: `?cliente=<id>` preenche a carteira depois de carregar `/series` e mostra "Carteira de
  <nome>" acima da tabela. Nada mais muda.
- **Suitability em dois eixos** (26/11; cartão `Suitability.tsx` na página do cliente, uma linha em
  `ClientePage.tsx`): duas escalas P1–P5 (capacidade, tolerância), perfil pela regra, eixo limitante,
  inconsistências como chips; botão **"Extrair das notas"** → lista dos 9 itens com a proposta, a evidência
  (trecho + nota, ou "da ficha") e um select por item (o item `pares` mostra os 4 pares com os números do
  motor); checkbox "aplicar como perfil declarado" e botão **"Confirmar perfil"**, que recarrega o cliente.
- **Acompanhamento** (§12, aba depois de "Clientes"): uma tabela, sem gráficos.

Mesmos tokens (`var(--…)`), Inter, `.card`; nenhuma cor hex nova (test_docs.py:100).

## 8. Testes e verificação

- `pytest demo_clientes/tests` (sem rede, OpenAI falso): suitability; gerador determinístico, 5 perfis,
  carteiras válidas, problema plantado detectado; contexto sem arrays e < 15 KB; alertas; verificação de
  números; loop do chat (ferramenta → simulação → resposta; nota proposta; 4 rodadas no máximo); rotas
  com `TestClient`, incluindo `chave_ausente`.
- `pytest` original: 194 passam sem mudança.
- `npm run build` e `npm run lint` limpos.
- Com chave: roteiro de perguntas por cliente gravado em ensaio + capturas no Chrome headless.
- Revisão adversária: números das respostas, vazamento da chave (bundle, logs, respostas de erro), tela.

## 9. Remoção

`git checkout` **não** serve: `Casca.tsx` e `MonteCarlo.tsx` também têm mudanças não commitadas de 19/11.
Antes da primeira edição da demo, cópias dos três arquivos vão para `demo_clientes/pre-demo/`; os trechos
da demo ficam marcados com `DEMO clientes`. `demo_clientes/remover.sh` confere que os três arquivos só
diferem das cópias nos trechos marcados, restaura as cópias e apaga `frontend/src/clientes/` e
`backend/demo_clientes/` (por último).

## 10. Esquema da KB (26/11/2026)

### 10.1 Decisão
A KB inteira em JSON no prompt (§2, §5) custava ~15 KB (~5k tokens) por chamada e misturava fatos do
cliente com números do motor. Agora a pasta `dados/<id>/` tem:

| Arquivo | Conteúdo |
|---|---|
| `ficha.json` | igual a §4.3 (cadastro, liquidez, objetivos, restrições, suitability, perfil declarado, carteira) |
| `notas/AAAA-MM-DD-<slug>.md` | uma nota por arquivo: frontmatter YAML + texto em Markdown |
| `indice.json` | `[{id, tipo, data, titulo, resumo}]`, regenerado em toda gravação de nota; é o que vai no prompt |
| `memoria.md` | fatos consolidados em lista `- `, ≤ 1,5 KB; reescrita **só** quando o banker aprova uma nota (POST /anotacoes) ou na migração |

Frontmatter (`kb.analisar_nota` / `kb.serializar_nota`, subconjunto de YAML sem dependência nova):
`id` (= nome do arquivo sem `.md`, `AAAA-MM-DD-<slug>`), `tipo` ∈ {objetivo, restricao, evento, reuniao,
decisao, anotacao}, `data` (AAAA-MM-DD), `titulo`, `resumo` (uma linha, ≤ 140 caracteres), `links`
(lista de `{tipo, alvo}`: `alvo` é o id de outra nota ou `ficha`; a migração liga cada registro à ficha
e ao registro anterior com `tipo: anterior`), `origem` ∈ {gerador, banker, chat}. **Números do motor
nunca ficam em nota**: resumos e memória gerados pela LLM são recusados se trouxerem `%` (cai a versão por
regra) e o `propor_nota` pede texto sem percentuais.

### 10.2 Leitura, busca e legado
`kb.ler_notas` junta `notas/` com o legado ainda não migrado (`historico/*.md` e `anotacoes.jsonl`), sem
repetir id: o histórico vira nota com `tipo` pelo slug (reunião; ligação → decisão; evento) e `origem:
gerador`, por `kb.notas_de_registros`, o mesmo construtor que o `gerador` usa desde 26/11 para gravar as 3
notas direto (`--manter-narradas` preserva as notas `ligacao` e `evento-de-vida` narradas em 19/11 e reescreve
só a `reuniao-de-suitability`, cujo texto descreve o bloco de §4.1; foi assim que a KB real foi regenerada em
26/11, com `--llm-aux`: 5 resumos + 5 memórias pelo modelo auxiliar). `ler_historico` e `ler_anotacoes` seguem existindo para
o gerador e seus testes: depois da migração, saem das notas (origem `gerador` / diferente de `gerador`).
`kb.buscar_notas(consulta)` é busca por palavras (sem acento e caixa) em título (peso 3), resumo (2) e
texto (1 por ocorrência, até 3). `python -m demo_clientes.migrar_kb` converteu os 5 clientes em 26/11
(resumos e memória pelo modelo auxiliar, 20 chamadas) e apagou o legado; é idempotente.

### 10.3 Memória
`memoria.gerar_memoria(ficha, notas, llm)`: com LLM, o modelo auxiliar consolida o que as notas
acrescentam à ficha (que já vai no cabeçalho; a instrução pede para não repeti-la), até 8 itens com data;
sem LLM ou com resposta inválida (vazia, > 1,5 KB, com `%`, sem `- `), vale `memoria_basica` (ficha +
resumos, da nota mais nova à mais antiga, cortada no limite). Medido em 26/11: 0,4–0,8 KB por cliente.

## 11. Arquitetura de chamadas (26/11/2026)

### 11.1 Prefixo estável + ferramentas primeiro
`chat.instrucoes(k)` = `prompt.md` (só regras, 5,4 KB) + `chat.cabecalho_cliente(k)`: id, uma linha de
identidade, perfil declarado com a suitability em dois eixos (níveis, limitante, inconsistências; §4.1),
horizonte, patrimônio, objetivos, restrições, liquidez, carteira atual (peso por série), alertas e o índice
das notas, mais a memória. Medido em 26/11 (manhã): 1,5–1,65 KB sem memória, 2,0–2,3 KB com ela; instruções
completas 7,4–7,7 KB (~1,9k tokens) + ferramentas 5,3 KB (~1,3k tokens) = prefixo de ~3,3k tokens, byte a
byte igual em todos os turnos do mesmo cliente (o cache automático da OpenAI cobre prefixos ≥ 1.024 tokens;
`prompt_cache_key` = id do cliente). A primeira chamada caiu de ~5,4k para ~3,3k tokens.

**Alertas com detalhe no cabeçalho (26/11, tarde).** A medição da manhã (§11.5) mostrou que "como explico o
alerta…" passou de 1 para 2–3 chamadas, porque o cabeçalho só tinha título e id e o modelo ia buscar o
`detalhe` em `contexto_numerico`. Agora cada alerta vai como `- Título [id, severidade]: detalhe` (os números
do detalhe são fonte para a conferência) e o `prompt.md` diz para usá-los direto. Custo: ~0,7 KB (~150–200
tokens) a mais no prefixo, em cache a partir da 2ª chamada; cabeçalho de ~3,7 KB com memória e instruções de
~9,5 KB.

### 11.2 Ferramentas (`chat.FERRAMENTAS_RESPONSES`; `FERRAMENTAS` é a mesma lista no formato da Chat Completions)
| Ferramenta | O que devolve |
|---|---|
| `ler_nota(id)` | a nota completa (texto, tipo, data, links, origem); `id = "ficha"` devolve a ficha sem `problema_plantado`; id desconhecido → erro com os ids válidos |
| `buscar_kb(consulta)` | `{consulta, resultados: [{id, tipo, data, titulo, resumo}]}` (`kb.buscar_notas`) |
| `contexto_numerico(secao)` | `carteira_base` (+ perfil_proximo, classes), `perfil_btg` (+ alvos_perfis), `desvio_classes` (+ classes e classes_na_base), `comparacao_fronteira` (+ maximo_sharpe, variancia_minima), `estresse` (+ leitura, parametros), `alertas`, `janela` (+ rf, parametros) |
| `simular_carteira(pesos)` | como em §5.4 |
| `propor_nota(titulo, texto, tipo)` | proposta para a tela; `tipo` ∈ TIPOS_NOTA (padrão `anotacao`) |

As explicações dos dados (o que é `perfil_proximo`, `classes_na_base`, estresse…) saíram do prompt e
foram para a descrição de `contexto_numerico`. Máximo de 4 rodadas de ferramenta por mensagem (§5.4).

### 11.3 Responses API com `previous_response_id`
`OpenAILLM.responder(instrucoes, entrada, ferramentas, anterior, chave_cache)` chama
`client.responses.create(model, instructions, input, tools, previous_response_id, prompt_cache_key, store=True,
reasoning={"effort": …}, text={"verbosity": "low"})`. Desde 26/11 (tarde) o esforço de raciocínio vem de
`OPENAI_REASONING` (padrão `low`; `minimal`/`medium`/`high`; `off` não envia o parâmetro) — os tokens de saída
(raciocínio e argumentos de ferramenta contam como saída) eram 69% do custo na medição da manhã — e a
verbosidade vai como `low`. Se o modelo recusar um dos dois (400 que cita o parâmetro), o adaptador repete a
chamada sem ele e não o manda mais nesta instância; qualquer outro 400 sobe. O modelo auxiliar não recebe
nenhum dos dois. `llm.status()` expõe `reasoning` para a tela.
A rota devolve `conversa_id` (uuid) e a tela o manda de volta; `chat.conversas` guarda em memória, por
(cliente, conversa_id), o último id de resposta e os turnos `{banker, assistente}`. Num turno, a 1ª chamada
leva só a pergunta com `previous_response_id` = último id; as rodadas de ferramenta levam só os
`function_call_output` encadeados no id da rodada anterior. Reserva: `conversa_id` desconhecido (processo
reiniciado) ou id recusado pela OpenAI (`NotFoundError`/`BadRequestError`) → a conversa inteira que a tela
mandou vai como `input` numa cadeia nova. LLM sem `responder` (a antiga ou a falsa dos testes antigos) →
`completar` (Chat Completions) com as mesmas instruções e ferramentas.

### 11.4 Resumo rolante e dois modelos
Antes do turno, se a conversa guardada tem ≥ `MAX_TURNOS` (8) turnos ou mais de `ORCAMENTO_TOKENS` (6.000,
estimados por caracteres/4), a parte antiga (tudo menos os últimos `TURNOS_MANTIDOS` = 4) vai ao modelo
auxiliar (`OpenAILLM.auxiliar`, `OPENAI_MODEL_AUX`, `store=False`) com `INSTRUCOES_RESUMO_CONVERSA` (sem
números do motor), e a cadeia recomeça: `input` = resumo + 4 turnos + pergunta, sem `previous_response_id`.
Falha do resumo não derruba a resposta (segue na cadeia). Modelos: `OPENAI_MODEL_CHAT` (gpt-5.5) na
conversa; `OPENAI_MODEL_AUX` (gpt-5.4-mini) no resumo rolante, na memória e nos resumos de nota;
`OPENAI_MODEL` vale para os dois quando o específico está vazio.

### 11.5 Log de tokens e medição
Toda chamada grava em `logs/tokens.jsonl`: `ts, cliente, conversa_id, api (responses|chat), tarefa (chat|
resumo|memoria|resumo_nota), modelo, rodada, tokens_entrada, tokens_cache, tokens_saida, latencia_ms`
(`usage.input_tokens_details.cached_tokens` / `prompt_tokens_details.cached_tokens`). A resposta do chat
traz `uso: {chamadas, tokens_entrada, tokens_cache, tokens_saida, modelo}` e a tela mostra uma linha
("3 chamadas · 2,1k tokens, 68% em cache"). `python -m demo_clientes.uso` resume por cliente e dia.
Medição antes × depois (15 perguntas, chave real): `docs/medicao_tokens.md`; a mesma página traz, desde
26/11 (tarde), a repetição das 15 perguntas depois do detalhe no cabeçalho + `reasoning low` (`medir_depois.py`
→ `medicao_depois_v2.jsonl`) e uma conversa de 10 turnos encadeados (`docs/medir_conversa.py`) medida com
`previous_response_id` e sem encadeamento (histórico inteiro a cada turno).

### 11.6 Testes
`pytest demo_clientes/tests`: 180 em 26/11 de manhã (eram 115); à tarde, com §4.1, §12, o detalhe no
cabeçalho e o `reasoning`: ver o README. Novos: frontmatter e índice (`test_notas.py`), migração
(`test_migrar_kb.py`), log (`test_uso.py`), ferramentas, prefixo, `previous_response_id`, resumo rolante,
uso e cabeçalho com detalhe (`test_chat_responses.py`), Responses API, dois modelos, `reasoning`/`verbosity`
e a reserva quando o modelo os recusa (`test_llm_responses.py`), rotas com `conversa_id`, `tipo`, memória só
na aprovação, suitability e acompanhamento (`test_rotas.py`), dois eixos, pares, extração com LLM falsa e
confirmação (`test_suitability.py`), `desvio_otima` e perdas dos perfis (`test_contexto.py`), agregação
(`test_acompanhamento.py`), gerador em notas e os 5 clientes nos dois eixos (`test_gerador.py`). A LLM falsa
do `conftest` tem as duas interfaces; as dos testes antigos só `completar`, e cobrem a reserva.

## 12. Acompanhamento (pilar 4, 26/11/2026)

Uma tela só (`/acompanhamento`, aba "Acompanhamento" depois de "Clientes"): a carteira de clientes do banker
numa tabela, da severidade mais alta para a mais baixa. `acompanhamento.resumo(raiz)` monta uma linha por
cliente a partir do que a KB e o contexto já têm (`contexto.kb_completa`): perfil declarado e pela carteira,
os alertas derivados de §5.2 (inclusive `desvio_otima`) com título, id, severidade e detalhe, a severidade
máxima (alta > media > baixa > nenhuma), a última nota (data, tipo, título) e a contagem por tipo, ambas de
`indice.json`, mais o índice inteiro. Ordem: severidade máxima, depois número de alertas, depois id.
Nenhum número novo é calculado aqui.

Tela (`AcompanhamentoPage.tsx`): colunas cliente (nome, banker), perfil (declarado e "carteira age como"),
alertas como chips coloridos pela severidade (alta = alerta; média = aviso; baixa = neutro; o detalhe no
`title`), última nota, "N notas: 1 reunião · 1 decisão · 1 evento" num `<details>` recolhido que abre o índice
(data · tipo · título) e o link "abrir" para `/clientes/:id`. Faixa "Dados fictícios". Sem gráficos.

## 13. Performance da carteira do cliente (03/12/2026)

Pedido do Hugo: "na tela dos clientes precisamos dos dados de performance, gráfico histórico, tudo mais".

- **Cálculo** (`performance.py`, rota `GET /clientes/{id}/performance`): pesos de hoje da ficha, rebalanceados
  todo pregão, sobre os retornos diários da janela da base (`retornos_periodo`, IDA IPCA com gross-up), a mesma
  convenção de `contexto.perdas_dos_perfis`. É o histórico que a carteira de hoje teria tido, não o que o cliente
  teve; a tela diz isso. Comparação: carteira-modelo do perfil declarado (`carteira_do_perfil`) e CDI.
- **Conteúdo:** por período (12 meses, 3 anos, 5 anos, desde 2015): base 100 das três linhas, queda desde o pico
  da carteira e métricas (acumulado, ao ano, vol, Sharpe sobre o CDI do período, queda máxima, pior e melhor
  12 meses, só em período maior que 12 meses). Mais o retorno por ano civil (2015 e o ano corrente marcados como
  parciais) e a contribuição de cada ativo ao retorno médio anual (peso × retorno médio anual do ativo).
- **Tela** (`PerformanceCliente.tsx`, largura inteira na ficha, entre a Suitability e a Carteira ótima): período
  no seletor, gráfico base 100 com rótulo no fim de cada linha, gráfico de queda, tabela de métricas e as tabelas
  por ano e por ativo lado a lado.
- **Custo:** ~3 s por carteira; `lru_cache` por (pesos, perfil).
- **Testes:** `tests/test_performance.py` (períodos e linhas, base 100 no início, acumulado = base 100 = produto
  dos anos, carteira rebalanceada recalculada à mão, janelas de 12 meses, contribuição, rota e 404).

## 14. Ficha do cliente em tela de terminal (03/12/2026)

Proposta aprovada pelo Hugo (artifact "Ficha do Cliente Repaginada" v4), sem o painel de alertas, que continuam
na aba Acompanhamento e no contexto do assistente.

- **Casca cheia** (`Casca cheia`): sem título de página; a ficha ocupa a altura entre a sub-navegação e o rodapé.
  Sem rolagem a partir de 1.100 px; abaixo disso os painéis empilham e a página rola (390 px sem rolagem lateral).
- **Sub-abas** por cliente: `/clientes/:id` (Visão geral) e `/clientes/:id/agente` (Agente). Barra do cliente com
  as sub-abas, "Simular no Monte Carlo" e a cadeia de perfis (declarado, suitability, a carteira age como).
- **Visão geral** (`FichaVisao.tsx`): metade gráficos (PERF base 100 com carteira, sugerida do perfil, modelo do BTG
  e CDI; CDI com carteira ÷ CDI e carteira − CDI por ano) e metade perfil (PRFL fatos, suitability em escala e
  objetivos, com "Revisar suitability" abrindo `Suitability.tsx` numa janela; RISK métricas contra sugerida, modelo e
  alvo do perfil, com vol de 12 meses na faixa do regime ou queda desde o pico; COMP classes e posições).
- **Agente** (`FichaAgente.tsx`): base de conhecimento (memória fixada e notas com busca e filtro por tipo), leitor da
  nota (`GET /clientes/{id}/notas/{nota}`, rota nova) ou formulário para subir uma nota (texto ou arquivo .md/.txt,
  `POST /clientes/{id}/anotacoes` com `origem: "banker"`, até 20.000 caracteres) e o `Assistente.tsx`. Na aba
  Agente o botão flutuante do assistente some.
- **Performance** (`performance.py`): linha `sugerida` (quando `data/carteiras_sugeridas.json` existe), bloco
  `sugerida` (pesos, classes, fração da nuvem no regime) e bloco `risco` (faixa do regime, alvo, vol de 12 meses de
  carteira, sugerida e modelo, queda de carteira e sugerida; reduções guardam o pico da vol e o fundo da queda).
- Saíram da ficha o bloco da CAL (`CarteiraOtima.tsx`, sem uso) e as tabelas grandes de `PerformanceCliente.tsx`
  (sem uso). Testes: `tests/test_performance.py` (sugerida, risco, nota por id e upload do banker).
- **Ajustes de 03/12/2026 (pedido do Hugo):** o painel PRFL mostra só o "perfil encaixado" (a suitability em escala e
  a janela "Revisar suitability" saíram; a suitability detalhada volta depois); o assistente fica só no chat da aba
  Agente (saiu o botão flutuante e a gaveta, `GavetaAssistente.tsx` sem uso); as abas da barra superior ficam logo
  ao lado da marca.

