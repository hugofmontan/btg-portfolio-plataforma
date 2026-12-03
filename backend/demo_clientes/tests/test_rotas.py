import json
import os

import pytest
from fastapi.testclient import TestClient
from demo_clientes import gerador, rotas
from demo_clientes.app import app   # carrega backend/.env: com ele, OPENAI_API_KEY é a chave real
from demo_clientes.llm import Chamada, Resposta
from demo_clientes.tests.conftest import LLMFalsa

@pytest.fixture
def cli(tmp_path, monkeypatch):
    gerador.gerar(raiz=tmp_path)
    monkeypatch.setattr(rotas, "RAIZ", tmp_path)
    monkeypatch.setattr(rotas, "ENSAIO", None)
    monkeypatch.setattr(rotas, "obter_llm", lambda: None)   # nenhum teste chega à OpenAI; quem precisa troca
    return TestClient(app)

def _vazou_a_chave(corpo: str) -> bool:
    """`sk-` ou o valor de OPENAI_API_KEY no corpo. Só um bool: a falha não imprime o corpo nem a chave."""
    chave = (os.environ.get("OPENAI_API_KEY") or "").strip()
    return "sk-" in corpo or (bool(chave) and chave in corpo)

def test_api_original_continua(cli):
    assert cli.get("/saude").json() == {"status": "ok"}

def test_fixture_nao_deixa_chegar_a_openai(cli):
    assert rotas.obter_llm() is None

def test_lista(cli):
    r = cli.get("/clientes").json()
    assert [c["perfil_declarado"] for c in r["clientes"]] == ["P1", "P2", "P3", "P4", "P5"]
    assert r["llm"]["configurado"] in (True, False)
    vazou = _vazou_a_chave(json.dumps(r))
    assert not vazou, "a chave (ou um trecho 'sk-') apareceu no corpo de GET /clientes"

def test_detalhe_e_404(cli):
    d = cli.get("/clientes/carlos-almeida").json()
    assert set(d) == {"ficha", "historico", "anotacoes", "contexto", "alertas", "indice", "memoria"}
    assert len(d["indice"]) == 3 and set(d["indice"][0]) == {"id", "tipo", "data", "titulo", "resumo"}
    e = cli.get("/clientes/nao-existe")
    assert e.status_code == 404 and e.json()["code"] == "cliente_desconhecido"

def test_chat_sem_chave_503(cli, monkeypatch):
    monkeypatch.setattr(rotas, "obter_llm", lambda: None)
    r = cli.post("/clientes/carlos-almeida/chat", json={"mensagens": [{"papel": "banker", "texto": "oi"}]})
    assert r.status_code == 503 and r.json()["code"] == "chave_ausente"

def test_chat_com_llm_falsa(cli, monkeypatch):
    class F:
        modelo = "falsa"
        def completar(self, m, f): return Resposta(texto="Olá.", chamadas=[])
    monkeypatch.setattr(rotas, "obter_llm", lambda: F())
    r = cli.post("/clientes/carlos-almeida/chat", json={"mensagens": [{"papel": "banker", "texto": "oi"}]})
    assert r.status_code == 200 and r.json()["resposta"] == "Olá." and r.json()["modelo"] == "falsa"

def test_anotacao(cli):
    r = cli.post("/clientes/carlos-almeida/anotacoes", json={"titulo": "Revisão", "texto": "Em 3 meses"})
    assert r.status_code == 200 and r.json()["origem"] == "chat"
    assert cli.get("/clientes/carlos-almeida").json()["anotacoes"][-1]["titulo"] == "Revisão"
    assert cli.post("/clientes/carlos-almeida/anotacoes", json={"titulo": "", "texto": "x"}).status_code == 400

def test_chat_devolve_conversa_id_e_uso_e_encadeia(cli, monkeypatch):
    llm = LLMFalsa([Resposta(texto="Primeira.", chamadas=[]), Resposta(texto="Segunda.", chamadas=[])])
    monkeypatch.setattr(rotas, "obter_llm", lambda: llm)
    r = cli.post("/clientes/carlos-almeida/chat", json={"mensagens": [{"papel": "banker", "texto": "oi"}]}).json()
    assert r["conversa_id"] and r["uso"] == {"chamadas": 1, "tokens_entrada": 1000, "tokens_cache": 0, "tokens_saida": 50,
                                             "modelo": "falsa"}
    corpo = {"mensagens": [{"papel": "banker", "texto": "oi"}, {"papel": "assistente", "texto": "Primeira."},
                           {"papel": "banker", "texto": "e?"}], "conversa_id": r["conversa_id"]}
    r2 = cli.post("/clientes/carlos-almeida/chat", json=corpo).json()
    assert r2["conversa_id"] == r["conversa_id"] and llm.pedidos[1]["anterior"] == "resp_1"
    assert r2["uso"]["tokens_cache"] == 500


