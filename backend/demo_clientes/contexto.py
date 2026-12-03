"""Contexto numérico de um cliente e alertas derivados (DESIGN §5.1 e §5.2).

Todo número vem do motor (`montecarlo.api.monte_carlo`) ou dos perfis do BTG (`montecarlo.perfis`);
este módulo só recorta, compara e rotula. Os alertas são regras em código, não da LLM.
"""

from __future__ import annotations

import copy
from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd
from montecarlo.api import MonteCarloRequest, monte_carlo
from montecarlo.dados import janela_completa, retornos_periodo
from montecarlo.erros import MotorErro
from montecarlo.leitura import pct
from montecarlo.mercado import P, base_em_cache, preparar_mercado
from montecarlo.perfis import CLASSES, PERFIS, carteira_do_perfil, classe_total

from demo_clientes import kb

N_CONTEXTO = 2000
SEMENTE = 42
AMPLITUDE = 0.05
PESO_MINIMO = 0.10
PARAMETROS = {"n": N_CONTEXTO, "semente": SEMENTE, "amplitude": AMPLITUDE, "peso_minimo": PESO_MINIMO}

LIMIAR_CONCENTRACAO = 0.40  # peso de um ativo que não seja o CDI
LIMIAR_DESVIO_CLASSE = 0.05  # |carteira − perfil na base| numa classe
LIMIAR_GANHO_FRONTEIRA = 0.01  # retorno a mais na fronteira, no mesmo risco
PRAZO_LIQUIDEZ_MESES = 12
PREGOES_12M = 252

# O que fica do resultado do motor: tudo menos os arrays (nuvem, borda, fronteira, melhor sorteada).
# `alvos_perfis` são os alvos do BTG por perfil (rf + target_cdi_mais, vol. esperada), não alertas.
_CHAVES_DO_MOTOR = (
    "carteira_base", "perfil_proximo", "classes_da_carteira", "comparacao_fronteira", "maximo_sharpe",
    "variancia_minima", "estresse", "leitura", "janela", "rf", "alvos_perfis",
)
# Mesmos sub-buckets de GET /perfis (p. 18 do material do BTG).
_SUB_BUCKETS = (
    "liquidez", "credito_pos", "inflacao_curta", "inflacao_longa", "credito_ipca", "retorno_absoluto",
    "rv_global", "rv_brasil",
)

_cache: dict[tuple, dict] = {}


def limpar_cache() -> None:
    _cache.clear()


def _pct(x: float, casas: int = 1) -> str:
    """0,2 → '20,0%'."""
    return pct(x, casas)


def _pp(x: float, casas: int = 1) -> str:
    """0,2 → '+20,0 p.p.'; sempre com sinal."""
    return f"{x * 100:+.{casas}f}".replace(".", ",") + " p.p."


def _reais(x: float) -> str:
    """3000000 → 'R$ 3.000.000'."""
    return f"R$ {x:,.0f}".replace(",", ".")


def _arredondar(classes: dict[str, float]) -> dict[str, float]:
    return {c: round(float(v), 4) + 0.0 for c, v in classes.items()}


# ----------------------------------------------------------------------------- contexto


def resumo_motor(pesos: dict[str, float]) -> dict:
    """Monte Carlo da carteira (n=2000, semente 42) sem os arrays: alvo de < 15 KB de JSON."""
    r = monte_carlo(MonteCarloRequest(pesos=pesos, **PARAMETROS))
    return {
        **{k: r[k] for k in _CHAVES_DO_MOTOR},
        "diagnostico_alertas": r["diagnostico"]["alertas"],
    }


def perfil_btg(perfil_id: str) -> dict:
    """Perfil do BTG no formato de GET /perfis, com `classes_na_base` e só os pesos > 0.

    `classes` é a alocação do PDF; `classes_na_base` é a carteira-modelo depois do mapeamento nas
    séries simuláveis. Desde 26/11/2026 (base de 12 séries) cada sub-bucket tem série própria (crédito
    → IDA DI e IDA IPCA, Retorno absoluto → IHFA) e as duas coincidem; os fallbacks da S3 (crédito →
    CDI/IMA-B, Retorno absoluto → CDI) só valem se a série não for simulável.
    """
    pesos = carteira_do_perfil(perfil_id)  # MotorErro perfil_desconhecido para id fora de P1–P5
    p = PERFIS[perfil_id]
    return {
        "id": p.id,
        "nome": p.nome,
        "classes": _arredondar(p.classes),
        "classes_na_base": _arredondar(classe_total(pesos)),
        "sub_buckets": {s: getattr(p, s) for s in _SUB_BUCKETS},
        "target_cdi_mais": p.target_cdi_mais,
        "vol_esperada": p.vol_esperada,
        "pesos": {s: float(w) for s, w in pesos.items() if w > 0},
    }


