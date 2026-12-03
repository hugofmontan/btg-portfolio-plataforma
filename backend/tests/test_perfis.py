"""Classes e perfis do BTG Portfolio Solutions mapeados nas séries da base (ADR 0009)."""

import numpy as np
import pandas as pd
import pytest
from market_data_pipeline.exceptions import PipelineError

from montecarlo.dados import SERIES, SIMULAVEIS
from montecarlo.perfis import (
    CLASSE_DA_SERIE,
    CLASSES,
    PERFIS,
    alvos_dos_perfis,
    carteira_do_perfil,
    classe_total,
    perfil_mais_proximo,
)
from montecarlo.mercado import preparar_mercado


def test_toda_serie_tem_classe_do_btg():
    """Tabela de classes do BTG (26/11/2026): as 12 séries, cada uma numa classe do material."""
    assert set(CLASSE_DA_SERIE) == set(SERIES) and len(CLASSE_DA_SERIE) == 12
    assert {c for c, _ in CLASSE_DA_SERIE.values()} <= set(CLASSES)
    classe = {s: c for s, (c, _) in CLASSE_DA_SERIE.items()}
    assert classe["CDI"] == "pos_fixado" and classe["IDA DI"] == "pos_fixado"
    assert classe["IRF-M"] == "pre_fixado"
    assert {classe[s] for s in ("IMA-B5", "IMA-B", "IMA-B5+", "IDA IPCA")} == {"inflacao"}
    assert classe["IHFA"] == "retorno_absoluto"
    assert {classe[s] for s in ("IBOV", "BTG ALPHA", "S&P BRL")} == {"renda_variavel"}  # BTG ALPHA é um FIA, não o FOF
    assert classe["BRL"] == "moedas"
    # a observação do BTG distingue soberano de crédito privado dentro da mesma classe
    assert "Crédito privado" in CLASSE_DA_SERIE["IDA DI"][1] and "Crédito privado" in CLASSE_DA_SERIE["IDA IPCA"][1]


@pytest.mark.parametrize("pid", list(PERFIS))
def test_perfil_do_btg_soma_um_por_classe(pid):
    """Números da p. 18 do material (alocação estratégica local)."""
    p = PERFIS[pid]
    assert abs(sum(p.classes.values()) - 1.0) < 1e-9
    assert p.classes["pre_fixado"] == 0 and p.classes["moedas"] == 0


def test_alocacao_por_classe_bate_com_o_material():
    esperado = {
        "P1": (0.65, 0.25, 0.10, 0.00), "P2": (0.425, 0.30, 0.20, 0.075), "P3": (0.35, 0.30, 0.20, 0.15),
        "P4": (0.25, 0.325, 0.20, 0.225), "P5": (0.15, 0.35, 0.20, 0.30),
    }
    for pid, (pos, infl, ra, rv) in esperado.items():
        c = PERFIS[pid].classes
        assert (round(c["pos_fixado"], 4), round(c["inflacao"], 4), round(c["retorno_absoluto"], 4), round(c["renda_variavel"], 4)) == (pos, infl, ra, rv)
    assert [p.target_cdi_mais for p in PERFIS.values()] == [0.010, 0.015, 0.020, 0.030, 0.035]
    assert [p.vol_esperada for p in PERFIS.values()] == [0.010, 0.025, 0.040, 0.055, 0.070]


@pytest.mark.parametrize("pid", list(PERFIS))
def test_carteira_do_perfil_sobre_as_simulaveis(pid):
    """Revisão 26/11/2026: cada sub-bucket da p. 18 tem a própria série nas 12 da base."""
    w = carteira_do_perfil(pid)
    p = PERFIS[pid]
    assert list(w.index) == list(SIMULAVEIS) and len(w) == 12
    assert abs(w.sum() - 1.0) < 1e-9 and (w >= 0).all()
    assert w["BRL"] == 0 and w["IRF-M"] == 0  # Moedas e Pré-fixado: 0% estratégico
    assert w["IMA-B"] == 0  # o crédito IPCA+ tem série própria agora; o IMA-B fica de reserva
    assert abs(w["CDI"] - p.liquidez) < 1e-3
    assert abs(w["IDA DI"] - p.credito_pos) < 1e-3
    assert abs(w["IMA-B5"] - p.inflacao_curta) < 1e-3 and abs(w["IMA-B5+"] - p.inflacao_longa) < 1e-3
    assert abs(w["IDA IPCA"] - p.credito_ipca) < 1e-3
    assert abs(w["IHFA"] - p.retorno_absoluto) < 1e-3
    assert abs(w["S&P BRL"] - p.rv_global) < 1e-3
    assert abs(w["IBOV"] - w["BTG ALPHA"]) < 1e-3 and abs(w["IBOV"] - p.rv_brasil / 2) < 1e-3


