import pytest

from demo_clientes.ensaio import Ensaio, chave_pergunta

def test_chave_normaliza():
    assert chave_pergunta("  Como EXPLICO a carteira?? ") == chave_pergunta("como explico a carteira")

def test_grava_e_busca(tmp_path):
    e = Ensaio(tmp_path)
    e.gravar("c1", "Oi?", {"resposta": "olá"})
    assert e.buscar("c1", "oi") == {"resposta": "olá"} and e.buscar("c1", "outra") is None


@pytest.mark.parametrize("conteudo", [
    "{corrompido".encode("utf-8"),            # gravação interrompida
    b'["nao", "e", "objeto"]',                 # JSON válido que não é {pergunta: resposta}
    b'{"oi": "texto em vez de resposta"}',     # resposta gravada fora do formato
    b"\xff\xfe\x00 nao e utf-8",               # bytes que nem decodificam
])
def test_arquivo_corrompido_vira_ensaio_vazio(tmp_path, conteudo):
    (tmp_path / "c1.json").write_bytes(conteudo)
    e = Ensaio(tmp_path)
    assert e.buscar("c1", "oi") is None                   # sem exceção: o chat segue para a LLM ou o erro limpo
    e.gravar("c1", "Oi?", {"resposta": "nova"})           # o modo gravar recupera o arquivo
    assert e.buscar("c1", "oi") == {"resposta": "nova"}


def test_arquivo_ausente_e_id_invalido(tmp_path):
    e = Ensaio(tmp_path / "nao-existe")
    assert e.buscar("c1", "oi") is None and e.buscar("../fora", "oi") is None
