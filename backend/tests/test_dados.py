import pandas as pd
import pytest

from montecarlo import MotorErro
from montecarlo.dados import (
    GROSS_UP,
    NAO_SIMULAVEIS,
    SERIES,
    SIMULAVEIS,
    carregar_precos,
    conferir_ativos,
    janela_completa,
    retornos_periodo,
    ultimo_valor_novo,
)

INICIO_COMUM = "2015-01-30"  # primeiro pregão do S&P BRL
FIM_COMUM = "2026-11-18"  # último valor novo do IHFA e do BTG ALPHA (base de 26/11/2026)


@pytest.fixture(scope="module")
def precos():
    return carregar_precos()


def test_doze_series_na_ordem_da_base(precos):
    """Base de 26/11/2026: as 10 séries da S3 mais IDA IPCA e IDA DI, na ordem das colunas."""
    assert list(precos.columns) == list(SERIES)
    assert len(SERIES) == 12
    assert SERIES[0] == "CDI" and SERIES[-2:] == ("IDA IPCA", "IDA DI")
    assert precos["IDA IPCA"].first_valid_index() == pd.Timestamp("2015-01-05")
    assert precos["IDA DI"].first_valid_index() == pd.Timestamp("2009-01-02")
    assert precos.index.is_monotonic_increasing and precos.index.is_unique


def test_feriados_da_b3_nao_aparecem(precos):
    for feriado in ("2025-03-03", "2025-03-04", "2025-04-21"):
        assert pd.Timestamp(feriado) not in precos.index


def test_todas_as_doze_series_sao_simulaveis():
    """Revisão 26/11/2026: o universo é a base inteira; IHFA e IRF-M voltam à simulação."""
    assert NAO_SIMULAVEIS == ()
    assert list(SIMULAVEIS) == list(SERIES) and len(SIMULAVEIS) == 12
    assert "IHFA" in SIMULAVEIS and "IRF-M" in SIMULAVEIS
    assert "IDA IPCA" in SIMULAVEIS and "IDA DI" in SIMULAVEIS


def test_janela_completa_derivada_dos_dados(precos):
    inicio, fim = janela_completa(precos)
    assert inicio == pd.Timestamp(INICIO_COMUM)  # S&P BRL começa por último
    assert fim == pd.Timestamp(FIM_COMUM)  # IHFA e BTG ALPHA param de ter valor novo primeiro
    # sem o S&P BRL, o IHFA e o BTG ALPHA, a janela cresce dos dois lados
    i2, f2 = janela_completa(precos, ["CDI", "IBOV", "BRL"])
    assert i2 == pd.Timestamp("2003-09-16") and f2 == pd.Timestamp("2026-11-19")
    # o IDA IPCA começa em 05/01/2015, antes do S&P BRL: não manda no início
    assert janela_completa(precos, ["CDI", "IDA IPCA"])[0] == pd.Timestamp("2015-01-05")


def test_janela_comum_tem_2928_retornos_sem_nan(precos):
    r = retornos_periodo(precos, INICIO_COMUM, FIM_COMUM)
    assert len(r) == 2928
    assert r.index[0] == pd.Timestamp("2015-02-02")
    assert r.index[-1] == pd.Timestamp("2026-11-18")
    assert not r.isna().any().any()
    assert list(r.columns) == list(SIMULAVEIS) and len(r.columns) == 12


def test_gross_up_do_ida_ipca(precos):
    """Revisão 26/11/2026 (BTG): o IDA IPCA é composto de ativos isentos; para comparar na mesma
    base, o retorno diário dele é dividido por 0,85. Só ele; os preços não mudam."""
    assert GROSS_UP == {"IDA IPCA": 0.85}
    r = retornos_periodo(precos, INICIO_COMUM, FIM_COMUM)
    janela = precos.loc[INICIO_COMUM:FIM_COMUM, list(SIMULAVEIS)].dropna()
    bruto = (janela / janela.shift(1) - 1).iloc[1:]
    pd.testing.assert_series_equal(r["IDA IPCA"], bruto["IDA IPCA"] / 0.85)
    for s in SIMULAVEIS:
        if s != "IDA IPCA":
            pd.testing.assert_series_equal(r[s], bruto[s])
    # vale também num subconjunto e com a série fora da primeira posição
    r2 = retornos_periodo(precos, INICIO_COMUM, FIM_COMUM, ["CDI", "IDA IPCA"])
    pd.testing.assert_series_equal(r2["IDA IPCA"], bruto["IDA IPCA"] / 0.85)
    pd.testing.assert_series_equal(r2["CDI"], bruto["CDI"])


def test_subconjunto_de_ativos_na_ordem_pedida(precos):
    r = retornos_periodo(precos, INICIO_COMUM, FIM_COMUM, ["IBOV", "CDI"])
    assert list(r.columns) == ["IBOV", "CDI"]


