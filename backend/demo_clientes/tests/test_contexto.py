import json
from demo_clientes import contexto
from demo_clientes.tests.conftest import FICHA_P1

def test_resumo_sem_arrays_e_pequeno():
    r = contexto.resumo_motor({"CDI": 0.75, "IMA-B5": 0.10, "IMA-B": 0.15})
    assert not {"nuvem", "borda", "fronteira", "melhor_sorteada"} & set(r)
    assert {"carteira_base", "perfil_proximo", "comparacao_fronteira", "estresse", "leitura", "rf"} <= set(r)
    assert len(json.dumps(r, default=str)) < 15_000

def test_resumo_chama_os_alvos_dos_perfis_de_alvos():
    # São os alvos do BTG (rf + target_cdi_mais) e a vol. esperada, não alertas: o nome vai para a LLM.
    r = contexto.resumo_motor({"CDI": 0.75, "IMA-B5": 0.10, "IMA-B": 0.15})
    assert "alertas_perfis" not in r
    assert [a["id"] for a in r["alvos_perfis"]] == ["P1", "P2", "P3", "P4", "P5"]
    assert {"retorno", "volatilidade", "target_cdi_mais"} <= set(r["alvos_perfis"][0])

def test_perfil_btg_p1():
    # Base de 26/11/2026: crédito CDI+ → IDA DI, crédito IPCA+ → IDA IPCA, Retorno absoluto → IHFA
    p = contexto.perfil_btg("P1")
    assert p["vol_esperada"] == 0.01
    assert p["pesos"] == {"CDI": 0.30, "IMA-B5": 0.10, "IHFA": 0.10, "IDA IPCA": 0.15, "IDA DI": 0.35}
    assert p["classes"]["retorno_absoluto"] == 0.10 and p["classes_na_base"]["retorno_absoluto"] == 0.10
    assert abs(p["classes_na_base"]["pos_fixado"] - 0.65) < 1e-9
    assert p["classes_na_base"] == p["classes"]  # com série própria para cada sub-bucket, as duas coincidem

def test_cache_nao_mistura_carteiras():
    a = contexto.contexto_numerico({**FICHA_P1})
    b = contexto.contexto_numerico({**FICHA_P1, "carteira": {"CDI": 0.75, "IMA-B5": 0.10, "IMA-B": 0.15}})
    assert a["carteira_base"]["volatilidade"] > b["carteira_base"]["volatilidade"]

def test_alertas_do_p1_com_bolsa():
    ctx = contexto.contexto_numerico(FICHA_P1)
    ids = {a["id"] for a in contexto.alertas(FICHA_P1, ctx)}
    assert "fora_do_perfil" in ids          # 20% de IBOV tira a volatilidade da faixa do P1
    assert "desvio_classe" in ids           # renda variável 20 p.p. acima do perfil na base (0%)
    assert "liquidez" in ids                # 55% × 5 mi = 2,75 mi < 3 mi em 6 meses
    assert "moedas" not in ids and "concentracao" not in ids

def test_carteira_modelo_so_pode_disparar_fora_do_perfil():
    """Na base de 26/11/2026 as carteiras-modelo ficam 0,6 a 1,2 p.p. acima da volatilidade esperada
    pelo BTG (1,64 / 3,54 / 4,92 / 6,65 / 8,16% contra 1 / 2,5 / 4 / 5,5 / 7%): P2, P3 e P4 caem mais
    perto do perfil seguinte e disparam `fora_do_perfil`; nenhum outro alerta aparece."""
    for p in ["P1", "P2", "P3", "P4", "P5"]:
        ficha = {**FICHA_P1, "perfil_declarado": p, "carteira": contexto.perfil_btg(p)["pesos"],
                 "liquidez": {"necessidade": "", "prazo_meses": 60, "valor": 0}}
        ids = [a["id"] for a in contexto.alertas(ficha, contexto.contexto_numerico(ficha))]
        assert set(ids) <= {"fora_do_perfil"}, (p, ids)
        assert ("fora_do_perfil" in ids) == (p in {"P2", "P3", "P4"}), (p, ids)

def test_kb_completa_esconde_problema_plantado(raiz):
    k = contexto.kb_completa("teste-p1", raiz)
    assert "problema_plantado" not in k["ficha"]
    assert set(k) == {"ficha", "historico", "anotacoes", "contexto", "alertas", "indice", "memoria"}
    assert k["indice"] == [] and k["memoria"] == ""


# ------------------------------------------------------------- perdas dos perfis (26/11)


def test_perdas_dos_perfis_sao_historicas_e_crescem_com_o_perfil():
    p = contexto.perdas_dos_perfis()
    assert list(p["perfis"]) == ["P1", "P2", "P3", "P4", "P5"] and p["janela"]["inicio"] < p["janela"]["fim"]
    piores = [p["perfis"][k]["pior_12m"] for k in p["perfis"]]
    assert piores == sorted(piores, reverse=True)
    for k, x in p["perfis"].items():
        assert x["queda_maxima"] <= min(0.0, x["pior_12m"]) and x["vol_historica"] > 0
        assert abs(x["retorno_alvo"] - (p["rf"] + x["alvo_cdi_mais"])) < 1e-6
        assert len(x["data_pior_12m"]) == 10
    assert "12 meses" in p["metodo"]


def test_contexto_sem_cal():
    """A CAL saiu do projeto em 03/12/2026: o contexto e os alertas não falam mais da ótima da CAL."""
    ctx = contexto.contexto_numerico(FICHA_P1)
    assert "desvio_otima" not in ctx
    assert "desvio_otima" not in {a["id"] for a in contexto.alertas(FICHA_P1, ctx)}
