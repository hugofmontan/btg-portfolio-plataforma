"""KB em notas tipadas (DESIGN §10): frontmatter, índice, busca, memória e a leitura do legado."""

import json

import pytest

from demo_clientes import gerador, kb

NOTA = """---
id: 2026-04-08-ligacao
tipo: decisao
data: 2026-04-08
titulo: "Ligação: pedido para investir em bolsa"
resumo: "Carlos pediu para tirar parte do CDI e aplicar em fundo de índice da bolsa; aplicação feita."
links:
  - {tipo: ficha, alvo: ficha}
  - {tipo: anterior, alvo: 2025-09-15-reuniao-de-suitability}
origem: gerador
---
Carlos ligou depois de um almoço com um amigo.

Ficou combinado rever a posição na próxima reunião.
"""


@pytest.fixture(scope="module")
def raiz_gerada(tmp_path_factory):
    r = tmp_path_factory.mktemp("dados")
    gerador.gerar(raiz=r)
    return r


# ------------------------------------------------------------------------- frontmatter


def test_analisar_nota_le_frontmatter_links_e_texto():
    n = kb.analisar_nota(NOTA)
    assert n["id"] == "2026-04-08-ligacao" and n["tipo"] == "decisao" and n["data"] == "2026-04-08"
    assert n["titulo"] == "Ligação: pedido para investir em bolsa"
    assert n["resumo"].startswith("Carlos pediu") and n["origem"] == "gerador"
    assert n["links"] == [{"tipo": "ficha", "alvo": "ficha"}, {"tipo": "anterior", "alvo": "2025-09-15-reuniao-de-suitability"}]
    assert n["texto"] == "Carlos ligou depois de um almoço com um amigo.\n\nFicou combinado rever a posição na próxima reunião."


def test_serializar_e_analisar_sao_inversos():
    n = kb.analisar_nota(NOTA)
    assert kb.analisar_nota(kb.serializar_nota(n)) == n


def test_analisar_nota_aceita_links_em_bloco_e_sem_links():
    bloco = NOTA.replace("  - {tipo: ficha, alvo: ficha}\n  - {tipo: anterior, alvo: 2025-09-15-reuniao-de-suitability}\n",
                         "  - tipo: ficha\n    alvo: ficha\n")
    assert kb.analisar_nota(bloco)["links"] == [{"tipo": "ficha", "alvo": "ficha"}]
    sem = "\n".join(l for l in NOTA.splitlines() if not l.startswith("links:") and not l.startswith("  - ")) + "\n"
    assert kb.analisar_nota(sem)["links"] == []


@pytest.mark.parametrize("quebrado", ["sem frontmatter\n", "---\ntipo: evento\n---\ntexto\n", NOTA.replace("tipo: decisao", "tipo: fofoca")])
def test_analisar_nota_recusa_frontmatter_invalido(quebrado):
    with pytest.raises(ValueError):
        kb.analisar_nota(quebrado)


# ---------------------------------------------------------------- gravar, índice, busca


def test_gravar_nota_cria_arquivo_e_regenera_indice(raiz):
    n = kb.gravar_nota("teste-p1", {"tipo": "reuniao", "data": "2026-03-10", "titulo": "Reunião anual",
                                    "texto": "Revisamos os objetivos.", "origem": "banker"}, raiz)
    assert n["id"] == "2026-03-10-reuniao-anual" and n["resumo"] == "Revisamos os objetivos."
    assert n["links"] == [{"tipo": "ficha", "alvo": "ficha"}]
    assert (raiz / "teste-p1" / "notas" / "2026-03-10-reuniao-anual.md").is_file()
    indice = json.loads((raiz / "teste-p1" / "indice.json").read_text(encoding="utf-8"))
    assert indice == [{"id": n["id"], "tipo": "reuniao", "data": "2026-03-10", "titulo": "Reunião anual",
                       "resumo": "Revisamos os objetivos."}]
    assert kb.ler_nota("teste-p1", n["id"], raiz) == n and kb.ler_nota("teste-p1", "nao-existe", raiz) is None
    kb.gravar_nota("teste-p1", {"tipo": "evento", "data": "2026-01-05", "titulo": "Nasceu o neto", "texto": "Festa."}, raiz)
    assert [x["id"] for x in kb.indice("teste-p1", raiz)] == ["2026-01-05-nasceu-o-neto", "2026-03-10-reuniao-anual"]


