"""Suitability em dois eixos (DESIGN §4.1, 26/11/2026): capacidade objetiva × tolerância subjetiva,
perfil = o menor dos dois, inconsistências, extração assistida pela LLM e confirmação pelo banker."""

import json

import pytest

from demo_clientes import kb, suitability
from demo_clientes.suitability import (
    CAPACIDADE, TOLERANCIA, avaliar, inconsistencias, nivel_por_media, pontos_fatia, pontos_horizonte,
    pontos_idade, pontos_liquidez, pontuar_capacidade, pontuar_tolerancia, respostas_da_ficha,
)
from demo_clientes.tests.conftest import FICHA_P1, LLMFalsa

# Respostas completas (id do item → pontos) de um cliente moderado.
BASE = {"horizonte": 4, "liquidez": 4, "fatia": 2, "dependencia_renda": 5, "idade": 4,
        "queda_10": 4, "queda_20": 2, "experiencia": 3, "pares": 3}


# ----------------------------------------------------------------------------- itens


def test_itens_dos_dois_eixos_e_escala_de_1_a_5():
    assert [i["id"] for i in CAPACIDADE] == ["horizonte", "liquidez", "fatia", "dependencia_renda", "idade"]
    assert [i["id"] for i in TOLERANCIA] == ["queda_10", "queda_20", "experiencia", "pares"]
    for item in CAPACIDADE + TOLERANCIA:
        pontos = [o["pontos"] for o in item["opcoes"]]
        assert pontos == sorted(pontos) and set(pontos) <= {1, 2, 3, 4, 5} and len(pontos) >= 4, item["id"]
        assert item["pergunta"] and item["nome"] and not any(c.isdigit() for c in item["nome"]), item["id"]
    assert [o["pontos"] for o in suitability.item("queda_10")["opcoes"]] == [1, 2, 4, 5]   # vende / reduz / mantém / aporta


@pytest.mark.parametrize("anos,pontos", [(1, 1), (2, 2), (4, 2), (5, 3), (9, 3), (10, 4), (14, 4), (15, 5), (30, 5)])
def test_pontos_horizonte(anos, pontos):
    assert pontos_horizonte(anos) == pontos


@pytest.mark.parametrize("prazo,valor,investido,pontos", [
    (6, 3_000_000, 5_000_000, 1),     # 60% em até 12 meses
    (6, 1_500_000, 4_000_000, 2),     # 37,5% em até 12 meses (Rafael)
    (10, 1_200_000, 10_000_000, 3),   # 12% em até 12 meses (Marina)
    (12, 400_000, 5_000_000, 4),      # 8% em até 12 meses
    (18, 800_000, 6_000_000, 4),      # 13% em 1–3 anos: 3 + 1 (Bruno)
    (60, 3_000_000, 20_000_000, 5),   # 15% só depois de 3 anos: 3 + 2 (Carlos)
    (3, 0, 5_000_000, 5),             # nada a resgatar
])
def test_pontos_liquidez(prazo, valor, investido, pontos):
    assert pontos_liquidez(prazo, valor, investido) == pontos


@pytest.mark.parametrize("investido,total,pontos", [(20e6, 25e6, 1), (6e6, 9e6, 2), (3e6, 9e6, 3), (2e6, 10e6, 4), (5e5, 10e6, 5)])
def test_pontos_fatia(investido, total, pontos):
    assert pontos_fatia(investido, total) == pontos


@pytest.mark.parametrize("idade,pontos", [(75, 1), (70, 1), (64, 2), (52, 3), (41, 4), (39, 5), (32, 5)])
def test_pontos_idade(idade, pontos):
    assert pontos_idade(idade) == pontos


@pytest.mark.parametrize("pontos,nivel", [
    ([1, 1, 1, 1, 1], "P1"), ([2, 3, 5, 1, 1], "P2"),   # média 2,4 → P2
    ([4, 4, 3, 1, 5], "P3"),                            # 3,4 → P3
    ([4, 4, 4, 2, 5], "P4"), ([3, 5, 5, 2, 5], "P4"),   # 3,8 e 4,0 → P4
    ([5, 5, 4, 4, 5], "P5"),                            # 4,6 → P5
    ([3, 4], "P4"),                                     # 3,5: meio para cima
])
def test_nivel_por_media(pontos, nivel):
    assert nivel_por_media(pontos) == nivel


# ------------------------------------------------------------------------- pontuação


