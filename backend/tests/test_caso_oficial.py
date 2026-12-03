"""Números oficiais da SPEC §5.3: base do BTG de 26/11/2026, janela completa (derivada dos
dados), 12 séries simuláveis, semente 42.

O SLSQP do SciPy entra aqui como oráculo do ótimo sem piso; o motor de Monte Carlo não otimiza.
"""

import numpy as np
import pandas as pd
import pytest
from scipy.optimize import minimize

from montecarlo.dados import SIMULAVEIS, carregar_precos, janela_completa, retornos_periodo
from montecarlo.estresse import estressar_carteira, resumo_estresse
from montecarlo.motor import metricas_carteiras, simular_carteiras
from risk_return import analyze


@pytest.fixture(scope="module")
def oficial():
    precos = carregar_precos()
    inicio, fim = janela_completa(precos)
    r = retornos_periodo(precos, inicio, fim)
    an = analyze(r)
    return an.expected_returns, an.covariance, float(r["CDI"].mean() * 252), len(r), (inicio, fim)


def _otimo_slsqp(mu, cov, rf):
    k = len(mu)
    m = mu.to_numpy()
    S = cov.to_numpy()
    cons = {"type": "eq", "fun": lambda w: w.sum() - 1}
    b = [(0, 1)] * k
    w0 = np.ones(k) / k
    mv = minimize(
        lambda w: w @ S @ w, w0, bounds=b, constraints=cons, method="SLSQP",
        options={"ftol": 1e-15, "maxiter": 1000},
    ).x
    ms = minimize(
        lambda w: -(w @ m - rf) / np.sqrt(w @ S @ w), w0, bounds=b, constraints=cons,
        method="SLSQP", options={"ftol": 1e-12, "maxiter": 1000},
    ).x
    return float(np.sqrt(mv @ S @ mv)), float((ms @ m - rf) / np.sqrt(ms @ S @ ms)), ms


def test_janela_e_numeros_de_entrada(oficial):
    mu, cov, rf, n, (inicio, fim) = oficial
    assert (inicio, fim) == (pd.Timestamp("2015-01-30"), pd.Timestamp("2026-11-18"))
    assert n == 2928
    assert list(mu.index) == list(SIMULAVEIS) and len(mu) == 12
    assert {"IHFA", "IRF-M", "IDA IPCA", "IDA DI"} <= set(mu.index)
    assert abs(rf - 0.0968) < 5e-4
    assert abs(mu["S&P BRL"] - 0.2014) < 5e-4
    assert abs(np.sqrt(cov.loc["IBOV", "IBOV"]) - 0.2343) < 5e-4
    assert abs(np.sqrt(cov.loc["CDI", "CDI"]) - 0.0025) < 5e-4
    # as séries novas: o IDA DI é quase o CDI com prêmio (σ 0,88%); o IDA IPCA já com o gross-up
    assert abs(np.sqrt(cov.loc["IDA DI", "IDA DI"]) - 0.0088) < 5e-4 and abs(mu["IDA DI"] - 0.1063) < 5e-4
    assert abs(mu["IDA IPCA"] - 0.1118) < 5e-4 and abs(np.sqrt(cov.loc["IDA IPCA", "IDA IPCA"]) - 0.0656) < 5e-4


def test_sharpe_maximo_da_exploracao(oficial):
    mu, cov, rf, _, _ = oficial
    nuvem = simular_carteiras(mu, cov, rf)
    assert abs(nuvem["sharpe"].max() - 0.6664) < 1e-3
    assert abs(nuvem["volatilidade"].min() - 0.01769) < 2e-4
    assert abs(nuvem["volatilidade"].max() - 0.1609) < 1e-3


def test_nuvem_nao_alcanca_o_otimo(oficial):
    mu, cov, rf, _, _ = oficial
    vol_min, sharpe_max, pesos = _otimo_slsqp(mu, cov, rf)
    assert abs(sharpe_max - 1.2960) < 2e-3
    assert abs(vol_min - 0.0025) < 5e-4
    assert pesos[list(mu.index).index("IDA DI")] > 0.85  # 90% IDA DI no ótimo (Sharpe isolado 1,08)
    for alpha in (1.0, 0.3, 0.1):
        nuvem = simular_carteiras(mu, cov, rf, alpha=alpha)
        assert nuvem["sharpe"].max() < sharpe_max
        assert nuvem["volatilidade"].min() >= vol_min - 1e-9


def test_convergencia_cresce_mas_nao_chega(oficial):
    mu, cov, rf, _, _ = oficial
    maximos = [
        simular_carteiras(mu, cov, rf, n=n)["sharpe"].max() for n in (100, 1_000, 10_000, 100_000)
    ]
    assert maximos == sorted(maximos)
    assert abs(maximos[0] - 0.5263) < 1e-3
    assert abs(maximos[-1] - 0.7821) < 1e-3
    assert maximos[-1] < 1.2960


