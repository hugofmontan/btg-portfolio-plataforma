import numpy as np
import pandas as pd
import pytest
from market_data_pipeline.exceptions import PipelineError
from otimizador.otimizacao import otimizar

from montecarlo.estresse import estressar_carteira
from montecarlo.fronteira import comparar_com_fronteira, fronteira_markowitz
from montecarlo.motor import simular_carteiras
from montecarlo.perfis import pisos_por_ativo
from montecarlo.mercado import preparar_mercado


@pytest.fixture(scope="module")
def oficial():
    e = preparar_mercado()
    return e.mu, e.cov, e.rf


@pytest.fixture(scope="module")
def sem_piso(oficial):
    mu, cov, rf = oficial
    return fronteira_markowitz(mu, cov, rf)


# Piso da carteira oficial nos testes e na evidência. Com 12 séries a 8,33% cada, o piso padrão
# da tela (10%) vale mín(10%, 8,33%) = 8,33% em todas e soma 100%: só a carteira informada é
# viável (`test_caso_oficial.py::test_piso_padrao_com_doze_pesos_iguais_deixa_so_a_carteira_informada`).
PISO_OFICIAL = 0.05


@pytest.fixture(scope="module")
def pisos_tela(oficial):
    """Pisos da carteira oficial (8,33% em cada uma das 12): 5% em todas, somando 60%."""
    mu, _, _ = oficial
    return pisos_por_ativo(np.full(len(mu), 1 / len(mu)), PISO_OFICIAL)


@pytest.fixture(scope="module")
def piso_tela(oficial, pisos_tela):
    mu, cov, rf = oficial
    return fronteira_markowitz(mu, cov, rf, pisos=pisos_tela)


def test_cinquenta_pontos_no_formato_da_nuvem(piso_tela, oficial):
    mu, _, _ = oficial
    f = piso_tela.pontos
    assert len(f) == 50
    assert list(f.columns) == ["retorno", "volatilidade", "sharpe", *mu.index]
    assert f["volatilidade"].is_monotonic_increasing
    assert f["retorno"].is_monotonic_increasing
    W = f[list(mu.index)].to_numpy()
    assert (W >= -1e-9).all() and np.allclose(W.sum(axis=1), 1.0, atol=1e-6)
    assert list(piso_tela.pisos.index) == list(mu.index) and (piso_tela.pisos == PISO_OFICIAL).all()


def test_sem_piso_bate_com_o_otimizador_do_grupo(sem_piso, oficial):
    """Sem pisos o problema é o do Otimizador; os números têm que coincidir."""
    mu, cov, rf = oficial
    r = otimizar(mu, cov, rf)
    assert abs(sem_piso.maximo_sharpe["sharpe"] - r.maximo_sharpe.sharpe) < 1e-3
    assert abs(sem_piso.variancia_minima["volatilidade"] - r.variancia_minima.volatilidade) < 1e-5
    f = sem_piso.pontos
    ret_interp = np.interp(r.fronteira["volatilidade"], f["volatilidade"], f["retorno"])
    assert np.abs(ret_interp - r.fronteira["retorno"].to_numpy()).max() < 5e-4
    assert abs(sem_piso.maximo_sharpe["sharpe"] - 1.2960) < 2e-3  # 90% IDA DI: Sharpe isolado 1,08
    assert sem_piso.variancia_minima["CDI"] > 0.98
    assert (sem_piso.pisos == 0).all()


def test_piso_mantem_todos_os_ativos_selecionados(piso_tela, oficial):
    """Regra do gestor (18/11/2026): todo ativo selecionado fica com pelo menos o piso (aqui, 5%)."""
    mu, _, _ = oficial
    ativos = list(mu.index)
    assert piso_tela.pontos[ativos].to_numpy().min() >= PISO_OFICIAL - 1e-6
    assert piso_tela.maximo_sharpe[ativos].min() >= PISO_OFICIAL - 1e-6
    assert piso_tela.variancia_minima[ativos].min() >= PISO_OFICIAL - 1e-6
    # ninguém passa de 45% (5% em cada um dos outros 11)
    assert piso_tela.pontos[ativos].to_numpy().max() <= 0.45 + 1e-6
    # com 5% obrigatórios em bolsa e dólar, a variância mínima sobe de 0,25% para 3,29%
    assert abs(piso_tela.variancia_minima["volatilidade"] - 0.0329) < 5e-4
    assert abs(piso_tela.variancia_minima["CDI"] - 0.33) < 5e-3 and abs(piso_tela.variancia_minima["BRL"] - 0.143) < 5e-3
    ms = piso_tela.maximo_sharpe
    assert abs(ms["sharpe"] - 0.5474) < 2e-3
    assert abs(ms["S&P BRL"] - 0.412) < 2e-3 and abs(ms["BRL"] - 0.088) < 2e-3  # o excedente vai para S&P BRL e dólar
    # o último ponto é o de maior retorno viável: pisos + o resto no ativo de maior μ
    assert abs(piso_tela.pontos["retorno"].max() - 0.1498) < 5e-4


