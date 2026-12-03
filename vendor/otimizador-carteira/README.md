# Otimizador de Carteira com Fronteira Eficiente

Artefato da **Sprint 3 · Grupo 4 · Inteli × BTG Pactual**.

Lê a base de dados do parceiro (`Base Dados Inteli.xlsx`, aba `Valores`), remove os feriados
pelo calendário da B3 do [Coletor da Sprint 1](../../../Sprint%2001/Artefatos/Coletor%20e%20Processador%20de%20Dados%20de%20Mercado/),
calcula retorno esperado e covariância com o `analyze()` do
[Módulo da Sprint 2](../../../Sprint%2002/Artefatos/M%C3%B3dulo%20de%20An%C3%A1lise%20de%20Risco%20e%20Retorno%20Individual/)
e encontra, via `scipy.optimize.minimize` (SLSQP), a carteira de variância mínima global, a de
máximo Índice de Sharpe sobre o CDI e a Fronteira Eficiente de 50 pontos. Tudo roda **sem rede**.

> **Notas sobre a base desta sprint:**
> - A partir desta sprint, o universo passa a ser as **7 classes de ativo** da base do parceiro
>   (`IRF-M`, `IMA-B5`, `IMA-B5+`, `IHFA`, `IBOV`, `S&P BRL` e `BTG ALPHA`), e não mais as ações
>   individuais das Sprints 1 e 2.
> - O `analyze()` da Sprint 2 emite alertas pensados para ações da B3 (como a falta do sufixo
>   `.SA`). Com esta base de classes de ativo esses alertas aparecem normalmente e não indicam erro.

- Especificação: [SPEC.md](SPEC.md), escrita antes do código
- Notebook: [otimizador_fronteira_eficiente.ipynb](otimizador_fronteira_eficiente.ipynb), salvo com as saídas
- Leitura por perfil: [docs/leitura_perfis.md](docs/leitura_perfis.md)
- Leitura de estabilidade: [docs/leitura_estabilidade.md](docs/leitura_estabilidade.md)
- Resultados oficiais: [docs/evidence/resultados_oficiais.md](docs/evidence/resultados_oficiais.md)
- Gráfico final: [docs/figures/grafico_final.png](docs/figures/grafico_final.png)
- Decisões: [docs/adr/](docs/adr/)

## Instalação

Requer Python 3.11 ou mais novo. Os comandos rodam **dentro desta pasta**. O
`requirements.txt` instala o Coletor da Sprint 1 e o módulo da Sprint 2 a partir do próprio
repositório, em modo editável, e depois este módulo.

```bash
git clone https://git.inteli.edu.br/graduacao/2026-2b/t19/g04.git
cd "g04/Sprint 03/Artefatos/Otimizador de Carteira com Fronteira Eficiente"
python -m venv .venv
source .venv/bin/activate          # Windows (PowerShell): .venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

No Windows, clone o repositório numa pasta de caminho curto (por exemplo, `C:\dev\g04`). O
nome desta pasta é longo, e pacotes dentro do `.venv` (como arquivos internos do `jupyterlab`)
podem passar do limite de 260 caracteres do Windows quando o clone fica numa pasta funda. O
sintoma é `No such file or directory` durante a instalação ou `DLL load failed ... nome do arquivo ou a extensão é muito grande`.

## Execução

Com o ambiente virtual ativado:

| O quê | Comando | Resultado |
|---|---|---|
| Testes | `pytest -q` | Todos passam, sem rede |
| Notebook interativo | `python -m jupyter notebook otimizador_fronteira_eficiente.ipynb` e *Run All* | Fluxo completo com tabelas e gráfico, sem editar nada |
| Notebook via terminal | `python -m jupyter nbconvert --to notebook --execute --inplace otimizador_fronteira_eficiente.ipynb` | Reexecuta tudo e salva o `.ipynb` com as saídas |
| Gráfico e evidência em `outputs/` | `python -m otimizador` | Grava figura e resumo em `outputs/` (fora do git) |
| Regenerar a evidência versionada | `python -m otimizador --saida docs` | Atualiza `docs/figures/grafico_final.png` e `docs/evidence/resultados_oficiais.md` |

Abra o Jupyter com o `.venv` ativado: assim o kernel `Python 3` encontra o Coletor da Sprint 1,
o módulo da Sprint 2 e o pacote `otimizador`.

## Uso pelas próximas sprints

```python
from otimizador import (
    carregar_base,
    estabilidade,
    grafico_final,
    nuvem_aleatoria,
    otimizar,
    tabela_comparativa,
)
from risk_return import TRADING_DAYS_PER_YEAR, analyze

base = carregar_base()
analise = analyze(base.retornos)  # alertas pensados para ações são esperados aqui
rf = float(base.cdi.mean() * TRADING_DAYS_PER_YEAR)

resultado = otimizar(analise.expected_returns, analise.covariance, rf)
nuvem = nuvem_aleatoria(analise.expected_returns, analise.covariance, rf)
figura = grafico_final(resultado, nuvem)
tabela = tabela_comparativa(resultado)
tab_estabilidade = estabilidade(base)
```

Entrada fora do contrato (tipo errado, `NaN`, ativos divergentes, matriz assimétrica, alvo
inviável ou falha de convergência) levanta `OtimizadorErro` com um `code` explícito (SPEC §4.9).

## Estrutura

```text
SPEC.md                                  especificação e plano de testes
README.md                                instruções, mapa da entrega e passagem
otimizador_fronteira_eficiente.ipynb     entrega principal, salva com as saídas
otimizador/                              o pacote Python
  base.py                                carga da base do parceiro (7 classes + CDI, pregões B3)
  erros.py                               OtimizadorErro (subclasse de PipelineError)
  entrada.py                             validação de μ, Σ e r_f
  carteiras.py                           métricas, variância mínima, máximo Sharpe e ponto da fronteira
  fronteira.py                           fronteira_eficiente() com 50 retornos-alvo
  otimizacao.py                          otimizar() e ResultadoOtimizacao
  nuvem.py                               nuvem provisória no formato do Motor de Monte Carlo
  grafico.py                             grafico_final() integrando nuvem, fronteira, ótimas, classes e CDI
  relatorio.py                           tabela_comparativa() lado a lado
  estabilidade.py                        estabilidade() entre 2015–2020 e 2021–2026
  __main__.py                            python -m otimizador
