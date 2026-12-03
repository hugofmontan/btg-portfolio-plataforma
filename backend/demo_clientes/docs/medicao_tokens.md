# Medição de tokens: antes × depois da arquitetura de 26/11/2026

**Data:** 26/11/2026. **Modelo nas duas rodadas:** `gpt-5.5` (chave real, `DEMO_ENSAIO` desligado).
**Roteiro:** as 3 sugestões da tela de cada um dos 5 clientes (as mesmas 15 perguntas do ensaio, sem a
pergunta livre), cada uma numa conversa nova, em sequência por cliente. Como as perguntas do mesmo cliente
rodam em seguida, o cache automático de prompt da OpenAI já estava quente a partir da 2ª pergunta de cada
cliente nas duas rodadas.

- **Antes** = código de 19/11 (Chat Completions, `prompt.md` de 6,9 KB + a KB inteira em JSON no system
  prompt, ~15,3 KB): `docs/medir_antes.py` envolve o adaptador da época só para capturar `usage`; nada do
  projeto foi alterado para medir. Dados brutos: `docs/medicao_antes.jsonl`.
- **Depois** = código de 26/11 (Responses API com `previous_response_id`, regras + cabeçalho do cliente,
  5 ferramentas): `docs/medir_depois.py`; os tokens vêm do log `logs/tokens.jsonl`. Dados brutos:
  `docs/medicao_depois.jsonl`.

Tokens em cache = `usage.prompt_tokens_details.cached_tokens` (antes) e
`usage.input_tokens_details.cached_tokens` (depois).

## Preços assumidos

Lista pública da OpenAI (openai.com/api/pricing), consultada em 26/11/2026, por 1 milhão de tokens:

| Modelo | Entrada | Entrada em cache | Saída |
|---|---|---|---|
| gpt-5.5 | US$ 2,50 | US$ 0,25 | US$ 15,00 |
| gpt-5.4-mini (auxiliar; não entra nas 15 perguntas) | US$ 0,75 | US$ 0,075 | US$ 4,50 |

Custo = (entrada − cache) × 2,50 + cache × 0,25 + saída × 15,00, por milhão.

## Resultado por cliente (15 perguntas)

### Antes (19/11): 25 chamadas

| Cliente | Chamadas | Entrada | Em cache | Saída | Custo | Tempo |
|---|---|---|---|---|---|---|
| bruno-okada | 5 | 28.548 | 18.944 (66%) | 973 | US$ 0,0433 | 19,5 s |
| carlos-almeida | 5 | 26.836 | 18.944 (71%) | 1.177 | US$ 0,0421 | 18,3 s |
| marina-teles | 5 | 27.107 | 18.944 (70%) | 975 | US$ 0,0398 | 15,3 s |
| patricia-lemos | 5 | 28.076 | 18.944 (67%) | 780 | US$ 0,0393 | 13,1 s |
| rafael-moreira | 5 | 28.218 | 18.944 (67%) | 813 | US$ 0,0401 | 14,2 s |
| **Total** | **25** | **138.785** | **94.720 (68%)** | **4.718** | **US$ 0,2046** | **80,4 s** |

### Depois (26/11): 33 chamadas

| Cliente | Chamadas | Entrada | Em cache | Saída | Custo | Tempo |
|---|---|---|---|---|---|---|
| bruno-okada | 6 | 21.354 | 10.240 (48%) | 1.295 | US$ 0,0498 | 25,1 s |
| carlos-almeida | 6 | 22.143 | 12.800 (58%) | 1.164 | US$ 0,0440 | 20,2 s |
| marina-teles | 7 | 26.436 | 19.456 (74%) | 1.651 | US$ 0,0471 | 27,7 s |
| patricia-lemos | 7 | 25.871 | 16.384 (63%) | 1.056 | US$ 0,0437 | 21,4 s |
| rafael-moreira | 7 | 25.146 | 16.384 (65%) | 1.231 | US$ 0,0445 | 24,4 s |
| **Total** | **33** | **120.950** | **75.264 (62%)** | **6.397** | **US$ 0,2290** | **118,8 s** |

