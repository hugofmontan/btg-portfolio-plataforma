# ADR 0006: identidade visual do BTG com tokens de cor, fonte Inter e logo oficial no header

- Status: aceito; revisado em 02/12/2026 (casca e componentes do protótipo de alta fidelidade no Figma, logo oficial mantido: ver a seção "Revisão 02/12/2026" no fim)
- Data: 2026-11-18
- Decisores: Hugo Montan
- Consultados: SPEC §4.8; CSS público de `btgpactual.com` (lido em 18/11/2026; sem snapshot versionado); tema da apresentação da Sprint 2 do grupo (`Sprint 02/Apresentação/Apresentação S2 PPT.pptx`, `ppt/theme/theme1.xml`); frontend do Coletor da Sprint 1; decisão de Hugo Montan (responsável pelo artefato) em 18/11/2026 ("um azul mais BTG" no header e o logo oficial, arquivo fornecido por ele); WCAG 2.1 (critérios 1.4.3 e 1.4.11)
- Informados: Grupo 4
- Dados: valores de `frontend/src/styles/tokens.css` e `frontend/src/tema.ts`; contraste (fórmula da W3C) e distância de cor ΔE76 (CIELAB) calculados por `docs/evidence/contraste_adr0006.py`; largura dos algarismos a 14 px medida no Chrome headless por `docs/evidence/largura_algarismos_adr0006.mjs`; logo `frontend/public/logo-btg.png` (716 × 278 px, RGBA)

## Contexto e problema
A tela desta sprint é a base da plataforma que o gestor do BTG Wealth vai usar, e o parceiro
precisa se reconhecer nela. O gestor lê colunas de números: os 8 pesos da tabela de pesos,
as métricas das 10 séries na tabela de performance, e retorno, volatilidade, Sharpe e a
diferença em p.p. de cada peso na coluna da carteira clicada. Comparar 12,10% com 9,67% de
relance exige a vírgula na mesma posição em todas as linhas, o que depende de cada algarismo
ter a mesma largura. No gráfico, a cor de cada variação é o Sharpe dela, e o gestor precisa
ler "mais escuro = melhor" sem legenda. Não há manual de marca do parceiro nem protótipo no
Figma: existem o site público, o tema das apresentações do grupo e o arquivo do logo que o
responsável forneceu. A primeira versão da casca (header na base escura `#05132A`, nome do
produto em texto e menu lateral) voltou com o pedido dele: "um azul mais BTG" e o logo.

## Critérios de decisão
- Reconhecível como BTG à primeira vista: o azul da marca e o logo.
- Cada cor com origem declarada e um único lugar para mudar (tokens), para as telas das
  Sprints 4 e 5 herdarem sem rediscutir.
- Legível: todo par texto/fundo da tela com contraste ≥ 4,5:1 (AA); algarismos de largura
  igual nas colunas numéricas.
- Sem infringir a marca: fonte com licença aberta; logo restrito a este protótipo.
- Escala do Sharpe legível sem legenda e sem disputar cor com a fronteira, que é vermelha.

## Opções consideradas
- Opção A: tokens com os azuis e neutros do site, mais o vermelho de alerta e o azul claro do
  tema S2; Inter com `tabular-nums`; header em `#001E61` com o logo oficial e as abas; escala
  sequencial de azuis para o Sharpe.
- Opção B: paleta da apresentação S2 (`#0B2A4A`, `#1B4F8A`, `#3E7CC1`) com Arial, sem fonte web.
- Opção C: a Moderat, fonte do site do BTG, baixada e servida pelo app.
- Opção D: tema neutro, sem identidade do parceiro, até o BTG mandar um manual.
- Opção E: primeira versão: header em `#05132A`, nome do produto em texto e menu lateral.
- Opção F: escala divergente para o Sharpe (`#C0392B` → claro → `#05132A`).

## Decisão
Escolhemos a Opção A, decisão de Hugo Montan (responsável pelo artefato), 18/11/2026.
- **Cores do site** (lidas em 18/11/2026): `#05132A` (base e texto), `#001E61`, `#10408D`,
  `#195AB4`, `#2B74DF`, `#6BAAFF` (azuis) e `#E6E7EA`, `#B4B8BF` (neutros).
- **Cores do tema S2** (`theme1.xml`): `#A9C7E8` (`accent3`, degrau claro da escala do Sharpe),
  `#C0392B` (`accent6`, alerta: fronteira, máximo Sharpe, melhor sorteada e o FIA na
  performance), `#EEF3F9` (`lt2`, fundo dos botões de amplitude pressionados e da linha em
  destaque) e `#8C9BAB` (`accent5`, borda e linha do CDI na figura da evidência).
