"""Log de tokens da demo (DESIGN §11.5): uma linha JSON por chamada à OpenAI em `logs/tokens.jsonl`.

Cada linha traz modelo, tokens de entrada, tokens em cache (`usage.input_tokens_details.cached_tokens`
na Responses API; `prompt_tokens_details.cached_tokens` na Chat Completions), tokens de saída, latência e
a rodada de ferramenta. Resumo por cliente e dia, a partir de `backend/`::

    .venv\\Scripts\\python.exe -m demo_clientes.uso [--arquivo CAMINHO]

A pasta `logs/` está fora do git com o resto da demo (`.git/info/exclude`).
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from datetime import datetime
from pathlib import Path

ARQUIVO_LOG = Path(__file__).parent / "logs" / "tokens.jsonl"
CAMPOS = ("ts", "cliente", "conversa_id", "api", "tarefa", "modelo", "rodada",
          "tokens_entrada", "tokens_cache", "tokens_saida", "latencia_ms")
_NUMERICOS = ("tokens_entrada", "tokens_cache", "tokens_saida")


def registrar(evento: dict, arquivo: Path | None = None) -> dict:
    """Acrescenta `evento` (só os `CAMPOS`, com `ts` de agora) ao log e devolve a linha gravada."""
    arquivo = Path(arquivo) if arquivo is not None else ARQUIVO_LOG
    linha = {"ts": datetime.now().isoformat(timespec="seconds")}
    linha.update({c: evento.get(c) for c in CAMPOS if c != "ts"})
    arquivo.parent.mkdir(parents=True, exist_ok=True)
    with open(arquivo, "a", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(linha, ensure_ascii=False) + "\n")
    return linha


def ler(arquivo: Path | None = None) -> list[dict]:
    """Todas as linhas do log (arquivo ausente → lista vazia; linha ilegível é pulada)."""
    arquivo = Path(arquivo) if arquivo is not None else ARQUIVO_LOG
    if not arquivo.is_file():
        return []
    eventos = []
    for linha in arquivo.read_text(encoding="utf-8").splitlines():
        if not linha.strip():
            continue
        try:
            eventos.append(json.loads(linha))
        except ValueError:
            continue
    return eventos


def resumir(eventos: list[dict]) -> list[dict]:
    """Por (cliente, dia): chamadas, tokens de entrada, em cache e de saída, e a fração em cache."""
    grupos: dict[tuple[str, str], dict] = defaultdict(lambda: {"chamadas": 0, **{c: 0 for c in _NUMERICOS}})
    for e in eventos:
        chave = (str(e.get("cliente") or "-"), str(e.get("ts") or "")[:10] or "-")
        g = grupos[chave]
        g["chamadas"] += 1
        for c in _NUMERICOS:
            g[c] += int(e.get(c) or 0)
    saida = []
    for (cliente, dia), g in sorted(grupos.items()):
        saida.append({"cliente": cliente, "dia": dia, **g,
                      "fracao_cache": g["tokens_cache"] / g["tokens_entrada"] if g["tokens_entrada"] else 0.0})
    return saida


def tabela(resumo: list[dict]) -> str:
    cab = ("cliente", "dia", "chamadas", "entrada", "cache", "cache %", "saída")
    linhas = [cab] + [
        (r["cliente"], r["dia"], str(r["chamadas"]), str(r["tokens_entrada"]), str(r["tokens_cache"]),
         f"{r['fracao_cache'] * 100:.0f}%", str(r["tokens_saida"]))
        for r in resumo
    ]
    larguras = [max(len(l[i]) for l in linhas) for i in range(len(cab))]
    return "\n".join("  ".join(c.ljust(larguras[i]) for i, c in enumerate(l)) for l in linhas)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m demo_clientes.uso",
                                     description="Resume o log de tokens do chat da demo por cliente e dia.")
    parser.add_argument("--arquivo", default=str(ARQUIVO_LOG), help="caminho do JSONL (padrão: logs/tokens.jsonl)")
    args = parser.parse_args(argv)
    eventos = ler(Path(args.arquivo))
    if not eventos:
        print(f"Log vazio ou ausente: {args.arquivo}")
        return 0
    resumo = resumir(eventos)
    print(tabela(resumo))
    total_ent = sum(r["tokens_entrada"] for r in resumo)
    total_cache = sum(r["tokens_cache"] for r in resumo)
    print(f"\n{sum(r['chamadas'] for r in resumo)} chamadas; {total_ent} tokens de entrada "
          f"({100 * total_cache / total_ent if total_ent else 0:.0f}% em cache); "
          f"{sum(r['tokens_saida'] for r in resumo)} de saída.")
    return 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    sys.exit(main())