def test_serie_que_comeca_depois_corta_o_inicio(precos):
    r = retornos_periodo(precos, "2010-01-04", "2016-12-30", ["S&P BRL", "IBOV"])
    assert r.index[0] == pd.Timestamp("2015-02-02")


def test_ultimo_valor_novo(precos):
    u = ultimo_valor_novo(precos)
    assert u["IHFA"] == pd.Timestamp("2026-11-18")
    assert u["BTG ALPHA"] == pd.Timestamp("2026-11-18")
    assert u["IBOV"] == pd.Timestamp("2026-11-19")
    assert u["IDA DI"] == pd.Timestamp("2026-11-19")


def test_na_da_bloomberg_vira_nan(precos):
    assert precos["S&P BRL"].loc[:"2015-01-29"].isna().all()
    assert precos["S&P BRL"].loc["2015-01-30":].notna().all()


def test_arquivo_inexistente(tmp_path):
    with pytest.raises(MotorErro) as e:
        carregar_precos(tmp_path / "nada.xlsx")
    assert e.value.code == "base_nao_encontrada"


def test_planilha_sem_a_aba(tmp_path):
    caminho = tmp_path / "x.xlsx"
    pd.DataFrame({"a": [1]}).to_excel(caminho, sheet_name="Outra", index=False)
    with pytest.raises(MotorErro) as e:
        carregar_precos(caminho)
    assert e.value.code == "base_nao_encontrada"


def test_serie_faltando(tmp_path):
    caminho = tmp_path / "x.xlsx"
    linhas = [
        ["Start Date", None], ["End Date", None], [None, "CDI"], [None, "t"], [None, "Last"],
        ["Dates", "PX_LAST"], [pd.Timestamp("2020-01-02"), 1.0], [pd.Timestamp("2020-01-03"), 1.1],
    ]
    pd.DataFrame(linhas).to_excel(caminho, sheet_name="Valores", header=False, index=False)
    with pytest.raises(MotorErro) as e:
        carregar_precos(caminho)
    assert e.value.code == "serie_ausente"
    assert "IBOV" in e.value.details["faltando"]


def test_ativo_desconhecido():
    with pytest.raises(MotorErro) as e:
        conferir_ativos(["IBOV", "PETR4"])
    assert e.value.code == "ativo_desconhecido"


@pytest.mark.parametrize("serie", ["IHFA", "IRF-M", "IDA IPCA", "IDA DI"])
def test_ihfa_irfm_e_idas_entram_na_simulacao(precos, serie):
    """Revisão 26/11/2026: nada da base fica como referência; `ativo_nao_simulavel` só com universo restrito."""
    assert conferir_ativos(["IBOV", serie]) == ["IBOV", serie]
    r = retornos_periodo(precos, INICIO_COMUM, FIM_COMUM, [serie, "CDI"])
    assert list(r.columns) == [serie, "CDI"] and not r.isna().any().any()
    with pytest.raises(MotorErro) as e:
        conferir_ativos([serie], universo=("CDI", "IBOV"))
    assert e.value.code == "ativo_nao_simulavel"


def test_ativo_repetido():
    with pytest.raises(MotorErro) as e:
        conferir_ativos(["IBOV", "IBOV"])
    assert e.value.code == "entrada_invalida"


def test_ativos_nao_e_lista():
    with pytest.raises(MotorErro) as e:
        conferir_ativos("IBOV")
    assert e.value.code == "entrada_invalida"


def test_periodo_sem_pregoes(precos):
    with pytest.raises(MotorErro) as e:
        retornos_periodo(precos, "2030-01-01", "2030-02-01")
    assert e.value.code == "entrada_invalida"


def test_dia_seguinte_ao_segundo_turno_fica_na_base(precos):
    """ADR 0001: 26/10/2026 é mercado, não erro de dado; nenhum dia é removido como outlier."""
    r = retornos_periodo(precos, INICIO_COMUM, FIM_COMUM)
    dia = r.loc["2026-10-26"]
    assert abs(dia["IBOV"] - (-0.1388)) < 5e-4
    assert abs(dia["BTG ALPHA"] - (-0.1679)) < 5e-4
    assert abs(dia["IMA-B5+"] - (-0.0980)) < 5e-4
    assert abs(dia["BRL"] - 0.0876) < 5e-4
    assert abs(dia["IHFA"] - (-0.0387)) < 5e-4
    assert abs(dia["IDA IPCA"] - (-0.0577 / 0.85)) < 6e-4  # já com o gross-up
    # pior dia da janela para o BTG ALPHA e o IMA-B5+
    assert r["BTG ALPHA"].idxmin() == pd.Timestamp("2026-10-26")
    assert r["IMA-B5+"].idxmin() == pd.Timestamp("2026-10-26")
