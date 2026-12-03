"""Log de tokens (`logs/tokens.jsonl`) e o resumo `python -m demo_clientes.uso`."""

import json

from demo_clientes import uso


def _evento(**extra):
    base = {"cliente": "carlos-almeida", "conversa_id": "c1", "api": "responses", "tarefa": "chat", "modelo": "gpt-x",
            "rodada": 0, "tokens_entrada": 1000, "tokens_cache": 600, "tokens_saida": 50, "latencia_ms": 900}
    return {**base, **extra}


def test_registrar_acrescenta_linha_com_todos_os_campos(tmp_path):
    arquivo = tmp_path / "logs" / "tokens.jsonl"
    e = uso.registrar(_evento(), arquivo)
    uso.registrar(_evento(rodada=1, tokens_cache=0), arquivo)
    linhas = [json.loads(l) for l in arquivo.read_text(encoding="utf-8").splitlines()]
    assert len(linhas) == 2 and set(linhas[0]) == set(uso.CAMPOS) and linhas[0]["ts"].startswith("20")
    assert e["ts"] == linhas[0]["ts"] and linhas[1]["rodada"] == 1
    assert uso.ler(arquivo) == linhas


def test_registrar_usa_o_arquivo_padrao_e_cria_a_pasta():
    uso.registrar(_evento())            # ARQUIVO_LOG apontado para tmp pelo conftest
    assert uso.ARQUIVO_LOG.is_file() and len(uso.ler()) == 1


def test_resumir_por_cliente_e_dia():
    eventos = [
        {**_evento(), "ts": "2026-11-26T10:00:00"},
        {**_evento(tokens_entrada=3000, tokens_cache=1200, tokens_saida=100), "ts": "2026-11-26T11:00:00"},
        {**_evento(cliente="marina-teles", tokens_cache=0), "ts": "2026-11-26T12:00:00"},
        {**_evento(), "ts": "2026-11-27T09:00:00"},
    ]
    r = uso.resumir(eventos)
    assert [(x["cliente"], x["dia"]) for x in r] == [("carlos-almeida", "2026-11-26"), ("carlos-almeida", "2026-11-27"),
                                                      ("marina-teles", "2026-11-26")]
    c = r[0]
    assert c["chamadas"] == 2 and c["tokens_entrada"] == 4000 and c["tokens_cache"] == 1800 and c["tokens_saida"] == 150
    assert abs(c["fracao_cache"] - 0.45) < 1e-9


def test_main_imprime_tabela(tmp_path, capsys):
    arquivo = tmp_path / "t.jsonl"
    uso.registrar(_evento(), arquivo)
    assert uso.main(["--arquivo", str(arquivo)]) == 0
    saida = capsys.readouterr().out
    assert "carlos-almeida" in saida and "60%" in saida
    assert uso.main(["--arquivo", str(tmp_path / "nao-existe.jsonl")]) == 0
    assert "vazio" in capsys.readouterr().out.lower()
