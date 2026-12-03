"""Carteiras sugeridas por perfil (`montecarlo/sugeridas.py`, `data/carteiras_sugeridas.json`).

O arquivo é gerado pela CLI (a busca leva minutos); estes testes conferem que ele continua valendo para
a base atual: regras da busca, volatilidade igual à esperada do perfil e nuvem no regime.
"""

import numpy as np
import pytest
from fastapi.testclient import TestClient

from montecarlo import sugeridas
from montecarlo.api import app
from montecarlo.mercado import preparar_mercado
from montecarlo.perfis import PERFIS

pytestmark = pytest.mark.skipif(not sugeridas.ARQUIVO.is_file(), reason="rode python -m montecarlo.sugeridas")


@pytest.fixture(scope="module")
def carteiras():
    return {c["perfil"]: c for c in sugeridas.carteiras_sugeridas()["carteiras"]}


def test_uma_por_perfil(carteiras):
    assert sorted(carteiras) == sorted(PERFIS)


def test_regras_da_busca(carteiras):
    for c in carteiras.values():
        pesos = c["pesos"]
        assert abs(sum(pesos.values()) - 1) < 1e-9
        assert 3 <= len(pesos) <= 5
        assert not set(pesos) & set(sugeridas.FORA)
        for ativo, w in pesos.items():
            assert w >= sugeridas.PISO - 1e-9
            assert ativo == "CDI" or w <= sugeridas.TETO + 1e-9
            # passos de 0,5 p.p.
            assert abs(w / sugeridas.PASSO - round(w / sugeridas.PASSO)) < 1e-6


def test_volatilidade_na_esperada_do_perfil(carteiras):
    m = preparar_mercado()
    for pid, c in carteiras.items():
        w = np.array([c["pesos"].get(a, 0.0) for a in m.cov.index])
        vol = float(np.sqrt(w @ m.cov.to_numpy(dtype=float) @ w))
        # o arredondamento a 0,5 p.p. desloca a vol em centésimos de ponto
        assert abs(vol - PERFIS[pid].vol_esperada) < 0.001, pid
        assert abs(vol - c["volatilidade"]) < 1e-6, pid


def test_nuvem_no_regime(carteiras):
    for pid, c in carteiras.items():
        frac, _, _ = sugeridas.fracao_no_regime(c["pesos"], pid)
        assert frac >= sugeridas.FRACAO_MINIMA, pid
        assert abs(frac - c["fracao_no_regime"]) < 1e-9, pid


def test_regimes_sao_os_do_perfil_mais_proximo():
    r = sugeridas.regimes()
    assert r["P1"] == (0.0, pytest.approx(0.0175))
    assert r["P3"] == (pytest.approx(0.0325), pytest.approx(0.0475))
    assert r["P5"][1] == float("inf")


def test_api_perfis_devolve_as_sugeridas():
    corpo = TestClient(app).get("/perfis").json()
    assert [c["perfil"] for c in corpo["sugeridas"]["carteiras"]] == list(PERFIS)
