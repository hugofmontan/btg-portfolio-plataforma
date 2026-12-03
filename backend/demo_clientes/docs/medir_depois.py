"""Medição DEPOIS (26/11/2026): as mesmas 15 perguntas (3 sugestões da tela por cliente) pelo código novo
(Responses API, ferramentas primeiro, prefixo estável), com a chave real e o ensaio desligado. Cada pergunta
numa conversa nova, como no ANTES. Grava uma linha por pergunta em `saida` (JSONL) no mesmo formato."""
import json
import os
import sys
import time
from pathlib import Path

BACKEND = Path(r"C:\dev\g04\Sprint 03\Artefatos\Motor de Simulação de Monte Carlo\backend")
SAIDA = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).with_name("depois.jsonl")
sys.path.insert(0, str(BACKEND))
os.chdir(BACKEND)

from demo_clientes import chat, contexto, gravar_ensaio, kb, llm as llm_mod, uso  # noqa: E402

llm_mod.carregar_env()
os.environ["DEMO_ENSAIO"] = ""


def main():
    modelo_llm = llm_mod.llm_do_ambiente()
    if modelo_llm is None:
        print("sem chave", file=sys.stderr)
        return 2
    linhas = []
    for cid in kb.ids_clientes():
        k = contexto.kb_completa(cid)
        for pergunta in gravar_ensaio.perguntas(k)[:3]:
            antes = len(uso.ler())
            t0 = time.perf_counter()
            erro, saida = None, None
            try:
                saida = chat.responder(cid, [{"papel": "banker", "texto": pergunta}], llm=modelo_llm, ensaio=None)
            except Exception as e:  # noqa: BLE001
                erro = type(e).__name__
            eventos = uso.ler()[antes:]
            detalhe = [{"modelo": e["modelo"], "tokens_entrada": e["tokens_entrada"], "tokens_cache": e["tokens_cache"],
                        "tokens_saida": e["tokens_saida"], "latencia_ms": e["latencia_ms"], "rodada": e["rodada"],
                        "instrucoes_chars": len(chat.instrucoes(k))} for e in eventos]
            linha = {
                "cid": cid, "pergunta": pergunta, "segundos": round(time.perf_counter() - t0, 1),
                "chamadas": len(eventos),
                "tokens_entrada": sum(e["tokens_entrada"] for e in eventos),
                "tokens_cache": sum(e["tokens_cache"] for e in eventos),
                "tokens_saida": sum(e["tokens_saida"] for e in eventos),
                "detalhe": detalhe, "erro": erro,
                "simulacoes": len(saida["simulacoes"]) if saida else None,
                "nota": bool(saida and saida["nota_proposta"]),
                "sem_fonte": saida["numeros_sem_fonte"] if saida else None,
                "ferramentas": None,
                "resposta": saida["resposta"] if saida else None,
                "modelo": modelo_llm.modelo,
            }
            linhas.append(linha)
            print(f"{cid} | {pergunta[:50]:50} | {linha['chamadas']} ch | ent {linha['tokens_entrada']} "
                  f"(cache {linha['tokens_cache']}) | sai {linha['tokens_saida']} | {linha['segundos']} s | {erro or 'ok'}"
                  f" | sem fonte {linha['sem_fonte']}", flush=True)
    SAIDA.write_text("\n".join(json.dumps(x, ensure_ascii=False) for x in linhas) + "\n", encoding="utf-8")
    print(f"\n{len(linhas)} perguntas, {sum(x['chamadas'] for x in linhas)} chamadas → {SAIDA}")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(errors="replace")
    sys.exit(main())
