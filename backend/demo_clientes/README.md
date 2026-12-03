# DEMO: clientes fictícios e assistente do banker

Prévia para a Sprint Review 3 (19/11/2026). **Não versionada** (`.git/info/exclude`) e fora do escopo da
Sprint 3. O desenho completo está em [DESIGN.md](DESIGN.md). Todos os clientes são **fictícios**, e a tela
mostra a faixa "Dados fictícios" em toda página de cliente.

O banker abre um dos 5 clientes (um por perfil P1–P5), vê o resumo com os alertas, a suitability em dois
eixos (capacidade × tolerância; DESIGN §4.1), a carteira ótima do perfil, abre a carteira no Monte Carlo e
conversa com um assistente que responde a partir da base de conhecimento (KB) do cliente, simula "e se"
chamando o motor e propõe notas que só são gravadas quando o banker clica em "Salvar". A aba
"Acompanhamento" (DESIGN §12) mostra a carteira de clientes numa tabela, por severidade dos alertas.

Todos os comandos abaixo rodam a partir de `backend/`, com o Python do venv.

## 1. Configurar a chave da OpenAI

A chave fica **só** em `backend/.env` (excluído do git), nunca no frontend nem em variável `VITE_*`:

```
OPENAI_API_KEY=<sua chave>
OPENAI_MODEL_CHAT=<modelo da conversa; vazio = gpt-5.5>
OPENAI_MODEL_AUX=<modelo auxiliar: resumo rolante, memória, resumos de nota; vazio = gpt-5.4-mini>
OPENAI_MODEL=<reserva para os dois quando o específico está vazio>
OPENAI_REASONING=<esforço de raciocínio da conversa: low (padrão), minimal, medium, high ou off>
```

O `gpt-5.5` foi escolhido em 19/11 comparando `gpt-5.5`, `gpt-5.4` e `gpt-4.1` no chat real (relatório da
Task 7 em `.sdd/task-7-report.md`). O adaptador não envia `temperature` (o `gpt-5.5` recusa). Desde 26/11
a conversa usa a Responses API com `previous_response_id` (DESIGN §11); a Chat Completions fica como reserva.
Desde 26/11 (tarde) a conversa vai com `reasoning: {effort: low}` (`OPENAI_REASONING`) e `text: {verbosity:
low}`; se o modelo recusar um dos dois, o adaptador repete a chamada sem ele (DESIGN §11.3).

O app carrega o `.env` ao subir, sem sobrescrever variáveis já definidas no ambiente. Sem chave, a lista e
o resumo dos clientes funcionam normalmente; o chat responde `503 chave_ausente` (a tela mostra
"Assistente indisponível: configure OPENAI_API_KEY"), a não ser que haja uma resposta gravada no ensaio
(seção 4). A chave nunca aparece em resposta, mensagem de erro ou log: `GET /clientes` só informa
`llm: {configurado, modelo}`.

O que vai à OpenAI (26/11): as regras (`prompt.md`), um cabeçalho do cliente (ficha resumida com a
suitability em dois eixos, alertas com o detalhe e os números, índice das notas e memória, ~3,7 KB) e, por
ferramenta, só o que a pergunta exige: nota lida, seção do contexto numérico (inclusive as alocações e
descrições do perfil P1–P5 do material do BTG, decisão do responsável, DESIGN §2), simulação. A conversa não
é reenviada a cada turno: o backend encadeia o `previous_response_id` pelo `conversa_id` que a tela devolve.
Na suitability, o modelo auxiliar só **propõe** respostas por item a partir da ficha e das notas; quem
calcula o perfil é a regra e quem confirma é o banker.

## 2. Gerar os clientes

```
.venv\Scripts\python.exe -m demo_clientes.gerador                               # notas por template, sem rede
.venv\Scripts\python.exe -m demo_clientes.gerador --narrativa                   # a LLM reescreve as notas (precisa da chave)
.venv\Scripts\python.exe -m demo_clientes.gerador --manter-narradas --llm-aux   # como a KB real foi regenerada em 26/11
```

Grava, para os 5 clientes, `dados/<id>/ficha.json` (com o bloco `suitability` em dois eixos, DESIGN §4.1),
3 notas em `dados/<id>/notas/` (reunião de suitability, ligação, evento de vida — mesmo construtor da
migração, sem passo extra), `indice.json` e `memoria.md`, e imprime a tabela id · perfil declarado ·
capacidade/tolerância→perfil · perfil pela carteira · alertas. O gerador confere, antes de gravar, que a
suitability de cada cliente dá os eixos e as inconsistências esperados na semente e que o problema plantado
aparece nos alertas derivados; se algo não bater, falha sem gravar nada. Gerar de novo substitui a ficha e
as notas do gerador; as notas aprovadas pelo banker ficam. `--manter-narradas` preserva as notas `ligacao` e
`evento-de-vida` já existentes (narradas pela LLM em 19/11) e reescreve só a `reuniao-de-suitability`, cujo
texto descreve a suitability; `--llm-aux` faz os resumos das notas e a memória pelo modelo auxiliar (10
chamadas; sem ele, por regra).

