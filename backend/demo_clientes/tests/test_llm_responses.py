"""Adaptador da Responses API e a escolha dos dois modelos, sem rede: o `create` do SDK é trocado por
um que devolve um `Response` de verdade (tipos do SDK 3.55)."""

import pytest
from openai.types.responses import Response

from demo_clientes import llm
from demo_clientes.llm import Chamada, OpenAILLM, Resposta, Uso


def _response(texto=None, chamadas=(), entrada=100, cache=0, saida=10, rid="resp_1"):
    saida_itens = [
        {"type": "function_call", "id": f"fc_{c[0]}", "call_id": c[0], "name": c[1], "arguments": c[2], "status": "completed"}
        for c in chamadas
    ]
    if texto is not None:
        saida_itens.append({"type": "message", "id": "msg_1", "role": "assistant", "status": "completed",
                            "content": [{"type": "output_text", "text": texto, "annotations": []}]})
    return Response.model_validate({
        "id": rid, "object": "response", "created_at": 0, "model": "m", "output": saida_itens,
        "parallel_tool_calls": True, "tool_choice": "auto", "tools": [],
        "usage": {"input_tokens": entrada, "input_tokens_details": {"cached_tokens": cache, "cache_write_tokens": 0},
                  "output_tokens": saida, "output_tokens_details": {"reasoning_tokens": 0}, "total_tokens": entrada + saida},
    })


class CreateFalso:
    def __init__(self, resposta):
        self.resposta, self.kwargs = resposta, None

    def __call__(self, **kwargs):
        self.kwargs = kwargs
        return self.resposta


def _adaptador(monkeypatch, resposta):
    a = OpenAILLM("sk-teste", "modelo-x", modelo_aux="mini-y")
    falso = CreateFalso(resposta)
    monkeypatch.setattr(a._cliente.responses, "create", falso)
    return a, falso


FERRAMENTAS = [{"type": "function", "name": "f", "description": "d", "parameters": {"type": "object"}, "strict": False}]


def test_responder_le_function_calls_texto_id_e_uso(monkeypatch):
    a, falso = _adaptador(monkeypatch, _response(
        texto="Olá.", chamadas=[("c1", "ler_nota", '{"id": "x"}'), ("c2", "propor_nota", "{nao é json")],
        entrada=1200, cache=1024, saida=30, rid="resp_9"))
    r = a.responder("regras", [{"role": "user", "content": "oi"}], FERRAMENTAS, anterior="resp_8", chave_cache="carlos")
    assert r == Resposta(texto="Olá.", chamadas=[Chamada("c1", "ler_nota", {"id": "x"}), Chamada("c2", "propor_nota", {})])
    assert r.id == "resp_9" and r.uso.modelo == "modelo-x"
    assert (r.uso.tokens_entrada, r.uso.tokens_cache, r.uso.tokens_saida) == (1200, 1024, 30) and r.uso.latencia_ms >= 0
    assert falso.kwargs == {"model": "modelo-x", "instructions": "regras", "input": [{"role": "user", "content": "oi"}],
                            "tools": FERRAMENTAS, "previous_response_id": "resp_8", "prompt_cache_key": "carlos", "store": True,
                            "reasoning": {"effort": "low"}, "text": {"verbosity": "low"}}   # 26/11: esforço baixo por padrão


def test_responder_sem_ferramentas_nem_anterior(monkeypatch):
    a, falso = _adaptador(monkeypatch, _response(texto=""))
    r = a.responder("regras", [{"role": "user", "content": "oi"}], [])
    assert r.texto is None and r.chamadas == []
    assert set(falso.kwargs) == {"model", "instructions", "input", "store", "reasoning", "text"}


def test_auxiliar_usa_o_modelo_barato_sem_ferramentas(monkeypatch):
    a, falso = _adaptador(monkeypatch, _response(texto="- resumo"))
    r = a.auxiliar("Resuma.", "texto longo")
    assert r.texto == "- resumo" and r.uso.modelo == "mini-y"
    assert falso.kwargs["model"] == "mini-y" and "tools" not in falso.kwargs and "previous_response_id" not in falso.kwargs
    assert falso.kwargs["input"] == [{"role": "user", "content": "texto longo"}] and falso.kwargs["store"] is False


