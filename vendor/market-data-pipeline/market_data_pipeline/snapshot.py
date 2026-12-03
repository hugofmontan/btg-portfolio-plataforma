"""Snapshot versionado de preços por ticker (SPEC §6.4, ADRs 0008 e 0009, docs/snapshot_model.md)."""

from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pandas as pd

FORMAT_VERSION = 1
COLUMNS = ["close", "adj_close", "dividends"]


@dataclass(frozen=True)
class SnapshotEntry:
    """Procedência de um ticker no manifest.json."""

    source: str
    collected_at: str
    covered_start: str
    covered_end: str
    first_date: str
    last_date: str
    rows: int
    currency: str
    price_field: str

    def covers(self, start: date, end: date) -> bool:
        return date.fromisoformat(self.covered_start) <= start and date.fromisoformat(self.covered_end) >= end


def _collection_day(collected_at: str) -> date:
    try:
        ts = pd.Timestamp(collected_at)
    except ValueError:
        return datetime.now(timezone.utc).date()
    if ts.tzinfo is not None:
        ts = ts.tz_convert("UTC")
    return ts.date()


def _write_atomic(path: Path, text: str) -> None:
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)


class Snapshot:
    """Leitura e escrita de `snapshot/`: um CSV por ticker e o manifest com o período coberto."""

    def __init__(self, root: str | Path):
        self.root = Path(root)
        self._entries: dict[str, SnapshotEntry] = {}
        if self.manifest_path.exists():
            raw = json.loads(self.manifest_path.read_text(encoding="utf-8"))
            self._entries = {t: SnapshotEntry(**e) for t, e in raw.get("tickers", {}).items()}

    @property
    def manifest_path(self) -> Path:
        return self.root / "manifest.json"

    def _csv_path(self, ticker: str) -> Path:
        return self.root / "precos" / f"{ticker}.csv"

    def entry(self, ticker: str) -> SnapshotEntry | None:
        return self._entries.get(ticker)

    def covers(self, ticker: str, start: date, end: date) -> bool:
        e = self.entry(ticker)
        return e is not None and e.covers(start, end) and self._csv_path(ticker).exists()

    def read(self, ticker: str) -> pd.DataFrame | None:
        path = self._csv_path(ticker)
        if self.entry(ticker) is None or not path.exists():
            return None
        frame = pd.read_csv(path, index_col="date", parse_dates=["date"])
        frame.index = pd.DatetimeIndex(frame.index, name="date").as_unit("ns")
        return frame[COLUMNS].astype(float)

    def fetch_range(self, tickers: list[str], start: date, end: date) -> tuple[date, date]:
        """Intervalo único pedido ao provedor: união do pedido com o que já está salvo (ADR 0009)."""
        lo, hi = start, end
        for t in tickers:
            e = self.entry(t)
            if e is None:
                continue
            lo = min(lo, date.fromisoformat(e.covered_start))
            hi = max(hi, date.fromisoformat(e.covered_end))
        return lo, hi

    def store(
        self,
        ticker: str,
        frame: pd.DataFrame,
        fetched_start: date,
        fetched_end: date,
        *,
        source: str,
        collected_at: str,
        currency: str | None,
        price_field: str,
    ) -> bool:
        """Substitui o arquivo inteiro do ticker; devolve False se isso encolheria o snapshot."""
        new = frame[COLUMNS].astype(float).sort_index()
        new.index = pd.DatetimeIndex(new.index, name="date").normalize()
        new = new[~new.index.duplicated(keep="last")]
        if new.empty:
            return False

        first, last = new.index[0].date(), new.index[-1].date()
        old = self.entry(ticker)
        covered_start, covered_end = fetched_start, fetched_end
        if old is not None:
            if first > date.fromisoformat(old.first_date) or last < date.fromisoformat(old.last_date):
                return False
            covered_start = min(covered_start, date.fromisoformat(old.covered_start))
            covered_end = max(covered_end, date.fromisoformat(old.covered_end))
        # O pregão do dia da coleta pode não estar fechado.
        covered_end = min(covered_end, _collection_day(collected_at) - timedelta(days=1))

        csv_path = self._csv_path(ticker)
        csv_path.parent.mkdir(parents=True, exist_ok=True)
        out = new.copy()
        out.index = out.index.strftime("%Y-%m-%d")
        out.index.name = "date"
        _write_atomic(csv_path, out.to_csv(float_format="%.6f", lineterminator="\n"))

        self._entries[ticker] = SnapshotEntry(
            source=source,
            collected_at=collected_at,
            covered_start=covered_start.isoformat(),
            covered_end=covered_end.isoformat(),
            first_date=first.isoformat(),
            last_date=last.isoformat(),
            rows=len(out),
            currency=currency or "UNKNOWN",
            price_field=price_field,
        )
        self._write_manifest()
        return True

    def _write_manifest(self) -> None:
        payload = {
            "format_version": FORMAT_VERSION,
            "tickers": {t: asdict(self._entries[t]) for t in sorted(self._entries)},
        }
        self.root.mkdir(parents=True, exist_ok=True)
        _write_atomic(self.manifest_path, json.dumps(payload, indent=2, ensure_ascii=False) + "\n")
