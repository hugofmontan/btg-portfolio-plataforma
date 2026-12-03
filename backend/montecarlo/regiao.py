"""Descrição da nuvem: borda eficiente aproximada, melhor sorteada, limiar de destaque e
ativos isolados (SPEC §4.5, ADR 0004).

A borda é descrição da nuvem (o que o sorteio alcançou), não a fronteira: a fronteira de
Markowitz é calculada por `montecarlo/fronteira.py::fronteira_markowitz` (ADR 0008) e
desenhada por cima da nuvem; a borda fica como tracejado fino de comparação.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from montecarlo.entrada import validar_inteiro, validar_mu_cov_rf, validar_positivo
from montecarlo.motor import COLUNAS_METRICAS, metricas_carteiras


def borda_eficiente(nuvem: pd.DataFrame, faixas: int = 40) -> pd.DataFrame:
    """Maior retorno de cada faixa de volatilidade, mantendo só o trecho em que o retorno cresce.

    Divide a volatilidade da nuvem em `faixas` intervalos de mesma largura, pega a carteira
    de maior retorno em cada um e descarta os pontos em que o retorno cai em relação ao
    anterior (a parte de baixo da "bala" não interessa ao gestor).

    Returns
    -------
    pd.DataFrame
        Colunas `volatilidade`, `retorno`, `indice` (posição da carteira em `nuvem`) e
        `faixa` (número da faixa de volatilidade, 0 a faixas − 1), em ordem crescente de
        volatilidade. Um salto maior que 1 em `faixa` entre pontos vizinhos significa faixas
        vazias no meio: a linha da borda deve ser interrompida ali, não atravessar o vazio.
    """
    f = validar_inteiro(faixas, "faixas", 2, 1000)
    vol = nuvem["volatilidade"].to_numpy(dtype=float)
    ret = nuvem["retorno"].to_numpy(dtype=float)
    limites = np.linspace(vol.min(), vol.max(), f + 1)
    faixa = np.clip(np.searchsorted(limites, vol, side="right") - 1, 0, f - 1)
    candidatos: list[int] = []
    for i in range(f):
        idx = np.flatnonzero(faixa == i)
        if idx.size:
            candidatos.append(int(idx[np.argmax(ret[idx])]))
    pontos: list[int] = []
    maior = -np.inf
    for idx in candidatos:
        if ret[idx] > maior:
            pontos.append(idx)
            maior = ret[idx]
    return pd.DataFrame(
        {
            "volatilidade": vol[pontos],
            "retorno": ret[pontos],
            "indice": np.array(pontos, dtype=int),
            "faixa": faixa[pontos].astype(int),
        }
    )


def segmentos_da_borda(borda: pd.DataFrame, salto_maximo: int = 2) -> list[pd.DataFrame]:
    """Quebra a borda onde há mais de `salto_maximo − 1` faixas vazias entre pontos vizinhos.

    Com o ruído truncado (ADR 0007), algumas variações podem cair longe da nuvem (por
    exemplo, 100% CDI); ligá-las ao resto por uma reta desenharia uma "borda" sobre uma
    região sem carteiras.
    """
    if borda.empty:
        return []
    faixas = borda["faixa"].to_numpy()
    cortes = np.flatnonzero(np.diff(faixas) > salto_maximo) + 1
    return [seg for seg in np.split(np.arange(len(borda)), cortes) for seg in [borda.iloc[seg]]]


def melhor_sorteada(nuvem: pd.DataFrame) -> pd.Series:
    """A carteira de maior Sharpe da nuvem: a melhor entre as sorteadas, não a ótima."""
    return nuvem.loc[nuvem["sharpe"].idxmax()]


def limiar_destaque(nuvem: pd.DataFrame, fracao: float = 0.05) -> float:
    """Sharpe a partir do qual uma carteira entra na fração dos melhores (padrão 5%)."""
    fr = validar_positivo(fracao, "fracao")
    return float(np.nanquantile(nuvem["sharpe"].to_numpy(dtype=float), 1 - min(fr, 1.0)))


def ativos_isolados(mu: pd.Series, cov: pd.DataFrame, rf: float) -> pd.DataFrame:
    """Retorno, volatilidade e Sharpe de cada ativo sozinho (carteira 100% nele)."""
    validar_mu_cov_rf(mu, cov, rf)
    W = np.eye(len(mu))
    r, v, s = metricas_carteiras(W, mu.to_numpy(dtype=float), cov.to_numpy(dtype=float), float(rf))
    return pd.DataFrame(
        dict(zip(COLUNAS_METRICAS, (r, v, s))), index=[str(a) for a in mu.index]
    )
