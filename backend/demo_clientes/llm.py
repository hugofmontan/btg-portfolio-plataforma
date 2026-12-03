"""Adaptador fino da LLM (DESIGN §11): duas interfaces sobre o SDK `openai` 3.55.

- `responder(instrucoes, entrada, ferramentas, anterior, chave_cache)`: Responses API com
  `previous_response_id`. A conversa fica do lado da OpenAI; a cada turno viaja só a mensagem nova (ou
  as saídas das ferramentas), e `instrucoes` + `ferramentas` formam o prefixo estável que o cache
  automático de prompt reaproveita.
- `auxiliar(instrucoes, texto)`: o modelo barato (`OPENAI_MODEL_AUX`) para o resumo rolante da conversa,
  a memória do cliente e os resumos das notas. Sem ferramentas, sem `store`.
- `completar(mensagens, ferramentas)`: Chat Completions, mantida como reserva (e para os testes antigos).

Toda resposta traz `uso` (tokens de entrada, em cache e de saída, latência) para o log de tokens
(`uso.py`). A chave fica só em `backend/.env` (`OPENAI_API_KEY`) e nunca sai deste processo: nada aqui a
devolve, loga ou repete.
"""

from __future__ import annotations

import json
import os
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Protocol

ARQUIVO_ENV = Path(__file__).parents[1] / ".env"  # backend/.env
# Modelo da conversa (`OPENAI_MODEL_CHAT`): escolhido na Task 7 (19/11/2026) com o chat real de Carlos e Bruno ×
# as 3 sugestões da tela: gpt-5.5, gpt-5.4 e gpt-4.1 chamaram as ferramentas certas e não deixaram número sem
# fonte; o gpt-5.5 deu a explicação mais útil ao banker a ~7 s por pergunta; o gpt-4.1 (3 s) chamou a vol.
# esperada de "alvo" e escreveu 8,9 p.p. no lugar de 0,89 p.p.
MODELO_PADRAO = "gpt-5.5"
# Modelo auxiliar (`OPENAI_MODEL_AUX`): resumo rolante, memória e resumos de notas são tarefas de texto curto
# sem ferramentas; o modelo pequeno da chave (26/11/2026) custa ~1/3 do gpt-5.5 por token.
MODELO_AUX_PADRAO = "gpt-5.4-mini"
# Rede caída na apresentação: o chat precisa cair no ensaio em < 1 min. O padrão do SDK (2 repetições,
# leitura de até 600 s) deixaria a tela em "Pensando…" por minutos. Com 1 repetição, o pior caso é
# 2 × 25 s + ~0,5 s de backoff ≈ 50,5 s (servidor que aceita a conexão e não responde) e 2 × 5 s + backoff
# ≈ 10,5 s (rede que engole os pacotes). A conexão fica nos 5 s do SDK: um número solto (`timeout=30`)
# vira `Timeout(30)` e sobe também a conexão para 30 s.
TIMEOUT_S = 25.0  # leitura, escrita e pool
TIMEOUT_CONEXAO_S = 5.0
MAX_REPETICOES = 1
# Esforço de raciocínio da conversa (`OPENAI_REASONING`; 26/11/2026): os tokens de saída (raciocínio e argumentos
# das ferramentas contam como saída) são 69% do custo do gpt-5.5 na medição de 26/11; "low" corta essa parte.
# "off" não envia o parâmetro. O modelo auxiliar não recebe `reasoning`.
ESFORCO_PADRAO = "low"
ESFORCOS = ("minimal", "low", "medium", "high")
_DESLIGADO = ("off", "none", "nenhum", "desligado")
# `text.verbosity` da Responses API: respostas mais curtas. Se o modelo recusar o parâmetro (400 citando
# "verbosity"), o adaptador repete a chamada sem ele e não tenta de novo nesta instância.
VERBOSIDADE = "low"
_PARAMETROS_OPCIONAIS = ("reasoning", "text")


@dataclass
class Chamada:
    """Uma chamada de ferramenta pedida pela LLM; `argumentos` já decodificado (JSON inválido → {})."""

    id: str
    nome: str
    argumentos: dict


@dataclass
class Uso:
    """Tokens e latência de uma chamada, para o log (`uso.py`) e para a linha de uso da tela."""

    modelo: str
    tokens_entrada: int
    tokens_cache: int
    tokens_saida: int
    latencia_ms: int


