import pytest
from demo_clientes import kb

def test_ids_e_ficha(raiz):
    assert kb.ids_clientes(raiz) == ["teste-p1"]
    assert kb.ler_ficha("teste-p1", raiz)["perfil_declarado"] == "P1"

def test_cliente_desconhecido(raiz):
    with pytest.raises(kb.ClienteDesconhecido) as e:
        kb.ler_ficha("nao-existe", raiz)
    assert e.value.code == "cliente_desconhecido"

def test_historico_ordenado(raiz):
    kb.gravar_historico("teste-p1", [
        {"data": "2026-10-01", "slug": "ligacao", "titulo": "Ligação", "texto": "B"},
        {"data": "2026-03-10", "slug": "reuniao", "titulo": "Reunião anual", "texto": "A"},
    ], raiz)
    h = kb.ler_historico("teste-p1", raiz)
    assert [x["titulo"] for x in h] == ["Reunião anual", "Ligação"] and h[0]["data"] == "2026-03-10"

def test_anotacao_append(raiz):
    kb.gravar_anotacao("teste-p1", "Revisar", "Revisar em 3 meses", raiz, data="2026-11-19")
    kb.gravar_anotacao("teste-p1", "Sucessão", "Agendar com o especialista", raiz, data="2026-11-19")
    a = kb.ler_anotacoes("teste-p1", raiz)
    assert [x["titulo"] for x in a] == ["Revisar", "Sucessão"] and a[0]["origem"] == "chat"
    with pytest.raises(ValueError):
        kb.gravar_anotacao("teste-p1", "", "x", raiz)