def desvio_classes(classes_carteira: dict, classes_perfil: dict) -> dict[str, float]:
    """Carteira − perfil por classe do BTG, em decimal com 4 casas."""
    return {c: round(classes_carteira.get(c, 0.0) - classes_perfil.get(c, 0.0), 4) + 0.0 for c in CLASSES}


def contexto_numerico(ficha: dict) -> dict:
    """Resumo do motor + perfil declarado do BTG + desvio por classe contra o perfil na base, em cache pelas
    entradas."""
    carteira = ficha["carteira"]
    chave = (ficha["perfil_declarado"], tuple(sorted(carteira.items())))
    if chave not in _cache:
        perfil = perfil_btg(ficha["perfil_declarado"])
        resumo = resumo_motor(carteira)
        _cache[chave] = {
            **resumo,
            "perfil_btg": perfil,
            "desvio_classes": desvio_classes(resumo["classes_da_carteira"], perfil["classes_na_base"]),
            "parametros": dict(PARAMETROS),
        }
    return copy.deepcopy(_cache[chave])


# ------------------------------------------------------------------- perdas históricas dos perfis


@lru_cache(maxsize=1)
def perdas_dos_perfis() -> dict:
    """Números que descrevem cada perfil P1–P5 para a escolha entre pares da suitability (DESIGN §4.1).

    Para a carteira-modelo de cada perfil (`carteira_do_perfil`), rebalanceada diariamente sobre os retornos
    da janela da base: pior retorno em 12 meses (252 pregões) e a data em que a janela terminou, maior queda
    do pico ao vale, retorno e vol anualizados; mais o alvo prospectivo do BTG (CDI da janela + target).
    É a opção mais barata e exata (uma passagem pelos retornos, sem sorteio): histórico, não previsão."""
    base = base_em_cache()
    inicio, fim = janela_completa(base)
    r = retornos_periodo(base, inicio, fim)
    rf = float(preparar_mercado().rf)  # CDI médio da janela, anual
    perfis = {}
    for pid, p in PERFIS.items():
        w = carteira_do_perfil(pid).reindex(r.columns).fillna(0.0).to_numpy(dtype=float)
        rp = pd.Series(r.to_numpy(dtype=float) @ w, index=r.index)
        log = np.log1p(rp)
        janelas = np.exp(log.rolling(PREGOES_12M).sum()) - 1
        acumulado = np.exp(log.cumsum())
        perfis[pid] = {
            "id": pid, "nome": p.nome, "vol_esperada": p.vol_esperada, "alvo_cdi_mais": p.target_cdi_mais,
            "retorno_alvo": round(rf + p.target_cdi_mais, 6),
            "pior_12m": round(float(janelas.min()), 6), "data_pior_12m": str(janelas.idxmin().date()),
            "queda_maxima": round(float((acumulado / acumulado.cummax() - 1).min()), 6),
            "retorno_historico": round(float(rp.mean() * P), 6),
            "vol_historica": round(float(rp.std() * np.sqrt(P)), 6),
        }
    return {"janela": {"inicio": str(inicio.date()), "fim": str(fim.date())}, "rf": round(rf, 6),
            "metodo": "pior retorno em 12 meses (252 pregões) e queda máxima do pico ao vale da carteira-modelo, "
                      "rebalanceada diariamente na janela da base", "perfis": perfis}


# ------------------------------------------------------------------------------ alertas