def test_completar_tambem_devolve_uso(monkeypatch):
    from openai.types.chat import ChatCompletion
    a = OpenAILLM("sk-teste", "modelo-x")
    c = ChatCompletion.model_validate({
        "id": "x", "object": "chat.completion", "created": 0, "model": "m",
        "choices": [{"index": 0, "finish_reason": "stop", "logprobs": None, "message": {"role": "assistant", "content": "oi"}}],
        "usage": {"prompt_tokens": 500, "completion_tokens": 7, "total_tokens": 507, "prompt_tokens_details": {"cached_tokens": 256}},
    })
    monkeypatch.setattr(a._cliente.chat.completions, "create", CreateFalso(c))
    r = a.completar([{"role": "user", "content": "oi"}], [])
    assert r == Resposta(texto="oi", chamadas=[]) and r.uso == Uso("modelo-x", 500, 256, 7, r.uso.latencia_ms)


def test_ferramenta_para_chat_completions():
    plana = {"type": "function", "name": "f", "description": "d", "parameters": {"type": "object"}, "strict": False}
    assert llm.ferramenta_chat(plana) == {"type": "function", "function": {"name": "f", "description": "d",
                                                                             "parameters": {"type": "object"}}}


# ------------------------------------------------------------------------------ dois modelos


def test_dois_modelos_do_ambiente(monkeypatch):
    for v in ("OPENAI_MODEL", "OPENAI_MODEL_CHAT", "OPENAI_MODEL_AUX"):
        monkeypatch.delenv(v, raising=False)
    monkeypatch.setenv("OPENAI_API_KEY", "sk-teste")
    a = llm.llm_do_ambiente()
    assert (a.modelo, a.modelo_aux) == (llm.MODELO_PADRAO, llm.MODELO_AUX_PADRAO) == ("gpt-5.5", "gpt-5.4-mini")
    assert llm.status() == {"configurado": True, "modelo": "gpt-5.5", "modelo_aux": "gpt-5.4-mini", "reasoning": "low"}
    monkeypatch.setenv("OPENAI_MODEL", "legado")                     # legado vale para os dois
    a = llm.llm_do_ambiente()
    assert (a.modelo, a.modelo_aux) == ("legado", "legado")
    monkeypatch.setenv("OPENAI_MODEL_CHAT", "chat-x")
    monkeypatch.setenv("OPENAI_MODEL_AUX", "aux-y")
    a = llm.llm_do_ambiente()
    assert (a.modelo, a.modelo_aux) == ("chat-x", "aux-y") and llm.status()["modelo_aux"] == "aux-y"
    monkeypatch.delenv("OPENAI_API_KEY")
    assert llm.status() == {"configurado": False, "modelo": None, "modelo_aux": None, "reasoning": None}


def test_env_declara_as_variaveis_dos_dois_modelos():
    """`backend/.env` tem OPENAI_MODEL_CHAT e OPENAI_MODEL_AUX (vazios valem o padrão); a chave nunca é lida aqui."""
    if not llm.ARQUIVO_ENV.is_file():
        pytest.skip("sem backend/.env")
    nomes = [l.split("=", 1)[0].strip() for l in llm.ARQUIVO_ENV.read_text(encoding="utf-8").splitlines()
             if "=" in l and not l.lstrip().startswith("#")]
    assert "OPENAI_MODEL_CHAT" in nomes and "OPENAI_MODEL_AUX" in nomes


# ------------------------------------------------------------- reasoning e verbosity (26/11/2026)


def _erro_400(mensagem: str):
    import httpx
    import openai
    resp = httpx.Response(400, request=httpx.Request("POST", "https://api.openai.com/v1/responses"))
    return openai.BadRequestError(mensagem, response=resp, body={"error": {"message": mensagem}})


