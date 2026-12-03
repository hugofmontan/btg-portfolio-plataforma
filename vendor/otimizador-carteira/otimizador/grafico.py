"""Gráfico final do otimizador com nuvem, fronteira e carteiras ótimas (SPEC §4.8)."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date, datetime
from pathlib import Path
import re

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.figure import Figure
from matplotlib.ticker import FuncFormatter

from otimizador.erros import OtimizadorErro
from otimizador.otimizacao import ResultadoOtimizacao

PERGUNTA_GRAFICO = "Qual a melhor combinação de classes de ativo para cada nível de risco?"

_COLUNAS_METRICAS = ("retorno", "volatilidade", "sharpe")
_ISO_DATA = re.compile(r"^\d{4}-\d{2}-\d{2}$")

# Deslocamentos (dx, dy, ha, va) pensados para evitar sobreposição no aglomerado
# de baixa volatilidade (IMA-B5, IRF-M, IHFA) e perto da linha do CDI.
_DESLOCAMENTOS_CLASSES: dict[str, tuple[int, int, str, str]] = {
    "IMA-B5": (-10, 14, "right", "bottom"),
    "IRF-M": (-10, -22, "right", "top"),
    "IHFA": (10, -20, "left", "top"),
    "IMA-B5+": (0, -18, "center", "top"),
    "S&P BRL": (8, 0, "left", "center"),
    "BTG ALPHA": (-8, -10, "right", "top"),
    "IBOV": (0, 8, "center", "bottom"),
}


def grafico_final(
    resultado: ResultadoOtimizacao,
    nuvem: pd.DataFrame,
    janela: tuple[object, object] | None = None,
) -> Figure:
    """Desenha o gráfico final integrando nuvem, fronteira, ótimas, classes e CDI.

    Parameters
    ----------
    resultado :
        Saída de `otimizar()`, com `fronteira` preenchida.
    nuvem :
        Tabela no formato combinado com o Motor de Monte Carlo (`retorno`, `volatilidade`,
        `sharpe` e uma coluna de peso por ativo de `resultado.ativos`, em decimal anual).
    janela :
        Par opcional `(data_inicial, data_final)`. Quando informado, adiciona uma segunda
        linha no título com a quantidade de classes e o período.

    Returns
    -------
    matplotlib.figure.Figure
        Figura pronta para exibição ou gravação em PNG.

    Raises
    ------
    OtimizadorErro
        `entrada_invalida` se `resultado`, `nuvem` ou `janela` estiverem fora do formato.
    """
    _validar_resultado(resultado)
    _validar_nuvem(nuvem, resultado.ativos)
    subtitulo = _montar_subtitulo(len(resultado.ativos), janela)

    fig, ax = plt.subplots(figsize=(10.5, 6.4))

    ax.scatter(
        nuvem["volatilidade"],
        nuvem["retorno"],
        s=10,
        color="#b9b8b2",
        alpha=0.35,
        edgecolors="none",
        zorder=1,
        label="Carteiras aleatórias (Monte Carlo)",
    )

    ax.axhline(resultado.rf, color="#7a7974", linestyle=":", linewidth=1.4, zorder=2)

    fronteira = resultado.fronteira
    ax.plot(
        fronteira["volatilidade"],
        fronteira["retorno"],
        color="#2a78d6",
        linewidth=2.0,
        zorder=3,
        label=f"Fronteira eficiente ({len(fronteira)} pontos)",
    )

    vols_classes = np.sqrt(np.diag(resultado.cov.to_numpy(dtype=float)))
    rets_classes = resultado.mu.to_numpy(dtype=float)
    ax.scatter(
        vols_classes,
        rets_classes,
        s=48,
        color="#52514e",
        edgecolors="white",
        linewidths=0.8,
        zorder=4,
    )
    for ativo, vol, ret in zip(resultado.ativos, vols_classes, rets_classes):
        nome = str(ativo)
        dx, dy, ha, va = _DESLOCAMENTOS_CLASSES.get(nome, (7, 5, "left", "bottom"))
        seta = (
            {"arrowstyle": "-", "color": "#8a8984", "lw": 0.7}
            if max(abs(dx), abs(dy)) >= 14
            else None
        )
        ax.annotate(
            nome,
            xy=(float(vol), float(ret)),
            xytext=(dx, dy),
            textcoords="offset points",
            ha=ha,
            va=va,
            fontsize=9,
            color="#353431",
            arrowprops=seta,
            zorder=6,
        )

    vm = resultado.variancia_minima
    ms = resultado.maximo_sharpe
    ax.scatter(
        [vm.volatilidade],
        [vm.retorno],
        s=140,
        color="#1baf7a",
        edgecolors="white",
        linewidths=1.5,
        zorder=5,
        label=f"Variância mínima (Sharpe {_br_num(vm.sharpe, 2)})",
    )
    ax.scatter(
        [ms.volatilidade],
        [ms.retorno],
        s=140,
        color="#eb6834",
        edgecolors="white",
        linewidths=1.5,
        zorder=5,
        label=f"Máximo Sharpe (Sharpe {_br_num(ms.sharpe, 2)})",
    )

    ax.margins(x=0.14, y=0.14)
    # Garante espaço à esquerda e abaixo da linha do CDI para os rótulos do aglomerado inicial.
    xmin, xmax = ax.get_xlim()
    ymin, ymax = ax.get_ylim()
    margem_cdi = max(0.015, 0.10 * (ymax - ymin))
    ax.set_xlim(min(xmin, 0.0), xmax)
    ax.set_ylim(min(ymin, resultado.rf - margem_cdi), ymax)

    ax.annotate(
        f"CDI {_br_num(resultado.rf * 100, 1)}% a.a.",
        xy=(0.985, float(resultado.rf)),
        xycoords=("axes fraction", "data"),
        xytext=(0, -4),
        textcoords="offset points",
        ha="right",
        va="top",
        fontsize=9,
        color="#52514e",
    )

    ax.xaxis.set_major_formatter(FuncFormatter(_fmt_pct_eixo))
    ax.yaxis.set_major_formatter(FuncFormatter(_fmt_pct_eixo))
    ax.set_xlabel("Volatilidade anual (%)")
    ax.set_ylabel("Retorno esperado anual (%)")

    titulo = f"{PERGUNTA_GRAFICO}\n{subtitulo}" if subtitulo else PERGUNTA_GRAFICO
    ax.set_title(titulo, fontsize=12, pad=12)

    ax.grid(True, linestyle="-", alpha=0.25, color="#d0cfc9")
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    legenda = ax.legend(frameon=False, loc="upper left", fontsize=9.5)
    # Na nuvem há milhares de pontos transparentes; na legenda, o marcador fica mais nítido.
    if legenda.legend_handles:
        legenda.legend_handles[0].set_alpha(0.9)
        if hasattr(legenda.legend_handles[0], "set_sizes"):
            legenda.legend_handles[0].set_sizes([42])

    fig.tight_layout()
    return fig


def _salvar_figura(fig: Figure, caminho: str | Path) -> Path:
    """Grava a figura em PNG (150 dpi), cria a pasta se preciso e fecha a figura."""
    destino = Path(caminho)
    destino.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(destino, dpi=150, bbox_inches="tight")
    plt.close(fig)
    return destino


def _validar_resultado(resultado: object) -> None:
    if (
        not isinstance(resultado, ResultadoOtimizacao)
        or not isinstance(resultado.fronteira, pd.DataFrame)
        or resultado.fronteira.empty
    ):
        raise OtimizadorErro(
            "resultado precisa ser uma saída válida de `otimizar()` com a fronteira preenchida.",
            code="entrada_invalida",
            details={"campo": "resultado"},
        )


def _validar_nuvem(nuvem: object, ativos: tuple) -> None:
    if not isinstance(nuvem, pd.DataFrame) or nuvem.empty:
        raise OtimizadorErro(
            "A nuvem precisa ser um DataFrame não vazio no formato combinado com o Motor de Monte Carlo.",
            code="entrada_invalida",
            details={"campo": "nuvem"},
        )
    esperadas = [*_COLUNAS_METRICAS, *ativos]
    faltando = [c for c in esperadas if c not in nuvem.columns]
    extras = [c for c in nuvem.columns if c not in esperadas]
    if faltando or extras:
        raise OtimizadorErro(
            "A nuvem está fora do formato esperado (`retorno`, `volatilidade`, `sharpe` e "
            f"pesos exatamente para {list(ativos)}). Faltando: {faltando}; extras: {extras}.",
            code="entrada_invalida",
            details={"campo": "nuvem", "faltando": faltando, "extras": extras},
        )
    try:
        valores = nuvem[esperadas].to_numpy(dtype=float)
    except (TypeError, ValueError):
        raise OtimizadorErro(
            "A nuvem tem valores que não são números.",
            code="entrada_invalida",
            details={"campo": "nuvem"},
        ) from None
    if not np.isfinite(valores).all():
        raise OtimizadorErro(
            "A nuvem tem valores ausentes (NaN) ou infinitos.",
            code="entrada_invalida",
            details={"campo": "nuvem"},
        )


def _montar_subtitulo(n_classes: int, janela: tuple[object, object] | None) -> str:
    if janela is None:
        return ""
    if isinstance(janela, (str, bytes)) or not isinstance(janela, Sequence) or len(janela) != 2:
        raise OtimizadorErro(
            "janela precisa ser um par (data_inicial, data_final).",
            code="entrada_invalida",
            details={"campo": "janela"},
        )
    inicio = _formatar_data(janela[0])
    fim = _formatar_data(janela[1])
    return f"{n_classes} classes · {inicio} a {fim}"


def _formatar_data(valor: object) -> str:
    if isinstance(valor, (pd.Timestamp, datetime, date)):
        return f"{valor:%d/%m/%Y}"
    texto = str(valor).strip()
    if _ISO_DATA.match(texto):
        return f"{pd.Timestamp(texto):%d/%m/%Y}"
    return texto


def _br_num(x: float, casas: int) -> str:
    return f"{x:.{casas}f}".replace(".", ",")


def _fmt_pct_eixo(x: float, _pos: int) -> str:
    pct = x * 100.0
    if abs(pct - round(pct)) < 1e-6:
        return f"{round(pct):.0f}%"
    return f"{pct:.1f}%".replace(".", ",")
