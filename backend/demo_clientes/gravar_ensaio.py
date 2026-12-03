"""Grava o ensaio da apresentação: as 3 sugestões da tela + 1 pergunta livre por cliente (DESIGN §5.6).

Uso, a partir de `backend/` (precisa de `OPENAI_API_KEY` em `backend/.env`)::

    .venv\\Scripts\\python.exe -m demo_clientes.gravar_ensaio [--cliente ID ...] [--modelo MODELO]

Cada pergunta vai sozinha (conversa nova) pelo `chat.responder` real, com `DEMO_ENSAIO=gravar` neste
processo, e a resposta fica em `demo_clientes/ensaio/<id>.json`. As sugestões repetem o texto de
`frontend/src/clientes/sugestoes.ts` (o teste `test_textos_fixos_existem_em_sugestoes_ts` confere), para
a chave normalizada bater quando o banker clicar na sugestão. `propor_nota` só propõe: nada vai para a KB.

Imprime, por pergunta, o tempo de ponta a ponta, os números sem fonte e as conferências das regras do
prompt (DESIGN §5.3) que dá para checar no texto. As conferências são heurísticas (palavras-chave): o
que elas apontam, ou deixam de apontar, ainda pede leitura humana.
"""

from __future__ import annotations

import argparse
import os
import re
import sys
import time
from pathlib import Path

from montecarlo.erros import MotorErro

from demo_clientes import chat, contexto, kb, llm
from demo_clientes.ensaio import Ensaio
from demo_clientes.kb import RAIZ_DADOS

PASTA_ENSAIO = Path(__file__).parent / "ensaio"
PERGUNTA_LIVRE = "Resuma este cliente em 3 frases para eu abrir a reunião."
FRASE_CVM = "Sugestão para discussão com o cliente; não é recomendação (Res. CVM 20/2021)."
MAX_LINHAS = 8

# ------------------------------------------------------------------ sugestões da tela
# Espelho de `frontend/src/clientes/sugestoes.ts` (mesma prioridade, mesmos textos).

PRIORIDADE = ("concentracao", "moedas", "fora_do_perfil", "liquidez", "longe_da_fronteira", "desvio_classe")
PERGUNTA_ALERTA = 'Como explico ao cliente o alerta "{titulo}"?'
PERGUNTA_SEM_ALERTA = "Como explico ao cliente a carteira atual dele?"
E_SE_CONCENTRACAO = "E se reduzirmos {serie} para 20%, levando a diferença para o CDI?"
E_SE_DESVIO = "E se aproximarmos as classes da carteira do perfil {perfil}?"
E_SE_FIXO = {
    "moedas": "E se zerarmos o dólar (BRL), levando o peso para o CDI?",
    "longe_da_fronteira": "E se usarmos os pesos de máximo Sharpe da fronteira?",
    "liquidez": "E se aumentarmos o CDI para cobrir a necessidade de liquidez?",
}
E_SE_PADRAO = "E se reduzirmos a renda variável à metade?"
ANOTE = "Anote que o cliente quer revisar a carteira em 3 meses."


def _pedacos(modelo: str) -> list[str]:
    return [p for p in re.split(r"\{\w+\}", modelo) if p]


# Trechos literais que precisam existir em sugestoes.ts (os modelos com campo entram em pedaços).
TEXTOS_DA_TELA = tuple(
    _pedacos(PERGUNTA_ALERTA) + [PERGUNTA_SEM_ALERTA] + _pedacos(E_SE_CONCENTRACAO) + _pedacos(E_SE_DESVIO)
    + list(E_SE_FIXO.values()) + [E_SE_PADRAO, ANOTE]
)


def alerta_principal(alertas: list[dict]) -> dict | None:
    """O alerta que as sugestões 1 e 2 exploram: menor posição em `PRIORIDADE`; no empate, o primeiro."""
    def posicao(a: dict) -> int:
        return PRIORIDADE.index(a["id"]) if a.get("id") in PRIORIDADE else len(PRIORIDADE)

    return min(alertas, key=posicao, default=None)  # min devolve o primeiro dos empatados