def test_anotacao_com_tipo_reescreve_a_memoria_so_na_aprovacao(cli, tmp_path, monkeypatch):
    llm = LLMFalsa([Resposta(texto=None, chamadas=[Chamada("t1", "propor_nota", {"titulo": "Revisão", "texto": "Em 3 meses.", "tipo": "decisao"})]),
                    Resposta(texto="Proposta.", chamadas=[])], roteiro_aux=["- Memória nova com a revisão."])
    monkeypatch.setattr(rotas, "obter_llm", lambda: llm)
    r = cli.post("/clientes/carlos-almeida/chat", json={"mensagens": [{"papel": "banker", "texto": "anote"}]}).json()
    assert r["nota_proposta"]["tipo"] == "decisao"
    # propor não grava nada: a memória que o gerador escreveu continua igual e o auxiliar não foi chamado
    memoria_do_gerador = (tmp_path / "carlos-almeida" / "memoria.md").read_text(encoding="utf-8")
    assert memoria_do_gerador and "Memória nova" not in memoria_do_gerador and llm.auxiliares == []
    n = cli.post("/clientes/carlos-almeida/anotacoes", json={"titulo": "Revisão", "texto": "Em 3 meses.", "tipo": "decisao"}).json()
    assert n["tipo"] == "decisao" and n["origem"] == "chat" and n["id"].endswith("-revisao")
    assert (tmp_path / "carlos-almeida" / "memoria.md").read_text(encoding="utf-8").strip() == "- Memória nova com a revisão."
    assert len(llm.auxiliares) == 1 and "Revisão" in llm.auxiliares[0][1]
    d = cli.get("/clientes/carlos-almeida").json()
    assert d["memoria"] == "- Memória nova com a revisão." and d["indice"][-1]["tipo"] == "decisao"
    assert cli.post("/clientes/carlos-almeida/anotacoes", json={"titulo": "x", "texto": "y", "tipo": "fofoca"}).status_code == 400


def test_anotacao_sem_llm_gera_memoria_basica(cli, tmp_path):
    cli.post("/clientes/carlos-almeida/anotacoes", json={"titulo": "Revisão", "texto": "Em 3 meses."})
    mem = (tmp_path / "carlos-almeida" / "memoria.md").read_text(encoding="utf-8")
    assert "Carlos Almeida" in mem and "Em 3 meses." in mem and len(mem.encode("utf-8")) <= 1536


def test_lista_traz_horizonte_desde_e_banker(cli):
    """Task 9: os cartões da aba Clientes mostram horizonte, ano de entrada e banker (aditivo ao §6)."""
    carlos = next(c for c in cli.get("/clientes").json()["clientes"] if c["id"] == "carlos-almeida")
    assert carlos["horizonte_anos"] == 5
    assert carlos["cliente_desde"] == "2021-08-16"
    assert carlos["banker"] == "Ricardo Lacerda"


# ------------------------------------------------------- suitability em dois eixos e acompanhamento (26/11)

RESPOSTAS = {"horizonte": 3, "liquidez": 5, "fatia": 1, "dependencia_renda": 1, "idade": 2,
             "queda_10": 1, "queda_20": 1, "experiencia": 1, "pares": 1}


def test_get_suitability_traz_bloco_itens_e_pares(cli):
    r = cli.get("/clientes/carlos-almeida/suitability")
    assert r.status_code == 200
    d = r.json()
    assert d["suitability"]["perfil"] == "P1" and d["suitability"]["capacidade"]["nivel"] == "P2"
    assert d["perfil_declarado"] == "P1" and [i["id"] for i in d["itens"]][:2] == ["horizonte", "liquidez"]
    assert [p["id"] for p in d["pares"]] == ["P1-P2", "P2-P3", "P3-P4", "P4-P5"] and "pior_12m" in d["pares"][0]["de"]
    assert cli.get("/clientes/nao-existe/suitability").status_code == 404


