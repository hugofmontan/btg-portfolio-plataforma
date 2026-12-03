"""Carteiras do otimizador: métricas, variância mínima global, máximo Sharpe e ponto da
fronteira (SPEC §4.2 e §4.3, ADR 0002).

Fórmulas, para pesos w (um por ativo):

- retorno da carteira: Rp = wᵀμ
- volatilidade da carteira: σp = √(wᵀΣw)
- Índice de Sharpe: (Rp − r_f) ÷ σp

Restrições de toda carteira otimizada: soma dos pesos = 1 e 0 ≤ wᵢ ≤ 1 (sem venda a
descoberto e sem alavancagem).
"""

from __future__ import annotations

from dataclasses import dataclass

import numbers

import numpy as np
import pandas as pd
from scipy.optimize import minimize

from otimizador.entrada import validar_entrada
from otimizador.erros import OtimizadorErro

# Opções passadas ao SLSQP. Vazio = tolerância e limite de iterações padrão do SciPy (ADR 0002).
OPCOES_SLSQP: dict = {}

# Pesos abaixo disso são resíduo numérico do solver (ex.: −1e-17) e viram 0.
PESO_MINIMO = 1e-10


@dataclass(frozen=True)
class Carteira:
    """Uma carteira e as suas métricas anuais.

    Attributes
    ----------
    pesos :
        Series com um peso por ativo, em decimal (0,25 = 25%). Nas carteiras otimizadas,
        soma 1 e todo peso fica entre 0 e 1.
    retorno :
        Retorno esperado anual, Rp = wᵀμ.
    volatilidade :
        Volatilidade anual, σp = √(wᵀΣw).
    sharpe :
        Índice de Sharpe, (Rp − r_f) ÷ σp.
    """

    pesos: pd.Series
    retorno: float
    volatilidade: float
    sharpe: float


def metricas_carteira(pesos: object, mu: pd.Series, cov: pd.DataFrame, rf: float) -> Carteira:
    """Calcula retorno, volatilidade e Sharpe de um vetor de pesos qualquer.

    Parameters
    ----------
    pesos :
        Um peso por ativo, na ordem de `mu`. Pode ser lista, array ou Series; a Series precisa
        ter os mesmos ativos de `mu`, na mesma ordem. Os pesos não são normalizados aqui.
    mu, cov, rf :
        Retorno esperado anual, covariância anual e taxa livre de risco anual
        (ver `validar_entrada`).

    Returns
    -------
    Carteira
        Os pesos (como Series indexada pelos ativos) e as três métricas.

    Raises
    ------
    OtimizadorErro
        Os códigos de `validar_entrada`; entrada_invalida se os pesos não forem números
        finitos, um por ativo; ativos_divergentes se a Series de pesos tiver outros ativos.
    """
    validar_entrada(mu, cov, rf)
    w = _vetor_de_pesos(pesos, mu)
    retorno = float(w @ mu.to_numpy(dtype=float))
    volatilidade = float(np.sqrt(w @ cov.to_numpy(dtype=float) @ w))
    return Carteira(
        pesos=pd.Series(w, index=mu.index, name="peso"),
        retorno=retorno,
        volatilidade=volatilidade,
        sharpe=(retorno - float(rf)) / volatilidade,
    )


def carteira_variancia_minima(mu: pd.Series, cov: pd.DataFrame, rf: float) -> Carteira:
    """Encontra a carteira de menor risco possível, com SLSQP.

    Problema: minimizar σp = √(wᵀΣw), com soma dos pesos = 1 e 0 ≤ wᵢ ≤ 1, partindo de
    pesos iguais (1/n). Minimizamos a volatilidade, e não a variância: as variâncias anuais
    são números muito pequenos (cerca de 0,001), e com a tolerância padrão o solver parava
    antes do mínimo (ADR 0002). A carteira de menor volatilidade é a mesma de menor variância.

    Parameters
    ----------
    mu, cov, rf :
        Retorno esperado anual, covariância anual e taxa livre de risco anual. μ e r_f não
        mudam os pesos; entram só no retorno e no Sharpe da carteira devolvida.

    Returns
    -------
    Carteira
        Pesos somando exatamente 1, todos entre 0 e 1, e as métricas da carteira.

    Raises
    ------
    OtimizadorErro
        Os códigos de `validar_entrada`; nao_convergiu se o SLSQP terminar sem sucesso.
    """
    validar_entrada(mu, cov, rf)
    matriz = cov.to_numpy(dtype=float)

    def volatilidade(w: np.ndarray) -> float:
        return float(np.sqrt(w @ matriz @ w))

    pesos = _resolver_slsqp(volatilidade, len(mu), "variância mínima")
    return metricas_carteira(pesos, mu, cov, rf)


