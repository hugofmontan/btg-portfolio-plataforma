import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from montecarlo.api import app
from montecarlo.dados import SIMULAVEIS
from montecarlo.estresse import estressar_carteira
from montecarlo.mercado import preparar_mercado


@pytest.fixture(scope="module")
def cliente():
    return TestClient(app)


def test_series(cliente):
    r = cliente.get("/series")
    assert r.status_code == 200
    itens = r.json()
    assert len(itens) == 12 and [i["nome"] for i in itens] == list(SIMULAVEIS)
    por_nome = {i["nome"]: i for i in itens}
    assert por_nome["CDI"]["papel"] == "classe_e_rf" and por_nome["CDI"]["simulavel"] is True
    assert por_nome["BTG ALPHA"]["papel"] == "fia"
    # revisão 26/11/2026: IHFA e IRF-M voltam à simulação; IDA IPCA e IDA DI entram
    assert por_nome["IHFA"]["papel"] == "classe" and por_nome["IHFA"]["simulavel"] is True
    assert por_nome["IRF-M"]["papel"] == "classe" and por_nome["IRF-M"]["simulavel"] is True
    assert por_nome["IHFA"]["ultimo_valor_novo"] == "2026-11-18"
    assert por_nome["S&P BRL"]["primeiro_pregao"] == "2015-01-30"
    assert por_nome["IDA IPCA"]["ticker"] == "IDADINF Index" and por_nome["IDA IPCA"]["primeiro_pregao"] == "2015-01-05"
    assert por_nome["IDA DI"]["ticker"] == "IDADDI Index" and por_nome["IDA DI"]["ultimo_pregao"] == "2026-11-19"
    assert sum(i["simulavel"] for i in itens) == 12


def test_janela(cliente):
    r = cliente.get("/janela")
    assert r.status_code == 200
    assert r.json() == {"inicio": "2015-01-30", "fim": "2026-11-18", "ativos": list(SIMULAVEIS)}
    assert len(r.json()["ativos"]) == 12


IGUAIS = {a: 1 / 12 for a in SIMULAVEIS}
MODERADA = {"CDI": 0.35, "IMA-B5": 0.25, "IMA-B5+": 0.10, "IBOV": 0.10, "S&P BRL": 0.15, "BTG ALPHA": 0.05}


