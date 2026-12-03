"""Conferência dos números da resposta do assistente (DESIGN §5.5).

Todo percentual (`12,5%`) e toda diferença em pontos percentuais (`-0,8 p.p.`, `0.44pp`) que a LLM
escreve precisa existir nas fontes: o JSON do cliente, as simulações do motor e os parâmetros
conhecidos. A tolerância segue as casas citadas: `12%` aceita de 11,5 a 12,5; `11,7%` aceita de
11,65 a 11,75.

Limites (declarados no README da demo): o valor pode vir de qualquer campo de qualquer fonte, então
um número inventado que coincide com algum outro valor do contexto passa como conferido; Sharpe,
valores em R$ e números sem `%`/`p.p.` não são conferidos.
"""

from __future__ import annotations

import math
import numbers
import re

# Sinal opcional (hífen ou o "−" tipográfico), número com vírgula ou ponto decimal e a unidade.
# O lookbehind evita pegar dígitos colados em letras ou no meio de outro número ("IMA-B5", "1.234,5").
_NUMERO_COM_UNIDADE = re.compile(
    r"(?<![\w.,])(?P<sinal>[-+−]?)(?P<numero>\d+(?:[.,]\d+)?)\s*"
    r"(?P<unidade>%|p\.\s?p\.?|pp(?!\w)|pontos?\s+percentua(?:l|is))",
    re.IGNORECASE,
)
INT_MAXIMO = 1000  # inteiro acima disso é patrimônio, valor em R$ ou número de sorteios, não percentual


def numeros_citados(texto: str) -> list[tuple[str, float, int]]:
    """`(trecho, valor em pontos percentuais, casas decimais)` de cada percentual ou p.p. do texto.

    "queda de -0,8 p.p." → `("-0,8 p.p.", -0.8, 1)`; "7%" → `("7%", 7.0, 0)`.
    """
    saida = []
    for m in _NUMERO_COM_UNIDADE.finditer(texto):
        numero = m["numero"].replace(",", ".")
        valor = float(numero)
        if m["sinal"] in ("-", "−"):
            valor = -valor
        casas = len(numero.split(".")[1]) if "." in numero else 0
        saida.append((m.group(0), valor, casas))
    return saida


def valores_de_fonte(*fontes) -> list[float]:
    """Todo número das fontes (dicts e listas percorridos inteiros) como `x*100` (decimal → %) e `x`.

    Ignora bool, None, texto, NaN/infinito e inteiros acima de 1000 (patrimônio, R$, n de sorteios).
    """
    saida: list[float] = []

    def visitar(v) -> None:
        if isinstance(v, dict):
            for x in v.values():
                visitar(x)
        elif isinstance(v, (list, tuple)):
            for x in v:
                visitar(x)
        elif isinstance(v, numbers.Real) and not isinstance(v, bool):
            if isinstance(v, numbers.Integral) and abs(v) > INT_MAXIMO:
                return
            x = float(v)
            if math.isfinite(x):
                saida.extend((x * 100, x))

    for fonte in fontes:
        visitar(fonte)
    return saida


def numeros_sem_fonte(texto: str, *fontes) -> list[str]:
    """Trechos do texto cujo valor não bate com nenhum número das fontes, na ordem em que aparecem.

    Bate quando a diferença é no máximo meia unidade da última casa citada (+1e-9 do float). A
    comparação é em valor absoluto: "queda de 0,8 p.p." confere com uma diferença de `-0.008`.
    """
    candidatos = [abs(c) for c in valores_de_fonte(*fontes)]
    sem_fonte = []
    for trecho, valor, casas in numeros_citados(texto):
        tolerancia = 0.5 * 10 ** -casas + 1e-9
        if not any(abs(abs(valor) - c) <= tolerancia for c in candidatos):
            sem_fonte.append(trecho)
    return sem_fonte
