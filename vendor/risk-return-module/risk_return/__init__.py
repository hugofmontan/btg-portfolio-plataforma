"""Módulo de Análise de Risco e Retorno Individual (Sprint 2).

Recebe o DataFrame de retornos diários do Coletor (Sprint 1) e devolve métricas
anualizadas, a covariância anualizada para o Markowitz e as figuras de leitura.
"""

try:
    import market_data_pipeline  # noqa: F401
except ImportError as exc:  # pragma: no cover - só dispara em instalação incompleta
    raise ImportError(
        "O módulo depende do Coletor da Sprint 1. Rode `pip install -r requirements.txt` "
        "dentro da pasta do módulo (README, seção Instalação)."
    ) from exc

from risk_return.analysis import RiskReturnAnalysis, analyze
from risk_return.inputs import RiskInputError, validate_returns
from risk_return.metrics import (
    TRADING_DAYS_PER_YEAR,
    annualized_covariance,
    annualized_return,
    annualized_volatility,
    cagr,
    correlation_matrix,
    max_drawdown_per_asset,
)
from risk_return.plots import (
    plot_correlation_heatmap,
    plot_return_histograms,
    plot_risk_return,
    save_figure,
)
from risk_return.report import correlation_pairs, metrics_markdown

__all__ = [
    "TRADING_DAYS_PER_YEAR",
    "RiskInputError",
    "RiskReturnAnalysis",
    "analyze",
    "annualized_covariance",
    "annualized_return",
    "annualized_volatility",
    "cagr",
    "correlation_matrix",
    "correlation_pairs",
    "max_drawdown_per_asset",
    "metrics_markdown",
    "plot_correlation_heatmap",
    "plot_return_histograms",
    "plot_risk_return",
    "save_figure",
    "validate_returns",
]

__version__ = "1.0.0"
