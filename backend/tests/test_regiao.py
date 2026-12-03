import numpy as np

from montecarlo.motor import simular_carteiras
from montecarlo.regiao import ativos_isolados, borda_eficiente, limiar_destaque, melhor_sorteada


def test_borda_crescente_e_pertence_a_nuvem(mu3, cov3, rf3):
    nuvem = simular_carteiras(mu3, cov3, rf3, n=5000)
    borda = borda_eficiente(nuvem)
    assert list(borda.columns) == ["volatilidade", "retorno", "indice", "faixa"]
    assert borda["volatilidade"].is_monotonic_increasing
    assert borda["retorno"].is_monotonic_increasing
    assert borda["faixa"].is_monotonic_increasing and borda["faixa"].between(0, 39).all()
    for _, p in borda.iterrows():
        linha = nuvem.iloc[int(p["indice"])]
        assert linha["retorno"] == p["retorno"] and linha["volatilidade"] == p["volatilidade"]


def test_segmentos_quebram_onde_ha_faixas_vazias():
    import pandas as pd

    from montecarlo.regiao import segmentos_da_borda

    # uma variação isolada (100% CDI) longe da nuvem: faixa 0, depois a nuvem nas faixas 20+
    borda = pd.DataFrame(
        {"volatilidade": [0.0025, 0.05, 0.052, 0.055], "retorno": [0.09, 0.11, 0.112, 0.115],
         "indice": [7, 1, 2, 3], "faixa": [0, 20, 21, 22]}
    )
    segs = segmentos_da_borda(borda)
    assert [len(s) for s in segs] == [1, 3]
    assert segmentos_da_borda(borda.iloc[1:]) and len(segmentos_da_borda(borda.iloc[1:])) == 1
    assert segmentos_da_borda(borda.iloc[0:0]) == []


def test_nenhum_ponto_acima_da_borda_na_mesma_faixa(mu3, cov3, rf3):
    nuvem = simular_carteiras(mu3, cov3, rf3, n=5000)
    borda = borda_eficiente(nuvem, faixas=20)
    limites = np.linspace(nuvem["volatilidade"].min(), nuvem["volatilidade"].max(), 21)
    faixa = np.clip(np.searchsorted(limites, nuvem["volatilidade"], side="right") - 1, 0, 19)
    for _, p in borda.iterrows():
        f = faixa[int(p["indice"])]
        assert nuvem.loc[faixa == f, "retorno"].max() <= p["retorno"] + 1e-15


def test_mais_faixas_mais_pontos(mu3, cov3, rf3):
    nuvem = simular_carteiras(mu3, cov3, rf3, n=5000)
    assert len(borda_eficiente(nuvem, faixas=80)) >= len(borda_eficiente(nuvem, faixas=10))


def test_melhor_sorteada_e_o_maior_sharpe(mu3, cov3, rf3):
    nuvem = simular_carteiras(mu3, cov3, rf3, n=1000)
    m = melhor_sorteada(nuvem)
    assert m["sharpe"] == nuvem["sharpe"].max()
    assert abs(m[["A", "B", "C"]].sum() - 1) < 1e-12


def test_limiar_destaque_separa_cinco_por_cento(mu3, cov3, rf3):
    nuvem = simular_carteiras(mu3, cov3, rf3, n=2000)
    lim = limiar_destaque(nuvem)
    assert 0.04 <= (nuvem["sharpe"] >= lim).mean() <= 0.06


def test_ativos_isolados(mu3, cov3, rf3):
    iso = ativos_isolados(mu3, cov3, rf3)
    assert list(iso.index) == ["A", "B", "C"]
    assert list(iso.columns) == ["retorno", "volatilidade", "sharpe"]
    assert iso.loc["B", "retorno"] == 0.15
    assert abs(iso.loc["B", "volatilidade"] - 0.20) < 1e-12
    assert abs(iso.loc["B", "sharpe"] - (0.15 - 0.06) / 0.20) < 1e-12


def test_leitura_diz_se_a_nuvem_passa_ou_nao_do_melhor_ativo_isolado(mu3, cov3, rf3):
    """Revisão 26/11/2026: com o IDA DI (Sharpe isolado 1,08) a nuvem de 12 séries fica abaixo do
    melhor ativo; a leitura não pode afirmar "combinar ativos levou a nuvem além dele" sempre."""
    from montecarlo.leitura import texto_leitura

    nuvem = simular_carteiras(mu3, cov3, rf3, n=2000)
    isolados = ativos_isolados(mu3, cov3, rf3)
    acima = texto_leitura(nuvem, borda_eficiente(nuvem), isolados, rf3)
    assert nuvem["sharpe"].max() > isolados["sharpe"].max()
    assert "levou a nuvem além dele" in acima and "não chega" not in acima
    # um ativo quase sem risco e com prêmio domina o Sharpe: nenhuma sorteada passa dele
    mu = mu3.copy(); mu["C"] = 0.10
    cov = cov3.copy(); cov.loc["C", :] = 0.0; cov.loc[:, "C"] = 0.0; cov.loc["C", "C"] = 0.0001
    nuvem2 = simular_carteiras(mu, cov, rf3, n=2000)
    isolados2 = ativos_isolados(mu, cov, rf3)
    assert nuvem2["sharpe"].max() < isolados2["sharpe"].max()
    abaixo = texto_leitura(nuvem2, borda_eficiente(nuvem2), isolados2, rf3)
    assert "não chega" in abaixo and "levou a nuvem além dele" not in abaixo
    assert "C (4,000)" in abaixo