def test_extrair_suitability_usa_o_modelo_auxiliar_e_nao_grava(cli, monkeypatch, tmp_path):
    proposta = json.dumps({"itens": {"dependencia_renda": {"pontos": 1, "evidencia": {"trecho": "renda da família",
                                                                                      "nota": "2025-09-15-reuniao-de-suitability"}, "confianca": 0.8}}})
    monkeypatch.setattr(rotas, "obter_llm", lambda: LLMFalsa(roteiro_aux=[proposta]))
    antes = (tmp_path / "carlos-almeida" / "ficha.json").read_text(encoding="utf-8")
    r = cli.post("/clientes/carlos-almeida/suitability/extrair")
    assert r.status_code == 200
    por_id = {i["id"]: i for i in r.json()["itens"]}
    assert por_id["dependencia_renda"]["proposta"]["pontos"] == 1 and por_id["dependencia_renda"]["proposta"]["origem"] == "notas"
    assert por_id["idade"]["proposta"]["origem"] == "ficha" and por_id["pares"]["proposta"] is None
    assert (tmp_path / "carlos-almeida" / "ficha.json").read_text(encoding="utf-8") == antes
    # sem chave: só a ficha, com aviso, ainda 200
    monkeypatch.setattr(rotas, "obter_llm", lambda: None)
    r = cli.post("/clientes/carlos-almeida/suitability/extrair").json()
    assert r["aviso"] and r["itens"]


def test_confirmar_suitability_grava_e_aplica_perfil(cli):
    r = cli.post("/clientes/rafael-moreira/suitability", json={"respostas": RESPOSTAS, "aplicar_perfil": False})
    assert r.status_code == 200
    d = r.json()
    assert d["suitability"]["perfil"] == "P1" and d["suitability"]["confirmado_por"] == "banker" and d["perfil_declarado"] == "P5"
    assert d["nota"]["tipo"] == "decisao" and d["nota"]["titulo"].startswith("Perfil confirmado P1")
    cliente = cli.get("/clientes/rafael-moreira").json()
    assert cliente["ficha"]["perfil_declarado"] == "P5" and cliente["indice"][-1]["tipo"] == "decisao"
    assert "perfil_declarado" in [i["id"] for i in cliente["ficha"]["suitability"]["inconsistencias"]]
    r = cli.post("/clientes/rafael-moreira/suitability", json={"respostas": RESPOSTAS, "aplicar_perfil": True}).json()
    assert r["perfil_declarado"] == "P1" and r["suitability"]["inconsistencias"] == []
    assert cli.get("/clientes/rafael-moreira").json()["ficha"]["perfil_declarado"] == "P1"
    lista = {c["id"]: c["perfil_declarado"] for c in cli.get("/clientes").json()["clientes"]}
    assert lista["rafael-moreira"] == "P1"   # a lista reflete o perfil declarado novo


def test_confirmar_suitability_invalida_400(cli):
    r = cli.post("/clientes/carlos-almeida/suitability", json={"respostas": {"horizonte": 3}})
    assert r.status_code == 400 and r.json()["code"] == "entrada_invalida" and "Faltam" in r.json()["message"]
    r = cli.post("/clientes/carlos-almeida/suitability", json={"respostas": {**RESPOSTAS, "queda_10": 3}})
    assert r.status_code == 400


def test_acompanhamento_lista_por_severidade_com_indice(cli):
    r = cli.get("/acompanhamento")
    assert r.status_code == 200
    linhas = r.json()["clientes"]
    assert len(linhas) == 5 and linhas[0]["severidade_maxima"] == "alta"
    pesos = {"alta": 3, "media": 2, "baixa": 1, "nenhuma": 0}
    assert [pesos[l["severidade_maxima"]] for l in linhas] == sorted((pesos[l["severidade_maxima"]] for l in linhas), reverse=True)
    for l in linhas:
        assert {"id", "nome", "perfil_declarado", "perfil_carteira", "alertas", "ultima_nota", "notas_por_tipo", "indice"} <= set(l)
        assert all("detalhe" in a for a in l["alertas"]) and l["ultima_nota"]["id"] == l["indice"][-1]["id"]
    assert not _vazou_a_chave(json.dumps(r.json()))
