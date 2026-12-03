"""Documentação confere com o código: ADRs completas, números citados e README com as interfaces."""

import re
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
ADR = RAIZ / "docs" / "adr"

SECOES = (
    "## Contexto e problema",
    "## Critérios de decisão",
    "## Opções consideradas",
    "## Decisão",
    "## Consequências",
    "### Impacto numérico",
    "### Quando revisar",
    "## Confirmação",
    "## Prós e contras das opções",
    "## Mais informações",
)

ADRS = {
    "0001": ("0,6199", "0,6153", "0,6020", "0,6010", "0,6410", "0,6141", "83,4%", "2.922", "9,67%", "IRF-M", "FIA"),
    "0002": ("0,6171", "0,6199", "0,6511", "0,6601", "0,6647", "0,4225", "1,481%"),
    "0003": ("0,5826", "0,5929", "0,6199", "0,6289", "0,6647", "800 MB", "200.000", "20.000"),
    "0004": ("0,6199", "0,6037", "0,6647", "0,4225", "0,4603", "0,35 p.p.", "22", "26", "83,4%"),
    "0005": ("ECharts", "FastAPI", "8,8 ms", "143 ms", "279 ms", "221 ms", "1.144 ms", "85,75"),
    "0006": ("#05132A", "Inter", "#C0392B", "20,77 px", "0,00 px", "1,7:1", "15,5:1", "72,3"),
    "0007": ("0,3173", "0,5130", "0,5202", "42,75", "10,66%", "26,64%", "5,32%", "29,7%"),
    "0008": ("0,6647", "0,4603", "0,88", "1,15", "5,67%", "0,5605", "3,61%", "otimizar"),
    "0009": ("1,40%", "2,94%", "4,33%", "6,07%", "7,58%", "9,47%", "CDI + 3,5", "p. 18"),
    "0010": ("89,67%", "6,54%", "2,75%", "1,04%", "10,86%", "0,91%", "1,296", "9,68%", "4,39", "14,86%", "12,79%", "12,68%", "0,426", "0,5474"),
}


def _adr(numero: str) -> str:
    arquivos = sorted(ADR.glob(f"{numero}-*.md"))
    assert len(arquivos) == 1, f"ADR {numero} precisa existir uma vez em docs/adr/"
    return arquivos[0].read_text(encoding="utf-8")


@pytest.mark.parametrize("numero", list(ADRS))
def test_adr_tem_as_secoes_do_modelo_e_esta_aceita(numero):
    texto = _adr(numero)
    for secao in SECOES:
        assert secao in texto, f"ADR {numero} sem a seção {secao!r}"
    # a 0002 é "aceito como exploração de referência"; a 0010 (CAL) foi superada em 03/12/2026
    assert "- Status: aceito" in texto or "- Status: superada" in texto
    assert "- Decisores: Hugo Montan" in texto
    assert re.search(r"^- Dados: .+", texto, flags=re.M)


@pytest.mark.parametrize("numero", list(ADRS))
def test_adr_cita_os_numeros_do_codigo(numero):
    texto = _adr(numero)
    for valor in ADRS[numero]:
        assert valor in texto, f"ADR {numero} não cita {valor!r}"


def test_template_e_oito_adrs():
    assert (ADR / "0000-template.md").is_file()
    assert len([p for p in ADR.glob("*.md") if not p.name.startswith("0000")]) == 10


def test_readme_cita_endpoints_e_funcoes():
    texto = (RAIZ / "README.md").read_text(encoding="utf-8")
    for endpoint in ("/series", "/performance", "/janela", "/monte-carlo", "/perfis"):
        assert endpoint in texto
    # a CAL saiu do projeto em 03/12/2026 (ADR 0010): o README não ensina mais a instalar o pacote `cal`
    assert "| `GET /cal`" not in texto and "pip install -e \"../../../../Sprint 04" not in texto
    for funcao in (
        "carregar_precos", "janela_completa", "retornos_periodo", "preparar_mercado",
        "estressar_carteira", "resumo_estresse", "fronteira_markowitz", "simular_carteiras", "borda_eficiente",
        "melhor_sorteada", "desempenho",
    ):
        assert funcao in texto
    assert "uvicorn" in texto and "npm run dev" in texto and "pytest" in texto
    assert "/janela" in texto


def test_leitura_analitica_explica_a_diferenca_para_a_otima():
    texto = (RAIZ / "docs" / "leitura_nuvem.md").read_text(encoding="utf-8")
    assert "0,6199" in texto and "0,6647" in texto
    assert "não é a carteira" in texto or "não** é a carteira" in texto
    assert "figures/nuvem.png" in texto
    assert "IHFA" in texto
    assert "0,3173" in texto and "carteira informada" in texto  # leitura do estresse (ADR 0007)
    assert "0,88" in texto and "0,4603" in texto and "Markowitz" in texto
    assert "P1" in texto and "não aparecem no gráfico" in texto  # perfis só na API (ADR 0009)  # distância até a fronteira (ADR 0008)


FRONTEND = RAIZ / "frontend" / "src"
COR_LITERAL = re.compile(r"#(?:[0-9A-Fa-f]{6}|[0-9A-Fa-f]{3})\b")


def _sem_comentarios(texto: str) -> str:
    """Tira comentários `/* */` e `//` (só o caso simples: `//` fora de string com `://`)."""
    texto = re.sub(r"/\*.*?\*/", "", texto, flags=re.S)
    return re.sub(r"(?<![:\"'`])//[^\n]*", "", texto)


def test_nenhuma_cor_literal_nos_componentes():
    """ADR 0006: toda cor vem de tokens.css ou de tema.ts; nenhum componente ou página traz hex literal."""
    arquivos = [
        *sorted((FRONTEND / "components").glob("**/*.tsx")),
        *sorted((FRONTEND / "pages").glob("**/*.tsx")),
        *[p for p in (FRONTEND / "App.tsx", FRONTEND / "styles" / "app.css") if p.is_file()],
    ]
    assert len(arquivos) >= 5, "a varredura precisa achar os componentes e as páginas do frontend"
    encontradas = []
    for arquivo in arquivos:
        for i, linha in enumerate(_sem_comentarios(arquivo.read_text(encoding="utf-8")).splitlines(), 1):
            for cor in COR_LITERAL.findall(linha):
                encontradas.append(f"{arquivo.relative_to(RAIZ)}:{i}: {cor}")
    assert not encontradas, "cor literal fora de tokens.css/tema.ts:\n" + "\n".join(encontradas)


def test_spec_tem_versao_confirmada():
    texto = (RAIZ / "SPEC.md").read_text(encoding="utf-8")
    assert "| 1.7 |" in texto
    assert "0,6199" in texto and "0,6647" in texto and "2.922" in texto
    assert "0,4603" in texto and "peso_minimo" in texto and "4.13 Classes" in texto and "FIA" in texto
    assert "0,3173" in texto and "estressar_carteira" in texto and "amplitude" in texto
    assert "janela_completa" in texto and "ativo_nao_simulavel" in texto
    # CAL na plataforma (ADR 0010): seção datada, rotas e a regra da fonte única
    assert "4.14 CAL na plataforma (26/11/2026)" in texto and "Fonte única" in texto
    assert "GET /cal/perfil/{id}" in texto and "POST /cal/desvio" in texto and "89,67%" in texto
    for antigo in ("2.916 retornos, de 02/02/2015 a 30/10/2026", "0,6056 |", "| 0,6609"):
        assert antigo not in texto, f"SPEC ainda cita o número antigo {antigo!r}"
