"""Gera o gráfico final e a evidência oficial sem rede.

    python -m otimizador                 # grava em outputs/ (ignorado pelo git)
    python -m otimizador --saida docs    # regenera docs/figures e docs/evidence versionados
"""

from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib
import pandas as pd

matplotlib.use("Agg")

from otimizador import (  # noqa: E402
    FIM_JANELA,
    INICIO_JANELA,
    carregar_base,
    estabilidade,
    grafico_final,
    nuvem_aleatoria,
    otimizar,
    tabela_comparativa,
)
from otimizador.grafico import _salvar_figura  # noqa: E402
from risk_return import TRADING_DAYS_PER_YEAR, analyze  # noqa: E402

MODULE_ROOT = Path(__file__).resolve().parents[1]


def _pct(valor: float, casas: int = 2) -> str:
    return f"{valor * 100:.{casas}f}%".replace(".", ",")


def _num(valor: float, casas: int = 3) -> str:
    return f"{valor:.{casas}f}".replace(".", ",")


def _pp(valor: float, casas: int = 2) -> str:
    sinal = "+" if valor > 0 else ("−" if valor < 0 else "")
    return f"{sinal}{abs(valor):.{casas}f}".replace(".", ",")


def evidencia_markdown(
    *,
    rf: float,
    n_retornos: int,
    data_inicio: str,
    data_fim: str,
    tabela: pd.DataFrame,
    fronteira: pd.DataFrame,
    tab_estabilidade: pd.DataFrame,
) -> str:
    """Monta `resultados_oficiais.md` sem carimbo de data (mesmo dado → mesmo arquivo)."""
    linhas = [
        "# Resultados oficiais — Otimizador de Carteira com Fronteira Eficiente",
        "",
        "- Base: `data/base_dados_inteli.xlsx` (aba `Valores`, dados Bloomberg fornecidos pelo parceiro)",
        f"- Janela de retornos: {data_inicio} a {data_fim} ({n_retornos} retornos diários, só pregões da B3)",
        "- Anualização: retorno esperado = média × 252; covariância = amostral × 252 (ADR 0001)",
        f"- Taxa livre de risco (`r_f`): média do CDI diário × 252 = {_pct(rf, 2)} a.a.",
        "- Gerado por `python -m otimizador --saida docs`. Não edite à mão.",
        "",
        "## Tabela comparativa",
        "",
        "| Item | Variância mínima | Máximo Sharpe | Pesos iguais |",
        "|---|---:|---:|---:|",
    ]
    for item, row in tabela.iterrows():
        if item == "Sharpe":
            vals = [_num(float(row[c]), 3) for c in tabela.columns]
        else:
            vals = [_pct(float(row[c]), 2) for c in tabela.columns]
        linhas.append(f"| {item} | {vals[0]} | {vals[1]} | {vals[2]} |")

    ativos = [c for c in fronteira.columns if c not in ("retorno_alvo", "retorno", "volatilidade", "sharpe")]
    indices = list(range(0, len(fronteira), 7))
    if indices[-1] != len(fronteira) - 1:
        indices.append(len(fronteira) - 1)

    linhas += [
        "",
        "## Fronteira Eficiente resumida (a cada 7 pontos, mais o último)",
        "",
        "| Ponto | Retorno alvo | Retorno | Volatilidade | Sharpe | " + " | ".join(ativos) + " |",
        "|---:|---:|---:|---:|---:|" + "---:|" * len(ativos),
    ]
    for idx in indices:
        row = fronteira.iloc[idx]
        pesos_txt = " | ".join(_pct(float(row[a]), 2) for a in ativos)
        linhas.append(
            f"| {idx + 1} | {_pct(float(row['retorno_alvo']), 2)} | {_pct(float(row['retorno']), 2)} | "
            f"{_pct(float(row['volatilidade']), 2)} | {_num(float(row['sharpe']), 3)} | {pesos_txt} |"
        )

    col_est = list(tab_estabilidade.columns)
    linhas += [
        "",
        "## Estabilidade dos pesos entre duas janelas (2015–2020 × 2021–2026)",
        "",
        "| Classe | " + " | ".join(col_est) + " |",
        "|---|" + "---:|" * len(col_est),
    ]
    for classe, row in tab_estabilidade.iterrows():
        celulas = []
        for col in col_est:
            val = float(row[col])
            celulas.append(_pp(val, 2) if "(p.p.)" in col else _pct(val, 2))
        linhas.append(f"| {classe} | " + " | ".join(celulas) + " |")

    return "\n".join(linhas) + "\n"


def gerar_saida(out: Path) -> list[Path]:
    """Executa o fluxo completo e grava figura e evidência dentro de `out`."""
    base = carregar_base()
    analise = analyze(base.retornos)
    rf = float(base.cdi.mean() * TRADING_DAYS_PER_YEAR)
    resultado = otimizar(analise.expected_returns, analise.covariance, rf)
    nuvem = nuvem_aleatoria(analise.expected_returns, analise.covariance, rf)
    tabela = tabela_comparativa(resultado)
    tab_est = estabilidade(base)

    fig_path = _salvar_figura(
        grafico_final(resultado, nuvem, janela=(INICIO_JANELA, FIM_JANELA)),
        out / "figures" / "grafico_final.png",
    )
    ev_path = out / "evidence" / "resultados_oficiais.md"
    ev_path.parent.mkdir(parents=True, exist_ok=True)
    conteudo = evidencia_markdown(
        rf=rf,
        n_retornos=len(base.retornos),
        data_inicio=f"{base.retornos.index[0]:%d/%m/%Y}",
        data_fim=f"{base.retornos.index[-1]:%d/%m/%Y}",
        tabela=tabela,
        fronteira=resultado.fronteira,
        tab_estabilidade=tab_est,
    )
    ev_path.write_text(conteudo, encoding="utf-8", newline="\n")
    return [fig_path, ev_path]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m otimizador", description=__doc__.splitlines()[0])
    parser.add_argument(
        "--saida",
        default="outputs",
        help="pasta de saída relativa ao módulo (padrão: outputs)",
    )
    args = parser.parse_args(argv)
    destino = Path(args.saida)
    out = destino if destino.is_absolute() else MODULE_ROOT / destino
    for path in gerar_saida(out):
        try:
            print(path.relative_to(MODULE_ROOT).as_posix())
        except ValueError:
            print(path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