- **Tons próprios do grupo:** `#0B2859` e `#549CFF` completam a escala de azuis entre os
  vizinhos do site (luminosidade L* 17,0 entre 14,4 e 28,6; 64,1 entre 49,9 e 68,8); os
  neutros `#233446`, `#323335`, `#4A5A6E`, `#F4F7FA` e os fundos de aviso e alerta; na paleta
  das séries da performance, `#8C939D`, `#1F7A7A`, `#B7862B` e `#56677F`.
- **Regra:** nenhuma cor literal fora de `tokens.css` e `tema.ts`; o canvas lê os tokens por
  `cssVar()`.
- **Header:** `#001E61` (`--btg-900`), com o logo oficial em branco (arquivo fornecido pelo
  responsável, convertido para fundo transparente; o original não está no repositório) e as
  abas "Performance dos ativos" e "Monte Carlo" na mesma linha. `#05132A` fica como texto.
- **Fonte:** Inter (SIL Open Font License) em 4 pesos pelo Google Fonts, com
  `font-variant-numeric: tabular-nums` nas colunas numéricas (`.carteira-tabela`, `.tabela`,
  `.sel-pct`, `.sel-diferenca`, `.grafico-rodape` em `app.css`).
- **Escala do Sharpe:** sequencial `#A9C7E8` → `#6BAAFF` → `#2B74DF` → `#10408D` → `#001E61`
  (`ESCALA_SHARPE`), a mesma da figura da evidência (`figura.py::AZUIS_BTG`); a barra à
  direita do gráfico tem alças (`calculable`) e o tooltip dá o número.

## Consequências
- Bom, porque toda tela nova herda `tokens.css` e `tema.ts`, e a regra é testada.
- Bom, porque a Inter não carregar (sem rede) não desalinha as colunas: a reserva `system-ui`
  (Segoe UI no Windows) já tem algarismos de largura igual (0,00 px de diferença, medido).
- Ruim, porque a Inter não é a Moderat: a tipografia é parecida, não idêntica.
- Ruim, porque o logo é marca registrada do parceiro: fora do projeto com o BTG ele sai e o
  header volta ao nome em texto da Opção E.
- Ruim, porque os dois degraus claros da escala do Sharpe ficam abaixo de 3:1 sobre o branco
  do cartão (1,7:1 e 2,4:1): as variações de Sharpe mais baixo são as menos visíveis; o
  tooltip e as alças da barra dão o número, e o Sharpe alto está nos degraus escuros.
- Ruim, porque as cores do site não têm snapshot: a origem de 8 tokens só é conferível no
  site, não a partir do repositório.

### Impacto numérico
Tudo por `docs/evidence/contraste_adr0006.py` e `largura_algarismos_adr0006.mjs`.
- **Algarismos a 14 px, "1111111" contra "8888888":** Inter sem `tabular-nums` 39,88 px contra
  60,64 px (20,77 px de diferença; até 3,35 px entre dois algarismos); Inter com
  `tabular-nums` 63,55 px nos dois (0,00 px). Arial: 6,23 px de diferença com o kerning padrão
  do navegador (o par "11"), 0,00 px com `font-kerning: none`. Segoe UI: 0,00 px.
- **Escala do Sharpe sobre o branco do gráfico** (contraste; ΔE76 para o degrau anterior):
  `#A9C7E8` 1,7:1; `#6BAAFF` 2,4:1 (31,2); `#2B74DF` 4,5:1 (25,6); `#10408D` 9,8:1 (25,4);
  `#001E61` 15,5:1 (15,7). Extremos: ΔE76 72,3. A WCAG 1.4.11 pede 3:1 para elementos
  gráficos: os dois degraus claros não passam.
- **Opção F (divergente `#C0392B` → `#F4F7FA` → `#05132A`):** ΔE76 entre extremos 84,5 e por
  metade 85,3 e 92,5, maior que a sequencial; mas o degrau do meio, `#F4F7FA`, tem 1,1:1 sobre
  o branco, e é no meio da faixa de Sharpe que a maior parte das 10.000 variações cai.
- **Header, branco sobre o fundo:** `#001E61` 15,5:1 (decisão); `#05132A` 18,5:1 (Opção E);
  `#1B4F8A` 8,3:1 (Opção B). Os três passam AAA: o contraste não decide, a marca decide.
