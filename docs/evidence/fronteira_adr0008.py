"""Números soltos da ADR 0008 que não estão em `resultados_oficiais.md`.

Sobre a janela completa (30/01/2015 a 10/11/2026, 2.922 retornos, 8 séries simuláveis):
a diferença entre a fronteira sem piso e o `otimizar()` do Otimizador do grupo, quanto a
nuvem sem piso desce abaixo da variância mínima com piso, quantas vezes o SLSQP roda por
fronteira e o tempo de três medições (o tempo depende da máquina; a contagem não).

Uso (na pasta `backend`, com o venv):
    PYTHONIOENCODING=utf-8 .venv/Scripts/python ../docs/evidence/fronteira_adr0008.py
"""

from __future__ import annotations

import time

import numpy as np
import pandas as pd
from otimizador.otimizacao import otimizar

import montecarlo.fronteira as modulo
from montecarlo.estresse import estressar_carteira
from montecarlo.fronteira import fronteira_markowitz
from montecarlo.mercado import preparar_mercado
from montecarlo.perfis import pisos_por_ativo


def pct(x: float, casas: int = 2) -> str:
    return f"{x * 100:.{casas}f}%".replace(".", ",")


def num(x: float, casas: int = 4) -> str:
    return f"{x:.{casas}f}".replace(".", ",")


def main() -> None:
    e = preparar_mercado()
    mu, cov, rf = e.mu, e.cov, e.rf
    w0 = pd.Series(1 / len(mu), index=mu.index)
    pisos = pisos_por_ativo(w0.to_numpy(), 0.10)
    sem = fronteira_markowitz(mu, cov, rf)
    com = fronteira_markowitz(mu, cov, rf, pisos=pisos)

    # Conferência com o Otimizador (sem piso): mesmo problema, dois códigos.
    r = otimizar(mu, cov, rf)
    f = sem.pontos
    ret_interp = np.interp(r.fronteira["volatilidade"], f["volatilidade"], f["retorno"])
    dif = float(np.abs(ret_interp - r.fronteira["retorno"].to_numpy()).max())
    print(
        f"- Sem piso × `otimizar()`: Sharpe máximo {num(sem.maximo_sharpe['sharpe'])} × {num(r.maximo_sharpe.sharpe)}; "
        f"variância mínima {pct(sem.variancia_minima['volatilidade'], 3)} × {pct(r.variancia_minima.volatilidade, 3)}; "
        f"maior diferença de retorno entre as curvas {dif:.1e} (tolerância do teste: 5e-4)."
    )

    # A nuvem sem piso desce abaixo da variância mínima com piso.
    vm = float(com.variancia_minima["volatilidade"])
    for a in (0.05, 0.10, 0.20):
        minimo = float(estressar_carteira(w0, mu, cov, rf, amplitude=a)["volatilidade"].min())
        print(f"- Nuvem sem piso, ±{a * 100:.0f} p.p.: volatilidade mínima {pct(minimo)} (variância mínima com piso: {pct(vm)}).")

    # Quantas vezes o SLSQP roda por fronteira.
    chamadas = []
    original = modulo.minimize
    modulo.minimize = lambda *args, **kw: chamadas.append(1) or original(*args, **kw)
    try:
        fronteira_markowitz(mu, cov, rf, pisos=pisos)
    finally:
        modulo.minimize = original
    print(f"- Chamadas do SLSQP por fronteira: {len(chamadas)} (variância mínima, máximo Sharpe e 49 alvos; o 50º ponto é analítico).")

    # Tempo: três medições, com e sem piso (depende da máquina).
    for nome, p in (("com piso de 10%", pisos), ("sem piso", None)):
        tempos = []
        for _ in range(3):
            t = time.perf_counter()
            fronteira_markowitz(mu, cov, rf, pisos=p)
            tempos.append((time.perf_counter() - t) * 1000)
        print(f"- Tempo {nome}: {min(tempos):.0f}–{max(tempos):.0f} ms em três medições.")


if __name__ == "__main__":
    main()
