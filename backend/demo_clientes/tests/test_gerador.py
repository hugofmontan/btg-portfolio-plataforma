import json
from types import SimpleNamespace

import pytest

from demo_clientes import gerador, kb, contexto
from demo_clientes.llm import Resposta
from montecarlo.dados import SIMULAVEIS

def test_gera_cinco_um_por_perfil(tmp_path):
    out = gerador.gerar(raiz=tmp_path)
    assert sorted(o["perfil_declarado"] for o in out) == ["P1", "P2", "P3", "P4", "P5"]
    assert kb.ids_clientes(tmp_path) == sorted(s["id"] for s in gerador.SEMENTES)

def test_carteiras_validas_e_suitability_coerente(tmp_path):
    gerador.gerar(raiz=tmp_path)
    for cid in kb.ids_clientes(tmp_path):
        f = kb.ler_ficha(cid, tmp_path)
        w = f["carteira"]
        assert abs(sum(w.values()) - 1) < 1e-9 and 2 <= sum(v > 0 for v in w.values()) <= 20
        assert set(w) <= set(SIMULAVEIS)  # as 12 séries da base de 26/11/2026
        s, semente = f["suitability"], gerador._semente(cid)
        assert (s["capacidade"]["nivel"], s["tolerancia"]["nivel"]) == tuple(semente["eixos_esperados"])
        assert [i["id"] for i in s["inconsistencias"]] == semente["inconsistencias_esperadas"]
        # perfil calculado = declarado, a não ser onde a história plantada acusa a divergência (Rafael)
        assert (s["perfil"] == f["perfil_declarado"]) == ("perfil_declarado" not in semente["inconsistencias_esperadas"])
        assert s["confirmado_por"] == "gerador" and s["confirmado_em"] == semente["historico"]["reuniao"]["data"]
        assert len(kb.ler_historico(cid, tmp_path)) == 3


def test_os_cinco_clientes_nos_dois_eixos(tmp_path):
    """A tabela da DESIGN §4.1: (capacidade, tolerância, perfil, limitante, inconsistências) por cliente."""
    gerador.gerar(raiz=tmp_path)
    esperado = {
        "carlos-almeida": ("P2", "P1", "P1", "tolerancia", []),
        "marina-teles": ("P3", "P2", "P2", "tolerancia", []),
        "bruno-okada": ("P4", "P3", "P3", "tolerancia", []),
        "patricia-lemos": ("P4", "P5", "P4", "capacidade", []),
        "rafael-moreira": ("P4", "P5", "P4", "capacidade", ["perfil_declarado", "liquidez_curta"]),
    }
    for cid, (cap, tol, perfil, limitante, inc) in esperado.items():
        s = kb.ler_ficha(cid, tmp_path)["suitability"]
        assert (s["capacidade"]["nivel"], s["tolerancia"]["nivel"], s["perfil"], s["eixo_limitante"]) == (cap, tol, perfil, limitante), cid
        assert [i["id"] for i in s["inconsistencias"]] == inc, cid


def test_gerador_grava_notas_indice_e_memoria_e_nao_historico(tmp_path):
    gerador.gerar(raiz=tmp_path)
    for cid in kb.ids_clientes(tmp_path):
        pasta = tmp_path / cid
        assert not (pasta / "historico").exists() and (pasta / "indice.json").is_file() and (pasta / "memoria.md").is_file()
        notas = kb.ler_notas(cid, tmp_path)
        assert [n["tipo"] for n in notas] == ["reuniao", "decisao", "evento"] and all(n["origem"] == "gerador" for n in notas)
        assert notas[1]["links"] == [{"tipo": "ficha", "alvo": "ficha"}, {"tipo": "anterior", "alvo": notas[0]["id"]}]
        assert [x["id"] for x in kb.indice(cid, tmp_path)] == [n["id"] for n in notas]
        assert "capacidade" in notas[0]["texto"] and "tolerância" in notas[0]["texto"]
        assert "P" in kb.ler_memoria(cid, tmp_path)


