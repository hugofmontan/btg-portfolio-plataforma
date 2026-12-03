"""Validação de μ, Σ e r_f antes de qualquer conta do otimizador (SPEC §4.9).

Todas as funções do otimizador passam por `validar_entrada`. Uma entrada errada vira um
`OtimizadorErro` com código, em vez de uma carteira sem sentido.
"""

from __future__ import annotations

import numbers

import numpy as np
import pandas as pd

from otimizador.erros import OtimizadorErro

# Diferença máxima aceita entre Σ e a sua transposta. A covariância calculada pelo pandas sai
# simétrica até a última casa; acima disso, a matriz foi digitada ou montada errado.
TOLERANCIA_SIMETRIA = 1e-12


def validar_entrada(mu: object, cov: object, rf: object) -> None:
    """Confere que μ, Σ e r_f estão no formato que o otimizador espera.

    Parameters
    ----------
    mu :
        Retorno esperado anual de cada ativo (Series, um valor por ativo).
    cov :
        Covariância anual (DataFrame quadrado, com os mesmos ativos de `mu`, na mesma ordem,
        nas linhas e nas colunas).
    rf :
        Taxa livre de risco anual (número).

    Raises
    ------
    OtimizadorErro
        Com `code` em: entrada_invalida (tipo errado, NaN ou infinito), ativos_divergentes
        (μ e Σ com ativos diferentes ou fora de ordem, ou Σ não quadrada),
        covariancia_invalida (Σ não simétrica ou com variância negativa), poucos_ativos
        (menos de 2 ativos).
    """
    if not isinstance(mu, pd.Series):
        raise OtimizadorErro(
            f"μ precisa ser uma Series (um retorno anual por ativo) e recebi {type(mu).__name__}.",
            code="entrada_invalida",
            details={"campo": "mu", "tipo": type(mu).__name__},
        )
    if not isinstance(cov, pd.DataFrame):
        raise OtimizadorErro(
            f"Σ precisa ser um DataFrame (covariância anual) e recebi {type(cov).__name__}.",
            code="entrada_invalida",
            details={"campo": "cov", "tipo": type(cov).__name__},
        )
    if not isinstance(rf, numbers.Real) or isinstance(rf, bool):
        raise OtimizadorErro(
            f"r_f precisa ser um número (taxa anual em decimal) e recebi {type(rf).__name__}.",
            code="entrada_invalida",
            details={"campo": "rf", "tipo": type(rf).__name__},
        )
    for campo, nome, valores in (("mu", "μ", mu), ("cov", "Σ", cov), ("rf", "r_f", rf)):
        _exigir_finitos(campo, nome, valores)

    if cov.shape[0] != cov.shape[1]:
        raise OtimizadorErro(
            f"Σ precisa ser quadrada e tem {cov.shape[0]} linhas e {cov.shape[1]} colunas.",
            code="ativos_divergentes",
            details={"formato": list(cov.shape)},
        )
    ativos = list(mu.index)
    if list(cov.index) != ativos or list(cov.columns) != ativos:
        raise OtimizadorErro(
            "μ e Σ precisam ter os mesmos ativos, na mesma ordem. "
            f"μ: {ativos}; linhas de Σ: {list(cov.index)}; colunas de Σ: {list(cov.columns)}.",
            code="ativos_divergentes",
            details={"mu": ativos, "linhas": list(cov.index), "colunas": list(cov.columns)},
        )

    matriz = cov.to_numpy(dtype=float)
    diferenca = float(np.abs(matriz - matriz.T).max()) if matriz.size else 0.0
    if diferenca > TOLERANCIA_SIMETRIA:
        raise OtimizadorErro(
            "Σ não é simétrica: a covariância de A com B tem de ser igual à de B com A. "
            f"Maior diferença encontrada: {_br(diferenca)}.",
            code="covariancia_invalida",
            details={"maior_diferenca": diferenca},
        )
    negativas = [a for a, v in zip(ativos, np.diag(matriz)) if v < 0]
    if negativas:
        raise OtimizadorErro(
            f"Variância negativa na diagonal de Σ para {negativas}. Variância é um quadrado e "
            "não pode ser negativa.",
            code="covariancia_invalida",
            details={"ativos": negativas},
        )

    if len(ativos) < 2:
        raise OtimizadorErro(
            f"O otimizador precisa de ao menos 2 ativos para combinar e recebi {len(ativos)}.",
            code="poucos_ativos",
            details={"n": len(ativos)},
        )


def _exigir_finitos(campo: str, nome: str, valores: object) -> None:
    """Recusa com `entrada_invalida` texto, NaN ou infinito em μ, Σ ou r_f."""
    try:
        numeros = np.asarray(valores, dtype=float)
    except (TypeError, ValueError):
        raise OtimizadorErro(
            f"{nome} tem valores que não são números.",
            code="entrada_invalida",
            details={"campo": campo},
        ) from None
    if not np.isfinite(numeros).all():
        raise OtimizadorErro(
            f"{nome} tem valores ausentes (NaN) ou infinitos. O otimizador não preenche dados: "
            "confira o cálculo de μ, Σ e r_f.",
            code="entrada_invalida",
            details={"campo": campo},
        )


def _br(x: float) -> str:
    """Número com 4 algarismos significativos e vírgula decimal, para as mensagens de erro."""
    return f"{x:.4g}".replace(".", ",")