### Variação

| Medida | Antes | Depois | Variação |
|---|---|---|---|
| Tokens de entrada (15 perguntas) | 138.785 | 120.950 | **−12,9%** |
| Tokens de entrada **fora** do cache (cobrados cheios) | 44.065 | 45.686 | +3,7% |
| Fração em cache | 68% | 62% | −6 p.p. |
| Tokens de saída | 4.718 | 6.397 | +35,6% |
| Chamadas | 25 | 33 | +32% |
| Custo estimado | US$ 0,2046 | US$ 0,2290 | **+11,9%** |
| Tempo total | 80,4 s | 118,8 s | +48% |
| 1ª chamada de cada pergunta (prefixo + pergunta) | 5.243–5.572 tokens (média 5.413) | 3.250–3.322 tokens (média 3.297) | **−39%** |
| Prompt de sistema por cliente | 15,0–15,9 KB | 7,4–7,7 KB (regras 5,4 KB + cabeçalho 2,0–2,3 KB) | −51% |
| Números sem fonte / simulações / notas propostas | 0 / 5 / 5 | 0 / 5 / 5 | igual |

## Leitura

1. **O prefixo caiu 39% e o prompt de sistema 51%**, como esperado: a KB inteira (ficha, 3 notas, contexto
   numérico, perfil do BTG, alertas) saiu do prompt; ficaram regras + cabeçalho de ~2 KB. As ferramentas
   (5,3 KB de JSON, ~1,3k tokens) entram no prefixo e também são cacheadas.
2. **O total de tokens de entrada caiu só 13%, e o custo subiu 12%**, por três motivos:
   - *ferramentas primeiro* custa rodadas: "Como explico o alerta…" passou de 1 chamada (tudo já estava no
     JSON) para 2–3 (o modelo chama `contexto_numerico` para `alertas`, às vezes também `carteira_base` ou
     `perfil_btg`); cada rodada reenvia o prefixo (quase todo em cache, barato) e paga os tokens de saída da
     chamada de ferramenta;
   - *tokens de saída* subiram 36% (argumentos das chamadas de ferramenta e raciocínio contam como saída) e
     são o item mais caro do gpt-5.5 (US$ 15/M): 69% do custo "depois" é saída;
   - o cache já funcionava antes: a Chat Completions cacheia qualquer prefixo idêntico, e as 15 perguntas
     reaproveitavam o system prompt de 15 KB a partir da 2ª pergunta do cliente (4.736 tokens em cache por
     chamada). Neste roteiro de perguntas isoladas, portanto, o "antes" não pagava o prompt inteiro cheio.
3. **Onde a arquitetura nova economiza de fato** (não medido por este roteiro, que é de perguntas isoladas):
   - conversas longas: o resumo rolante (≥ 8 turnos ou > 6k tokens de histórico) troca a cauda da conversa
     por um resumo do modelo barato; antes, a conversa inteira voltava a cada turno sem limite;
   - KB maior: o custo antigo cresce com o tamanho da KB (toda nota em toda chamada); o novo cresce só com o
     índice (uma linha por nota) e com o que a pergunta lê;
   - o que sai do processo: só a nota lida e a seção numérica pedida, não a KB inteira.
4. **Qualidade igual** no roteiro: 0 números sem fonte, 5 simulações e 5 notas propostas nas duas rodadas;
   as respostas "depois" citam a janela e a ressalva do `perfil_proximo` e, em Rafael, ligam o alerta à
   decisão registrada na nota (lida por `ler_nota`).

## Não medido e próximos passos

- **Conversa longa** (8+ turnos) para medir o resumo rolante; o ensaio só tem perguntas isoladas. Sugestão:
  um roteiro de 10 turnos por cliente, comparando tokens por turno com e sem resumo.
