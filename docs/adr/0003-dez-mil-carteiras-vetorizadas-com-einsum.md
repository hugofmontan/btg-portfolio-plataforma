# ADR 0003: 10.000 carteiras por padrão, com retorno e variância vetorizados por `einsum`

- Status: aceito
- Data: 2026-11-18
- Decisores: Hugo Montan
- Consultados: SPEC §4.4 e §5.3; ADRs 0002 e 0007 (os dois sorteios passam por `metricas_carteiras`); ADR 0008 (fronteira, que domina o tempo da chamada); ADR 0003 do Módulo da Sprint 2 (covariância amostral); documentação de `numpy.einsum`; `frontend/src/components/NuvemChart.tsx` (modo `large` do ECharts)
- Informados: Grupo 4
- Dados: base da ADR 0001 (8 séries simuláveis, 2.922 retornos); W de 10.000 × 8 (Dirichlet α = 1, semente 42); Σ sintética 20 × 20 (`tests/test_motor.py::_sintetico`) para o caso de 20 ativos; μ e Σ sintéticos de 3 ativos (`tests/conftest.py`) para a exatidão; tempos medidos na máquina de desenvolvimento (Windows 11, NumPy 2.x) por `docs/evidence/tempos_adr0003.py`

## Contexto e problema
O gestor aperta "Gerar fronteira" e quer ver a nuvem na hora, trocando carteira, amplitude
e piso várias vezes numa reunião. Para cada carteira sorteada o motor calcula wᵀμ e wᵀΣw;
com 10.000 carteiras e até 20 ativos, um laço em Python sobre as carteiras leva dezenas de
milissegundos por chamada e cresce com n. Duas escolhas: quantas carteiras sortear por
padrão, e como calcular as métricas de todas de uma vez.

O número de carteiras tem dois limites. Para baixo, a nuvem precisa ter forma e a melhor
sorteada precisa ter convergido o bastante para o argumento "mais sorteios não resolvem"
valer. Para cima, o gráfico precisa continuar legível: acima de 20.000 pontos o ECharts
entra no modo `large` (um traço só, sem cor por carteira).

## Critérios de decisão
- Nuvem calculada em milissegundos, inclusive com 20 ativos.
- Resultado idêntico ao da conta carteira por carteira, sem aproximação.
- Memória proporcional a n × k, não a n².
- n grande o bastante para a convergência e pequeno o bastante para a cor por carteira.
- Dá para subir n (até 200.000) para mostrar a convergência na evidência.

## Opções consideradas
- Opção A: n = 10.000 por padrão (1 a 200.000); retorno = W·μ; variância = diagonal de
  W·Σ·Wᵀ por `einsum("ij,jk,ik->i")`, sem montar a matriz n × n.
- Opção B: laço em Python sobre as carteiras, `w @ Σ @ w` em cada uma.
- Opção C: `np.diag(W @ Σ @ W.T)`, que monta a matriz n × n inteira.
- Opção D: n = 100.000 por padrão, para a nuvem chegar mais perto do ótimo.

## Decisão
Escolhemos a Opção A. O `einsum` calcula só a diagonal de W·Σ·Wᵀ, que é tudo o que o motor
usa; a Opção C calcularia 10.000 × 10.000 números para usar 10.000, e a Opção B faz 10.000
chamadas ao NumPy em vez de uma. O padrão de 10.000 fica abaixo do limiar de 20.000 do
modo `large` (cada carteira com a sua cor pelo Sharpe) e já dá a convergência que o
argumento precisa: multiplicar n por 10 ganha de 0,01 a 0,03 de Sharpe, e a distância até o
ótimo é de 0,045. O limite de 200.000 (`MAX_N`) existe para o argumento de convergência; o
campo n de "Opções avançadas" aceita o mesmo limite, e o rodapé do gráfico avisa que acima
de 20.000 variações a nuvem fica numa cor só.

A nuvem da tela (`estressar_carteira`, ADR 0007, projetada no piso da ADR 0008) e a nuvem
de referência (`simular_carteiras`, ADR 0002) passam pelo mesmo `metricas_carteiras`: a
decisão vale para as duas.