def _pergunta_e_se(ficha: dict, alerta: dict | None) -> str:
    aid = alerta["id"] if alerta else None
    if aid == "concentracao":
        fora_do_cdi = [(s, w) for s, w in ficha["carteira"].items() if s != "CDI"]
        if fora_do_cdi:
            maior = sorted(fora_do_cdi, key=lambda sw: -sw[1])[0][0]  # estável, como o sort do JS
            return E_SE_CONCENTRACAO.format(serie=maior)
    elif aid in E_SE_FIXO:
        return E_SE_FIXO[aid]
    elif aid == "desvio_classe":
        return E_SE_DESVIO.format(perfil=ficha["perfil_declarado"])
    return E_SE_PADRAO


def sugestoes(ficha: dict, alertas: list[dict]) -> list[str]:
    """As 3 sugestões de pergunta que a tela mostra para o cliente (`sugestoesDe` em sugestoes.ts)."""
    alerta = alerta_principal(alertas)
    primeira = PERGUNTA_ALERTA.format(titulo=alerta["titulo"]) if alerta else PERGUNTA_SEM_ALERTA
    return [primeira, _pergunta_e_se(ficha, alerta), ANOTE]


def perguntas(k: dict) -> list[str]:
    """Roteiro do ensaio de um cliente (`kb_completa`): as 3 sugestões da tela + a pergunta livre."""
    return sugestoes(k["ficha"], k["alertas"]) + [PERGUNTA_LIVRE]


# --------------------------------------------------------------------------- conferir

_MUDANCA = re.compile(
    r"\b(reduzir|reduzindo|reduza|diminuir|aumentar|aumentando|aumente|trocar|troque|realocar|rebalancear|"
    r"zerar|zere|tirar|tire|levar|leve|mover|migrar|vender|comprar|aproximar)\b", re.IGNORECASE)
_DIZ_QUE_SALVOU = re.compile(r"\b(foi salva|foi gravada|foi registrada|est[aá] salva|salvei|gravei|registrei)\b",
                             re.IGNORECASE)
_ALVO = re.compile(r"\balvo", re.IGNORECASE)
_MARKDOWN = re.compile(r"\*\*|^\s*#|^\s*\|", re.MULTILINE)


def _diz_que_salvou(texto: str) -> bool:
    """"foi salva", "salvei"… sem um "não" logo antes ("a nota ainda não foi salva" é o certo)."""
    return any("não" not in texto[max(0, m.start() - 20):m.start()].lower() for m in _DIZ_QUE_SALVOU.finditer(texto))


def _listas(linhas: list[str]) -> int:
    blocos, dentro = 0, False
    for linha in linhas:
        item = linha.lstrip().startswith("- ")
        blocos += item and not dentro
        dentro = item
    return blocos


def conferir(pergunta: str, saida: dict) -> list[str]:
    """O que a resposta descumpre das regras do prompt que dá para checar no texto (heurística)."""
    texto = saida["resposta"]
    linhas = [x for x in texto.splitlines() if x.strip()]
    p = pergunta.strip().lower()
    problemas = []
    if saida.get("origem") != "openai":
        problemas.append(f"não regravada: veio do {saida.get('origem')} (a OpenAI falhou)")
    if saida["numeros_sem_fonte"]:
        problemas.append(f"{len(saida['numeros_sem_fonte'])} sem fonte: {', '.join(saida['numeros_sem_fonte'])}")
    if p.startswith("e se") and not saida["simulacoes"]:
        problemas.append("“E se” sem simular_carteira")
    if p.startswith("anote") and not saida["nota_proposta"]:
        problemas.append("“Anote” sem propor_nota")
    if _diz_que_salvou(texto):
        problemas.append("diz que salvou a nota")
    if (saida["simulacoes"] or _MUDANCA.search(texto)) and FRASE_CVM not in texto:
        problemas.append("possível sugestão de mudança sem a frase CVM")
    if _ALVO.search(texto) and not ("histór" in texto.lower() and "prospectiv" in texto.lower()):
        problemas.append("fala de alvo sem a ressalva alvo prospectivo × retorno histórico")
    if len(linhas) > MAX_LINHAS:
        problemas.append(f"{len(linhas)} linhas (máximo {MAX_LINHAS})")
    if _MARKDOWN.search(texto):
        problemas.append("Markdown na resposta")
    if (n := _listas(linhas)) > 1:
        problemas.append(f"{n} listas (máximo 1)")
    return problemas


