"""Rotas `/clientes` da demo (contrato da DESIGN §6): lista, KB do cliente, chat do banker e anotações.

Os handlers leem `RAIZ`, `ENSAIO` e `obter_llm` deste módulo a cada chamada, para os testes
trocarem a pasta da KB, o ensaio e a LLM. Erros saem no padrão da API (`{code, message, details}`)
pelo handler de `PipelineError` de `montecarlo.api`; os status ficam em `app.py`.
"""

from __future__ import annotations

from pathlib import Path
from typing import Literal

from fastapi import APIRouter
from pydantic import BaseModel

from montecarlo.erros import MotorErro

from demo_clientes import acompanhamento, chat, contexto, kb, llm, memoria, performance, suitability
from demo_clientes.ensaio import Ensaio

RAIZ: Path = kb.RAIZ_DADOS
ENSAIO: Ensaio | None = Ensaio(Path(__file__).parent / "ensaio")
obter_llm = llm.llm_do_ambiente

_CAMPOS_DA_LISTA = (
    "id", "nome", "idade", "profissao", "cidade", "patrimonio_total", "perfil_declarado",
    "horizonte_anos", "cliente_desde", "banker",   # Task 9: cartões da aba Clientes (aditivo ao §6)
)
_CAMPOS_DO_ALERTA = ("id", "titulo", "severidade")

router = APIRouter(prefix="/clientes", tags=["demo clientes"])
# Pilar 4 (DESIGN §12): fora do prefixo /clientes.
router_acompanhamento = APIRouter(tags=["demo clientes"])


class Mensagem(BaseModel):
    papel: Literal["banker", "assistente"]
    texto: str


class ChatPedido(BaseModel):
    mensagens: list[Mensagem]
    # id da conversa devolvido pela resposta anterior; encadeia o previous_response_id (None = conversa nova)
    conversa_id: str | None = None


class NotaPedido(BaseModel):
    titulo: str
    texto: str
    tipo: str = "anotacao"
    # chat: proposta pelo assistente e aprovada; banker: escrita ou subida na aba Agente (03/12/2026)
    origem: Literal["chat", "banker"] = "chat"


class SuitabilityPedido(BaseModel):
    # id do item → pontos da opção confirmada pelo banker (os 9 itens dos dois eixos)
    respostas: dict[str, int]
    # True: o perfil calculado passa a ser o perfil declarado da ficha
    aplicar_perfil: bool = False


@router.get("")
def listar_clientes() -> dict:
    """Os clientes da KB por perfil declarado, com o perfil pela carteira, os alertas (sem o detalhe) e o
    retorno recente da carteira contra o CDI (tela 1.1, 03/12/2026)."""
    clientes = []
    for cid in kb.ids_clientes(RAIZ):
        k = contexto.kb_completa(cid, RAIZ)
        clientes.append({
            **{c: k["ficha"][c] for c in _CAMPOS_DA_LISTA},
            "perfil_carteira": k["contexto"]["perfil_proximo"]["id"],
            "alertas": [{c: a[c] for c in _CAMPOS_DO_ALERTA} for a in k["alertas"]],
            "recente": performance.recente_da_carteira(k["ficha"]["carteira"]),
        })
    clientes.sort(key=lambda c: c["perfil_declarado"])  # estável: no mesmo perfil, a ordem dos ids
    return {"clientes": clientes, "llm": llm.status()}


@router.get("/{cid}")
def obter_cliente(cid: str) -> dict:
    """`kb_completa`: ficha, histórico, anotações, índice das notas, memória, contexto e alertas."""
    return contexto.kb_completa(cid, RAIZ)


@router.get("/{cid}/notas/{nid}")
def obter_nota(cid: str, nid: str) -> dict:
    """Nota inteira da KB (`{id, tipo, data, titulo, resumo, links, origem, texto}`), para o leitor da aba Agente."""
    kb.ler_ficha(cid, RAIZ)  # cliente desconhecido → 404 cliente_desconhecido
    nota = kb.ler_nota(cid, nid, RAIZ)
    if nota is None:
        raise MotorErro(f"A nota '{nid}' não existe na base do cliente.", code="nota_desconhecida", details={"id": cid, "nota": nid})
    return nota


@router.get("/{cid}/performance")
def obter_performance(cid: str) -> dict:
    """Histórico da carteira do cliente (pesos de hoje, rebalanceados todo pregão) contra a carteira-modelo do
    perfil declarado e o CDI: base 100, métricas por período, queda desde o pico, anos civis e contribuição."""
    ficha = kb.ler_ficha(cid, RAIZ)
    return performance.performance_da_carteira(ficha["carteira"], ficha["perfil_declarado"])


@router.post("/{cid}/chat")
def conversar(cid: str, pedido: ChatPedido) -> dict:
    """Resposta do assistente à última mensagem do banker (`chat.responder`), com `conversa_id` e `uso`."""
    mensagens = [m.model_dump() for m in pedido.mensagens]
    return chat.responder(cid, mensagens, llm=obter_llm(), raiz=RAIZ, ensaio=ENSAIO, conversa_id=pedido.conversa_id)


@router.post("/{cid}/anotacoes")
def anotar(cid: str, pedido: NotaPedido) -> dict:
    """Grava a nota aprovada pelo banker e regenera a memória do cliente (modelo auxiliar quando há chave).
    Título ou texto vazio ou longo demais, ou tipo desconhecido → `entrada_invalida`."""
    try:
        nota = kb.gravar_anotacao(cid, pedido.titulo, pedido.texto, RAIZ, tipo=pedido.tipo, origem=pedido.origem)
    except ValueError as e:
        raise MotorErro(str(e), code="entrada_invalida") from None
    memoria.atualizar_memoria(cid, RAIZ, llm=obter_llm())
    return nota


# ---------------------------------------------------------------- suitability (DESIGN §4.1, 26/11)


@router.get("/{cid}/suitability")
def obter_suitability(cid: str) -> dict:
    """O bloco atual da ficha, o perfil declarado, os itens dos dois eixos com as opções e os pares com números."""
    return suitability.estado(cid, RAIZ)


@router.post("/{cid}/suitability/extrair")
def extrair_suitability(cid: str) -> dict:
    """Proposta de resposta por item: ficha (itens objetivos) + modelo auxiliar sobre as notas, com evidência.
    Nada é gravado; a LLM não define o perfil."""
    return suitability.extrair(cid, RAIZ, obter_llm())


@router.post("/{cid}/suitability")
def confirmar_suitability(cid: str, pedido: SuitabilityPedido) -> dict:
    """Respostas confirmadas pelo banker → eixos, perfil e inconsistências gravados na ficha, nota `decisao`,
    índice e memória regenerados; `aplicar_perfil` muda o perfil declarado. Respostas inválidas → `entrada_invalida`."""
    try:
        return suitability.confirmar(cid, pedido.respostas, pedido.aplicar_perfil, RAIZ, llm=obter_llm())
    except ValueError as e:
        raise MotorErro(str(e), code="entrada_invalida") from None


# ----------------------------------------------------------------- acompanhamento (DESIGN §12)


@router_acompanhamento.get("/acompanhamento")
def listar_acompanhamento() -> dict:
    """Uma linha por cliente (perfil, alertas com detalhe, severidade máxima, última nota, notas por tipo e o
    índice), da severidade mais alta para a mais baixa."""
    return {"clientes": acompanhamento.resumo(RAIZ)}