def test_pontuar_capacidade_lista_itens_e_nivel():
    c = pontuar_capacidade({"horizonte": 3, "liquidez": 5, "fatia": 1, "dependencia_renda": 1, "idade": 2})
    assert c["nivel"] == "P2" and [i["pontos"] for i in c["itens"]] == [3, 5, 1, 1, 2]
    assert c["itens"][0] == {"id": "horizonte", "nome": "horizonte", "pergunta": CAPACIDADE[0]["pergunta"],
                             "opcao": "De 5 a 9 anos", "pontos": 3}


def test_tolerancia_e_o_par_mais_arrojado_aceito_limitado_pelas_reacoes():
    # pares decidem quando as reações permitem
    t = pontuar_tolerancia({"queda_10": 4, "queda_20": 4, "experiencia": 4, "pares": 5})
    assert t["nivel"] == "P5" and t["nivel_pares"] == "P5" and t["teto_reacoes"] == "P5"
    # quem vende tudo numa queda de 10% fica em P1, aceite o par que aceitar
    t = pontuar_tolerancia({"queda_10": 1, "queda_20": 4, "experiencia": 5, "pares": 4})
    assert t["nivel"] == "P1" and t["teto_reacoes"] == "P1"
    # reduzir numa queda de 20% não passa de P3; experiência "nenhuma" não passa de P2
    assert pontuar_tolerancia({"queda_10": 4, "queda_20": 2, "experiencia": 5, "pares": 5})["nivel"] == "P3"
    assert pontuar_tolerancia({"queda_10": 5, "queda_20": 5, "experiencia": 1, "pares": 5})["nivel"] == "P2"
    # o par aceito pode ser menor que o teto: vale o par
    assert pontuar_tolerancia({"queda_10": 5, "queda_20": 5, "experiencia": 5, "pares": 2})["nivel"] == "P2"


def test_pontuar_recusa_incompleto_fora_da_escala_e_opcao_inexistente():
    with pytest.raises(ValueError, match="Faltam"):
        pontuar_capacidade({"horizonte": 3})
    with pytest.raises(ValueError, match="escala"):
        pontuar_capacidade({"horizonte": 6, "liquidez": 5, "fatia": 1, "dependencia_renda": 1, "idade": 2})
    with pytest.raises(ValueError, match="opção"):   # queda_10 não tem a opção de 3 pontos
        pontuar_tolerancia({"queda_10": 3, "queda_20": 4, "experiencia": 4, "pares": 4})
    with pytest.raises(ValueError, match="fora"):
        avaliar({**BASE, "estranha": 1}, FICHA_P1, "P1")


# -------------------------------------------------------------------- perfil e inconsistências


def test_perfil_e_o_minimo_dos_eixos_com_eixo_limitante():
    b = avaliar(BASE, FICHA_P1, "P3")
    assert (b["capacidade"]["nivel"], b["tolerancia"]["nivel"], b["perfil"], b["eixo_limitante"]) == ("P4", "P3", "P3", "tolerancia")
    assert b["inconsistencias"] == [] and b["regra"] == suitability.REGRA
    b = avaliar({**BASE, "pares": 5, "queda_20": 4, "experiencia": 4}, FICHA_P1, "P4")
    assert (b["perfil"], b["eixo_limitante"]) == ("P4", "capacidade")
    b = avaliar({**BASE, "pares": 4, "queda_20": 4, "experiencia": 4}, FICHA_P1, "P4")
    assert (b["perfil"], b["eixo_limitante"]) == ("P4", "ambos")


def test_inconsistencias_sao_as_quatro_regras():
    ficha = {**FICHA_P1, "horizonte_anos": 1, "liquidez": {"necessidade": "x", "prazo_meses": 6, "valor": 1}}
    cap = pontuar_capacidade({"horizonte": 1, "liquidez": 1, "fatia": 1, "dependencia_renda": 1, "idade": 1})   # P1
    tol = pontuar_tolerancia({"queda_10": 5, "queda_20": 5, "experiencia": 5, "pares": 5})                       # P5
    ids = [i["id"] for i in inconsistencias(cap, tol, "P1", ficha, "P3")]
    assert ids == ["perfil_declarado", "eixos_distantes", "liquidez_curta", "horizonte_curto"]
    textos = " ".join(i["texto"] for i in inconsistencias(cap, tol, "P1", ficha, "P3"))
    assert "P3" in textos and "P1" in textos and "6 meses" in textos and "1 ano" in textos
    # declarado igual ao calculado, eixos a 1 nível, liquidez longa e horizonte longo: nada
    assert inconsistencias(cap, pontuar_tolerancia({"queda_10": 2, "queda_20": 2, "experiencia": 2, "pares": 2}), "P1",
                           {**FICHA_P1, "liquidez": {"prazo_meses": 24, "valor": 1}}, "P1") == []
    # |capacidade − tolerância| = 2 já conta; liquidez curta só com tolerância ≥ P4; horizonte curto só com ≥ P3
    tol3 = pontuar_tolerancia({"queda_10": 4, "queda_20": 2, "experiencia": 3, "pares": 3})
    ids = [i["id"] for i in inconsistencias(cap, tol3, "P1", ficha, "P1")]
    assert ids == ["eixos_distantes", "horizonte_curto"]