def test_uniforme_dividido_pela_soma_fica_mais_longe(oficial):
    mu, cov, rf, _, _ = oficial
    k = len(mu)
    U = np.random.default_rng(42).random((10_000, k))
    W = U / U.sum(axis=1, keepdims=True)
    _, _, sh = metricas_carteiras(W, mu.to_numpy(), cov.to_numpy(), rf)
    assert abs(np.nanmax(sh) - 0.5916) < 1e-3
    assert np.nanmax(sh) < simular_carteiras(mu, cov, rf)["sharpe"].max()


def test_correlacao_muda_a_volatilidade_da_nuvem(oficial):
    mu, cov, rf, _, _ = oficial
    completa = simular_carteiras(mu, cov, rf)["volatilidade"].mean()
    diagonal = cov.copy()
    diagonal.loc[:, :] = np.diag(np.diag(cov.to_numpy()))
    sem_corr = simular_carteiras(mu, diagonal, rf)["volatilidade"].mean()
    assert abs(completa - 0.0643) < 1e-3
    assert abs(sem_corr - 0.0460) < 1e-3


def test_estresse_da_carteira_oficial(oficial):
    """Carteira oficial = pesos iguais nas 12 séries (8,33%); estresse de ±5 p.p. (SPEC §5.3, ADR 0007)."""
    mu, cov, rf, _, _ = oficial
    w0 = pd.Series(1 / 12, index=mu.index)
    nuvem = estressar_carteira(w0, mu, cov, rf, amplitude=0.05)
    r = resumo_estresse(nuvem, w0, mu, cov, rf)
    assert abs(r.base["retorno"] - 0.1154) < 5e-4
    assert abs(r.base["volatilidade"] - 0.0602) < 5e-4
    assert abs(r.base["sharpe"] - 0.3097) < 1e-3
    assert abs(r.percentis.loc["p5", "volatilidade"] - 0.0420) < 5e-4
    assert abs(r.percentis.loc["p95", "volatilidade"] - 0.0828) < 5e-4
    assert abs(nuvem["sharpe"].max() - 0.5518) < 1e-3
    assert abs(r.frac_sharpe_maior - 0.457) < 5e-3
    assert abs(r.frac_domina - 0.117) < 5e-3
    assert abs(r.frac_pesos_zerados - 0.0489) < 1e-3  # pesos de 8,33% zeram mais que os de 12,5% da S3
    assert abs(r.desvio_medio_pesos - 0.0377) < 5e-4
    assert (r.media_pesos - w0).abs().max() < 2e-3


def test_truncamento_cresce_com_a_amplitude(oficial):
    mu, cov, rf, _, _ = oficial
    w0 = pd.Series(1 / 12, index=mu.index)
    zerados = [
        resumo_estresse(estressar_carteira(w0, mu, cov, rf, amplitude=a), w0, mu, cov, rf).frac_pesos_zerados
        for a in (0.02, 0.05, 0.10, 0.20)
    ]
    assert zerados == sorted(zerados)
    assert abs(zerados[2] - 0.2031) < 3e-3  # ±10 p.p. em pesos de 8,33%: 20% dos pesos vão a zero
    assert abs(zerados[3] - 0.3405) < 3e-3


def test_fia_fica_abaixo_da_maior_parte_da_nuvem(oficial):
    mu, cov, rf, _, _ = oficial
    nuvem = simular_carteiras(mu, cov, rf)
    sharpe_fof = (mu["BTG ALPHA"] - rf) / np.sqrt(cov.loc["BTG ALPHA", "BTG ALPHA"])
    assert abs(sharpe_fof - 0.191) < 2e-3
    assert abs((nuvem["sharpe"] > sharpe_fof).mean() - 0.883) < 5e-3


def test_estresse_da_carteira_oficial_com_o_piso_da_tela(oficial):
    """Nuvem projetada no piso por ativo (ADR 0008). Com 12 séries a 8,33% cada, o piso padrão de
    10% vale 8,33% em todas e soma 100% (ver o teste seguinte); a evidência usa 5%."""
    from montecarlo.perfis import pisos_por_ativo

    mu, cov, rf, _, _ = oficial
    w0 = pd.Series(1 / len(mu), index=mu.index)
    pisos = pisos_por_ativo(w0.to_numpy(), 0.05)
    nuvem = estressar_carteira(w0, mu, cov, rf, amplitude=0.05, pisos=pisos)
    r = resumo_estresse(nuvem, w0, mu, cov, rf, pisos=pisos)
    assert nuvem[list(mu.index)].to_numpy().min() >= 0.05 - 1e-12
    assert abs(r.percentis.loc["p5", "volatilidade"] - 0.0473) < 5e-4
    assert abs(r.percentis.loc["p95", "volatilidade"] - 0.0754) < 5e-4
    assert abs(nuvem["sharpe"].max() - 0.4685) < 2e-3
    assert abs(r.frac_sharpe_maior - 0.428) < 5e-3 and abs(r.frac_domina - 0.117) < 5e-3
    assert r.frac_pesos_zerados == 0.0
    assert abs(r.frac_pesos_no_piso - 0.248) < 5e-3  # pesos exatamente no piso


