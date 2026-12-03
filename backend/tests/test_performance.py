import numpy as np
import pandas as pd
import pytest

from montecarlo import MotorErro
from montecarlo.dados import SERIES, carregar_precos
from montecarlo.performance import desempenho


@pytest.fixture(scope="module")
def precos():
    return carregar_precos()


def _base_sintetica():
    datas = pd.bdate_range("2024-01-02", periods=5)
    df = pd.DataFrame({s: 100.0 for s in SERIES}, index=datas)
    df["IBOV"] = [100.0, 110.0, 99.0, 120.0, 108.0]
    df["CDI"] = [100.0, 100.04, 100.08, 100.12, 100.16]
    return df


def test_serie_sintetica_conta_a_mao():
    d = desempenho(_base_sintetica())
    m = d.metricas.loc["IBOV"]
    assert abs(m["retorno_acumulado"] - 0.08) < 1e-12
    assert abs(m["drawdown_maximo"] - (-0.10)) < 1e-12
    assert m["n_retornos"] == 4
    assert abs(m["retorno_anualizado"] - (1.08 ** (252 / 4) - 1)) < 1e-9
    r = np.array([0.10, -0.10, 120 / 99 - 1, -0.10])
    assert abs(m["volatilidade"] - r.std(ddof=1) * np.sqrt(252)) < 1e-9
    assert m["papel"] == "classe"
    assert d.metricas.loc["CDI", "papel"] == "classe_e_rf"
    assert d.metricas.loc["BTG ALPHA", "papel"] == "fia"


def test_base100_comeca_em_100_e_reduz(precos):
    d = desempenho(precos, max_pontos=600)
    for s, b in d.base100.items():
        assert b.iloc[0] == 100.0
        assert len(b) <= 600
        p = precos[s].dropna()
        assert b.index[0] == p.index[0] and b.index[-1] == p.index[-1]


def test_historico_parcial(precos):
    d = desempenho(precos, inicio="2010-01-04", fim="2016-12-30")
    m = d.metricas
    assert m.loc["S&P BRL", "inicio_efetivo"] == pd.Timestamp("2015-01-30")
    assert bool(m.loc["S&P BRL", "historico_parcial"]) is True
    assert bool(m.loc["IBOV", "historico_parcial"]) is False


def test_ultimo_valor_novo_e_sharpe(precos):
    d = desempenho(precos)
    assert d.metricas.loc["IHFA", "ultimo_valor_novo"] == pd.Timestamp("2026-11-18")
    assert d.metricas.loc["IDA DI", "ultimo_valor_novo"] == pd.Timestamp("2026-11-19")
    assert d.metricas.loc["IHFA", "papel"] == "classe" and len(d.metricas) == 12
    assert abs(d.metricas.loc["CDI", "sharpe"]) < 1e-9
    assert d.metricas.loc["S&P BRL", "sharpe"] > 0


def test_periodo_curto_demais(precos):
    with pytest.raises(MotorErro) as e:
        desempenho(precos, inicio="2026-11-13", fim="2026-11-13")
    assert e.value.code == "entrada_invalida"
