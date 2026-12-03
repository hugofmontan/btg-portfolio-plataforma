"""Fronteira Eficiente: 50 retornos-alvo no trecho eficiente (SPEC §4.4, ADR 0003)."""

from __future__ import annotations

import numbers

import numpy as np
import pandas as pd

from otimizador.carteiras import carteira_variancia_minima, ponto_fronteira
from otimizador.entrada import validar_entrada
from otimizador.erros import OtimizadorErro


def fronteira_eficiente(
    mu: pd.Series,
    cov: pd.DataFrame,
    rf: float,
    n_pontos: int = 50,
) -> pd.DataFrame:
    """Calcula os pontos do trecho eficiente da fronteira, com SLSQP.

    Gera `n_pontos` retornos-alvo igualmente espaçados entre o retorno da carteira de
    variância mínima global e o maior μ entre os ativos, resolvendo cada ponto com
    `ponto_fronteira()` (ADR 0003). Abaixo da variância mínima a curva entrega mais risco
    para menos retorno e fica fora.

    Parameters
    ----------
    mu, cov, rf :
        Retorno esperado anual, covariância anual e taxa livre de risco anual
        (ver `validar_entrada`).
    n_pontos :
        Quantidade de pontos da fronteira (mínimo 2; padrão 50, SPEC §4.4).

    Returns
    -------
    pd.DataFrame
        Uma linha por retorno-alvo, com as colunas `retorno_alvo`, `retorno`,
        `volatilidade`, `sharpe` e uma coluna de peso por ativo, na ordem de `mu`.

    Raises
    ------
    OtimizadorErro
        Os códigos de `validar_entrada`; `entrada_invalida` se `n_pontos` não for um
        inteiro maior ou igual a 2; `nao_convergiu` se o SLSQP falhar em algum ponto.
    """
    validar_entrada(mu, cov, rf)
    if isinstance(n_pontos, bool) or not isinstance(n_pontos, numbers.Integral) or int(n_pontos) < 2:
        raise OtimizadorErro(
            f"n_pontos precisa ser um inteiro maior ou igual a 2 e recebi {n_pontos!r}.",
            code="entrada_invalida",
            details={"campo": "n_pontos"},
        )
    total_pontos = int(n_pontos)

    minima = carteira_variancia_minima(mu, cov, rf)
    menor_mu, maior_mu = float(mu.min()), float(mu.max())
    inicio = float(np.clip(minima.retorno, menor_mu, maior_mu))
    alvos = np.clip(np.linspace(inicio, maior_mu, total_pontos), menor_mu, maior_mu)

    ativos = list(mu.index)
    linhas: list[dict[str, float]] = []
    for alvo in alvos:
        alvo_float = float(alvo)
        carteira = ponto_fronteira(mu, cov, rf, alvo_float)
        linha: dict[str, float] = {
            "retorno_alvo": alvo_float,
            "retorno": carteira.retorno,
            "volatilidade": carteira.volatilidade,
            "sharpe": carteira.sharpe,
        }
        for ativo in ativos:
            linha[ativo] = float(carteira.pesos[ativo])
        linhas.append(linha)

    return pd.DataFrame(linhas, columns=["retorno_alvo", "retorno", "volatilidade", "sharpe", *ativos])