class CreateQueRecusa:
    """Levanta `erro` enquanto o pedido tiver algum dos `parametros`; depois devolve `resposta`."""

    def __init__(self, resposta, erro, parametros):
        self.resposta, self.erro, self.parametros, self.pedidos = resposta, erro, parametros, []

    def __call__(self, **kwargs):
        self.pedidos.append(kwargs)
        if any(p in kwargs for p in self.parametros):
            raise self.erro
        return self.resposta


def test_reasoning_vem_do_ambiente_e_pode_ser_desligado(monkeypatch):
    monkeypatch.delenv("OPENAI_REASONING", raising=False)
    assert llm.esforco_do_ambiente() == "low"
    monkeypatch.setenv("OPENAI_REASONING", "medium")
    assert llm.esforco_do_ambiente() == "medium"
    a, falso = _adaptador(monkeypatch, _response(texto="ok"))
    a.responder("regras", [{"role": "user", "content": "oi"}], [])
    assert falso.kwargs["reasoning"] == {"effort": "medium"}
    monkeypatch.setenv("OPENAI_REASONING", "off")
    assert llm.esforco_do_ambiente() is None
    a, falso = _adaptador(monkeypatch, _response(texto="ok"))
    a.responder("regras", [{"role": "user", "content": "oi"}], [])
    assert "reasoning" not in falso.kwargs and falso.kwargs["text"] == {"verbosity": "low"}
    monkeypatch.setenv("OPENAI_REASONING", "qualquer-coisa")
    assert llm.esforco_do_ambiente() == "low"
    assert llm.status()["reasoning"] in (None, "low")   # sem chave: None; com chave do .env: o do ambiente


def test_auxiliar_nao_recebe_reasoning_nem_verbosity(monkeypatch):
    a, falso = _adaptador(monkeypatch, _response(texto="- resumo"))
    a.auxiliar("Resuma.", "texto")
    assert "reasoning" not in falso.kwargs and "text" not in falso.kwargs


def test_verbosity_recusada_cai_sem_text_e_nao_tenta_de_novo(monkeypatch):
    a = OpenAILLM("sk-teste", "modelo-x", esforco="low")
    falso = CreateQueRecusa(_response(texto="ok"), _erro_400("Unsupported parameter: 'text.verbosity' is not supported with this model."), ("text",))
    monkeypatch.setattr(a._cliente.responses, "create", falso)
    r = a.responder("regras", [{"role": "user", "content": "oi"}], [])
    assert r.texto == "ok" and len(falso.pedidos) == 2 and "text" in falso.pedidos[0] and "text" not in falso.pedidos[1]
    assert falso.pedidos[1]["reasoning"] == {"effort": "low"} and a.verbosidade is None
    a.responder("regras", [{"role": "user", "content": "de novo"}], [])
    assert len(falso.pedidos) == 3 and "text" not in falso.pedidos[2]    # já não manda `text`


def test_reasoning_recusado_cai_sem_reasoning(monkeypatch):
    a = OpenAILLM("sk-teste", "modelo-x", esforco="low")
    falso = CreateQueRecusa(_response(texto="ok"), _erro_400("Unsupported parameter: 'reasoning'."), ("reasoning",))
    monkeypatch.setattr(a._cliente.responses, "create", falso)
    assert a.responder("regras", [{"role": "user", "content": "oi"}], []).texto == "ok"
    assert len(falso.pedidos) == 2 and a.esforco is None and falso.pedidos[1]["text"] == {"verbosity": "low"}


def test_outro_400_sobe_sem_repetir(monkeypatch):
    import openai
    a = OpenAILLM("sk-teste", "modelo-x", esforco="low")
    falso = CreateQueRecusa(_response(texto="ok"), _erro_400("Invalid 'input': empty array."), ("model",))
    monkeypatch.setattr(a._cliente.responses, "create", falso)
    with pytest.raises(openai.BadRequestError):
        a.responder("regras", [], [])
    assert len(falso.pedidos) == 1
