"""Orquestração do pipeline: validação → fonte (snapshot/provedor) → tratamento → métricas → cobertura."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from typing import Any, Sequence, get_args

import pandas as pd

from market_data_pipeline.calendars import expected_sessions
from market_data_pipeline.config import METHODOLOGY_VERSION, PipelineConfig, Source
from market_data_pipeline.coverage import Availability, build_coverage, complete_index
from market_data_pipeline.exceptions import (
    InsufficientDataError,
    NetworkUnavailableError,
    PartialFailureError,
    PipelineError,
    ProviderError,
    ValidationError,
)
from market_data_pipeline.metrics import compute_all_metrics, compute_correlation, drawdown_series
from market_data_pipeline.models import (
    AnalysisMetadata,
    AssetMetrics,
    AssetQuality,
    GapRecord,
    QualityReport,
)
from market_data_pipeline.providers.base import PriceProvider, ProviderDownloadResult
from market_data_pipeline.providers.yfinance_provider import YFinanceProvider
from market_data_pipeline.reports import generate_descriptive_report
from market_data_pipeline.snapshot import COLUMNS as SNAPSHOT_COLUMNS
from market_data_pipeline.snapshot import Snapshot
from market_data_pipeline.treatment import align_returns, compute_valid_daily_returns
from market_data_pipeline.validation import validate_request


@dataclass
class PipelineResult:
    """Resultado completo do pipeline. O núcleo efetivamente devolve DataFrame de retornos."""

    returns: pd.DataFrame
    prices: pd.DataFrame  # séries individuais (podem ter datas distintas; NaN onde ausente)
    individual_returns: dict[str, pd.Series]
    drawdowns: dict[str, pd.Series]
    quality: QualityReport
    metrics: dict[str, AssetMetrics]
    correlation: pd.DataFrame
    report_md: str
    metadata: AnalysisMetadata
    returns_complete: pd.DataFrame = field(default_factory=pd.DataFrame)  # todas as datas + status (§6.2)
    coverage: pd.DataFrame = field(default_factory=pd.DataFrame)  # date/ticker/status/detail (§8.6)
    extras: dict[str, Any] = field(default_factory=dict)

    def preview(self, n: int = 5) -> str:
        return (
            f"shape={self.returns.shape}, "
            f"período={self.quality.effective_start}→{self.quality.effective_end}\n"
            f"{self.returns.head(n)}"
        )


def _empty_prices_frame(treated_prices: dict[str, pd.Series]) -> pd.DataFrame:
    if not treated_prices:
        return pd.DataFrame()
    return pd.DataFrame(treated_prices).sort_index()


def _utcnow_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _slice(series: pd.Series, start: date, end: date) -> pd.Series:
    return series.loc[(series.index.date >= start) & (series.index.date <= end)]


def _default_availability(
    download: ProviderDownloadResult, tickers: list[str], start: date, end: date
) -> dict[str, Availability]:
    """Download injetado: o que veio cobre o pedido; o que não veio é falha do provedor."""
    return {
        t: Availability("provedor", start, end)
        if t in download.prices and not download.prices[t].empty
        else Availability(detail=download.failed.get(t, ""))
        for t in tickers
    }


def _ticker_status(av: Availability, start: date, end: date) -> str:
    return "sem_rede" if av.offline and not av.covers_range(start, end) else "falha_provedor"


def collect_prices(
    provider: PriceProvider,
    tickers: list[str],
    start: date,
    end: date,
    *,
    source: Source = "auto",
    config: PipelineConfig | None = None,
) -> tuple[ProviderDownloadResult, dict[str, Availability]]:
    """Resolve cada ticker entre snapshot e provedor e atualiza o snapshot (SPEC §6.4).

    Devolve os preços já recortados em [start, end], com `source` = provedor | snapshot | misto,
    e a disponibilidade de cada ticker para a camada de cobertura.
    """
    cfg = config or PipelineConfig()
    snap = Snapshot(cfg.snapshot_dir)
    column = "adj_close" if cfg.price_field == "Adj Close" else "close"

    if source == "snapshot":
        to_fetch: list[str] = []
    elif source == "auto":
        to_fetch = [t for t in tickers if not snap.covers(t, start, end)]
    else:
        to_fetch = list(tickers)

    fetch_start, fetch_end = snap.fetch_range(to_fetch, start, end)
    download: ProviderDownloadResult | None = None
    if to_fetch:
        try:
            download = provider.download(to_fetch, fetch_start, fetch_end)
        except NetworkUnavailableError:
            download = None

    prices: dict[str, pd.Series] = {}
    failed: dict[str, str] = {}
    currencies: dict[str, str] = {}
    notes: list[str] = []
    availability: dict[str, Availability] = {}
    origins: set[str] = set()
    snapshot_collected: list[str] = []

    def use_snapshot(t: str, *, offline: bool, detail: str, missing: str) -> None:
        entry, frame = snap.entry(t), snap.read(t)
        if entry is None or frame is None:
            availability[t] = Availability(offline=offline, detail=detail)
            failed[t] = missing
            return
        availability[t] = Availability(
            "snapshot",
            date.fromisoformat(entry.covered_start),
            date.fromisoformat(entry.covered_end),
            offline=offline,
            detail=detail,
        )
        currencies[t] = entry.currency
        series = _slice(frame[column], start, end).rename(t)
        if series.empty:
            failed[t] = "Snapshot sem cotações no período pedido."
            return
        prices[t] = series
        origins.add("snapshot")
        snapshot_collected.append(entry.collected_at)
        notes.append(f"{t}: lido do snapshot (coleta de {entry.collected_at}).")

    for t in tickers:
        if t not in to_fetch:
            offline = source == "snapshot"
            use_snapshot(
                t,
                offline=offline,
                detail="modo offline: data fora do snapshot" if offline else "",
                missing="Ticker ausente do snapshot (modo offline).",
            )
            continue
        if download is None:
            use_snapshot(
                t,
                offline=True,
                detail="sem conexão: data fora do snapshot",
                missing="Sem conexão e ticker ausente do snapshot.",
            )
            continue

        series = download.prices.get(t)
        if series is None or series.empty:
            reason = download.failed.get(t, "Ativo indisponível após download.")
            if snap.entry(t) is not None:
                notes.append(f"{t}: o provedor não devolveu dados ({reason}); usado o snapshot salvo.")
            use_snapshot(t, offline=False, detail=f"o provedor não devolveu o ticker: {reason}", missing=reason)
            continue

        frame = download.frames.get(t)
        if frame is not None and set(SNAPSHOT_COLUMNS) <= set(frame.columns):
            stored = snap.store(
                t,
                frame,
                fetch_start,
                fetch_end,
                source=download.source,
                collected_at=download.collected_at,
                currency=download.currencies.get(t),
                price_field=cfg.price_field,
            )
            if not stored:
                notes.append(
                    f"{t}: o provedor devolveu menos datas que o snapshot salvo; "
                    "o snapshot foi mantido e usado na análise (ADR 0009)."
                )
                use_snapshot(
                    t,
                    offline=False,
                    detail="o provedor devolveu menos que o snapshot salvo",
                    missing="Snapshot ilegível.",
                )
                continue
            # Lido de volta do arquivo gravado: online e offline usam exatamente os mesmos números.
            series = snap.read(t)[column]

        series = _slice(series, start, end).rename(t)
        availability[t] = Availability("provedor", fetch_start, fetch_end)
        if download.currencies.get(t):
            currencies[t] = download.currencies[t]
        if series.empty:
            failed[t] = "Sem observações no intervalo pedido."
            continue
        prices[t] = series
        origins.add("provedor")

    if origins == {"provedor"}:
        result_source = download.source  # type: ignore[union-attr]
    elif origins == {"snapshot"}:
        result_source = "snapshot"
    elif origins:
        result_source = "misto"
    else:
        result_source = download.source if download is not None else "snapshot"

    if "provedor" in origins:
        collected_at = download.collected_at  # type: ignore[union-attr]
    elif snapshot_collected:
        collected_at = min(snapshot_collected)
    else:
        collected_at = download.collected_at if download is not None else _utcnow_iso()

    merged = ProviderDownloadResult(
        prices=prices,
        failed=failed,
        currencies=currencies,
        source=result_source,
        collected_at=collected_at,
        raw_notes=(list(download.raw_notes) if download is not None else []) + notes,
    )
    return merged, availability


def run_from_provider_result(
    download: ProviderDownloadResult,
    tickers: list[str],
    start: date,
    end: date,
    *,
    allow_partial: bool = True,
    config: PipelineConfig | None = None,
    analysis_id: str | None = None,
    parent_analysis_id: str | None = None,
    availability: dict[str, Availability] | None = None,
    provider: str | None = None,
) -> PipelineResult:
    """Executa tratamento, métricas e cobertura a partir de um download já obtido (testável sem rede)."""
    import uuid

    cfg = config or PipelineConfig()
    availability = availability or _default_availability(download, tickers, start, end)
    failed = dict(download.failed)
    available = [t for t in tickers if t in download.prices and not download.prices[t].empty]
    unavailable = [t for t in tickers if t not in available]

    for t in unavailable:
        if t not in failed:
            failed[t] = "Ativo indisponível após download."

    if not available:
        raise InsufficientDataError(
            "Nenhum ativo retornou dados utilizáveis no intervalo solicitado.",
            details={
                "failed": failed,
                "tickers": tickers,
                "coverage": {t: _ticker_status(availability.get(t, Availability()), start, end) for t in tickers},
            },
        )

    if unavailable and not allow_partial:
        raise PartialFailureError(
            "Falha parcial na coleta. Alguns ativos falharam. "
            "Reenvie com allow_partial=true para analisar apenas os disponíveis: "
            f"{', '.join(available)}. Falhos: {', '.join(unavailable)}.",
            failed=unavailable,
            available=available,
        )

    expected = {t: expected_sessions(t, start, end) for t in tickers}

    treated_list = []
    all_gaps: list[GapRecord] = []
    for t in available:
        ta = compute_valid_daily_returns(download.prices[t], t, market_calendar=expected[t])
        ta.quality.currency = download.currencies.get(t)
        treated_list.append(ta)
        all_gaps.extend(ta.gaps)

    # Manter ativos com ao menos 1 retorno válido; o mínimo estrutural
    # (min_observations) aplica-se à amostra alinhada final.
    usable = [t for t in treated_list if t.quality.observations_with_valid_returns >= 1]
    dropped = [t.ticker for t in treated_list if t not in usable]
    for t in dropped:
        failed[t] = "Nenhum retorno diário válido após tratamento de lacunas."
        unavailable.append(t)

    if not usable:
        raise InsufficientDataError(
            "Não há retornos diários válidos suficientes após o tratamento.",
            details={"failed": failed},
        )

    if dropped and not allow_partial and set(dropped) & set(tickers):
        # Se o usuário pediu todos e alguns caíram no tratamento
        still_ok = [t.ticker for t in usable]
        raise PartialFailureError(
            "Após o tratamento, parte dos ativos ficou sem amostra válida. "
            f"Disponíveis: {', '.join(still_ok)}. "
            "Reenvie com allow_partial=true para continuar apenas com estes.",
            failed=sorted(set(unavailable)),
            available=still_ok,
        )

    aligned, removed_dates, coverage = align_returns(usable, min_observations=cfg.min_observations)
    if aligned.empty:
        raise InsufficientDataError(
            "Não há interseção válida de datas de retorno entre os ativos. "
            "Ajuste o período, remova ativos com cobertura incompatível ou use allow_partial.",
            details={
                "available": [t.ticker for t in usable],
                "dates_removed": removed_dates[:50],
            },
        )

    # Preços individuais (outer join — NaN sinaliza ausência; gráficos devem tratar interrupções)
    prices_df = _empty_prices_frame({t.ticker: t.prices for t in usable})
    individual_returns = {t.ticker: t.valid_returns for t in usable}
    drawdowns = {
        t.ticker: drawdown_series(aligned[t.ticker], base=cfg.wealth_base) for t in usable if t.ticker in aligned.columns
    }

    currencies = sorted({c for c in download.currencies.values() if c})
    mixed = len(set(currencies)) > 1

    assets_quality = []
    for t in usable:
        assets_quality.append(t.quality)
    for t in sorted(set(unavailable)):
        assets_quality.append(
            AssetQuality(
                ticker=t,
                observations_raw=0,
                observations_after_dedup=0,
                observations_with_valid_returns=0,
                observations_aligned=0,
                duplicates_removed=0,
                available=False,
                failure_reason=failed.get(t, "indisponível"),
            )
        )

    notes = list(download.raw_notes)
    notes.append(
        "Retornos calculados antes do alinhamento; DataFrame final = interseção de datas comuns."
    )
    notes.append(
        f"Preço utilizado: {cfg.price_field} (ajustado; auto_adjust desligado para evitar ajuste duplicado)."
    )
    notes.append(
        "Lacunas classificadas pelo calendário do próprio ativo: B3 oficial para .SA, "
        "seg-sex aproximado para os demais (SPEC §8.2)."
    )
    if mixed:
        notes.append("Moedas distintas — sem conversão cambial.")

    effective_start = aligned.index.min().date().isoformat()
    effective_end = aligned.index.max().date().isoformat()

    quality = QualityReport(
        requested_start=start.isoformat(),
        requested_end=end.isoformat(),
        effective_start=effective_start,
        effective_end=effective_end,
        requested_tickers=list(tickers),
        available_tickers=[t.ticker for t in usable],
        unavailable_tickers=sorted(set(unavailable)),
        aligned_dates_count=len(aligned),
        dates_removed_by_alignment=removed_dates,
        alignment_coverage_ratio=coverage,
        gaps=all_gaps,
        assets=assets_quality,
        source=download.source,
        collected_at=download.collected_at,
        methodology_version=METHODOLOGY_VERSION,
        notes=notes,
        currencies=currencies,
        mixed_currencies=mixed,
    )

    metrics = compute_all_metrics(aligned, wealth_base=cfg.wealth_base)
    corr = compute_correlation(aligned)
    report_md = generate_descriptive_report(metrics, corr, aligned, quality)

    valid_returns = {t.ticker: t.valid_returns for t in treated_list}
    returns_complete, coverage_rows = build_coverage(
        list(tickers),
        complete_index(expected, valid_returns, start, end),
        expected,
        availability,
        {t.ticker: t.prices for t in treated_list},
        valid_returns,
        aligned,
    )

    aid = analysis_id or str(uuid.uuid4())
    metadata = AnalysisMetadata(
        analysis_id=aid,
        tickers=list(tickers),
        start=start.isoformat(),
        end=end.isoformat(),
        allow_partial=allow_partial,
        provider=provider or download.source,
        source=download.source,
        collected_at=download.collected_at,
        methodology_version=METHODOLOGY_VERSION,
        parent_analysis_id=parent_analysis_id,
        price_field=cfg.price_field,
    )

    return PipelineResult(
        returns=aligned,
        prices=prices_df,
        individual_returns=individual_returns,
        drawdowns=drawdowns,
        quality=quality,
        metrics=metrics,
        correlation=corr,
        report_md=report_md,
        metadata=metadata,
        returns_complete=returns_complete,
        coverage=coverage_rows,
    )


def compute_daily_returns(
    tickers: Sequence[str],
    start: str | date,
    end: str | date,
    *,
    provider: str = "yfinance",
    source: Source = "auto",
    price_provider: PriceProvider | None = None,
    allow_partial: bool = True,
    config: PipelineConfig | None = None,
    download_result: ProviderDownloadResult | None = None,
    analysis_id: str | None = None,
    parent_analysis_id: str | None = None,
) -> PipelineResult:
    """Função pública: tickers + intervalo → DataFrame de retornos diários (via PipelineResult.returns).

    Parameters
    ----------
    tickers :
        Lista de símbolos (ex.: PETR4.SA).
    start, end :
        Intervalo inclusivo ISO ou date.
    provider :
        Nome do provedor (padrão yfinance). Ignorado se price_provider ou download_result forem injetados.
    source :
        auto (snapshot antes da rede), snapshot (nunca usa a rede) ou yfinance (sempre pede ao
        provedor). Sem rede, auto e yfinance usam o que o snapshot tiver (SPEC §6.4).
    price_provider :
        Substitui o YFinanceProvider padrão (provedores falsos nos testes).
    allow_partial :
        Se True (padrão), segue com os ativos disponíveis e registra os demais na cobertura.
        Se False, falha parcial levanta PartialFailureError.
    config :
        Limites, política de preços e local do snapshot.
    download_result :
        Permite injetar fixtures em testes sem rede; o snapshot é ignorado.
    """
    cfg = config or PipelineConfig()
    norms, d_start, d_end = validate_request(tickers, start, end, cfg)
    if source not in get_args(Source):
        raise ValidationError(
            f"Fonte inválida '{source}'. Use auto, snapshot ou yfinance.", details={"source": source}
        )

    common = dict(
        allow_partial=allow_partial,
        config=cfg,
        analysis_id=analysis_id,
        parent_analysis_id=parent_analysis_id,
    )
    if download_result is not None:
        return run_from_provider_result(download_result, norms, d_start, d_end, **common)

    if price_provider is None:
        if provider != "yfinance":
            raise ProviderError(f"Provedor não suportado: {provider}")
        price_provider = YFinanceProvider(cfg)

    result, availability = collect_prices(price_provider, norms, d_start, d_end, source=source, config=cfg)
    return run_from_provider_result(
        result, norms, d_start, d_end, availability=availability, provider=price_provider.name, **common
    )