- Duas mudanças pequenas cortariam rodadas e saída, mas reabrem decisões do responsável, então ficaram
  fora: (a) pôr o `detalhe` dos alertas (com os números) no cabeçalho (+~150 tokens cacheados) elimina uma
  rodada em toda pergunta "explique o alerta"; (b) `reasoning: {effort: "low"}` na conversa reduziria os
  tokens de saída do gpt-5.5.
- Custo da migração da KB (fora das tabelas): 20 chamadas ao gpt-5.4-mini, 5.251 tokens de entrada e
  1.720 de saída ≈ US$ 0,012. A regeneração da memória custa 1 chamada ao auxiliar por nota aprovada.

Reprodução: `cd backend` e `.venv\Scripts\python docs\medir_depois.py <saida.jsonl>` (o `medir_antes.py`
só vale contra o código de 19/11; está guardado como registro do método).


---

# Repetição de 26/11 (tarde): detalhe dos alertas no cabeçalho + `reasoning: low`

**Data:** 26/11/2026, tarde. **Modelo:** `gpt-5.5` (chave real, `DEMO_ENSAIO` desligado), agora com
`reasoning: {effort: "low"}` (`OPENAI_REASONING`, padrão `low`) e `text: {verbosity: "low"}` (aceito pelo
modelo: nenhuma chamada caiu na reserva sem o parâmetro). **O que mudou no prefixo** desde a medição da manhã:
cada alerta vai no cabeçalho como `- Título [id, severidade]: detalhe` (os números do alerta já estão lá; o
`prompt.md` manda usá-los direto), o perfil aparece com a suitability em dois eixos (DESIGN §4.1), entrou o
alerta `desvio_otima` (§5.2) e o gerador passou a gravar a memória (`memoria.md`, ~0,8 KB) — o cabeçalho foi de
~1,7 KB para ~3,7 KB e a 1ª chamada de cada pergunta de ~3,3k para ~3,7k tokens. **Roteiro:** as mesmas 15
perguntas (`docs/medir_depois.py` → `docs/medicao_depois_v2.jsonl`), mesma tabela de preços.

### Depois dos ajustes (26/11, tarde): 30 chamadas

| Cliente | Chamadas | Entrada | Em cache | Saída | Custo | Tempo |
|---|---|---|---|---|---|---|
| bruno-okada | 6 | 23.953 | 17.920 (75%) | 545 | US$ 0,0277 | 14,3 s |
| carlos-almeida | 5 | 18.816 | 13.568 (72%) | 608 | US$ 0,0256 | 16,0 s |
| marina-teles | 7 | 28.214 | 18.432 (65%) | 700 | US$ 0,0396 | 15,2 s |
| patricia-lemos | 6 | 23.023 | 13.824 (60%) | 596 | US$ 0,0354 | 14,3 s |
| rafael-moreira | 6 | 23.970 | 20.480 (85%) | 573 | US$ 0,0224 | 13,4 s |
| **Total** | **30** | **117.976** | **84.224 (71%)** | **3.022** | **US$ 0,1508** | **73,2 s** |

### Variação

| Medida | 19/11 (antes) | 26/11 manhã | 26/11 tarde | Tarde × manhã | Tarde × 19/11 |
|---|---|---|---|---|---|
| Chamadas | 25 | 33 | 30 | −3 | +5 |
| Tokens de entrada | 138.785 | 120.950 | 117.976 | −2,5% | −15,0% |
| Tokens de entrada fora do cache | 44.065 | 45.686 | 33.752 | **−26,1%** | −23,4% |
| Fração em cache | 68% | 62% | 71% | +9 p.p. | +3 p.p. |
| Tokens de saída | 4.718 | 6.397 | 3.022 | **−52,8%** | −35,9% |
| Custo estimado | US$ 0,2046 | US$ 0,2290 | US$ 0,1508 | **−34,2%** | **−26,3%** |
| Tempo total | 80,4 s | 118,8 s | 73,2 s | −38,4% | −9,0% |
| 1ª chamada de cada pergunta | 5.243–5.572 (média 5.413) | 3.250–3.322 (média 3.297) | 3.582–3.752 (média 3.666) | +11% | −32% |
| Números sem fonte / simulações / notas propostas | 0 / 5 / 5 | 0 / 5 / 5 | 0 / **4** / 5 | | |