def alertas(ficha: dict, ctx: dict) -> list[dict]:
    """Alertas derivados da ficha e do contexto, na ordem fixa: fora_do_perfil, desvio_classe,
    concentracao, moedas, longe_da_fronteira, liquidez. (O alerta `desvio_otima`, contra a ótima da CAL,
    saiu com a CAL em 03/12/2026.)"""
    saida = []
    carteira = ficha["carteira"]
    declarado, proximo = ficha["perfil_declarado"], ctx["perfil_proximo"]["id"]
    base = ctx["carteira_base"]

    if proximo != declarado:
        saida.append({
            "id": "fora_do_perfil", "severidade": "alta", "titulo": "Risco fora do perfil",
            "detalhe": f"Volatilidade histórica de {_pct(base['volatilidade'], 2)} fica mais perto do {proximo} "
                       f"({_pct(ctx['perfil_proximo']['vol_esperada'])} esperada) que do {declarado} declarado "
                       f"({_pct(ctx['perfil_btg']['vol_esperada'])}).",
        })

    grandes = {c: d for c, d in ctx["desvio_classes"].items() if abs(d) > LIMIAR_DESVIO_CLASSE}
    if grandes:
        lista = "; ".join(f"{CLASSES[c]} {_pp(d)}" for c, d in grandes.items())
        saida.append({
            "id": "desvio_classe", "severidade": "media", "titulo": "Classes fora da alocação do perfil",
            "detalhe": f"Carteira contra o {declarado} mapeado na base, nas classes com diferença acima de "
                       f"{LIMIAR_DESVIO_CLASSE * 100:g} p.p.: {lista}",  # `lista` já termina em "p.p."
        })

    # CDI fica fora: é a liquidez e a r_f, e as carteiras-modelo têm de 35% a 75% nele
    concentrados = {a: w for a, w in carteira.items() if a != "CDI" and w > LIMIAR_CONCENTRACAO}
    if concentrados:
        lista = "; ".join(f"{a} com {_pct(w)} da carteira" for a, w in concentrados.items())
        saida.append({
            "id": "concentracao", "severidade": "alta", "titulo": "Concentração num só ativo",
            "detalhe": f"{lista} (acima de {_pct(LIMIAR_CONCENTRACAO, 0)} num só ativo; o CDI fica fora dessa regra).",
        })

    if carteira.get("BRL", 0) > 0:
        saida.append({
            "id": "moedas", "severidade": "media", "titulo": "Exposição a dólar",
            "detalhe": f"BRL (dólar) com {_pct(carteira['BRL'])} da carteira; Moedas é 0% em todos os perfis do BTG.",
        })

    comp = ctx["comparacao_fronteira"]
    ganho = comp["ganho_retorno_mesmo_risco"]
    if ganho is not None and ganho >= LIMIAR_GANHO_FRONTEIRA:
        saida.append({
            "id": "longe_da_fronteira", "severidade": "media", "titulo": "Longe da fronteira eficiente",
            "detalhe": f"Com os mesmos ativos, a fronteira rende {_pct(comp['retorno_fronteira_mesmo_risco'], 2)} a.a. "
                       f"na mesma volatilidade ({_pct(base['volatilidade'], 2)}): {_pp(ganho, 2)} acima dos "
                       f"{_pct(base['retorno'], 2)} da carteira.",
        })

    liq = ficha.get("liquidez") or {}
    cdi = carteira.get("CDI", 0)
    disponivel = cdi * ficha["patrimonio_investido_btg"]
    if liq.get("prazo_meses", 999) <= PRAZO_LIQUIDEZ_MESES and disponivel < liq.get("valor", 0):
        motivo = f" ({liq['necessidade']})" if liq.get("necessidade") else ""
        saida.append({
            "id": "liquidez", "severidade": "alta", "titulo": "Liquidez insuficiente",
            "detalhe": f"Precisa de {_reais(liq['valor'])} em até {liq['prazo_meses']} meses{motivo}; o CDI da "
                       f"carteira ({_pct(cdi)} de {_reais(ficha['patrimonio_investido_btg'])}) cobre "
                       f"{_reais(disponivel)}.",
        })

    return saida


# ------------------------------------------------------------------------- KB completa


def kb_completa(cid: str, raiz: Path = kb.RAIZ_DADOS) -> dict:
    """Tudo o que se sabe do cliente: ficha (sem o problema plantado), histórico, anotações, índice das notas,
    memória consolidada, contexto e alertas. É a fonte da conferência de números e de GET /clientes/{id}; o
    prompt recebe só o cabeçalho (`chat.cabecalho_cliente`) e busca o resto por ferramentas."""
    ficha = kb.ler_ficha(cid, raiz)
    ctx = contexto_numerico(ficha)
    return {
        "ficha": {k: v for k, v in ficha.items() if k != "problema_plantado"},
        "historico": kb.ler_historico(cid, raiz),
        "anotacoes": kb.ler_anotacoes(cid, raiz),
        "indice": kb.indice(cid, raiz),
        "memoria": kb.ler_memoria(cid, raiz),
        "contexto": ctx,
        "alertas": alertas(ficha, ctx),
    }
