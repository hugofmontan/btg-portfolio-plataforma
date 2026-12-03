"""μ, Σ e r_f da janela completa da base, prontos para o motor (SPEC §4.1).

A janela é a de dados completos das séries simuláveis, derivada da base por
`janela_completa()`, nunca digitada. Os retornos do período passam pelo `analyze()` da
Sprint 2 e voltam com um diagnóstico: número de pregões, número de condição de Σ e alertas.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from functools import lru_cache

import numpy as np
import pandas as pd
from risk_return import analyze

from montecarlo.dados import (
    CDI,
    SIMULAVEIS,
    carregar_precos,
    conferir_ativos,
    janela_completa,
    retornos_periodo,
)

P = 252
LIMITE_CONDICAO = 1e6  # acima disso, Σ está mal condicionada (alerta, não bloqueio)


@dataclass(frozen=True)
class Mercado:
    """μ, Σ e r_f da janela completa, com o diagnóstico do período.

    `inicio`/`fim` são o primeiro e o último retorno; `janela_inicio`/`janela_fim` são os
    limites da janela de dados completos (primeiro e último preço).
    """

    ativos: list[str]
    mu: pd.Series
    cov: pd.DataFrame
    rf: float
    pregoes: int
    inicio: str
    fim: str
    janela_inicio: str
    janela_fim: str
    condicao: float
    alertas: list[dict] = field(default_factory=list)
    alertas_s2: list[str] = field(default_factory=list)


@lru_cache(maxsize=1)
def base_em_cache() -> pd.DataFrame:
    """A base versionada, lida uma vez por processo."""
    return carregar_precos()


def preparar_mercado(ativos: list[str] | None = None, precos: pd.DataFrame | None = None) -> Mercado:
    """Calcula μ, Σ e r_f da janela completa para os ativos pedidos.

    Parameters
    ----------
    ativos :
        Séries simuláveis a incluir, na ordem pedida. Sem argumento, todas as de `SIMULAVEIS`.
        A janela é sempre a das séries simuláveis inteiras, para dois subconjuntos serem
        comparáveis.
    precos :
        Saída de `carregar_precos()`; sem argumento, a base versionada em cache.

    Raises
    ------
    MotorErro
        `ativo_desconhecido`, `ativo_nao_simulavel` e os erros de `retornos_periodo`.
    """
    colunas = conferir_ativos(ativos) if ativos is not None else list(SIMULAVEIS)
    base = precos if precos is not None else base_em_cache()
    inicio_c, fim_c = janela_completa(base)
    inicio, fim = str(inicio_c.date()), str(fim_c.date())
    r = retornos_periodo(base, inicio, fim, colunas)
    an = analyze(r)
    # O CDI sempre vem do período, mesmo quando não está entre os ativos escolhidos.
    rf = float(retornos_periodo(base, inicio, fim, [CDI])[CDI].mean() * P)
    cond = float(np.linalg.cond(an.covariance.to_numpy(dtype=float)))
    alertas: list[dict] = []
    if cond > LIMITE_CONDICAO:
        alertas.append(
            {
                "code": "covariancia_mal_condicionada",
                "message": f"Número de condição de Σ é {cond:.2e} (limite {LIMITE_CONDICAO:.0e}).",
                "details": {"condicao": cond, "limite": LIMITE_CONDICAO},
            }
        )
    return Mercado(
        ativos=colunas,
        mu=an.expected_returns,
        cov=an.covariance,
        rf=rf,
        pregoes=len(r),
        inicio=str(r.index[0].date()),
        fim=str(r.index[-1].date()),
        janela_inicio=inicio,
        janela_fim=fim,
        condicao=cond,
        alertas=alertas,
        alertas_s2=list(an.warnings),
    )
