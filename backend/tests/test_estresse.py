import math

import numpy as np
import pandas as pd
import pytest

from montecarlo import MotorErro
from montecarlo.estresse import estressar_carteira, projetar_nos_pisos, resumo_estresse


def _w(mu, valores):
    return pd.Series(valores, index=mu.index, dtype=float)


def test_formato_pesos_nao_negativos_e_somam_1(mu3, cov3, rf3):
    nuvem = estressar_carteira(_w(mu3, [0.5, 0.3, 0.2]), mu3, cov3, rf3, n=2000, amplitude=0.1)
    assert list(nuvem.columns) == ["retorno", "volatilidade", "sharpe", "A", "B", "C"]
    assert len(nuvem) == 2000
    W = nuvem[["A", "B", "C"]].to_numpy()
    assert (W >= 0).all()
    assert np.allclose(W.sum(axis=1), 1.0, atol=1e-12)


def test_ativo_com_peso_zero_fica_fora(mu3, cov3, rf3):
    nuvem = estressar_carteira(_w(mu3, [0.6, 0.4, 0.0]), mu3, cov3, rf3, n=1000, amplitude=0.2)
    assert (nuvem["C"] == 0).all()
    assert (nuvem["A"] > 0).any() and (nuvem["B"] > 0).any()


def test_amplitude_pequena_fica_colada_na_carteira(mu3, cov3, rf3):
    w0 = _w(mu3, [0.5, 0.3, 0.2])
    nuvem = estressar_carteira(w0, mu3, cov3, rf3, n=500, amplitude=1e-6)
    np.testing.assert_allclose(nuvem[["A", "B", "C"]].to_numpy(), np.tile(w0.to_numpy(), (500, 1)), atol=1e-4)


def test_amplitude_maior_espalha_mais_e_zera_mais(mu3, cov3, rf3):
    w0 = _w(mu3, [0.5, 0.3, 0.2])
    pequena = resumo_estresse(estressar_carteira(w0, mu3, cov3, rf3, n=3000, amplitude=0.02), w0, mu3, cov3, rf3)
    grande = resumo_estresse(estressar_carteira(w0, mu3, cov3, rf3, n=3000, amplitude=0.2), w0, mu3, cov3, rf3)
    assert grande.desvio_medio_pesos > pequena.desvio_medio_pesos
    assert grande.frac_pesos_zerados > pequena.frac_pesos_zerados
    assert pequena.frac_pesos_zerados < 0.01
    assert grande.percentis.loc["p95", "volatilidade"] - grande.percentis.loc["p5", "volatilidade"] > (
        pequena.percentis.loc["p95", "volatilidade"] - pequena.percentis.loc["p5", "volatilidade"]
    )


def test_truncamento_desloca_a_media_do_peso_pequeno(mu3, cov3, rf3):
    # Com ruído de 10 p.p. num peso de 5%, metade dos sorteios cairia abaixo de zero; o
    # truncamento sobe a média desse ativo acima de 5% (propriedade registrada na ADR 0007).
    w0 = _w(mu3, [0.05, 0.45, 0.50])
    r = resumo_estresse(estressar_carteira(w0, mu3, cov3, rf3, n=20_000, amplitude=0.10), w0, mu3, cov3, rf3)
    assert r.media_pesos["A"] > 0.05
    assert r.frac_pesos_zerados > 0.1


def test_metricas_batem_com_laco_em_python_puro(mu3, cov3, rf3):
    nuvem = estressar_carteira(_w(mu3, [0.5, 0.3, 0.2]), mu3, cov3, rf3, n=100, amplitude=0.1)
    ativos = list(mu3.index)
    for _, linha in nuvem.iterrows():
        w = [linha[a] for a in ativos]
        ret = sum(w[i] * mu3[ativos[i]] for i in range(3))
        var = sum(w[i] * w[j] * cov3.loc[ativos[i], ativos[j]] for i in range(3) for j in range(3))
        assert abs(linha["retorno"] - ret) < 1e-12
        assert abs(linha["volatilidade"] - math.sqrt(var)) < 1e-12


def test_mesma_semente_mesma_nuvem(mu3, cov3, rf3):
    w0 = _w(mu3, [0.5, 0.3, 0.2])
    a = estressar_carteira(w0, mu3, cov3, rf3, n=300, semente=7)
    b = estressar_carteira(w0, mu3, cov3, rf3, n=300, semente=7)
    c = estressar_carteira(w0, mu3, cov3, rf3, n=300, semente=8)
    pd.testing.assert_frame_equal(a, b)
    assert not a["retorno"].equals(c["retorno"])