def test_manter_narradas_preserva_ligacao_e_evento_e_reescreve_a_reuniao(tmp_path):
    gerador.gerar(raiz=tmp_path)
    pasta = tmp_path / "carlos-almeida" / "notas"
    for nome in ("2026-04-08-ligacao", "2026-10-02-evento-de-vida", "2025-09-15-reuniao-de-suitability"):
        n = kb.ler_nota("carlos-almeida", nome, tmp_path)
        kb.gravar_nota("carlos-almeida", {**n, "texto": f"Narrado pela LLM em {nome}."}, tmp_path)
    kb.gravar_anotacao("carlos-almeida", "Do banker", "Fica.", tmp_path, data="2026-11-20")
    gerador.gerar(raiz=tmp_path, manter_narradas=True)
    por_id = {n["id"]: n for n in kb.ler_notas("carlos-almeida", tmp_path)}
    assert por_id["2026-04-08-ligacao"]["texto"].startswith("Narrado pela LLM")
    assert por_id["2026-10-02-evento-de-vida"]["texto"].startswith("Narrado pela LLM")
    assert por_id["2025-09-15-reuniao-de-suitability"]["texto"].startswith("Reunião com Carlos")   # reescrita
    assert "2026-11-20-do-banker" in por_id and len(por_id) == 4
    assert (pasta / "2026-04-08-ligacao.md").is_file()
    # sem manter_narradas, tudo do gerador volta ao template; a anotação do banker fica
    gerador.gerar(raiz=tmp_path)
    por_id = {n["id"]: n for n in kb.ler_notas("carlos-almeida", tmp_path)}
    assert not por_id["2026-04-08-ligacao"]["texto"].startswith("Narrado") and "2026-11-20-do-banker" in por_id


def test_resumos_e_memoria_pelo_modelo_auxiliar_quando_ha_llm(tmp_path):
    from demo_clientes.tests.conftest import LLMFalsa
    # por cliente: 3 resumos de nota e depois a memória
    llm = LLMFalsa(roteiro_aux=(["Resumo pela LLM."] * 3 + ["- Memória pela LLM."]) * 5)
    gerador.gerar(raiz=tmp_path, llm=llm)
    assert kb.ler_notas("carlos-almeida", tmp_path)[0]["resumo"] == "Resumo pela LLM."
    assert kb.ler_memoria("carlos-almeida", tmp_path) == "- Memória pela LLM."
    assert len(llm.auxiliares) == 20 and not llm.recebidas   # sem narrativa, `completar` não é chamado

def test_problema_plantado_aparece(tmp_path):
    gerador.gerar(raiz=tmp_path)
    for s in gerador.SEMENTES:
        k = contexto.kb_completa(s["id"], tmp_path)
        assert set(s["alerta_esperado"]) <= {a["id"] for a in k["alertas"]}, (s["id"], k["alertas"])

def test_deterministico(tmp_path):
    a, b = tmp_path / "a", tmp_path / "b"
    gerador.gerar(raiz=a); gerador.gerar(raiz=b)
    for cid in kb.ids_clientes(a):
        assert (a / cid / "ficha.json").read_text(encoding="utf-8") == (b / cid / "ficha.json").read_text(encoding="utf-8")

def test_template_sem_numeros_novos(tmp_path):
    gerador.gerar(raiz=tmp_path)
    import re
    for cid in kb.ids_clientes(tmp_path):
        for h in kb.ler_historico(cid, tmp_path):
            assert not re.search(r"\d+[,.]?\d*\s*%", h["texto"]), (cid, h["titulo"])


@pytest.mark.skipif(not kb.ids_clientes(), reason="KB real ainda não gerada")
def test_kb_real_sem_numeros_novos():
    """A mesma conferência nos arquivos reais de `dados/` (narrativa da LLM ou template, o que estiver lá)."""
    import re
    ids = kb.ids_clientes()
    assert ids == sorted(s["id"] for s in gerador.SEMENTES)
    for cid in ids:
        ficha = kb.ler_ficha(cid)
        assert ficha == gerador.montar_ficha(gerador._semente(cid)), cid  # ficha = a do gerador atual
        historico = kb.ler_historico(cid)
        assert len(historico) == 3, cid
        for h in historico:
            assert not re.search(r"\d+[,.]?\d*\s*%", h["texto"]), (cid, h["titulo"])
            assert gerador.numeros_fora_da_ficha(h["texto"], ficha) == [], (cid, h["titulo"])


