"""Ponto de entrada único: DataFrame do Coletor → métricas, matrizes e alertas de revisão."""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from market_data_pipeline.metrics import correlation_undefined_reason
from risk_return.inputs import validate_returns
from risk_return.metrics import (
    TRADING_DAYS_PER_YEAR,
    annualized_covariance,
    annualized_return,
    annualized_volatility,
    cagr,
    correlation_matrix,
    max_drawdown_per_asset,
)

# Gatilhos de revisão das ADRs. Cada um que dispara vira uma linha em `warnings`.
B3_SUFFIX = ".SA"  # ADR 0001: o fator 252 assume o calendário da B3
MAX_CONDITION_NUMBER = 30.0  # ADR 0003: acima disso, Σ amostral fica instável para o Markowitz
MIN_AXIS_SHARE = 1 / 3  # ADR 0005: ativo que ocupa menos de 1/3 do eixo comum vira um traço
MAX_PEARSON_SPEARMAN_GAP = 0.10  # ADR 0006: diferença que muda a faixa da leitura
MAX_EXCESS_KURTOSIS = 10.0  # ADR 0007: cauda extrema além da observada na cesta oficial
MIN_MAX_DRAWDOWN = -0.50  # ADR 0007: queda acumulada pico-ao-vale superior a 50%
MAX_FD_BINS = 250  # ADR 0009: acima disso, Freedman–Diaconis fragmenta os histogramas em barras esparsas


def _br(x: float, decimals: int) -> str:
    """Número com vírgula decimal, como o gestor lê."""
    return f"{x:.{decimals}f}".replace(".", ",")


@dataclass(frozen=True)
class RiskReturnAnalysis:
    """Resultado de `analyze`. As matrizes seguem a ordem de ativos da entrada."""

    table: pd.DataFrame
    covariance: pd.DataFrame
    correlation: pd.DataFrame
    undefined_correlations: dict[str, str]
    condition_number: float
    pearson_spearman_gap: float
    min_axis_share: float
    start: pd.Timestamp
    end: pd.Timestamp
    n_observations: int
    periods_per_year: int
    warnings: list[str] = field(default_factory=list)

    @property
    def tickers(self) -> tuple[str, ...]:
        """Ordem canônica dos ativos em `table`, `covariance` e `correlation`."""
        return tuple(str(c) for c in self.table.index)

    @property
    def expected_returns(self) -> pd.Series:
        """Retorno esperado anual por ativo (μ = média diária × 252), alinhado a `covariance`."""
        return self.table["retorno_anual"]

    @property
    def volatilities(self) -> pd.Series:
        """Volatilidade anual por ativo (σ = desvio diário × √252), alinhada a `covariance`."""
        return self.table["volatilidade_anual"]


def analyze(returns: pd.DataFrame, periods_per_year: int = TRADING_DAYS_PER_YEAR) -> RiskReturnAnalysis:
    """Calcula tudo o que a Sprint 2 entrega a partir do DataFrame do Coletor.

    Parameters
    ----------
    returns :
        `PipelineResult.returns` do Coletor: retornos simples diários em decimal,
        índice de datas crescente e único, sem NaN.
    periods_per_year :
        Fator de anualização. Padrão 252 (ADR 0001).

    Returns
    -------
    RiskReturnAnalysis
        `table` (uma linha por ativo), `covariance` anualizada para o Markowitz,
        `correlation` de Pearson, os motivos de cada correlação não definida e os
        alertas de revisão das ADRs em `warnings`.
    """
    r = validate_returns(returns)
    mean_annual = annualized_return(r, periods_per_year)
    vol_annual = annualized_volatility(r, periods_per_year)
    table = pd.DataFrame(
        {
            "retorno_medio_diario": r.mean(),
            "volatilidade_diaria": r.std(ddof=1),
            "retorno_anual": mean_annual,
            "volatilidade_anual": vol_annual,
            "cagr": cagr(r, periods_per_year),
            "retorno_por_volatilidade": mean_annual / vol_annual.replace(0.0, np.nan),
            "max_drawdown": max_drawdown_per_asset(r),
            "assimetria": r.skew(),
            "curtose_excesso": r.kurt(),
            "minimo_diario": r.min(),
            "maximo_diario": r.max(),
            "n_obs": len(r),
        }
    )
    table.index.name = "ativo"
    cov = annualized_covariance(r, periods_per_year)
    corr = correlation_matrix(r)
    undefined = _undefined_correlations(r, corr)
    cond = _condition_number(cov)
    gap = _pearson_spearman_gap(r, corr)
    share = _min_axis_share(r)
    warnings = _review_warnings(r, table, cond, gap, share, periods_per_year)
    return RiskReturnAnalysis(
        table=table,
        covariance=cov,
        correlation=corr,
        undefined_correlations=undefined,
        condition_number=cond,
        pearson_spearman_gap=gap,
        min_axis_share=share,
        start=r.index[0],
        end=r.index[-1],
        n_observations=len(r),
        periods_per_year=periods_per_year,
        warnings=warnings,
    )


