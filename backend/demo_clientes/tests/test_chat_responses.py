"""Arquitetura de chamadas de 26/11/2026 (DESIGN §11): ferramentas primeiro, prefixo estável, Responses API
com `previous_response_id`, resumo rolante, dois modelos e log de tokens. A LLM falsa do conftest tem as
duas interfaces; a dos testes antigos (`test_chat.py`) só `completar`, e continua coberta (fallback)."""

import json

import pytest

from demo_clientes import chat, gerador, kb, uso
from demo_clientes.llm import Chamada, Resposta
from demo_clientes.tests.conftest import LLMFalsa
from montecarlo.erros import MotorErro


@pytest.fixture(scope="module")
def raiz(tmp_path_factory):
    r = tmp_path_factory.mktemp("dados")
    gerador.gerar(raiz=r)
    return r


@pytest.fixture(autouse=True)
def sem_modo_de_ensaio(monkeypatch):
    monkeypatch.delenv("DEMO_ENSAIO", raising=False)


def _banker(*textos):
    """Conversa alternada banker/assistente terminando numa pergunta do banker."""
    msgs = []
    for i, t in enumerate(textos):
        msgs.append({"papel": "banker" if i % 2 == 0 else "assistente", "texto": t})
    return msgs


def _texto(r):
    return Resposta(texto=r, chamadas=[])


def _chamada(nome, **args):
    return Resposta(texto=None, chamadas=[Chamada(f"t-{nome}", nome, args)])


def _saida(llm, i=-1):
    """A `function_call_output` enviada à LLM no pedido `i`, já decodificada."""
    item = llm.pedidos[i]["entrada"][-1]
    assert item["type"] == "function_call_output"
    return json.loads(item["output"])


# ----------------------------------------------------------------------- prefixo estável


def test_instrucoes_curtas_estaveis_e_sem_a_kb_inteira(raiz):
    from demo_clientes.contexto import kb_completa
    k = kb_completa("carlos-almeida", raiz)
    a, b = chat.instrucoes(k), chat.instrucoes(k)
    assert a == b                                                  # byte a byte: o cache da OpenAI depende disso
    cab = chat.cabecalho_cliente(k)
    # ~3,7 KB e ~9,5 KB medidos em 26/11: o gerador grava a memória (~0,8 KB) e o cabeçalho ganhou o detalhe dos
    # alertas (+~0,7 KB) e a suitability em dois eixos
    assert cab in a and len(cab.encode("utf-8")) <= 4096 and len(a.encode("utf-8")) <= 10240
    assert "Carlos Almeida" in cab and "P1" in cab and "carlos-almeida" in cab and "problema_plantado" not in a
    for n in kb.indice("carlos-almeida", raiz):                    # o índice vai no cabeçalho; o texto, não
        assert n["id"] in cab and n["resumo"] in cab
    assert "Ficou combinado rever a posição" not in a              # texto das notas só por ler_nota
    assert '"estresse"' not in a and "percentis" not in a          # contexto numérico só por ferramenta
    assert "Sugestão para discussão com o cliente; não é recomendação (Res. CVM 20/2021)." in a


def test_cabecalho_traz_o_detalhe_dos_alertas_e_a_suitability_em_dois_eixos(raiz):
    """26/11: "explique o alerta" responde sem rodada de ferramenta porque o detalhe (com os números) já vai no
    cabeçalho; e o perfil aparece com os dois eixos, não com a soma de pontos."""
    from demo_clientes.contexto import kb_completa
    k = kb_completa("carlos-almeida", raiz)
    cab = chat.cabecalho_cliente(k)
    for a in k["alertas"]:
        assert f"{a['titulo']} [{a['id']}, {a['severidade']}]: {a['detalhe']}" in cab
    assert "fora_do_perfil" in cab and "desvio_classe" in cab and "p.p." in cab
    assert "capacidade P2, tolerância P1 → perfil P1 (limitante tolerância)" in cab and "pontos)" not in cab
    sem = chat.cabecalho_cliente({**k, "alertas": []})
    assert "- Alertas: nenhum." in sem