| Cliente | Capacidade | Tolerância | Perfil pela regra | Limitante | Inconsistências |
|---|---|---|---|---|---|
| Carlos (P1) | P2 | P1 | P1 | tolerância | — |
| Marina (P2) | P3 | P2 | P2 | tolerância | — |
| Bruno (P3) | P4 | P3 | P3 | tolerância | — |
| Patrícia (P4) | P4 | P5 | P4 | capacidade | — |
| Rafael (P5) | P4 | P5 | **P4** | capacidade | declarado P5 ≠ calculado P4; liquidez em 6 meses com tolerância P5 |

### 2.1 KB em notas (26/11/2026)

A KB de cada cliente é `ficha.json` + `notas/AAAA-MM-DD-<slug>.md` (frontmatter: `id`, `tipo` ∈ objetivo |
restricao | evento | reuniao | decisao | anotacao, `data`, `titulo`, `resumo` ≤ 140 caracteres, `links`,
`origem` ∈ gerador | banker | chat) + `indice.json` (regenerado a cada gravação) + `memoria.md` (fatos
consolidados, ≤ 1,5 KB, reescrita só quando o banker aprova uma nota). Números do motor não ficam em nota.
O histórico antigo (`historico/*.md`, `anotacoes.jsonl`) foi convertido uma vez:

```
.venv\Scripts\python.exe -m demo_clientes.migrar_kb [--cliente ID ...] [--manter-legado] [--sem-llm]
```

Com chave, os resumos e a memória saem do modelo auxiliar (20 chamadas para os 5 clientes); sem chave (ou
com `--sem-llm`), da primeira frase de cada registro e da ficha. Rodar de novo não duplica notas. Desde
26/11 o `gerador` grava as notas direto: `migrar_kb` só serve para uma KB no formato antigo. Esquema
completo: DESIGN §10.

| Perfil declarado | Cliente | Problema plantado (alerta esperado) |
|---|---|---|
| P1 | Carlos Almeida | 20% em IBOV leva a volatilidade para a faixa de outro perfil (`fora_do_perfil`) |
| P2 | Marina Teles | Alinhada ao P2, mas a fronteira rende ≥ 1 p.p. a mais no mesmo risco (`longe_da_fronteira`) |
| P3 | Bruno Okada | IMA-B5+ acima de 40% da carteira (`concentracao`) |
| P4 | Patrícia Lemos | 12% em BRL contra 0% de Moedas nos perfis do BTG (`moedas`) |
| P5 | Rafael Moreira | BTG ALPHA acima de 40% e CDI insuficiente para o aporte na startup (`concentracao` + `liquidez`) |

O problema plantado fica na ficha só para esta tabela: não vai para a tela nem para o prompt.

## 3. Subir a API da demo

```
.venv\Scripts\python.exe -m uvicorn demo_clientes.app:app --port 8000
```

É a API do motor inteira (`/saude`, `/series`, `/perfis`, `/monte-carlo`…) mais as rotas `/clientes`;
nenhum arquivo de `montecarlo/` muda. O frontend chama `http://127.0.0.1:8000` (ou `VITE_API_URL`), então
pare antes o uvicorn da API original nessa porta. O frontend sobe como sempre (`npm run dev`).

| Rota | Corpo | Resposta |
|---|---|---|
| `GET /clientes` | — | `{clientes: [{id, nome, idade, profissao, cidade, patrimonio_total, perfil_declarado, perfil_carteira, alertas: [{id, titulo, severidade}]}], llm: {configurado, modelo}}`, por perfil declarado |
| `GET /clientes/{id}` | — | `{ficha, historico, anotacoes, indice, memoria, contexto, alertas}`; `contexto.perfil_btg` traz também `classes_na_base` |
| `POST /clientes/{id}/chat` | `{mensagens: [{papel: "banker" \| "assistente", texto}], conversa_id?}` | `{resposta, simulacoes, nota_proposta: {titulo, texto, tipo}, numeros_sem_fonte, origem, modelo, conversa_id, uso}` |
| `POST /clientes/{id}/anotacoes` | `{titulo, texto, tipo?}` | a nota gravada `{id, tipo, data, titulo, texto, origem: "chat"}`; regenera `memoria.md` |
| `GET /clientes/{id}/suitability` | — | `{suitability, perfil_declarado, itens (com opções), pares (números do motor), fonte_pares}` |
| `POST /clientes/{id}/suitability/extrair` | — | `{itens: [{…, proposta: {pontos, opcao, origem, evidencia: {trecho, nota}, confianca} \| null}], pares, aviso}`; nada é gravado |
| `POST /clientes/{id}/suitability` | `{respostas: {item: pontos}, aplicar_perfil?}` | o estado novo + `nota` (`decisao` gravada); `entrada_invalida` 400 se faltar item |
| `GET /acompanhamento` | — | `{clientes: [{id, nome, perfil_declarado, perfil_carteira, banker, alertas (com detalhe), severidade_maxima, ultima_nota, notas_por_tipo, total_notas, indice}]}`, por severidade |

