"""Carga da base do parceiro, janela de análise e retornos por período (SPEC §4.1, ADR 0001).

A base `Base Dados Inteli.xlsx` (dados Bloomberg) tem uma linha por dia útil, inclusive nos
feriados da B3, em que repete o preço do dia anterior. Aqui ficam só os pregões da B3, pelo
mesmo calendário oficial que o Coletor da Sprint 1 usa; senão cada feriado viraria um dia de
retorno zero e puxaria μ e σ para baixo.

A janela de análise não é digitada: `janela_completa()` a deriva da completude dos dados,
do primeiro pregão em que todas as séries simuláveis têm preço até o último em que todas
ainda têm valor novo (depois disso a base só repete o último preço).

Revisão 26/11/2026: o parceiro mandou a base com 12 séries (as 10 da S3 mais IDA IPCA e
IDA DI, crédito privado) e a tabela de classes dele. Decisão do responsável: todas as 12
entram na simulação (`NAO_SIMULAVEIS` vazio; IHFA e IRF-M voltam). Regra tributária do BTG:
o IDA IPCA é composto de ativos isentos, e para comparar na mesma base o retorno dele é
dividido por 0,85 (`GROSS_UP`, aplicado em `retornos_periodo`).
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from market_data_pipeline.calendars import B3_SUFFIX, expected_sessions
from montecarlo.erros import MotorErro

# Base versionada dentro do módulo: nenhuma etapa usa a rede.
CAMINHO_BASE = Path(__file__).resolve().parent.parent / "data" / "base_dados_inteli.xlsx"

# As 12 séries da base de 26/11/2026, na ordem das colunas (SPEC §4.1). Todas aparecem na tela
# de performance. Classe de cada uma pela tabela do BTG: ver `montecarlo/perfis.py::CLASSE_DA_SERIE`.
SERIES = (
    "CDI", "IRF-M", "IMA-B5", "IMA-B", "IMA-B5+", "IHFA", "IBOV", "S&P BRL", "BTG ALPHA", "BRL",
    "IDA IPCA", "IDA DI",
)
# Séries da base que ficam fora do sorteio e da fronteira (só referência na performance).
# Revisão 26/11/2026: vazio por decisão do responsável ("tudo"): o IHFA volta como classe
# Retorno absoluto e o IRF-M como Renda fixa pré-fixado. Na S3 (18/11/2026) os dois ficavam
# fora: o IHFA por ser índice de fundos de terceiros e o IRF-M por ter 0% estratégico nos
# perfis do BTG (ADR 0001). O mecanismo continua aqui, para a próxima exclusão.
NAO_SIMULAVEIS: tuple[str, ...] = ()
# As séries que entram na simulação, na ordem de `SERIES` (hoje, as 12).
SIMULAVEIS = tuple(s for s in SERIES if s not in NAO_SIMULAVEIS)
TICKERS = {
    "CDI": "BZACCETP Index",
    "IRF-M": "BZRFIRFM Index",
    "IMA-B5": "BZRFIMB5 Index",
    "IMA-B": "BZRFIMAB Index",
    "IMA-B5+": "BZRFIB5+ Index",
    "IHFA": "IHFAIHFA Index",
    "IBOV": "IBOV Index",
    "S&P BRL": "SPXFQBT Index",
    "BTG ALPHA": "BTGPALP BZ Equity",
    "BRL": "USDBRL Curncy",
    "IDA IPCA": "IDADINF Index",
    "IDA DI": "IDADDI Index",
}
# Papel de cada série na plataforma: o CDI é classe (Pós-fixado) e taxa livre de risco; o
# BTG ALPHA é um fundo de ações (FIA) de gestão ativa do BTG, classe Renda variável Brasil
# (confirmado pelo responsável em 18/11/2026; não é o FOF). `referencia` só para o que estiver
# em `NAO_SIMULAVEIS` (hoje, nenhuma).
PAPEL = {s: "classe" for s in SERIES} | {"CDI": "classe_e_rf", "BTG ALPHA": "fia"} | {s: "referencia" for s in NAO_SIMULAVEIS}
CDI = "CDI"
FIA = "BTG ALPHA"
# Gross-up tributário (instrução do BTG, 26/11/2026): o IDA IPCA é composto de ativos isentos de
# IR; para comparar com as séries tributadas, o retorno diário dele é dividido por 0,85
# (equivalente bruto a 15% de IR). Vale só para os retornos de `retornos_periodo`, não para os
# preços da performance. Série → divisor.
GROSS_UP: dict[str, float] = {"IDA IPCA": 0.85}

# Layout da aba "Valores", em números de linha do Excel (a primeira linha é 1).
ABA = "Valores"
LINHA_NOMES = 3  # CDI, IRF-M, IMA-B5, ...
LINHA_DADOS = 7  # primeira data; a data fica na coluna A
VAZIO_BLOOMBERG = "#N/A N/A"


def carregar_precos(caminho: str | Path | None = None) -> pd.DataFrame:
    """Lê a base do parceiro e devolve os preços diários das 12 séries nos pregões da B3.

    Parameters
    ----------
    caminho :
        Caminho da planilha. Sem argumento, usa a base versionada em `data/`.

    Returns
    -------
    pd.DataFrame
        Uma coluna por série, na ordem de `SERIES`; índice de pregões da B3 do primeiro ao
        último dia da base; NaN antes do início de cada série.

    Raises
    ------
    MotorErro
        `base_nao_encontrada` (arquivo inexistente ou sem a aba "Valores") ou
        `serie_ausente` (falta alguma das 12 séries).
    """
    precos = _ler_precos(Path(caminho) if caminho is not None else CAMINHO_BASE)
    # O Coletor escolhe o calendário pelo sufixo do ticker: ".SA" é a B3.
    pregoes = expected_sessions(B3_SUFFIX, precos.index[0], precos.index[-1])
    return precos[precos.index.isin(pregoes)]


def janela_completa(
    precos: pd.DataFrame, ativos: list[str] | tuple[str, ...] | None = None
) -> tuple[pd.Timestamp, pd.Timestamp]:
    """Janela em que todas as séries pedidas têm dados completos.

    Começa no primeiro pregão em que todas têm preço (a série que começa mais tarde manda)
    e termina no último pregão em que todas ainda têm valor novo (a série que para de ser
    atualizada primeiro manda). Padrão: as séries simuláveis.

    Raises
    ------
    MotorErro
        `entrada_invalida` se a janela resultante não tiver pelo menos 2 pregões.
    """
    colunas = conferir_ativos(ativos, universo=SERIES) if ativos is not None else list(SIMULAVEIS)
    p = precos[colunas]
    inicio = max(p[c].first_valid_index() for c in colunas)
    fim = ultimo_valor_novo(p).min()
    if inicio is None or fim is None or inicio >= fim:
        raise MotorErro(
            f"Não há janela com dados completos para {colunas} (início {inicio}, fim {fim}).",
            code="entrada_invalida",
            details={"campo": "janela", "ativos": colunas},
        )
    return pd.Timestamp(inicio), pd.Timestamp(fim)


def retornos_periodo(
    precos: pd.DataFrame,
    inicio: str | pd.Timestamp,
    fim: str | pd.Timestamp,
    ativos: list[str] | None = None,
) -> pd.DataFrame:
    """Retornos simples diários (Pₜ ÷ Pₜ₋₁ − 1) do período, só dos ativos pedidos, sem NaN.

    Uma série que começa depois de `inicio` corta o início do período para todas: o
    DataFrame começa no primeiro pregão em que todas as séries pedidas têm preço. A primeira
    data do período só serve de preço inicial e não tem retorno.

    Gross-up (BTG, 26/11/2026): o retorno das séries em `GROSS_UP` é dividido pelo divisor
    delas (IDA IPCA ÷ 0,85), porque são compostas de ativos isentos de IR e, sem isso, ficariam
    em base líquida ao lado de séries em base bruta. Só aqui, nos retornos; os preços (e a
    tela de performance) seguem como vieram da base.

    Parameters
    ----------
    precos :
        Saída de `carregar_precos()`.
    inicio, fim :
        Datas (AAAA-MM-DD ou Timestamp), inclusivas.
    ativos :
        Séries a manter, na ordem pedida. Sem argumento, as de `SIMULAVEIS`.

    Raises
    ------
    MotorErro
        `ativo_desconhecido` (série fora da base), `ativo_nao_simulavel` (série em
        `NAO_SIMULAVEIS`) ou `entrada_invalida` (ativo repetido, lista malformada ou período
        sem retornos).
    """
    colunas = conferir_ativos(ativos) if ativos is not None else list(SIMULAVEIS)
    janela = precos.loc[_data(inicio) : _data(fim), colunas].dropna()
    retornos = (janela / janela.shift(1) - 1).iloc[1:]
    for serie, divisor in GROSS_UP.items():
        if serie in retornos.columns:
            retornos[serie] = retornos[serie] / divisor
    if retornos.empty:
        raise MotorErro(
            f"O período de {_data(inicio)} a {_data(fim)} não tem pregões com preço para {colunas}.",
            code="entrada_invalida",
            details={"campo": "periodo", "inicio": _data(inicio), "fim": _data(fim)},
        )
    return retornos


def ultimo_valor_novo(precos: pd.DataFrame) -> pd.Series:
    """Último pregão em que cada série mudou de valor (depois disso a base só repete o preço)."""
    mudou = precos.diff().ne(0) & precos.notna()
    return pd.Series(
        {c: precos.index[np.flatnonzero(mudou[c].to_numpy())[-1]] for c in precos.columns}
    )


def conferir_ativos(ativos: object, universo: tuple[str, ...] = SIMULAVEIS) -> list[str]:
    """Confere que `ativos` é uma lista de séries do `universo`, sem repetição; devolve a lista.

    Raises
    ------
    MotorErro
        `entrada_invalida` (não é lista de textos, ou repetição), `ativo_desconhecido`
        (fora da base) ou `ativo_nao_simulavel` (está na base, mas fora do universo pedido).
    """
    if not isinstance(ativos, (list, tuple)) or not all(isinstance(a, str) for a in ativos):
        raise MotorErro(
            f"ativos precisa ser uma lista de nomes de séries e recebi {ativos!r}.",
            code="entrada_invalida",
            details={"campo": "ativos"},
        )
    desconhecidos = [a for a in ativos if a not in SERIES]
    if desconhecidos:
        raise MotorErro(
            f"Séries fora da base: {desconhecidos}. As séries disponíveis são {list(SERIES)}.",
            code="ativo_desconhecido",
            details={"desconhecidos": desconhecidos, "disponiveis": list(SERIES)},
        )
    fora = [a for a in ativos if a not in universo]
    if fora:
        raise MotorErro(
            f"Séries que não entram na simulação: {fora}. As simuláveis são {list(universo)}.",
            code="ativo_nao_simulavel",
            details={"nao_simulaveis": fora, "simulaveis": list(universo)},
        )
    if len(set(ativos)) != len(ativos):
        raise MotorErro(
            f"ativos tem repetição: {list(ativos)}.",
            code="entrada_invalida",
            details={"campo": "ativos"},
        )
    return list(ativos)


def _data(d: str | pd.Timestamp) -> str:
    return str(pd.Timestamp(d).date())


def _ler_precos(caminho: Path) -> pd.DataFrame:
    """Preços da aba "Valores": uma coluna por série, índice de datas, vazio como NaN."""
    if not caminho.is_file():
        raise MotorErro(
            f"Base não encontrada em {caminho}. Sem argumento, `carregar_precos()` usa a base "
            "versionada em data/base_dados_inteli.xlsx.",
            code="base_nao_encontrada",
            details={"caminho": str(caminho)},
        )
    with pd.ExcelFile(caminho) as planilha:
        if ABA not in planilha.sheet_names:
            raise MotorErro(
                f'A planilha {caminho.name} não tem a aba "{ABA}"; abas encontradas: '
                f"{planilha.sheet_names}.",
                code="base_nao_encontrada",
                details={"caminho": str(caminho), "abas": planilha.sheet_names},
            )
        bruto = pd.read_excel(planilha, sheet_name=ABA, header=None, na_values=[VAZIO_BLOOMBERG])

    nomes = [str(n).strip() for n in bruto.iloc[LINHA_NOMES - 1, 1:]]
    faltando = [s for s in SERIES if s not in nomes]
    if faltando:
        raise MotorErro(
            f'Faltam na base as séries {faltando}. A linha {LINHA_NOMES} da aba "{ABA}" precisa '
            f"ter as {len(SERIES)} séries {list(SERIES)}.",
            code="serie_ausente",
            details={"faltando": faltando, "encontrados": nomes},
        )
    dados = bruto.iloc[LINHA_DADOS - 1 :]
    precos = dados.iloc[:, 1:].astype(float)
    precos.columns = nomes
    precos.index = pd.DatetimeIndex(pd.to_datetime(dados.iloc[:, 0]), name="data")
    return precos[list(SERIES)].sort_index()