def test_cabecalho_traz_memoria_quando_existe(raiz):
    from demo_clientes.contexto import kb_completa
    kb.gravar_memoria("marina-teles", "- Fato consolidado de teste.", raiz)
    try:
        assert "- Fato consolidado de teste." in chat.instrucoes(kb_completa("marina-teles", raiz))
    finally:
        (raiz / "marina-teles" / "memoria.md").unlink()


# ---------------------------------------------------------------------------- ferramentas


def test_lista_de_ferramentas_e_formatos():
    nomes = [f["name"] for f in chat.FERRAMENTAS_RESPONSES]
    assert nomes == ["ler_nota", "buscar_kb", "contexto_numerico", "simular_carteira", "propor_nota"]
    assert [f["function"]["name"] for f in chat.FERRAMENTAS] == nomes          # mesmo conjunto na Chat Completions
    secoes = chat.FERRAMENTAS_RESPONSES[2]["parameters"]["properties"]["secao"]["enum"]
    assert secoes == ["carteira_base", "perfil_btg", "desvio_classes", "comparacao_fronteira", "estresse", "alertas", "janela"]
    assert chat.FERRAMENTAS_RESPONSES[4]["parameters"]["properties"]["tipo"]["enum"] == list(kb.TIPOS_NOTA)


def test_ler_nota_devolve_texto_ficha_e_erro_para_id_desconhecido(raiz):
    nid = kb.indice("carlos-almeida", raiz)[1]["id"]
    llm = LLMFalsa([_chamada("ler_nota", id=nid), _chamada("ler_nota", id="ficha"), _chamada("ler_nota", id="xyz"),
                    _texto("Li a nota.")])
    r = chat.responder("carlos-almeida", _banker("O que ele pediu na ligação?"), llm=llm, raiz=raiz)
    assert r["resposta"] == "Li a nota."
    nota = _saida(llm, 1)
    assert nota["id"] == nid and "bolsa" in nota["texto"] and nota["tipo"] == "decisao"
    ficha = _saida(llm, 2)
    assert ficha["nome"] == "Carlos Almeida" and "problema_plantado" not in ficha
    erro = _saida(llm, 3)
    assert "erro" in erro and nid in erro["erro"]


def test_buscar_kb_devolve_ids_e_resumos(raiz):
    llm = LLMFalsa([_chamada("buscar_kb", consulta="sucessão holding"), _texto("Achei.")])
    chat.responder("carlos-almeida", _banker("Ele falou de sucessão?"), llm=llm, raiz=raiz)
    s = _saida(llm)
    assert s["resultados"] and s["resultados"][0]["id"].endswith("evento-de-vida")
    assert set(s["resultados"][0]) == {"id", "tipo", "data", "titulo", "resumo"}
    llm2 = LLMFalsa([_chamada("buscar_kb", consulta=""), _texto("ok")])
    chat.responder("carlos-almeida", _banker("?"), llm=llm2, raiz=raiz)
    assert "erro" in _saida(llm2)


@pytest.mark.parametrize("secao, chaves", [
    ("carteira_base", {"carteira_base", "perfil_proximo", "classes_da_carteira"}),
    ("perfil_btg", {"perfil_btg", "alvos_perfis"}),
    ("desvio_classes", {"desvio_classes", "classes_da_carteira", "classes_do_perfil_na_base"}),
    ("comparacao_fronteira", {"comparacao_fronteira", "maximo_sharpe", "variancia_minima"}),
    ("estresse", {"estresse", "leitura", "parametros"}),
    ("alertas", {"alertas"}),
    ("janela", {"janela", "rf", "parametros"}),
])
def test_contexto_numerico_por_secao(raiz, secao, chaves):
    llm = LLMFalsa([_chamada("contexto_numerico", secao=secao), _texto("ok")])
    chat.responder("carlos-almeida", _banker("números?"), llm=llm, raiz=raiz)
    s = _saida(llm)
    assert set(s) == chaves | {"secao"} and s["secao"] == secao
    assert "nuvem" not in json.dumps(s)


def test_contexto_numerico_secao_invalida(raiz):
    llm = LLMFalsa([_chamada("contexto_numerico", secao="tudo"), _texto("ok")])
    chat.responder("carlos-almeida", _banker("?"), llm=llm, raiz=raiz)
    s = _saida(llm)
    assert "erro" in s and "carteira_base" in s["erro"]


