"""Carteiras sugeridas por perfil: uma carteira por perfil P1–P5 cuja nuvem de estresse fica no regime
de volatilidade do perfil (pedido de 03/12/2026; ver ADR 0009, "Revisão 03/12/2026").

As carteiras-modelo do BTG (`carteira_do_perfil`) não servem para isso: na base de 12 séries a volatilidade
delas fica 0,6–1,2 p.p. acima da esperada (P2 cai no regime do P3) e, mesmo ajustadas à volatilidade
esperada, a nuvem de ±5 p.p. sai do regime (24–40% dentro em P2–P4), porque posições pequenas em renda
variável ganham peso com o ruído. A busca abaixo resolve as duas coisas:

1. para cada subconjunto de 3 a 5 séries (sem IRF-M e BRL, 0% estratégico no BTG), a carteira de maior
   Sharpe com volatilidade igual à esperada do perfil, piso de 10% por série e teto de 40% fora o CDI
   (o limiar do alerta de concentração da demo);
2. em ordem de Sharpe, a primeira cujos pesos arredondados a 0,5 p.p. deixam pelo menos 90% da nuvem do
   motor (amplitude ±5 p.p., piso 10%, n = 1.000, semente 42) no regime do perfil.

A busca leva alguns minutos; roda pela CLI (`python -m montecarlo.sugeridas`) e grava
`data/carteiras_sugeridas.json`, que a API lê. `tests/test_sugeridas.py` confere que o arquivo continua
valendo para a base atual.
"""

from __future__ import annotations

import itertools
import json
import sys
from datetime import date
from functools import lru_cache
from pathlib import Path

import numpy as np
from scipy.optimize import minimize

from montecarlo.mercado import preparar_mercado
from montecarlo.perfis import PERFIS

ARQUIVO = Path(__file__).resolve().parent.parent / "data" / "carteiras_sugeridas.json"

PISO = 0.10
TETO = 0.40  # fora o CDI
FORA = ("IRF-M", "BRL")  # 0% estratégico no BTG
TAMANHOS = (3, 4, 5)
PASSO = 0.005  # 0,5 p.p.
FRACAO_MINIMA = 0.90
MAX_TESTADAS = 400
PARAMETROS_NUVEM = {"amplitude": 0.05, "peso_minimo": PISO, "n": 1000, "semente": 42}


def regimes() -> dict[str, tuple[float, float]]:
    """Faixa de volatilidade de cada perfil: ponto médio entre vols esperadas vizinhas (perfil mais próximo)."""
    lista = sorted(PERFIS.values(), key=lambda p: p.vol_esperada)
    faixas = {}
    for k, p in enumerate(lista):
        inf = 0.0 if k == 0 else (lista[k - 1].vol_esperada + p.vol_esperada) / 2
        sup = float("inf") if k == len(lista) - 1 else (p.vol_esperada + lista[k + 1].vol_esperada) / 2
        faixas[p.id] = (inf, sup)
    return faixas


def fracao_no_regime(pesos: dict[str, float], perfil: str) -> tuple[float, float, float]:
    """Fração da nuvem do motor no regime do perfil, e a vol mínima e máxima da nuvem."""
    from montecarlo.api import MonteCarloRequest, monte_carlo  # evita import circular com a API

    r = monte_carlo(MonteCarloRequest(pesos=pesos, **PARAMETROS_NUVEM))
    v = np.asarray(r["nuvem"]["volatilidade"], dtype=float)
    inf, sup = regimes()[perfil]
    return float(((v >= inf) & (v < sup)).mean()), float(v.min()), float(v.max())


def _otimizar(cov: np.ndarray, mu: np.ndarray, rf: float, cdi: list[bool], alvo: float) -> np.ndarray | None:
    """Maior Sharpe com vol = alvo, soma 1, piso 10% e teto 40% (fora o CDI); None se não houver."""
    n = len(mu)
    teto = [1.0 if c else TETO for c in cdi]
    if sum(teto) < 1 - 1e-9 or n * PISO > 1 + 1e-9:
        return None
    restricoes = [
        {"type": "eq", "fun": lambda w: w.sum() - 1},
        {"type": "eq", "fun": lambda w: np.sqrt(w @ cov @ w) - alvo},
    ]
    r = minimize(
        lambda w: -(w @ mu - rf) / np.sqrt(w @ cov @ w),
        np.full(n, 1 / n),
        bounds=[(PISO, t) for t in teto],
        constraints=restricoes,
        method="SLSQP",
        options={"maxiter": 300, "ftol": 1e-10},
    )
    if not r.success or abs(np.sqrt(r.x @ cov @ r.x) - alvo) > 1e-4 or (r.x < PISO - 1e-6).any():
        return None
    return r.x