def test_monte_carlo_carteira_oficial(cliente):
    """Pesos iguais nas 12 séries com piso de 5%: o piso padrão de 10% degenera com 8,33% por ativo
    (ver `test_monte_carlo_piso_padrao_com_doze_pesos_iguais_degenera`)."""
    r = cliente.post("/monte-carlo", json={"pesos": IGUAIS, "peso_minimo": 0.05})
    assert r.status_code == 200
    d = r.json()
    assert d["parametros"] == {"n": 10_000, "amplitude": 0.05, "semente": 42, "peso_minimo": 0.05}
    assert len(d["nuvem"]["retorno"]) == 10_000
    assert len(d["nuvem"]["pesos"]) == 12 and {"IHFA", "IRF-M", "IDA IPCA", "IDA DI"} <= set(d["nuvem"]["pesos"])
    assert d["janela"] == {"inicio": "2015-01-30", "fim": "2026-11-18"}
    assert abs(sum(d["carteira_base"]["pesos"].values()) - 1) < 1e-9
    assert d["carteira_base"]["sharpe"] < d["melhor_sorteada"]["sharpe"]
    assert set(d["estresse"]["percentis"]["volatilidade"]) == {"p5", "p50", "p95"}
    assert 0 <= d["estresse"]["frac_sharpe_maior"] <= 1
    assert d["borda"]["volatilidade"] == sorted(d["borda"]["volatilidade"])
    assert len(d["ativos_isolados"]) == 12
    assert [i for i in d["ativos_isolados"] if i["papel"] == "fia"][0]["ativo"] == "BTG ALPHA"
    assert d["tempo_ms"] < 10_000
    assert "carteira informada" in d["leitura"]
    assert d["diagnostico"]["pregoes"] == 2928
    # fronteira de Markowitz (ADR 0008) sobre os 12 ativos com peso, piso de 5% em cada um
    assert len(d["fronteira"]["retorno"]) == 50 and len(d["fronteira"]["pesos"]) == 12
    assert d["fronteira"]["pisos"] == {a: 0.05 for a in IGUAIS}
    assert d["fronteira"]["volatilidade"] == sorted(d["fronteira"]["volatilidade"])
    assert abs(d["maximo_sharpe"]["sharpe"] - 0.5474) < 2e-3
    assert min(d["maximo_sharpe"]["pesos"].values()) >= 0.05 - 1e-6
    assert abs(d["comparacao_fronteira"]["ganho_retorno_mesmo_risco"] - 0.0134) < 5e-4
    assert abs(d["comparacao_fronteira"]["reducao_vol_mesmo_retorno"] - 0.0204) < 5e-4
    # a nuvem vive no mesmo conjunto: nenhum peso sorteado abaixo do piso
    assert min(min(v) for v in d["nuvem"]["pesos"].values()) >= 0.05 - 1e-9
    assert d["nuvem"]["sharpe"] and max(s for s in d["nuvem"]["sharpe"] if s is not None) <= d["maximo_sharpe"]["sharpe"] + 1e-6
    assert d["estresse"]["frac_pesos_zerados"] == 0.0
    assert abs(d["estresse"]["frac_pesos_no_piso"] - 0.248) < 5e-3
    # perfis do BTG (ADR 0009)
    assert d["perfil_proximo"]["id"] == "P4"  # 6,02% de vol fica mais perto dos 5,5% do P4
    assert [a["id"] for a in d["alvos_perfis"]] == ["P1", "P2", "P3", "P4", "P5"]
    assert abs(d["classes_da_carteira"]["inflacao"] - 4 / 12) < 1e-9  # IMA-B5, IMA-B, IMA-B5+ e IDA IPCA
    assert abs(d["classes_da_carteira"]["retorno_absoluto"] - 1 / 12) < 1e-9


def test_monte_carlo_piso_padrao_com_doze_pesos_iguais_degenera(cliente):
    """Caso-limite da regra mín(piso, peso) da ADR 0008 na base de 12 séries: pesos iguais (8,33%)
    com o piso padrão de 10% dão piso de 8,33% em todas, somando 100%. A API responde 200 e a
    nuvem e a fronteira são a própria carteira informada."""
    r = cliente.post("/monte-carlo", json={"pesos": IGUAIS, "n": 2000})
    assert r.status_code == 200
    d = r.json()
    assert d["parametros"]["peso_minimo"] == 0.1
    assert all(abs(p - 1 / 12) < 1e-6 for p in d["fronteira"]["pisos"].values())  # a API arredonda a 6 casas
    # a nuvem fica toda no piso (= a carteira informada); a fronteira, com os pisos arredondados
    # (12 x 0,083333 = 0,999996), e uma lasca de 4e-6 em volta dela
    base = d["carteira_base"]
    assert d["estresse"]["frac_pesos_no_piso"] == 1.0 and d["estresse"]["frac_sharpe_maior"] == 0.0
    assert all(abs(v - base["volatilidade"]) < 1e-6 for v in d["fronteira"]["volatilidade"])
    assert abs(d["maximo_sharpe"]["sharpe"] - base["sharpe"]) < 1e-4
    ganho = d["comparacao_fronteira"]["ganho_retorno_mesmo_risco"]
    assert ganho is None or abs(ganho) < 1e-5


