"""Números da ADR 0006: contraste WCAG, distância de cor (ΔE76) e origem de cada token.

Tudo calculado a partir dos valores de `frontend/src/styles/tokens.css` e `frontend/src/tema.ts`
(copiados aqui como constantes, com o caminho de origem ao lado), com as fórmulas da W3C:

- luminância relativa e razão de contraste: WCAG 2.1, "relative luminance" e "contrast ratio"
  (sRGB linearizado, L = 0,2126 R + 0,7152 G + 0,0722 B; razão = (L1 + 0,05) / (L2 + 0,05));
- ΔE76: distância euclidiana em CIELAB (D65, observador 2°), sRGB → XYZ → L*a*b*.

Confere também quais tokens coincidem com o tema da apresentação da Sprint 2 do grupo
(`ppt/theme/theme1.xml` dentro do .pptx), que é a única origem versionada no repositório:
as cores "do site público do BTG" foram lidas em 18/11/2026 e não têm snapshot aqui.

Uso (na pasta `backend`, com o venv):
    PYTHONIOENCODING=utf-8 .venv/Scripts/python ../docs/evidence/contraste_adr0006.py
"""

from __future__ import annotations

import re
import sys
import zipfile
from pathlib import Path

AQUI = Path(__file__).resolve()
ARTEFATO = AQUI.parents[2]
# `Sprint 02/Apresentação/Apresentação S2 PPT.pptx` (glob: o nome da pasta tem acento e a
# normalização Unicode do sistema de arquivos pode não bater com a deste texto)
PPTX_S2 = next(iter(sorted((ARTEFATO.parents[2] / "Sprint 02").glob("Apresenta*/*S2*.pptx"))), ARTEFATO.parents[2] / "Sprint 02" / "Apresentação S2 PPT.pptx")

# ----------------------------------------------------------------- tokens (tokens.css)
TOKENS = {
    "--btg-base": "#05132A",
    "--btg-900": "#001E61",
    "--btg-800": "#0B2859",
    "--btg-700": "#10408D",
    "--btg-600": "#195AB4",
    "--btg-500": "#2B74DF",
    "--btg-400": "#549CFF",
    "--btg-300": "#6BAAFF",
    "--btg-200": "#A9C7E8",
    "--neutro-100": "#E6E7EA",
    "--neutro-300": "#B4B8BF",
    "--neutro-700": "#233446",
    "--neutro-800": "#323335",
    "--alerta": "#C0392B",
    "--fundo": "#F4F7FA",
    "--superficie": "#FFFFFF",
    "--texto": "#05132A",
    "--texto-suave": "#4A5A6E",
    "--selecionado-fundo": "#EEF3F9",
    "--aviso-fundo": "#FFF6E5",
    "--aviso-borda": "#E6D0A0",
    "--aviso-texto": "#6B4E12",
    "--alerta-fundo": "#FBEEED",
}
# tema.ts
ESCALA_SHARPE = ["#A9C7E8", "#6BAAFF", "#2B74DF", "#10408D", "#001E61"]
PALETA_SERIES_PROPRIAS = {"CDI": "#8C939D", "IHFA": "#1F7A7A", "IBOV": "#B7862B", "S&P BRL": "#56677F"}
# figura.py (borda e linha do CDI na figura da evidência)
FIGURA_NEUTRO = "#8C9BAB"

# Cores do site público do BTG (btgpactual.com), lidas no CSS em 18/11/2026. Sem snapshot
# versionado: esta lista é o registro da leitura, não uma medição reproduzível.
LIDAS_NO_SITE_2026_11_18 = {"#05132A", "#001E61", "#10408D", "#195AB4", "#2B74DF", "#6BAAFF", "#E6E7EA", "#B4B8BF"}

# Opções de header da ADR
HEADERS = {
    "#001E61 (decisão, --btg-900)": "#001E61",
    "#05132A (primeira versão, --btg-base)": "#05132A",
    "#1B4F8A (accent1 da apresentação S2)": "#1B4F8A",
}


# ----------------------------------------------------------------- fórmulas da W3C
def rgb(hexa: str) -> tuple[float, float, float]:
    h = hexa.lstrip("#")
    return tuple(int(h[i : i + 2], 16) / 255 for i in (0, 2, 4))  # type: ignore[return-value]