# ------------------------------------------------------------------ além do brief


def test_todo_numero_do_historico_esta_na_ficha(tmp_path):
    gerador.gerar(raiz=tmp_path)
    for cid in kb.ids_clientes(tmp_path):
        ficha = kb.ler_ficha(cid, tmp_path)
        for h in kb.ler_historico(cid, tmp_path):
            assert gerador.numeros_fora_da_ficha(h["texto"], ficha) == [], (cid, h["titulo"])


def test_numeros_fora_da_ficha():
    ficha = {"patrimonio_total": 6_500_000, "liquidez": {"prazo_meses": 6, "valor": 1_500_000},
             "objetivos": ["temporada nos EUA em 2028"], "carteira": {"CDI": 0.1}}
    assert gerador.numeros_fora_da_ficha("R$ 1.500.000 em até 6 meses; R$ 6,5 milhões; viagem em 2028.", ficha) == []
    assert gerador.numeros_fora_da_ficha("Perfil P5, IMA-B5 e S&P 500 ficam de fora", ficha) == ["500"]
    assert gerador.numeros_fora_da_ficha("Resgatou R$ 2.000.000 e 10% do CDI.", ficha) == ["2.000.000", "10"]


def test_problema_plantado_e_textos_de_suitability_nao_sao_fonte():
    # O problema plantado não vai para a LLM, e "12 meses"/"25% a 50%" das opções não são fatos do cliente;
    # os pontos (2) de cada item são.
    ficha = {
        "liquidez": {"prazo_meses": 6, "valor": 1_500_000},
        "suitability": {"regra": "x", "capacidade": {"itens": [
            {"id": "liquidez", "pergunta": "Quanto pode precisar resgatar em até 12 meses?", "opcao": "De 25% a 50% em até 12 meses", "pontos": 2},
        ], "nivel": "P1"}, "tolerancia": {"itens": [], "nivel": "P1"}, "perfil": "P1", "eixo_limitante": "ambos",
            "inconsistencias": [{"id": "horizonte_curto", "texto": "Horizonte de 1 ano com tolerância P3."}]},
        "problema_plantado": "BTG ALPHA acima de 40% da carteira.",
    }
    texto = "Em até 6 meses, R$ 1.500.000; nota 2; resgate em 12 meses, entre 25 e 50; ALPHA com 40; horizonte 1."
    assert gerador.numeros_fora_da_ficha(texto, ficha) == ["12", "25", "50", "40", "1"]


def test_numero_malformado_conta_como_fora_da_ficha():
    # Separador no padrão americano, data com pontos, lista sem espaço: não convertem, então não são da ficha.
    ficha = {"liquidez": {"prazo_meses": 6, "valor": 1_500_000}}
    texto = "Aporte de R$ 1,500,000 em 15.09.2025; itens 1,2,3 e R$ 1.500.000 em até 6 meses."
    assert gerador.numeros_fora_da_ficha(texto, ficha) == ["1,500,000", "15.09.2025", "1,2,3"]
    # Texto malformado dentro da própria ficha é ignorado, não derruba a conferência.
    assert gerador.numeros_fora_da_ficha("R$ 1.500.000", {**ficha, "objetivos": ["Data 15.09.2025"]}) == []


def test_carlos_tem_bolsa_e_sai_do_p1(tmp_path):
    # Os testes do chat (Task 3) contam com isso: IBOV na carteira e risco acima do P1.
    out = {o["id"]: o for o in gerador.gerar(raiz=tmp_path)}
    ficha = kb.ler_ficha("carlos-almeida", tmp_path)
    assert ficha["perfil_declarado"] == "P1" and ficha["carteira"].get("IBOV", 0) > 0
    assert out["carlos-almeida"]["perfil_carteira"] != "P1"


