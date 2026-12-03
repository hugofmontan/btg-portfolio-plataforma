"""Carga da base de dados do parceiro (SPEC §4.1, ADR 0001).

A base `Base Dados Inteli.xlsx` (dados Bloomberg) tem uma linha por dia útil, inclusive nos
feriados da B3, em que repete o preço do dia anterior. Aqui ficam só os pregões da B3, pelo
mesmo calendário oficial que o Coletor da Sprint 1 usa; senão cada feriado viraria um dia de
retorno zero e puxaria μ e σ para baixo.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from market_data_pipeline.calendars import B3_SUFFIX, expected_sessions
from otimizador.erros import OtimizadorErro

# Base versionada dentro do módulo: nenhuma etapa usa a rede.
CAMINHO_BASE = Path(__file__).resolve().parent.parent / "data" / "base_dados_inteli.xlsx"

# As 7 classes de ativo otimizadas, nessa ordem (SPEC §4.1). IMA-B e BRL ficam fora.
CLASSES = ("IRF-M", "IMA-B5", "IMA-B5+", "IHFA", "IBOV", "S&P BRL", "BTG ALPHA")
# Taxa livre de risco: fica à parte, fora da otimização.
CDI = "CDI"

# Janela de preços (ADR 0001): começa no primeiro dia do S&P BRL e termina antes de IHFA e
# BTG ALPHA ficarem com valor parado na base.
INICIO_JANELA = "2015-01-30"
FIM_JANELA = "2026-10-30"

# Layout da aba "Valores", em números de linha do Excel (a primeira linha é 1).
ABA = "Valores"
LINHA_NOMES = 3  # CDI, IRF-M, IMA-B5, ...
LINHA_DADOS = 7  # primeira data; a data fica na coluna A
VAZIO_BLOOMBERG = "#N/A N/A"


@dataclass(frozen=True)
class BaseCarregada:
    """Retornos diários prontos para o `analyze()` da Sprint 2 e para o otimizador.

    Attributes
    ----------
    retornos :
        DataFrame com uma coluna por classe, na ordem de `CLASSES`, e índice de pregões da
        B3. Retornos simples em decimal (0,01 = 1%).
    cdi :
        Series de retornos diários do CDI, nas mesmas datas de `retornos`.
    """

    retornos: pd.DataFrame
    cdi: pd.Series


def carregar_base(caminho: str | Path | None = None) -> BaseCarregada:
    """Lê a base do parceiro e devolve os retornos diários das 7 classes e do CDI.

    Passos: lê a aba "Valores", guarda as 7 classes e o CDI, corta os preços na janela de
    30/01/2015 a 30/10/2026, mantém só os pregões da B3 e calcula Pₜ ÷ Pₜ₋₁ − 1. A primeira
    data da janela só serve de preço inicial e não tem retorno.

    Parameters
    ----------
    caminho :
        Caminho da planilha. Sem argumento, usa a base versionada em `data/`.

    Returns
    -------
    BaseCarregada
        `retornos` (7 classes) e `cdi`, nas mesmas datas.

    Raises
    ------
    OtimizadorErro
        Com `code` em: base_nao_encontrada (arquivo inexistente ou sem a aba "Valores"),
        ativo_ausente (falta alguma das 7 classes ou o CDI).
    """
    precos = _ler_precos(Path(caminho) if caminho is not None else CAMINHO_BASE)
    precos = precos.loc[INICIO_JANELA:FIM_JANELA]

    # O Coletor escolhe o calendário pelo sufixo do ticker: ".SA" é a B3.
    pregoes = expected_sessions(B3_SUFFIX, INICIO_JANELA, FIM_JANELA)
    precos = precos[precos.index.isin(pregoes)]

    retornos = (precos / precos.shift(1) - 1).iloc[1:]
    return BaseCarregada(retornos=retornos[list(CLASSES)], cdi=retornos[CDI])


def _ler_precos(caminho: Path) -> pd.DataFrame:
    """Preços da aba "Valores": uma coluna por série, índice de datas, vazio como NaN."""
    if not caminho.is_file():
        raise OtimizadorErro(
            f"Base não encontrada em {caminho}. Sem argumento, `carregar_base()` usa a base "
            "versionada em data/base_dados_inteli.xlsx.",
            code="base_nao_encontrada",
            details={"caminho": str(caminho)},
        )
    with pd.ExcelFile(caminho) as planilha:
        if ABA not in planilha.sheet_names:
            raise OtimizadorErro(
                f'A planilha {caminho.name} não tem a aba "{ABA}"; abas encontradas: '
                f"{planilha.sheet_names}.",
                code="base_nao_encontrada",
                details={"caminho": str(caminho), "abas": planilha.sheet_names},
            )
        bruto = pd.read_excel(planilha, sheet_name=ABA, header=None, na_values=[VAZIO_BLOOMBERG])

    nomes = [str(n).strip() for n in bruto.iloc[LINHA_NOMES - 1, 1:]]
    faltando = [s for s in (*CLASSES, CDI) if s not in nomes]
    if faltando:
        raise OtimizadorErro(
            f"Faltam na base as séries {faltando}. A linha {LINHA_NOMES} da aba \"{ABA}\" precisa "
            f"ter as 7 classes {list(CLASSES)} e o {CDI}.",
            code="ativo_ausente",
            details={"faltando": faltando, "encontrados": nomes},
        )

    dados = bruto.iloc[LINHA_DADOS - 1 :]
    precos = dados.iloc[:, 1:].astype(float)
    precos.columns = nomes
    precos.index = pd.DatetimeIndex(pd.to_datetime(dados.iloc[:, 0]), name="data")
    return precos[[CDI, *CLASSES]].sort_index()