def _lin(c: float) -> float:
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def luminancia(hexa: str) -> float:
    r, g, b = (_lin(c) for c in rgb(hexa))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contraste(a: str, b: str) -> float:
    la, lb = sorted((luminancia(a), luminancia(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def compor(frente: str, alpha: float, fundo: str) -> str:
    """Cor resultante de `frente` com opacidade `alpha` sobre `fundo` (como o navegador compõe)."""
    f, b = rgb(frente), rgb(fundo)
    return "#" + "".join(f"{round((alpha * fc + (1 - alpha) * bc) * 255):02X}" for fc, bc in zip(f, b))


def lab(hexa: str) -> tuple[float, float, float]:
    r, g, b = (_lin(c) for c in rgb(hexa))
    x = (0.4124564 * r + 0.3575761 * g + 0.1804375 * b) / 0.95047
    y = (0.2126729 * r + 0.7151522 * g + 0.0721750 * b) / 1.00000
    z = (0.0193339 * r + 0.1191920 * g + 0.9503041 * b) / 1.08883

    def f(t: float) -> float:
        return t ** (1 / 3) if t > 216 / 24389 else (841 / 108) * t + 4 / 29

    fx, fy, fz = f(x), f(y), f(z)
    return 116 * fy - 16, 500 * (fx - fy), 200 * (fy - fz)


def delta_e76(a: str, b: str) -> float:
    la, lb = lab(a), lab(b)
    return sum((p - q) ** 2 for p, q in zip(la, lb)) ** 0.5


def n(x: float, casas: int = 1) -> str:
    return f"{x:.{casas}f}".replace(".", ",")


def razao(x: float) -> str:
    return f"{n(x)}:1"


def nivel_texto(c: float) -> str:
    return "AAA" if c >= 7 else "AA" if c >= 4.5 else "AA grande" if c >= 3 else "reprova"


def nivel_grafico(c: float) -> str:
    return "passa (≥ 3:1)" if c >= 3 else "reprova (< 3:1)"


# ----------------------------------------------------------------- tema da apresentação S2
def cores_do_tema_s2() -> dict[str, str]:
    if not PPTX_S2.is_file():
        return {}
    texto = zipfile.ZipFile(PPTX_S2).read("ppt/theme/theme1.xml").decode("utf-8")
    return {
        m.group(1): "#" + m.group(2).upper()
        for m in re.finditer(r"<a:(dk1|lt1|dk2|lt2|accent\d|hlink|folHlink)>.*?val=\"([0-9A-Fa-f]{6})\"", texto, re.S)
    }


def main() -> None:
    T = TOKENS
    print("## Contraste de texto (WCAG 2.1): pares usados na tela\n")
    print("| Onde | Frente | Fundo | Razão | Nível |")
    print("|---|---|---|---:|---|")
    aba_inativa = compor("#FFFFFF", 0.72, T["--btg-900"])
    pares = [
        ("texto principal sobre o fundo da página", T["--texto"], T["--fundo"]),
        ("texto principal sobre cartões", T["--texto"], T["--superficie"]),
        ("texto suave (rodapé do gráfico, eixos) sobre o fundo", T["--texto-suave"], T["--fundo"]),
        ("texto suave sobre cartões", T["--texto-suave"], T["--superficie"]),
        ("logo e aba ativa (branco) sobre o header", T["--superficie"], T["--btg-900"]),
        (f"abas inativas (branco a 72% = {aba_inativa}) sobre o header", aba_inativa, T["--btg-900"]),
        ("\"Portfolio\" (--btg-300) sobre o header", T["--btg-300"], T["--btg-900"]),
        ("branco sobre o botão Gerar fronteira e o período pressionado na performance (--btg-700)", T["--superficie"], T["--btg-700"]),
        ("amplitude pressionada: --btg-700 sobre --selecionado-fundo", T["--btg-700"], T["--selecionado-fundo"]),
        ("alerta (fronteira, FIA) sobre cartões", T["--alerta"], T["--superficie"]),
        ("aviso de amplitude alta (texto sobre fundo do aviso)", T["--aviso-texto"], T["--aviso-fundo"]),
    ]
    for onde, f, b in pares:
        c = contraste(f, b)
        print(f"| {onde} | `{f}` | `{b}` | {razao(c)} | {nivel_texto(c)} |")

    print("\n## Header: branco sobre as três cores consideradas\n")
    print("| Opção | Razão | Nível |")
    print("|---|---:|---|")
    for nome, cor in HEADERS.items():
        c = contraste("#FFFFFF", cor)
        print(f"| {nome} | {razao(c)} | {nivel_texto(c)} |")

    print("\n## Escala sequencial do Sharpe (tema.ts: ESCALA_SHARPE), sobre o branco do gráfico\n")
    print("| Degrau | L* (CIELAB) | Contraste sobre `#FFFFFF` | WCAG 1.4.11 (gráfico, 3:1) | ΔE76 para o degrau anterior |")
    print("|---|---:|---:|---|---:|")
    anterior = None
    for cor in ESCALA_SHARPE:
        L = lab(cor)[0]
        c = contraste(cor, "#FFFFFF")
        de = "—" if anterior is None else n(delta_e76(anterior, cor))
        print(f"| `{cor}` | {n(L)} | {razao(c)} | {nivel_grafico(c)} | {de} |")
        anterior = cor
    print(f"\nΔE76 entre os extremos da sequencial (`{ESCALA_SHARPE[0]}` → `{ESCALA_SHARPE[-1]}`): {n(delta_e76(ESCALA_SHARPE[0], ESCALA_SHARPE[-1]))}")
    print(f"Contraste `{ESCALA_SHARPE[0]}` sobre o fundo da página `{T['--fundo']}`: {razao(contraste(ESCALA_SHARPE[0], T['--fundo']))}")

    print("\n## Alternativa divergente (alerta → claro → marinho), para comparação\n")
    div = [T["--alerta"], T["--fundo"], T["--btg-base"]]
    print(f"- ΔE76 `{div[0]}` → `{div[1]}`: {n(delta_e76(div[0], div[1]))}; `{div[1]}` → `{div[2]}`: {n(delta_e76(div[1], div[2]))}; extremos `{div[0]}` → `{div[2]}`: {n(delta_e76(div[0], div[2]))}")
    print(f"- Contraste do degrau claro `{div[1]}` sobre `#FFFFFF`: {razao(contraste(div[1], '#FFFFFF'))} ({nivel_grafico(contraste(div[1], '#FFFFFF'))})")
    print(f"- Contraste `{div[0]}` sobre `#FFFFFF`: {razao(contraste(div[0], '#FFFFFF'))}; `{div[2]}` sobre `#FFFFFF`: {razao(contraste(div[2], '#FFFFFF'))}")

    print("\n## Escala de azuis dos tokens, ordenada pela luminosidade L*\n")
    azuis = [k for k in T if k.startswith("--btg-")]
    print("| Token | Cor | L* |")
    print("|---|---|---:|")
    Ls = []
    for k in azuis:
        L = lab(T[k])[0]
        Ls.append(L)
        print(f"| `{k}` | `{T[k]}` | {n(L)} |")
    print(f"\nL* cresce de --btg-900 a --btg-200 sem inversão: {all(a < b for a, b in zip(Ls[1:], Ls[2:]))}; --btg-base é a mais escura: {Ls[0] < min(Ls[1:])}")

    print("\n## Origem de cada cor\n")
    tema = cores_do_tema_s2()
    if tema:
        print(f"Tema da apresentação S2 (`{PPTX_S2.name}`, `ppt/theme/theme1.xml`): " + ", ".join(f"{k} `{v}`" for k, v in tema.items()))
        inverso: dict[str, str] = {}
        for k, v in tema.items():
            inverso.setdefault(v, k)
    else:
        print(f"(apresentação S2 não encontrada em `{PPTX_S2}`; a conferência do tema fica sem rodar)")
        inverso = {}
    print("\n| Cor | Onde | Origem |")
    print("|---|---|---|")
    todas = [(v, k) for k, v in T.items()] + [(c, f"ESCALA_SHARPE[{i}]") for i, c in enumerate(ESCALA_SHARPE)]
    todas += [(c, f"PALETA_SERIES[{s!r}]") for s, c in PALETA_SERIES_PROPRIAS.items()] + [(FIGURA_NEUTRO, "figura.py")]
    vistas: set[str] = set()
    for cor, onde in todas:
        if cor in vistas:
            continue
        vistas.add(cor)
        if cor in LIDAS_NO_SITE_2026_11_18:
            origem = "CSS público do site do BTG, lido em 18/11/2026 (sem snapshot versionado)"
        elif cor in inverso:
            origem = f"tema da apresentação S2 do grupo (`{inverso[cor]}`)"
        elif cor == "#FFFFFF":
            origem = "branco"
        else:
            origem = "própria do grupo (sem origem no site nem no tema S2)"
        usos = ", ".join(o for c, o in todas if c == cor)
        print(f"| `{cor}` | {usos} | {origem} |")


if __name__ == "__main__":
    if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
        sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
    main()
