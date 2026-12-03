"""Performance histórica da carteira do cliente (`demo_clientes/performance.py`, GET /clientes/{id}/performance)."""

import numpy as np
import pytest
from fastapi.testclient import TestClient

from demo_clientes import gerador, kb, performance, rotas
from demo_clientes.app import app
from montecarlo.dados import CDI


@pytest.fixture(scope="module")
def carlos(tmp_path_factory):
    raiz = tmp_path_factory.mktemp("kb")
    gerador.gerar(raiz=raiz)
    ficha = kb.ler_ficha("carlos-almeida", raiz)
    return ficha, performance.performance_da_carteira(ficha["carteira"], ficha["perfil_declarado"])


def test_periodos_e_linhas(carlos):
    _, d = carlos
    assert [p["id"] for p in d["periodos"]] == ["12m", "36m", "60m", "tudo"]
    for p in d["periodos"]:
        assert [l["id"] for l in p["linhas"]] == ["carteira", "sugerida", "perfil", "cdi", "ibov"]
        for l in p["linhas"]:
            assert l["base100"]["valores"][0] == pytest.approx(100.0)
            assert len(l["base100"]["datas"]) <= performance.MAX_PONTOS
        assert "queda" in p["linhas"][0] and max(p["linhas"][0]["queda"]["valores"]) <= 1e-9


def test_acumulado_bate_com_a_base100_e_com_os_anos(carlos):
    _, d = carlos
    tudo = d["periodos"][-1]["linhas"][0]
    acumulado = tudo["metricas"]["retorno_acumulado"]
    assert tudo["base100"]["valores"][-1] == pytest.approx(100 * (1 + acumulado), abs=1e-3)
    por_ano = np.prod([1 + a["carteira"] for a in d["anos"]]) - 1
    assert por_ano == pytest.approx(acumulado, abs=1e-5)


def test_carteira_rebalanceada_diariamente(carlos):
    ficha, d = carlos
    r = performance._retornos()
    w = np.array([ficha["carteira"].get(a, 0.0) for a in r.columns])
    rp = r.to_numpy() @ (w / w.sum())
    esperado = float(np.prod(1 + rp) - 1)
    assert d["periodos"][-1]["linhas"][0]["metricas"]["retorno_acumulado"] == pytest.approx(esperado, abs=1e-6)
    cdi = float(np.prod(1 + r[CDI].to_numpy()) - 1)
    assert d["periodos"][-1]["linhas"][3]["metricas"]["retorno_acumulado"] == pytest.approx(cdi, abs=1e-6)


def test_janelas_de_12_meses_so_em_periodo_maior(carlos):
    _, d = carlos
    doze = d["periodos"][0]["linhas"][0]["metricas"]
    assert doze["pior_12m"] is None and doze["melhor_12m"] is None
    tudo = d["periodos"][-1]["linhas"][0]["metricas"]
    assert tudo["pior_12m"] <= tudo["melhor_12m"]


def test_contribuicao_soma_os_pesos(carlos):
    _, d = carlos
    assert sum(c["peso"] for c in d["contribuicao"]) == pytest.approx(1.0, abs=1e-6)


def test_rota_e_404(tmp_path, monkeypatch):
    gerador.gerar(raiz=tmp_path)
    monkeypatch.setattr(rotas, "RAIZ", tmp_path)
    cli = TestClient(app)
    r = cli.get("/clientes/carlos-almeida/performance")
    assert r.status_code == 200 and r.json()["perfil"] == "P1"
    e = cli.get("/clientes/nao-existe/performance")
    assert e.status_code == 404 and e.json()["code"] == "cliente_desconhecido"


def test_sugerida_do_perfil(carlos):
    _, d = carlos
    s = d["sugerida"]
    assert s["perfil"] == "P1" and abs(sum(s["pesos"].values()) - 1) < 1e-9
    assert abs(sum(s["classes"].values()) - 1) < 1e-6
    vol = d["periodos"][-1]["linhas"][1]["metricas"]["volatilidade"]
    assert vol == pytest.approx(0.01, abs=0.002)  # a sugerida tem a vol esperada do P1