def test_marina_alinhada_ao_perfil_mas_ineficiente(tmp_path):
    out = {o["id"]: o for o in gerador.gerar(raiz=tmp_path)}
    assert out["marina-teles"]["perfil_carteira"] == "P2"
    assert out["marina-teles"]["alertas"] == ["longe_da_fronteira"]


def test_montar_ficha_recusa_suitability_fora_do_esperado():
    # Carlos declarado P3: a regra acusaria "perfil_declarado", que a semente não espera
    with pytest.raises(ValueError, match="P3"):
        gerador.montar_ficha({**gerador.SEMENTES[0], "perfil_declarado": "P3"})
    # resposta subjetiva que muda a tolerância para fora do esperado
    with pytest.raises(ValueError, match="tolerância"):
        gerador.montar_ficha({**gerador.SEMENTES[0], "suitability": {**gerador.SEMENTES[0]["suitability"], "pares": 3,
                                                                   "queda_10": 4, "queda_20": 4, "experiencia": 4}})


def test_montar_ficha_recusa_ajuste_que_deixa_peso_negativo():
    semente = {**gerador.SEMENTES[0], "ajuste": {"IMA-B5": -0.50, "CDI": 0.50}}
    with pytest.raises(ValueError, match="IMA-B5"):
        gerador.montar_ficha(semente)


def test_gerar_falha_se_o_alerta_esperado_nao_aparece(tmp_path, monkeypatch):
    sementes = [{**gerador.SEMENTES[0], "alerta_esperado": ["moedas"]}]
    monkeypatch.setattr(gerador, "SEMENTES", sementes)
    with pytest.raises(AssertionError, match="carlos-almeida.*moedas"):
        gerador.gerar(raiz=tmp_path)
    assert kb.ids_clientes(tmp_path) == []  # nada gravado quando a verificação falha


class LLMFalsa:
    """Duck typing do adaptador da Task 3: completar(mensagens, ferramentas) → objeto com .texto."""

    def __init__(self, texto=None, erro=None):
        self.texto, self.erro, self.recebidas = texto, erro, []

    def completar(self, mensagens, ferramentas):
        self.recebidas.append((mensagens, ferramentas))
        if self.erro:
            raise self.erro
        return SimpleNamespace(texto=self.texto, chamadas=[])


def test_narrativa_usa_o_texto_da_llm(tmp_path):
    llm = LLMFalsa(texto="Registro reescrito pelo assistente, sem números.")
    gerador.gerar(raiz=tmp_path, narrativa=True, llm=llm)
    assert len(llm.recebidas) == 3 * len(gerador.SEMENTES)
    mensagens, ferramentas = llm.recebidas[0]
    assert ferramentas == [] and [m["role"] for m in mensagens] == ["system", "user"]
    for s in gerador.SEMENTES:
        enviado = json.dumps([m for m, _ in llm.recebidas], ensure_ascii=False)
        assert s["problema_plantado"] not in enviado
        assert [h["texto"] for h in kb.ler_historico(s["id"], tmp_path)] == [llm.texto] * 3


@pytest.mark.parametrize("llm", [
    LLMFalsa(erro=RuntimeError("rede fora")),
    LLMFalsa(texto=""),
    LLMFalsa(texto="A carteira tem 55% em CDI."),
    LLMFalsa(texto="Pediu para resgatar R$ 2.000.000 no ano que vem."),
    LLMFalsa(texto="Aporte de R$ 1,500,000."),
    LLMFalsa(texto=123),
    LLMFalsa(texto="Combinou rever a carteira em 75 dias."),   # 75 só aparece nas opções de suitability dos 5
], ids=["excecao", "vazio", "percentual", "numero_novo", "numero_malformado", "texto_nao_string",
        "numero_so_da_suitability"])
def test_narrativa_cai_no_template(tmp_path, llm):
    gerador.gerar(raiz=tmp_path / "template")
    gerador.gerar(raiz=tmp_path / "llm", narrativa=True, llm=llm)
    for cid in kb.ids_clientes(tmp_path / "template"):
        assert kb.ler_historico(cid, tmp_path / "llm") == kb.ler_historico(cid, tmp_path / "template")


