"""Figura da nuvem para a evidência versionada (SPEC §4.9, linha de comando).

A tela usa ECharts; esta figura em Matplotlib existe para o avaliador ver o gráfico sem
subir o frontend, e para o teste de evidência.
"""

from __future__ import annotations

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.colors import LinearSegmentedColormap  # noqa: E402
from matplotlib.figure import Figure  # noqa: E402
from matplotlib.ticker import FuncFormatter  # noqa: E402

from montecarlo.regiao import melhor_sorteada, segmentos_da_borda  # noqa: E402

# Escala do Sharpe na identidade do BTG: do azul claro (baixo) ao azul-marinho (alto).
AZUIS_BTG = LinearSegmentedColormap.from_list(
    "btg", ["#A9C7E8", "#6BAAFF", "#2B74DF", "#10408D", "#001E61"]
)
ALERTA = "#C0392B"
BASE = "#05132A"


def _pct(x: float, _pos=None) -> str:
    return f"{x * 100:.1f}%".replace(".", ",")


def figura_nuvem(
    nuvem: pd.DataFrame,
    borda: pd.DataFrame,
    isolados: pd.DataFrame,
    rf: float,
    titulo: str,
    fia: str | None = None,
    carteira_base: pd.Series | None = None,
    fronteira=None,
) -> Figure:
    """Dispersão volatilidade × retorno com cor pelo Sharpe, borda, melhor sorteada e ativos.

    Parameters
    ----------
    nuvem, borda, isolados :
        Saídas de `simular_carteiras`, `borda_eficiente` e `ativos_isolados`.
    rf :
        Taxa livre de risco anual, desenhada como linha tracejada.
    titulo :
        Título com a pergunta de negócio.
    fia :
        Nome do fundo de ações (BTG ALPHA), desenhado em losango e rotulado "(FIA)".
    carteira_base :
        Série com `retorno`, `volatilidade` e `sharpe` da carteira informada (ADR 0007),
        desenhada como anel preto no centro da nuvem.
    """
    fig, ax = plt.subplots(figsize=(11, 7), dpi=120)
    sc = ax.scatter(
        nuvem["volatilidade"], nuvem["retorno"], c=nuvem["sharpe"], cmap=AZUIS_BTG,
        s=6, alpha=0.6, linewidths=0,
    )
    fig.colorbar(sc, ax=ax, label="Índice de Sharpe (sobre o CDI)")
    # A borda é desenhada por segmentos: não atravessa faixas de volatilidade sem carteiras.
    # Com a fronteira de Markowitz presente (ADR 0008), a borda vira tracejado fino.
    cor_borda, lw_borda, ls_borda = (("#8C9BAB", 1.0, "--") if fronteira is not None else (ALERTA, 1.6, "-"))
    for i, seg in enumerate(segmentos_da_borda(borda)):
        ax.plot(
            seg["volatilidade"], seg["retorno"], color=cor_borda, lw=lw_borda, ls=ls_borda,
            marker="o" if len(seg) == 1 else None, ms=3,
            label=("Borda da nuvem" if fronteira is not None else "Borda eficiente da nuvem (aproximada)") if i == 0 else None,
        )
    if fronteira is not None:
        f = fronteira.pontos
        piso = float(fronteira.pisos.max())
        rotulo_piso = "sem piso por ativo" if piso <= 0 else f"mín. {piso * 100:.0f}% por ativo selecionado"
        ax.plot(f["volatilidade"], f["retorno"], color=ALERTA, lw=2.0, label=f"Fronteira eficiente (Markowitz, {rotulo_piso})")
        ms = fronteira.maximo_sharpe
        vm = fronteira.variancia_minima
        ax.scatter([ms["volatilidade"]], [ms["retorno"]], marker="*", s=320, color=ALERTA, edgecolor="white", zorder=8,
                   label=f"Máximo Sharpe ({ms['sharpe']:.3f})".replace(".", ","))
        ax.scatter([vm["volatilidade"]], [vm["retorno"]], marker="^", s=110, color=BASE, edgecolor="white", zorder=8,
                   label="Variância mínima")
    m = melhor_sorteada(nuvem)
    rotulo = f"Melhor variação sorteada (Sharpe {m['sharpe']:.3f}), não a ótima".replace(".", ",")
    ax.scatter(
        [m["volatilidade"]], [m["retorno"]], marker="D", s=90, color=ALERTA,
        edgecolor="white", zorder=5, label=rotulo,
    )
    for ativo, linha in isolados.iterrows():
        destaque = ativo == fia
        ax.scatter(
            [linha["volatilidade"]], [linha["retorno"]], marker="D" if destaque else "o",
            s=70 if destaque else 36, color=BASE, edgecolor="white", zorder=6,
        )
        ax.annotate(
            f"{ativo}{' (FIA)' if destaque else ''}", (linha["volatilidade"], linha["retorno"]),
            textcoords="offset points", xytext=(6, 4), fontsize=8, color=BASE,
        )
    if carteira_base is not None:
        ax.scatter(
            [carteira_base["volatilidade"]], [carteira_base["retorno"]], marker="o", s=180,
            facecolors="none", edgecolors=BASE, linewidths=2.2, zorder=7,
            label=f"Carteira informada (Sharpe {carteira_base['sharpe']:.3f})".replace(".", ","),
        )
    ax.axhline(rf, color="#8C9BAB", ls="--", lw=1, label=f"CDI médio {_pct(rf)} a.a.")
    ax.set_xlabel("Volatilidade anual")
    ax.set_ylabel("Retorno esperado anual")
    ax.xaxis.set_major_formatter(FuncFormatter(_pct))
    ax.yaxis.set_major_formatter(FuncFormatter(_pct))
    ax.set_title(titulo, loc="left", fontsize=12, color=BASE)
    ax.grid(alpha=0.25)
    ax.legend(loc="upper left", fontsize=8)
    fig.tight_layout()
    return fig
