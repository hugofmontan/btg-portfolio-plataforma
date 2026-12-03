"""Figuras do módulo. Cada uma responde, no título, a uma pergunta de negócio."""

from __future__ import annotations

import math
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns
from matplotlib.figure import Figure
from matplotlib.ticker import FuncFormatter

from risk_return.inputs import RiskInputError, require_frame, validate_returns
from risk_return.metrics import TRADING_DAYS_PER_YEAR

HIST_QUESTION = "Qual ativo mais oscila no dia a dia?"
HEATMAP_QUESTION = "Quais ativos se movem juntos e quais diversificam a cesta?"
RISK_RETURN_QUESTION = "Quanto retorno cada ativo entregou por unidade de risco?"


def _label(ticker: object) -> str:
    return str(ticker).removesuffix(".SA")


def _pct(x: float, decimals: int = 2) -> str:
    return f"{x * 100:.{decimals}f}%".replace(".", ",")


_PCT_AXIS = FuncFormatter(lambda x, _pos: _pct(x, 0))


def plot_return_histograms(returns: pd.DataFrame, *, bins: str | int = "fd") -> Figure:
    """Histograma dos retornos diários de cada ativo, com média e faixa de ±1 desvio.

    Todos os painéis usam os mesmos intervalos e o mesmo eixo x, calculados sobre a
    cesta inteira, para que a largura da distribuição seja comparável (ADR 0005).
    `bins` aceita uma regra do NumPy ("fd" = Freedman–Diaconis) ou um inteiro.
    """
    r = validate_returns(returns)
    edges = np.histogram_bin_edges(r.to_numpy().ravel(), bins=bins)
    n = r.shape[1]
    ncols = min(n, 3)
    nrows = math.ceil(n / ncols)
    fig, axes = plt.subplots(
        nrows, ncols, figsize=(5 * ncols, 3.6 * nrows), sharex=True, sharey=True, squeeze=False
    )
    sqrt_year = math.sqrt(TRADING_DAYS_PER_YEAR)
    for ax, col in zip(axes.flat, r.columns):
        s = r[col]
        mu, sd = float(s.mean()), float(s.std(ddof=1))
        vol_annual = sd * sqrt_year
        ax.axvspan(mu - sd, mu + sd, color="tab:orange", alpha=0.18, label="média ± 1 desvio")
        ax.hist(s, bins=edges, color="tab:blue", alpha=0.85, edgecolor="white", linewidth=0.4)
        ax.axvline(mu, color="black", linewidth=1.4, label="média")
        ax.set_title(
            f"{_label(col)} · média {_pct(mu)} · desvio {_pct(sd)} ({_pct(vol_annual)} a.a.)",
            fontsize=9.5,
        )
        ax.xaxis.set_major_formatter(_PCT_AXIS)
        ax.set_xlabel("Retorno diário (%)")
        ax.set_ylabel("Dias")
        ax.tick_params(labelbottom=True, labelleft=True)
    for ax in list(axes.flat)[n:]:
        ax.set_visible(False)
    axes.flat[0].legend(fontsize=8, loc="upper left")
    vols = r.std(ddof=1) * sqrt_year
    if n >= 2:
        high_col, low_col = vols.idxmax(), vols.idxmin()
        summary = (
            f"Maior oscilação: {_label(high_col)} ({_pct(float(vols[high_col]))} a.a.) · "
            f"Menor oscilação: {_label(low_col)} ({_pct(float(vols[low_col]))} a.a.)"
        )
    else:
        only_col = r.columns[0]
        summary = f"Volatilidade anual: {_label(only_col)} ({_pct(float(vols[only_col]))} a.a.)"
    fig.suptitle(
        f"{HIST_QUESTION}\nRetornos diários de {r.index[0]:%d/%m/%Y} a {r.index[-1]:%d/%m/%Y}; "
        f"mesmo eixo e mesmos intervalos em todos os ativos\n{summary}",
        fontsize=10.5,
    )
    fig.tight_layout()
    return fig


