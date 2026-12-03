"""Planilha da Sprint 1 extraída para CSV: o cálculo independente feito no Excel.

Os CSVs em `data/planilha_s1/` saem de `scripts/extrair_planilha_s1.py` e guardam os
valores calculados pelas fórmulas do Excel (COVARIANCE.S, MÉDIA × 252, DESVPAD.A × √252).
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

PLANILHA_DIR = Path(__file__).resolve().parents[1] / "data" / "planilha_s1"


def load_planilha_returns() -> pd.DataFrame:
    """Retornos lineares diários da aba "Retorno Linear" (496 dias × 10 ativos)."""
    return pd.read_csv(PLANILHA_DIR / "retornos.csv", index_col="data", parse_dates=["data"])


def load_planilha_expected() -> pd.DataFrame:
    """Retorno esperado e volatilidade anuais da aba "Markowitz", por ativo."""
    return pd.read_csv(PLANILHA_DIR / "esperado.csv", index_col="ativo")


def load_planilha_covariance() -> pd.DataFrame:
    """Covariância anualizada (retornos lineares) da aba "Covariância"."""
    return pd.read_csv(PLANILHA_DIR / "cov_anual.csv", index_col="ativo")
