# Leitura da nuvem de Monte Carlo

## Revisão 26/11/2026: a base de 12 séries

A base nova do BTG tem 12 séries (as 10 da S3 mais IDA IPCA e IDA DI, crédito privado), todas
simuláveis por decisão do responsável, com o retorno do IDA IPCA dividido por 0,85 (gross-up:
ativos isentos comparados na mesma base, instrução do BTG). Janela derivada de 02/02/2015 a
18/11/2026 (2.928 pregões), r_f 9,68%, semente 42. A evidência e a figura
`figures/nuvem.png` foram regeneradas com esses dados; os números desta seção vêm de lá.

**A carteira informada e o estresse.** Pesos iguais nas 12 séries (8,33% cada) dão 11,54% a.a.
com 6,02% de volatilidade (Sharpe 0,3097). Com 12 ativos, o piso padrão de 10% da tela vale
mín(10%, 8,33%) = 8,33% em todos e soma 100%: só a própria carteira é viável, e a nuvem e a
fronteira viram um ponto. A evidência usa **piso de 5%**: com ±5 p.p. a volatilidade vai de
4,73% a 7,54% e o retorno de 11,04% a 12,16% (P5–P95); 42,9% das variações têm Sharpe maior que
a informada e 11,8% a dominam; 24,8% dos pesos ficam exatamente no piso; a melhor sorteada tem
Sharpe 0,4685. A fronteira de Markowitz com o mesmo piso vai de 3,29% (variância mínima: CDI
33%, BRL 14%, IDA DI 8%, 5% nos demais) a 9,71% de volatilidade; o máximo Sharpe é **0,5474**
(S&P BRL 41,2%, BRL 8,8%, 5% nos outros dez). No mesmo risco da carteira informada a fronteira
rende 12,88% (**+1,34 p.p.**); o mesmo retorno existe com 3,98% de volatilidade (**−2,04 p.p.**).

**O IDA DI muda o problema.** O índice de debêntures CDI+ rende 10,63% a.a. com 0,88% de
volatilidade: Sharpe isolado **1,079**, mais que qualquer carteira sorteada. O ótimo sem piso
(o problema do Otimizador) vai a Sharpe **1,2960** com 89,7% em IDA DI, 6,5% em IMA-B5, 2,8% em
S&P BRL e 1,0% em dólar; na S3 era 0,6647 com 66% em IMA-B5. A nuvem de exploração (Dirichlet
α = 1, 10.000 carteiras) chega a 0,6664 e, pela primeira vez, fica **abaixo do melhor ativo
isolado**: o sorteio uniforme espalha peso em todos os 12 ativos, e só a otimização concentra
onde o Sharpe está. A convergência confirma: 0,5263 com 100 carteiras, 0,5781 com 1.000,
0,6664 com 10.000 e 0,7821 com 100.000, contra 1,2960. A conclusão da S3 fica mais forte, não
mais fraca: sortear mostra o espaço; resolver o problema acha o ponto.

**IHFA e IRF-M de volta, perfis com séries próprias.** O IHFA (Sharpe 0,043) e o IRF-M (0,110)
entram na nuvem como Retorno absoluto e Renda fixa pré-fixado. Os perfis P1–P5 do BTG passam a
usar IDA DI para o crédito CDI+, IDA IPCA para o crédito IPCA+ e IHFA para o Retorno absoluto;
na base nova ficam com 1,64 / 3,54 / 4,92 / 6,65 / 8,16% de volatilidade, de 0,6 a 1,2 p.p.
acima do que o BTG espera (1 / 2,5 / 4 / 5,5 / 7%). A carteira de pesos iguais (6,02%) fica
mais perto do Perfil 4. Nada disso aparece no gráfico: os perfis continuam só na API (ADR 0009).

O texto abaixo é a leitura da S3 (base de 10 séries, 8 simuláveis) e fica como registro; os
números dele são os daquela base.

## Leitura da S3 (base de 10 séries, 8 simuláveis)

Base do BTG, 8 séries simuláveis (as 10 da base menos o IHFA, índice de fundos multimercado,
e o IRF-M, prefixado, que ficam só como referência), janela completa derivada dos dados (02/02/2015 a
10/11/2026, 2.922 pregões da B3), semente 42. Os números vinham da evidência daquela versão,
gerada por `python -m montecarlo`; a evidência versionada hoje é a da base de 12 séries.

## A carteira informada e o estresse dos pesos

(A figura `figures/nuvem.png` versionada é a da base de 12 séries, piso de 5%; a desta seção
era a da base da S3.)

