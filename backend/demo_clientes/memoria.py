"""Memória consolidada do cliente e resumos de nota, pelo modelo auxiliar ou por regra (DESIGN §10.3).

`memoria.md` é uma lista de fatos (≤ 1,5 KB) que entra no cabeçalho do prompt. Ela é reescrita só quando o
banker aprova uma nota (POST /clientes/{id}/anotacoes) ou na migração. Com LLM, o modelo auxiliar
(`OPENAI_MODEL_AUX`) consolida ficha + notas; sem LLM (ou se a resposta vier inválida: vazia, longa demais
ou com percentual), vale a `memoria_basica`, montada da ficha e dos resumos. Números do motor nunca entram.
"""

from __future__ import annotations

import logging
from pathlib import Path

from demo_clientes import kb, uso
from demo_clientes.kb import LIMITE_MEMORIA, LIMITE_RESUMO, RAIZ_DADOS

_log = logging.getLogger(__name__)

INSTRUCOES_MEMORIA = (
    "Você consolida a memória de um cliente de Wealth Management para o assistente do banker. Receberá a ficha "
    "resumida e as notas da base (título, tipo, data e resumo). A ficha (identidade, patrimônio, perfil, objetivos, "
    "restrições, liquidez) já vai ao assistente à parte: NÃO a repita. Consolide o que as notas acrescentam: pedidos, "
    "decisões, eventos, preferências e combinados, e o que mudou ao longo do tempo. Escreva, em português do Brasil, "
    "uma lista de até 8 itens começando com \"- \", cada um com uma frase curta e factual e a data em aaaa-mm-dd "
    "quando houver. Sem percentuais e sem retorno, volatilidade ou Sharpe: esses números vêm do motor. Sem "
    "cumprimentos nem comentários: só a lista."
)
INSTRUCOES_RESUMO = (
    "Resuma a nota abaixo numa única linha de até 120 caracteres, em português do Brasil, dizendo o fato principal "
    "(o que o cliente pediu, decidiu ou informou). Sem percentuais e sem retorno, volatilidade ou Sharpe. Devolva só a linha."
)


def _reais(x: float) -> str:
    return f"R$ {x:,.0f}".replace(",", ".")


def _texto_da_resposta(r) -> str | None:
    texto = getattr(r, "texto", None) if not isinstance(r, dict) else r.get("texto")
    return texto.strip() if isinstance(texto, str) and texto.strip() else None


def _aux(llm, instrucoes: str, texto: str, tarefa: str, cliente: str | None) -> str | None:
    """Uma chamada ao modelo auxiliar, registrada no log; qualquer falha vira None (sem mensagem do provedor)."""
    if llm is None or not hasattr(llm, "auxiliar"):
        return None
    try:
        r = llm.auxiliar(instrucoes, texto)
    except Exception as e:  # noqa: BLE001 — rede, chave, limite: o chamador cai na versão básica
        _log.warning("Modelo auxiliar falhou em %s (%s).", tarefa, type(e).__name__)
        return None
    u = getattr(r, "uso", None)
    if u is not None:
        uso.registrar({"cliente": cliente, "conversa_id": None, "api": "responses", "tarefa": tarefa, "modelo": u.modelo,
                       "rodada": 0, "tokens_entrada": u.tokens_entrada, "tokens_cache": u.tokens_cache,
                       "tokens_saida": u.tokens_saida, "latencia_ms": u.latencia_ms})
    return _texto_da_resposta(r)


# ------------------------------------------------------------------------------ resumos


def resumo_valido(texto) -> bool:
    return isinstance(texto, str) and 0 < len(texto.strip()) <= LIMITE_RESUMO and "\n" not in texto.strip() and "%" not in texto


def gerar_resumo(nota: dict, ficha: dict | None = None, llm=None) -> str:
    """Linha `resumo` da nota: pelo modelo auxiliar quando há LLM e a resposta é válida; senão, a primeira frase."""
    cliente = (ficha or {}).get("id")
    nome = (ficha or {}).get("nome", "")
    entrada = f"Cliente: {nome}\nTítulo: {nota['titulo']}\nTipo: {nota['tipo']}\nData: {nota['data']}\n\n{nota['texto']}"
    r = _aux(llm, INSTRUCOES_RESUMO, entrada, "resumo_nota", cliente)
    if r is not None:
        r = " ".join(r.split()).strip('"').strip()
        if resumo_valido(r):
            return r
    return kb.resumo_basico(nota["texto"])


# ------------------------------------------------------------------------------ memória


