"""A linha de comando gera a figura e os resultados oficiais; a evidência versionada bate."""

from pathlib import Path

from montecarlo.__main__ import main

DOCS = Path(__file__).resolve().parents[2] / "docs"


def _sem_tempo(texto: str) -> str:
    return "\n".join(l for l in texto.splitlines() if "Tempo da simulação" not in l)


def test_cli_gera_figura_e_resultados(tmp_path):
    assert main(["--saida", str(tmp_path)]) == 0
    assert (tmp_path / "figures" / "nuvem.png").stat().st_size > 10_000
    texto = (tmp_path / "evidence" / "resultados_oficiais.md").read_text(encoding="utf-8")
    assert "0,6664" in texto and "2.928" in texto and "9,68%" in texto and "Janela completa" in texto
    assert "0,5474" in texto and "piso de 5%" in texto and "| P5 |" in texto and "(FIA)" in texto
    # tabela de amplitude com piso (pesos no piso) e a segunda tabela sem piso (ADR 0007)
    assert "Pesos no piso" in texto and "sem piso" in texto and "0,5518" in texto
    # revisão 26/11/2026: 12 séries, IHFA e IRF-M de volta, IDA IPCA com gross-up, IDA DI no ótimo
    assert "12 séries" in texto and "| IHFA |" in texto and "| IRF-M |" in texto and "÷ 0,85" in texto
    assert "IDA DI 89,7%" in texto and "1,2960" in texto and "FOF" not in texto
    assert "não chega" in texto  # o melhor ativo isolado (IDA DI, Sharpe 1,08) está acima da nuvem


def test_evidencia_versionada_bate(tmp_path):
    main(["--saida", str(tmp_path)])
    gerado = (tmp_path / "evidence" / "resultados_oficiais.md").read_text(encoding="utf-8")
    versionado = (DOCS / "evidence" / "resultados_oficiais.md").read_text(encoding="utf-8")
    assert _sem_tempo(gerado) == _sem_tempo(versionado)
    assert (DOCS / "figures" / "nuvem.png").is_file()
