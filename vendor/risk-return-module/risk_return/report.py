"""Tabelas e texto em Markdown gerados a partir de `RiskReturnAnalysis`."""

from __future__ import annotations

import pandas as pd

from risk_return.analysis import RiskReturnAnalysis
from risk_return.inputs import require_frame


def correlation_pairs(corr: pd.DataFrame) -> pd.DataFrame:
    """Lista cada par de ativos uma vez, do mais ao menos correlacionado (NaN no fim).

    Returns
    -------
    pd.DataFrame
        Colunas `ativo_a`, `ativo_b`, `rho`; n·(n−1)/2 linhas.
    """
    corr = require_frame(corr, "a matriz de correlação de analyze()")
    cols = list(corr.columns)
    rows = [
        {"ativo_a": a, "ativo_b": b, "rho": float(corr.loc[a, b])}
        for i, a in enumerate(cols)
        for b in cols[i + 1 :]
    ]
    pairs = pd.DataFrame(rows, columns=["ativo_a", "ativo_b", "rho"])
    return pairs.sort_values("rho", ascending=False, na_position="last", kind="stable").reset_index(drop=True)


def _label(ticker: object) -> str:
    return str(ticker).removesuffix(".SA")


def _pct(x: float, decimals: int = 2) -> str:
    return "n/d" if pd.isna(x) else f"{x * 100:.{decimals}f}%".replace(".", ",")


def _num(x: float, decimals: int = 2) -> str:
    return "n/d" if pd.isna(x) else f"{x:.{decimals}f}".replace(".", ",")


def metrics_markdown(analysis: RiskReturnAnalysis, *, source: str) -> str:
    """Relatório em Markdown com as métricas, a covariância, os pares e os alertas.

    Não carimba data de geração: o mesmo dado gera o mesmo arquivo, e o teste
    `test_metrics_evidence_is_current` acusa quando o arquivo versionado ficou velho.
    """
    t = analysis.table
    p = analysis.periods_per_year
    lines = [
        "# Métricas de risco e retorno — carteira oficial",
        "",
        f"- Fonte: {source}",
        f"- Período dos retornos: {analysis.start:%Y-%m-%d} → {analysis.end:%Y-%m-%d} "
        f"({analysis.n_observations} retornos diários)",
        f"- Anualização: média × {p}, desvio × √{p}, covariância × {p} (ADR 0001)",
        "- Gerado por `python -m risk_return --saida docs`. Não edite à mão.",
        "",
        "## Por ativo",
        "",
        "| Ativo | Retorno esperado anual (μ×252) | Volatilidade anual (σ×√252) | CAGR | Retorno ÷ volatilidade | Drawdown máx. | Assimetria | Curtose exc. | Menor dia | Maior dia |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for ticker, row in t.iterrows():
        lines.append(
            f"| {_label(ticker)} | {_pct(row['retorno_anual'])} | {_pct(row['volatilidade_anual'])} | "
            f"{_pct(row['cagr'])} | {_num(row['retorno_por_volatilidade'])} | "
            f"{_pct(row['max_drawdown'])} | {_num(row['assimetria'])} | {_num(row['curtose_excesso'])} | "
            f"{_pct(row['minimo_diario'])} | {_pct(row['maximo_diario'])} |"
        )
    labels = [_label(c) for c in analysis.covariance.columns]
    lines += [
        "",
        "## Covariância anualizada (entrada do Markowitz)",
        "",
        "| | " + " | ".join(labels) + " |",
        "|---|" + "---:|" * len(labels),
    ]
    for ticker, row in analysis.covariance.iterrows():
        lines.append(f"| {_label(ticker)} | " + " | ".join(_num(v, 6) for v in row) + " |")
    lines += [
        "",
        f"Número de condição de Σ: {_num(analysis.condition_number, 2)} (ADR 0003).",
        "",
        "## Pares, do mais ao menos correlacionado (Pearson)",
        "",
        "| Par | ρ |",
        "|---|---:|",
    ]
    for _, pr in correlation_pairs(analysis.correlation).iterrows():
        lines.append(f"| {_label(pr['ativo_a'])}–{_label(pr['ativo_b'])} | {_num(pr['rho'], 3)} |")
    lines += [
        "",
        f"Maior diferença entre Spearman e Pearson num par: {_num(analysis.pearson_spearman_gap, 3)} (ADR 0006).",
        f"Menor fração do eixo comum ocupada por um ativo nos histogramas: {_pct(analysis.min_axis_share, 0)} (ADR 0005).",
        "",
        "## Alertas de revisão das ADRs",
        "",
    ]
    if analysis.undefined_correlations:
        for pair, reason in analysis.undefined_correlations.items():
            lines.append(f"- Correlação não definida em {pair}: {reason}")
    lines += [f"- {w}" for w in analysis.warnings] or ["- Nenhum gatilho de revisão disparou com estes dados."]
    return "\n".join(lines) + "\n"