def test_avaliar_sem_perfil_declarado_nao_acusa_divergencia():
    b = avaliar(BASE, FICHA_P1, None)
    assert "perfil_declarado" not in [i["id"] for i in b["inconsistencias"]]


# ------------------------------------------------------------------------- da ficha


def test_respostas_da_ficha_derivam_os_itens_objetivos_com_evidencia():
    r = respostas_da_ficha(FICHA_P1)   # 60 anos, horizonte 10, 3 mi em 6 meses de 5 mi, 5 de 10 mi no BTG
    assert {k: v["pontos"] for k, v in r.items()} == {"horizonte": 4, "liquidez": 1, "fatia": 3, "idade": 2}
    assert r["liquidez"]["evidencia"]["nota"] == "ficha" and "6 meses" in r["liquidez"]["evidencia"]["trecho"]
    assert all(v["confianca"] == 1.0 for v in r.values())
    assert respostas_da_ficha({"nome": "sem dados"}) == {}


# ----------------------------------------------------------------------------- pares


def test_pares_de_carteiras_trazem_numeros_do_motor():
    pares = suitability.pares_de_carteiras()
    assert [p["id"] for p in pares] == ["P1-P2", "P2-P3", "P3-P4", "P4-P5"] and [p["pontos"] for p in pares] == [2, 3, 4, 5]
    p = pares[0]
    assert p["de"]["id"] == "P1" and p["para"]["id"] == "P2"
    for lado in (p["de"], p["para"]):
        assert {"alvo_cdi_mais", "retorno_alvo", "pior_12m", "data_pior_12m", "queda_maxima", "retorno_historico",
                "vol_historica"} <= set(lado)
        assert lado["queda_maxima"] <= 0 and lado["queda_maxima"] <= lado["pior_12m"]
    piores = [lado["pior_12m"] for lado in [pares[0]["de"]] + [q["para"] for q in pares]]
    assert piores == sorted(piores, reverse=True)       # P1 perde menos que P2, que perde menos que P3…
    assert "12 meses" in suitability.FONTE_PARES and "janela" in suitability.fonte_dos_pares()


# --------------------------------------------------------------------------- extração


def _notas(raiz):
    kb.gravar_nota("teste-p1", {"tipo": "reuniao", "data": "2026-01-10", "titulo": "Reunião",
                                "texto": "Vive da renda dos investimentos. Disse que venderia tudo se caísse."}, raiz)


def test_extrair_propoe_por_item_com_evidencia_e_deixa_vazio_o_que_nao_achou(raiz):
    _notas(raiz)
    resposta = json.dumps({"itens": {
        "dependencia_renda": {"pontos": 1, "evidencia": {"trecho": "Vive da renda dos investimentos.", "nota": "2026-01-10-reuniao"}, "confianca": 0.9},
        "queda_10": {"pontos": 1, "evidencia": {"trecho": "venderia tudo se caísse", "nota": "2026-01-10-reuniao"}, "confianca": 0.7},
        "queda_20": {"pontos": 3, "evidencia": {"trecho": "x", "nota": "nota-que-nao-existe"}, "confianca": 2},   # 3 não é opção
        "pares": None,
    }})
    llm = LLMFalsa(roteiro_aux=[resposta])
    e = suitability.extrair("teste-p1", raiz, llm)
    por_id = {i["id"]: i for i in e["itens"]}
    assert set(por_id) == {i["id"] for i in CAPACIDADE + TOLERANCIA} and e["aviso"] is None
    assert por_id["horizonte"]["proposta"]["origem"] == "ficha" and por_id["horizonte"]["proposta"]["pontos"] == 4
    assert por_id["dependencia_renda"]["proposta"] == {
        "pontos": 1, "opcao": suitability.item("dependencia_renda")["opcoes"][0]["texto"], "origem": "notas",
        "evidencia": {"trecho": "Vive da renda dos investimentos.", "nota": "2026-01-10-reuniao"}, "confianca": 0.9}
    assert por_id["queda_10"]["proposta"]["confianca"] == 0.7
    assert por_id["queda_20"]["proposta"] is None     # pontos fora das opções: vazio, não corrigido
    assert por_id["pares"]["proposta"] is None and por_id["experiencia"]["proposta"] is None
    assert e["pares"][0]["id"] == "P1-P2"
    instr, texto = llm.auxiliares[0]
    assert "JSON" in instr and "Vive da renda" in texto and "problema_plantado" not in texto
    assert "- pares:" in texto and "- horizonte:" not in texto     # só os itens que a ficha não responde