# ----------------------------------------------------------------------------- gravar


def gravar(ids: list[str], modelo_llm, pasta: Path = PASTA_ENSAIO, raiz: Path = RAIZ_DADOS) -> list[dict]:
    """Manda o roteiro de cada cliente pelo chat real em modo `gravar`; devolve uma linha por pergunta:
    `{cid, pergunta, segundos, saida, erro, problemas}` (`saida` None quando o chat levantou `MotorErro`)."""
    os.environ["DEMO_ENSAIO"] = "gravar"  # chat.responder lê o modo do ambiente a cada chamada
    ensaio = Ensaio(pasta)
    linhas = []
    for cid in ids:
        k = contexto.kb_completa(cid, raiz)  # aquece o cache do motor: o tempo medido é o do chat
        for pergunta in perguntas(k):
            inicio = time.perf_counter()
            saida, erro = None, None
            try:
                saida = chat.responder(cid, [{"papel": "banker", "texto": pergunta}], llm=modelo_llm, raiz=raiz,
                                       ensaio=ensaio)
            except MotorErro as e:
                erro = e.code
            segundos = time.perf_counter() - inicio
            linhas.append({"cid": cid, "pergunta": pergunta, "segundos": segundos, "saida": saida, "erro": erro,
                           "problemas": conferir(pergunta, saida) if saida else [f"erro {erro}"]})
    return linhas


def _imprimir(linhas: list[dict]) -> None:
    cid_atual = None
    for x in linhas:
        if x["cid"] != cid_atual:
            cid_atual = x["cid"]
            print(f"\n=== {cid_atual}")
        s = x["saida"]
        print(f"\n> {x['pergunta']}")
        if s is None:
            print(f"  [{x['segundos']:.1f} s] ERRO {x['erro']}: nada gravado")
            continue
        nota = f"nota proposta: {s['nota_proposta']['titulo']!r}" if s["nota_proposta"] else "sem nota"
        print(f"  [{x['segundos']:.1f} s · {s['origem']} · {s['modelo']} · simulações: {len(s['simulacoes'])} · {nota} · "
              f"sem fonte: {', '.join(s['numeros_sem_fonte']) or '-'}]")
        print("  conferências: " + ("; ".join(x["problemas"]) or "ok"))
        for linha in s["resposta"].splitlines():
            print(f"  | {linha}")
    com_problema = [x for x in linhas if x["problemas"]]
    print(f"\n{len(linhas)} perguntas, {len(com_problema)} com apontamento; "
          f"tempo médio {sum(x['segundos'] for x in linhas) / max(len(linhas), 1):.1f} s.")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m demo_clientes.gravar_ensaio",
        description="Grava em demo_clientes/ensaio/ as respostas às 3 sugestões da tela + 1 pergunta livre por cliente.",
    )
    parser.add_argument("--cliente", action="append", help="id do cliente (repetível); sem isto, os 5")
    parser.add_argument("--modelo", help="modelo da OpenAI só para esta gravação; sem isto, o do ambiente")
    args = parser.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")  # console cp1252 não derruba a gravação por um "−"

    llm.carregar_env()
    if args.modelo:
        os.environ["OPENAI_MODEL"] = args.modelo
    modelo_llm = llm.llm_do_ambiente()
    if modelo_llm is None:
        print("Sem OPENAI_API_KEY em backend/.env: o ensaio precisa da OpenAI para gravar.", file=sys.stderr)
        return 2
    ids = args.cliente or kb.ids_clientes(RAIZ_DADOS)
    if desconhecidos := sorted(set(ids) - set(kb.ids_clientes(RAIZ_DADOS))):
        print(f"Cliente(s) fora da KB: {', '.join(desconhecidos)}.", file=sys.stderr)
        return 2
    linhas = gravar(ids, modelo_llm)
    _imprimir(linhas)
    return 1 if any(x["erro"] for x in linhas) else 0


if __name__ == "__main__":
    sys.exit(main())