def resumo_suitability(ficha: dict) -> str:
    """'capacidade P4, tolerância P3 → perfil P3 (limitante tolerância); inconsistências: …' ou 'sem suitability
    em dois eixos' quando a ficha não tem o bloco (DESIGN §4.1). Sem percentuais."""
    s = ficha.get("suitability") or {}
    cap, tol = s.get("capacidade") or {}, s.get("tolerancia") or {}
    if not cap.get("nivel") or not tol.get("nivel"):
        return "sem suitability em dois eixos"
    rotulo = {"capacidade": "capacidade", "tolerancia": "tolerância", "ambos": "ambos"}.get(s.get("eixo_limitante"), "?")
    texto = f"capacidade {cap['nivel']}, tolerância {tol['nivel']} → perfil {s.get('perfil', '?')} (limitante {rotulo})"
    inc = [i.get("texto", "") for i in s.get("inconsistencias") or [] if isinstance(i, dict)]
    texto += "; inconsistências: " + " ".join(inc) if inc else "; sem inconsistências"
    if s.get("confirmado_em"):
        texto += f"; confirmada em {s['confirmado_em']} por {s.get('confirmado_por') or '?'}"
    return texto


def memoria_basica(ficha: dict, notas: list[dict]) -> str:
    """Fatos da ficha + um item por nota (da mais nova à mais antiga), sem percentuais, cortada em 1,5 KB."""
    f = ficha
    liq = f.get("liquidez") or {}
    linhas = [
        f"- {f.get('nome', '')}, {f.get('idade', '')} anos, {f.get('profissao', '')}, {f.get('cidade', '')}; "
        f"{f.get('familia', '')}. Cliente desde {f.get('cliente_desde', '')}; banker {f.get('banker', '')}.",
        f"- Perfil declarado {f.get('perfil_declarado', '')}; suitability em dois eixos (regra do grupo): "
        f"{resumo_suitability(f)}; horizonte de {f.get('horizonte_anos', '?')} anos.",
        f"- Patrimônio total {_reais(f.get('patrimonio_total', 0))}; {_reais(f.get('patrimonio_investido_btg', 0))} investidos no BTG.",
    ]
    if f.get("objetivos"):
        linhas.append("- Objetivos: " + "; ".join(f["objetivos"]) + ".")
    if f.get("restricoes"):
        linhas.append("- Restrições: " + "; ".join(f["restricoes"]) + ".")
    if liq.get("valor"):
        linhas.append(f"- Liquidez: {liq.get('necessidade', '')}: {_reais(liq['valor'])} em até {liq.get('prazo_meses', '?')} meses.")
    for n in sorted(notas, key=lambda n: (n["data"], n["id"]), reverse=True):
        linhas.append(f"- {n['data']} ({n['tipo']}): {n['titulo']} — {n['resumo']}")
    linhas = [l for l in linhas if "%" not in l]
    while len(linhas) > 1 and len("\n".join(linhas).encode("utf-8")) > LIMITE_MEMORIA:
        linhas.pop()
    return "\n".join(linhas)


def memoria_valida(texto) -> bool:
    if not isinstance(texto, str):
        return False
    t = texto.strip()
    return bool(t) and len(t.encode("utf-8")) <= LIMITE_MEMORIA and "%" not in t and t.startswith("- ")


def gerar_memoria(ficha: dict, notas: list[dict], llm=None) -> str:
    """A memória consolidada: pelo modelo auxiliar quando há LLM e a resposta é válida; senão, a básica."""
    f = {k: v for k, v in ficha.items() if k not in ("problema_plantado", "suitability", "carteira")}
    f["suitability_dois_eixos"] = resumo_suitability(ficha)
    entrada = "Ficha:\n" + "\n".join(f"{k}: {v}" for k, v in f.items()) + "\n\nNotas:\n" + "\n".join(
        f"- {n['data']} [{n['tipo']}] {n['titulo']}: {n['resumo']}" for n in notas) + "\n\nMemória atual:\n"
    r = _aux(llm, INSTRUCOES_MEMORIA, entrada, "memoria", ficha.get("id"))
    if r is not None and memoria_valida(r):
        return r.strip()
    return memoria_basica(ficha, notas)


def atualizar_memoria(cid: str, raiz: Path = RAIZ_DADOS, llm=None) -> str:
    """Regenera e grava `memoria.md` do cliente (chamada só na aprovação de nota e na migração)."""
    ficha = kb.ler_ficha(cid, raiz)
    texto = gerar_memoria(ficha, kb.ler_notas(cid, raiz), llm)
    kb.gravar_memoria(cid, texto, raiz)
    return texto
