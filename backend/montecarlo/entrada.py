"""Validação de μ, Σ, r_f e dos parâmetros da simulação (SPEC §4.10).

Toda função pública do motor passa por aqui. Entrada errada vira `MotorErro` com código, em
vez de uma nuvem sem sentido.
"""

from __future__ import annotations

import numbers

import numpy as np
import pandas as pd

from montecarlo.erros import MotorErro

MIN_ATIVOS = 2
MAX_ATIVOS = 20
MAX_N = 200_000
TOLERANCIA_SOMA = 1e-6  # pesos somam 1 até aqui
# Diferença máxima aceita entre Σ e a sua transposta. A covariância do pandas sai simétrica
# até a última casa; acima disso, a matriz foi digitada ou montada errado.
TOLERANCIA_SIMETRIA = 1e-12


def validar_mu_cov_rf(mu: object, cov: object, rf: object) -> None:
    """Confere que μ, Σ e r_f estão no formato que o motor espera.

    Parameters
    ----------
    mu :
        Retorno esperado anual de cada ativo (Series, um valor por ativo).
    cov :
        Covariância anual (DataFrame quadrado, com os mesmos ativos de `mu`, na mesma ordem).
    rf :
        Taxa livre de risco anual (número).

    Raises
    ------
    MotorErro
        `entrada_invalida` (tipo errado, NaN ou infinito), `ativos_divergentes` (μ e Σ com
        ativos diferentes ou fora de ordem, ou Σ não quadrada), `covariancia_invalida`
        (Σ não simétrica ou com variância negativa).
    """
    if not isinstance(mu, pd.Series):
        raise MotorErro(
            f"μ precisa ser uma Series (um retorno anual por ativo) e recebi {type(mu).__name__}.",
            code="entrada_invalida",
            details={"campo": "mu", "tipo": type(mu).__name__},
        )
    if not isinstance(cov, pd.DataFrame):
        raise MotorErro(
            f"Σ precisa ser um DataFrame (covariância anual) e recebi {type(cov).__name__}.",
            code="entrada_invalida",
            details={"campo": "cov", "tipo": type(cov).__name__},
        )
    if isinstance(rf, bool) or not isinstance(rf, numbers.Real):
        raise MotorErro(
            f"r_f precisa ser um número (taxa anual em decimal) e recebi {type(rf).__name__}.",
            code="entrada_invalida",
            details={"campo": "rf", "tipo": type(rf).__name__},
        )
    for campo, nome, valores in (
        ("mu", "μ", mu.to_numpy(dtype=float)),
        ("cov", "Σ", cov.to_numpy(dtype=float)),
        ("rf", "r_f", np.array([rf], dtype=float)),
    ):
        if not np.isfinite(valores).all():
            raise MotorErro(
                f"{nome} tem NaN ou infinito.",
                code="entrada_invalida",
                details={"campo": campo},
            )
    ativos = [str(a) for a in mu.index]
    linhas = [str(a) for a in cov.index]
    colunas = [str(a) for a in cov.columns]
    if cov.shape[0] != cov.shape[1] or linhas != ativos or colunas != ativos:
        raise MotorErro(
            "μ e Σ precisam ter os mesmos ativos, na mesma ordem, e Σ precisa ser quadrada. "
            f"μ: {ativos}; Σ linhas: {linhas}; Σ colunas: {colunas}.",
            code="ativos_divergentes",
            details={"mu": ativos, "cov_linhas": linhas, "cov_colunas": colunas},
        )
    matriz = cov.to_numpy(dtype=float)
    if not np.allclose(matriz, matriz.T, atol=TOLERANCIA_SIMETRIA, rtol=0):
        raise MotorErro(
            "Σ não é simétrica.",
            code="covariancia_invalida",
            details={"motivo": "assimetrica"},
        )
    if (np.diag(matriz) < 0).any():
        raise MotorErro(
            "Σ tem variância negativa na diagonal.",
            code="covariancia_invalida",
            details={"motivo": "variancia_negativa", "diagonal": np.diag(matriz).tolist()},
        )


def validar_numero_de_ativos(k: int) -> None:
    """O barema pede de 2 a 20 ativos; fora disso o motor recusa."""
    if k < MIN_ATIVOS or k > MAX_ATIVOS:
        raise MotorErro(
            f"O motor aceita de {MIN_ATIVOS} a {MAX_ATIVOS} ativos e recebeu {k}.",
            code="ativos_fora_do_limite",
            details={"ativos": k, "minimo": MIN_ATIVOS, "maximo": MAX_ATIVOS},
        )


def validar_inteiro(valor: object, campo: str, minimo: int, maximo: int | None = None) -> int:
    """Inteiro (não bool) dentro de [minimo, maximo]; devolve `int(valor)`."""
    fora = (
        isinstance(valor, bool)
        or not isinstance(valor, numbers.Integral)
        or int(valor) < minimo
        or (maximo is not None and int(valor) > maximo)
    )
    if fora:
        faixa = f"≥ {minimo}" if maximo is None else f"entre {minimo} e {maximo}"
        raise MotorErro(
            f"{campo} precisa ser um inteiro {faixa} e recebi {valor!r}.",
            code="entrada_invalida",
            details={"campo": campo, "minimo": minimo, "maximo": maximo},
        )
    return int(valor)


def validar_positivo(valor: object, campo: str) -> float:
    """Número finito maior que zero; devolve `float(valor)`."""
    if (
        isinstance(valor, bool)
        or not isinstance(valor, numbers.Real)
        or not np.isfinite(valor)
        or valor <= 0
    ):
        raise MotorErro(
            f"{campo} precisa ser um número maior que zero e recebi {valor!r}.",
            code="entrada_invalida",
            details={"campo": campo},
        )
    return float(valor)


def validar_semente(semente: object) -> int | None:
    """`None` (sem semente) ou inteiro ≥ 0."""
    if semente is None:
        return None
    return validar_inteiro(semente, "semente", 0)


def validar_pesos(pesos: object, mu: pd.Series) -> np.ndarray:
    """Pesos ≥ 0 somando 1, com os mesmos ativos de μ na mesma ordem; devolve o vetor."""
    if not isinstance(pesos, pd.Series):
        raise MotorErro(
            f"pesos precisa ser uma Series (um peso por ativo) e recebi {type(pesos).__name__}.",
            code="pesos_invalidos",
            details={"campo": "pesos"},
        )
    ativos_pesos = [str(a) for a in pesos.index]
    ativos_mu = [str(a) for a in mu.index]
    if ativos_pesos != ativos_mu:
        raise MotorErro(
            f"pesos precisa ter os mesmos ativos de μ, na mesma ordem: {ativos_mu}.",
            code="pesos_invalidos",
            details={"pesos": ativos_pesos, "mu": ativos_mu},
        )
    w = pesos.to_numpy(dtype=float)
    if not np.isfinite(w).all() or (w < 0).any() or abs(w.sum() - 1) > TOLERANCIA_SOMA:
        raise MotorErro(
            f"pesos precisam ser ≥ 0 e somar 1 (soma {w.sum():.6f}, mínimo {w.min():.6f}).",
            code="pesos_invalidos",
            details={"soma": float(w.sum()), "minimo": float(w.min())},
        )
    return w
