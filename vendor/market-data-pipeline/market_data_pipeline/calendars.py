"""Calendário de pregões esperados por ativo (SPEC §8.2, ADR 0011)."""

from __future__ import annotations

from datetime import date
from functools import lru_cache

import exchange_calendars as xcals
import pandas as pd

B3_SUFFIX = ".SA"


def is_approximate_calendar(ticker: str) -> bool:
    """Só o calendário da B3 é exato; os demais mercados usam seg-sex."""
    return not ticker.upper().endswith(B3_SUFFIX)


@lru_cache(maxsize=8)
def _b3_calendar(first_year: int, last_year: int) -> xcals.ExchangeCalendar:
    # A biblioteca recusa datas fora das sessões do calendário; a folga de um ano evita isso nas bordas.
    return xcals.get_calendar("BVMF", start=f"{first_year - 1}-01-01", end=f"{last_year + 1}-12-31")


def expected_sessions(ticker: str, start: str | date, end: str | date) -> pd.DatetimeIndex:
    """Pregões esperados em [start, end]: B3 oficial para `.SA`, seg-sex para os demais."""
    s = pd.Timestamp(start).normalize()
    e = pd.Timestamp(end).normalize()
    if s > e:
        return pd.DatetimeIndex([], name="date", dtype="datetime64[ns]")
    if is_approximate_calendar(ticker):
        sessions = pd.bdate_range(s, e)
    else:
        sessions = _b3_calendar(s.year, e.year).sessions_in_range(s, e)
    return pd.DatetimeIndex(sessions.normalize(), name="date", freq=None).as_unit("ns")
