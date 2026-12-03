import pytest

from montecarlo import MotorErro
from montecarlo.dados import SIMULAVEIS, carregar_precos
from montecarlo.mercado import LIMITE_CONDICAO, preparar_mercado


def test_janela_completa_bate_com_o_caso_oficial():
    m = preparar_mercado()
    assert m.ativos == list(SIMULAVEIS)
    assert (m.janela_inicio, m.janela_fim) == ("2015-01-30", "2026-11-18")
    assert (m.inicio, m.fim) == ("2015-02-02", "2026-11-18")
    assert m.pregoes == 2928
    assert abs(m.rf - 0.0968) < 5e-4
    assert list(m.mu.index) == list(SIMULAVEIS) and m.cov.shape == (12, 12)
    assert m.condicao < LIMITE_CONDICAO and m.alertas == []


def test_subconjunto_na_ordem_pedida_com_a_mesma_janela():
    m = preparar_mercado(["IBOV", "CDI", "S&P BRL"])
    assert m.ativos == ["IBOV", "CDI", "S&P BRL"] and list(m.mu.index) == m.ativos
    assert m.pregoes == 2928  # a janela é a das simuláveis inteiras, não do subconjunto


def test_rf_vem_do_cdi_mesmo_sem_cdi_nos_ativos():
    com = preparar_mercado(["IBOV", "CDI"])
    sem = preparar_mercado(["IBOV", "IMA-B5"])
    assert com.rf == sem.rf


def test_alerta_de_covariancia_mal_condicionada():
    """Uma série quase idêntica a outra deixa Σ mal condicionada; o motor avisa, não bloqueia."""
    precos = carregar_precos()
    precos["IMA-B"] = precos["IMA-B5+"] * 1.0001
    m = preparar_mercado(["IMA-B", "IMA-B5+", "IBOV"], precos=precos)
    assert m.condicao > LIMITE_CONDICAO
    assert [a["code"] for a in m.alertas] == ["covariancia_mal_condicionada"]


def test_ativo_desconhecido():
    with pytest.raises(MotorErro) as e:
        preparar_mercado(["IBOV", "PETR4"])
    assert e.value.code == "ativo_desconhecido"


@pytest.mark.parametrize("serie", ["IHFA", "IRF-M", "IDA IPCA", "IDA DI"])
def test_ihfa_irfm_e_idas_aceitos(serie):
    """Revisão 26/11/2026: as 12 séries entram em μ e Σ; nenhuma é recusada como referência."""
    m = preparar_mercado(["IBOV", serie])
    assert m.ativos == ["IBOV", serie] and m.pregoes == 2928
