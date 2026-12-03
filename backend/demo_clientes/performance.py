"""Performance histórica da carteira de um cliente (pedido de 03/12/2026): base 100, métricas por período,
queda desde o pico, volatilidade de 12 meses, retorno por ano civil e contribuição de cada ativo.

Mesma convenção de `contexto.perdas_dos_perfis`: carteira de pesos fixos, rebalanceada todo pregão, sobre os
retornos diários da janela da base (`retornos_periodo`, com o gross-up do IDA IPCA). É o histórico que a
carteira de hoje teria tido, não a carteira que o cliente tinha em cada data. Compara com a carteira sugerida
do perfil declarado (`montecarlo.sugeridas`), com a carteira-modelo do BTG (`carteira_do_perfil`) e com o CDI.
"""

from __future__ import annotations

from functools import lru_cache

import numpy as np
import pandas as pd
from montecarlo.dados import CDI, janela_completa, retornos_periodo
from montecarlo.mercado import P, base_em_cache, preparar_mercado
from montecarlo.perfis import CLASSE_DA_SERIE, PERFIS, carteira_do_perfil
from montecarlo.sugeridas import carteiras_sugeridas, regimes

IBOV = "IBOV"
PERIODOS = (("12m", "12 meses", 252), ("36m", "3 anos", 756), ("60m", "5 anos", 1260), ("tudo", "Desde 2015", None))
PREGOES_12M = 252
MAX_PONTOS = 400
PONTOS_RISCO = 300  # vol de 12 meses e queda: o gráfico do painel de risco é estreito
# janelas da lista de clientes (tela 1.1, 03/12/2026): retorno recente contra o CDI; None = desde o fim do ano anterior
JANELAS_RECENTES = (
    ("mes", "1 mês", pd.DateOffset(months=1)),
    ("m3", "3 meses", pd.DateOffset(months=3)),
    ("ano", "No ano", None),
    ("m12", "12 meses", pd.DateOffset(years=1)),
    ("m24", "24 meses", pd.DateOffset(years=2)),
)
PONTOS_SPARK = 60  # gráfico de 12 meses da linha da tabela


@lru_cache(maxsize=1)
def _retornos() -> pd.DataFrame:
    base = base_em_cache()
    inicio, fim = janela_completa(base)
    return retornos_periodo(base, inicio, fim)


@lru_cache(maxsize=1)
def _inicio_da_janela() -> pd.Timestamp:
    """Data do primeiro preço da janela (os retornos começam no pregão seguinte)."""
    return pd.Timestamp(janela_completa(base_em_cache())[0])


def _reduzir(s: pd.Series, max_pontos: int = MAX_PONTOS, manter: tuple[int, ...] = ()) -> pd.Series:
    """No máximo `max_pontos` (mais os de `manter`), sempre com o primeiro e o último."""
    if len(s) <= max_pontos:
        return s
    idx = set(np.linspace(0, len(s) - 1, max_pontos).round().astype(int)) | set(manter)
    return s.iloc[sorted(idx)]


def _serie_json(s: pd.Series, max_pontos: int = MAX_PONTOS, manter: tuple[int, ...] = ()) -> dict:
    s = _reduzir(s, max_pontos, manter)
    return {"datas": [d.date().isoformat() for d in s.index], "valores": [round(float(v), 4) for v in s.to_numpy()]}


def _metricas(rp: pd.Series, cdi: pd.Series) -> dict:
    """Métricas de uma série de retornos diários no período."""
    acumulado = float(np.prod(1 + rp.to_numpy()) - 1)
    n = len(rp)
    vol = float(rp.std(ddof=1) * np.sqrt(P))
    rf = float(cdi.mean() * P)
    nivel = (1 + rp).cumprod()
    queda = float((nivel / nivel.cummax() - 1).min())
    log = np.log1p(rp)
    # pior/melhor janela de 12 meses só faz sentido num período mais longo que 12 meses
    janelas = np.exp(log.rolling(PREGOES_12M).sum()) - 1 if n > PREGOES_12M + 21 else pd.Series(dtype=float)
    janelas = janelas.dropna()
    return {
        "retorno_acumulado": round(acumulado, 6),
        "retorno_anualizado": round(float((1 + acumulado) ** (P / n) - 1), 6),
        "volatilidade": round(vol, 6),
        "sharpe": round(float((rp.mean() * P - rf) / vol), 4) if vol > 0 else None,
        "queda_maxima": round(queda, 6),
        "pior_12m": round(float(janelas.min()), 6) if len(janelas) else None,
        "melhor_12m": round(float(janelas.max()), 6) if len(janelas) else None,
        "pregoes": n,
    }


