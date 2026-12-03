"""Medição ANTES (26/11/2026): as 3 sugestões da tela por cliente pelo código atual (Chat Completions,
KB inteira no prompt), com a chave real e o ensaio desligado. Não altera nenhum arquivo do projeto.

Grava uma linha por pergunta em `saida` (JSONL): cid, pergunta, chamadas, tokens e latência por chamada.
"""
import json
import os
import sys
import time
from pathlib import Path

BACKEND = Path(r"C:\dev\g04\Sprint 03\Artefatos\Motor de Simulação de Monte Carlo\backend")
SAIDA = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).with_name("antes.jsonl")
sys.path.insert(0, str(BACKEND))
os.chdir(BACKEND)

from demo_clientes import chat, contexto, gravar_ensaio, kb, llm as llm_mod  # noqa: E402
from demo_clientes.llm import Chamada, OpenAILLM, Resposta, _argumentos  # noqa: E402

llm_mod.carregar_env()
os.environ["DEMO_ENSAIO"] = ""


class Medidor(OpenAILLM):
    """O mesmo `completar` do adaptador atual, só registrando `usage` e latência de cada chamada."""

    def __init__(self, chave, modelo):
        super().__init__(chave, modelo)
        self.registros = []

    def completar(self, mensagens, ferramentas):
        pedido = {"model": self.modelo, "messages": mensagens}
        if ferramentas:
            pedido["tools"] = ferramentas
        t0 = time.perf_counter()
        r = self._cliente.chat.completions.create(**pedido)
        dt = time.perf_counter() - t0
        u = r.usage
        det = getattr(u, "prompt_tokens_details", None)
        cache = (getattr(det, "cached_tokens", 0) or 0) if det else 0
        self.registros.append({
            "modelo": r.model, "tokens_entrada": u.prompt_tokens, "tokens_cache": cache,
            "tokens_saida": u.completion_tokens, "latencia_ms": round(dt * 1000),
            "prompt_chars": len(json.dumps(mensagens, ensure_ascii=False)),
            "sistema_chars": len(mensagens[0]["content"]) if mensagens and mensagens[0]["role"] == "system" else 0,
        })
        m = r.choices[0].message
        chamadas = [Chamada(id=c.id, nome=c.function.name, argumentos=_argumentos(c.function.arguments))
                    for c in m.tool_calls or [] if c.type == "function"]
        return Resposta(texto=m.content if m.content is not None else m.refusal, chamadas=chamadas)


def main():
    chave = os.environ.get("OPENAI_API_KEY", "").strip()
    if not chave:
        print("sem chave", file=sys.stderr)
        return 2
    modelo = os.environ.get("OPENAI_MODEL", "").strip() or llm_mod.MODELO_PADRAO
    linhas = []
    for cid in kb.ids_clientes():
        k = contexto.kb_completa(cid)
        for pergunta in gravar_ensaio.perguntas(k)[:3]:
            med = Medidor(chave, modelo)
            t0 = time.perf_counter()
            erro = None
            try:
                saida = chat.responder(cid, [{"papel": "banker", "texto": pergunta}], llm=med, ensaio=None)
            except Exception as e:  # noqa: BLE001
                saida, erro = None, type(e).__name__
            linha = {
                "cid": cid, "pergunta": pergunta, "segundos": round(time.perf_counter() - t0, 1),
                "chamadas": len(med.registros),
                "tokens_entrada": sum(x["tokens_entrada"] for x in med.registros),
                "tokens_cache": sum(x["tokens_cache"] for x in med.registros),
                "tokens_saida": sum(x["tokens_saida"] for x in med.registros),
                "detalhe": med.registros,
                "erro": erro,
                "simulacoes": len(saida["simulacoes"]) if saida else None,
                "nota": bool(saida and saida["nota_proposta"]),
                "sem_fonte": saida["numeros_sem_fonte"] if saida else None,
                "modelo": modelo,
            }
            linhas.append(linha)
            print(f"{cid} | {pergunta[:50]:50} | {linha['chamadas']} ch | ent {linha['tokens_entrada']} "
                  f"(cache {linha['tokens_cache']}) | sai {linha['tokens_saida']} | {linha['segundos']} s | {erro or 'ok'}",
                  flush=True)
    SAIDA.write_text("\n".join(json.dumps(x, ensure_ascii=False) for x in linhas) + "\n", encoding="utf-8")
    print(f"\n{len(linhas)} perguntas, {sum(x['chamadas'] for x in linhas)} chamadas → {SAIDA}")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(errors="replace")
    sys.exit(main())