def test_fronteira_domina_a_nuvem_no_mesmo_conjunto(sem_piso, piso_tela, oficial, pisos_tela):
    """A fronteira só domina a nuvem quando as duas vivem no mesmo conjunto viável (ADR 0008)."""
    mu, cov, rf = oficial
    w0 = pd.Series(1 / len(mu), index=mu.index)
    casos = [
        (sem_piso, estressar_carteira(w0, mu, cov, rf, amplitude=0.1)),
        (sem_piso, simular_carteiras(mu, cov, rf, alpha=0.1)),
        (piso_tela, estressar_carteira(w0, mu, cov, rf, amplitude=0.1, pisos=pisos_tela)),
        (piso_tela, estressar_carteira(w0, mu, cov, rf, amplitude=0.2, pisos=pisos_tela)),
    ]
    for fr, nuvem in casos:
        assert nuvem["sharpe"].max() <= fr.maximo_sharpe["sharpe"] + 1e-6
        assert nuvem["volatilidade"].min() >= fr.variancia_minima["volatilidade"] - 1e-9
        # Nenhuma carteira sorteada domina um ponto da fronteira (menos risco e mais retorno
        # ao mesmo tempo). A interpolação linear não serve de teste: a fronteira é côncava e
        # a corda entre dois pontos fica abaixo da curva.
        vol = nuvem["volatilidade"].to_numpy()
        ret = nuvem["retorno"].to_numpy()
        for _, p in fr.pontos.iterrows():
            abaixo = vol <= p["volatilidade"]
            if abaixo.any():
                assert ret[abaixo].max() <= p["retorno"] + 1e-5


def test_sem_pisos_na_nuvem_a_fronteira_com_piso_corta_a_nuvem(piso_tela, oficial):
    """O problema que o gestor viu na tela: fronteira restrita sobre nuvem irrestrita."""
    mu, cov, rf = oficial
    w0 = pd.Series(1 / len(mu), index=mu.index)
    nuvem = estressar_carteira(w0, mu, cov, rf, amplitude=0.1)  # sem pisos
    assert nuvem["volatilidade"].min() < piso_tela.variancia_minima["volatilidade"]


def test_comparacao_da_carteira_de_pesos_iguais(piso_tela, sem_piso, oficial):
    mu, cov, rf = oficial
    w = np.full(len(mu), 1 / len(mu))
    ret, vol = float(w @ mu.to_numpy()), float(np.sqrt(w @ cov.to_numpy() @ w))
    c = comparar_com_fronteira(ret, vol, piso_tela)
    assert abs(c.ganho_retorno_mesmo_risco - 0.0134) < 5e-4
    assert abs(c.reducao_vol_mesmo_retorno - 0.0204) < 5e-4
    c1 = comparar_com_fronteira(ret, vol, sem_piso)
    assert abs(c1.ganho_retorno_mesmo_risco - 0.0236) < 5e-4
    assert c1.ganho_retorno_mesmo_risco > c.ganho_retorno_mesmo_risco  # sem piso a fronteira é mais alta


def test_comparacao_fora_do_alcance(piso_tela):
    c = comparar_com_fronteira(retorno=0.05, volatilidade=0.30, fronteira=piso_tela)
    assert c.ganho_retorno_mesmo_risco is None and c.reducao_vol_mesmo_retorno is None
    c2 = comparar_com_fronteira(retorno=0.12, volatilidade=0.30, fronteira=piso_tela)
    assert c2.ganho_retorno_mesmo_risco is None and c2.reducao_vol_mesmo_retorno is not None