@dataclass
class Resposta:
    texto: str | None
    chamadas: list[Chamada]
    # `id` (previous_response_id do próximo turno) e `uso` não entram na igualdade: os testes comparam só o conteúdo.
    id: str | None = field(default=None, compare=False)
    uso: Uso | None = field(default=None, compare=False)


class LLM(Protocol):
    modelo: str

    def completar(self, mensagens: list[dict], ferramentas: list[dict]) -> Resposta:
        """`mensagens` no formato da Chat Completions (`role`, `content`, `tool_calls`, `tool_call_id`);
        `ferramentas` no formato `{"type": "function", "function": {...}}`; lista vazia = sem ferramentas."""
        ...

    def responder(self, instrucoes: str, entrada: list[dict], ferramentas: list[dict],
                  anterior: str | None = None, chave_cache: str | None = None) -> Resposta:
        """Responses API: `instrucoes` é o prefixo estável; `entrada` são os itens novos (mensagens ou
        `function_call_output`); `ferramentas` no formato plano da Responses; `anterior` é o
        `previous_response_id`; `chave_cache` ajuda o roteamento do cache de prompt."""
        ...

    def auxiliar(self, instrucoes: str, texto: str) -> Resposta:
        """Tarefa curta de texto no modelo barato, sem ferramentas nem conversa."""
        ...


def ferramenta_chat(plana: dict) -> dict:
    """Ferramenta no formato plano da Responses API → formato aninhado da Chat Completions."""
    return {"type": "function", "function": {k: plana[k] for k in ("name", "description", "parameters") if k in plana}}


def _argumentos(bruto: str | None) -> dict:
    """Argumentos da ferramenta: o modelo nem sempre gera JSON válido, e um objeto é o mínimo."""
    try:
        valor = json.loads(bruto or "{}")
    except (TypeError, ValueError):
        return {}
    return valor if isinstance(valor, dict) else {}


def _ms(inicio: float) -> int:
    return int(round((time.perf_counter() - inicio) * 1000))


class OpenAILLM:
    """OpenAI pelo SDK `openai` 3.55: Responses API (`client.responses.create`) e Chat Completions como reserva.

    Sem `temperature`: medido em 19/11 com a chave, o `gpt-5.5` recusa `temperature=0.2` com 400
    (e a família `gpt-6.x` não aceita function tools na Chat Completions).
    """

    def __init__(self, chave: str, modelo: str, modelo_aux: str = MODELO_AUX_PADRAO, esforco: str | None = "ambiente"):
        import openai  # só quem fala com a OpenAI precisa do SDK; o chat e os testes, não

        self.modelo = modelo
        self.modelo_aux = modelo_aux
        # "ambiente" lê OPENAI_REASONING (padrão "low"); None não envia `reasoning`.
        self.esforco = esforco_do_ambiente() if esforco == "ambiente" else esforco
        self.verbosidade: str | None = VERBOSIDADE
        self._cliente = openai.OpenAI(
            api_key=chave,
            timeout=openai.Timeout(TIMEOUT_S, connect=TIMEOUT_CONEXAO_S),
            max_retries=MAX_REPETICOES,
        )

    # ------------------------------------------------------------------ Chat Completions

    def completar(self, mensagens: list[dict], ferramentas: list[dict]) -> Resposta:
        pedido = {"model": self.modelo, "messages": mensagens}
        if ferramentas:  # sem ferramentas, `tools` fica fora do pedido (em vez de `tools: []`)
            pedido["tools"] = ferramentas
        inicio = time.perf_counter()
        completion = self._cliente.chat.completions.create(**pedido)
        mensagem = completion.choices[0].message
        chamadas = [
            Chamada(id=c.id, nome=c.function.name, argumentos=_argumentos(c.function.arguments))
            for c in mensagem.tool_calls or []
            if c.type == "function"  # o SDK também tipa "custom" tool calls; aqui só há function tools
        ]
        texto = mensagem.content if mensagem.content is not None else mensagem.refusal
        u = completion.usage
        uso = None
        if u is not None:
            det = getattr(u, "prompt_tokens_details", None)
            uso = Uso(self.modelo, u.prompt_tokens or 0, (getattr(det, "cached_tokens", 0) or 0) if det else 0,
                      u.completion_tokens or 0, _ms(inicio))
        return Resposta(texto=texto, chamadas=chamadas, id=completion.id, uso=uso)

    # --------------------------------------------------------------------- Responses API

    def responder(self, instrucoes: str, entrada: list[dict], ferramentas: list[dict],
                  anterior: str | None = None, chave_cache: str | None = None) -> Resposta:
        pedido = {"model": self.modelo, "instructions": instrucoes, "input": entrada, "store": True}
        if ferramentas:
            pedido["tools"] = ferramentas
        if anterior:
            pedido["previous_response_id"] = anterior
        if chave_cache:
            pedido["prompt_cache_key"] = chave_cache
        if self.esforco:
            pedido["reasoning"] = {"effort": self.esforco}
        if self.verbosidade:
            pedido["text"] = {"verbosity": self.verbosidade}
        inicio = time.perf_counter()
        return self._ler_response(self._criar_com_reserva(pedido), self.modelo, inicio)

    def _criar_com_reserva(self, pedido: dict):
        """`responses.create`; se o modelo recusar `reasoning` ou `text` (400 que cita o parâmetro), repete sem ele
        e desliga o parâmetro nesta instância. A mensagem do provedor só é inspecionada, nunca logada."""
        import openai

        try:
            return self._cliente.responses.create(**pedido)
        except openai.BadRequestError as e:
            recusados = [p for p in _PARAMETROS_OPCIONAIS if p in pedido and p in str(e).lower()]
            if not recusados:
                raise
            for p in recusados:
                pedido.pop(p)
                if p == "reasoning":
                    self.esforco = None
                else:
                    self.verbosidade = None
            return self._cliente.responses.create(**pedido)

    def auxiliar(self, instrucoes: str, texto: str) -> Resposta:
        inicio = time.perf_counter()
        r = self._cliente.responses.create(model=self.modelo_aux, instructions=instrucoes,
                                           input=[{"role": "user", "content": texto}], store=False)
        return self._ler_response(r, self.modelo_aux, inicio)

    @staticmethod
    def _ler_response(r, modelo: str, inicio: float) -> Resposta:
        chamadas = [
            Chamada(id=item.call_id, nome=item.name, argumentos=_argumentos(item.arguments))
            for item in r.output
            if getattr(item, "type", None) == "function_call"
        ]
        texto = r.output_text or None
        u = r.usage
        uso = None
        if u is not None:
            det = getattr(u, "input_tokens_details", None)
            uso = Uso(modelo, u.input_tokens or 0, (getattr(det, "cached_tokens", 0) or 0) if det else 0,
                      u.output_tokens or 0, _ms(inicio))
        return Resposta(texto=texto, chamadas=chamadas, id=r.id, uso=uso)