def test_extrair_sem_llm_ou_com_json_invalido_so_traz_a_ficha(raiz):
    e = suitability.extrair("teste-p1", raiz, None)
    assert e["aviso"] and all(i["proposta"] is None for i in e["itens"] if i["id"] not in ("horizonte", "liquidez", "fatia", "idade"))
    e = suitability.extrair("teste-p1", raiz, LLMFalsa(roteiro_aux=["isto não é JSON"]))
    assert e["aviso"] and all(i["proposta"] is None for i in e["itens"] if i["id"] == "queda_10")
    e = suitability.extrair("teste-p1", raiz, LLMFalsa(roteiro_aux=[RuntimeError("rede")]))
    assert e["aviso"]


# ------------------------------------------------------------------------ confirmação


def test_confirmar_grava_ficha_nota_indice_e_memoria(raiz):
    r = suitability.confirmar("teste-p1", BASE, aplicar_perfil=False, raiz=raiz, llm=None, hoje="2026-11-26")
    ficha = kb.ler_ficha("teste-p1", raiz)
    s = ficha["suitability"]
    assert s["perfil"] == "P3" and s["capacidade"]["nivel"] == "P4" and s["tolerancia"]["nivel"] == "P3"
    assert s["eixo_limitante"] == "tolerancia" and s["confirmado_em"] == "2026-11-26" and s["confirmado_por"] == "banker"
    assert [i["id"] for i in s["inconsistencias"]] == ["perfil_declarado"]   # declarado P1 ≠ calculado P3
    assert ficha["perfil_declarado"] == "P1"                                   # sem aplicar_perfil, não muda
    notas = kb.ler_notas("teste-p1", raiz)
    assert len(notas) == 1 and notas[0]["tipo"] == "decisao" and notas[0]["origem"] == "banker"
    assert notas[0]["titulo"] == "Perfil confirmado P3: capacidade P4, tolerância P3, limitante tolerância"
    assert "%" not in notas[0]["texto"] and "P1" in notas[0]["texto"]
    assert kb.indice("teste-p1", raiz)[0]["id"] == notas[0]["id"] and "P3" in kb.ler_memoria("teste-p1", raiz)
    assert r["suitability"] == s and r["nota"]["id"] == notas[0]["id"] and r["perfil_declarado"] == "P1"


def test_confirmar_com_aplicar_perfil_atualiza_o_declarado_e_some_a_divergencia(raiz):
    suitability.confirmar("teste-p1", BASE, aplicar_perfil=True, raiz=raiz, hoje="2026-11-26")
    ficha = kb.ler_ficha("teste-p1", raiz)
    assert ficha["perfil_declarado"] == "P3" and ficha["suitability"]["inconsistencias"] == []
    assert "P3" in kb.ler_notas("teste-p1", raiz)[0]["texto"]


def test_confirmar_recusa_respostas_invalidas_sem_gravar(raiz):
    antes = kb.ler_ficha("teste-p1", raiz)
    with pytest.raises(ValueError):
        suitability.confirmar("teste-p1", {"horizonte": 3}, raiz=raiz)
    assert kb.ler_ficha("teste-p1", raiz) == antes and kb.ler_notas("teste-p1", raiz) == []


def test_estado_devolve_o_bloco_atual_os_itens_e_os_pares(raiz):
    e = suitability.estado("teste-p1", raiz)
    assert e["suitability"] == FICHA_P1["suitability"] and e["perfil_declarado"] == "P1"
    assert [i["id"] for i in e["itens"]] == [i["id"] for i in CAPACIDADE + TOLERANCIA] and len(e["pares"]) == 4