def plot_correlation_heatmap(corr: pd.DataFrame) -> Figure:
    """Heatmap da correlação de Pearson, anotado, escala divergente fixa em [−1, 1].

    Células sem correlação definida (série constante) aparecem como "n/d".
    """
    corr = require_frame(corr, "a matriz de correlação de analyze()")
    labels = [_label(c) for c in corr.columns]
    n = len(labels)
    fig, ax = plt.subplots(figsize=(1.3 * n + 3.0, 1.1 * n + 2.2))
    sns.heatmap(
        corr.astype(float),
        annot=corr.map(lambda v: "" if pd.isna(v) else f"{v:.2f}".replace(".", ",")).to_numpy(),
        fmt="",
        cmap="RdBu_r",
        vmin=-1.0,
        vmax=1.0,
        center=0.0,
        square=True,
        linewidths=0.5,
        cbar_kws={"label": "Correlação de Pearson (ρ)"},
        xticklabels=labels,
        yticklabels=labels,
        ax=ax,
    )
    ax.collections[0].colorbar.ax.yaxis.set_major_formatter(
        FuncFormatter(lambda v, _pos: f"{v:.2f}".replace(".", ","))
    )
    for i in range(n):
        for j in range(n):
            if pd.isna(corr.iat[i, j]):
                ax.text(j + 0.5, i + 0.5, "n/d", ha="center", va="center", fontsize=9, color="dimgray")
    ax.set_title(
        f"{HEATMAP_QUESTION}\nVermelho: andam juntos (concentra risco). Azul: andam em sentidos opostos (diversifica).",
        fontsize=10,
    )
    fig.tight_layout()
    return fig


def plot_risk_return(table: pd.DataFrame) -> Figure:
    """Dispersão volatilidade anual (x) × retorno esperado anual (y), um ponto por ativo."""
    table = require_frame(table, "a tabela de analyze()")
    missing = {"retorno_anual", "volatilidade_anual"} - set(table.columns)
    if missing:
        raise RiskInputError(
            f"A tabela não tem as colunas {sorted(missing)}; use analyze(returns).table.",
            code="missing_columns",
            details={"columns": sorted(missing)},
        )
    fig, ax = plt.subplots(figsize=(7.5, 5.2))
    ratio = (
        table["retorno_por_volatilidade"]
        if "retorno_por_volatilidade" in table.columns
        else table["retorno_anual"] / table["volatilidade_anual"].replace(0.0, np.nan)
    )
    ax.scatter(table["volatilidade_anual"], table["retorno_anual"], s=65, color="tab:blue", zorder=3)
    for ticker, row in table.iterrows():
        r_val = ratio.loc[ticker]
        r_txt = "n/d" if pd.isna(r_val) else f"{float(r_val):.2f}".replace(".", ",")
        ax.annotate(
            f"{_label(ticker)} ({r_txt})",
            (row["volatilidade_anual"], row["retorno_anual"]),
            textcoords="offset points",
            xytext=(0, 8),
            ha="center",
            fontsize=9,
        )
    ax.margins(x=0.16, y=0.16)
    ax.axhline(0.0, color="gray", linewidth=0.8)
    ax.xaxis.set_major_formatter(_PCT_AXIS)
    ax.yaxis.set_major_formatter(_PCT_AXIS)
    ax.set_xlabel("Volatilidade anual (σ diário × √252)")
    ax.set_ylabel("Retorno esperado anual (média diária × 252)")
    valid_ratios = ratio.dropna()
    if len(valid_ratios) >= 2:
        best_col, worst_col = valid_ratios.idxmax(), valid_ratios.idxmin()
        best_txt = f"{float(valid_ratios[best_col]):.2f}".replace(".", ",")
        worst_txt = f"{float(valid_ratios[worst_col]):.2f}".replace(".", ",")
        subtitle = (
            f"Rótulos: ativo (retorno ÷ volatilidade) · "
            f"Maior eficiência: {_label(best_col)} ({best_txt}) · Menor: {_label(worst_col)} ({worst_txt})"
        )
    else:
        subtitle = "Rótulos: ativo (retorno ÷ volatilidade)"
    ax.set_title(f"{RISK_RETURN_QUESTION}\n{subtitle}", fontsize=10.5)
    ax.grid(alpha=0.3)
    fig.tight_layout()
    return fig


def save_figure(fig: Figure, path: str | Path) -> Path:
    """Grava a figura em PNG (150 dpi), cria a pasta se preciso e fecha a figura."""
    out = Path(path)
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, dpi=150, bbox_inches="tight")
    plt.close(fig)
    return out