def carteira_maximo_sharpe(mu: pd.Series, cov: pd.DataFrame, rf: float) -> Carteira:
    """Encontra a carteira que paga mais retorno acima do CDI por unidade de risco, com SLSQP.

    Problema: minimizar −(Rp − r_f) ÷ σp, com soma dos pesos = 1 e 0 ≤ wᵢ ≤ 1, partindo de
    pesos iguais (1/n). O SLSQP só minimiza; minimizar o Sharpe com o sinal trocado é o mesmo
    que maximizar o Sharpe (ADR 0002).

    Parameters
    ----------
    mu, cov, rf :
        Retorno esperado anual, covariância anual e taxa livre de risco anual
        (ver `validar_entrada`).

    Returns
    -------
    Carteira
        Pesos somando exatamente 1, todos entre 0 e 1, e as métricas da carteira.

    Raises
    ------
    OtimizadorErro
        Os códigos de `validar_entrada`; sharpe_indefinido se nenhum ativo tiver μ acima de
        r_f; nao_convergiu se o SLSQP terminar sem sucesso.
    """
    validar_entrada(mu, cov, rf)
    # Rp é uma média ponderada dos μ: se nenhum μ passa de r_f, nenhuma carteira passa, e
    # todo Sharpe fica ≤ 0. Não existe "melhor retorno acima do CDI" para recomendar.
    if not (mu > rf).any():
        raise OtimizadorErro(
            f"Nenhum ativo tem retorno esperado acima de r_f ({_br_pct(rf)} a.a.): o maior μ é "
            f"{_br_pct(mu.max())} a.a., de {mu.idxmax()}. Assim nenhuma carteira tem Sharpe "
            "positivo, e não existe carteira de máximo Sharpe para recomendar.",
            code="sharpe_indefinido",
            details={"rf": float(rf), "maior_mu": float(mu.max()), "ativo": str(mu.idxmax())},
        )
    retornos = mu.to_numpy(dtype=float)
    matriz = cov.to_numpy(dtype=float)

    def menos_sharpe(w: np.ndarray) -> float:
        return float(-(w @ retornos - rf) / np.sqrt(w @ matriz @ w))

    pesos = _resolver_slsqp(menos_sharpe, len(mu), "máximo Sharpe")
    return metricas_carteira(pesos, mu, cov, rf)


def ponto_fronteira(mu: pd.Series, cov: pd.DataFrame, rf: float, retorno_alvo: float) -> Carteira:
    """Encontra a carteira de menor risco que tem exatamente o retorno-alvo, com SLSQP.

    Problema: minimizar σp = √(wᵀΣw), com soma dos pesos = 1, Rp = wᵀμ = retorno_alvo e
    0 ≤ wᵢ ≤ 1, partindo de pesos iguais (1/n). É o mesmo problema da variância mínima com uma
    restrição a mais: o retorno fica travado no alvo (ADR 0002). Cada ponto da Fronteira
    Eficiente é um desses problemas (SPEC §4.4).

    Sem venda a descoberto, Rp é uma média ponderada dos μ. Por isso só dá para alcançar
    retornos entre o menor e o maior μ; fora desse intervalo nenhuma carteira serve.

    Parameters
    ----------
    mu, cov, rf :
        Retorno esperado anual, covariância anual e taxa livre de risco anual
        (ver `validar_entrada`). r_f não muda os pesos; entra só no Sharpe.
    retorno_alvo :
        Retorno esperado anual desejado para a carteira, em decimal (0,12 = 12% a.a.).

    Returns
    -------
    Carteira
        Pesos somando exatamente 1, todos entre 0 e 1, com retorno igual ao alvo, e as
        métricas da carteira.

    Raises
    ------
    OtimizadorErro
        Os códigos de `validar_entrada`; entrada_invalida se o alvo não for um número finito;
        alvo_inviavel se o alvo estiver fora de [menor μ, maior μ]; nao_convergiu se o SLSQP
        terminar sem sucesso.
    """
    validar_entrada(mu, cov, rf)
    if (
        not isinstance(retorno_alvo, numbers.Real)
        or isinstance(retorno_alvo, bool)
        or not np.isfinite(retorno_alvo)
    ):
        raise OtimizadorErro(
            f"O retorno-alvo precisa ser um número finito (taxa anual em decimal) e recebi "
            f"{retorno_alvo!r}.",
            code="entrada_invalida",
            details={"campo": "retorno_alvo"},
        )
    alvo = float(retorno_alvo)
    menor, maior = float(mu.min()), float(mu.max())
    if not menor <= alvo <= maior:
        raise OtimizadorErro(
            f"Nenhuma carteira sem venda a descoberto alcança {_br_pct(alvo)} a.a.: o retorno da "
            "carteira é uma média ponderada dos μ e fica entre o menor "
            f"({_br_pct(menor)}, de {mu.idxmin()}) e o maior ({_br_pct(maior)}, de {mu.idxmax()}).",
            code="alvo_inviavel",
            details={"retorno_alvo": alvo, "menor_mu": menor, "maior_mu": maior},
        )
    retornos = mu.to_numpy(dtype=float)
    matriz = cov.to_numpy(dtype=float)

    def volatilidade(w: np.ndarray) -> float:
        return float(np.sqrt(w @ matriz @ w))

    retorno_no_alvo = {"type": "eq", "fun": lambda w: w @ retornos - alvo}
    pesos = _resolver_slsqp(volatilidade, len(mu), "ponto da fronteira", (retorno_no_alvo,))
    return metricas_carteira(pesos, mu, cov, rf)