def _queda(rp: pd.Series) -> dict:
    """Queda desde o pico (%) do período inteiro, reduzida sem perder o fundo da maior queda."""
    nivel = (1 + rp).cumprod()
    dd = 100 * (nivel / nivel.cummax() - 1)
    return _serie_json(dd, PONTOS_RISCO, (int(dd.to_numpy().argmin()),))


def _vol12(rp: pd.Series) -> dict:
    """Volatilidade anualizada (%) em janelas móveis de 12 meses, reduzida sem perder o pico."""
    v = (rp.rolling(PREGOES_12M).std(ddof=1) * np.sqrt(P) * 100).dropna()
    return _serie_json(v, PONTOS_RISCO, (int(v.to_numpy().argmax()),))


def _classes(pesos: dict[str, float]) -> dict[str, float]:
    out: dict[str, float] = {}
    for a, w in pesos.items():
        c = CLASSE_DA_SERIE[a][0]
        out[c] = round(out.get(c, 0.0) + w, 6)
    return out


def _nivel(rp: pd.Series) -> pd.Series:
    """Nível da série (1,0 no primeiro preço da janela), rebalanceado todo pregão."""
    return pd.concat([pd.Series([1.0], index=[_inicio_da_janela()]), (1 + rp).cumprod()])


def recente_da_carteira(pesos: dict[str, float]) -> dict:
    """Retorno recente da carteira e do CDI nas janelas da lista de clientes, mais a base 100 dos últimos 12
    meses (carteira e CDI) para o gráfico da linha. Mesma convenção de `performance_da_carteira`."""
    return _recente(tuple(sorted((a, float(w)) for a, w in pesos.items())))


@lru_cache(maxsize=32)
def _recente(pesos_itens: tuple[tuple[str, float], ...]) -> dict:
    r = _retornos()
    w = pd.Series(dict(pesos_itens), dtype=float).reindex(r.columns).fillna(0.0)
    carteira = _nivel(pd.Series(r.to_numpy(dtype=float) @ (w / w.sum()).to_numpy(), index=r.index))
    cdi = _nivel(r[CDI])
    fim = carteira.index[-1]

    def desde(janela: pd.DateOffset | None) -> pd.Timestamp:
        return pd.Timestamp(f"{fim.year - 1}-12-31") if janela is None else fim - janela

    def retorno(nivel: pd.Series, inicio: pd.Timestamp) -> float | None:
        # base = último nível até a data de início; sem histórico até lá, a janela fica sem número
        if inicio < nivel.index[0]:
            return None
        return round(float(nivel.iloc[-1] / nivel.loc[:inicio].iloc[-1] - 1), 6)

    janelas = []
    for jid, nome, janela in JANELAS_RECENTES:
        inicio = desde(janela)
        janelas.append({"id": jid, "nome": nome, "desde": inicio.date().isoformat(),
                        "carteira": retorno(carteira, inicio), "cdi": retorno(cdi, inicio)})

    inicio12 = desde(pd.DateOffset(years=1))
    base_c, base_d = carteira.loc[:inicio12], cdi.loc[:inicio12]
    trecho_c = 100 * carteira.loc[base_c.index[-1]:] / base_c.iloc[-1]
    trecho_d = 100 * cdi.loc[base_d.index[-1]:] / base_d.iloc[-1]
    c12, d12 = _reduzir(trecho_c, PONTOS_SPARK), _reduzir(trecho_d, PONTOS_SPARK)
    return {
        "fim": fim.date().isoformat(),
        "janelas": janelas,
        "doze_meses": {
            "datas": [d.date().isoformat() for d in c12.index],
            "carteira": [round(float(v), 3) for v in c12.to_numpy()],
            "cdi": [round(float(v), 3) for v in d12.to_numpy()],
        },
    }


def performance_da_carteira(pesos: dict[str, float], perfil_id: str) -> dict:
    """Linhas `carteira`, `sugerida` (sugerida do perfil, quando o arquivo existe), `perfil` (modelo do BTG)
    e `cdi`, por período, mais o bloco de risco (em cache: ~4 s)."""
    return _performance(tuple(sorted((a, float(w)) for a, w in pesos.items())), perfil_id)