def test_resumo_base_e_percentis(mu3, cov3, rf3):
    w0 = _w(mu3, [0.5, 0.3, 0.2])
    nuvem = estressar_carteira(w0, mu3, cov3, rf3, n=2000, amplitude=0.05)
    r = resumo_estresse(nuvem, w0, mu3, cov3, rf3)
    w = w0.to_numpy()
    assert abs(r.base["retorno"] - w @ mu3.to_numpy()) < 1e-12
    assert abs(r.base["volatilidade"] - math.sqrt(w @ cov3.to_numpy() @ w)) < 1e-12
    assert list(r.percentis.index) == ["p5", "p50", "p95"]
    for c in ("retorno", "volatilidade", "sharpe"):
        assert r.percentis.loc["p5", c] <= r.percentis.loc["p50", c] <= r.percentis.loc["p95", c]
    assert 0 <= r.frac_sharpe_maior <= 1 and 0 <= r.frac_domina <= 1
    assert abs(r.media_pesos.sum() - 1) < 1e-9


def test_vinte_ativos_em_menos_de_dez_segundos():
    import time

    rng = np.random.default_rng(1)
    A = rng.normal(size=(20, 20))
    nomes = [f"A{i}" for i in range(20)]
    mu = pd.Series(rng.normal(0.1, 0.05, 20), index=nomes)
    cov = pd.DataFrame(A @ A.T / 20 * 0.01, index=nomes, columns=nomes)
    w0 = pd.Series(np.full(20, 0.05), index=nomes)
    t = time.perf_counter()
    nuvem = estressar_carteira(w0, mu, cov, 0.05, n=10_000, amplitude=0.05)
    assert time.perf_counter() - t < 10
    assert nuvem.shape == (10_000, 23)


@pytest.mark.parametrize("valores", [[0.5, 0.6, 0.0], [-0.1, 0.6, 0.5], [0.5, 0.5, np.nan]])
def test_pesos_invalidos(mu3, cov3, rf3, valores):
    with pytest.raises(MotorErro) as e:
        estressar_carteira(_w(mu3, valores), mu3, cov3, rf3, n=10)
    assert e.value.code == "pesos_invalidos"


def test_um_ativo_so_com_peso(mu3, cov3, rf3):
    with pytest.raises(MotorErro) as e:
        estressar_carteira(_w(mu3, [1.0, 0.0, 0.0]), mu3, cov3, rf3, n=10)
    assert e.value.code == "ativos_fora_do_limite"


@pytest.mark.parametrize("kw", [{"amplitude": 0}, {"amplitude": -0.1}, {"amplitude": 1.5}, {"n": 0}, {"semente": -1}])
def test_parametros_invalidos(mu3, cov3, rf3, kw):
    with pytest.raises(MotorErro) as e:
        estressar_carteira(_w(mu3, [0.5, 0.3, 0.2]), mu3, cov3, rf3, **kw)
    assert e.value.code == "entrada_invalida"


def test_pisos_levam_a_nuvem_para_o_conjunto_da_fronteira(mu3, cov3, rf3):
    """Com pisos, nenhum peso sorteado fica abaixo do piso e a soma continua 1 (ADR 0008)."""
    w0 = pd.Series([0.5, 0.3, 0.2], index=mu3.index)
    nuvem = estressar_carteira(w0, mu3, cov3, rf3, n=2000, amplitude=0.2, pisos=[0.1, 0.1, 0.1])
    W = nuvem[list(mu3.index)].to_numpy()
    assert W.min() >= 0.1 - 1e-12
    assert np.allclose(W.sum(axis=1), 1.0)
    sem = estressar_carteira(w0, mu3, cov3, rf3, n=2000, amplitude=0.2)
    assert sem[list(mu3.index)].to_numpy().min() == 0.0  # sem pisos o ruído zera pesos


def test_pisos_acumulam_pesos_no_piso_em_vez_de_zerar(mu3, cov3, rf3):
    """Com piso, o ruído que levaria o peso abaixo do piso deixa o peso exatamente nele (ADR 0008)."""
    w0 = pd.Series([0.5, 0.3, 0.2], index=mu3.index)
    pisos = [0.1, 0.1, 0.1]
    com = resumo_estresse(
        estressar_carteira(w0, mu3, cov3, rf3, n=2000, amplitude=0.2, pisos=pisos), w0, mu3, cov3, rf3, pisos=pisos
    )
    assert com.frac_pesos_no_piso > 0
    assert com.frac_pesos_zerados == 0.0
    sem = resumo_estresse(estressar_carteira(w0, mu3, cov3, rf3, n=2000, amplitude=0.2), w0, mu3, cov3, rf3)
    assert sem.frac_pesos_no_piso == 0.0
    assert sem.frac_pesos_zerados > 0