def test_propor_nota_com_tipo_e_tipo_invalido(raiz):
    llm = LLMFalsa([_chamada("propor_nota", titulo="Revisão", texto="Rever em 3 meses.", tipo="decisao"), _texto("Proposta.")])
    r = chat.responder("carlos-almeida", _banker("Anote que vamos rever em 3 meses."), llm=llm, raiz=raiz)
    assert r["nota_proposta"] == {"titulo": "Revisão", "texto": "Rever em 3 meses.", "tipo": "decisao"}
    assert kb.ler_anotacoes("carlos-almeida", raiz) == []                        # só propõe
    llm2 = LLMFalsa([_chamada("propor_nota", titulo="x", texto="y", tipo="fofoca"), _texto("ok")])
    r2 = chat.responder("carlos-almeida", _banker("anote"), llm=llm2, raiz=raiz)
    assert r2["nota_proposta"] is None and "tipo" in _saida(llm2)["erro"]
    llm3 = LLMFalsa([_chamada("propor_nota", titulo="x", texto="y"), _texto("ok")])    # sem tipo → anotacao
    assert chat.responder("carlos-almeida", _banker("anote"), llm=llm3, raiz=raiz)["nota_proposta"]["tipo"] == "anotacao"


def test_simular_pela_responses_api_entra_nas_fontes_da_verificacao(raiz):
    pesos = {"CDI": 0.75, "IMA-B5": 0.10, "IMA-B": 0.15}
    llm = LLMFalsa([_chamada("simular_carteira", pesos=pesos), None])
    # a 2ª resposta cita a volatilidade simulada: precisa passar na conferência
    from demo_clientes.contexto import resumo_motor
    vol = resumo_motor(pesos)["carteira_base"]["volatilidade"]
    llm.roteiro[1] = _texto(f"A volatilidade cai para {vol * 100:.2f}%.".replace(".", ",", 1))
    r = chat.responder("carlos-almeida", _banker("E se tirarmos o IBOV?"), llm=llm, raiz=raiz)
    assert r["simulacoes"][0]["pesos"] == pesos and r["numeros_sem_fonte"] == []
    assert llm.pedidos[1]["anterior"] == "resp_1" and llm.pedidos[1]["entrada"][0]["call_id"] == "t-simular_carteira"


# ------------------------------------------------------------- previous_response_id e conversa


def test_encadeia_previous_response_id_e_devolve_conversa_id(raiz):
    llm = LLMFalsa([_texto("Primeira."), _texto("Segunda.")])
    r1 = chat.responder("carlos-almeida", _banker("Oi"), llm=llm, raiz=raiz)
    assert r1["conversa_id"] and llm.pedidos[0]["anterior"] is None
    assert llm.pedidos[0]["entrada"] == [{"role": "user", "content": "Oi"}]
    assert llm.pedidos[0]["chave_cache"] == "carlos-almeida"
    r2 = chat.responder("carlos-almeida", _banker("Oi", "Primeira.", "E então?"), llm=llm, raiz=raiz,
                        conversa_id=r1["conversa_id"])
    assert r2["conversa_id"] == r1["conversa_id"] and llm.pedidos[1]["anterior"] == "resp_1"
    assert llm.pedidos[1]["entrada"] == [{"role": "user", "content": "E então?"}]     # a conversa não é reenviada
    assert llm.pedidos[0]["instrucoes"] == llm.pedidos[1]["instrucoes"]            # prefixo idêntico


def test_conversa_desconhecida_reenvia_o_historico(raiz):
    llm = LLMFalsa([_texto("ok")])
    r = chat.responder("carlos-almeida", _banker("Oi", "Olá.", "E então?"), llm=llm, raiz=raiz, conversa_id="perdida")
    assert r["conversa_id"] == "perdida" and llm.pedidos[0]["anterior"] is None
    assert llm.pedidos[0]["entrada"] == [{"role": "user", "content": "Oi"}, {"role": "assistant", "content": "Olá."},
                                         {"role": "user", "content": "E então?"}]


