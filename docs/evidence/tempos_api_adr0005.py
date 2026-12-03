"""Tempos da ADR 0005: quanto do `POST /monte-carlo` é a nuvem e quanto é o resto.

Carteira oficial (pesos iguais nas 8 séries simuláveis), n = 10.000, amplitude ±5 p.p., piso de
10%, semente 42. Mede, no processo (`TestClient`, sem rede), com a base já carregada:

1. 1ª chamada com a fronteira fora do cache (`_fronteira_em_cache.cache_clear()`): SLSQP + nuvem
   + resumo + borda + JSON;
2. 2ª chamada, fronteira em cache: nuvem + resumo + borda + JSON;
3. a mesma chamada com n = 1: o custo que não depende da nuvem;
4. `tempo_ms` devolvido pela API: só `estressar_carteira` (o motor);
5. a fronteira sozinha (`_fronteira_em_cache` depois de limpar o cache);
6. `GET /performance` (histórico inteiro das 10 séries);
7. `preparar_mercado` sozinho (μ, Σ e r_f pelo `analyze()` da Sprint 2), que em cache por conjunto de ativos desde a ADR 0005.

Se a API estiver no ar em `--url` (padrão http://127.0.0.1:8000), repete 2 e 6 pela rede com o
`httpx`, para ter o tempo de ida e volta que a tela vê (o cache desse processo não é limpo
daqui: as duas chamadas são com a fronteira já em cache, salvo se o processo acabou de subir).

Uso (na pasta `backend`, com o venv):
    PYTHONIOENCODING=utf-8 .venv/Scripts/python ../docs/evidence/tempos_api_adr0005.py [--url URL] [--repeticoes 5]

Os tempos dependem da máquina; os da ADR são os desta saída na máquina de desenvolvimento.
"""

from __future__ import annotations

import argparse
import statistics
import time

import numpy as np
from fastapi.testclient import TestClient

from montecarlo.api import _fronteira_em_cache, app
from montecarlo.dados import SIMULAVEIS
from montecarlo.mercado import preparar_mercado
from montecarlo.perfis import pisos_por_ativo

IGUAIS = {a: 1 / len(SIMULAVEIS) for a in SIMULAVEIS}


def ms(x: float, casas: int = 0) -> str:
    return f"{x:.{casas}f} ms".replace(".", ",")


def mb(n_bytes: int) -> str:
    return f"{n_bytes / 1e6:.2f} MB".replace(".", ",")


def cronometrar(fn, repeticoes: int):
    """Mediana de `repeticoes` chamadas, em ms, e o último resultado."""
    tempos, r = [], None
    for _ in range(repeticoes):
        t = time.perf_counter()
        r = fn()
        tempos.append((time.perf_counter() - t) * 1000)
    return statistics.median(tempos), r


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--url", default="http://127.0.0.1:8000")
    p.add_argument("--repeticoes", type=int, default=5)
    args = p.parse_args()

    cliente = TestClient(app)
    assert cliente.get("/janela").status_code == 200  # carrega a base (lru_cache) antes de medir

    corpo = {"pesos": IGUAIS}
    pisos = tuple(round(float(x), 6) for x in pisos_por_ativo(np.full(len(SIMULAVEIS), 1 / len(SIMULAVEIS)), 0.10))

    # 1. fronteira fora do cache
    frios = []
    for _ in range(args.repeticoes):
        _fronteira_em_cache.cache_clear()
        t = time.perf_counter()
        r = cliente.post("/monte-carlo", json=corpo)
        frios.append((time.perf_counter() - t) * 1000)
        assert r.status_code == 200, r.text
    t_frio = statistics.median(frios)
    tamanho = len(r.content)
    tempo_ms_motor = r.json()["tempo_ms"]

    # 5. fronteira sozinha
    def fronteira():
        _fronteira_em_cache.cache_clear()
        return _fronteira_em_cache(tuple(SIMULAVEIS), pisos)

    t_fronteira, _ = cronometrar(fronteira, args.repeticoes)

    # 2. fronteira em cache
    _fronteira_em_cache(tuple(SIMULAVEIS), pisos)
    t_quente, r2 = cronometrar(lambda: cliente.post("/monte-carlo", json=corpo), args.repeticoes)
    motores = [cliente.post("/monte-carlo", json=corpo).json()["tempo_ms"] for _ in range(args.repeticoes)]
    t_motor = statistics.median(motores)

    # 3. n = 1
    t_n1, r_n1 = cronometrar(lambda: cliente.post("/monte-carlo", json={**corpo, "n": 1}), args.repeticoes)

    # 6. performance
    t_perf, r_perf = cronometrar(lambda: cliente.get("/performance"), args.repeticoes)

    # 7. preparar_mercado: μ, Σ e r_f pelo analyze() da Sprint 2, recalculado a cada POST (não fica em cache)
    t_mercado, _ = cronometrar(lambda: preparar_mercado(list(SIMULAVEIS)), args.repeticoes)

    print("Carteira oficial (12,5% em cada uma das 8 séries simuláveis), n = 10.000, ±5 p.p., piso 10%, semente 42.")
    print(f"Medianas de {args.repeticoes} chamadas no processo (`TestClient`, sem rede).\n")
    print("| O quê | Tempo |")
    print("|---|---:|")
    print(f"| `estressar_carteira` (a nuvem; campo `tempo_ms` da resposta) | {ms(t_motor, 1)} |")
    print(f"| `preparar_mercado` (μ, Σ, r_f pelo `analyze()` da Sprint 2; roda a cada `POST`) | {ms(t_mercado)} |")
    print(f"| `_fronteira_em_cache` fora do cache (SLSQP, 50 pontos com piso) | {ms(t_fronteira)} |")
    print(f"| `POST /monte-carlo`, 1ª chamada (fronteira fora do cache) | {ms(t_frio)} |")
    print(f"| `POST /monte-carlo`, 2ª chamada (fronteira em cache) | {ms(t_quente)} |")
    print(f"| `POST /monte-carlo` com n = 1 (custo que não depende da nuvem) | {ms(t_n1)} |")
    print(f"| `GET /performance` (histórico inteiro das 10 séries) | {ms(t_perf)} |")
    print(f"\nTamanho das respostas: `/monte-carlo` {mb(tamanho)} ({mb(len(r_n1.content))} com n = 1); `/performance` {mb(len(r_perf.content))}.")
    fracao = f"{t_motor / t_quente * 100:.0f}%"
    print(f"`tempo_ms` da 1ª chamada: {ms(tempo_ms_motor, 1)}; nuvem como fração da 2ª chamada: {fracao}; o que não depende de n é {t_n1 / t_quente * 100:.0f}% dela.")

    try:
        import httpx

        with httpx.Client(base_url=args.url, timeout=60) as h:
            assert h.get("/saude").json()["status"] == "ok"
            t_rede, rr = cronometrar(lambda: h.post("/monte-carlo", json=corpo), args.repeticoes)
            t_rede_perf, _ = cronometrar(lambda: h.get("/performance"), args.repeticoes)
        print(f"\nPela rede ({args.url}, `httpx`, fronteira já em cache no servidor): `POST /monte-carlo` {ms(t_rede)} (`tempo_ms` {ms(rr.json()['tempo_ms'], 1)}); `GET /performance` {ms(t_rede_perf)}.")
    except Exception as e:  # noqa: BLE001
        print(f"\n(sem medição pela rede em {args.url}: {type(e).__name__})")


if __name__ == "__main__":
    main()