## Consequências
- Bom, porque 8 séries × 10.000 carteiras (sorteio e métricas) levam da ordem de 10 ms, e
  20 ativos de 8 a 34 ms conforme a carga da máquina: o tempo do `POST /monte-carlo` é
  dominado pela fronteira SLSQP (ADR 0008: 457 ms para 50 pontos com piso, depois em cache),
  não pela nuvem.
- Bom, porque o cálculo é idêntico ao laço até 10⁻¹² e à fórmula fechada de 2 ativos, e os
  testes provam isso com μ e Σ sintéticos.
- Ruim, porque `einsum` é menos legível que `w @ Σ @ w`; a docstring explica a conta.
- Ruim, porque n = 10.000 não chega ao ótimo, e n maior também não: a nuvem não substitui a
  otimização. É por isso que a fronteira de Markowitz é desenhada por cima dela (ADR 0008).
- Ruim, porque 100.000 ou 200.000 pontos na tela perdem a cor por carteira e pesam no
  navegador; são para a evidência, não para a reunião.

### Impacto numérico
**Com e sem a vetorização** (mesma W de 10.000 × 8 e a Σ das 8 séries; saída de
`docs/evidence/tempos_adr0003.py`, mediana de repetições):

| Variância de cada carteira | Tempo (mediana) | Memória além de W e Σ |
|---|---:|---:|
| A: `einsum("ij,jk,ik->i", W, Σ, W)` (só a diagonal) | 3,63 ms | n floats (80 kB) |
| B: laço em Python, `w @ Σ @ w` por carteira | 50,1 ms | n floats (80 kB) |
| C: `np.diag(W @ Σ @ W.T)` (matriz n × n inteira) | 395,7 ms | 801 MB (pico medido; n² floats = 800 MB) |

As três contas dão a mesma variância (diferença máxima 2,1 × 10⁻¹⁷). Os tempos absolutos
variam com a carga da máquina (em três rodadas: 1,4 a 3,6 ms, 21 a 50 ms e 213 a 396 ms);
as razões não: o laço custa 12 a 15 vezes o `einsum`, e a diagonal de n × n 100 vezes ou
mais, com 800 MB para 10.000 carteiras (3,2 GB com 20.000).

**Motor inteiro (sorteio e métricas), mesma saída:**

| Motor inteiro (sorteio + métricas) | Tempo (mediana) |
|---|---:|
| `simular_carteiras`, 8 séries × 10.000 (exploração de referência) | 11,9 ms |
| `simular_carteiras`, 8 séries × 100.000 | 105,1 ms |
| `estressar_carteira` com piso de 10%, 8 séries × 10.000 (o caminho da tela) | 17,2 ms |
| `simular_carteiras`, 20 ativos (Σ sintética do teste) × 10.000 | 33,8 ms |

**Convergência do Sharpe máximo com n** (nuvem de referência, α = 1; evidência): 0,5826 com
n = 100; 0,5929 com 1.000; 0,6199 com 10.000; 0,6289 com 100.000. O ótimo sem piso é
0,6647. Cada ×10 em n ganha de 0,01 a 0,03; em n = 10.000 faltam 0,045 e em 100.000 ainda
0,036. A nuvem da tela (estresse, ±5 p.p., piso de 10%) chega a 0,4225 com o mesmo n, contra
0,4603 da fronteira no mesmo conjunto (evidência).

### Quando revisar
- Quando 20 ativos × 10.000 carteiras passar de 10 s:
  `tests/test_motor.py::test_vinte_ativos_em_menos_de_dez_segundos` e
  `tests/test_estresse.py::test_vinte_ativos_em_menos_de_dez_segundos` quebram. A medida
  atual (8 a 34 ms) está cerca de 300 vezes abaixo do limite; `tempos_adr0003.py` a refaz.
- Quando o resultado se afastar do laço: `tests/test_motor.py::test_metricas_batem_com_laco_em_python_puro`
  (10⁻¹²) e `::test_dois_ativos_formula_fechada` quebram.