### Leitura

1. **"Como explico o alerta…" voltou a 1 chamada em 4 dos 5 clientes** (a manhã tinha 2–3): o detalhe está
   no cabeçalho e o modelo não vai mais buscá-lo em `contexto_numerico`. Carlos ainda chamou uma ferramenta
   (2 chamadas), para ler a ficha/perfil antes de explicar o "risco fora do perfil".
2. **`reasoning: low` cortou a saída pela metade** (6.397 → 3.022 tokens): é o item mais caro do gpt-5.5
   (US$ 15/M) e explica a maior parte dos −34% de custo; o tempo caiu junto (−38%). As respostas continuam
   dentro das regras (0 números sem fonte, 5 notas propostas, janela e ressalva do `perfil_proximo` citadas).
3. **O custo agora fica 26% abaixo do código de 19/11**, mesmo com 5 chamadas a mais: o que importa é o que
   sai do cache (−23% contra 19/11) e a saída (−36%).
4. **Uma perda de qualidade a registrar:** na pergunta "E se reduzirmos a renda variável à metade?" de Carlos,
   o modelo não simulou e perguntou para onde levar os 10% (CDI, IDA DI ou proporcional), em vez de assumir o
   CDI como a resposta de 19/11 fazia. É uma resposta razoável para o banker, mas o roteiro conta 4 simulações
   em vez de 5. Com `OPENAI_REASONING=medium` isso pode voltar; não foi medido.

# Conversa de 10 turnos: encadeada × sem encadeamento (26/11, tarde)

**Roteiro** (`docs/medir_conversa.py`, cliente Rafael Moreira): 10 turnos do banker que se seguem — alerta de
concentração → alerta de liquidez → simulação (BTG ALPHA 20% → CDI) → a liquidez da simulação → comparação com
a ótima da CAL → o que o cliente disse na ligação (nota) → inconsistência da suitability → segunda simulação
(metade para S&P BRL) → qual das duas fica mais perto do perfil → anotar. Dois modos, um depois do outro
(cache quente nos dois: a primeira chamada já veio com 3.584 tokens em cache):

- **encadeada**: o `conversa_id` volta a cada turno e o backend manda só a mensagem nova com
  `previous_response_id`; no 9º turno (8 turnos guardados) o resumo rolante entra e a cadeia recomeça
  (`docs/medicao_conversa_encadeado.jsonl`);
- **sem encadeamento**: `conversa_id` nulo em todo turno e a conversa inteira no corpo — o caminho de reserva
  da tela (processo reiniciado), sem resumo rolante (`docs/medicao_conversa_solto.jsonl`).

### Conversa encadeada (`previous_response_id`)