@lru_cache(maxsize=32)
def _performance(pesos_itens: tuple[tuple[str, float], ...], perfil_id: str) -> dict:
    pesos = dict(pesos_itens)
    r = _retornos()
    ativos = list(r.columns)
    matriz = r.to_numpy(dtype=float)

    def serie(w: dict[str, float] | pd.Series) -> pd.Series:
        v = pd.Series(w, dtype=float).reindex(ativos).fillna(0.0)
        return pd.Series(matriz @ (v / v.sum()).to_numpy(), index=r.index)

    w_cliente = pd.Series(pesos, dtype=float).reindex(ativos).fillna(0.0)
    w_cliente = w_cliente / w_cliente.sum()
    sugerida = next((c for c in carteiras_sugeridas().get("carteiras", []) if c["perfil"] == perfil_id), None)

    linhas_ret = {"carteira": serie(w_cliente)}
    rotulos = {"carteira": "Carteira do cliente"}
    if sugerida:
        linhas_ret["sugerida"] = serie(sugerida["pesos"])
        rotulos["sugerida"] = f"Sugerida {perfil_id}"
    linhas_ret["perfil"] = serie(carteira_do_perfil(perfil_id))
    rotulos["perfil"] = f"Carteira-modelo {perfil_id} do BTG"
    linhas_ret["cdi"] = r[CDI]
    rotulos["cdi"] = "CDI"
    # referência de mercado no gráfico de rentabilidade da ficha (pedido de 03/12/2026)
    linhas_ret["ibov"] = r[IBOV]
    rotulos["ibov"] = "IBOV"

    periodos = []
    for pid, nome, pregoes in PERIODOS:
        if pregoes is not None and pregoes > len(r):
            continue
        fatia = slice(-pregoes, None) if pregoes else slice(None)
        cdi = linhas_ret["cdi"].iloc[fatia]
        linhas = []
        for lid, rp in linhas_ret.items():
            rp = rp.iloc[fatia]
            nivel = 100 * (1 + rp).cumprod()
            # base 100 no pregão anterior ao primeiro retorno do período (no período inteiro, o 1º preço da janela)
            k = r.index.get_loc(rp.index[0])
            inicio = r.index[k - 1] if k > 0 else _inicio_da_janela()
            nivel = pd.concat([pd.Series([100.0], index=[inicio]), nivel])
            linha = {"id": lid, "nome": rotulos[lid], "metricas": _metricas(rp, cdi), "base100": _serie_json(nivel)}
            if lid == "carteira":
                linha["queda"] = _serie_json(100 * (nivel / nivel.cummax() - 1))
            linhas.append(linha)
        periodos.append({"id": pid, "nome": nome, "inicio": inicio.date().isoformat(), "fim": r.index[-1].date().isoformat(), "linhas": linhas})

    anos = []
    for ano, grupo in r.groupby(r.index.year):
        linha = {"ano": int(ano), "parcial": bool(grupo.index[-1] < pd.Timestamp(f"{ano}-12-20") or grupo.index[0] > pd.Timestamp(f"{ano}-01-10"))}
        for lid, rp in linhas_ret.items():
            linha[lid] = round(float(np.prod(1 + rp.loc[grupo.index].to_numpy()) - 1), 6)
        anos.append(linha)

    contribuicao = []
    for a in ativos:
        w = float(w_cliente[a])
        if w <= 0.0005:
            continue
        ra = r[a]
        contribuicao.append({
            "ativo": a,
            "classe": CLASSE_DA_SERIE[a][0],
            "peso": round(w, 4),
            "retorno_anualizado": round(float((np.prod(1 + ra.to_numpy())) ** (P / len(ra)) - 1), 6),
            "volatilidade": round(float(ra.std(ddof=1) * np.sqrt(P)), 6),
            # contribuição ao retorno médio anual da carteira (aritmético): peso × retorno médio anual do ativo
            "contribuicao": round(w * float(ra.mean() * P), 6),
        })
    contribuicao.sort(key=lambda c: -c["contribuicao"])

    # painel de risco: vol de 12 meses contra a faixa do perfil (mesma regra da nuvem) e queda desde o pico
    inf, sup = regimes()[perfil_id]
    rf = float(preparar_mercado().rf)
    risco = {
        "regime": {"inf": inf, "sup": None if np.isinf(sup) else sup},
        "alvo": {"vol": PERFIS[perfil_id].vol_esperada, "retorno": round(rf + PERFIS[perfil_id].target_cdi_mais, 6)},
        "vol12": {lid: _vol12(rp) for lid, rp in linhas_ret.items() if lid not in ("cdi", "ibov")},
        "queda": {lid: _queda(rp) for lid, rp in linhas_ret.items() if lid in ("carteira", "sugerida")},
    }

    return {
        "metodo": "Pesos de hoje, rebalanceados todo pregão, sobre os retornos diários da base (IDA IPCA com gross-up ÷ 0,85). "
                  "É o histórico que esta carteira teria tido, não o que o cliente teve.",
        "janela": {"inicio": r.index[0].date().isoformat(), "fim": r.index[-1].date().isoformat()},
        "perfil": perfil_id,
        "sugerida": None if not sugerida else {
            "perfil": perfil_id, "pesos": sugerida["pesos"], "classes": _classes(sugerida["pesos"]),
            "fracao_no_regime": sugerida["fracao_no_regime"],
        },
        "periodos": periodos,
        "anos": anos,
        "contribuicao": contribuicao,
        "risco": risco,
    }
