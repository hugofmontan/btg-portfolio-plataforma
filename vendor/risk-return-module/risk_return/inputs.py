"""Validação da entrada: o DataFrame de retornos diários do Coletor (Sprint 1).

O módulo recusa a entrada em vez de corrigi-la (ADR 0004): um número errado que sai
com status de sucesso chega ao gestor como se fosse verdade.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from market_data_pipeline.exceptions import PipelineError

# Limites da checagem de unidade (ADR 0004). Retorno diário em decimal: 0,01 = 1%.
MAX_ABS_DAILY_RETURN = 1.0  # |r| >= 100% num único dia: preço ou percentual
MAX_DAILY_STD = 0.20  # desvio diário acima de 20%: percentual
MAX_ABS_DAILY_MEAN = 0.01  # média acima de 1% ao dia (~1.100% ao ano): percentual
MIN_OBS_FOR_MEAN_CHECK = 20  # com poucas linhas a média ainda oscila demais


class RiskInputError(PipelineError):
    """Entrada recusada pelo módulo. `code` identifica a regra; `details` traz o caso."""

    def __init__(self, message: str, *, code: str, details: dict | None = None):
        super().__init__(message, code=code, details=details)


def require_frame(obj: object, what: str) -> pd.DataFrame:
    """Recusa com `not_a_dataframe` o que não for DataFrame (matriz ou tabela de `analyze`)."""
    if not isinstance(obj, pd.DataFrame):
        raise RiskInputError(
            f"Esperava {what} (DataFrame) e recebi {type(obj).__name__}.",
            code="not_a_dataframe",
            details={"type": type(obj).__name__},
        )
    return obj


def _br(x: float) -> str:
    """Número com 4 algarismos significativos e vírgula decimal, para as mensagens de erro."""
    return f"{x:.4g}".replace(".", ",")


def validate_returns(returns: object, *, min_observations: int = 2) -> pd.DataFrame:
    """Confere que `returns` é um DataFrame de retornos diários em decimal, pronto para métricas.

    Parameters
    ----------
    returns :
        DataFrame com uma coluna por ativo e índice de datas, como `PipelineResult.returns`.
    min_observations :
        Mínimo de linhas. O desvio amostral (ddof=1) exige ao menos 2.

    Returns
    -------
    pd.DataFrame
        O próprio `returns`, sem cópia nem alteração.

    Raises
    ------
    RiskInputError
        Com `code` em: not_a_dataframe, empty, index_not_datetime, duplicate_dates,
        unsorted_index, duplicate_tickers, non_numeric, missing_values,
        too_few_observations, unit_suspect.
    """
    if not isinstance(returns, pd.DataFrame):
        hint = " Para um único ativo, use serie.to_frame()." if isinstance(returns, pd.Series) else ""
        raise RiskInputError(
            f"Esperava um DataFrame de retornos diários e recebi {type(returns).__name__}.{hint}",
            code="not_a_dataframe",
            details={"type": type(returns).__name__},
        )
    if returns.shape[0] == 0 or returns.shape[1] == 0:
        raise RiskInputError(
            "DataFrame vazio: não há ativos ou datas para analisar.",
            code="empty",
            details={"shape": list(returns.shape)},
        )
    if not isinstance(returns.index, pd.DatetimeIndex):
        raise RiskInputError(
            "O índice precisa ser de datas (DatetimeIndex), como sai do Coletor.",
            code="index_not_datetime",
            details={"index_type": type(returns.index).__name__},
        )
    if not returns.index.is_unique:
        dup = returns.index[returns.index.duplicated()].strftime("%Y-%m-%d").tolist()
        raise RiskInputError(
            f"Datas repetidas no índice: {dup[:5]}.", code="duplicate_dates", details={"dates": dup}
        )
    if not returns.index.is_monotonic_increasing:
        raise RiskInputError("O índice de datas não está em ordem crescente.", code="unsorted_index")
    if not returns.columns.is_unique:
        dup_cols = returns.columns[returns.columns.duplicated()].tolist()
        raise RiskInputError(
            f"Ativos repetidos nas colunas: {dup_cols}.",
            code="duplicate_tickers",
            details={"tickers": dup_cols},
        )
    non_numeric = [c for c in returns.columns if not pd.api.types.is_numeric_dtype(returns[c])]
    if non_numeric:
        raise RiskInputError(
            f"Colunas não numéricas: {non_numeric}.",
            code="non_numeric",
            details={"tickers": non_numeric},
        )
    finite = np.isfinite(returns.to_numpy(dtype=float))
    if not finite.all():
        bad = returns.columns[~finite.all(axis=0)].tolist()
        raise RiskInputError(
            f"Valores ausentes ou infinitos em {bad}. O módulo não preenche nem descarta dados: "
            "use o DataFrame `returns` do Coletor, que já sai alinhado e sem lacunas (ADR 0004).",
            code="missing_values",
            details={"tickers": bad},
        )
    if len(returns) < min_observations:
        raise RiskInputError(
            f"São necessárias ao menos {min_observations} datas; recebi {len(returns)}.",
            code="too_few_observations",
            details={"n": len(returns), "min": min_observations},
        )
    _check_unit(returns)
    return returns


def _check_unit(returns: pd.DataFrame) -> None:
    """Recusa colunas cuja escala não é de retorno diário em decimal (ADR 0004)."""
    max_abs = returns.abs().max()
    std = returns.std(ddof=1)
    mean = returns.mean()
    suspects: dict[str, str] = {}
    for col in returns.columns:
        if max_abs[col] >= MAX_ABS_DAILY_RETURN:
            suspects[str(col)] = f"|retorno| máximo de {_br(max_abs[col])} num único dia"
        elif std[col] > MAX_DAILY_STD:
            suspects[str(col)] = f"desvio diário de {_br(std[col])}"
        elif len(returns) >= MIN_OBS_FOR_MEAN_CHECK and abs(mean[col]) > MAX_ABS_DAILY_MEAN:
            suspects[str(col)] = f"média diária de {_br(mean[col])}"
    if suspects:
        listed = "; ".join(f"{k}: {v}" for k, v in suspects.items())
        raise RiskInputError(
            "Valores fora da escala de retorno diário em decimal (0,01 = 1%). "
            f"Parece preço ou percentual — {listed}.",
            code="unit_suspect",
            details={"suspects": suspects},
        )
