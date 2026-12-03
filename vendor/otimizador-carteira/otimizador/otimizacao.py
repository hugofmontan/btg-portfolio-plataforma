"""Ponto de entrada do otimizador: μ, Σ e r_f → todas as carteiras num objeto só (SPEC §4.8)."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from otimizador.carteiras import (
    Carteira,
    carteira_maximo_sharpe,
    carteira_variancia_minima,
    metricas_carteira,
)
from otimizador.entrada import validar_entrada
from otimizador.fronteira import fronteira_eficiente


@dataclass(frozen=True)
class ResultadoOtimizacao:
    """Resultado de `otimizar`: as carteiras e os insumos usados para chegar nelas.

    Attributes
    ----------
    variancia_minima :
        Carteira de variância mínima global (menor volatilidade possível).
    maximo_sharpe :
        Carteira de máximo Índice de Sharpe (maior (Rp − r_f) ÷ σp).
    pesos_iguais :
        Referência sem otimização: wᵢ = 1/n em cada ativo.
    fronteira :
        Fronteira Eficiente, uma linha por retorno-alvo (SPEC §4.4).
    ativos :
        Nomes dos ativos, na ordem de `mu` e de `cov`.
    mu, cov, rf :
        Cópias do retorno esperado anual, da covariância anual e da taxa livre de risco anual
        recebidos.
    """

    variancia_minima: Carteira
    maximo_sharpe: Carteira
    pesos_iguais: Carteira
    fronteira: pd.DataFrame
    ativos: tuple
    mu: pd.Series
    cov: pd.DataFrame
    rf: float


def otimizar(mu: pd.Series, cov: pd.DataFrame, rf: float, n_pontos: int = 50) -> ResultadoOtimizacao:
    """Calcula as carteiras do otimizador a partir de μ, Σ e r_f anuais.

    Parameters
    ----------
    mu :
        Retorno esperado anual de cada ativo (Series), como `analyze(...).expected_returns`.
    cov :
        Covariância anual (DataFrame), com os mesmos ativos de `mu` e na mesma ordem, como
        `analyze(...).covariance`.
    rf :
        Taxa livre de risco anual (número): média do CDI diário × 252.
    n_pontos :
        Número de retornos-alvo da Fronteira Eficiente (SPEC §4.4).

    Returns
    -------
    ResultadoOtimizacao
        Variância mínima, máximo Sharpe, pesos iguais, Fronteira Eficiente e os insumos.
        `mu` e `cov` recebidos não são alterados.

    Raises
    ------
    OtimizadorErro
        Os códigos de `validar_entrada`, sharpe_indefinido e nao_convergiu.
    """
    validar_entrada(mu, cov, rf)
    n = len(mu)
    return ResultadoOtimizacao(
        variancia_minima=carteira_variancia_minima(mu, cov, rf),
        maximo_sharpe=carteira_maximo_sharpe(mu, cov, rf),
        pesos_iguais=metricas_carteira(np.full(n, 1.0 / n), mu, cov, rf),
        fronteira=fronteira_eficiente(mu, cov, rf, n_pontos),
        ativos=tuple(mu.index),
        mu=mu.copy(),
        cov=cov.copy(),
        rf=float(rf),
    )
