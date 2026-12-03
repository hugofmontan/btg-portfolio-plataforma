"""API FastAPI da plataforma: séries, janela, performance, perfis, nuvem de Monte Carlo e CAL
(SPEC §4.9, §4.10 e §4.14). Mesma lógica das funções do pacote; nada é recalculado aqui.
"""

from __future__ import annotations

import math
import time
from functools import lru_cache
from typing import Any

import numpy as np
import pandas as pd
from fastapi import FastAPI, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from market_data_pipeline.exceptions import PipelineError
from pydantic import BaseModel, Field

from montecarlo.dados import (
    FIA,
    PAPEL,
    SERIES,
    SIMULAVEIS,
    TICKERS,
    conferir_ativos,
    janela_completa,
    ultimo_valor_novo,
)
from montecarlo.entrada import MAX_ATIVOS, MAX_N, MIN_ATIVOS
from montecarlo.estresse import estressar_carteira, resumo_estresse
from montecarlo.fronteira import PESO_MINIMO_PADRAO, Fronteira, comparar_com_fronteira, fronteira_markowitz
from montecarlo.leitura import texto_estresse
from montecarlo.perfis import (
    CLASSE_DA_SERIE,
    CLASSES,
    PERFIS,
    alvos_dos_perfis,
    carteira_do_perfil,
    classe_total,
    perfil_mais_proximo,
    pisos_por_ativo,
)
from montecarlo.motor import COLUNAS_METRICAS
from montecarlo.performance import desempenho
from montecarlo.regiao import ativos_isolados, borda_eficiente, limiar_destaque, melhor_sorteada
from montecarlo.mercado import Mercado, base_em_cache, preparar_mercado
from montecarlo.sugeridas import carteiras_sugeridas

app = FastAPI(
    title="Plataforma BTG Pactual · Portfolio — API",
    description="Motor de Simulação de Monte Carlo e performance dos ativos — Inteli × BTG Pactual — Grupo 4",
    version="0.1.0",
)
app.add_middleware(
    CORSMiddleware, allow_origins=["*"], allow_credentials=True, allow_methods=["*"], allow_headers=["*"]
)

STATUS_POR_CODIGO = {
    "ativo_desconhecido": 404,
    "ativo_nao_simulavel": 400,
    "nao_convergiu": 500,
    "perfil_desconhecido": 404,
    "perfil_sem_serie": 400,
    "base_nao_encontrada": 500,
    "serie_ausente": 500,
}


@app.exception_handler(PipelineError)
async def _erro_do_dominio(_: Request, exc: PipelineError) -> JSONResponse:
    return JSONResponse(
        status_code=STATUS_POR_CODIGO.get(exc.code, 400),
        content={"code": exc.code, "message": exc.message, "details": _json(exc.details)},
    )


@app.exception_handler(RequestValidationError)
async def _erro_de_validacao(_: Request, exc: RequestValidationError) -> JSONResponse:
    return JSONResponse(
        status_code=400,
        content={"code": "entrada_invalida", "message": "Corpo ou parâmetros fora do contrato.", "details": {"erros": _json(exc.errors())}},
    )