def test_so_ativos_de_risco_nao_vira_cem_por_cento_num_ativo():
    e = preparar_mercado(["IBOV", "S&P BRL", "BTG ALPHA"])
    sem = fronteira_markowitz(e.mu, e.cov, e.rf)
    com = fronteira_markowitz(e.mu, e.cov, e.rf, pisos=[0.1, 0.1, 0.1])
    assert sem.maximo_sharpe["S&P BRL"] > 0.99  # o problema que o piso resolve
    assert com.maximo_sharpe[["IBOV", "S&P BRL", "BTG ALPHA"]].min() >= 0.1 - 1e-6
    assert abs(com.maximo_sharpe["S&P BRL"] - 0.80) < 1e-3
    assert abs(com.maximo_sharpe["sharpe"] - 0.5469) < 2e-3


def test_piso_menor_que_o_peso_informado_mantem_a_carteira_viavel():
    """Se o gestor informou 3%, o piso daquele ativo é 3%, não 10% (pisos_por_ativo)."""
    pisos = pisos_por_ativo(np.array([0.5, 0.03, 0.47, 0.0]), 0.10)
    assert pisos.tolist() == [0.1, 0.03, 0.1, 0.0]


def test_pisos_que_somam_um_dao_um_ponto_so():
    e = preparar_mercado(["CDI", "IBOV"])
    f = fronteira_markowitz(e.mu, e.cov, e.rf, pisos=[0.5, 0.5])
    assert np.allclose(f.pontos[["CDI", "IBOV"]].to_numpy(), 0.5, atol=1e-6)
    assert f.pontos["volatilidade"].nunique() == 1


def test_subconjunto_de_ativos():
    e = preparar_mercado(["CDI", "IBOV", "S&P BRL", "BTG ALPHA"])
    f = fronteira_markowitz(e.mu, e.cov, e.rf, pisos=[0.1] * 4)
    assert list(f.pontos.columns)[3:] == ["CDI", "IBOV", "S&P BRL", "BTG ALPHA"]
    assert f.maximo_sharpe[["CDI", "IBOV", "S&P BRL", "BTG ALPHA"]].min() >= 0.1 - 1e-6


@pytest.mark.parametrize("pisos", [[0.6, 0.6], [-0.1, 0.5], [0.1, 0.1, 0.1], [np.nan, 0.1]])
def test_pisos_invalidos(pisos):
    e = preparar_mercado(["CDI", "IBOV"])
    with pytest.raises(PipelineError) as ex:
        fronteira_markowitz(e.mu, e.cov, e.rf, pisos=pisos)
    assert ex.value.code == "entrada_invalida"


def test_um_ativo_so_e_recusado(oficial):
    mu, cov, rf = oficial
    with pytest.raises(PipelineError) as e:
        fronteira_markowitz(mu.iloc[:1], cov.iloc[:1, :1], rf)
    assert e.value.code == "poucos_ativos"


def test_quanto_a_nuvem_sem_piso_desce_abaixo_da_variancia_minima_com_piso(piso_tela, oficial):
    """Mecanismo da ADR 0008 na base de 26/11/2026: sem a projeção, a nuvem da carteira oficial
    chega a 2,50% (±5 p.p.) e 1,60% (±10 p.p.) de volatilidade, abaixo dos 3,29% da variância
    mínima com piso (na S3 eram 3,61%, 2,00% e 5,67%)."""
    mu, cov, rf = oficial
    w0 = pd.Series(1 / len(mu), index=mu.index)
    minimos = {a: float(estressar_carteira(w0, mu, cov, rf, amplitude=a)["volatilidade"].min()) for a in (0.05, 0.10)}
    assert abs(minimos[0.05] - 0.0250) < 5e-4
    assert abs(minimos[0.10] - 0.0160) < 5e-4
    assert max(minimos.values()) < piso_tela.variancia_minima["volatilidade"]


def test_fronteira_resolve_51_problemas_e_o_ultimo_ponto_e_analitico(oficial, pisos_tela, monkeypatch):
    """Variância mínima, máximo Sharpe e 49 retornos-alvo passam pelo SLSQP; o 50º ponto (maior
    retorno viável) é "os pisos, mais todo o resto no ativo de maior μ", sem otimização."""
    import montecarlo.fronteira as modulo

    mu, cov, rf = oficial
    chamadas = []
    original = modulo.minimize
    monkeypatch.setattr(modulo, "minimize", lambda *a, **kw: chamadas.append(1) or original(*a, **kw))
    f = fronteira_markowitz(mu, cov, rf, pisos=pisos_tela)
    assert len(chamadas) == 51
    ultimo = f.pontos.iloc[-1]
    assert abs(ultimo["S&P BRL"] - 0.45) < 1e-9 and abs(ultimo["retorno"] - 0.1498) < 5e-4
