import numpy as np
import pytest

from montecarlo import MotorErro
from montecarlo.entrada import validar_mu_cov_rf


def test_aceita_entrada_boa(mu3, cov3, rf3):
    validar_mu_cov_rf(mu3, cov3, rf3)


@pytest.mark.parametrize("mu", [[0.1, 0.2], "x", None])
def test_mu_fora_do_tipo(mu, cov3, rf3):
    with pytest.raises(MotorErro) as e:
        validar_mu_cov_rf(mu, cov3, rf3)
    assert e.value.code == "entrada_invalida"


def test_cov_fora_do_tipo(mu3, rf3):
    with pytest.raises(MotorErro) as e:
        validar_mu_cov_rf(mu3, np.eye(3), rf3)
    assert e.value.code == "entrada_invalida"


def test_nan_em_mu(mu3, cov3, rf3):
    mu3["A"] = np.nan
    with pytest.raises(MotorErro) as e:
        validar_mu_cov_rf(mu3, cov3, rf3)
    assert e.value.code == "entrada_invalida"


def test_infinito_em_cov(mu3, cov3, rf3):
    cov3.loc["A", "A"] = np.inf
    with pytest.raises(MotorErro) as e:
        validar_mu_cov_rf(mu3, cov3, rf3)
    assert e.value.code == "entrada_invalida"


@pytest.mark.parametrize("rf", [True, "0.1", None, float("nan")])
def test_rf_invalido(mu3, cov3, rf):
    with pytest.raises(MotorErro) as e:
        validar_mu_cov_rf(mu3, cov3, rf)
    assert e.value.code == "entrada_invalida"


def test_ordens_diferentes(mu3, cov3, rf3):
    with pytest.raises(MotorErro) as e:
        validar_mu_cov_rf(mu3, cov3.loc[["B", "A", "C"], ["B", "A", "C"]], rf3)
    assert e.value.code == "ativos_divergentes"


def test_cov_nao_quadrada(mu3, cov3, rf3):
    with pytest.raises(MotorErro) as e:
        validar_mu_cov_rf(mu3, cov3[["A", "B"]], rf3)
    assert e.value.code == "ativos_divergentes"


def test_cov_assimetrica(mu3, cov3, rf3):
    cov3.loc["A", "B"] += 1e-3
    with pytest.raises(MotorErro) as e:
        validar_mu_cov_rf(mu3, cov3, rf3)
    assert e.value.code == "covariancia_invalida"


def test_variancia_negativa(mu3, cov3, rf3):
    cov3.loc["A", "A"] = -0.01
    with pytest.raises(MotorErro) as e:
        validar_mu_cov_rf(mu3, cov3, rf3)
    assert e.value.code == "covariancia_invalida"