NARRADO = "Registro reescrito pelo assistente, sem números."


class LLMQueDevolve:
    """Devolve sempre o mesmo objeto de resposta: o `llm.Resposta` real ou um dict `{"texto", "chamadas"}`."""

    def __init__(self, resposta):
        self.resposta = resposta

    def completar(self, mensagens, ferramentas):
        return self.resposta


@pytest.mark.parametrize("resposta", [
    Resposta(texto=NARRADO, chamadas=[]),
    {"texto": NARRADO, "chamadas": []},
], ids=["llm_Resposta", "dict"])
def test_narrativa_aceita_resposta_objeto_ou_dict(tmp_path, resposta):
    gerador.gerar(raiz=tmp_path, narrativa=True, llm=LLMQueDevolve(resposta))
    for cid in kb.ids_clientes(tmp_path):
        assert [h["texto"] for h in kb.ler_historico(cid, tmp_path)] == [NARRADO] * 3


class LLMQueViraNaQuinta:
    """Responde NARRADO nas 4 primeiras chamadas; da 5ª em diante devolve `depois` (texto) ou o levanta (exceção)."""

    def __init__(self, depois):
        self.depois, self.chamadas = depois, 0

    def completar(self, mensagens, ferramentas):
        self.chamadas += 1
        if self.chamadas < 5:
            return SimpleNamespace(texto=NARRADO, chamadas=[])
        if isinstance(self.depois, BaseException):
            raise self.depois
        return SimpleNamespace(texto=self.depois, chamadas=[])


def test_narrativa_com_numero_malformado_no_meio_grava_os_cinco(tmp_path):
    gerador.gerar(raiz=tmp_path / "template")
    llm = LLMQueViraNaQuinta("Aporte de R$ 1,500,000.")
    out = gerador.gerar(raiz=tmp_path / "llm", narrativa=True, llm=llm)
    ids = sorted(s["id"] for s in gerador.SEMENTES)
    assert sorted(o["id"] for o in out) == ids and kb.ids_clientes(tmp_path / "llm") == ids
    assert llm.chamadas == 3 * len(gerador.SEMENTES)
    # Chamadas 1-4 (os 3 registros do Carlos e o 1º da Marina) ficam com a LLM; o resto cai no template.
    narrados = 0
    for cid in ids:
        template = kb.ler_historico(cid, tmp_path / "template")
        for h, t in zip(kb.ler_historico(cid, tmp_path / "llm"), template, strict=True):
            if h["texto"] == NARRADO:
                narrados += 1
            else:
                assert h == t, (cid, h["titulo"])
    assert narrados == 4


def test_narrativa_interrompida_nao_deixa_a_kb_pela_metade(tmp_path):
    # Ctrl+C (ou qualquer erro que escape do fallback) no meio das chamadas: nada é regravado.
    raiz, vazia = tmp_path / "kb", tmp_path / "vazia"
    gerador.gerar(raiz=raiz)
    antes = {cid: (kb.ler_ficha(cid, raiz), kb.ler_historico(cid, raiz)) for cid in kb.ids_clientes(raiz)}
    with pytest.raises(KeyboardInterrupt):
        gerador.gerar(raiz=raiz, narrativa=True, llm=LLMQueViraNaQuinta(KeyboardInterrupt()))
    assert {cid: (kb.ler_ficha(cid, raiz), kb.ler_historico(cid, raiz)) for cid in kb.ids_clientes(raiz)} == antes
    with pytest.raises(KeyboardInterrupt):
        gerador.gerar(raiz=vazia, narrativa=True, llm=LLMQueViraNaQuinta(KeyboardInterrupt()))
    assert kb.ids_clientes(vazia) == []


def test_narrativa_sem_llm_e_erro(tmp_path):
    with pytest.raises(ValueError, match="llm"):
        gerador.gerar(raiz=tmp_path, narrativa=True)