@pytest.mark.parametrize("campo, valor, trecho", [
    ("tipo", "fofoca", "tipo"),
    ("data", "10/03/2026", "data"),
    ("titulo", "", "título"),
    ("resumo", "x" * 141, "140"),
    ("origem", "robo", "origem"),
    ("links", [{"tipo": "ficha"}], "links"),
])
def test_gravar_nota_valida_campos(raiz, campo, valor, trecho):
    nota = {"tipo": "evento", "data": "2026-03-10", "titulo": "T", "texto": "x", campo: valor}
    with pytest.raises(ValueError, match=trecho):
        kb.gravar_nota("teste-p1", nota, raiz)


def test_resumo_basico_corta_na_primeira_frase_ate_140():
    assert kb.resumo_basico("Primeira frase. Segunda frase.") == "Primeira frase."
    longo = kb.resumo_basico("palavra " * 40)
    assert len(longo) <= 140 and longo.endswith("…")


def test_busca_por_palavras_sem_acento_e_caixa(raiz_gerada):
    achados = kb.buscar_notas("carlos-almeida", "BOLSA amigo", raiz_gerada)
    assert achados and achados[0]["id"].endswith("ligacao") and set(achados[0]) == {"id", "tipo", "data", "titulo", "resumo"}
    assert kb.buscar_notas("carlos-almeida", "SUCESSÃO", raiz_gerada)[0]["id"].endswith("evento-de-vida")
    assert kb.buscar_notas("carlos-almeida", "criptomoeda", raiz_gerada) == []


# ----------------------------------------------------------------------------- memória


def test_memoria_vazia_grava_e_le(raiz):
    assert kb.ler_memoria("teste-p1", raiz) == ""
    kb.gravar_memoria("teste-p1", "- Perfil P1.\n- Quer preservar capital.\n", raiz)
    assert kb.ler_memoria("teste-p1", raiz) == "- Perfil P1.\n- Quer preservar capital."
    with pytest.raises(ValueError, match="1,5 KB"):
        kb.gravar_memoria("teste-p1", "x" * (kb.LIMITE_MEMORIA + 1), raiz)


# ------------------------------------------------------------------------------ legado


def test_ler_notas_le_o_legado_do_gerador(raiz_gerada):
    notas = kb.ler_notas("carlos-almeida", raiz_gerada)
    assert [n["tipo"] for n in notas] == ["reuniao", "decisao", "evento"]
    assert all(n["origem"] == "gerador" and len(n["resumo"]) <= 140 and n["links"] for n in notas)
    assert notas[0]["id"] == "2025-09-15-reuniao-de-suitability"
    assert kb.indice("carlos-almeida", raiz_gerada)[0]["titulo"] == "Reunião de suitability"


def test_anotacao_vira_nota_e_mantem_o_historico_legado(raiz_gerada):
    a = kb.gravar_anotacao("carlos-almeida", "Revisar", "Revisar em 3 meses", raiz_gerada, data="2026-11-26")
    assert a["origem"] == "chat" and a["tipo"] == "anotacao" and a["id"] == "2026-11-26-revisar"
    assert (raiz_gerada / "carlos-almeida" / "notas" / "2026-11-26-revisar.md").is_file()
    assert not (raiz_gerada / "carlos-almeida" / "anotacoes.jsonl").exists()
    ids = [n["id"] for n in kb.ler_notas("carlos-almeida", raiz_gerada)]
    assert len(ids) == 4 and ids[-1] == "2026-11-26-revisar"      # legado + nota nova, sem duplicar
    assert [x["id"] for x in kb.indice("carlos-almeida", raiz_gerada)] == ids
    assert [x["titulo"] for x in kb.ler_anotacoes("carlos-almeida", raiz_gerada)] == ["Revisar"]
    assert len(kb.ler_historico("carlos-almeida", raiz_gerada)) == 3


def test_historico_sai_das_notas_quando_a_pasta_legada_nao_existe(raiz):
    kb.gravar_nota("teste-p1", {"tipo": "reuniao", "data": "2026-03-10", "titulo": "Reunião", "texto": "A",
                                "origem": "gerador"}, raiz)
    kb.gravar_nota("teste-p1", {"tipo": "anotacao", "data": "2026-03-11", "titulo": "Nota", "texto": "B",
                                "origem": "chat"}, raiz)
    h = kb.ler_historico("teste-p1", raiz)
    assert h == [{"arquivo": "2026-03-10-reuniao.md", "data": "2026-03-10", "titulo": "Reunião", "texto": "A"}]
    assert [a["titulo"] for a in kb.ler_anotacoes("teste-p1", raiz)] == ["Nota"]
