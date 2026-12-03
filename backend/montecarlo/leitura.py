"""Leitura curta da nuvem montada a partir dos números (SPEC §4.9).

É um modelo de texto com os valores reais da simulação. Não usa LLM nesta sprint; a
interpretação por LLM é tema da Sprint 5.
"""

from __future__ import annotations

import pandas as pd

from montecarlo.motor import COLUNAS_METRICAS
from montecarlo.regiao import melhor_sorteada


def pct(x: float, casas: int = 2) -> str:
    """Percentual com vírgula decimal: 0,1234 → '12,34%'."""
    return f"{x * 100:.{casas}f}%".replace(".", ",")


def num(x: float, casas: int = 3) -> str:
    """Número com vírgula decimal."""
    return f"{x:.{casas}f}".replace(".", ",")


def milhar(n: int) -> str:
    """Inteiro com ponto de milhar: 10000 → '10.000'."""
    return f"{n:,}".replace(",", ".")


def texto_estresse(resumo, amplitude: float, n: int, isolados: pd.DataFrame, fia: str | None = None) -> str:
    """Parágrafo de leitura do estresse de uma carteira informada (ADR 0007)."""
    b = resumo.base
    p = resumo.percentis
    pesos_base = resumo.media_pesos  # só para listar os ativos com peso
    com_peso = [str(a) for a, w in pesos_base.items() if w > 0]
    partes = [
        f"A carteira informada tem {pct(b['retorno'])} a.a. de retorno esperado com "
        f"{pct(b['volatilidade'])} de volatilidade (Sharpe {num(b['sharpe'])}), em {len(com_peso)} ativos.",
        f"Sacudindo os pesos com ±{pct(amplitude, 0)} de amplitude em {milhar(n)} sorteios, a volatilidade "
        f"vai de {pct(p.loc['p5', 'volatilidade'])} a {pct(p.loc['p95', 'volatilidade'])} e o retorno de "
        f"{pct(p.loc['p5', 'retorno'])} a {pct(p.loc['p95', 'retorno'])} (faixa de 5% a 95%).",
        f"{pct(resumo.frac_sharpe_maior, 1)} das variações têm Sharpe maior que a carteira informada e "
        f"{pct(resumo.frac_domina, 1)} têm ao mesmo tempo menos risco e mais retorno: "
        + ("há folga para melhorar a alocação sem trocar os ativos." if resumo.frac_domina > 0.05 else "a carteira está perto do melhor que esses pesos permitem."),
        f"O ruído truncou {pct(resumo.frac_pesos_zerados, 1)} dos pesos em zero e deslocou cada peso, em média, "
        f"{pct(resumo.desvio_medio_pesos, 1)} do valor informado.",
    ]
    if fia is not None and fia in isolados.index and fia in com_peso:
        partes.append(
            f"O {fia} (FIA) entra com peso na carteira; isolado, tem Sharpe {num(isolados.loc[fia, 'sharpe'])}."
        )
    partes.append(
        "A melhor variação sorteada é só a melhor entre as sorteadas: achar a carteira ótima exige resolver o "
        "problema de otimização (Otimizador e Sprint 4)."
    )
    return " ".join(partes)


def texto_leitura(
    nuvem: pd.DataFrame,
    borda: pd.DataFrame,
    isolados: pd.DataFrame,
    rf: float,
    sharpe_otimo: float | None = None,
    fia: str | None = None,
) -> str:
    """Parágrafo de leitura da nuvem para a tela e para a evidência."""
    m = melhor_sorteada(nuvem)
    pesos = m.drop(list(COLUNAS_METRICAS)).sort_values(ascending=False)
    top = ", ".join(f"{a} {pct(w, 0)}" for a, w in pesos.head(3).items())
    melhor_iso = str(isolados["sharpe"].idxmax())
    sharpe_iso = float(isolados.loc[melhor_iso, "sharpe"])
    # Revisão 26/11/2026: com um ativo de Sharpe isolado alto (IDA DI, 1,08), o sorteio uniforme,
    # que espalha peso em todos os ativos, pode ficar abaixo dele; a frase diz qual dos dois ocorreu.
    if float(nuvem["sharpe"].max()) > sharpe_iso:
        comparacao_iso = "combinar ativos levou a nuvem além dele."
    else:
        comparacao_iso = (
            "a nuvem não chega a ele: o sorteio uniforme espalha peso em todos os ativos, e só a "
            "otimização concentra onde o Sharpe está."
        )
    partes = [
        f"As {milhar(len(nuvem))} carteiras vão de {pct(nuvem['volatilidade'].min())} a "
        f"{pct(nuvem['volatilidade'].max())} de volatilidade e de {pct(nuvem['retorno'].min())} a "
        f"{pct(nuvem['retorno'].max())} de retorno esperado, com os mesmos ativos: só os pesos mudam.",
        "A borda superior esquerda é onde a fronteira eficiente vai se formar; abaixo dela, toda "
        "carteira tem outra com mais retorno para o mesmo risco.",
        f"A melhor sorteada tem Sharpe {num(m['sharpe'])} ({pct(m['retorno'])} a.a. com "
        f"{pct(m['volatilidade'])} de volatilidade), concentrada em {top}.",
        f"O melhor ativo isolado pelo Sharpe é {melhor_iso} ({num(sharpe_iso)}); {comparacao_iso}",
    ]
    if fia is not None and fia in isolados.index:
        acima = float((nuvem["sharpe"] > isolados.loc[fia, "sharpe"]).mean())
        domina = float(
            (
                (nuvem["volatilidade"] < isolados.loc[fia, "volatilidade"])
                & (nuvem["retorno"] > isolados.loc[fia, "retorno"])
            ).mean()
        )
        partes.append(
            f"O {fia} (FIA) tem Sharpe {num(isolados.loc[fia, 'sharpe'])}: {pct(acima, 1)} das carteiras "
            f"sorteadas superam esse Sharpe, e {pct(domina, 1)} têm ao mesmo tempo menos risco e mais retorno."
        )
    if sharpe_otimo is not None:
        partes.append(
            f"A carteira ótima (otimização formal) tem Sharpe {num(sharpe_otimo)}: nenhuma das "
            f"{milhar(len(nuvem))} sorteadas chega lá. Sortear encontra boas carteiras; achar a melhor "
            "exige resolver o problema de otimização."
        )
    return " ".join(partes)
