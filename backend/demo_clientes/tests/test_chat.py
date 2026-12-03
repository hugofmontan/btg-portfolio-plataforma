import logging

import pytest
from demo_clientes import chat, gerador
from demo_clientes.ensaio import Ensaio
from demo_clientes.llm import Chamada, Resposta
from montecarlo.erros import MotorErro

class LLMFalsa:
    modelo = "falsa"
    def __init__(self, roteiro):
        self.roteiro, self.recebidas = list(roteiro), []
    def completar(self, mensagens, ferramentas):
        self.recebidas.append((mensagens, ferramentas))
        if isinstance(self.roteiro[0], Exception):
            raise self.roteiro.pop(0)
        return self.roteiro.pop(0)

@pytest.fixture(scope="module")
def raiz(tmp_path_factory):
    r = tmp_path_factory.mktemp("dados")
    gerador.gerar(raiz=r)
    return r

@pytest.fixture(autouse=True)
def sem_modo_de_ensaio(monkeypatch):
    monkeypatch.delenv("DEMO_ENSAIO", raising=False)   # um .env carregado por outro teste não muda o loop

PERGUNTA = [{"papel": "banker", "texto": "Por que o Carlos está fora do perfil?"}]

def test_resposta_direta_com_numeros_conferidos(raiz):
    from demo_clientes.contexto import kb_completa
    vol = kb_completa("carlos-almeida", raiz)["contexto"]["carteira_base"]["volatilidade"]
    llm = LLMFalsa([Resposta(texto=f"A volatilidade é {vol*100:.2f}%.".replace(".", ",", 1), chamadas=[])])
    r = chat.responder("carlos-almeida", PERGUNTA, llm=llm, raiz=raiz)
    assert r["origem"] == "openai" and r["numeros_sem_fonte"] == [] and r["simulacoes"] == []
    sistema = llm.recebidas[0][0][0]
    assert sistema["role"] == "system" and "carlos-almeida" in sistema["content"] and "problema_plantado" not in sistema["content"]
    assert llm.recebidas[0][0][-1] == {"role": "user", "content": PERGUNTA[0]["texto"]}

def test_simulacao_pelo_motor(raiz):
    pesos = {"CDI": 0.75, "IMA-B5": 0.10, "IMA-B": 0.15}
    llm = LLMFalsa([
        Resposta(texto=None, chamadas=[Chamada("t1", "simular_carteira", {"pesos": pesos})]),
        Resposta(texto="Simulei a carteira sem bolsa.", chamadas=[]),
    ])
    r = chat.responder("carlos-almeida", [{"papel": "banker", "texto": "E se tirarmos o IBOV?"}], llm=llm, raiz=raiz)
    s = r["simulacoes"][0]
    assert s["pesos"] == pesos and s["perfil_proximo"]["id"] == "P1" and s["diferenca"]["volatilidade"] < 0
    tool_msg = llm.recebidas[1][0][-1]
    assert tool_msg["role"] == "tool" and tool_msg["tool_call_id"] == "t1"

def test_simulacao_invalida_volta_como_erro_para_a_llm(raiz):
    llm = LLMFalsa([
        Resposta(texto=None, chamadas=[Chamada("t1", "simular_carteira", {"pesos": {"PETR4": 1.0}})]),
        Resposta(texto="Não consegui simular PETR4.", chamadas=[]),
    ])
    r = chat.responder("carlos-almeida", PERGUNTA, llm=llm, raiz=raiz)
    assert r["simulacoes"] == [] and "PETR4" in llm.recebidas[1][0][-1]["content"]

def test_nota_proposta_nao_grava(raiz):
    from demo_clientes import kb
    antes = len(kb.ler_anotacoes("carlos-almeida", raiz))
    llm = LLMFalsa([
        Resposta(texto=None, chamadas=[Chamada("t1", "propor_nota", {"titulo": "Sucessão", "texto": "Agendar especialista."})]),
        Resposta(texto="Deixei a nota para você confirmar.", chamadas=[]),
    ])
    r = chat.responder("carlos-almeida", [{"papel": "banker", "texto": "Anote: agendar sucessão"}], llm=llm, raiz=raiz)
    assert r["nota_proposta"] == {"titulo": "Sucessão", "texto": "Agendar especialista.", "tipo": "anotacao"}
    assert len(kb.ler_anotacoes("carlos-almeida", raiz)) == antes

def test_limite_de_rodadas(raiz):
    laco = [Resposta(texto=None, chamadas=[Chamada(f"t{i}", "propor_nota", {"titulo": "x", "texto": "y"})]) for i in range(chat.MAX_RODADAS)]
    llm = LLMFalsa([*laco, Resposta(texto="fim", chamadas=[])])
    r = chat.responder("carlos-almeida", PERGUNTA, llm=llm, raiz=raiz)
    assert r["resposta"] == "fim" and llm.recebidas[-1][1] == []   # última rodada sem ferramentas

