"""Migração única do legado (historico/*.md + anotacoes.jsonl) para notas + indice.json + memoria.md."""

import json

import pytest

from demo_clientes import gerador, kb, memoria, migrar_kb
from demo_clientes.tests.conftest import LLMFalsa


@pytest.fixture
def raiz(tmp_path):
    """KB no formato legado (antes de 26/11): o gerador grava notas, então o legado é montado à mão a partir
    dos mesmos registros (`historico/*.md`, sem notas, índice nem memória) mais um `anotacoes.jsonl`."""
    import shutil
    gerador.gerar(raiz=tmp_path)
    for cid in kb.ids_clientes(tmp_path):
        pasta = tmp_path / cid
        shutil.rmtree(pasta / "notas")
        (pasta / "indice.json").unlink()
        (pasta / "memoria.md").unlink()
        kb.gravar_historico(cid, gerador.registros_template(kb.ler_ficha(cid, tmp_path)), tmp_path)
    (tmp_path / "carlos-almeida" / "anotacoes.jsonl").write_text(
        json.dumps({"data": "2026-11-19", "titulo": "Revisão", "texto": "Revisar em 3 meses.", "origem": "chat"}) + "\n",
        encoding="utf-8")
    return tmp_path


def test_migra_historico_e_anotacoes_para_notas_indice_e_memoria(raiz):
    r = migrar_kb.migrar_cliente("carlos-almeida", raiz)
    pasta = raiz / "carlos-almeida"
    assert r["notas"] == 4 and not (pasta / "historico").exists() and not (pasta / "anotacoes.jsonl").exists()
    arquivos = sorted(p.name for p in (pasta / "notas").glob("*.md"))
    assert arquivos == ["2025-09-15-reuniao-de-suitability.md", "2026-04-08-ligacao.md", "2026-10-02-evento-de-vida.md",
                        "2026-11-19-revisao.md"]
    notas = kb.ler_notas("carlos-almeida", raiz)
    assert [n["tipo"] for n in notas] == ["reuniao", "decisao", "evento", "anotacao"]
    assert [n["origem"] for n in notas] == ["gerador"] * 3 + ["chat"]
    assert notas[1]["links"] == [{"tipo": "ficha", "alvo": "ficha"}, {"tipo": "anterior", "alvo": notas[0]["id"]}]
    indice = json.loads((pasta / "indice.json").read_text(encoding="utf-8"))
    assert [x["id"] for x in indice] == [n["id"] for n in notas] and all(len(x["resumo"]) <= 140 for x in indice)
    mem = (pasta / "memoria.md").read_text(encoding="utf-8")
    assert len(mem.encode("utf-8")) <= kb.LIMITE_MEMORIA and "Carlos Almeida" in mem and "P1" in mem and "%" not in mem
    # o histórico legado continua legível (pelas notas) para o gerador e seus testes
    assert len(kb.ler_historico("carlos-almeida", raiz)) == 3


def test_migracao_e_idempotente_e_pode_manter_o_legado(raiz):
    migrar_kb.migrar_cliente("marina-teles", raiz, manter_legado=True)
    assert (raiz / "marina-teles" / "historico").is_dir()
    a = kb.ler_notas("marina-teles", raiz)
    migrar_kb.migrar_cliente("marina-teles", raiz)
    assert kb.ler_notas("marina-teles", raiz) == a and not (raiz / "marina-teles" / "historico").exists()


def test_migrar_todos_devolve_uma_linha_por_cliente(raiz):
    linhas = migrar_kb.migrar(raiz=raiz)
    assert [x["id"] for x in linhas] == kb.ids_clientes(raiz) and all(x["notas"] >= 3 for x in linhas)


def test_resumo_e_memoria_pela_llm_auxiliar_com_validacao(raiz):
    bom = "Carlos pediu bolsa; aplicação feita."
    # 3 registros do histórico + 1 anotação do jsonl (um resumo cada) + a memória, nesta ordem
    llm = LLMFalsa(roteiro_aux=[bom, "Tem 20% em bolsa.", "x" * 200, "Revisar em 3 meses.",
                                "- Memória escrita pela LLM.\n- Sem percentuais."])
    migrar_kb.migrar_cliente("carlos-almeida", raiz, llm=llm, manter_legado=True)
    notas = kb.ler_notas("carlos-almeida", raiz)
    assert notas[0]["resumo"] == bom                                   # a LLM resumiu
    assert "%" not in notas[1]["resumo"] and notas[1]["resumo"] == kb.resumo_basico(notas[1]["texto"])  # % → básico
    assert len(notas[2]["resumo"]) <= 140 and notas[2]["resumo"] == kb.resumo_basico(notas[2]["texto"])  # longo → básico
    assert notas[3]["resumo"] == "Revisar em 3 meses."
    assert kb.ler_memoria("carlos-almeida", raiz) == "- Memória escrita pela LLM.\n- Sem percentuais."
    assert len(llm.auxiliares) == 5 and all("Carlos" in t for _, t in llm.auxiliares)   # o nome vai em todo pedido


def test_memoria_basica_sem_llm_lista_fatos_da_ficha_e_resumos():
    ficha = kb.ler_ficha  # só para o linter: a função vem de gerador.montar_ficha
    f = gerador.montar_ficha(gerador.SEMENTES[0])
    notas = [{"id": "2026-04-08-ligacao", "tipo": "decisao", "data": "2026-04-08", "titulo": "Ligação", "resumo": "Pediu bolsa."}]
    m = memoria.memoria_basica(f, notas)
    assert m.startswith("- ") and "Carlos Almeida" in m and "P1" in m and "Pediu bolsa." in m
    assert "%" not in m and len(m.encode("utf-8")) <= kb.LIMITE_MEMORIA and f["problema_plantado"] not in m
    assert ficha is not None


def test_main_migra_a_raiz_informada(raiz, capsys):
    assert migrar_kb.main(["--raiz", str(raiz), "--sem-llm"]) == 0
    saida = capsys.readouterr().out
    assert "carlos-almeida" in saida and all((raiz / c / "indice.json").is_file() for c in kb.ids_clientes(raiz))