def _arredondar(w: np.ndarray) -> np.ndarray:
    """Pesos em passos de 0,5 p.p.; a diferença do arredondamento vai para a maior posição."""
    r = np.round(w / PASSO) * PASSO
    r[int(np.argmax(r))] += 1.0 - r.sum()
    return np.round(r, 4)


def buscar(registrar=print) -> dict:
    """Roda a busca para os 5 perfis e devolve o conteúdo do arquivo (sem gravar)."""
    m = preparar_mercado()
    ativos = [a for a in m.cov.index if a not in FORA]
    cov_total = m.cov.loc[ativos, ativos].to_numpy(dtype=float)
    mu_total = m.mu.loc[ativos].to_numpy(dtype=float)
    saida = []
    for perfil in PERFIS.values():
        candidatas = []
        for tam in TAMANHOS:
            for idx in itertools.combinations(range(len(ativos)), tam):
                ix = list(idx)
                w = _otimizar(cov_total[np.ix_(ix, ix)], mu_total[ix], m.rf, [ativos[i] == "CDI" for i in ix], perfil.vol_esperada)
                if w is not None:
                    candidatas.append((float((w @ mu_total[ix] - m.rf) / perfil.vol_esperada), ix, w))
        candidatas.sort(key=lambda c: -c[0])
        melhor = None
        for testadas, (_, ix, w) in enumerate(candidatas[:MAX_TESTADAS], start=1):
            wr = _arredondar(w)
            pesos = {ativos[i]: float(x) for i, x in zip(ix, wr)}
            frac, vmin, vmax = fracao_no_regime(pesos, perfil.id)
            if melhor is None or frac > melhor["fracao_no_regime"]:
                melhor = {"pesos": pesos, "fracao_no_regime": frac, "vol_min_nuvem": vmin, "vol_max_nuvem": vmax}
            if frac >= FRACAO_MINIMA:
                break
        if melhor is None:
            registrar(f"{perfil.id}: nenhuma candidata")
            continue
        wv = np.array([melhor["pesos"].get(a, 0.0) for a in m.cov.index])
        vol = float(np.sqrt(wv @ m.cov.to_numpy(dtype=float) @ wv))
        ret = float(wv @ m.mu.to_numpy(dtype=float))
        item = {
            "perfil": perfil.id,
            "pesos": dict(sorted(melhor["pesos"].items(), key=lambda z: -z[1])),
            "retorno": round(ret, 6),
            "volatilidade": round(vol, 6),
            "sharpe": round((ret - m.rf) / vol, 4),
            "fracao_no_regime": round(melhor["fracao_no_regime"], 4),
            "vol_min_nuvem": round(melhor["vol_min_nuvem"], 6),
            "vol_max_nuvem": round(melhor["vol_max_nuvem"], 6),
            "candidatas": len(candidatas),
            "testadas_no_motor": testadas,
        }
        registrar(
            f"{perfil.id}: vol {vol:.2%} · Sharpe {item['sharpe']:.2f} · nuvem no regime {item['fracao_no_regime']:.1%} · {item['pesos']}"
        )
        saida.append(item)
    return {
        "gerado_em": date.today().isoformat(),
        "janela": {"inicio": m.janela_inicio, "fim": m.janela_fim},
        "rf": round(float(m.rf), 6),
        "metodo": (
            "Por perfil, entre subconjuntos de 3 a 5 séries (sem IRF-M e BRL), a carteira de maior Sharpe com "
            "volatilidade igual à esperada do perfil, piso de 10% por série e teto de 40% fora o CDI, cujos pesos "
            "arredondados a 0,5 p.p. deixam ao menos 90% da nuvem do motor (±5 p.p., piso 10%, n = 1.000, "
            "semente 42) no regime de volatilidade do perfil."
        ),
        "parametros_nuvem": PARAMETROS_NUVEM,
        "carteiras": saida,
    }


@lru_cache(maxsize=1)
def carteiras_sugeridas() -> dict:
    """O arquivo gravado pela CLI; sem ele, nenhuma carteira (a tela some com o bloco)."""
    if not ARQUIVO.is_file():
        return {"carteiras": []}
    return json.loads(ARQUIVO.read_text(encoding="utf-8"))


def main() -> int:
    conteudo = buscar()
    ARQUIVO.write_text(json.dumps(conteudo, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"gravado em {ARQUIVO}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
