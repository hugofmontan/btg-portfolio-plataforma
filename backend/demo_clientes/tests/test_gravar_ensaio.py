from pathlib import Path

import pytest

from demo_clientes import contexto, gerador, gravar_ensaio, kb
from demo_clientes.ensaio import Ensaio, chave_pergunta
from demo_clientes.llm import Chamada, Resposta

SUGESTOES_TS = Path(__file__).parents[3] / "frontend" / "src" / "clientes" / "sugestoes.ts"
ANOTE = "Anote que o cliente quer revisar a carteira em 3 meses."


class LLMFalsa:
    modelo = "falsa"

    def __init__(self, roteiro):
        self.roteiro = list(roteiro)

    def completar(self, mensagens, ferramentas):
        return self.roteiro.pop(0)


@pytest.fixture(scope="module")
def raiz(tmp_path_factory):
    r = tmp_path_factory.mktemp("dados")
    gerador.gerar(raiz=r)
    return r


@pytest.fixture(autouse=True)
def modo_de_ensaio_restaurado(monkeypatch):
    monkeypatch.setenv("DEMO_ENSAIO", "")  # gravar() liga o modo; o monkeypatch devolve o ambiente como estava


def _sugestoes(cid, raiz):
    k = contexto.kb_completa(cid, raiz)
    return gravar_ensaio.sugestoes(k["ficha"], k["alertas"])


@pytest.mark.parametrize("cid, primeira, e_se", [
    ("carlos-almeida", 'Como explico ao cliente o alerta "Risco fora do perfil"?',
     "E se reduzirmos a renda variável à metade?"),
    ("marina-teles", 'Como explico ao cliente o alerta "Longe da fronteira eficiente"?',
     "E se usarmos os pesos de máximo Sharpe da fronteira?"),
    ("bruno-okada", 'Como explico ao cliente o alerta "Concentração num só ativo"?',
     "E se reduzirmos IMA-B5+ para 20%, levando a diferença para o CDI?"),
    ("patricia-lemos", 'Como explico ao cliente o alerta "Exposição a dólar"?',
     "E se zerarmos o dólar (BRL), levando o peso para o CDI?"),
    ("rafael-moreira", 'Como explico ao cliente o alerta "Concentração num só ativo"?',
     "E se reduzirmos BTG ALPHA para 20%, levando a diferença para o CDI?"),
])
def test_sugestoes_iguais_as_da_tela(raiz, cid, primeira, e_se):
    assert _sugestoes(cid, raiz) == [primeira, e_se, ANOTE]


def test_alerta_principal_por_prioridade_e_empate_na_ordem_do_backend():
    alertas = [{"id": "desvio_classe"}, {"id": "liquidez"}, {"id": "concentracao", "n": 1},
               {"id": "concentracao", "n": 2}, {"id": "novo"}]
    assert gravar_ensaio.alerta_principal(alertas) == {"id": "concentracao", "n": 1}
    assert gravar_ensaio.alerta_principal([{"id": "novo"}, {"id": "desvio_classe"}])["id"] == "desvio_classe"
    assert gravar_ensaio.alerta_principal([]) is None


def test_sem_alerta_cai_nas_perguntas_genericas():
    ficha = {"carteira": {"CDI": 0.8, "IBOV": 0.2}, "perfil_declarado": "P1"}
    assert gravar_ensaio.sugestoes(ficha, []) == [
        "Como explico ao cliente a carteira atual dele?", "E se reduzirmos a renda variável à metade?", ANOTE]
    desvio = [{"id": "desvio_classe", "titulo": "Classes fora da alocação do perfil"}]
    assert gravar_ensaio.sugestoes(ficha, desvio)[1] == "E se aproximarmos as classes da carteira do perfil P1?"


@pytest.mark.skipif(not SUGESTOES_TS.is_file(), reason="frontend da demo ausente")
def test_textos_fixos_existem_em_sugestoes_ts():
    """Se a tela mudar o texto de uma sugestão, a chave do ensaio deixa de bater: este teste avisa."""
    ts = SUGESTOES_TS.read_text(encoding="utf-8")
    prioridade = ", ".join(f'"{a}"' for a in gravar_ensaio.PRIORIDADE)
    assert f"const PRIORIDADE = [{prioridade}];" in ts
    for trecho in gravar_ensaio.TEXTOS_DA_TELA:
        assert trecho in ts, trecho