| Turno | Pergunta | Chamadas | Entrada | Em cache | Saída | Custo | Tempo | Obs. |
|---|---|---|---|---|---|---|---|---|
| 1 | Como explico ao cliente o alerta "Concentração num só ativ… | 1 | 3.748 | 3.584 | 146 | US$ 0,0035 | 10,2 s | — |
| 2 | E o alerta de liquidez, está ligado a isso? | 2 | 8.105 | 7.168 | 218 | US$ 0,0074 | 7,0 s | — |
| 3 | E se reduzirmos BTG ALPHA para 20%, levando a diferença pa… | 2 | 9.472 | 7.168 | 417 | US$ 0,0138 | 7,0 s | 1 simulação |
| 4 | Com essa mudança a necessidade de liquidez fica coberta? | 1 | 5.263 | 3.584 | 286 | US$ 0,0094 | 5,3 s | sem fonte: 31,25% |
| 5 | Compare essa carteira simulada com a carteira ótima do per… | 2 | 12.259 | 9.216 | 656 | US$ 0,0198 | 10,5 s | 1 simulação |
| 6 | O que o Rafael disse na ligação de março sobre o BTG ALPHA… | 2 | 14.186 | 7.168 | 130 | US$ 0,0213 | 3,8 s | — |
| 7 | A suitability em dois eixos dele aponta alguma inconsistên… | 1 | 7.356 | 6.656 | 49 | US$ 0,0042 | 1,9 s | — |
| 8 | E se, em vez disso, metade do que sai do BTG ALPHA fosse p… | 2 | 15.657 | 13.312 | 398 | US$ 0,0152 | 6,0 s | 1 simulação |
| 9 | Das duas simulações, qual fica mais perto do perfil declar… | 3 | 11.810 | 8.192 | 862 | US$ 0,0186 | 9,1 s | resumo rolante (gpt-5.4-mini); 2 simulaçãoões |
| 10 | Anote que o Rafael vai decidir sobre a redução do BTG ALPH… | 2 | 12.651 | 10.240 | 117 | US$ 0,0103 | 4,0 s | nota proposta |
| **Total** | | **18** | **100.507** | **76.288 (76%)** | **3.279** | **US$ 0,1233** | **64,8 s** | |

### Conversa sem encadeamento (histórico inteiro a cada turno)

| Turno | Pergunta | Chamadas | Entrada | Em cache | Saída | Custo | Tempo | Obs. |
|---|---|---|---|---|---|---|---|---|
| 1 | Como explico ao cliente o alerta "Concentração num só ativ… | 1 | 3.748 | 3.584 | 148 | US$ 0,0035 | 9,6 s | — |
| 2 | E o alerta de liquidez, está ligado a isso? | 1 | 3.914 | 3.584 | 213 | US$ 0,0049 | 3,9 s | — |
| 3 | E se reduzirmos BTG ALPHA para 20%, levando a diferença pa… | 2 | 9.002 | 6.144 | 404 | US$ 0,0147 | 7,0 s | 1 simulação |
| 4 | Com essa mudança a necessidade de liquidez fica coberta? | 2 | 9.249 | 7.168 | 299 | US$ 0,0115 | 5,8 s | 1 simulação |
| 5 | Compare essa carteira simulada com a carteira ótima do per… | 3 | 15.479 | 11.776 | 619 | US$ 0,0215 | 10,9 s | 1 simulação |
| 6 | O que o Rafael disse na ligação de março sobre o BTG ALPHA… | 2 | 9.702 | 8.192 | 124 | US$ 0,0077 | 3,7 s | — |
| 7 | A suitability em dois eixos dele aponta alguma inconsistên… | 1 | 4.844 | 4.608 | 69 | US$ 0,0028 | 2,0 s | — |
| 8 | E se, em vez disso, metade do que sai do BTG ALPHA fosse p… | 2 | 10.566 | 9.216 | 368 | US$ 0,0112 | 6,6 s | 1 simulação |
| 9 | Das duas simulações, qual fica mais perto do perfil declar… | 2 | 11.583 | 9.216 | 449 | US$ 0,0150 | 6,4 s | 2 simulaçãoões |
| 10 | Anote que o Rafael vai decidir sobre a redução do BTG ALPH… | 2 | 10.847 | 9.216 | 97 | US$ 0,0078 | 3,7 s | nota proposta |
| **Total** | | **18** | **88.934** | **72.704 (82%)** | **2.790** | **US$ 0,1006** | **59,6 s** | |

### Variação (sem encadeamento × encadeada)

