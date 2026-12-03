"""Métricas anualizadas por ativo e matrizes que alimentam o Markowitz."""

from __future__ import annotations

import numpy as np
import pandas as pd

from market_data_pipeline.config import PipelineConfig
from market_data_pipeline.metrics import compute_correlation, max_drawdown
from risk_return.inputs import RiskInputError, validate_returns

# Mesma fonte do Coletor (PipelineConfig.business_days_per_year), para que as duas
# sprints não divirjam. Justificativa do 252 na ADR 0001.
TRADING_DAYS_PER_YEAR: int = PipelineConfig().business_days_per_year


def _check_periods(periods_per_year: int) -> None:
    if isinstance(periods_per_year, bool) or not isinstance(periods_per_year, (int, np.integer)) or periods_per_year <= 0:
        raise RiskInputError(
            f"periods_per_year precisa ser inteiro positivo; recebi {periods_per_year!r}.",
            code="invalid_periods",
        )


def annualized_return(returns: pd.DataFrame, periods_per_year: int = TRADING_DAYS_PER_YEAR) -> pd.Series:
    """Retorno esperado anual por ativo: média aritmética dos retornos simples diários × 252.

    É o μ que entra no Markowitz, porque o retorno esperado da carteira é a soma
    ponderada desses μ (ADR 0002).
    """
    _check_periods(periods_per_year)
    r = validate_returns(returns)
    return (r.mean() * periods_per_year).rename("retorno_anual")


def annualized_volatility(returns: pd.DataFrame, periods_per_year: int = TRADING_DAYS_PER_YEAR) -> pd.Series:
    """Volatilidade anual por ativo: desvio-padrão amostral diário (ddof=1) × √252."""
    _check_periods(periods_per_year)
    r = validate_returns(returns)
    return (r.std(ddof=1) * np.sqrt(periods_per_year)).rename("volatilidade_anual")


def annualized_covariance(returns: pd.DataFrame, periods_per_year: int = TRADING_DAYS_PER_YEAR) -> pd.DataFrame:
    """Matriz de covariância anualizada: covariância amostral diária (ddof=1) × 252.

    Formato de entrada do Markowitz (Sprint 4): quadrada, simétrica, mesma ordem de
    ativos nas linhas e colunas, diagonal igual à volatilidade anual ao quadrado (ADR 0003).
    """
    _check_periods(periods_per_year)
    r = validate_returns(returns)
    return r.cov(ddof=1) * periods_per_year


def cagr(returns: pd.DataFrame, periods_per_year: int = TRADING_DAYS_PER_YEAR) -> pd.Series:
    """Retorno composto anual (CAGR): (∏(1 + r))^(252/n) − 1.

    Responde "quanto o ativo rendeu ao ano no período". Mostrado ao lado do retorno
    esperado, sem substituí-lo (ADR 0002).
    """
    _check_periods(periods_per_year)
    r = validate_returns(returns)
    growth = (1.0 + r).prod()
    return (growth ** (periods_per_year / len(r)) - 1.0).rename("cagr")


def correlation_matrix(returns: pd.DataFrame) -> pd.DataFrame:
    """Correlação de Pearson entre os ativos (ADR 0006).

    Reaproveita `market_data_pipeline.metrics.compute_correlation`: série constante dá
    NaN (não definido), nunca um 0 inventado.
    """
    r = validate_returns(returns)
    return compute_correlation(r)


def max_drawdown_per_asset(returns: pd.DataFrame) -> pd.Series:
    """Drawdown máximo por ativo na janela: maior queda acumulada do pico ao vale (ADR 0007).

    Reaproveita `market_data_pipeline.metrics.max_drawdown` sobre a trajetória composta
    de cada ativo. Valores são <= 0 (ex.: -0.2713 = -27,13%).
    """
    r = validate_returns(returns)
    values = {col: float(max_drawdown(r[col]) or 0.0) for col in r.columns}
    return pd.Series(values, name="max_drawdown", dtype=float)