def test_piso_padrao_com_doze_pesos_iguais_deixa_so_a_carteira_informada(oficial):
    """Caso-limite da regra mín(piso, peso) da ADR 0008 com a base de 12 séries: 8,33% × 12 = 100%.
    Nada quebra, mas a nuvem e a fronteira viram um ponto só (a própria carteira informada)."""
    from montecarlo.fronteira import comparar_com_fronteira, fronteira_markowitz
    from montecarlo.perfis import pisos_por_ativo

    mu, cov, rf, _, _ = oficial
    w0 = pd.Series(1 / 12, index=mu.index)
    pisos = pisos_por_ativo(w0.to_numpy(), 0.10)
    assert abs(pisos.sum() - 1.0) < 1e-9 and np.allclose(pisos, 1 / 12)
    nuvem = estressar_carteira(w0, mu, cov, rf, amplitude=0.05, pisos=pisos)
    r = resumo_estresse(nuvem, w0, mu, cov, rf, pisos=pisos)
    assert np.allclose(nuvem[list(mu.index)].to_numpy(), 1 / 12)
    assert r.frac_pesos_no_piso == 1.0 and r.frac_sharpe_maior == 0.0 and r.desvio_medio_pesos < 1e-12
    f = fronteira_markowitz(mu, cov, rf, pisos=pisos)
    assert f.pontos["volatilidade"].nunique() == 1 and abs(f.maximo_sharpe["sharpe"] - r.base["sharpe"]) < 1e-9
    c = comparar_com_fronteira(float(r.base["retorno"]), float(r.base["volatilidade"]), f)
    assert c.ganho_retorno_mesmo_risco is None and c.reducao_vol_mesmo_retorno is None


def test_borda_da_exploracao_por_faixas(oficial):
    """ADR 0004: a borda descreve a nuvem e o número de pontos depende da resolução (na base da S3,
    com 20 faixas a melhor sorteada ficava fora dela; na de 26/11/2026 ela fica na borda nas três)."""
    from montecarlo.regiao import borda_eficiente, melhor_sorteada

    mu, cov, rf, _, _ = oficial
    nuvem = simular_carteiras(mu, cov, rf)
    melhor = int(melhor_sorteada(nuvem).name)
    esperado = {20: (15, 0.6664, True), 40: (22, 0.6664, True), 80: (28, 0.6664, True)}
    for faixas, (pontos, sharpe_na_borda, melhor_na_borda) in esperado.items():
        borda = borda_eficiente(nuvem, faixas=faixas)
        assert len(borda) == pontos, (faixas, len(borda))
        assert abs(nuvem.loc[borda["indice"], "sharpe"].max() - sharpe_na_borda) < 1e-3
        assert (melhor in set(borda["indice"].tolist())) is melhor_na_borda
    borda = borda_eficiente(nuvem)
    assert abs(borda["volatilidade"].min() - 0.0195) < 5e-4
    assert abs(borda["volatilidade"].max() - 0.1295) < 5e-4


def test_borda_da_nuvem_da_tela_fica_abaixo_da_fronteira(oficial):
    """ADR 0004 × 0008: na nuvem de estresse com piso (o que a tela mostra), a borda só alcança o
    que o sorteio alcançou; a fronteira de Markowitz fica acima dela em todo o alcance."""
    from montecarlo.fronteira import comparar_com_fronteira, fronteira_markowitz
    from montecarlo.perfis import pisos_por_ativo
    from montecarlo.regiao import borda_eficiente

    mu, cov, rf, _, _ = oficial
    w0 = pd.Series(1 / len(mu), index=mu.index)
    pisos = pisos_por_ativo(w0.to_numpy(), 0.05)  # 10% degenera com 12 séries a 8,33%
    nuvem = estressar_carteira(w0, mu, cov, rf, amplitude=0.05, pisos=pisos)
    fronteira = fronteira_markowitz(mu, cov, rf, pisos=pisos)
    borda = borda_eficiente(nuvem)
    assert len(borda) == 20
    sharpe_na_borda = nuvem.loc[borda["indice"], "sharpe"].max()
    assert abs(sharpe_na_borda - 0.4685) < 2e-3
    assert abs(fronteira.maximo_sharpe["sharpe"] - 0.5474) < 2e-3
    assert sharpe_na_borda < fronteira.maximo_sharpe["sharpe"]
    ganhos = [
        comparar_com_fronteira(p["retorno"], p["volatilidade"], fronteira).ganho_retorno_mesmo_risco
        for _, p in borda.iterrows()
    ]
    assert all(g is not None and g >= -1e-9 for g in ganhos)  # nenhum ponto da borda acima da fronteira
    assert abs(max(ganhos) - 0.0114) < 5e-4  # até 1,14 p.p. de retorno abaixo da fronteira no mesmo risco
    assert abs(float(np.mean(ganhos)) - 0.0057) < 5e-4