| Medida | Encadeada | Sem encadeamento | Variação |
|---|---|---|---|
| Chamadas | 18 (17 gpt-5.5 + 1 gpt-5.4-mini) | 18 | 0 |
| Tokens de entrada | 100.507 | 88.934 | −11,5% |
| Tokens de entrada fora do cache | 24.219 | 16.230 | **−33,0%** |
| Fração em cache | 76% | 82% | +6 p.p. |
| Tokens de saída | 3.279 | 2.790 | −14,9% |
| Custo estimado | US$ 0,1233 | US$ 0,1006 | **−18,4%** |
| Tempo total | 64,8 s | 59,6 s | −8,0% |
| Números sem fonte / simulações / notas | 1 (turno 4) / 3 / 1 | 0 / 2 / 1 | |

### Leitura

1. **Nesta conversa, encadear não economizou tokens — custou 18% a mais.** `previous_response_id` não torna
   o contexto gratuito: a OpenAI reprocessa e cobra a conversa inteira em toda chamada (os `input_tokens`
   crescem com os turnos nos dois modos); o que barateia é o cache de prefixo, e ele cobre o histórico
   reenviado tão bem quanto o encadeado, porque o corpo da tela é o mesmo prefixo estendido a cada turno. O que
   o encadeamento poupa é tráfego do cliente para o backend e para a OpenAI, não tokens cobrados.
2. **Onde a cadeia perdeu:** (a) no 9º turno o resumo rolante (1 chamada ao gpt-5.4-mini, barata) recomeçou a
   cadeia sem `previous_response_id` — o prefixo mudou (resumo + 4 turnos) e o cache caiu (8.192 de 11.810);
   como o resumo não guarda números do motor, o modelo refez as duas simulações (3 chamadas, 862 tokens de
   saída) para comparar; (b) no 6º turno, `ler_nota` com a cadeia inteira custou 14.186 tokens de entrada
   contra 9.702 sem encadeamento; (c) no 4º turno a cadeia citou "31,25%" (uma conta do modelo: 1,25 mi ÷ 4
   mi), o único número sem fonte dos 20 turnos.
3. **Onde ela ganha, e não aparece em 10 turnos curtos:** o resumo rolante é o que limita o crescimento do
   contexto numa conversa longa; sem encadeamento o histórico cresce sem teto (aqui chegou a ~11k tokens por
   chamada no 9º turno) e, passado o limite do cache ou da janela, o custo sobe linearmente. E o cache de
   prefixo da OpenAI não é garantido: numa conversa com pausas (minutos entre turnos) o histórico reenviado
   tende a sair do cache, enquanto a cadeia guardada do lado da OpenAI não depende disso.
4. **Qualidade:** as duas versões responderam as 10 perguntas dentro das regras (janela citada, ressalva do
   `perfil_proximo`, frase da CVM depois das simulações, nota proposta e não gravada). A versão encadeada
   respondeu o 9º turno com as duas simulações refeitas; a sem encadeamento respondeu com os números que já
   estavam no histórico (2 chamadas) — correto, porque o histórico inteiro estava no `input`.

### Decisões que esta medição sugere (não tomadas)

- Subir `MAX_TURNOS` (8) e `TURNOS_MANTIDOS` (4), ou só resumir quando o histórico passar do orçamento de
  tokens: o resumo no 9º turno custou mais do que poupou numa conversa de 10 turnos.
- Guardar no resumo rolante os pesos e os resultados das simulações recentes (hoje o resumo os omite por
  regra), para o modelo não refazer simulações depois do corte.
- Manter `reasoning: low` como padrão; medir `medium` só se as simulações "e se…" voltarem a ficar sem rodar.

Reprodução: `cd backend` e `.venv\Scripts\python docs\medir_depois.py <saida.jsonl>` (15 perguntas) e
`.venv\Scripts\python docs\medir_conversa.py --modo encadeado|solto [--cliente ID] [<saida.jsonl>]` (10 turnos;
≤ 20 chamadas por rodada). Custo das três rodadas desta seção: 30 + 18 + 18 = 66 chamadas, ≈ US$ 0,37.
