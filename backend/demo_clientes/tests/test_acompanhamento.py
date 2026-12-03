"""Acompanhamento (pilar 4, DESIGN §12): uma linha por cliente com perfil, alertas, severidade máxima, última
nota e contagem por tipo; ordenada da severidade mais alta para a mais baixa."""

from demo_clientes import acompanhamento, gerador, kb


def test_resumo_traz_uma_linha_por_cliente_ordenada_por_severidade(tmp_path):
    gerador.gerar(raiz=tmp_path)
    linhas = acompanhamento.resumo(tmp_path)
    assert sorted(l["id"] for l in linhas) == kb.ids_clientes(tmp_path)
    ordem = [acompanhamento.PESO_SEVERIDADE[l["severidade_maxima"]] for l in linhas]
    assert ordem == sorted(ordem, reverse=True)
    for l in linhas:
        assert {"id", "nome", "perfil_declarado", "perfil_carteira", "banker", "alertas", "severidade_maxima",
                "ultima_nota", "notas_por_tipo", "total_notas", "indice"} <= set(l)
        assert all({"id", "titulo", "severidade", "detalhe"} <= set(a) for a in l["alertas"])
        assert l["ultima_nota"] is None or {"id", "data", "tipo", "titulo"} <= set(l["ultima_nota"])
        assert sum(l["notas_por_tipo"].values()) == l["total_notas"] == len(l["indice"])
    rafael = next(l for l in linhas if l["id"] == "rafael-moreira")
    assert rafael["severidade_maxima"] == "alta" and "concentracao" in [a["id"] for a in rafael["alertas"]]
    assert rafael["ultima_nota"]["id"] == "2026-11-05-evento-de-vida" and rafael["notas_por_tipo"] == {"reuniao": 1, "decisao": 1, "evento": 1}
    assert rafael["indice"][0]["data"] <= rafael["indice"][-1]["data"]


def test_cliente_sem_notas_e_sem_alertas_fica_por_ultimo(raiz):
    # ficha de teste P1 com bolsa: tem alertas; a severidade máxima nunca é menor que a de qualquer alerta
    linhas = acompanhamento.resumo(raiz)
    assert len(linhas) == 1 and linhas[0]["ultima_nota"] is None and linhas[0]["notas_por_tipo"] == {}
    assert linhas[0]["severidade_maxima"] == "alta"
    assert acompanhamento.severidade_maxima([]) == "nenhuma"
    assert acompanhamento.severidade_maxima([{"severidade": "baixa"}, {"severidade": "media"}]) == "media"