A tela parte de uma **carteira informada** pelo gestor. Na evidência, a carteira oficial tem
pesos iguais: 12,5% em cada uma das 8 séries, o que dá 12,10% a.a. de retorno esperado com
7,64% de volatilidade (Sharpe 0,3173). O anel preto no gráfico é essa carteira. Cada ponto em
volta é uma variação dela: os pesos sacudidos com ±5 p.p. de amplitude, truncados em zero,
renormalizados (ADR 0007) e levados ao conjunto que a regra do gestor permite: **no mínimo
10% em cada ativo selecionado** (ADR 0008).

Só com esse sacolejo, a volatilidade vai de 6,56% a 8,82% e o retorno de 11,67% a 12,61%
(faixa de 5% a 95% das 10.000 variações). Quase metade das variações (43,6%) tem Sharpe
maior que a carteira informada, e **12,5% têm ao mesmo tempo menos risco e mais retorno**:
há folga para melhorar a alocação sem trocar nenhum ativo. A melhor variação sorteada chega
a Sharpe 0,4225, bem acima da informada, e mesmo assim não é a carteira ótima dentro da mesma
regra (0,4603).

A tela desenha, por cima dessa nuvem, a **fronteira eficiente de Markowitz** (ADR 0008),
resolvida por SLSQP sobre os mesmos ativos e com a mesma regra: piso de 10% em cada ativo
selecionado, sem teto. Com 8 ativos, sobram só 20% para otimizar, e por isso a fronteira é
curta (5,67% a 8,87% de volatilidade). Ela mostra o que o sorteio não alcança: no mesmo
risco da carteira de pesos iguais (7,64%), a fronteira rende 12,97% a.a., **0,88 ponto
percentual a mais**; e o mesmo retorno (12,10%) existe na fronteira com 6,48% de
volatilidade, **1,15 ponto a menos**. A carteira de máximo Sharpe com a regra (0,4603) tem
30% em S&P BRL e 10% em cada um dos outros sete. Sem a regra (o problema do Otimizador do
grupo), o máximo Sharpe seria 0,6647 com 66% em IMA-B5, 25% em S&P BRL e 9% em BRL, e com
só ativos de risco a carteira ótima iria a 100% no melhor deles: é o que a regra evita.

A regra também muda a nuvem: nada é truncado em zero, mas 29,7% dos pesos sorteados ficam
exatamente no piso de 10%. Sem o piso (ADR 0007), com ±5 p.p., 0,66% dos pesos sorteados são
truncados em zero; com ±10 p.p., 10,66%; com ±20 p.p., 26,64%, e a tela avisa quando a
amplitude é alta para os pesos informados.

Os perfis do BTG Portfolio Solutions (ADR 0009) não aparecem no gráfico, por decisão do
responsável: o gráfico é só dos ativos. Também não há botão de perfil na tabela; as
carteiras-modelo P1 a P5 ficam em `GET /perfis`, e a API devolve o alvo de cada um (volatilidade esperada de 1% a 7%,
retorno de CDI + 1 a CDI + 3,5) e o perfil mais próximo. A carteira de pesos iguais, com
7,64% de volatilidade, fica mais perto do Perfil 5, mas com 12,5% em dólar e 37,5% em bolsa
está fora de qualquer perfil do BTG (Moedas é 0% em todos).

## Referência: o espaço inteiro (ADR 0002)

As seções abaixo descrevem a nuvem de exploração, sorteada sobre todas as alocações
possíveis (Dirichlet α = 1, 10.000 carteiras), que a evidência mantém como referência para a
pergunta do parceiro: se sortear não basta, o que basta?

### O que a nuvem mostra
## O que a nuvem mostra

Cada ponto é uma carteira com **os mesmos oito ativos**; só os pesos mudam. Mesmo assim, as
10.000 carteiras vão de 1,48% a 19,29% de volatilidade e de 8,32% a 18,67% de retorno
esperado. A escolha dos pesos importa tanto quanto a escolha dos ativos: a diferença entre a
carteira de menor e a de maior retorno da nuvem é de 10,3 pontos percentuais ao ano, sem
trocar nenhum ativo.

A cor mostra o Índice de Sharpe sobre o CDI (9,67% a.a. na janela). As carteiras escuras
ficam na parte de cima e à esquerda: mais retorno para o mesmo risco. As claras ficam
embaixo e à direita, e algumas rendem menos que o CDI com muito mais risco.

### Onde a fronteira eficiente vai se formar