- **Pares de texto da tela:** `#05132A` sobre `#F4F7FA` 17,2:1; `#4A5A6E` sobre `#F4F7FA`
  6,6:1; abas inativas (branco a 72% sobre `#001E61`) 8,5:1; branco sobre o botão "Gerar
  fronteira" `#10408D` 9,8:1; amplitude pressionada (`#10408D` sobre `#EEF3F9`) 8,8:1; `#C0392B`
  sobre branco 5,4:1; texto do aviso de amplitude 7,2:1. Todos ≥ 4,5:1.

### Quando revisar
- O fato: o BTG passa a ter um manual de marca ou o grupo fecha um design system (não há
  nenhum dos dois). A troca fica pontual porque
  `tests/test_docs.py::test_nenhuma_cor_literal_nos_componentes` varre `components/`,
  `pages/`, `App.tsx` e `app.css` e quebra se uma cor literal aparecer fora de `tokens.css`
  e `tema.ts`.
- O fato: a plataforma sai do contexto do projeto com o parceiro (repositório público, uso
  fora do BTG). O logo sai de `frontend/public/logo-btg.png` e de `Casca.tsx::LOGO`;
  conferência manual, não há teste.
- O fato: uma auditoria de acessibilidade do parceiro exigir 3:1 nos elementos gráficos
  (WCAG 1.4.11). O degrau claro da escala sobe para um azul ≥ 3:1 sobre o branco; o script
  `contraste_adr0006.py` marca "reprova" em cada degrau abaixo disso (conferência manual).

## Confirmação
`frontend/src/styles/tokens.css` (todos os valores, `--topo-fundo: var(--btg-900)`);
`frontend/src/tema.ts` (`ESCALA_SHARPE`, `PALETA_SERIES`, `PALETA_RESERVA`, `cores()`);
`frontend/src/hooks/useECharts.ts::cssVar`; `frontend/index.html` (Inter 400, 500, 600 e 700);
`frontend/src/styles/app.css` (`.topo`, `.aba`, `tabular-nums`); `frontend/src/components/Casca.tsx`
(logo e abas); `frontend/public/logo-btg.png`; `backend/montecarlo/figura.py::AZUIS_BTG`.
Teste: `tests/test_docs.py::test_nenhuma_cor_literal_nos_componentes`. Evidência:
`docs/evidence/contraste_adr0006.py` e `docs/evidence/largura_algarismos_adr0006.mjs`.
Capturas: `docs/figures/tela-monte-carlo*.png` (4) e `tela-performance.png`.

## Prós e contras das opções
### Opção A: tokens do site e do tema S2, Inter com `tabular-nums`, logo oficial, escala sequencial
- Bom, porque o parceiro se reconhece, cada valor tem origem e as colunas alinham (0,00 px).
- Ruim, porque a fonte não é a oficial, o logo só vale dentro do projeto e os degraus claros
  da escala ficam abaixo de 3:1.
### Opção B: paleta da apresentação S2 com Arial
- Bom, porque o grupo já usa, não depende de rede e a Arial já tem algarismos de largura
  igual: basta `font-kerning: none` para alinhar (6,23 px de diferença sem isso).
- Ruim, porque `#1B4F8A` e `#3E7CC1` não estão no site do BTG, e o tema não tem uma escala
  sequencial para o Sharpe.
### Opção C: Moderat baixada do site
- Bom, porque a tipografia seria idêntica à do BTG.
- Ruim, porque redistribui uma fonte comercial sem licença.
### Opção D: tema neutro
- Bom, porque não assume nada sobre a marca nem usa a imagem registrada.
- Ruim, porque o parceiro não se reconheceria na base da sua própria plataforma.
### Opção E: header em `#05132A`, nome em texto, menu lateral (primeira versão)
- Bom, porque não usa a imagem registrada e tem o maior contraste no header (18,5:1).
- Ruim, porque `#05132A` lê como preto, não como o azul do BTG, como o responsável apontou.
### Opção F: escala divergente para o Sharpe
- Bom, porque separa mais os extremos (ΔE76 84,5 contra 72,3) e os vizinhos (85 a 93 contra
  16 a 31).
- Ruim, porque o meio da faixa, onde a nuvem se concentra, fica em 1,1:1 sobre o branco, e o
  vermelho já é a cor da fronteira, do máximo Sharpe e da melhor sorteada no mesmo gráfico.