def test_provedor_recusa_o_id_anterior_e_o_chat_reenvia_o_historico(raiz):
    class NotFoundError(Exception):
        pass

    llm = LLMFalsa([_texto("a"), NotFoundError("resp_1 not found"), _texto("b")])
    r1 = chat.responder("carlos-almeida", _banker("Oi"), llm=llm, raiz=raiz)
    r2 = chat.responder("carlos-almeida", _banker("Oi", "a", "Mais"), llm=llm, raiz=raiz, conversa_id=r1["conversa_id"])
    assert r2["resposta"] == "b" and llm.pedidos[1]["anterior"] == "resp_1" and llm.pedidos[2]["anterior"] is None
    assert [m["content"] for m in llm.pedidos[2]["entrada"]] == ["Oi", "a", "Mais"]


def test_conversa_de_um_cliente_nao_vale_para_outro(raiz):
    llm = LLMFalsa([_texto("a"), _texto("b")])
    r1 = chat.responder("carlos-almeida", _banker("Oi"), llm=llm, raiz=raiz)
    chat.responder("marina-teles", _banker("Oi"), llm=llm, raiz=raiz, conversa_id=r1["conversa_id"])
    assert llm.pedidos[1]["anterior"] is None


# ----------------------------------------------------------------------------- resumo rolante


def _conversa_longa(n_turnos):
    textos = []
    for i in range(n_turnos):
        textos += [f"Pergunta {i + 1}", f"Resposta {i + 1}"]
    return textos


def test_resumo_rolante_depois_de_oito_turnos(raiz):
    llm = LLMFalsa([_texto(f"Resposta {i + 1}") for i in range(chat.MAX_TURNOS + 1)], roteiro_aux=["- Resumo dos antigos."])
    conversa = []
    cid = None
    for i in range(chat.MAX_TURNOS):
        conversa.append({"papel": "banker", "texto": f"Pergunta {i + 1}"})
        r = chat.responder("carlos-almeida", conversa, llm=llm, raiz=raiz, conversa_id=cid)
        cid = r["conversa_id"]
        conversa.append({"papel": "assistente", "texto": r["resposta"]})
    assert llm.auxiliares == [] and llm.pedidos[-1]["anterior"] == f"resp_{chat.MAX_TURNOS - 1}"
    conversa.append({"papel": "banker", "texto": "Pergunta 9"})
    r = chat.responder("carlos-almeida", conversa, llm=llm, raiz=raiz, conversa_id=cid)
    assert len(llm.auxiliares) == 1 and "Pergunta 1" in llm.auxiliares[0][1] and "Pergunta 5" not in llm.auxiliares[0][1]
    p = llm.pedidos[-1]
    assert p["anterior"] is None                                                   # cadeia nova
    conteudos = [m["content"] for m in p["entrada"]]
    assert "- Resumo dos antigos." in conteudos[0] and conteudos[1:] == [
        "Pergunta 5", "Resposta 5", "Pergunta 6", "Resposta 6", "Pergunta 7", "Resposta 7", "Pergunta 8", "Resposta 8",
        "Pergunta 9"]
    assert r["uso"]["chamadas"] == 2 and r["uso"]["modelo"] == "falsa"             # a chamada auxiliar conta no uso


def test_resumo_rolante_por_orcamento_de_tokens(raiz, monkeypatch):
    monkeypatch.setattr(chat, "ORCAMENTO_TOKENS", 100)        # ~400 caracteres de histórico
    llm = LLMFalsa([_texto("x" * 300), _texto("y" * 300), _texto("z")])
    conversa = [{"papel": "banker", "texto": "Um"}]
    r = chat.responder("carlos-almeida", conversa, llm=llm, raiz=raiz)
    conversa += [{"papel": "assistente", "texto": r["resposta"]}, {"papel": "banker", "texto": "Dois"}]
    r = chat.responder("carlos-almeida", conversa, llm=llm, raiz=raiz, conversa_id=r["conversa_id"])
    conversa += [{"papel": "assistente", "texto": r["resposta"]}, {"papel": "banker", "texto": "Três"}]
    assert llm.auxiliares == []
    chat.responder("carlos-almeida", conversa, llm=llm, raiz=raiz, conversa_id=r["conversa_id"])
    assert len(llm.auxiliares) == 1 and llm.pedidos[-1]["anterior"] is None


