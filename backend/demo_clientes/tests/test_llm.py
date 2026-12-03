"""Adaptador da OpenAI sem rede: o `create` do SDK instalado é trocado por um que devolve um
`ChatCompletion` de verdade (tipos do SDK), para conferir a leitura de `tool_calls`."""

import pytest
from openai.types.chat import ChatCompletion

from demo_clientes import llm
from demo_clientes.llm import Chamada, OpenAILLM, Resposta


def _completion(content=None, tool_calls=None):
    return ChatCompletion.model_validate({
        "id": "x", "object": "chat.completion", "created": 0, "model": "m",
        "choices": [{"index": 0, "finish_reason": "tool_calls" if tool_calls else "stop", "logprobs": None,
                     "message": {"role": "assistant", "content": content, "tool_calls": tool_calls}}],
    })


class CreateFalso:
    def __init__(self, resposta):
        self.resposta, self.kwargs = resposta, None

    def __call__(self, **kwargs):
        self.kwargs = kwargs
        return self.resposta


def _adaptador(monkeypatch, resposta):
    a = OpenAILLM("sk-teste", "modelo-x")
    falso = CreateFalso(resposta)
    monkeypatch.setattr(a._cliente.chat.completions, "create", falso)
    return a, falso


def test_le_tool_calls_e_argumentos_invalidos_viram_dict_vazio(monkeypatch):
    a, falso = _adaptador(monkeypatch, _completion(tool_calls=[
        {"id": "c1", "type": "function", "function": {"name": "simular_carteira", "arguments": '{"pesos": {"CDI": 75, "IBOV": 25}}'}},
        {"id": "c2", "type": "function", "function": {"name": "propor_nota", "arguments": "{nao é json"}},
        {"id": "c3", "type": "function", "function": {"name": "propor_nota", "arguments": "[1, 2]"}},
    ]))
    ferramentas = [{"type": "function", "function": {"name": "f", "parameters": {"type": "object"}}}]
    r = a.completar([{"role": "user", "content": "oi"}], ferramentas)
    assert r == Resposta(texto=None, chamadas=[
        Chamada("c1", "simular_carteira", {"pesos": {"CDI": 75, "IBOV": 25}}),
        Chamada("c2", "propor_nota", {}),
        Chamada("c3", "propor_nota", {}),
    ])
    assert falso.kwargs == {"model": "modelo-x", "messages": [{"role": "user", "content": "oi"}], "tools": ferramentas}


def test_sem_ferramentas_nao_manda_tools_nem_temperature(monkeypatch):
    a, falso = _adaptador(monkeypatch, _completion(content="Olá."))
    assert a.completar([{"role": "user", "content": "oi"}], []) == Resposta(texto="Olá.", chamadas=[])
    assert set(falso.kwargs) == {"model", "messages"}


def test_cai_no_ensaio_em_menos_de_um_minuto():
    # Rede caída na apresentação: o chat precisa cair no ensaio em < 1 min, não nos ~3 min do padrão do SDK.
    # Pior caso = tentativas × timeout + backoff da única repetição (≤ 0,5 s no SDK 3.55; folga de 1 s).
    a = OpenAILLM("sk-teste", "modelo-x")
    t, tentativas = a._cliente.timeout, 1 + a._cliente.max_retries
    assert a._cliente.max_retries == 1
    assert t.connect == 5  # o padrão do SDK; um número solto (timeout=30) subiria a conexão para 30 s
    assert tentativas * max(t.read, t.write) + 1 < 60  # servidor que aceita a conexão e não responde
    assert tentativas * t.connect + 1 < 15  # rede que engole os pacotes


def test_ambiente_sem_chave_e_status_sem_a_chave(monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_MODEL", raising=False)
    monkeypatch.delenv("OPENAI_MODEL_CHAT", raising=False)
    monkeypatch.delenv("OPENAI_MODEL_AUX", raising=False)
    assert llm.llm_do_ambiente() is None and llm.status() == {"configurado": False, "modelo": None, "modelo_aux": None, "reasoning": None}
    monkeypatch.setenv("OPENAI_API_KEY", "sk-segredo-123")
    a = llm.llm_do_ambiente()
    assert isinstance(a, OpenAILLM) and a.modelo == llm.MODELO_PADRAO
    assert llm.status() == {"configurado": True, "modelo": llm.MODELO_PADRAO, "modelo_aux": llm.MODELO_AUX_PADRAO,
                            "reasoning": llm.esforco_do_ambiente()}
    monkeypatch.setenv("OPENAI_MODEL", "gpt-x")
    assert llm.llm_do_ambiente().modelo == "gpt-x" and "sk-segredo" not in str(llm.status())


@pytest.mark.parametrize("valor", ["", "   "])
def test_chave_vazia_conta_como_ausente(monkeypatch, valor):
    monkeypatch.setenv("OPENAI_API_KEY", valor)
    assert llm.llm_do_ambiente() is None and llm.status()["configurado"] is False