def _undefined_correlations(r: pd.DataFrame, corr: pd.DataFrame) -> dict[str, str]:
    out: dict[str, str] = {}
    cols = list(corr.columns)
    for i, a in enumerate(cols):
        for b in cols[i:]:
            if pd.isna(corr.loc[a, b]):
                out[f"{a}|{b}"] = correlation_undefined_reason(r, a, b) or "Correlação não definida."
    return out


def _condition_number(cov: pd.DataFrame) -> float:
    eig = np.linalg.eigvalsh(cov.to_numpy())
    if eig.max() <= 0 or eig.min() <= eig.max() * 1e-12:
        return float("inf")
    return float(eig.max() / eig.min())


def _pearson_spearman_gap(r: pd.DataFrame, pearson: pd.DataFrame) -> float:
    if r.shape[1] < 2:
        return 0.0
    diff = (r.corr(method="spearman") - pearson).abs().to_numpy()
    off_diag = diff[~np.eye(len(diff), dtype=bool)]
    off_diag = off_diag[np.isfinite(off_diag)]
    return float(off_diag.max()) if off_diag.size else 0.0


def _min_axis_share(r: pd.DataFrame) -> float:
    total = float(r.max().max() - r.min().min())
    if total == 0.0:
        return 1.0
    return float(((r.max() - r.min()) / total).min())


def _review_warnings(
    r: pd.DataFrame,
    table: pd.DataFrame,
    cond: float,
    gap: float,
    share: float,
    periods_per_year: int,
) -> list[str]:
    out: list[str] = []
    outside_b3 = [str(c) for c in r.columns if not str(c).endswith(B3_SUFFIX)]
    if outside_b3:
        out.append(
            f"ADR 0001: {outside_b3} não têm sufixo {B3_SUFFIX}; a anualização por "
            f"{periods_per_year} assume o calendário de pregões da B3."
        )
    by_mean = list(table["retorno_anual"].sort_values(ascending=False, kind="stable").index)
    by_cagr = list(table["cagr"].sort_values(ascending=False, kind="stable").index)
    if by_mean != by_cagr:
        out.append(
            "ADR 0002: a ordem dos ativos por retorno esperado (μ×252) difere da ordem por CAGR; "
            "a leitura para o gestor precisa citar as duas."
        )
    if cond > MAX_CONDITION_NUMBER:
        out.append(
            f"ADR 0003: número de condição de Σ = {_br(cond, 1)} (> {MAX_CONDITION_NUMBER:.0f}); "
            "reavaliar o estimador com encolhimento antes do Markowitz."
        )
    if share < MIN_AXIS_SHARE:
        out.append(
            f"ADR 0005: o ativo menos disperso ocupa {share:.0%} do eixo comum dos histogramas "
            f"(< {MIN_AXIS_SHARE:.0%}); rever a escala compartilhada."
        )
    if gap > MAX_PEARSON_SPEARMAN_GAP:
        out.append(
            f"ADR 0006: Pearson e Spearman diferem em até {_br(gap, 2)} (> {_br(MAX_PEARSON_SPEARMAN_GAP, 2)}) "
            "em algum par; a leitura precisa citar as duas."
        )
    heavy_tails = [
        f"{c} (curtose em excesso = {_br(float(v), 2)})"
        for c, v in table["curtose_excesso"].items()
        if pd.notna(v) and float(v) > MAX_EXCESS_KURTOSIS
    ]
    deep_drawdowns = [
        f"{c} (drawdown máximo = {_br(float(v) * 100, 1)}%)"
        for c, v in table["max_drawdown"].items()
        if pd.notna(v) and float(v) < MIN_MAX_DRAWDOWN
    ]
    if heavy_tails or deep_drawdowns:
        items = "; ".join(heavy_tails + deep_drawdowns)
        out.append(
            f"ADR 0007: risco de cauda ou queda acumulada severa em {items}; "
            "destacar drawdown máximo e curtose ao lado da volatilidade para o gestor."
        )
    negative_mu = [
        f"{c} (retorno anual = {_br(float(v) * 100, 1)}%)"
        for c, v in table["retorno_anual"].items()
        if pd.notna(v) and float(v) < 0.0
    ]
    if negative_mu:
        items = "; ".join(negative_mu)
        out.append(
            f"ADR 0008: retorno esperado anual negativo em {items}; "
            "a razão retorno ÷ volatilidade (μ/σ) inverte a penalização de risco quando μ < 0."
        )
    fd_bins = len(np.histogram_bin_edges(r.to_numpy().ravel(), bins="fd")) - 1
    if fd_bins > MAX_FD_BINS:
        out.append(
            f"ADR 0009: a regra de Freedman–Diaconis gerou {fd_bins} intervalos (> {MAX_FD_BINS}); "
            "informar `bins` explícito em `plot_return_histograms`."
        )
    return out
