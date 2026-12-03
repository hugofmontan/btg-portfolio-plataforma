from demo_clientes.verificacao import numeros_citados, numeros_sem_fonte

def test_extrai_percentuais_e_pp():
    v = numeros_citados("Retorno de 11,65% ao ano, ganho de 0,44 p.p. e queda de -0.8pp; 7%.")
    assert [(round(x, 4), c) for _, x, c in v] == [(11.65, 2), (0.44, 2), (-0.8, 1), (7.0, 0)]

def test_confere_contra_fontes():
    fontes = {"carteira_base": {"retorno": 0.1165, "volatilidade": 0.064}, "ganho": 0.0044, "vol_esperada": 0.07}
    assert numeros_sem_fonte("Retorno de 11,65%, vol. de 6,4%, ganho de 0,44 p.p., perfil de 7%.", fontes) == []
    assert numeros_sem_fonte("Retorno de 13,2%.", fontes) == ["13,2%"]

def test_arredondamento_pelas_casas_citadas():
    assert numeros_sem_fonte("cerca de 12%", {"r": 0.1165}) == []
    assert numeros_sem_fonte("cerca de 11,7%", {"r": 0.1165}) == []
    assert numeros_sem_fonte("cerca de 11,8%", {"r": 0.1165}) == ["11,8%"]

def test_sinal_e_ignora_patrimonio():
    assert numeros_sem_fonte("caiu 0,8 p.p.", {"d": -0.008}) == []
    assert numeros_sem_fonte("100%", {"patrimonio": 25_000_000, "soma": 1.0}) == []