data/base_dados_inteli.xlsx              base versionada do parceiro (aba Valores)
scripts/montar_notebook.py               gera o notebook a partir das células
tests/                                   suíte pytest, sem rede e gravando só em tmp_path
docs/adr/                                decisões arquiteturais (ADRs 0001 a 0004)
docs/figures/                            gráfico final versionado
docs/evidence/                           tabela de resultados oficiais versionada
docs/leitura_perfis.md                   leitura por perfil (Carlos, moderado, Rafael)
docs/leitura_estabilidade.md             leitura honesta sobre mudança dos pesos entre janelas
```

## Mapa da entrega (SPEC §6)

| O que o barema pede | Onde está |
|---|---|
| Variância mínima: pesos, retorno, volatilidade e Sharpe | `otimizador/carteiras.py::carteira_variancia_minima` · `otimizar().variancia_minima` · notebook §3 · `tests/test_variancia_minima.py` |
| Máximo Sharpe: pesos, retorno e volatilidade | `otimizador/carteiras.py::carteira_maximo_sharpe` · `otimizar().maximo_sharpe` · notebook §3 · `tests/test_maximo_sharpe.py` |
| Fronteira Eficiente com 50 pontos de retorno-alvo | `otimizador/fronteira.py::fronteira_eficiente` · `otimizar().fronteira` · notebook §4 · `tests/test_fronteira.py` |
| Gráfico com nuvem de Monte Carlo, fronteira e os dois pontos ótimos | `otimizador/nuvem.py::nuvem_aleatoria` · `otimizador/grafico.py::grafico_final` · notebook §4 · `docs/figures/grafico_final.png` · `tests/test_nuvem.py` · `tests/test_grafico.py` |
| Tabela comparativa com leitura por perfil | `otimizador/relatorio.py::tabela_comparativa` · `docs/leitura_perfis.md` · notebook §5 · `tests/test_relatorio.py` · `tests/test_docs.py` |
| Pesos somam 1 e nenhum é negativo | Restrições no SLSQP em `otimizador/carteiras.py` · `tests/test_variancia_minima.py` · `tests/test_fronteira.py` |
| SLSQP via `scipy.optimize.minimize` | `otimizador/carteiras.py::_resolver_slsqp` · SPEC §4.3 · ADR 0002 |
| Menos de 5 s para até 15 ativos | `tests/test_fronteira.py::test_desempenho_15_ativos_em_menos_de_5_segundos` |
| Instabilidade dos pesos comunicada com honestidade | `otimizador/estabilidade.py::estabilidade` · `docs/leitura_estabilidade.md` · notebook §6 · `tests/test_estabilidade.py` · ADR 0004 |
| Formular o problema (objetivo, restrições, limites) | SPEC §4.3 · notebook §1 |
| Interpretar os pesos como decisão de alocação | `docs/leitura_perfis.md` · notebook §5 |
| Integrado aos artefatos anteriores | Calendário B3 do Coletor (Sprint 1) em `otimizador/base.py` · `analyze()` (Sprint 2) · planilha da Sprint 1 em `tests/dados/planilha_s1/` |
| SPEC com plano de testes, README e ADRs em `docs/adr/` | [SPEC.md](SPEC.md) · este README · ADRs [0001](docs/adr/0001-base-do-parceiro-com-7-classes-e-pregoes-da-b3.md) a [0004](docs/adr/0004-estabilidade-dos-pesos-em-duas-janelas.md) |

## Passagem para as próximas sprints

- **Motor de Monte Carlo (Sprint 3):** gera uma tabela com as colunas `retorno`,
  `volatilidade`, `sharpe` e uma coluna de peso por classe (na ordem de `CLASSES`, em decimal
  anual). Essa tabela entra diretamente em `grafico_final(resultado, nuvem)` no lugar de
  `nuvem_aleatoria()`.
- **Capital Allocation Line (Sprint 4):** consome `resultado.maximo_sharpe`,
  `resultado.fronteira` e `resultado.rf` para traçar a reta que parte do CDI (`r_f`) e
  tangencia a fronteira na carteira de máximo Sharpe, sem recalcular a otimização.
- **Simulador com LLM (Sprint 5):** recebe `ResultadoOtimizacao`, `tabela_comparativa(resultado)`
  e `estabilidade(base)` como fonte única dos números exibidos ao gestor e ao cliente.

## Limitações

- **O otimizador converge para o passado:** os pesos são ótimos para a janela escolhida e
  mudam com outra janela (a carteira de máximo Sharpe vai de `92,6%` IMA-B5 em `2015–2020`
  para `100,0%` S&P BRL em `2021–2026`).
- **Retorno esperado = média histórica:** é uma estimativa ruidosa do futuro.
- **Variância mínima concentrada em IMA-B5:** é a consequência matemática da menor
  volatilidade isolada, não uma carteira diversificada.
- **Nuvem provisória:** sorteia pesos simples e fica longe da fronteira até a entrada da
  simulação do Motor de Monte Carlo.
- **BTG ALPHA:** entra como classe de risco sem descrição detalhada na base do parceiro.
