"""Estresse dos pesos de uma carteira informada (SPEC §4.3, ADR 0007).

O gestor informa uma carteira (um peso por ativo, somando 1). O motor sacode esses pesos
com ruído aditivo normal, trunca em zero (sem venda a descoberto) e renormaliza para somar
1. Cada carteira sorteada vira um ponto no plano risco × retorno. Ativos com peso zero na
carteira informada ficam fora do sorteio: o estresse é sobre o que a carteira tem.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from montecarlo.entrada import (
    MAX_N,
    validar_pesos,
    validar_inteiro,
    validar_mu_cov_rf,
    validar_numero_de_ativos,
    validar_positivo,
    validar_semente,
)
from montecarlo.erros import MotorErro
from montecarlo.motor import COLUNAS_METRICAS, metricas_carteiras

AMPLITUDE_MAXIMA = 1.0  # 100 p.p.: acima disso o ruído não tem leitura
PERCENTIS = (5, 50, 95)


def projetar_nos_pisos(W: np.ndarray, pisos: np.ndarray) -> np.ndarray:
    """Leva cada linha de W para {wᵢ ≥ pisoᵢ, Σw = 1}: o mesmo conjunto da fronteira (ADR 0008).

    O que está abaixo do piso sobe até ele; o excesso acima dos pisos é reescalado para a
    soma fechar em 1. Linhas sem excesso (tudo no piso) repartem a sobra por igual entre os
    ativos com piso > 0.
    """
    piso = np.asarray(pisos, dtype=float)
    livre = 1.0 - piso.sum()
    if livre < -1e-12:
        raise MotorErro(
            f"A soma dos pisos ({piso.sum():.4f}) passa de 1.",
            code="entrada_invalida",
            details={"campo": "pisos"},
        )
    excesso = np.maximum(W - piso, 0.0)
    soma = excesso.sum(axis=1, keepdims=True)
    com_piso = (piso > 0).sum()
    reparte = np.where(piso > 0, 1.0 / max(com_piso, 1), 0.0)
    escalado = np.where(soma > 0, excesso * (livre / np.where(soma > 0, soma, 1.0)), reparte * livre)
    return piso + escalado


def estressar_carteira(
    pesos_base: pd.Series,
    mu: pd.Series,
    cov: pd.DataFrame,
    rf: float,
    n: int = 10_000,
    amplitude: float = 0.05,
    semente: int | None = 42,
    pisos=None,
) -> pd.DataFrame:
    """Sorteia `n` variações da carteira informada e calcula as métricas de cada uma.

    Para cada carteira sorteada: wᵢ = max(w₀ᵢ + εᵢ, 0), com εᵢ ~ N(0, amplitude²) independente
    por ativo, só nos ativos com w₀ᵢ > 0; depois w é dividido pela soma. Se todos os pesos
    forem truncados a zero (só acontece com amplitude muito maior que os pesos), a carteira
    sorteada volta a ser w₀. Com `pisos`, cada variação é levada para {wᵢ ≥ pisoᵢ, Σw = 1},
    o mesmo conjunto em que a fronteira é calculada (ADR 0008).

    Parameters
    ----------
    pesos_base :
        Carteira informada: um peso por ativo, na ordem de `mu`, ≥ 0, somando 1.
    mu, cov, rf :
        Retorno esperado anual por ativo, covariância anual e taxa livre de risco anual.
    n :
        Número de carteiras (1 a 200.000). Padrão 10.000.
    amplitude :
        Desvio-padrão do ruído em unidades de peso (0,05 = 5 pontos percentuais). Entre 0 e 1.
    semente :
        Semente de `numpy.random.default_rng`. Padrão 42; `None` sorteia sem semente.
    pisos :
        Piso por ativo (array na ordem de `mu`, decimal) aplicado às variações, ou `None`.

    Returns
    -------
    pd.DataFrame
        Mesmo formato de `simular_carteiras`: `retorno`, `volatilidade`, `sharpe` e um peso por
        ativo, na ordem de `mu`. Valores anuais em decimal.

    Raises
    ------
    MotorErro
        `pesos_invalidos` (pesos fora do contrato), `ativos_fora_do_limite` (menos de 2 ou
        mais de 20 ativos com peso > 0), `entrada_invalida` (n, amplitude ou semente fora do
        limite), além dos erros de `validar_mu_cov_rf`.
    """
    validar_mu_cov_rf(mu, cov, rf)
    w0 = validar_pesos(pesos_base, mu)
    ativos_com_peso = w0 > 0
    validar_numero_de_ativos(int(ativos_com_peso.sum()))
    total = validar_inteiro(n, "n", 1, MAX_N)
    amp = validar_positivo(amplitude, "amplitude")
    if amp > AMPLITUDE_MAXIMA:
        raise MotorErro(
            f"amplitude precisa ser no máximo {AMPLITUDE_MAXIMA} (100 p.p.) e recebi {amplitude!r}.",
            code="entrada_invalida",
            details={"campo": "amplitude", "maximo": AMPLITUDE_MAXIMA},
        )
    s = validar_semente(semente)

    rng = np.random.default_rng(s)
    ruido = rng.normal(0.0, amp, size=(total, len(w0))) * ativos_com_peso
    W = np.maximum(w0 + ruido, 0.0)
    somas = W.sum(axis=1, keepdims=True)
    vazias = somas.ravel() <= 0.0
    if vazias.any():
        W[vazias] = w0
        somas[vazias] = 1.0
    W = W / somas
    if pisos is not None:
        W = projetar_nos_pisos(W, np.asarray(pisos, dtype=float))

    retorno, volatilidade, sharpe = metricas_carteiras(
        W, mu.to_numpy(dtype=float), cov.to_numpy(dtype=float), float(rf)
    )
    ativos = [str(c) for c in mu.index]
    dados: dict[str, np.ndarray] = {
        "retorno": retorno,
        "volatilidade": volatilidade,
        "sharpe": sharpe,
    }
    for i, ativo in enumerate(ativos):
        dados[ativo] = W[:, i]
    return pd.DataFrame(dados, columns=[*COLUNAS_METRICAS, *ativos])


@dataclass(frozen=True)
class ResumoEstresse:
    """Leitura numérica do estresse: a carteira informada e o que o sorteio fez com ela.

    Attributes
    ----------
    base :
        `retorno`, `volatilidade` e `sharpe` da carteira informada.
    percentis :
        Linhas `p5`, `p50`, `p95`; colunas `retorno`, `volatilidade`, `sharpe` das sorteadas.
    frac_sharpe_maior, frac_domina :
        Fração das sorteadas com Sharpe maior que a informada, e com menos risco e mais
        retorno ao mesmo tempo.
    frac_pesos_zerados :
        Fração dos pesos (entre os ativos com w₀ > 0) truncados a zero pelo ruído. Com
        `pisos` ligados na nuvem é sempre 0: nada fica abaixo do piso.
    frac_pesos_no_piso :
        Fração dos pesos (entre os ativos com piso > 0) que ficaram exatamente no piso
        (wᵢ ≤ pisoᵢ + 1e-12). É o efeito colateral da projeção da ADR 0008: com o piso
        ligado nada é truncado em zero, mas a parte do ruído que levaria o peso abaixo do
        piso se acumula nele. Sem pisos é 0.
    desvio_medio_pesos :
        Média de |wᵢ − w₀ᵢ| sobre as carteiras e os ativos com w₀ > 0, em unidades de peso.
    media_pesos :
        Peso médio sorteado por ativo. Difere de w₀ por causa do truncamento (ADR 0007).
    """

    base: pd.Series
    percentis: pd.DataFrame
    frac_sharpe_maior: float
    frac_domina: float
    frac_pesos_zerados: float
    frac_pesos_no_piso: float
    desvio_medio_pesos: float
    media_pesos: pd.Series


def resumo_estresse(
    nuvem: pd.DataFrame,
    pesos_base: pd.Series,
    mu: pd.Series,
    cov: pd.DataFrame,
    rf: float,
    pisos=None,
) -> ResumoEstresse:
    """Resume a nuvem de estresse em relação à carteira informada.

    `pisos` (array na ordem de `mu`, ou `None`) é o mesmo piso passado a `estressar_carteira`;
    só serve para medir `frac_pesos_no_piso`. Sem ele, esse campo é 0.
    """
    validar_mu_cov_rf(mu, cov, rf)
    w0 = validar_pesos(pesos_base, mu)
    r, v, s = metricas_carteiras(
        w0[None, :], mu.to_numpy(dtype=float), cov.to_numpy(dtype=float), float(rf)
    )
    base = pd.Series({"retorno": float(r[0]), "volatilidade": float(v[0]), "sharpe": float(s[0])})
    ativos = [str(a) for a in mu.index]
    W = nuvem[ativos].to_numpy(dtype=float)
    com_peso = w0 > 0
    percentis = pd.DataFrame(
        {
            c: np.nanpercentile(nuvem[c].to_numpy(dtype=float), PERCENTIS)
            for c in COLUNAS_METRICAS
        },
        index=[f"p{p}" for p in PERCENTIS],
    )
    no_piso = 0.0
    if pisos is not None:
        piso = np.asarray(pisos, dtype=float)
        if piso.shape != w0.shape:
            raise MotorErro(
                f"pisos precisa ter um valor por ativo ({len(w0)}) e recebi {piso.shape}.",
                code="entrada_invalida",
                details={"campo": "pisos"},
            )
        com_piso = piso > 0
        if com_piso.any():
            no_piso = float((W[:, com_piso] <= piso[com_piso] + 1e-12).mean())
    return ResumoEstresse(
        base=base,
        percentis=percentis,
        frac_sharpe_maior=float(np.nanmean(nuvem["sharpe"].to_numpy() > base["sharpe"])),
        frac_domina=float(
            ((nuvem["volatilidade"] < base["volatilidade"]) & (nuvem["retorno"] > base["retorno"])).mean()
        ),
        frac_pesos_zerados=float((W[:, com_peso] == 0.0).mean()) if com_peso.any() else 0.0,
        frac_pesos_no_piso=no_piso,
        desvio_medio_pesos=float(np.abs(W[:, com_peso] - w0[com_peso]).mean()) if com_peso.any() else 0.0,
        media_pesos=pd.Series(W.mean(axis=0), index=mu.index),
    )
