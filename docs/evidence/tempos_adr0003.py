"""Tempos da ADR 0003: a diagonal de W·Σ·Wᵀ por `einsum`, por laço em Python e por `np.diag`.

Mesma matriz de pesos W (10.000 × 8, Dirichlet α = 1, semente 42) e a Σ das 8 séries
simuláveis da base na janela completa. Mede também o tempo do motor inteiro
(`simular_carteiras` e `estressar_carteira`, que usam o mesmo `metricas_carteiras`) e a
memória de pico da opção `np.diag(W @ Σ @ W.T)`, que monta a matriz n × n inteira.

Uso (na pasta `backend`, com o venv):
    PYTHONIOENCODING=utf-8 .venv/Scripts/python ../docs/evidence/tempos_adr0003.py

Os tempos dependem da máquina; os da ADR são os desta saída na máquina de desenvolvimento.
"""

from __future__ import annotations

import timeit
import tracemalloc

import numpy as np
import pandas as pd

from montecarlo.estresse import estressar_carteira
from montecarlo.mercado import preparar_mercado
from montecarlo.motor import simular_carteiras
from montecarlo.perfis import pisos_por_ativo
from montecarlo.regiao import borda_eficiente

N = 10_000


def ms(segundos: float, casas: int = 1) -> str:
    return f"{segundos * 1000:.{casas}f} ms".replace(".", ",")


def mediana_ms(fn, repeticoes: int, numero: int = 1) -> float:
    """Mediana de `repeticoes` medições (cada uma com `numero` chamadas), em segundos por chamada."""
    tempos = timeit.repeat(fn, repeat=repeticoes, number=numero)
    return float(np.median(tempos)) / numero


def sintetico(k: int, semente: int = 1):
    """Σ sintética k × k, como em `tests/test_motor.py::_sintetico`."""
    rng = np.random.default_rng(semente)
    A = rng.normal(size=(k, k))
    cov = A @ A.T / k * 0.01
    nomes = [f"A{i}" for i in range(k)]
    mu = pd.Series(rng.normal(0.10, 0.05, k), index=nomes)
    return mu, pd.DataFrame(cov, index=nomes, columns=nomes), 0.05


def main() -> None:
    e = preparar_mercado()
    S = e.cov.to_numpy(dtype=float)
    k = len(e.mu)
    W = np.random.default_rng(42).dirichlet(np.ones(k), size=N)

    einsum = lambda: np.einsum("ij,jk,ik->i", W, S, W)  # noqa: E731
    laco = lambda: np.array([w @ S @ w for w in W])  # noqa: E731
    diag = lambda: np.diag(W @ S @ W.T)  # noqa: E731

    # Exatidão: as três contas dão a mesma variância.
    v_e, v_l, v_d = einsum(), laco(), diag()
    dif = max(float(np.abs(v_e - v_l).max()), float(np.abs(v_e - v_d).max()))

    t_einsum = mediana_ms(einsum, repeticoes=7, numero=20)
    t_laco = mediana_ms(laco, repeticoes=5)
    tracemalloc.start()
    diag()
    _, pico = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    t_diag = mediana_ms(diag, repeticoes=3)

    print(f"Σ das {k} séries simuláveis, W = {N:,} × {k} (Dirichlet α = 1, semente 42).".replace("10,000", "10.000"))
    print(f"Maior diferença entre as três variâncias: {dif:.1e}.\n")
    print("| Variância de cada carteira | Tempo (mediana) | Memória além de W e Σ |")
    print("|---|---:|---:|")
    print(f"| A: `einsum(\"ij,jk,ik->i\", W, Σ, W)` (só a diagonal) | {ms(t_einsum, 2)} | n floats (80 kB) |")
    print(f"| B: laço em Python, `w @ Σ @ w` por carteira | {ms(t_laco)} | n floats (80 kB) |")
    print(f"| C: `np.diag(W @ Σ @ W.T)` (matriz n × n inteira) | {ms(t_diag)} | {pico / 1e6:.0f} MB (pico medido; n² floats = {N * N * 8 / 1e6:.0f} MB) |")

    # Motor inteiro: sorteio + métricas, nos dois caminhos (referência e tela).
    w0 = pd.Series(1 / k, index=e.mu.index)
    pisos = pisos_por_ativo(w0.to_numpy(), 0.10)
    casos = {
        f"`simular_carteiras`, {k} séries × 10.000 (exploração de referência)": lambda: simular_carteiras(e.mu, e.cov, e.rf, n=N),
        f"`simular_carteiras`, {k} séries × 100.000": lambda: simular_carteiras(e.mu, e.cov, e.rf, n=100_000),
        f"`estressar_carteira` com piso de 10%, {k} séries × 10.000 (o caminho da tela)": lambda: estressar_carteira(
            w0, e.mu, e.cov, e.rf, n=N, amplitude=0.05, pisos=pisos
        ),
    }
    mu20, cov20, rf20 = sintetico(20)
    casos["`simular_carteiras`, 20 ativos (Σ sintética do teste) × 10.000"] = lambda: simular_carteiras(mu20, cov20, rf20, n=N)
    print("\n| Motor inteiro (sorteio + métricas) | Tempo (mediana) |")
    print("|---|---:|")
    for nome, fn in casos.items():
        print(f"| {nome} | {ms(mediana_ms(fn, repeticoes=5))} |")

    # A borda da nuvem (ADR 0004) sobre a nuvem de referência, 40 faixas.
    nuvem = simular_carteiras(e.mu, e.cov, e.rf, n=N)
    print(f"\n`borda_eficiente` (40 faixas) sobre a nuvem de 10.000: {ms(mediana_ms(lambda: borda_eficiente(nuvem), repeticoes=7, numero=10))}.")


if __name__ == "__main__":
    main()