def _resolver_slsqp(objetivo, n: int, nome: str, restricoes_extras: tuple = ()) -> np.ndarray:
    """Roda o SLSQP com soma = 1 e 0 ≤ wᵢ ≤ 1, partindo de pesos iguais, e limpa os pesos.

    `restricoes_extras` acrescenta restrições no formato do SciPy, como Rp = R* no ponto da
    fronteira.
    """
    resultado = minimize(
        objetivo,
        x0=np.full(n, 1.0 / n),
        method="SLSQP",
        bounds=[(0.0, 1.0)] * n,
        constraints=[{"type": "eq", "fun": lambda w: w.sum() - 1.0}, *restricoes_extras],
        options=OPCOES_SLSQP,
    )
    if not resultado.success:
        raise OtimizadorErro(
            f"O SLSQP não convergiu na carteira de {nome}: {resultado.message} "
            f"(após {resultado.nit} iterações). O módulo não devolve uma carteira incompleta.",
            code="nao_convergiu",
            details={"carteira": nome, "mensagem": str(resultado.message), "iteracoes": int(resultado.nit)},
        )
    return _limpar_pesos(resultado.x)


def _limpar_pesos(pesos: np.ndarray) -> np.ndarray:
    """Zera resíduos numéricos (como −1e-17) e renormaliza para somar exatamente 1."""
    limpos = np.where(pesos < PESO_MINIMO, 0.0, pesos)
    return limpos / limpos.sum()


def _vetor_de_pesos(pesos: object, mu: pd.Series) -> np.ndarray:
    """Converte os pesos num array na ordem de `mu`, recusando formato errado."""
    if isinstance(pesos, pd.Series) and list(pesos.index) != list(mu.index):
        raise OtimizadorErro(
            "Os pesos precisam ter os mesmos ativos de μ, na mesma ordem. "
            f"Pesos: {list(pesos.index)}; μ: {list(mu.index)}.",
            code="ativos_divergentes",
            details={"pesos": list(pesos.index), "mu": list(mu.index)},
        )
    try:
        w = np.asarray(pesos, dtype=float)
    except (TypeError, ValueError):
        raise OtimizadorErro(
            "Os pesos precisam ser números.", code="entrada_invalida", details={"campo": "pesos"}
        ) from None
    if w.shape != (len(mu),) or not np.isfinite(w).all():
        raise OtimizadorErro(
            f"Esperava {len(mu)} pesos finitos, um por ativo de μ, e recebi formato {w.shape}.",
            code="entrada_invalida",
            details={"campo": "pesos", "formato": list(w.shape)},
        )
    return w


def _br_pct(x: float) -> str:
    """Taxa em decimal como porcentagem com 2 casas e vírgula decimal (0,0967 → "9,67%")."""
    return f"{x * 100:.2f}%".replace(".", ",")