A linha vermelha é a **borda superior esquerda da nuvem**: em cada faixa de volatilidade, a
carteira sorteada de maior retorno. Abaixo dela, toda carteira tem outra com mais retorno
para o mesmo risco, então nenhuma delas interessa ao gestor. A fronteira eficiente de
Markowitz, que o Otimizador calcula com SLSQP, vai passar **por cima** dessa borda, não por
ela: a borda é feita de carteiras sorteadas, e sortear raramente acerta a combinação exata.

Os pontos pretos são os ativos isolados. O S&P BRL (20,39% a.a., 17,50% de volatilidade) é
o melhor ativo sozinho pelo Sharpe (0,612), e mesmo assim a borda da nuvem passa à esquerda
dele: combinar o S&P BRL com renda fixa dá o mesmo retorno com menos risco, ou mais retorno
com o mesmo risco. É a diversificação em ação.

### O FIA dentro da nuvem

O losango é o BTG ALPHA, um fundo de ações de gestão ativa do BTG (FIA, renda variável
Brasil): 13,73% a.a. com 21,31% de volatilidade e Sharpe 0,190. **83,4% das carteiras
sorteadas têm Sharpe maior**, e 10,4% têm ao mesmo tempo menos risco e mais retorno. Com as
mesmas classes da base, há muita combinação acima do fundo. Essa comparação é o argumento
visual para o gestor; a ressalva está na ADR 0001: o fundo entra no sorteio como mais uma
alocação em bolsa, ao lado do IBOV.

### Por que a melhor sorteada não é a ótima

A melhor carteira entre as 10.000 da exploração tem Sharpe 0,6199, com 13,06% a.a. e 5,46% de
volatilidade, concentrada em IMA-B5 (53%), S&P BRL (27%), BRL (9%) e CDI (6%).
Ela **não** é a carteira ótima. A carteira de máximo Sharpe, calculada por otimização
(SLSQP, usado aqui só como referência nos testes), tem Sharpe **0,6647** e composição
parecida: 66% IMA-B5, 25% S&P BRL e 9% BRL. A sorteada chega perto, mas não é a ótima; e com
a regra do piso de 10% a ótima é outra (0,4603, S&P BRL 30% e 10% nos demais).

Mais sorteios não fecham essa distância. O Sharpe máximo da nuvem é 0,5826 com 100
carteiras, 0,5929 com 1.000, 0,6199 com 10.000 e 0,6289 com 100.000. Cada vez que o número
de carteiras é multiplicado por 10, o ganho é de cerca de 0,01, e a distância até o ótimo é
de 0,04. Deixar o sorteio mais agressivo também não resolve: com α = 0,1 (carteiras
concentradas) o máximo chega a 0,6601, ainda abaixo de 0,6647.

O motivo é geométrico. Com 8 ativos, o conjunto de todas as alocações possíveis tem 7
dimensões. A carteira ótima é um ponto nesse espaço; um sorteio uniforme cai perto dele
com probabilidade que cai rápido com a dimensão. Monte Carlo mostra o espaço; a otimização
acha o ponto. É por isso que o Otimizador e a Sprint 4 (Capital Allocation Line) existem.

### O papel das correlações

A nuvem tem esta forma por causa da matriz de covariância, não só das volatilidades. Com a
Σ completa, a volatilidade média das 10.000 carteiras é 8,34%; se as correlações fossem
zero, seria 6,71%. As correlações positivas entre as classes de risco (IBOV e S&P BRL têm
0,53 na janela inteira) impedem que a diversificação reduza o risco tanto quanto a soma das
partes sugere.

Isso muda com o período. No estresse da Covid (20/02 a 30/04/2020), a correlação entre IBOV e
S&P BRL sobe para 0,88 e a entre IBOV e IMA-B5+ para 0,81: a nuvem encolhe e sobe de risco,
porque as classes caem juntas. O motor usa a janela inteira (2015–2026) para μ e Σ; a
consequência é que o risco mostrado é o médio do período, não o de uma crise, e isso fica
registrado como limitação na SPEC (§9).

### Para o parceiro

Se 10.000 tentativas não bastam para achar a melhor carteira, o que basta? **Resolver o
problema**: minimizar a volatilidade para cada retorno-alvo, com os pesos somando 1 e sem
venda a descoberto. É o que o Otimizador faz nesta sprint e o que a Capital Allocation Line
completa na próxima. A nuvem é o palco: ela mostra ao gestor o que está em jogo quando ele
escolhe pesos, e mostra ao cliente que o fundo de hoje tem muitas alternativas melhores
dentro das mesmas classes.