def test_carteiras_modelo_numeros():
    zeros = {"IRF-M": 0.0, "IMA-B": 0.0, "BRL": 0.0}
    assert carteira_do_perfil("P1").to_dict() == pytest.approx(
        {"CDI": 0.30, "IDA DI": 0.35, "IMA-B5": 0.10, "IMA-B5+": 0.0, "IDA IPCA": 0.15, "IHFA": 0.10,
         "IBOV": 0.0, "S&P BRL": 0.0, "BTG ALPHA": 0.0, **zeros}
    )
    assert carteira_do_perfil("P5").to_dict() == pytest.approx(
        {"CDI": 0.15, "IDA DI": 0.0, "IMA-B5": 0.05, "IMA-B5+": 0.10, "IDA IPCA": 0.20, "IHFA": 0.20,
         "IBOV": 0.1125, "S&P BRL": 0.075, "BTG ALPHA": 0.1125, **zeros}
    )


def test_perfis_mapeiam_credito_e_retorno_absoluto_nas_series_novas():
    """Os sub-buckets que na S3 viravam CDI ou IMA-B agora têm série: crédito CDI+ → IDA DI,
    crédito IPCA+ → IDA IPCA, Retorno absoluto → IHFA. O Pós-fixado deixa de ser só CDI."""
    for pid, p in PERFIS.items():
        w = carteira_do_perfil(pid)
        assert w["IDA DI"] == pytest.approx(p.credito_pos, abs=1e-4), pid
        assert w["IDA IPCA"] == pytest.approx(p.credito_ipca, abs=1e-4), pid
        assert w["IHFA"] == pytest.approx(p.retorno_absoluto, abs=1e-4), pid
        por_classe = classe_total(w)
        for classe, total in p.classes.items():
            assert abs(por_classe[classe] - total) < 1e-3, (pid, classe)
    assert carteira_do_perfil("P1")["CDI"] == pytest.approx(0.30)  # era 0,75 na S3


def test_perfis_sobem_em_risco_e_retorno_na_base():
    """Na janela 2015–2026 os perfis ficam ordenados e perto da volatilidade esperada pelo BTG.

    Base de 26/11/2026, mapeamento com IDA DI, IDA IPCA e IHFA: σ de 1,64 / 3,54 / 4,92 / 6,65 /
    8,16% contra 1 / 2,5 / 4 / 5,5 / 7% esperados: todos acima, de 0,6 a 1,2 p.p.
    """
    e = preparar_mercado()
    anteriores = (-1.0, -1.0)
    esperado = {"P1": 0.0164, "P2": 0.0354, "P3": 0.0492, "P4": 0.0665, "P5": 0.0816}
    for pid, p in PERFIS.items():
        w = carteira_do_perfil(pid).reindex(e.mu.index).fillna(0.0)
        ret, vol = float(w @ e.mu), float(np.sqrt(w @ e.cov @ w))
        assert ret > anteriores[0] and vol > anteriores[1]
        assert abs(vol - esperado[pid]) < 5e-4, pid
        assert vol > p.vol_esperada and vol - p.vol_esperada < 0.0125  # até 1,25 p.p. acima da esperada
        anteriores = (ret, vol)


def test_carteira_sem_ihfa_ou_sem_alpha():
    """Os fallbacks da S3 continuam valendo quando a série própria não é simulável."""
    # sem IDA DI, IDA IPCA, IHFA e BTG ALPHA (o universo da S3): crédito CDI+ e Retorno absoluto
    # vão para o CDI, crédito IPCA+ para o IMA-B e a RV Brasil inteira para o IBOV
    w = carteira_do_perfil("P3", simulaveis=("CDI", "IMA-B5", "IMA-B", "IMA-B5+", "IBOV", "S&P BRL", "BRL"))
    assert abs(w["CDI"] - 0.55) < 1e-9 and abs(w["IMA-B"] - 0.20) < 1e-9 and abs(w["IBOV"] - 0.10) < 1e-9
    # sem IMA-B também, o crédito IPCA+ cai no IMA-B5
    w = carteira_do_perfil("P3", simulaveis=("CDI", "IMA-B5", "IMA-B5+", "IBOV", "S&P BRL"))
    assert abs(w["IMA-B5"] - 0.25) < 1e-9
    with pytest.raises(PipelineError) as ex:
        carteira_do_perfil("P3", simulaveis=("IMA-B5", "IBOV"))
    assert ex.value.code == "perfil_sem_serie"
    with pytest.raises(PipelineError) as ex:
        carteira_do_perfil("P9")
    assert ex.value.code == "perfil_desconhecido"


def test_perfil_mais_proximo_e_alvos():
    assert perfil_mais_proximo(0.012).id == "P1"
    assert perfil_mais_proximo(0.046).id == "P3"
    assert perfil_mais_proximo(0.20).id == "P5"
    alvos = alvos_dos_perfis(0.10)
    assert [a["id"] for a in alvos] == ["P1", "P2", "P3", "P4", "P5"]
    assert alvos[2] == pytest.approx({"id": "P3", "nome": "Perfil 3", "volatilidade": 0.04, "retorno": 0.12, "target_cdi_mais": 0.02})


