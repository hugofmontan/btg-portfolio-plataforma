"""Tabela "Impacto numérico" da ADR 0001: a mesma nuvem sobre cada recorte da base.

Para cada universo, os retornos saem direto dos preços da base (`carregar_precos()`) na
mesma janela completa (30/01/2015 a 10/11/2026, 2.922 retornos), passam pelo `analyze()`
da Sprint 2 e pela mesma nuvem de referência (Dirichlet α = 1, semente 42, n = 10.000). O
r_f é sempre o CDI médio da janela, esteja o CDI no universo ou não. O pacote recusa o IHFA
e o IRF-M na simulação (`ativo_nao_simulavel`), por isso os retornos são calculados aqui e
não por `retornos_periodo()`.

Uso (na pasta `backend`, com o venv):
    PYTHONIOENCODING=utf-8 .venv/Scripts/python ../docs/evidence/universos_adr0001.py

Imprime as linhas da tabela e os números soltos citados na ADR, em Markdown.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from risk_return import analyze

from montecarlo.dados import FIA, SERIES, SIMULAVEIS, carregar_precos, janela_completa
from montecarlo.motor import simular_carteiras
from montecarlo.regiao import melhor_sorteada

P = 252
UNIVERSOS = {
    "A: 8 séries simuláveis (decisão)": list(SIMULAVEIS),
    "A′: 9 séries (as 8 e o IRF-M)": [s for s in SERIES if s != "IHFA"],
    "B: 7 classes do Otimizador (com IHFA e IRF-M; sem CDI, IMA-B e BRL)": [
        "IRF-M", "IMA-B5", "IMA-B5+", "IHFA", "IBOV", "S&P BRL", "BTG ALPHA"
    ],
    "C: 10 séries da base": list(SERIES),
    "D: 7 séries (as 8 sem o FIA)": [s for s in SIMULAVEIS if s != FIA],
}


def pct(x: float, casas: int = 2) -> str:
    return f"{x * 100:.{casas}f}%".replace(".", ",")


def num(x: float, casas: int = 4) -> str:
    return f"{x:.{casas}f}".replace(".", ",")


def milhar(n: int) -> str:
    return f"{n:,}".replace(",", ".")


def retornos(precos: pd.DataFrame, inicio, fim, colunas: list[str]) -> pd.DataFrame:
    """Pₜ ÷ Pₜ₋₁ − 1 na janela, como `retornos_periodo()`, sem a recusa do IHFA e do IRF-M."""
    p = precos.loc[inicio:fim, colunas]
    assert not p.isna().any().any(), f"preço faltando na janela para {colunas}"
    return (p / p.shift(1) - 1).iloc[1:]


def mercado(precos, inicio, fim, colunas):
    r = retornos(precos, inicio, fim, colunas)
    an = analyze(r)
    rf = float(retornos(precos, inicio, fim, ["CDI"])["CDI"].mean() * P)
    return an.expected_returns, an.covariance, rf, len(r)


def pesos_principais(m: pd.Series, ativos: list[str], minimo: float = 0.05) -> str:
    w = m[ativos].sort_values(ascending=False)
    return ", ".join(f"{a} {p * 100:.0f}%" for a, p in w.items() if p >= minimo)


def linha(nome: str, mu, cov, rf) -> tuple[str, pd.DataFrame]:
    nuvem = simular_carteiras(mu, cov, rf)
    m = melhor_sorteada(nuvem)
    return (
        f"| {nome} | {num(nuvem['sharpe'].max())} | {pct(nuvem['volatilidade'].min(), 3)} "
        f"| {pct(nuvem['volatilidade'].mean())} | {pesos_principais(m, list(mu.index))} |",
        nuvem,
    )


def main() -> None:
    precos = carregar_precos()
    inicio, fim = janela_completa(precos)
    print(f"Janela completa: {inicio.date()} a {fim.date()} (derivada por `janela_completa()`).\n")
    print("| Universo | Sharpe máximo da nuvem | Vol. mínima | Vol. média | Melhor sorteada |")
    print("|---|---:|---:|---:|---|")
    nuvens = {}
    mercados = {}
    for nome, colunas in UNIVERSOS.items():
        mu, cov, rf, n = mercado(precos, inicio, fim, colunas)
        assert n == 2922, (nome, n)
        texto, nuvem = linha(nome, mu, cov, rf)
        print(texto)
        nuvens[nome] = nuvem
        mercados[nome] = (mu, cov, rf)

    # Só a janela: as 8 séries com a data digitada do Otimizador (30/10/2026).
    mu8, cov8, rf8, n8 = mercados[next(iter(UNIVERSOS))] + (2922,)
    mu_o, cov_o, rf_o, n_o = mercado(precos, inicio, "2026-10-30", list(SIMULAVEIS))
    nuvem_o = simular_carteiras(mu_o, cov_o, rf_o)
    print()
    print(
        f"- Só a janela (8 séries): até 30/10/2026 são {milhar(n_o)} retornos e o Sharpe máximo da "
        f"nuvem é {num(nuvem_o['sharpe'].max())}; até {fim.strftime('%d/%m/%Y')} são {milhar(n8)} "
        f"retornos e {num(nuvens[next(iter(UNIVERSOS))]['sharpe'].max())}. "
        f"r_f: {pct(rf_o)} e {pct(rf8)}."
    )

    # Números soltos da ADR, todos no universo C (10 séries, para ter o IHFA e o IRF-M).
    mu10, cov10, rf10 = mercados["C: 10 séries da base"]
    sd = np.sqrt(np.diag(cov10.to_numpy()))
    corr = pd.DataFrame(cov10.to_numpy() / np.outer(sd, sd), index=cov10.index, columns=cov10.columns)
    sharpe_iso = (mu10 - rf10) / pd.Series(sd, index=mu10.index)
    beta_fia = float(cov10.loc[FIA, "IBOV"] / cov10.loc["IBOV", "IBOV"])
    print(f"- Sharpe isolado: IRF-M {num(sharpe_iso['IRF-M'], 2)}; IHFA {num(sharpe_iso['IHFA'], 2)}; "
          f"{FIA} {num(sharpe_iso[FIA], 3)} (μ {pct(mu10[FIA])}, σ {pct(sd[list(mu10.index).index(FIA)])}); "
          f"CDI σ {pct(sd[0])}.")
    print(f"- Correlações: IHFA × IBOV {num(corr.loc['IHFA', 'IBOV'], 2)}; {FIA} × IBOV "
          f"{num(corr.loc[FIA, 'IBOV'], 2)} (beta {num(beta_fia, 1)}); IMA-B × IMA-B5+ "
          f"{num(corr.loc['IMA-B', 'IMA-B5+'], 3)}.")

    # O FIA dentro da nuvem da decisão (universo A).
    nuvem_a = nuvens[next(iter(UNIVERSOS))]
    mu_a, cov_a, rf_a = mercados[next(iter(UNIVERSOS))]
    vol_fia = float(np.sqrt(cov_a.loc[FIA, FIA]))
    ret_fia = float(mu_a[FIA])
    sharpe_fia = (ret_fia - rf_a) / vol_fia
    acima = float((nuvem_a["sharpe"] > sharpe_fia).mean())
    dominam = float(((nuvem_a["volatilidade"] < vol_fia) & (nuvem_a["retorno"] > ret_fia)).mean())
    print(f"- Peso médio sorteado no {FIA} (universo A): {pct(nuvem_a[FIA].mean(), 1)} "
          f"(média da Dirichlet com 8 ativos, 1/8); no IHFA (universo C): "
          f"{pct(nuvens['C: 10 séries da base']['IHFA'].mean(), 1)} (1/10).")
    print(f"- Carteiras do universo A com Sharpe maior que o {FIA}: {pct(acima, 1)}; com menos "
          f"risco e mais retorno que ele: {pct(dominam, 1)}.")


if __name__ == "__main__":
    main()
