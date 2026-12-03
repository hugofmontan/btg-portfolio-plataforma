"""Medição de uma conversa de 10 turnos encadeados (26/11/2026), com a chave real e o ensaio desligado.

Os 10 turnos do banker se seguem (alerta → alerta ligado → simulação → liquidez da simulação → comparação com a
CAL → nota → suitability → segunda simulação → comparação das duas → anotar), de propósito: o 9º turno só faz
sentido com os turnos 3 e 8 na conversa. Dois modos, para comparar o custo do transporte:

- `encadeado` (o normal da tela): o `conversa_id` da resposta anterior volta no pedido seguinte e o backend
  manda só a mensagem nova com `previous_response_id` (a partir de 8 turnos guardados, o resumo rolante entra);
- `solto`: `conversa_id=None` em todo turno (conversa nova no backend), com a conversa inteira no corpo, como a
  tela já manda; é o caminho de reserva (processo reiniciado) e equivale a reenviar o histórico a cada turno.

Uso, a partir de `backend/`::

    .venv\\Scripts\\python docs\\medir_conversa.py --modo encadeado [--cliente rafael-moreira] [saida.jsonl]
    .venv\\Scripts\\python docs\\medir_conversa.py --modo solto ...

Grava uma linha por turno (tokens vêm do log `logs/tokens.jsonl`: só os eventos novos deste processo) e imprime a
tabela e os totais com o custo pela tabela de preços de `docs/medicao_tokens.md`.
"""
import argparse
import json
import os
import sys
import time
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(BACKEND))
os.chdir(BACKEND)

from demo_clientes import chat, llm as llm_mod, uso  # noqa: E402

llm_mod.carregar_env()
os.environ["DEMO_ENSAIO"] = ""

TURNOS = [
    'Como explico ao cliente o alerta "Concentração num só ativo"?',
    "E o alerta de liquidez, está ligado a isso?",
    "E se reduzirmos BTG ALPHA para 20%, levando a diferença para o CDI?",
    "Com essa mudança a necessidade de liquidez fica coberta?",
    "Compare essa carteira simulada com a carteira ótima do perfil na CAL: o que muda por classe?",
    "O que o Rafael disse na ligação de março sobre o BTG ALPHA?",
    "A suitability em dois eixos dele aponta alguma inconsistência? Resuma em uma frase para eu dizer ao cliente.",
    "E se, em vez disso, metade do que sai do BTG ALPHA fosse para o S&P BRL e metade para o CDI?",
    "Das duas simulações, qual fica mais perto do perfil declarado pela volatilidade?",
    "Anote que o Rafael vai decidir sobre a redução do BTG ALPHA depois da rodada da startup.",
]
# US$ por milhão de tokens (openai.com/api/pricing, 26/11/2026): entrada, entrada em cache, saída
PRECOS = {"gpt-5.5": (2.50, 0.25, 15.00), "gpt-5.4-mini": (0.75, 0.075, 4.50)}


def custo(eventos: list[dict]) -> float:
    total = 0.0
    for e in eventos:
        p = PRECOS.get(str(e.get("modelo")), PRECOS["gpt-5.5"])
        ent, cache, sai = int(e.get("tokens_entrada") or 0), int(e.get("tokens_cache") or 0), int(e.get("tokens_saida") or 0)
        total += ((ent - cache) * p[0] + cache * p[1] + sai * p[2]) / 1e6
    return total


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--modo", choices=("encadeado", "solto"), required=True)
    parser.add_argument("--cliente", default="rafael-moreira")
    parser.add_argument("saida", nargs="?", default=None)
    args = parser.parse_args()
    saida = Path(args.saida) if args.saida else Path(__file__).with_name(f"medicao_conversa_{args.modo}.jsonl")

    modelo_llm = llm_mod.llm_do_ambiente()
    if modelo_llm is None:
        print("sem chave", file=sys.stderr)
        return 2
    chat.conversas.limpar()
    mensagens: list[dict] = []
    conversa_id = None
    linhas = []
    for i, pergunta in enumerate(TURNOS, start=1):
        mensagens.append({"papel": "banker", "texto": pergunta})
        antes = len(uso.ler())
        t0 = time.perf_counter()
        erro, r = None, None
        try:
            r = chat.responder(args.cliente, mensagens, llm=modelo_llm, ensaio=None,
                               conversa_id=conversa_id if args.modo == "encadeado" else None)
        except Exception as e:  # noqa: BLE001
            erro = type(e).__name__
        eventos = uso.ler()[antes:]
        resposta = r["resposta"] if r else "(sem resposta)"
        mensagens.append({"papel": "assistente", "texto": resposta})
        if r and args.modo == "encadeado":
            conversa_id = r["conversa_id"]
        linha = {
            "modo": args.modo, "cid": args.cliente, "turno": i, "pergunta": pergunta,
            "segundos": round(time.perf_counter() - t0, 1), "chamadas": len(eventos),
            "chamadas_chat": sum(1 for e in eventos if e.get("tarefa") == "chat"),
            "resumo_rolante": any(e.get("tarefa") == "resumo" for e in eventos),
            "tokens_entrada": sum(int(e.get("tokens_entrada") or 0) for e in eventos),
            "tokens_cache": sum(int(e.get("tokens_cache") or 0) for e in eventos),
            "tokens_saida": sum(int(e.get("tokens_saida") or 0) for e in eventos),
            "custo_usd": round(custo(eventos), 5),
            "detalhe": [{k: e.get(k) for k in ("tarefa", "modelo", "rodada", "tokens_entrada", "tokens_cache", "tokens_saida", "latencia_ms")} for e in eventos],
            "erro": erro, "simulacoes": len(r["simulacoes"]) if r else None, "nota": bool(r and r["nota_proposta"]),
            "sem_fonte": r["numeros_sem_fonte"] if r else None, "resposta": resposta, "modelo": modelo_llm.modelo,
            "reasoning": modelo_llm.esforco, "verbosity": modelo_llm.verbosidade,
        }
        linhas.append(linha)
        print(f"{i:2} | {pergunta[:48]:48} | {linha['chamadas']} ch | ent {linha['tokens_entrada']:5} (cache {linha['tokens_cache']:5}) "
              f"| sai {linha['tokens_saida']:4} | {linha['segundos']:5} s | US$ {linha['custo_usd']:.4f} | {erro or 'ok'}"
              f"{' | resumo' if linha['resumo_rolante'] else ''} | sem fonte {linha['sem_fonte']}", flush=True)
    saida.write_text("\n".join(json.dumps(x, ensure_ascii=False) for x in linhas) + "\n", encoding="utf-8")
    tot = {k: sum(x[k] for x in linhas) for k in ("chamadas", "tokens_entrada", "tokens_cache", "tokens_saida", "segundos")}
    print(f"\n{args.modo}: {len(linhas)} turnos, {tot['chamadas']} chamadas, entrada {tot['tokens_entrada']} "
          f"(cache {tot['tokens_cache']}, {tot['tokens_cache'] / max(tot['tokens_entrada'], 1):.0%}), saída {tot['tokens_saida']}, "
          f"US$ {sum(x['custo_usd'] for x in linhas):.4f}, {tot['segundos']:.1f} s → {saida}")
    return 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    sys.exit(main())