# ------------------------------------------------------------------------------- ambiente


def carregar_env() -> None:
    """Carrega `backend/.env` sem sobrescrever variáveis já definidas no ambiente."""
    from dotenv import load_dotenv

    load_dotenv(ARQUIVO_ENV, override=False)


def _chave() -> str:
    return os.environ.get("OPENAI_API_KEY", "").strip()


def _modelos() -> tuple[str, str]:
    """(modelo da conversa, modelo auxiliar): `OPENAI_MODEL_CHAT` / `OPENAI_MODEL_AUX`, com `OPENAI_MODEL`
    (legado) valendo para os dois quando o específico está vazio, e os padrões por último."""
    legado = os.environ.get("OPENAI_MODEL", "").strip()
    chat = os.environ.get("OPENAI_MODEL_CHAT", "").strip() or legado or MODELO_PADRAO
    aux = os.environ.get("OPENAI_MODEL_AUX", "").strip() or legado or MODELO_AUX_PADRAO
    return chat, aux


def _modelo() -> str:
    return _modelos()[0]


def esforco_do_ambiente() -> str | None:
    """`OPENAI_REASONING`: "low" (padrão), "minimal", "medium", "high"; "off" → None (não envia o parâmetro).
    Valor desconhecido cai no padrão."""
    v = os.environ.get("OPENAI_REASONING", "").strip().lower()
    if v in _DESLIGADO:
        return None
    return v if v in ESFORCOS else ESFORCO_PADRAO


def llm_do_ambiente() -> LLM | None:
    """A LLM configurada no ambiente, ou None sem `OPENAI_API_KEY`."""
    chave = _chave()
    if not chave:
        return None
    chat, aux = _modelos()
    return OpenAILLM(chave, chat, aux)


def status() -> dict:
    """`{"configurado", "modelo", "modelo_aux", "reasoning"}` para a tela; nunca a chave."""
    configurado = bool(_chave())
    chat, aux = _modelos()
    return {"configurado": configurado, "modelo": chat if configurado else None, "modelo_aux": aux if configurado else None,
            "reasoning": esforco_do_ambiente() if configurado else None}