def test_monte_carlo_sem_piso_na_fronteira(cliente):
    d = cliente.post("/monte-carlo", json={"pesos": IGUAIS, "n": 100, "peso_minimo": 0.0}).json()
    assert d["fronteira"]["pisos"] == {a: 0.0 for a in IGUAIS}
    assert abs(d["maximo_sharpe"]["sharpe"] - 1.2960) < 2e-3  # 90% IDA DI
    assert d["variancia_minima"]["pesos"]["CDI"] > 0.98
    r = cliente.post("/monte-carlo", json={"pesos": IGUAIS, "n": 100, "peso_minimo": 1.5})
    assert r.status_code == 400 and r.json()["code"] == "entrada_invalida"


def test_piso_respeita_o_peso_informado_quando_menor(cliente):
    d = cliente.post("/monte-carlo", json={"pesos": MODERADA, "n": 200}).json()
    assert d["fronteira"]["pisos"] == {"CDI": 0.1, "IMA-B5": 0.1, "IMA-B5+": 0.1, "IBOV": 0.1, "S&P BRL": 0.1, "BTG ALPHA": 0.05}
    assert min(d["nuvem"]["pesos"]["BTG ALPHA"]) >= 0.05 - 1e-9
    # a carteira informada continua dentro do alcance da fronteira
    assert d["comparacao_fronteira"]["ganho_retorno_mesmo_risco"] is not None


def test_perfis(cliente):
    r = cliente.get("/perfis")
    assert r.status_code == 200
    d = r.json()
    assert [c["id"] for c in d["classes"]] == ["pos_fixado", "inflacao", "pre_fixado", "moedas", "retorno_absoluto", "renda_variavel"]
    assert len(d["series"]) == 12
    classe = {s["serie"]: s["classe"] for s in d["series"]}
    assert classe["BTG ALPHA"] == "renda_variavel" and classe["IDA DI"] == "pos_fixado" and classe["IDA IPCA"] == "inflacao"
    assert all(s["simulavel"] for s in d["series"])
    assert [p["id"] for p in d["perfis"]] == ["P1", "P2", "P3", "P4", "P5"]
    p3 = d["perfis"][2]
    assert p3["target_cdi_mais"] == 0.02 and p3["vol_esperada"] == 0.04
    assert abs(sum(p3["pesos"].values()) - 1) < 1e-9 and p3["pesos"]["BRL"] == 0 and p3["pesos"]["IRF-M"] == 0
    assert p3["pesos"]["IHFA"] == 0.2 and p3["pesos"]["IDA DI"] == 0.2 and p3["pesos"]["IDA IPCA"] == 0.2
    assert abs(d["alvos"][2]["retorno"] - (d["rf"] + 0.02)) < 1e-12


def test_fronteira_so_sobre_os_ativos_com_peso(cliente):
    d = cliente.post("/monte-carlo", json={"pesos": {**MODERADA, "IMA-B": 0.0}, "n": 200}).json()
    assert list(d["fronteira"]["pesos"]) == ["CDI", "IMA-B5", "IMA-B5+", "IBOV", "S&P BRL", "BTG ALPHA"]
    assert "IMA-B" not in d["maximo_sharpe"]["pesos"]


def test_monte_carlo_carteira_com_zeros_so_sorteia_os_ativos_com_peso(cliente):
    d = cliente.post("/monte-carlo", json={"pesos": MODERADA, "amplitude": 0.1, "n": 500}).json()
    assert d["ativos"] == ["CDI", "IMA-B5", "IMA-B5+", "IBOV", "S&P BRL", "BTG ALPHA"]  # ordem canônica
    assert "IMA-B" not in d["nuvem"]["pesos"]