def test_falha_do_resumo_nao_derruba_a_resposta(raiz, monkeypatch):
    monkeypatch.setattr(chat, "MAX_TURNOS", 1)
    llm = LLMFalsa([_texto("a"), _texto("b")], roteiro_aux=[RuntimeError("aux fora")])
    r1 = chat.responder("carlos-almeida", _banker("Oi"), llm=llm, raiz=raiz)
    r2 = chat.responder("carlos-almeida", _banker("Oi", "a", "Mais"), llm=llm, raiz=raiz, conversa_id=r1["conversa_id"])
    assert r2["resposta"] == "b" and llm.pedidos[-1]["anterior"] == "resp_1"       # segue na cadeia, sem resumo


# ---------------------------------------------------------------------- uso e log de tokens


def test_uso_na_resposta_e_no_log(raiz):
    llm = LLMFalsa([_chamada("contexto_numerico", secao="alertas"), _texto("ok")])
    r = chat.responder("carlos-almeida", _banker("alertas?"), llm=llm, raiz=raiz)
    assert r["uso"] == {"chamadas": 2, "tokens_entrada": 2000, "tokens_cache": 500, "tokens_saida": 100, "modelo": "falsa"}
    eventos = uso.ler()
    assert len(eventos) == 2 and set(eventos[0]) == set(uso.CAMPOS)
    assert [e["rodada"] for e in eventos] == [0, 1] and eventos[0]["cliente"] == "carlos-almeida"
    assert eventos[0]["conversa_id"] == r["conversa_id"] and eventos[0]["api"] == "responses" and eventos[0]["tarefa"] == "chat"
    assert eventos[1]["tokens_cache"] == 500 and eventos[0]["modelo"] == "falsa" and eventos[0]["latencia_ms"] == 10


def test_ensaio_nao_guarda_uso_nem_conversa(raiz, tmp_path, monkeypatch):
    from demo_clientes.ensaio import Ensaio
    ens = Ensaio(tmp_path)
    monkeypatch.setenv("DEMO_ENSAIO", "gravar")
    r = chat.responder("carlos-almeida", _banker("Oi"), llm=LLMFalsa([_texto("ao vivo")]), raiz=raiz, ensaio=ens)
    g = ens.buscar("carlos-almeida", "Oi")
    assert "uso" not in g and "conversa_id" not in g
    monkeypatch.setenv("DEMO_ENSAIO", "reproduzir")
    r2 = chat.responder("carlos-almeida", _banker("Oi"), llm=LLMFalsa([]), raiz=raiz, ensaio=ens, conversa_id="c-9")
    assert r2 == {**g, "origem": "ensaio", "uso": None, "conversa_id": "c-9"} and r["resposta"] == "ao vivo"


# ------------------------------------------------------------------------- fallback e erros


def test_llm_so_com_completar_usa_a_chat_completions_com_as_mesmas_instrucoes(raiz):
    class SoCompletar:
        modelo = "antiga"

        def __init__(self):
            self.recebidas = []

        def completar(self, mensagens, ferramentas):
            self.recebidas.append((mensagens, ferramentas))
            return Resposta(texto="ok", chamadas=[])

    llm = SoCompletar()
    r = chat.responder("carlos-almeida", _banker("Oi", "a", "Mais"), llm=llm, raiz=raiz)
    msgs, ferramentas = llm.recebidas[0]
    assert msgs[0]["role"] == "system" and chat.cabecalho_cliente.__name__ and "Carlos Almeida" in msgs[0]["content"]
    assert [m["role"] for m in msgs[1:]] == ["user", "assistant", "user"] and ferramentas == chat.FERRAMENTAS
    assert r["uso"] is None or r["uso"]["chamadas"] == 1
    assert r["conversa_id"]


def test_falha_na_responses_api_vira_llm_indisponivel_limpo(raiz):
    llm = LLMFalsa([RuntimeError("sk-segredo caiu")])
    with pytest.raises(MotorErro) as e:
        chat.responder("carlos-almeida", _banker("Oi"), llm=llm, raiz=raiz)
    assert e.value.code == "llm_indisponivel" and "sk-segredo" not in e.value.message
    assert e.value.__cause__ is None and e.value.__context__ is None
