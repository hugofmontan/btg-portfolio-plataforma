"""Gera figuras e evidências da carteira oficial a partir do snapshot do Coletor, sem rede.

    python -m risk_return                 # grava em outputs/ (ignorado pelo git)
    python -m risk_return --saida docs    # regenera docs/figures e docs/evidence versionados
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

from market_data_pipeline import compute_daily_returns  # noqa: E402
from market_data_pipeline.config import (  # noqa: E402
    OFFICIAL_TEST_END,
    OFFICIAL_TEST_START,
    OFFICIAL_TICKERS,
    PipelineConfig,
)

from risk_return import (  # noqa: E402
    analyze,
    metrics_markdown,
    plot_correlation_heatmap,
    plot_return_histograms,
    plot_risk_return,
    save_figure,
)

MODULE_ROOT = Path(__file__).resolve().parents[1]


def official_returns():
    """Retornos oficiais do grupo, lidos do snapshot versionado do Coletor (nunca da rede)."""
    return compute_daily_returns(
        OFFICIAL_TICKERS, OFFICIAL_TEST_START, OFFICIAL_TEST_END, source="snapshot"
    ).returns


def snapshot_source() -> str:
    """Descrição da origem dos dados, com a data da coleta registrada no manifest."""
    manifest = json.loads((Path(PipelineConfig().snapshot_dir) / "manifest.json").read_text(encoding="utf-8"))
    collected = sorted({t["collected_at"][:10] for t in manifest["tickers"].values()})
    return (
        "snapshot versionado do Coletor (Sprint 1), Adj Close via yfinance, "
        f"coletado em {', '.join(collected)}; tickers {', '.join(OFFICIAL_TICKERS)}"
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m risk_return", description=__doc__.splitlines()[0])
    parser.add_argument("--saida", default="outputs", help="pasta de saída relativa ao módulo (padrão: outputs)")
    args = parser.parse_args(argv)
    out = MODULE_ROOT / args.saida

    returns = official_returns()
    analysis = analyze(returns)
    written = [
        save_figure(plot_return_histograms(returns), out / "figures" / "histogramas_retornos.png"),
        save_figure(plot_correlation_heatmap(analysis.correlation), out / "figures" / "heatmap_correlacao.png"),
        save_figure(plot_risk_return(analysis.table), out / "figures" / "risco_retorno.png"),
    ]
    evidence = out / "evidence" / "metricas_oficiais.md"
    evidence.parent.mkdir(parents=True, exist_ok=True)
    evidence.write_text(metrics_markdown(analysis, source=snapshot_source()), encoding="utf-8")
    written.append(evidence)
    for path in written:
        print(path.relative_to(MODULE_ROOT))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
