"""Fronteira eficiente de Markowitz na tela, com piso por ativo selecionado (SPEC §4.12, ADR 0008).

A fronteira não é a borda da nuvem: é a solução do problema de Markowitz, minimizar wᵀΣw para
cada retorno-alvo, com Σw = 1 e pisoᵢ ≤ wᵢ ≤ 1. O piso é a regra do gestor: todo ativo que ele
selecionou fica com alocação mínima (10% por padrão), e é isso que impede a carteira ótima de
virar "100% no melhor ativo". Sem pisos o problema é o do Otimizador do grupo, e os testes
conferem que os números batem com o `otimizar()` dele.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
from scipy.optimize import minimize

from montecarlo.entrada import validar_inteiro, validar_mu_cov_rf
from montecarlo.erros import MotorErro
from montecarlo.motor import COLUNAS_METRICAS

PESO_MINIMO_PADRAO = 0.10
TOLERANCIA = 1e-9


@dataclass(frozen=True)
class Fronteira:
    """Fronteira de Markowitz sobre um conjunto de ativos, com piso por ativo.

    Attributes
    ----------
    pontos :
        Uma linha por retorno-alvo, em ordem crescente de volatilidade: `retorno`,
        `volatilidade`, `sharpe` e um peso por ativo (mesmo formato da nuvem).
    variancia_minima, maximo_sharpe :
        As duas carteiras notáveis, como Series com `retorno`, `volatilidade`, `sharpe` e
        um peso por ativo.
    pisos :
        Piso por ativo usado (Series na ordem de `mu`).
    """

    pontos: pd.DataFrame
    variancia_minima: pd.Series
    maximo_sharpe: pd.Series
    pisos: pd.Series


@dataclass(frozen=True)
class ComparacaoFronteira:
    """Distância da carteira informada até a fronteira, nas duas direções.

    `None` quando a carteira está fora do alcance da fronteira naquela direção.
    """

    retorno_fronteira_mesmo_risco: float | None
    ganho_retorno_mesmo_risco: float | None
    vol_fronteira_mesmo_retorno: float | None
    reducao_vol_mesmo_retorno: float | None


def _pisos(pisos, k: int) -> np.ndarray:
    if pisos is None:
        return np.zeros(k)
    p = np.asarray(pisos, dtype=float).ravel()
    if p.shape != (k,) or not np.isfinite(p).all() or (p < 0).any():
        raise MotorErro(
            f"pisos precisa ter um valor ≥ 0 por ativo ({k}) e recebi {pisos!r}.",
            code="entrada_invalida",
            details={"campo": "pisos"},
        )
    if p.sum() > 1.0 + TOLERANCIA:
        raise MotorErro(
            f"A soma dos pisos ({p.sum():.4f}) passa de 1: nenhuma carteira respeita todos.",
            code="entrada_invalida",
            details={"campo": "pisos", "soma": float(p.sum())},
        )
    return p


def fronteira_markowitz(
    mu: pd.Series,
    cov: pd.DataFrame,
    rf: float,
    n_pontos: int = 50,
    pisos=None,
) -> Fronteira:
    """Calcula a fronteira eficiente por SLSQP, com piso por ativo.

    Parameters
    ----------
    mu, cov, rf :
        Retorno esperado anual, covariância anual e taxa livre de risco anual, como os da
        nuvem (saída de `preparar_mercado`).
    n_pontos :
        Retornos-alvo, da variância mínima ao maior retorno viável com os pisos. Padrão 50.
    pisos :
        Piso por ativo (array na ordem de `mu`, em decimal), ou `None` para zero em todos.
        A soma tem que ser ≤ 1.

    Raises
    ------
    MotorErro
        Os de `validar_mu_cov_rf`; `poucos_ativos` (menos de 2 ativos); `entrada_invalida`
        (pisos fora do contrato ou n_pontos < 2); `sharpe_indefinido` (nenhum ativo rende
        acima de r_f); `nao_convergiu` (o SLSQP não fechou um ponto).
    """
    validar_mu_cov_rf(mu, cov, rf)
    k = len(mu)
    if k < 2:
        raise MotorErro(
            f"A fronteira precisa de pelo menos 2 ativos e recebeu {k}.",
            code="poucos_ativos",
            details={"ativos": k},
        )
    n = validar_inteiro(n_pontos, "n_pontos", 2, 1000)
    piso = _pisos(pisos, k)

    m = mu.to_numpy(dtype=float)
    S = cov.to_numpy(dtype=float)
    ativos = [str(a) for a in mu.index]
    livre = 1.0 - piso.sum()  # o que sobra para distribuir acima dos pisos
    limites = [(float(piso[i]), float(piso[i] + livre)) for i in range(k)]
    soma_um = {"type": "eq", "fun": lambda w: w.sum() - 1.0}
    w0 = piso + livre / k

    def _limpar(w: np.ndarray) -> np.ndarray:
        w = np.maximum(w, piso)
        excesso = w - piso
        return piso + excesso * (livre / excesso.sum()) if excesso.sum() > 0 else piso + livre / k

    def resolver(objetivo, restricoes, nome: str, inicio: np.ndarray) -> np.ndarray:
        res = minimize(
            objetivo, inicio, method="SLSQP", bounds=limites, constraints=restricoes,
            options={"ftol": 1e-12, "maxiter": 1000},
        )
        if not res.success:
            raise MotorErro(
                f"O SLSQP não convergiu em {nome}: {res.message}",
                code="nao_convergiu",
                details={"ponto": nome, "mensagem": str(res.message)},
            )
        return _limpar(res.x)

    def carteira(w: np.ndarray) -> pd.Series:
        ret = float(w @ m)
        vol = float(np.sqrt(max(w @ S @ w, 0.0)))
        sharpe = (ret - float(rf)) / vol if vol > 0 else float("nan")
        return pd.Series({"retorno": ret, "volatilidade": vol, "sharpe": sharpe, **dict(zip(ativos, w))})

    if livre <= TOLERANCIA:
        # Pisos somam 1: só existe uma carteira. A fronteira é esse ponto repetido.
        unica = carteira(piso.copy())
        pontos = pd.DataFrame([unica] * n)[[*COLUNAS_METRICAS, *ativos]].reset_index(drop=True)
        return Fronteira(pontos=pontos, variancia_minima=unica, maximo_sharpe=unica, pisos=pd.Series(piso, index=mu.index))

    w_vm = resolver(lambda w: w @ S @ w, [soma_um], "variância mínima", w0)
    # Maior retorno viável com os pisos: os pisos, mais todo o resto no ativo de maior μ.
    w_max = piso.copy()
    w_max[int(np.argmax(m))] += livre
    if (m <= float(rf)).all():
        raise MotorErro(
            "Nenhum ativo rende acima da taxa livre de risco: o máximo Sharpe não está definido.",
            code="sharpe_indefinido",
            details={"rf": float(rf), "mu_maximo": float(m.max())},
        )

    def menos_sharpe(w: np.ndarray) -> float:
        var = w @ S @ w
        return -(w @ m - float(rf)) / np.sqrt(var) if var > 0 else 0.0

    w_ms = resolver(menos_sharpe, [soma_um], "máximo Sharpe", w0)

    ret_vm, ret_max = float(w_vm @ m), float(w_max @ m)
    alvos = np.linspace(ret_vm, ret_max, n)
    linhas = []
    anterior = w_vm
    for i, alvo in enumerate(alvos):
        if i == n - 1 and ret_max - ret_vm > TOLERANCIA:
            w = w_max
        else:
            w = resolver(
                lambda w: w @ S @ w,
                [soma_um, {"type": "eq", "fun": lambda w, a=alvo: w @ m - a}],
                f"ponto {i + 1} (alvo {alvo:.4%})",
                anterior,
            )
        anterior = w
        linhas.append(carteira(w))
    pontos = (
        pd.DataFrame(linhas)[[*COLUNAS_METRICAS, *ativos]]
        .sort_values("volatilidade", kind="stable")
        .reset_index(drop=True)
    )
    return Fronteira(
        pontos=pontos,
        variancia_minima=carteira(w_vm),
        maximo_sharpe=carteira(w_ms),
        pisos=pd.Series(piso, index=mu.index),
    )


def comparar_com_fronteira(retorno: float, volatilidade: float, fronteira: Fronteira) -> ComparacaoFronteira:
    """Quanto a carteira ganharia de retorno no mesmo risco, e quanto reduziria o risco no mesmo retorno.

    Interpola linearmente entre os pontos da fronteira. Fora do alcance (volatilidade menor
    que a da variância mínima ou maior que a do último ponto; retorno fora da faixa da
    fronteira), devolve `None` naquela direção.
    """
    f = fronteira.pontos
    vol = f["volatilidade"].to_numpy(dtype=float)
    ret = f["retorno"].to_numpy(dtype=float)
    if vol.min() <= volatilidade <= vol.max() and vol.max() - vol.min() > TOLERANCIA:
        ret_f = float(np.interp(volatilidade, vol, ret))
        ganho = ret_f - float(retorno)
    else:
        ret_f = ganho = None
    ordem = np.argsort(ret)
    if ret.min() <= retorno <= ret.max() and ret.max() - ret.min() > TOLERANCIA:
        vol_f = float(np.interp(retorno, ret[ordem], vol[ordem]))
        reducao = float(volatilidade) - vol_f
    else:
        vol_f = reducao = None
    return ComparacaoFronteira(
        retorno_fronteira_mesmo_risco=ret_f,
        ganho_retorno_mesmo_risco=ganho,
        vol_fronteira_mesmo_retorno=vol_f,
        reducao_vol_mesmo_retorno=reducao,
    )