def test_sem_chave_e_falha_com_ensaio(raiz, tmp_path):
    with pytest.raises(MotorErro) as e:
        chat.responder("carlos-almeida", PERGUNTA, llm=None, raiz=raiz)
    assert e.value.code == "chave_ausente"
    ens = Ensaio(tmp_path)
    ens.gravar("carlos-almeida", PERGUNTA[0]["texto"], {"resposta": "gravada", "simulacoes": [], "nota_proposta": None,
                                                        "numeros_sem_fonte": [], "origem": "openai", "modelo": "x"})
    r = chat.responder("carlos-almeida", PERGUNTA, llm=LLMFalsa([RuntimeError("sk-segredo caiu")]), raiz=raiz, ensaio=ens)
    assert r["origem"] == "ensaio" and r["resposta"] == "gravada"
    with pytest.raises(MotorErro) as e2:
        chat.responder("carlos-almeida", PERGUNTA, llm=LLMFalsa([RuntimeError("sk-segredo caiu")]), raiz=raiz)
    assert e2.value.code == "llm_indisponivel" and "sk-segredo" not in str(e2.value.details) and "sk-segredo" not in e2.value.message

def test_entrada_invalida(raiz):
    with pytest.raises(MotorErro) as e:
        chat.responder("carlos-almeida", [{"papel": "assistente", "texto": "x"}], llm=LLMFalsa([]), raiz=raiz)
    assert e.value.code == "entrada_invalida"


# --- Além do brief: normalização dos pesos, recusas de `simular` e os modos do ensaio -------------

def test_simular_normaliza_pesos_em_percentual(raiz):
    from demo_clientes import kb
    ficha = kb.ler_ficha("carlos-almeida", raiz)
    s = chat.simular({"CDI": 75, "IMA-B5": 10, "IMA-B": 15, "IBOV": 0}, ficha)   # gpt-5.x manda em %
    assert s["pesos"] == {"CDI": 0.75, "IMA-B5": 0.10, "IMA-B": 0.15}
    assert set(s["diferenca"]) == {"retorno", "volatilidade", "sharpe"}

@pytest.mark.parametrize("pesos, trecho", [
    ({"CDI": 1.0}, "2 a 20"),
    ({"CDI": 0.9, "IBOV": -0.1, "IMA-B": 0.2}, "negativo"),
    ({"CDI": 0.5, "IBOV": "metade"}, "IBOV"),
    ({"CDI": 0.5, "PETR4": 0.5}, "PETR4"),   # IHFA e IRF-M voltaram à simulação em 26/11/2026
    ([0.5, 0.5], "objeto"),
])
def test_simular_recusa_entrada_invalida(raiz, pesos, trecho):
    from demo_clientes import kb
    with pytest.raises(ValueError, match=trecho):
        chat.simular(pesos, kb.ler_ficha("carlos-almeida", raiz))

def test_modos_gravar_e_reproduzir(raiz, tmp_path, monkeypatch):
    ens = Ensaio(tmp_path)
    monkeypatch.setenv("DEMO_ENSAIO", "gravar")
    r = chat.responder("carlos-almeida", PERGUNTA, llm=LLMFalsa([Resposta(texto="Resposta ao vivo.", chamadas=[])]),
                       raiz=raiz, ensaio=ens)
    # uso e conversa_id são da sessão, não da gravação
    assert ens.buscar("carlos-almeida", PERGUNTA[0]["texto"]) == {k: v for k, v in r.items() if k not in ("uso", "conversa_id")}
    monkeypatch.setenv("DEMO_ENSAIO", "reproduzir")
    llm = LLMFalsa([Resposta(texto="outra", chamadas=[])])
    r2 = chat.responder("carlos-almeida", PERGUNTA, llm=llm, raiz=raiz, ensaio=ens)
    assert r2 == {**r, "origem": "ensaio", "uso": None, "conversa_id": None} and llm.recebidas == []   # sem chamar a LLM

def test_ensaio_corrompido_e_llm_que_falha_dao_llm_indisponivel_limpo(raiz, tmp_path, caplog):
    # A rede de segurança da apresentação: arquivo do ensaio estragado + OpenAI fora → 502 limpo, não 500.
    (tmp_path / "carlos-almeida.json").write_text('{"por que o carlos', encoding="utf-8")
    with caplog.at_level(logging.DEBUG), pytest.raises(MotorErro) as e:
        chat.responder("carlos-almeida", PERGUNTA, llm=LLMFalsa([RuntimeError("sk-segredo caiu")]), raiz=raiz,
                       ensaio=Ensaio(tmp_path))
    assert e.value.code == "llm_indisponivel" and e.value.details == {"tipo": "RuntimeError"}
    # nada encadeado: um traceback logado não arrasta a exceção (e a mensagem) do provedor
    assert e.value.__cause__ is None and e.value.__context__ is None
    assert "sk-segredo" not in e.value.message and "sk-segredo" not in caplog.text
    assert all(r.exc_info is None for r in caplog.records)