def test_classe_total():
    t = classe_total(pd.Series({"CDI": 0.5, "IMA-B": 0.2, "IBOV": 0.2, "BTG ALPHA": 0.1}))
    assert t == pytest.approx({"pos_fixado": 0.5, "inflacao": 0.2, "pre_fixado": 0, "moedas": 0, "retorno_absoluto": 0, "renda_variavel": 0.3})


def test_mapeamento_novo_contra_o_da_s3_na_base_de_26_11():
    """Revisão 26/11/2026 da ADR 0009. O mapeamento novo (crédito → IDA DI e IDA IPCA, Retorno
    absoluto → IHFA) dá σ de 1,64 / 3,54 / 4,92 / 6,65 / 8,16%. Com o mesmo crédito mas o Retorno
    absoluto em liquidez (regra da S3 para o IHFA), 1,32 / 2,77 / 4,14 / 5,88 / 7,39%. O mapeamento
    inteiro da S3 (crédito em CDI e IMA-B, sem IHFA), medido na base nova, dá 1,40 / 2,94 / 4,33 /
    6,07 / 7,58%, os mesmos números da ADR: a janela a mais não mexeu neles. A decisão do
    responsável foi usar as séries próprias, mesmo ficando mais longe da σ esperada pelo BTG."""
    e = preparar_mercado()
    S = e.cov.to_numpy()
    esperado_novo = {"P1": 0.0164, "P2": 0.0354, "P3": 0.0492, "P4": 0.0665, "P5": 0.0816}
    esperado_ra_cdi = {"P1": 0.0132, "P2": 0.0277, "P3": 0.0414, "P4": 0.0588, "P5": 0.0739}
    esperado_s3 = {"P1": 0.0140, "P2": 0.0294, "P3": 0.0433, "P4": 0.0607, "P5": 0.0758}
    universo_s3 = ("CDI", "IMA-B5", "IMA-B", "IMA-B5+", "IBOV", "S&P BRL", "BTG ALPHA", "BRL")
    for pid, p in PERFIS.items():
        novo = carteira_do_perfil(pid).reindex(e.mu.index).fillna(0.0)
        ra_cdi = novo.copy()
        ra_cdi["CDI"] += ra_cdi["IHFA"]
        ra_cdi["IHFA"] = 0.0
        s3 = carteira_do_perfil(pid, simulaveis=universo_s3).reindex(e.mu.index).fillna(0.0)
        vols = [float(np.sqrt(w.to_numpy() @ S @ w.to_numpy())) for w in (novo, ra_cdi, s3)]
        assert abs(vols[0] - esperado_novo[pid]) < 5e-4, pid
        assert abs(vols[1] - esperado_ra_cdi[pid]) < 5e-4, pid
        assert abs(vols[2] - esperado_s3[pid]) < 5e-4, pid
        # o IHFA (σ 4,70%) no lugar da liquidez sobe a volatilidade do perfil
        assert vols[0] > vols[1] and vols[0] - p.vol_esperada < 0.0125


def test_perfis_na_fronteira_com_piso_como_a_api_calcula():
    """Cada carteira-modelo no universo dos seus ativos com peso, piso = mín(10%, peso) por ativo
    (como `POST /monte-carlo`): Sharpe máximo da fronteira e ganho de retorno no mesmo risco."""
    from montecarlo.fronteira import comparar_com_fronteira, fronteira_markowitz
    from montecarlo.perfis import pisos_por_ativo

    esperado = {  # (Sharpe máximo da fronteira, ganho no mesmo risco em decimal)
        "P1": (0.5934, 0.0019), "P2": (0.5762, 0.0082), "P3": (0.5335, 0.0075), "P4": (0.4599, 0.0077), "P5": (0.4506, 0.0088),
    }
    for pid, (sharpe_max, ganho) in esperado.items():
        w = carteira_do_perfil(pid)
        ativos = [a for a in w.index if w[a] > 0]
        e = preparar_mercado(ativos)
        wv = w[ativos].reindex(e.mu.index).to_numpy()
        pisos = pisos_por_ativo(wv, 0.10)
        assert pisos.max() == 0.10 and (pisos > 0).all() and pisos.sum() <= 0.75 + 1e-9
        f = fronteira_markowitz(e.mu, e.cov, e.rf, pisos=pisos)
        ret, vol = float(wv @ e.mu.to_numpy()), float(np.sqrt(wv @ e.cov.to_numpy() @ wv))
        c = comparar_com_fronteira(ret, vol, f)
        assert abs(f.maximo_sharpe["sharpe"] - sharpe_max) < 2e-3, pid
        assert abs(c.ganho_retorno_mesmo_risco - ganho) < 5e-4, pid