def test_monte_carlo_bate_com_a_funcao(cliente):
    pesos = {"S&P BRL": 0.5, "IBOV": 0.2, "CDI": 0.3}
    d = cliente.post("/monte-carlo", json={"pesos": pesos, "n": 500, "amplitude": 0.08}).json()
    assert d["ativos"] == ["CDI", "IBOV", "S&P BRL"]
    e = preparar_mercado(["CDI", "IBOV", "S&P BRL"])
    nuvem = estressar_carteira(
        pd.Series({"CDI": 0.3, "IBOV": 0.2, "S&P BRL": 0.5}), e.mu, e.cov, e.rf, n=500, amplitude=0.08, pisos=[0.1, 0.1, 0.1]
    )
    np.testing.assert_allclose(d["nuvem"]["sharpe"], nuvem["sharpe"].to_numpy())


def test_monte_carlo_aceita_ihfa_e_irfm(cliente):
    """Revisão 26/11/2026: IHFA e IRF-M voltam à simulação (na S3 davam `ativo_nao_simulavel`)."""
    r = cliente.post("/monte-carlo", json={"pesos": {"IBOV": 0.4, "IHFA": 0.3, "IRF-M": 0.3}, "n": 100})
    assert r.status_code == 200
    assert r.json()["ativos"] == ["IRF-M", "IHFA", "IBOV"]  # ordem canônica da base


def test_monte_carlo_ativo_desconhecido(cliente):
    r = cliente.post("/monte-carlo", json={"pesos": {"IBOV": 0.5, "PETR4": 0.5}})
    assert r.status_code == 404 and r.json()["code"] == "ativo_desconhecido"


def test_monte_carlo_um_ativo_com_peso(cliente):
    r = cliente.post("/monte-carlo", json={"pesos": {"IBOV": 1.0, "CDI": 0.0}})
    assert r.status_code == 400 and r.json()["code"] == "ativos_fora_do_limite"


def test_monte_carlo_pesos_nao_somam_1(cliente):
    r = cliente.post("/monte-carlo", json={"pesos": {"IBOV": 0.7, "CDI": 0.7}})
    assert r.status_code == 400 and r.json()["code"] == "pesos_invalidos"


@pytest.mark.parametrize(
    "corpo",
    [{}, {"pesos": IGUAIS, "n": 0}, {"pesos": IGUAIS, "amplitude": 0}, {"pesos": IGUAIS, "amplitude": 2}, {"pesos": IGUAIS, "semente": -1}, {"pesos": IGUAIS, "n": "dez"}],
)
def test_monte_carlo_parametros_invalidos(cliente, corpo):
    r = cliente.post("/monte-carlo", json=corpo)
    assert r.status_code == 400 and r.json()["code"] == "entrada_invalida"


def test_performance(cliente):
    r = cliente.get("/performance")
    assert r.status_code == 200
    d = r.json()
    assert len(d["metricas"]) == 12
    por = {m["serie"]: m for m in d["metricas"]}
    assert por["IHFA"]["ultimo_valor_novo"] == "2026-11-18"
    assert por["IDA IPCA"]["inicio_efetivo"] == "2015-01-05" and por["IDA DI"]["inicio_efetivo"] == "2009-01-02"
    assert d["base100"]["IBOV"]["valores"][0] == 100.0
    assert len(d["base100"]["IBOV"]["datas"]) <= 600


def test_performance_periodo(cliente):
    r = cliente.get("/performance", params={"inicio": "2010-01-04", "fim": "2016-12-30"})
    por = {m["serie"]: m for m in r.json()["metricas"]}
    assert por["S&P BRL"]["historico_parcial"] is True


def test_performance_data_malformada(cliente):
    r = cliente.get("/performance", params={"inicio": "ontem"})
    assert r.status_code == 400 and r.json()["code"] == "entrada_invalida"


def test_correlacao_e_simetrica_com_diagonal_unitaria(cliente):
    r = cliente.get("/correlacao")
    assert r.status_code == 200
    d = r.json()
    m = d["matriz"]
    assert len(d["ativos"]) == len(m) == len(m[0]) == 12
    for i in range(12):
        assert m[i][i] == 1.0
        for j in range(12):
            assert m[i][j] == m[j][i] and -1 <= m[i][j] <= 1

