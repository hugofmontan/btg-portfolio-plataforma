"""Tabelas comparativas do otimizador (SPEC §4.8)."""

from __future__ import annotations

import pandas as pd

from otimizador.erros import OtimizadorErro
from otimizador.otimizacao import ResultadoOtimizacao

COLUNAS_TABELA = ("Variância mínima", "Máximo Sharpe", "Pesos iguais")


def tabela_comparativa(resultado: ResultadoOtimizacao) -> pd.DataFrame:
    """Monta a tabela lado a lado das carteiras ótimas e da referência de pesos iguais.

    As linhas trazem primeiro o peso de cada classe de ativo (na ordem de
    `resultado.ativos`) e depois `Retorno`, `Volatilidade` e `Sharpe`. Todos os valores
    saem em decimal (0,647 = 64,7%); a formatação em percentual fica para o notebook.

    Parameters
    ----------
    resultado :
        Saída de `otimizar()`.

    Returns
    -------
    pd.DataFrame
        Colunas `Variância mínima`, `Máximo Sharpe` e `Pesos iguais`.

    Raises
    ------
    OtimizadorErro
        `entrada_invalida` se `resultado` não for um `ResultadoOtimizacao`.
    """
    if not isinstance(resultado, ResultadoOtimizacao):
        raise OtimizadorErro(
            "resultado precisa ser uma saída válida de `otimizar()`.",
            code="entrada_invalida",
            details={"campo": "resultado"},
        )

    carteiras = {
        "Variância mínima": resultado.variancia_minima,
        "Máximo Sharpe": resultado.maximo_sharpe,
        "Pesos iguais": resultado.pesos_iguais,
    }
    ativos = list(resultado.ativos)
    linhas = [*ativos, "Retorno", "Volatilidade", "Sharpe"]

    dados: dict[str, list[float]] = {}
    for coluna, carteira in carteiras.items():
        valores = [float(carteira.pesos[ativo]) for ativo in ativos]
        valores.extend([float(carteira.retorno), float(carteira.volatilidade), float(carteira.sharpe)])
        dados[coluna] = valores

    return pd.DataFrame(dados, index=linhas)
