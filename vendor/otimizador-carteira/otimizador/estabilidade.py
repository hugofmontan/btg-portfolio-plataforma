"""Estabilidade dos pesos ótimos em duas janelas históricas (SPEC §4.6, ADR 0004)."""

from __future__ import annotations

from collections.abc import Sequence

import pandas as pd

from otimizador.base import BaseCarregada
from otimizador.erros import OtimizadorErro
from otimizador.otimizacao import ResultadoOtimizacao, otimizar
from risk_return import TRADING_DAYS_PER_YEAR, analyze

# Duas metades da base oficial (SPEC §4.6, ADR 0004).
JANELAS_PADRAO: tuple[tuple[str, str], tuple[str, str]] = (
    ("2015-01-30", "2020-12-30"),
    ("2021-01-04", "2026-10-30"),
)


def estabilidade(
    base: BaseCarregada,
    janelas: Sequence[tuple[object, object]] = JANELAS_PADRAO,
) -> pd.DataFrame:
    """Compara os pesos ótimos entre duas janelas históricas, com a diferença em p.p.

    Em cada janela, filtra `base.retornos` e `base.cdi` pelas datas informadas, recalcula
    μ e Σ com `risk_return.analyze()` e r_f = média do CDI da janela × 252, e otimiza de
    novo via `otimizar()`.

    Parameters
    ----------
    base :
        Saída de `carregar_base()`.
    janelas :
        Par de janelas `((inicio_1, fim_1), (inicio_2, fim_2))`. Padrão:
        `2015–2020` e `2021–2026` (`JANELAS_PADRAO`, ADR 0004).

    Returns
    -------
    pd.DataFrame
        Uma linha por classe de ativo, com os pesos da variância mínima e do máximo
        Sharpe em cada janela (em decimal) e a diferença em pontos percentuais
        `(janela 2 − janela 1) × 100`.

    Raises
    ------
    OtimizadorErro
        `entrada_invalida` se `base` ou `janelas` estiverem fora do formato ou alguma
        janela tiver menos de 2 pregões.
    """
    if not isinstance(base, BaseCarregada):
        raise OtimizadorErro(
            "base precisa ser uma saída válida de `carregar_base()`.",
            code="entrada_invalida",
            details={"campo": "base"},
        )
    if isinstance(janelas, (str, bytes)) or not isinstance(janelas, Sequence) or len(janelas) != 2:
        raise OtimizadorErro(
            "janelas precisa conter exatamente dois pares (inicio, fim).",
            code="entrada_invalida",
            details={"campo": "janelas"},
        )

    resultados: list[ResultadoOtimizacao] = []
    periodos: list[tuple[pd.Timestamp, pd.Timestamp]] = []
    for idx, janela in enumerate(janelas, start=1):
        if isinstance(janela, (str, bytes)) or not isinstance(janela, Sequence) or len(janela) != 2:
            raise OtimizadorErro(
                f"A janela {idx} precisa ser um par (inicio, fim).",
                code="entrada_invalida",
                details={"campo": "janelas", "janela": idx},
            )
        inicio, fim = janela
        ret = base.retornos.loc[inicio:fim]
        cdi = base.cdi.loc[inicio:fim]
        if len(ret) < 2 or not cdi.index.equals(ret.index):
            raise OtimizadorErro(
                f"A janela {idx} ({inicio} a {fim}) precisa ter ao menos 2 pregões alinhados ao CDI.",
                code="entrada_invalida",
                details={"campo": "janelas", "janela": idx, "n_pregoes": len(ret)},
            )
        analise = analyze(ret)
        rf = float(cdi.mean() * TRADING_DAYS_PER_YEAR)
        resultados.append(otimizar(analise.expected_returns, analise.covariance, rf))
        periodos.append((pd.Timestamp(inicio), pd.Timestamp(fim)))

    rotulo_1, rotulo_2 = _rotulos_janelas(periodos[0], periodos[1])
    res_1, res_2 = resultados

    vm_1 = res_1.variancia_minima.pesos
    vm_2 = res_2.variancia_minima.pesos
    ms_1 = res_1.maximo_sharpe.pesos
    ms_2 = res_2.maximo_sharpe.pesos

    return pd.DataFrame(
        {
            f"Variância mínima {rotulo_1}": vm_1,
            f"Variância mínima {rotulo_2}": vm_2,
            "Variância mínima diferença (p.p.)": (vm_2 - vm_1) * 100.0,
            f"Máximo Sharpe {rotulo_1}": ms_1,
            f"Máximo Sharpe {rotulo_2}": ms_2,
            "Máximo Sharpe diferença (p.p.)": (ms_2 - ms_1) * 100.0,
        },
        index=base.retornos.columns,
    )


def _rotulos_janelas(
    p1: tuple[pd.Timestamp, pd.Timestamp],
    p2: tuple[pd.Timestamp, pd.Timestamp],
) -> tuple[str, str]:
    r1 = f"{p1[0].year}–{p1[1].year}"
    r2 = f"{p2[0].year}–{p2[1].year}"
    if r1 != r2 and p1[0].year != p1[1].year and p2[0].year != p2[1].year:
        return r1, r2
    return (
        f"{p1[0]:%d/%m/%Y}–{p1[1]:%d/%m/%Y}",
        f"{p2[0]:%d/%m/%Y}–{p2[1]:%d/%m/%Y}",
    )