def _json(obj: Any) -> Any:
    """Converte numpy, pandas, NaN e datas para tipos que o JSON aceita."""
    if isinstance(obj, dict):
        return {str(k): _json(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_json(v) for v in obj]
    if isinstance(obj, (np.ndarray, pd.Series)):
        return [_json(v) for v in obj.tolist()]
    if isinstance(obj, (pd.Timestamp,)):
        return str(obj.date())
    if isinstance(obj, (np.integer,)):
        return int(obj)
    if isinstance(obj, (np.floating, float)):
        f = float(obj)
        return None if math.isnan(f) or math.isinf(f) else f
    if isinstance(obj, (np.bool_,)):
        return bool(obj)
    return obj


# ----------------------------------------------------------------------------- séries


@app.get("/saude")
def saude() -> dict:
    return {"status": "ok"}


@app.get("/series")
def series() -> list[dict]:
    """As 12 séries da base, com papel, se entra na simulação, ticker e datas de cobertura."""
    precos = base_em_cache()
    novo = ultimo_valor_novo(precos)
    saida = []
    for s in SERIES:
        p = precos[s].dropna()
        saida.append(
            {
                "nome": s,
                "ticker": TICKERS[s],
                "papel": PAPEL[s],
                "simulavel": s in SIMULAVEIS,
                "primeiro_pregao": str(p.index[0].date()),
                "ultimo_pregao": str(p.index[-1].date()),
                "ultimo_valor_novo": str(novo[s].date()),
            }
        )
    return saida


@app.get("/janela")
def janela() -> dict:
    """A janela de dados completos das séries simuláveis, derivada da base (SPEC §4.1)."""
    inicio, fim = janela_completa(base_em_cache())
    return {"inicio": str(inicio.date()), "fim": str(fim.date()), "ativos": list(SIMULAVEIS)}


# ------------------------------------------------------------------------ performance


@app.get("/performance")
def performance(
    inicio: str | None = Query(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$"),
    fim: str | None = Query(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$"),
) -> dict:
    """Métricas e base 100 de cada série no período (padrão: histórico inteiro)."""
    d = desempenho(base_em_cache(), inicio, fim)
    metricas = [{"serie": s, **_json(linha.to_dict())} for s, linha in d.metricas.iterrows()]
    base100 = {
        s: {"datas": [str(t.date()) for t in v.index], "valores": _json(v)} for s, v in d.base100.items()
    }
    return {"inicio": inicio, "fim": fim, "metricas": metricas, "base100": base100}


# ------------------------------------------------------------------------ monte carlo


class MonteCarloRequest(BaseModel):
    pesos: dict[str, float] = Field(
        description=f"Carteira informada: peso por série simulável (decimal, somando 1); de {MIN_ATIVOS} a {MAX_ATIVOS} séries com peso > 0"
    )
    amplitude: float = Field(default=0.05, gt=0, le=1, description="Desvio-padrão do ruído nos pesos (0,05 = ±5 p.p.)")
    peso_minimo: float = Field(default=PESO_MINIMO_PADRAO, ge=0, le=1, description="Piso por ativo selecionado na fronteira e na nuvem (0,1 = 10%); vale mín(piso, peso informado)")
    n: int = Field(default=10_000, ge=1, le=MAX_N)
    semente: int | None = Field(default=42, ge=0)


@lru_cache(maxsize=64)
def _mercado_em_cache(ativos: tuple[str, ...]) -> Mercado:
    """μ, Σ e r_f por conjunto de ativos: `analyze()` leva ~140 ms e a base não muda no processo."""
    return preparar_mercado(list(ativos))


@lru_cache(maxsize=64)
def _fronteira_em_cache(ativos: tuple[str, ...], pisos: tuple[float, ...]) -> Fronteira:
    """A fronteira só depende dos ativos e dos pisos, não da amplitude."""
    e = _mercado_em_cache(ativos)
    return fronteira_markowitz(e.mu, e.cov, e.rf, pisos=np.array(pisos))


@app.get("/correlacao")
def correlacao() -> dict:
    """Correlação dos retornos diários das séries simuláveis na janela comum (a mesma Σ do motor), para o
    painel CORR da tela 2.1 Mercado (03/12/2026)."""
    e = _mercado_em_cache(tuple(SIMULAVEIS))
    cov = e.cov.to_numpy(dtype=float)
    dp = np.sqrt(np.diag(cov))
    corr = cov / np.outer(dp, dp)
    return {
        "ativos": list(e.cov.index),
        "matriz": [[round(float(x), 4) for x in linha] for linha in corr],
        "janela": {"inicio": e.janela_inicio, "fim": e.janela_fim},
    }


@app.get("/perfis")
def perfis() -> dict:
    """Classes do BTG, a classe de cada série e os perfis P1–P5 mapeados nas séries simuláveis."""
    e = _mercado_em_cache(tuple(SIMULAVEIS))
    return {
        "classes": [{"id": c, "nome": n} for c, n in CLASSES.items()],
        "series": [
            {"serie": s, "classe": CLASSE_DA_SERIE[s][0], "sub_bucket": CLASSE_DA_SERIE[s][1], "simulavel": s in SIMULAVEIS}
            for s in SERIES
        ],
        "perfis": [
            {
                "id": p.id, "nome": p.nome, "target_cdi_mais": p.target_cdi_mais, "vol_esperada": p.vol_esperada,
                "classes": p.classes,
                "sub_buckets": {
                    "liquidez": p.liquidez, "credito_pos": p.credito_pos, "inflacao_curta": p.inflacao_curta,
                    "inflacao_longa": p.inflacao_longa, "credito_ipca": p.credito_ipca,
                    "retorno_absoluto": p.retorno_absoluto, "rv_global": p.rv_global, "rv_brasil": p.rv_brasil,
                },
                "pesos": _json(carteira_do_perfil(p.id).to_dict()),
            }
            for p in PERFIS.values()
        ],
        "alvos": alvos_dos_perfis(e.rf),
        "rf": e.rf,
        "fonte": "BTG Portfolio Solutions, Multiclasses nov/2026, p. 18 e 27–39",
        # uma carteira por perfil cuja nuvem de estresse cabe no regime de vol do perfil (montecarlo/sugeridas.py)
        "sugeridas": carteiras_sugeridas(),
    }


def _carteira_json(c: pd.Series, ativos: list[str]) -> dict:
    return {**{k: _json(c[k]) for k in COLUNAS_METRICAS}, "pesos": {a: _json(c[a]) for a in ativos}}


def _ordenar_ativos(ativos: list[str] | None) -> list[str]:
    """Valida e devolve as séries pedidas na ordem canônica de `SIMULAVEIS`."""
    if ativos is None:
        return list(SIMULAVEIS)
    pedidos = conferir_ativos(ativos)
    return [s for s in SIMULAVEIS if s in pedidos]


@app.post("/monte-carlo")
def monte_carlo(req: MonteCarloRequest) -> dict:
    """Estressa os pesos da carteira informada e devolve nuvem, borda, melhor sorteada e resumo."""
    ativos = _ordenar_ativos(list(req.pesos))
    pesos = pd.Series({a: float(req.pesos[a]) for a in ativos})
    e = _mercado_em_cache(tuple(ativos))
    # Um conjunto viável só para a nuvem e para a fronteira (ADR 0008): piso por ativo
    # selecionado = mín(peso_minimo, peso informado); ativos com 0% ficam com piso 0.
    pisos = pisos_por_ativo(pesos.to_numpy(dtype=float), float(req.peso_minimo))
    t = time.perf_counter()
    nuvem = estressar_carteira(pesos, e.mu, e.cov, e.rf, n=req.n, amplitude=req.amplitude, semente=req.semente, pisos=pisos)
    tempo_ms = (time.perf_counter() - t) * 1000
    resumo = resumo_estresse(nuvem, pesos, e.mu, e.cov, e.rf, pisos=pisos)
    borda = borda_eficiente(nuvem)
    melhor = melhor_sorteada(nuvem)
    isolados = ativos_isolados(e.mu, e.cov, e.rf)
    fia = FIA if FIA in ativos else None
    # Fronteira de Markowitz (ADR 0008) sobre os ativos com peso na carteira informada.
    com_peso = tuple(a for a in ativos if pesos[a] > 0)
    pisos_com_peso = tuple(round(float(pisos[i]), 6) for i, a in enumerate(ativos) if pesos[a] > 0)
    fr = _fronteira_em_cache(com_peso, pisos_com_peso)
    comp = comparar_com_fronteira(float(resumo.base["retorno"]), float(resumo.base["volatilidade"]), fr)
    proximo = perfil_mais_proximo(float(resumo.base["volatilidade"]))
    return {
        "perfil_proximo": {"id": proximo.id, "nome": proximo.nome, "vol_esperada": proximo.vol_esperada, "target_cdi_mais": proximo.target_cdi_mais},
        "classes_da_carteira": _json(classe_total(pesos)),
        "alvos_perfis": alvos_dos_perfis(e.rf),
        "fronteira": {
            "pisos": {a: _json(fr.pisos[a]) for a in com_peso},
            "retorno": _json(fr.pontos["retorno"]),
            "volatilidade": _json(fr.pontos["volatilidade"]),
            "sharpe": _json(fr.pontos["sharpe"]),
            "pesos": {a: _json(fr.pontos[a]) for a in com_peso},
        },
        "variancia_minima": _carteira_json(fr.variancia_minima, list(com_peso)),
        "maximo_sharpe": _carteira_json(fr.maximo_sharpe, list(com_peso)),
        "comparacao_fronteira": {
            "retorno_fronteira_mesmo_risco": comp.retorno_fronteira_mesmo_risco,
            "ganho_retorno_mesmo_risco": comp.ganho_retorno_mesmo_risco,
            "vol_fronteira_mesmo_retorno": comp.vol_fronteira_mesmo_retorno,
            "reducao_vol_mesmo_retorno": comp.reducao_vol_mesmo_retorno,
        },
        "janela": {"inicio": e.janela_inicio, "fim": e.janela_fim},
        "ativos": ativos,
        "rf": e.rf,
        "parametros": {"n": req.n, "amplitude": req.amplitude, "semente": req.semente, "peso_minimo": req.peso_minimo},
        "carteira_base": {
            **{c: _json(resumo.base[c]) for c in COLUNAS_METRICAS},
            "pesos": {a: float(pesos[a]) for a in ativos},
        },
        "estresse": {
            "percentis": {c: _json(resumo.percentis[c].to_dict()) for c in COLUNAS_METRICAS},
            "frac_sharpe_maior": resumo.frac_sharpe_maior,
            "frac_domina": resumo.frac_domina,
            "frac_pesos_zerados": resumo.frac_pesos_zerados,
            "frac_pesos_no_piso": resumo.frac_pesos_no_piso,
            "desvio_medio_pesos": resumo.desvio_medio_pesos,
            "media_pesos": _json(resumo.media_pesos.to_dict()),
        },
        "nuvem": {
            "retorno": _json(nuvem["retorno"]),
            "volatilidade": _json(nuvem["volatilidade"]),
            "sharpe": _json(nuvem["sharpe"]),
            "pesos": {a: _json(nuvem[a]) for a in ativos},
        },
        "borda": {
            "volatilidade": _json(borda["volatilidade"]),
            "retorno": _json(borda["retorno"]),
            "indice": _json(borda["indice"]),
            "faixa": _json(borda["faixa"]),
        },
        "melhor_sorteada": {
            "indice": int(melhor.name),
            **{c: _json(melhor[c]) for c in COLUNAS_METRICAS},
            "pesos": {a: _json(melhor[a]) for a in ativos},
        },
        "limiar_destaque": _json(limiar_destaque(nuvem)),
        "ativos_isolados": [
            {"ativo": a, "papel": PAPEL[a], **{c: _json(isolados.loc[a, c]) for c in COLUNAS_METRICAS}} for a in ativos
        ],
        "diagnostico": {
            "pregoes": e.pregoes, "primeiro_retorno": e.inicio, "ultimo_retorno": e.fim,
            "condicao": e.condicao, "alertas": _json(e.alertas), "alertas_s2": e.alertas_s2,
        },
        "leitura": texto_estresse(resumo, req.amplitude, req.n, isolados, fia=fia),
        "tempo_ms": tempo_ms,
    }
