"""Motor de Monte Carlo: sorteia carteiras e calcula retorno, volatilidade e Sharpe de cada
uma, de forma vetorizada (SPEC §4.3 e §4.4, ADRs 0002 e 0003).

O motor não conhece a planilha nem a API: recebe μ, Σ e r_f (normalmente do `analyze()` da
Sprint 2) e devolve uma tabela no formato combinado com o Otimizador.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from montecarlo.entrada import (
    MAX_N,
    validar_inteiro,
    validar_mu_cov_rf,
    validar_numero_de_ativos,
    validar_positivo,
    validar_semente,
)

COLUNAS_METRICAS = ("retorno", "volatilidade", "sharpe")


def metricas_carteiras(
    W: np.ndarray, mu: np.ndarray, cov: np.ndarray, rf: float
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Retorno, volatilidade e Sharpe de cada linha de `W`, sem laço em Python.

    Retorno = W·μ. Variância = diagonal de W·Σ·Wᵀ, calculada por `einsum` sem montar a matriz
    n × n. Sharpe = (retorno − r_f) ÷ volatilidade, NaN quando a volatilidade é zero.
    """
    retorno = W @ mu
    variancia = np.einsum("ij,jk,ik->i", W, cov, W)
    volatilidade = np.sqrt(np.maximum(variancia, 0.0))
    with np.errstate(divide="ignore", invalid="ignore"):
        sharpe = np.where(volatilidade > 0.0, (retorno - rf) / volatilidade, np.nan)
    return retorno, volatilidade, sharpe


def simular_carteiras(
    mu: pd.Series,
    cov: pd.DataFrame,
    rf: float,
    n: int = 10_000,
    alpha: float = 1.0,
    semente: int | None = 42,
) -> pd.DataFrame:
    """Sorteia `n` carteiras sem venda a descoberto e calcula as métricas de cada uma.

    Os pesos vêm de uma Dirichlet(α, …, α): com α = 1 toda alocação possível tem a mesma
    chance (uniforme no simplex); com α < 1 as carteiras concentradas ficam mais prováveis.
    Com a mesma semente e o mesmo número de ativos, os pesos sorteados são os mesmos em
    qualquer μ e Σ.

    Parameters
    ----------
    mu, cov, rf :
        Retorno esperado anual por ativo, covariância anual (mesmos ativos, mesma ordem) e
        taxa livre de risco anual, em decimal.
    n :
        Número de carteiras (1 a 200.000). Padrão 10.000.
    alpha :
        Parâmetro da Dirichlet (> 0). Padrão 1.
    semente :
        Semente de `numpy.random.default_rng`. Padrão 42; `None` sorteia sem semente.

    Returns
    -------
    pd.DataFrame
        Uma linha por carteira: `retorno`, `volatilidade`, `sharpe` e um peso por ativo, na
        ordem de `mu`. Valores anuais em decimal. Sharpe é NaN quando a volatilidade é zero.

    Raises
    ------
    MotorErro
        `entrada_invalida`, `ativos_divergentes`, `covariancia_invalida`,
        `ativos_fora_do_limite`.
    """
    validar_mu_cov_rf(mu, cov, rf)
    validar_numero_de_ativos(len(mu))
    total = validar_inteiro(n, "n", 1, MAX_N)
    a = validar_positivo(alpha, "alpha")
    s = validar_semente(semente)

    k = len(mu)
    rng = np.random.default_rng(s)
    W = rng.dirichlet(np.full(k, a), size=total)
    # A Dirichlet já devolve linhas que somam 1; a divisão só apara erro de ponto flutuante.
    W = W / W.sum(axis=1, keepdims=True)

    retorno, volatilidade, sharpe = metricas_carteiras(
        W, mu.to_numpy(dtype=float), cov.to_numpy(dtype=float), float(rf)
    )
    ativos = [str(c) for c in mu.index]
    dados: dict[str, np.ndarray] = {
        "retorno": retorno,
        "volatilidade": volatilidade,
        "sharpe": sharpe,
    }
    for i, ativo in enumerate(ativos):
        dados[ativo] = W[:, i]
    return pd.DataFrame(dados, columns=[*COLUNAS_METRICAS, *ativos])
