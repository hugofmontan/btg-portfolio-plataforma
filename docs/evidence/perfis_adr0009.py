"""Números soltos da ADR 0009 que não estão em `resultados_oficiais.md`.

Sobre a janela completa (30/01/2015 a 10/11/2026, 2.922 retornos): a volatilidade de cada
carteira-modelo com o Retorno absoluto em liquidez (Opção A, a decisão) e redistribuído na
proporção das outras classes (Opção B); o IHFA e o BTG ALPHA na mesma janela (10 séries,
calculadas aqui porque o pacote recusa o IHFA na simulação); e cada perfil contra a
fronteira com piso, como `POST /monte-carlo` calcula (universo = ativos com peso; piso =
mín(10%, peso)).

Uso (na pasta `backend`, com o venv):
    PYTHONIOENCODING=utf-8 .venv/Scripts/python ../docs/evidence/perfis_adr0009.py
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from risk_return import analyze

from montecarlo.dados import FIA, carregar_precos, janela_completa
from montecarlo.fronteira import comparar_com_fronteira, fronteira_markowitz
from montecarlo.mercado import preparar_mercado
from montecarlo.perfis import PERFIS, carteira_do_perfil, pisos_por_ativo


def pct(x: float, casas: int = 2) -> str:
    return f"{x * 100:.{casas}f}%".replace(".", ",")


def num(x: float, casas: int = 4) -> str:
    return f"{x:.{casas}f}".replace(".", ",")


def pp(x: float, casas: int = 2) -> str:
    return f"{x * 100:+.{casas}f}".replace(".", ",") + " p.p."


def carteira_opcao_b(p) -> pd.Series:
    """Retorno absoluto redistribuído na proporção das outras classes do perfil."""
    w = {"CDI": p.liquidez + p.credito_pos, "IMA-B5": p.inflacao_curta, "IMA-B5+": p.inflacao_longa,
         "IMA-B": p.credito_ipca, "S&P BRL": p.rv_global, "IBOV": p.rv_brasil / 2, "BTG ALPHA": p.rv_brasil / 2, "BRL": 0.0}
    s = pd.Series(w)
    return s / s.sum()


def main() -> None:
    e = preparar_mercado()
    S = e.cov.to_numpy()

    print("| Perfil | σ Opção A (Retorno absoluto → CDI) | σ Opção B (proporcional) | σ esperada (BTG) |")
    print("|---|---:|---:|---:|")
    for pid, p in PERFIS.items():
        a = carteira_do_perfil(pid).reindex(e.mu.index).fillna(0.0).to_numpy()
        b = carteira_opcao_b(p).reindex(e.mu.index).to_numpy()
        print(f"| {pid} | {pct(np.sqrt(a @ S @ a))} | {pct(np.sqrt(b @ S @ b))} | {pct(p.vol_esperada, 1)} |")

    precos = carregar_precos()
    inicio, fim = janela_completa(precos)
    p10 = precos.loc[inicio:fim]
    an = analyze((p10 / p10.shift(1) - 1).iloc[1:])
    sd = pd.Series(np.sqrt(np.diag(an.covariance.to_numpy())), index=an.covariance.index)
    beta = float(an.covariance.loc[FIA, "IBOV"] / an.covariance.loc["IBOV", "IBOV"])
    corr = float(an.covariance.loc[FIA, "IBOV"] / (sd[FIA] * sd["IBOV"]))
    print()
    print(f"- IHFA na janela: μ {pct(an.expected_returns['IHFA'])}, σ {pct(sd['IHFA'])}.")
    print(f"- {FIA} na janela: μ {pct(an.expected_returns[FIA])}, σ {pct(sd[FIA])}, correlação {num(corr, 2)} com o IBOV, beta {num(beta, 1)}.")

    print()
    print("| Perfil | Ativos com peso | Sharpe máximo da fronteira com piso | Ganho no mesmo risco | Redução de vol. no mesmo retorno |")
    print("|---|---:|---:|---:|---:|")
    for pid in PERFIS:
        w = carteira_do_perfil(pid)
        ativos = [s for s in w.index if w[s] > 0]
        ep = preparar_mercado(ativos)
        wv = w[ativos].reindex(ep.mu.index).to_numpy()
        f = fronteira_markowitz(ep.mu, ep.cov, ep.rf, pisos=pisos_por_ativo(wv, 0.10))
        ret, vol = float(wv @ ep.mu.to_numpy()), float(np.sqrt(wv @ ep.cov.to_numpy() @ wv))
        c = comparar_com_fronteira(ret, vol, f)
        print(f"| {pid} | {len(ativos)} | {num(f.maximo_sharpe['sharpe'])} | {pp(c.ganho_retorno_mesmo_risco)} | {pp(-c.reducao_vol_mesmo_retorno)} |")


if __name__ == "__main__":
    main()
