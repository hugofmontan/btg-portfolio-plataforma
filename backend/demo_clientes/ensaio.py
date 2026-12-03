"""Ensaio da demo: grava respostas do assistente e as reproduz sem rede (DESIGN §5.6).

`DEMO_ENSAIO=gravar` grava cada resposta da OpenAI em `<pasta>/<id do cliente>.json`, como
`{pergunta normalizada: resposta}`. `DEMO_ENSAIO=reproduzir` devolve a gravada sem chamar a LLM.
Em qualquer modo, se não houver chave ou a OpenAI falhar, o chat cai na resposta gravada (se houver).
"""

from __future__ import annotations

import json
import logging
import os
import re
import unicodedata
from pathlib import Path

_log = logging.getLogger(__name__)

MODOS = ("", "gravar", "reproduzir")
_ID = re.compile(r"[a-z0-9-]{1,40}")  # mesmo formato dos ids da KB: nada de "..", "/" ou "\" no nome do arquivo
_PONTUACAO_FINAL = " .,;:!?…"


def modo() -> str:
    """`DEMO_ENSAIO`: "" (desligado), "gravar" ou "reproduzir". Valor desconhecido desliga, com aviso no log."""
    valor = os.environ.get("DEMO_ENSAIO", "").strip().lower()
    if valor not in MODOS:
        _log.warning("DEMO_ENSAIO=%r não é 'gravar' nem 'reproduzir': ensaio desligado.", valor)
        return ""
    return valor


def chave_pergunta(texto: str) -> str:
    """Minúsculas, sem acento, espaços colapsados e sem pontuação final: "  Como EXPLICO?? " → "como explico"."""
    sem_acento = "".join(c for c in unicodedata.normalize("NFKD", texto) if not unicodedata.combining(c))
    return " ".join(sem_acento.lower().split()).rstrip(_PONTUACAO_FINAL)


class Ensaio:
    """Respostas gravadas por cliente em `<pasta>/<cid>.json`."""

    def __init__(self, pasta: Path):
        self.pasta = Path(pasta)

    def _arquivo(self, cid: str) -> Path | None:
        if not isinstance(cid, str) or not _ID.fullmatch(cid):
            return None
        return self.pasta / f"{cid}.json"

    @staticmethod
    def _ler(arquivo: Path) -> dict:
        """As respostas gravadas; arquivo ausente, ilegível ou que não é um objeto JSON → `{}`, sem exceção.

        O ensaio é a rede de segurança da apresentação: um arquivo estragado (edição manual, gravação
        interrompida) não pode derrubar o chat. O aviso no log leva só o nome do arquivo.
        """
        if not arquivo.is_file():
            return {}
        try:
            respostas = json.loads(arquivo.read_text(encoding="utf-8"))
        except (OSError, ValueError):  # ValueError cobre JSON inválido e bytes fora do UTF-8
            _log.warning("Ensaio %s ilegível: tratado como vazio.", arquivo.name)
            return {}
        if not isinstance(respostas, dict):
            _log.warning("Ensaio %s não é um objeto {pergunta: resposta}: tratado como vazio.", arquivo.name)
            return {}
        return respostas

    def gravar(self, cid: str, pergunta: str, resposta: dict) -> None:
        """Grava (ou substitui) a resposta da pergunta, mantendo as outras do cliente."""
        arquivo = self._arquivo(cid)
        if arquivo is None:
            raise ValueError(f"Id de cliente inválido para o ensaio: {cid!r}.")
        respostas = self._ler(arquivo)
        respostas[chave_pergunta(pergunta)] = resposta
        arquivo.parent.mkdir(parents=True, exist_ok=True)
        arquivo.write_text(json.dumps(respostas, ensure_ascii=False, indent=2, default=str) + "\n",
                           encoding="utf-8", newline="\n")

    def buscar(self, cid: str, pergunta: str) -> dict | None:
        """A resposta gravada para a pergunta (comparada pela chave normalizada), ou None.

        Resposta gravada fora do formato (não é um objeto) conta como ausente.
        """
        arquivo = self._arquivo(cid)
        if arquivo is None:
            return None
        resposta = self._ler(arquivo).get(chave_pergunta(pergunta))
        return resposta if isinstance(resposta, dict) else None