## Mais informações
[SPEC §4.8](../../SPEC.md). [ADR 0005](0005-stack-fastapi-react-echarts-na-pasta-do-artefato.md)
(stack da tela). [ADR 0008](0008-fronteira-de-markowitz-na-tela-com-piso-por-ativo-selecionado.md)
(fronteira em vermelho por cima da nuvem). Evidência: [contraste](../evidence/contraste_adr0006.py),
[algarismos](../evidence/largura_algarismos_adr0006.mjs). Tema da apresentação S2:
`../../../../Sprint 02/Apresentação/Apresentação S2 PPT.pptx` (`ppt/theme/theme1.xml`).
Site do BTG: `btgpactual.com`, lido em 18/11/2026; não há snapshot versionado.

Histórico: a primeira versão desta ADR registrava a Opção E, e o nome do arquivo trazia a
opção rejeitada ("wordmark"); a pedido do responsável em 18/11/2026 o header passou ao azul
`#001E61` com o logo oficial, e o arquivo foi renomeado para `...logo-oficial.md`. Os
contrastes daquela versão (16,6:1, 6,8:1, 9,7:1, 14,6:1) foram recalculados pelo script.

## Revisão 02/12/2026: casca e componentes do protótipo de alta fidelidade

O grupo fez o protótipo de alta fidelidade no Figma ("Protótipo de Alta Fidelidade - BTG W&M",
páginas Design System, Componentes e Fluxo Principal). O Design System dele parte destes
mesmos tokens, então **as cores e a escala do Sharpe não mudam**; o que muda é a casca e o
acabamento dos componentes. Decisão de Hugo Montan em 02/12/2026: identidade e navegação do
protótipo; funcionalidades que a plataforma ainda não tem (modos Cliente/Técnico, simulador
"E se", proposta e aceite, bloqueio RI-02) ficam de fora.

- **Marca:** o logo oficial em PNG continua no header, seguido de "PORTFOLIO" (o protótipo
  usa um monograma "BT" + texto; na primeira versão desta revisão o monograma entrou, e no
  dia seguinte o responsável pediu a volta do logo do BTG; `monograma-btg.svg` ficou em
  `public/` sem uso). Sem o selo "Modo Banker" e sem "Grupo 04 · Inteli" à direita (decisão
  dele; o selo de modo não teria função).
- **Navegação:** duas áreas na barra, **Clientes** e **Simulação carteiras** (03/12/2026; antes
  "1. Cliente", "2. Carteira" e "3. Acompanhamento", que saiu), em abas de 40 px logo ao lado da
  marca (o protótipo as centraliza; o responsável preferiu junto da marca), ativa em `--btg-700`
  com borda `--btg-400`; sub-navegação branca de 62 px com as telas da área (1.1 Carteira de
  clientes, 1.2 Ficha; 2.1 Mercado, 2.2 Monte Carlo) e o selo do cliente em sessão.
- **Rodapé:** barra branca de 42 px com a proveniência dos dados e o aviso de escopo.
- **Assistente:** fica só no chat da aba Agente da ficha do cliente (o botão flutuante e a
  gaveta lateral do protótipo entraram e saíram no mesmo dia, a pedido do responsável).
- **Tokens novos** (todos do protótipo): `--btg-50`, `--sucesso*`, `--aviso`,
  `--alerta-borda`, `--alerta-texto`, `--texto-secundario`, `--texto-marca`,
  `--texto-sobre-escuro`, `--ia-fundo`, `--ia-borda`, `--raio-sm`, `--raio-modal`,
  `--sombra-gaveta`, `--sombra-fab`. Fonte mono: IBM Plex Mono 500 (SIL OFL), Google Fonts.
- **Tipografia:** título de página 22/28 Bold; corpo 13/19; rótulos de cartão e de tabela
  10/14 Semi Bold maiúsculo com 0,5 px; botão primário 40 px em `--btg-900`.
- **Contraste dos pares novos** (fórmula da W3C): aba inativa `#A9C7E8`/`#001E61` 8,9:1;
  aba ativa branco/`#10408D` 9,8:1; sub-aba inativa `#4A5A6E`/`#F4F7FA` 6,6:1; selo
  `#10408D`/`#EEF3F9` 8,8:1; soma válida `#125449`/`#EAF5F2` 7,9:1; "zerar" `#8F251A`/branco
  8,6:1; rodapé `#4A5A6E`/branco 7,0:1. Todos ≥ 4,5:1.
- A regra "nenhuma cor literal fora de `tokens.css` e `tema.ts`" continua valendo e
  testada (`test_docs.py`); os SVGs do protótipo em `public/` trazem as cores no próprio
  arquivo (branco e `#6BAAFF`).