def test_projecao_nos_pisos_mantem_quem_ja_respeita():
    W = np.array([[0.5, 0.3, 0.2], [0.05, 0.05, 0.9], [0.1, 0.1, 0.8]])
    P = projetar_nos_pisos(W, np.array([0.1, 0.1, 0.1]))
    np.testing.assert_allclose(P[0], [0.5, 0.3, 0.2])
    np.testing.assert_allclose(P[1], [0.1, 0.1, 0.8])
    np.testing.assert_allclose(P[2], [0.1, 0.1, 0.8])
    np.testing.assert_allclose(P.sum(axis=1), 1.0)


def test_dirichlet_centrada_na_carteira_oficial_e_a_alternativa_da_adr_0007():
    """Opção B da ADR 0007: W ~ Dirichlet(κ·w₀) com κ = w(1−w)/amp² − 1, o mesmo desvio-padrão
    por peso (5 p.p.) do ruído aditivo. Nenhum peso vai a zero e a média fica em w₀, mas κ não
    é uma amplitude em p.p. Mecanismo da ADR 0007 (lá com 8 séries, κ = 42,75) na base de
    26/11/2026: carteira oficial de 12 séries, semente 42, n = 10.000."""
    from montecarlo.mercado import preparar_mercado
    from montecarlo.motor import metricas_carteiras

    e = preparar_mercado()
    k = len(e.mu)
    w0 = pd.Series(1 / k, index=e.mu.index)
    kappa = (1 / k) * ((k - 1) / k) / 0.05**2 - 1
    assert k == 12 and abs(kappa - 29.5556) < 1e-4
    W = np.random.default_rng(42).dirichlet(kappa * w0.to_numpy(), size=10_000)
    assert abs(W.std(axis=0).mean() - 0.05) < 2e-3  # mesmo desvio típico por peso do ruído aditivo
    ret, vol, sharpe = metricas_carteiras(W, e.mu.to_numpy(), e.cov.to_numpy(), e.rf)
    base = resumo_estresse(estressar_carteira(w0, e.mu, e.cov, e.rf, amplitude=0.05), w0, e.mu, e.cov, e.rf)
    assert (W == 0).mean() == 0.0
    assert np.abs(W.mean(axis=0) - w0.to_numpy()).max() < 2e-3  # 0,13 p.p.: só ruído amostral
    assert abs(np.percentile(vol, 5) - 0.0418) < 5e-4 and abs(np.percentile(vol, 95) - 0.0851) < 5e-4
    assert abs(sharpe.max() - 0.5533) < 1e-3
    assert abs((sharpe > base.base["sharpe"]).mean() - 0.414) < 5e-3
    # o ruído aditivo (Opção A) na mesma amplitude: 4,89% de pesos zerados, Sharpe máximo 0,5518
    assert abs(base.frac_pesos_zerados - 0.0489) < 1e-3


def test_carteira_moderada_sem_piso_no_universo_dos_seis_ativos_com_peso():
    """Carteira-exemplo da ADR 0007 medida como a API faz: só os ativos com peso entram em
    μ e Σ (6 séries). Sem piso, o truncamento zera 3,43% dos pesos e sobe a média do BTG ALPHA
    (5%) para 5,32%."""
    from montecarlo.mercado import preparar_mercado

    moderada = {"CDI": 0.35, "IMA-B5": 0.25, "IMA-B5+": 0.10, "IBOV": 0.10, "S&P BRL": 0.15, "BTG ALPHA": 0.05}
    e = preparar_mercado(list(moderada))
    w0 = pd.Series(moderada)[e.mu.index]
    r = resumo_estresse(estressar_carteira(w0, e.mu, e.cov, e.rf, amplitude=0.05), w0, e.mu, e.cov, e.rf)
    assert abs(r.base["retorno"] - 0.1215) < 5e-4
    assert abs(r.base["volatilidade"] - 0.0629) < 5e-4
    assert abs(r.base["sharpe"] - 0.393) < 1e-3
    assert abs(r.frac_sharpe_maior - 0.472) < 5e-3
    assert abs(r.frac_domina - 0.123) < 5e-3
    assert abs(r.frac_pesos_zerados - 0.0343) < 1e-3
    assert abs(r.media_pesos["BTG ALPHA"] - 0.0532) < 5e-4