- Quando o padrão ou o limite de n mudar: `MAX_N` em `montecarlo/entrada.py`,
  `tests/test_motor.py::test_parametros_invalidos` (n = 0 e 200.001) e `frontend/src/parametros.ts`
  (mesmo limite) mudam juntos; `tests/test_caso_oficial.py::test_convergencia_cresce_mas_nao_chega`
  prende os quatro valores da convergência.
- Quando o limiar do modo `large` mudar (`LIMIAR_LARGE` em `NuvemChart.tsx`): o padrão de
  10.000 precisa continuar abaixo dele.

## Confirmação
`montecarlo/motor.py::metricas_carteiras` (`np.einsum("ij,jk,ik->i", W, cov, W)`) e
`::simular_carteiras` (padrão `n=10_000`); `montecarlo/estresse.py::estressar_carteira` (mesmo
`metricas_carteiras`); `MAX_N = 200_000` em `montecarlo/entrada.py`. Testes em
`tests/test_motor.py` (`::test_metricas_batem_com_laco_em_python_puro`,
`::test_dois_ativos_formula_fechada`, `::test_vinte_ativos_em_menos_de_dez_segundos`,
`::test_parametros_invalidos`), `tests/test_estresse.py`
(`::test_metricas_batem_com_laco_em_python_puro`, `::test_vinte_ativos_em_menos_de_dez_segundos`)
e `tests/test_caso_oficial.py::test_convergencia_cresce_mas_nao_chega`. Tela:
`frontend/src/parametros.ts` (n de 1 a 200.000) e `NuvemChart.tsx` (`LIMIAR_LARGE = 20000`).
Evidência: `docs/evidence/resultados_oficiais.md` (convergência) e `docs/evidence/tempos_adr0003.py`.

## Prós e contras das opções
### Opção A: `einsum` da diagonal, n = 10.000
- Bom, porque é exato, rápido e usa memória de n × k, não de n × n.
- Ruim, porque `einsum` é menos legível que `w @ Σ @ w`; a docstring explica a conta.
### Opção B: laço em Python
- Bom, porque é a fórmula do livro, linha a linha, sem precisar explicar o `einsum`.
- Ruim, porque custa 12 a 15 vezes mais já com 8 séries e cresce com n e com k.
### Opção C: `diag(W Σ Wᵀ)`
- Bom, porque é uma linha e também é vetorizada.
- Ruim, porque aloca n × n floats (800 MB com n = 10.000) para usar só a diagonal, e custa
  100 vezes o `einsum`.
### Opção D: n = 100.000 por padrão
- Bom, porque a nuvem fica mais densa e a melhor sorteada mais perto do ótimo (0,6289 contra
  0,6199).
- Ruim, porque o ganho é de 0,01 de Sharpe e o gráfico perde a cor por carteira (modo
  `large` acima de 20.000) com 10 vezes mais pontos.

## Mais informações
[SPEC §4.4 e §5.3](../../SPEC.md). [ADR 0002](0002-pesos-por-dirichlet-com-alpha-ajustavel.md)
(sorteio de referência) e [ADR 0007](0007-nuvem-a-partir-da-carteira-informada-com-ruido-aditivo-nos-pesos.md)
(sorteio da tela). [ADR 0008](0008-fronteira-de-markowitz-na-tela-com-piso-por-ativo-selecionado.md)
(fronteira por cima da nuvem). [ADR 0003 do Módulo da Sprint 2](<../../../../../Sprint 02/Artefatos/Módulo de Análise de Risco e Retorno Individual/docs/adr/0003-covariancia-amostral-sem-encolhimento.md>)
(covariância amostral). [Evidência](../evidence/resultados_oficiais.md) e
[`tempos_adr0003.py`](../evidence/tempos_adr0003.py). Documentação do `numpy.einsum`.

**Histórico.** A primeira versão desta ADR media o tamanho do JSON da resposta (4,05 MB com
10 pesos; 2,61 MB em formato colunar) e o tempo da chamada inteira (520 ms, dos quais 6 ms
de simulação). Com 8 séries a resposta mudou, e com a ADR 0008 o tempo da chamada passou a
ser o da fronteira; esses números saíram daqui.
