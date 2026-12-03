import math
import time

import numpy as np
import pandas as pd
import pytest

from montecarlo import MotorErro
from montecarlo.motor import simular_carteiras


def _sintetico(k: int, semente: int = 1):
    rng = np.random.default_rng(semente)
    A = rng.normal(size=(k, k))
    cov = A @ A.T / k * 0.01
    nomes = [f"A{i}" for i in range(k)]
    mu = pd.Series(rng.normal(0.10, 0.05, k), index=nomes)
    return mu, pd.DataFrame(cov, index=nomes, columns=nomes), 0.05


def test_formato_da_nuvem(mu3, cov3, rf3):
    nuvem = simular_carteiras(mu3, cov3, rf3, n=500)
    assert list(nuvem.columns) == ["retorno", "volatilidade", "sharpe", "A", "B", "C"]
    assert len(nuvem) == 500


def test_pesos_nao_negativos_e_somam_1(mu3, cov3, rf3):
    nuvem = simular_carteiras(mu3, cov3, rf3, n=2000)
    W = nuvem[["A", "B", "C"]].to_numpy()
    assert (W >= 0).all()
    assert np.allclose(W.sum(axis=1), 1.0, atol=1e-12)


def test_metricas_batem_com_laco_em_python_puro(mu3, cov3, rf3):
    nuvem = simular_carteiras(mu3, cov3, rf3, n=200)
    ativos = list(mu3.index)
    for _, linha in nuvem.iterrows():
        w = [linha[a] for a in ativos]
        ret = sum(w[i] * mu3[ativos[i]] for i in range(3))
        var = sum(
            w[i] * w[j] * cov3.loc[ativos[i], ativos[j]] for i in range(3) for j in range(3)
        )
        vol = math.sqrt(var)
        assert abs(linha["retorno"] - ret) < 1e-12
        assert abs(linha["volatilidade"] - vol) < 1e-12
        assert abs(linha["sharpe"] - (ret - rf3) / vol) < 1e-10


def test_dois_ativos_formula_fechada():
    mu = pd.Series({"X": 0.12, "Y": 0.08})
    s1, s2, rho = 0.20, 0.10, 0.4
    cov = pd.DataFrame(
        [[s1**2, rho * s1 * s2], [rho * s1 * s2, s2**2]], index=["X", "Y"], columns=["X", "Y"]
    )
    nuvem = simular_carteiras(mu, cov, 0.05, n=100)
    w1, w2 = nuvem["X"].to_numpy(), nuvem["Y"].to_numpy()
    esperado = np.sqrt(w1**2 * s1**2 + w2**2 * s2**2 + 2 * w1 * w2 * rho * s1 * s2)
    assert np.allclose(nuvem["volatilidade"], esperado, atol=1e-12)


def test_mesma_semente_mesma_nuvem(mu3, cov3, rf3):
    a = simular_carteiras(mu3, cov3, rf3, n=300, semente=7)
    b = simular_carteiras(mu3, cov3, rf3, n=300, semente=7)
    c = simular_carteiras(mu3, cov3, rf3, n=300, semente=8)
    pd.testing.assert_frame_equal(a, b)
    assert not a["retorno"].equals(c["retorno"])


def test_sem_semente_sorteia_diferente(mu3, cov3, rf3):
    a = simular_carteiras(mu3, cov3, rf3, n=300, semente=None)
    b = simular_carteiras(mu3, cov3, rf3, n=300, semente=None)
    assert not a["retorno"].equals(b["retorno"])


def test_pesos_iguais_para_qualquer_mu_e_cov_com_a_mesma_semente(mu3, cov3, rf3):
    a = simular_carteiras(mu3, cov3, rf3, n=300)
    b = simular_carteiras(mu3 * 2, cov3 * 1.5, rf3, n=300)
    np.testing.assert_allclose(a[["A", "B", "C"]].to_numpy(), b[["A", "B", "C"]].to_numpy())


def test_alpha_menor_concentra(mu3, cov3, rf3):
    difuso = simular_carteiras(mu3, cov3, rf3, n=3000, alpha=1.0)
    concentrado = simular_carteiras(mu3, cov3, rf3, n=3000, alpha=0.1)
    assert (
        concentrado[["A", "B", "C"]].max(axis=1).mean()
        > difuso[["A", "B", "C"]].max(axis=1).mean()
    )


def test_vinte_ativos_em_menos_de_dez_segundos():
    mu, cov, rf = _sintetico(20)
    t = time.perf_counter()
    nuvem = simular_carteiras(mu, cov, rf, n=10_000)
    assert time.perf_counter() - t < 10
    assert len(nuvem) == 10_000 and nuvem.shape[1] == 23


def test_dois_ativos_funciona():
    mu, cov, rf = _sintetico(2)
    assert len(simular_carteiras(mu, cov, rf, n=10)) == 10


@pytest.mark.parametrize("k", [1, 21])
def test_fora_do_limite_de_ativos(k):
    mu, cov, rf = _sintetico(k)
    with pytest.raises(MotorErro) as e:
        simular_carteiras(mu, cov, rf, n=10)
    assert e.value.code == "ativos_fora_do_limite"


@pytest.mark.parametrize(
    "kw",
    [
        {"n": 0},
        {"n": 200_001},
        {"n": 2.5},
        {"n": True},
        {"alpha": 0},
        {"alpha": -1},
        {"alpha": "1"},
        {"semente": -1},
        {"semente": 1.5},
    ],
)
def test_parametros_invalidos(mu3, cov3, rf3, kw):
    with pytest.raises(MotorErro) as e:
        simular_carteiras(mu3, cov3, rf3, **kw)
    assert e.value.code == "entrada_invalida"


def test_volatilidade_zero_da_sharpe_nan():
    mu = pd.Series({"X": 0.1, "Y": 0.1})
    cov = pd.DataFrame(0.0, index=["X", "Y"], columns=["X", "Y"])
    nuvem = simular_carteiras(mu, cov, 0.05, n=5)
    assert nuvem["sharpe"].isna().all()
    assert (nuvem["volatilidade"] == 0).all()