`conversa_id` volta no pedido seguinte para o backend encadear o `previous_response_id` (sem ele, ou se o
processo reiniciou, a conversa inteira do corpo é usada). `uso` = `{chamadas, tokens_entrada, tokens_cache,
tokens_saida, modelo}` do turno; a tela mostra "N chamadas · X tokens, Y% em cache". Toda chamada também vai
para `demo_clientes/logs/tokens.jsonl`; resumo por cliente e dia:

```
.venv\Scripts\python.exe -m demo_clientes.uso [--arquivo CAMINHO]
```

Medição antes × depois da arquitetura de 26/11 (15 perguntas com a chave real), a repetição depois dos
ajustes da tarde (detalhe dos alertas no cabeçalho + `reasoning low`) e uma conversa de 10 turnos encadeada
× sem encadeamento (`docs/medir_conversa.py`): `docs/medicao_tokens.md`.

Erros no padrão da API (`{code, message, details}`): `cliente_desconhecido` 404, `chave_ausente` 503,
`llm_indisponivel` 502, `entrada_invalida` 400.

Testes da demo (sem rede, com uma LLM falsa que tem as duas interfaces, Responses e Chat Completions):
`.venv\Scripts\python.exe -m pytest demo_clientes/tests -q` (241 em 26/11 à tarde; 180 de manhã).

## 4. Gravar e reproduzir o ensaio

Para apresentar sem depender da rede, as respostas do assistente podem ser gravadas antes e reproduzidas
na hora. O modo vem da variável `DEMO_ENSAIO` (no ambiente ou no `.env`):

- `DEMO_ENSAIO=gravar`: cada resposta que vem da OpenAI é gravada em `ensaio/<id do cliente>.json`, com a
  pergunta normalizada como chave (minúsculas, sem acento, espaços colapsados e sem pontuação final).
  Faça o roteiro de perguntas de cada cliente pela tela com a chave configurada.
- `DEMO_ENSAIO=reproduzir`: se a pergunta tem resposta gravada, ela volta sem chamar a OpenAI, com
  `origem: "ensaio"`; se não tem, o chat segue para a OpenAI.
- Sem a variável (ou com outro valor), o ensaio só é usado como reserva: sem chave, ou se a OpenAI falhar,
  a rota devolve a resposta gravada (se houver) em vez do erro.

No PowerShell, para uma sessão: `$env:DEMO_ENSAIO = "reproduzir"` antes de subir o uvicorn. Uma variável
já definida no ambiente vale mais que a linha do `.env`.

O roteiro padrão já vem gravado por linha de comando (não precisa de `DEMO_ENSAIO` no `.env`):

```
.venv\Scripts\python.exe -m demo_clientes.gravar_ensaio [--cliente ID ...] [--modelo MODELO]
```

Para cada cliente, manda pelo chat real as 3 sugestões que a tela mostra (mesmo texto de
`frontend/src/clientes/sugestoes.ts`, para o clique na sugestão encontrar a gravada) e uma pergunta livre
("Resuma este cliente em 3 frases para eu abrir a reunião."), cada uma numa conversa nova, e imprime o tempo,
os números sem fonte e as conferências das regras do prompt (heurísticas: ainda pedem leitura). A nota
proposta no "Anote…" não é gravada na KB. Perguntas fora desse roteiro só existem no ensaio se forem feitas
pela tela com `DEMO_ENSAIO=gravar`.

## 5. Limitação da conferência de números

Todo percentual e todo p.p. da resposta é conferido contra os números do contexto do cliente, da ficha,
das simulações e dos parâmetros conhecidos (piso de 10% e limiares dos alertas), com tolerância pelas
casas citadas; a tela mostra "números conferidos" ou "N números sem fonte". A conferência aceita o valor
vindo de **qualquer** campo de qualquer fonte: **um número inventado que coincida com algum valor do
contexto passa como conferido**. Sharpe, valores em R$ e números sem `%`/`p.p.` não são conferidos.
"Números conferidos" quer dizer "todo número citado existe nas fontes", não "cada número está no lugar
certo".

## 6. Remover a demo

`git checkout` **não** serve: `Casca.tsx` e `MonteCarlo.tsx` também têm mudanças não commitadas de 19/11.
Antes da primeira edição da demo, as cópias originais de `App.tsx`, `components/Casca.tsx` e
`pages/MonteCarlo.tsx` foram guardadas em `pre-demo/`, e os trechos da demo nesses arquivos estão entre
os marcadores `DEMO clientes (início)` e `DEMO clientes (fim)`.

O script `remover.sh` desta pasta (Git Bash) confere que os três arquivos só diferem das cópias nos
trechos marcados, restaura as cópias e apaga `frontend/src/clientes/` e, por último,
`backend/demo_clientes/` (incluindo a KB, as anotações e o ensaio). O `backend/.env` fica fora dessa lista
e guarda a chave: apague-o à mão se não for mais usá-la. Depois, volte a subir a API original
(`.venv\Scripts\python.exe -m uvicorn montecarlo.api:app --port 8000`).
