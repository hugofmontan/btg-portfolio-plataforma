"""Migração única da KB legada (historico/*.md + anotacoes.jsonl) para notas tipadas + indice.json + memoria.md.

Uso, a partir de `backend/`::

    .venv\\Scripts\\python.exe -m demo_clientes.migrar_kb [--cliente ID ...] [--manter-legado] [--sem-llm] [--raiz PASTA]

Para cada cliente: cada registro do histórico vira `notas/<mesmo id>.md` (tipo pelo slug: reunião,
ligação → decisão, evento), cada linha de `anotacoes.jsonl` vira nota `anotacao`; a linha `resumo` sai do
modelo auxiliar quando há chave (e `--sem-llm` não foi passado), senão da primeira frase; `indice.json` e
`memoria.md` são gerados; o legado é apagado (a não ser com `--manter-legado`). Rodar de novo não duplica:
nota que já existe em `notas/` é mantida como está. Idempotente também depois de `gerador` regravar o
histórico: só os ids novos entram.
"""

from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path

from demo_clientes import kb, llm as llm_mod, memoria
from demo_clientes.kb import RAIZ_DADOS


def migrar_cliente(cid: str, raiz: Path = RAIZ_DADOS, llm=None, manter_legado: bool = False) -> dict:
    """Converte o legado do cliente e devolve `{id, notas, memoria_bytes, legado_removido}`."""
    pasta = kb.pasta_cliente(cid, raiz)
    ficha = kb.ler_ficha(cid, raiz)
    existentes = {p.stem for p in (pasta / "notas").glob("*.md")} if (pasta / "notas").is_dir() else set()
    for n in kb.notas_legadas(cid, raiz):
        if n["id"] in existentes:
            continue
        n["resumo"] = memoria.gerar_resumo(n, ficha, llm)
        kb.gravar_nota(cid, n, raiz)
    legado_removido = False
    if not manter_legado:
        if (pasta / "historico").is_dir():
            shutil.rmtree(pasta / "historico")
            legado_removido = True
        if (pasta / "anotacoes.jsonl").is_file():
            (pasta / "anotacoes.jsonl").unlink()
            legado_removido = True
    indice = kb.regenerar_indice(cid, raiz)
    mem = memoria.atualizar_memoria(cid, raiz, llm)
    return {"id": cid, "notas": len(indice), "memoria_bytes": len(mem.encode("utf-8")), "legado_removido": legado_removido}


def migrar(raiz: Path = RAIZ_DADOS, llm=None, manter_legado: bool = False, ids: list[str] | None = None) -> list[dict]:
    return [migrar_cliente(cid, raiz, llm, manter_legado) for cid in (ids or kb.ids_clientes(raiz))]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m demo_clientes.migrar_kb",
                                     description="Converte historico/ e anotacoes.jsonl em notas tipadas + indice.json + memoria.md.")
    parser.add_argument("--cliente", action="append", help="id do cliente (repetível); sem isto, todos")
    parser.add_argument("--manter-legado", action="store_true", help="não apaga historico/ nem anotacoes.jsonl")
    parser.add_argument("--sem-llm", action="store_true", help="resumos e memória por regra, mesmo com chave")
    parser.add_argument("--raiz", default=str(RAIZ_DADOS), help="pasta dos clientes (padrão: dados/)")
    args = parser.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    raiz = Path(args.raiz)
    ids = args.cliente or kb.ids_clientes(raiz)
    if desconhecidos := sorted(set(ids) - set(kb.ids_clientes(raiz))):
        print(f"Cliente(s) fora da KB: {', '.join(desconhecidos)}.", file=sys.stderr)
        return 2
    llm = None
    if not args.sem_llm:
        llm_mod.carregar_env()
        llm = llm_mod.llm_do_ambiente()
        print("Resumos e memória pelo modelo auxiliar" if llm else "Sem OPENAI_API_KEY: resumos e memória por regra.")
    for linha in migrar(raiz, llm, args.manter_legado, ids):
        print(f"{linha['id']}: {linha['notas']} notas, memória de {linha['memoria_bytes']} bytes"
              + (", legado removido" if linha["legado_removido"] else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
