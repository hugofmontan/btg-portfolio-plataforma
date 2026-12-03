# Módulo de Análise de Risco e Retorno Individual

Artefato da **Sprint 2 · Grupo 4 · Inteli × BTG Pactual**.

Recebe o DataFrame de retornos diários do [Coletor da Sprint 1](../../../Sprint%2001/Artefatos/Coletor%20e%20Processador%20de%20Dados%20de%20Mercado/)
e devolve, por ativo, o retorno esperado e a volatilidade anualizados por 252, o CAGR, a
matriz de correlação, a covariância anualizada pronta para o Markowitz e três figuras que
respondem a perguntas de negócio. Tudo roda **sem rede**, a partir do snapshot versionado
do Coletor.

- Especificação: [SPEC.md](SPEC.md), escrita antes do código
- Notebook: [analise_risco_retorno.ipynb](analise_risco_retorno.ipynb), salvo com as saídas
- Leitura das correlações: [docs/leitura_correlacoes.md](docs/leitura_correlacoes.md)
- Métricas da carteira oficial: [docs/evidence/metricas_oficiais.md](docs/evidence/metricas_oficiais.md)
- Decisões: [docs/adr/](docs/adr/)

## Instalação

Requer Python 3.11 ou mais novo. Os comandos rodam **dentro desta pasta**. O
`requirements.txt` instala o Coletor da Sprint 1 a partir do próprio repositório, em modo
editável, e depois este módulo.

```bash
git clone https://git.inteli.edu.br/graduacao/2026-2b/t19/g04.git
cd "g04/Sprint 02/Artefatos/Módulo de Análise de Risco e Retorno Individual"
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\Activate.ps1 (PowerShell) ou source .venv/Scripts/activate (Git Bash)
pip install -r requirements.txt
```

No Windows, clone numa pasta de caminho curto (por exemplo, `C:\dev`). O nome desta pasta
é longo, e dentro do `.venv` alguns arquivos passam do limite de 260 caracteres do Windows
quando o clone fica numa pasta funda. O sintoma é `DLL load failed ... nome do arquivo ou a
extensão é muito grande`.

## Execução

Com o ambiente ativado:

| O quê | Comando | Resultado |
|---|---|---|
| Testes | `pytest -q` | Todos passam, sem rede |
| Notebook | `python -m jupyter notebook analise_risco_retorno.ipynb` e *Run All* | Fluxo completo com as figuras, sem editar nada |
| Notebook sem abrir o navegador | `python -m jupyter nbconvert --to notebook --execute --inplace analise_risco_retorno.ipynb` | Reexecuta tudo e salva com as saídas |
| Figuras e métricas | `python -m risk_return` | Grava em `outputs/` (fora do git) |
| Regenerar a evidência versionada | `python -m risk_return --saida docs` | Atualiza `docs/figures/` e `docs/evidence/` |

Abra o Jupyter com o ambiente ativado: assim o kernel "Python 3" é o do `.venv`, onde o
Coletor e o módulo estão instalados.

## Uso pelas próximas sprints

```python
from market_data_pipeline import compute_daily_returns
from market_data_pipeline.config import OFFICIAL_TICKERS, OFFICIAL_TEST_START, OFFICIAL_TEST_END
from risk_return import analyze

returns = compute_daily_returns(OFFICIAL_TICKERS, OFFICIAL_TEST_START, OFFICIAL_TEST_END, source="snapshot").returns
analysis = analyze(returns)

tickers = analysis.tickers             # tupla na ordem canônica de μ e Σ
mu = analysis.expected_returns         # μ anual por ativo (média × 252)
vol = analysis.volatilities            # σ anual por ativo (desvio × √252)
sigma = analysis.covariance            # Σ anual (n × n), entrada do Markowitz
print(analysis.warnings)               # gatilhos de revisão das ADRs, vazio se nenhum disparou
```

Entrada fora do contrato (string, NaN, preços, percentual) levanta `RiskInputError` com um
`code` que diz qual regra falhou (SPEC §6).

## Estrutura

```
SPEC.md                         especificação e plano de testes
analise_risco_retorno.ipynb     entrega principal, salva com as saídas
risk_return/                    o pacote
  inputs.py                     validação da entrada (ADR 0004)
  metrics.py                    μ, σ, Σ, CAGR, drawdown máximo e correlação anualizados
  analysis.py                   analyze(): tabela, matrizes e alertas de revisão
  plots.py                      histogramas, heatmap e risco × retorno
  report.py                     pares e relatório em Markdown
  planilha.py                   valores da planilha da Sprint 1 (cálculo independente)
  __main__.py                   python -m risk_return
data/planilha_s1/               valores extraídos da planilha da Sprint 1
scripts/                        extração da planilha e montagem do notebook
tests/                          testes, sem rede e sem gravar fora de tmp_path
docs/adr/                       decisões
docs/figures/                   figuras geradas
docs/evidence/                  métricas geradas
docs/leitura_correlacoes.md     leitura analítica
```

## Mapa da entrega

| O que foi pedido | Onde está |
|---|---|
| Retorno e volatilidade anualizados por 252, conferidos com cálculo independente | `risk_return/metrics.py` · notebook §2 · SPEC §9.2 e §9.3 · `tests/test_metrics.py` · `tests/test_group_case.py` |
| Histogramas e heatmap legíveis, com média e desvio | `docs/figures/` · notebook §3 e §4 · SPEC §7 · `tests/test_plots.py` |
| Leitura das correlações: o que concentra e o que diversifica | `docs/leitura_correlacoes.md` · notebook §4 |
| Funções que recebem o DataFrame da Sprint 1 sem intervenção manual | `analyze(result.returns)` · seção "Uso pelas próximas sprints" |
| Covariância anualizada para o Markowitz | `analysis.covariance` · notebook §6 · `docs/evidence/metricas_oficiais.md` |
| SPEC antes do código, README, docstrings | `SPEC.md` (primeiro commit do módulo) · este README · docstrings em `risk_return/` |
| Decisões | `docs/adr/0001` a `0009` |

## Passagem para as próximas sprints

- **Estado:** módulo completo para a carteira oficial (5 ativos, 2024–2025). Todos os testes passam sem rede.
- **Premissas:** retornos simples diários sobre Adj Close, alinhados pelo Coletor; ano de 252 pregões; ativos da B3.
- **O que o Markowitz recebe:** `analysis.expected_returns` (μ, atalho para `analysis.table["retorno_anual"]`), `analysis.volatilities` (σ) e `analysis.covariance` (Σ), na mesma ordem de `analysis.tickers`.
- **Pontos de atenção:**
  - A diferença entre Spearman e Pearson está em 0,097, logo abaixo do gatilho de 0,10 da ADR 0006.
  - A curtose em excesso da WEGE3 está em 8,52 (abaixo do gatilho de 10,0 da ADR 0007) e o drawdown máximo está em -38,19% (limite de -50,0% da ADR 0007).
  - Incluir títulos públicos vai disparar o gatilho da ADR 0005 (escala dos histogramas).
  - Uma cesta maior pode disparar o da ADR 0003 (estabilidade de Σ).

## Limitações

Métricas históricas de uma única janela. O μ de dois anos é uma estimativa ruidosa do
retorno futuro, e algumas correlações mudam entre janelas (ver a leitura). Apenas ativos da
B3. Detalhes na SPEC §12.
