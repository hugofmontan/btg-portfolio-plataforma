"""Acompanhamento (pilar 4, DESIGN §12): a carteira de clientes do banker numa tabela.

Uma linha por cliente, com o perfil declarado e o pela carteira, os alertas derivados (`contexto.alertas`, já
sem o `desvio_otima`, que saiu com a CAL em 03/12/2026), a severidade máxima, a última nota e a contagem de notas por tipo (de `indice.json`),
ordenada da severidade mais alta para a mais baixa. Só lê o que a KB e o contexto já têm: nenhum número novo.
"""

from __future__ import annotations

from collections import Counter
from pathlib import Path

from demo_clientes import contexto, kb
from demo_clientes.kb import RAIZ_DADOS

PESO_SEVERIDADE = {"alta": 3, "media": 2, "baixa": 1, "nenhuma": 0}
_CAMPOS_DA_FICHA = ("id", "nome", "perfil_declarado", "banker", "idade", "profissao", "cidade")


def severidade_maxima(alertas: list[dict]) -> str:
    """'alta' > 'media' > 'baixa'; sem alertas, 'nenhuma'."""
    conhecidas = [a.get("severidade") for a in alertas if a.get("severidade") in PESO_SEVERIDADE]
    return max(conhecidas, key=PESO_SEVERIDADE.__getitem__, default="nenhuma")


def linha_do_cliente(cid: str, raiz: Path = RAIZ_DADOS) -> dict:
    k = contexto.kb_completa(cid, raiz)
    indice = sorted(k["indice"], key=lambda n: (n["data"], n["id"]))
    ultima = indice[-1] if indice else None
    return {
        **{c: k["ficha"].get(c) for c in _CAMPOS_DA_FICHA},
        "perfil_carteira": k["contexto"]["perfil_proximo"]["id"],
        "alertas": [{c: a[c] for c in ("id", "titulo", "severidade", "detalhe")} for a in k["alertas"]],
        "severidade_maxima": severidade_maxima(k["alertas"]),
        "ultima_nota": {c: ultima[c] for c in ("id", "data", "tipo", "titulo")} if ultima else None,
        "notas_por_tipo": dict(Counter(n["tipo"] for n in indice)),
        "total_notas": len(indice),
        "indice": [{c: n[c] for c in ("id", "data", "tipo", "titulo")} for n in indice],
    }


def resumo(raiz: Path = RAIZ_DADOS) -> list[dict]:
    """Todas as linhas, da severidade máxima mais alta para a mais baixa; no empate, mais alertas primeiro e
    depois a ordem dos ids."""
    linhas = [linha_do_cliente(cid, raiz) for cid in kb.ids_clientes(raiz)]
    linhas.sort(key=lambda l: (-PESO_SEVERIDADE[l["severidade_maxima"]], -len(l["alertas"]), l["id"]))
    return linhas