def test_risco_vol12_e_queda(carlos):
    _, d = carlos
    risco = d["risco"]
    assert risco["regime"] == {"inf": 0.0, "sup": pytest.approx(0.0175)}
    assert risco["alvo"]["vol"] == pytest.approx(0.01)
    assert set(risco["vol12"]) == {"carteira", "sugerida", "perfil"}
    assert set(risco["queda"]) == {"carteira", "sugerida"}
    # a redução guarda o fundo da maior queda: o mínimo bate com a queda máxima do período inteiro
    tudo = d["periodos"][-1]["linhas"][0]["metricas"]["queda_maxima"]
    assert min(risco["queda"]["carteira"]["valores"]) == pytest.approx(100 * tudo, abs=1e-3)
    assert max(risco["vol12"]["carteira"]["valores"]) > 0


def test_nota_por_id_e_upload_do_banker(tmp_path, monkeypatch):
    gerador.gerar(raiz=tmp_path)
    monkeypatch.setattr(rotas, "RAIZ", tmp_path)
    monkeypatch.setattr(rotas, "obter_llm", lambda: None)
    cli = TestClient(app)
    nid = kb.indice("carlos-almeida", tmp_path)[0]["id"]
    n = cli.get(f"/clientes/carlos-almeida/notas/{nid}").json()
    assert n["id"] == nid and n["texto"]
    assert cli.get("/clientes/carlos-almeida/notas/2020-01-01-nao-existe").json()["code"] == "nota_desconhecida"
    longo = "Ata da reunião. " * 300  # passa do limite de 2.000 do chat, cabe no do banker
    r = cli.post("/clientes/carlos-almeida/anotacoes", json={"titulo": "Ata", "texto": longo, "tipo": "reuniao", "origem": "banker"})
    assert r.status_code == 200 and r.json()["origem"] == "banker"
    r = cli.post("/clientes/carlos-almeida/anotacoes", json={"titulo": "Ata", "texto": longo, "tipo": "reuniao"})
    assert r.status_code == 400


def test_recente_bate_com_a_conta_a_mao(carlos):
    ficha, _ = carlos
    d = performance.recente_da_carteira(ficha["carteira"])
    assert [j["id"] for j in d["janelas"]] == ["mes", "m3", "ano", "m12", "m24"]
    r = performance._retornos()
    w = np.array([ficha["carteira"].get(a, 0.0) for a in r.columns])
    rp = r.to_numpy() @ (w / w.sum())
    fim = r.index[-1]
    assert d["fim"] == fim.date().isoformat()
    for j in d["janelas"]:
        # retornos dos pregões depois da data de início (a base é o último preço até ela)
        dentro = r.index > j["desde"]
        assert j["carteira"] == pytest.approx(float(np.prod(1 + rp[dentro]) - 1), abs=1e-6)
        assert j["cdi"] == pytest.approx(float(np.prod(1 + r[CDI].to_numpy()[dentro]) - 1), abs=1e-6)
    assert next(j for j in d["janelas"] if j["id"] == "ano")["desde"] == f"{fim.year - 1}-12-31"


def test_recente_doze_meses_em_base100(carlos):
    ficha, _ = carlos
    d = performance.recente_da_carteira(ficha["carteira"])
    s = d["doze_meses"]
    assert len(s["datas"]) == len(s["carteira"]) == len(s["cdi"]) <= performance.PONTOS_SPARK
    assert s["carteira"][0] == pytest.approx(100.0) and s["cdi"][0] == pytest.approx(100.0)
    m12 = next(j for j in d["janelas"] if j["id"] == "m12")
    assert s["carteira"][-1] == pytest.approx(100 * (1 + m12["carteira"]), abs=1e-2)
    assert s["cdi"][-1] == pytest.approx(100 * (1 + m12["cdi"]), abs=1e-2)
    assert s["datas"][-1] == d["fim"]


def test_lista_de_clientes_traz_o_recente(tmp_path, monkeypatch):
    gerador.gerar(raiz=tmp_path)
    monkeypatch.setattr(rotas, "RAIZ", tmp_path)
    lista = TestClient(app).get("/clientes").json()["clientes"]
    assert lista and all(len(c["recente"]["janelas"]) == 5 for c in lista)


def test_linha_do_ibov_e_o_proprio_indice(carlos):
    _, d = carlos
    r = performance._retornos()
    tudo = next(l for l in d["periodos"][-1]["linhas"] if l["id"] == "ibov")
    assert tudo["metricas"]["retorno_acumulado"] == pytest.approx(float(np.prod(1 + r["IBOV"].to_numpy()) - 1), abs=1e-6)
    assert "ibov" not in d["risco"]["vol12"]

