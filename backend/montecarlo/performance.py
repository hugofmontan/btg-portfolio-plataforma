"""Performance de cada série da base: base 100, retorno, volatilidade, Sharpe e drawdown
(SPEC §4.6). Tela descritiva: cada série usa o próprio histórico.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from montecarlo.dados import CDI, PAPEL, ultimo_valor_novo
from montecarlo.entrada import validar_inteiro
from montecarlo.erros import MotorErro

P = 252


@dataclass(frozen=True)
class Desempenho:
    """`metricas`: uma linha por série; `base100`: Series (base 100) por série, reduzida."""

    metricas: pd.DataFrame
    base100: dict[str, pd.Series]


def _reduzir(serie: pd.Series, max_pontos: int) -> pd.Series:
    """Mantém no máximo `max_pontos`, sempre com o primeiro e o último."""
    if len(serie) <= max_pontos:
        return serie
    idx = np.unique(np.linspace(0, len(serie) - 1, max_pontos).round().astype(int))
    return serie.iloc[idx]


def desempenho(
    precos: pd.DataFrame,
    inicio: str | None = None,
    fim: str | None = None,
    max_pontos: int = 600,
) -> Desempenho:
    """Métricas e base 100 de cada série no período (padrão: histórico inteiro de cada uma).

    Uma série que começa depois de `inicio` usa o próprio início e leva a marca
    `historico_parcial`. O Sharpe usa o CDI médio nas mesmas datas da série.

    Raises
    ------
    MotorErro
        `entrada_invalida` se o período não deixa pelo menos 2 preços em alguma série.
    """
    pontos = validar_inteiro(max_pontos, "max_pontos", 2)
    janela = precos.loc[str(inicio) if inicio else None : str(fim) if fim else None]
    cdi_ret = janela[CDI].pct_change()
    ultimo_novo = ultimo_valor_novo(precos)
    linhas = []
    base100: dict[str, pd.Series] = {}
    for serie in janela.columns:
        p = janela[serie].dropna()
        if len(p) < 2:
            raise MotorErro(
                f"A série {serie} tem menos de 2 preços no período pedido.",
                code="entrada_invalida",
                details={"serie": serie, "inicio": inicio, "fim": fim},
            )
        r = p.pct_change().dropna()
        acumulado = float(p.iloc[-1] / p.iloc[0] - 1)
        anualizado = float((1 + acumulado) ** (P / len(r)) - 1)
        vol = float(r.std(ddof=1) * np.sqrt(P))
        rf = float(cdi_ret.loc[r.index].mean() * P)
        sharpe = float((r.mean() * P - rf) / vol) if vol > 0 else float("nan")
        drawdown = float((p / p.cummax() - 1).min())
        linhas.append(
            {
                "serie": serie,
                "papel": PAPEL[serie],
                "inicio_efetivo": p.index[0],
                "fim": p.index[-1],
                "n_retornos": len(r),
                "retorno_acumulado": acumulado,
                "retorno_anualizado": anualizado,
                "volatilidade": vol,
                "sharpe": sharpe,
                "drawdown_maximo": drawdown,
                "ultimo_valor_novo": ultimo_novo[serie],
                "historico_parcial": bool(inicio is not None and p.index[0] > pd.Timestamp(inicio)),
            }
        )
        b = 100.0 * p / p.iloc[0]
        b.iloc[0] = 100.0  # apara o erro de ponto flutuante do primeiro ponto
        base100[serie] = _reduzir(b, pontos)
    metricas = pd.DataFrame(linhas).set_index("serie")
    return Desempenho(metricas=metricas, base100=base100)
