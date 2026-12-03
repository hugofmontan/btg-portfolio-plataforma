"""Nuvem provisória de carteiras aleatórias no formato do Motor de Monte Carlo (SPEC §4.5, ADR 0003)."""

from __future__ import annotations

import numbers

import numpy as np
import pandas as pd

from otimizador.entrada import validar_entrada
from otimizador.erros import OtimizadorErro


def nuvem_aleatoria(
    mu: pd.Series,
    cov: pd.DataFrame,
    rf: float,
    n: int = 10000,
    semente: int | None = 42,
) -> pd.DataFrame:
    """Sorteia carteiras aleatórias sem venda a descoberto no formato da nuvem do grupo.

    Para cada carteira, sorteia um número uniforme entre 0 e 1 por classe e divide pela
    soma, garantindo pesos >= 0 somando 1. Calcula retorno, volatilidade e Sharpe com as
    mesmas fórmulas anuais da SPEC §4.2. Quando o Motor de Monte Carlo for entregue, a
    tabela dele entra diretamente em `grafico_final()` no lugar desta (ADR 0003).

    Parameters
    ----------
    mu, cov, rf :
        Retorno esperado anual, covariância anual e taxa livre de risco anual
        (ver `validar_entrada`).
    n :
        Quantidade de carteiras sorteadas (padrão 10.000, SPEC §4.5).
    semente :
        Semente do gerador de números aleatórios (`np.random.default_rng`). Padrão 42.

    Returns
    -------
    pd.DataFrame
        Uma linha por carteira simulada, com as colunas `retorno`, `volatilidade`,
        `sharpe` e uma coluna de peso por ativo, na ordem de `mu`. Valores anuais em
        decimal.

    Raises
    ------
    OtimizadorErro
        Os códigos de `validar_entrada`; `entrada_invalida` se `n` não for inteiro >= 1
        ou `semente` for inválida.
    """
    validar_entrada(mu, cov, rf)
    if isinstance(n, bool) or not isinstance(n, numbers.Integral) or int(n) < 1:
        raise OtimizadorErro(
            f"n precisa ser um inteiro maior ou igual a 1 e recebi {n!r}.",
            code="entrada_invalida",
            details={"campo": "n"},
        )
    if semente is not None and (
        isinstance(semente, bool) or not isinstance(semente, numbers.Integral) or int(semente) < 0
    ):
        raise OtimizadorErro(
            f"semente precisa ser um inteiro não negativo (ou None) e recebi {semente!r}.",
            code="entrada_invalida",
            details={"campo": "semente"},
        )

    total = int(n)
    rng = np.random.default_rng(int(semente) if semente is not None else None)
    brutos = rng.random((total, len(mu)))
    somas = brutos.sum(axis=1, keepdims=True)
    # Em tese rng.random pode sortear todos zero na mesma linha; evita divisão por zero.
    zeros = somas.ravel() == 0.0
    if zeros.any():
        brutos[zeros] = 1.0
        somas[zeros] = float(len(mu))
    pesos = brutos / somas

    mu_arr = mu.to_numpy(dtype=float)
    cov_arr = cov.to_numpy(dtype=float)
    retorno = pesos @ mu_arr
    variancia = np.einsum("ij,jk,ik->i", pesos, cov_arr, pesos)
    volatilidade = np.sqrt(np.maximum(variancia, 0.0))
    sharpe = np.where(volatilidade > 0.0, (retorno - float(rf)) / volatilidade, np.nan)

    ativos = list(mu.index)
    dados: dict[str, np.ndarray] = {
        "retorno": retorno,
        "volatilidade": volatilidade,
        "sharpe": sharpe,
    }
    for i, ativo in enumerate(ativos):
        dados[ativo] = pesos[:, i]

    return pd.DataFrame(dados, columns=["retorno", "volatilidade", "sharpe", *ativos])