def test_perguntas_do_ensaio_sao_as_sugestoes_mais_a_livre(raiz):
    k = contexto.kb_completa("carlos-almeida", raiz)
    assert gravar_ensaio.perguntas(k) == _sugestoes("carlos-almeida", raiz) + [gravar_ensaio.PERGUNTA_LIVRE]


# --------------------------------------------------------------------------- conferir

CVM = gravar_ensaio.FRASE_CVM
SIM = [{"pesos": {"CDI": 0.9, "IBOV": 0.1}}]


def test_frase_cvm_e_a_mesma_do_prompt():
    from demo_clientes import chat
    assert f'"{CVM}"' in chat.PROMPT.read_text(encoding="utf-8")
NOTA = {"titulo": "Revisão", "texto": "Revisar em 3 meses."}


def _saida(resposta, simulacoes=(), nota=None, sem_fonte=()):
    return {"resposta": resposta, "simulacoes": list(simulacoes), "nota_proposta": nota,
            "numeros_sem_fonte": list(sem_fonte), "origem": "openai"}


def test_conferir_resposta_boa_nao_aponta_nada():
    assert gravar_ensaio.conferir("E se tirarmos o IBOV?", _saida(f"Cai a volatilidade. {CVM}", SIM)) == []
    assert gravar_ensaio.conferir(ANOTE, _saida("Propus a nota; ela aguarda o Salvar.", nota=NOTA)) == []
    # resposta real do gpt-5.5 (19/11): a negação não conta como "diz que salvou"
    assert gravar_ensaio.conferir(ANOTE, _saida("A nota ainda não foi salva; aguarda o Salvar.", nota=NOTA)) == []
    assert gravar_ensaio.conferir(ANOTE, _saida("A nota não foi gravada nem registrada.", nota=NOTA)) == []
    assert gravar_ensaio.conferir("Resuma.", _saida(
        "O retorno histórico (janela 2015–2026) fica abaixo do alvo prospectivo do BTG.")) == []


@pytest.mark.parametrize("pergunta, saida, trecho", [
    ("Por quê?", _saida("A vol. é 9,9%.", sem_fonte=["9,9%"]), "sem fonte: 9,9%"),
    ("E se tirarmos o IBOV?", _saida("Cairia bastante."), "sem simular_carteira"),
    (ANOTE, _saida("Anotado."), "sem propor_nota"),
    (ANOTE, _saida("A nota foi salva.", nota=NOTA), "diz que salvou"),
    ("E se tirarmos o IBOV?", _saida("Cai a volatilidade.", SIM), "sem a frase CVM"),
    ("Por quê?", _saida("Vale reduzir o IBOV e levar para o CDI."), "sem a frase CVM"),
    ("Por quê?", _saida("A carteira está abaixo do alvo do perfil."), "alvo sem a ressalva"),
    ("Por quê?", _saida("\n".join(f"linha {i}" for i in range(9))), "9 linhas"),
    ("Por quê?", _saida("**Resumo**: ok"), "Markdown"),
    ("Por quê?", _saida("- a\n- b\ntexto\n- c"), "2 listas"),
])
def test_conferir_aponta_cada_regra_do_prompt(pergunta, saida, trecho):
    problemas = gravar_ensaio.conferir(pergunta, saida)
    assert any(trecho in p for p in problemas), problemas


def test_conferir_aponta_resposta_que_veio_do_ensaio():
    saida = {**_saida("Gravada antes."), "origem": "ensaio"}
    assert any("não regravada" in p for p in gravar_ensaio.conferir("Por quê?", saida))


# ---------------------------------------------------------------------------- gravar


def _roteiro_de_um_cliente():
    pesos = {"CDI": 0.65, "IMA-B5": 0.10, "IMA-B": 0.15, "IBOV": 0.10}
    return [
        Resposta(texto="O risco está acima do perfil.", chamadas=[]),
        Resposta(texto=None, chamadas=[Chamada("t1", "simular_carteira", {"pesos": pesos})]),
        Resposta(texto=f"A volatilidade cai. {CVM}", chamadas=[]),
        Resposta(texto=None, chamadas=[Chamada("t2", "propor_nota", {"titulo": "Revisão", "texto": "Em 3 meses."})]),
        Resposta(texto="Propus a nota; ela aguarda o Salvar.", chamadas=[]),
        Resposta(texto="Carlos é P1 e tem bolsa demais.", chamadas=[]),
    ]


