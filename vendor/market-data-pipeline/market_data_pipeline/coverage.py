"""Cobertura: motivo de cada dado faltante, por data e por ativo (SPEC §6.2 e §8.6, ADR 0010)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

import numpy as np
import pandas as pd

from market_data_pipeline.calendars import is_approximate_calendar

COVERAGE_COLUMNS = ["date", "ticker", "status", "detail"]
SUMMARY_COLUMNS = ["ticker", "status", "start", "end", "days"]
APPROXIMATE_NOTE = "calendário aproximado (seg-sex)"


@dataclass(frozen=True)
class Availability:
    """Até onde existem dados de um ticker e por que o restante falta.

    `covered_start`/`covered_end` delimitam o período obtido com sucesso (do provedor ou do
    snapshot). Fora dele, a data é `sem_rede` se `offline`, senão `falha_provedor`, e `detail`
    explica o caso.
    """

    origin: str | None = None  # "provedor", "snapshot" ou None quando não há dados
    covered_start: date | None = None
    covered_end: date | None = None
    offline: bool = False
    detail: str = ""

    def covers(self, day: date) -> bool:
        return (
            self.covered_start is not None
            and self.covered_end is not None
            and self.covered_start <= day <= self.covered_end
        )

    def covers_range(self, start: date, end: date) -> bool:
        return self.covers(start) and self.covers(end)


def complete_index(
    expected: dict[str, pd.DatetimeIndex],
    valid_returns: dict[str, pd.Series],
    start: date,
    end: date,
) -> pd.DatetimeIndex:
    """União dos pregões esperados de todos os ativos com as datas que têm retorno válido."""
    days: set[pd.Timestamp] = set()
    for sessions in expected.values():
        days.update(sessions)
    for r in valid_returns.values():
        days.update(d for d in r.index.normalize() if start <= d.date() <= end)
    return pd.DatetimeIndex(sorted(days), name="date").as_unit("ns")


def _missing_status(
    day: pd.Timestamp,
    ticker: str,
    sessions: pd.DatetimeIndex,
    availability: Availability,
    prices: pd.Series | None,
) -> tuple[str, str]:
    """Status 3 a 7 da tabela da §8.6, na ordem, para uma data sem retorno válido."""
    if day not in sessions:
        return "sem_pregao", "não é pregão da B3" if not is_approximate_calendar(ticker) else "não é dia útil"
    if not availability.covers(day.date()):
        if availability.offline:
            return "sem_rede", availability.detail
        return "falha_provedor", availability.detail or "fora do período devolvido pelo provedor"
    if prices is None or prices.empty:
        return "falha_provedor", availability.detail or "o provedor não devolveu dados do ativo"
    if day < prices.index[0]:
        return "falha_provedor", "antes da primeira cotação devolvida pelo provedor"
    if day > prices.index[-1]:
        return "falha_provedor", "depois da última cotação devolvida pelo provedor"
    if day == prices.index[0]:
        return "sem_preco_anterior", "primeira cotação do período: não há preço anterior"
    if day not in prices.index:
        return "lacuna_ativo", "pregão sem cotação do ativo"
    return "lacuna_ativo", "o retorno atravessaria uma lacuna de cotação (§8.3)"


def build_coverage(
    tickers: list[str],
    index: pd.DatetimeIndex,
    expected: dict[str, pd.DatetimeIndex],
    availability: dict[str, Availability],
    prices: dict[str, pd.Series],
    valid_returns: dict[str, pd.Series],
    aligned: pd.DataFrame,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Devolve (`returns_complete`, `coverage`) para todos os ativos pedidos."""
    aligned_dates = set(aligned.index.normalize())
    returns_by_day = {
        t: r.groupby(r.index.normalize()).last() for t, r in valid_returns.items()
    }

    complete = pd.DataFrame(index=index)
    rows: list[tuple[pd.Timestamp, str, str, str]] = []
    for t in tickers:
        r = returns_by_day.get(t, pd.Series(dtype=float))
        sessions = expected[t]
        av = availability.get(t, Availability())
        p = prices.get(t)
        approximate = is_approximate_calendar(t)
        values: list[float] = []
        status_col: list[str] = []
        for day in index:
            if day in r.index:
                values.append(float(r.loc[day]))
                if day in aligned_dates and t in aligned.columns:
                    status, detail = "ok", ""
                else:
                    missing = [o for o in aligned.columns if day not in returns_by_day.get(o, ())]
                    status = "removido_alinhamento"
                    detail = "fora da interseção" + (f": sem retorno em {', '.join(missing)}" if missing else "")
            else:
                values.append(np.nan)
                status, detail = _missing_status(day, t, sessions, av, p)
            if approximate and status != "ok":
                detail = f"{detail} ({APPROXIMATE_NOTE})" if detail else APPROXIMATE_NOTE
            status_col.append(status)
            rows.append((day, t, status, detail))
        complete[t] = pd.Series(values, index=index, dtype=float)
        complete[f"{t}_status"] = status_col

    coverage = pd.DataFrame(rows, columns=COVERAGE_COLUMNS)
    coverage["date"] = pd.to_datetime(coverage["date"]).astype("datetime64[ns]")
    return complete, coverage


def summarize_coverage(coverage: pd.DataFrame) -> pd.DataFrame:
    """Agrupa datas consecutivas do mesmo ativo com o mesmo status, exceto `ok`."""
    out: list[tuple[str, str, pd.Timestamp, pd.Timestamp, int]] = []
    for ticker, group in coverage.groupby("ticker", sort=False):
        group = group.sort_values("date", kind="stable")
        run_id = (group["status"] != group["status"].shift()).cumsum()
        for _, run in group.groupby(run_id, sort=True):
            status = run["status"].iloc[0]
            if status == "ok":
                continue
            out.append((ticker, status, run["date"].iloc[0], run["date"].iloc[-1], len(run)))
    return pd.DataFrame(out, columns=SUMMARY_COLUMNS)