def test_gravar_grava_as_quatro_perguntas_sem_tocar_na_kb(raiz, tmp_path):
    pasta = tmp_path / "ensaio"
    linhas = gravar_ensaio.gravar(["carlos-almeida"], LLMFalsa(_roteiro_de_um_cliente()), pasta, raiz)

    perguntas = gravar_ensaio.perguntas(contexto.kb_completa("carlos-almeida", raiz))
    assert [x["pergunta"] for x in linhas] == perguntas
    assert all(x["segundos"] >= 0 and x["erro"] is None for x in linhas)
    assert linhas[1]["saida"]["simulacoes"] and linhas[2]["saida"]["nota_proposta"]["titulo"] == "Revisão"
    e = Ensaio(pasta)
    for p in perguntas:  # chave normalizada: o clique na sugestão da tela encontra a gravada
        assert e.buscar("carlos-almeida", p)["resposta"] == next(x for x in linhas if x["pergunta"] == p)["saida"]["resposta"]
    assert kb.ler_anotacoes("carlos-almeida", raiz) == []  # propor_nota só propõe
    assert chave_pergunta(perguntas[0]) == 'como explico ao cliente o alerta "risco fora do perfil"'


def test_gravar_segue_quando_uma_pergunta_falha(raiz, tmp_path):
    class Falha(Exception):
        pass

    class LLMQueFalha(LLMFalsa):
        def completar(self, mensagens, ferramentas):
            if not self.roteiro:
                raise Falha("rede")
            return super().completar(mensagens, ferramentas)

    roteiro = _roteiro_de_um_cliente()[:5]  # a pergunta livre fica sem resposta
    linhas = gravar_ensaio.gravar(["carlos-almeida"], LLMQueFalha(roteiro), tmp_path / "ensaio", raiz)
    assert [x["erro"] for x in linhas] == [None, None, None, "llm_indisponivel"]
    assert linhas[-1]["saida"] is None


@pytest.mark.skipif(not gravar_ensaio.PASTA_ENSAIO.is_dir(), reason="ensaio real ainda não gravado")
def test_ensaio_real_cobre_o_roteiro_de_cada_cliente():
    """O ensaio gravado responde às sugestões atuais da tela (se os alertas ou os textos mudarem, regravar)."""
    e = Ensaio(gravar_ensaio.PASTA_ENSAIO)
    for cid in kb.ids_clientes():
        for p in gravar_ensaio.perguntas(contexto.kb_completa(cid)):
            g = e.buscar(cid, p)
            assert g is not None, (cid, p)
            assert g["origem"] == "openai" and g["numeros_sem_fonte"] == [], (cid, p)
            if p.startswith("E se"):
                assert g["simulacoes"] and gravar_ensaio.FRASE_CVM in g["resposta"], (cid, p)
            if p.startswith("Anote"):
                assert g["nota_proposta"], (cid, p)
    assert kb.ids_clientes() and all(kb.ler_anotacoes(cid) == [] for cid in kb.ids_clientes())  # sem notas de teste


def test_main_sem_chave_sai_com_2(monkeypatch, capsys):
    monkeypatch.setattr(gravar_ensaio.llm, "carregar_env", lambda: None)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    assert gravar_ensaio.main([]) == 2
    assert "OPENAI_API_KEY" in capsys.readouterr().err


def test_main_recusa_cliente_fora_da_kb_antes_de_chamar_a_llm(monkeypatch, capsys):
    monkeypatch.setattr(gravar_ensaio.llm, "carregar_env", lambda: None)
    monkeypatch.setenv("OPENAI_API_KEY", "sk-teste")
    monkeypatch.setattr(gravar_ensaio, "gravar", lambda *a, **k: pytest.fail("não devia gravar"))
    assert gravar_ensaio.main(["--cliente", "ninguem"]) == 2
    assert "ninguem" in capsys.readouterr().err
