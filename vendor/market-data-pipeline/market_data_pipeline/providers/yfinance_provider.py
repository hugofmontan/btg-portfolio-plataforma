"""Provedor yfinance com normalização de formatos e retentativas."""

from __future__ import annotations

import socket
import time
from datetime import date, datetime, timezone
from typing import Any

import pandas as pd

from market_data_pipeline.config import PipelineConfig
from market_data_pipeline.exceptions import NetworkUnavailableError, ProviderError
from market_data_pipeline.providers.base import PriceProvider, ProviderDownloadResult


def _utcnow_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def normalize_yfinance_frame(
    data: pd.DataFrame | pd.Series,
    tickers: list[str],
    price_field: str = "Adj Close",
) -> dict[str, pd.Series]:
    """Normaliza respostas yfinance (Series, DataFrame simples ou MultiIndex).

    O yfinance pode retornar:
    - Series (1 ticker, 1 campo)
    - DataFrame com colunas OHLCV (1 ticker)
    - DataFrame MultiIndex (campo, ticker) ou (ticker, campo)
    """
    if data is None or (isinstance(data, pd.DataFrame) and data.empty) or (
        isinstance(data, pd.Series) and data.empty
    ):
        return {}

    result: dict[str, pd.Series] = {}

    if isinstance(data, pd.Series):
        ticker = tickers[0] if tickers else "UNKNOWN"
        s = data.copy()
        s.index = pd.to_datetime(s.index).tz_localize(None)
        result[ticker] = s.astype(float)
        return result

    df = data.copy()
    df.index = pd.to_datetime(df.index).tz_localize(None)

    if isinstance(df.columns, pd.MultiIndex):
        # Detectar orientação: nível 0 = campos (Open, High, ...) ou tickers
        level0 = [str(x) for x in df.columns.get_level_values(0).unique()]
        ohlcv_like = {"Open", "High", "Low", "Close", "Adj Close", "Volume"}
        if any(x in ohlcv_like for x in level0):
            # (field, ticker)
            for ticker in tickers:
                try:
                    if price_field in df.columns.get_level_values(0):
                        series = df[price_field][ticker] if ticker in df[price_field].columns else None
                    else:
                        series = None
                except Exception:
                    series = None
                if series is None:
                    # tentar Close como fallback documentado
                    try:
                        series = df["Close"][ticker]
                    except Exception:
                        series = None
                if series is not None:
                    s = series.dropna()
                    if not s.empty:
                        result[ticker] = s.astype(float)
        else:
            # (ticker, field)
            for ticker in tickers:
                if ticker not in df.columns.get_level_values(0):
                    continue
                sub = df[ticker]
                col = price_field if price_field in sub.columns else ("Close" if "Close" in sub.columns else None)
                if col is None:
                    continue
                s = sub[col].dropna()
                if not s.empty:
                    result[ticker] = s.astype(float)
        return result

    # Colunas simples
    cols = [str(c) for c in df.columns]
    if price_field in cols:
        # Pode ser 1 ticker com OHLCV
        if len(tickers) == 1 and set(cols) & {"Open", "High", "Low", "Close", "Adj Close", "Volume"}:
            s = df[price_field].dropna()
            if not s.empty:
                result[tickers[0]] = s.astype(float)
            return result
        # Ou colunas = tickers com auto_adjust já aplicado (só Adj Close flatten)
    # Colunas = tickers (download com auto_adjust / group_by)
    for ticker in tickers:
        if ticker in df.columns:
            s = df[ticker].dropna()
            if isinstance(s, pd.DataFrame):
                col = price_field if price_field in s.columns else ("Close" if "Close" in s.columns else s.columns[0])
                s = s[col]
            s = s.dropna()
            if not s.empty:
                result[ticker] = s.astype(float)
        elif price_field in df.columns and len(tickers) == 1:
            s = df[price_field].dropna()
            if not s.empty:
                result[tickers[0]] = s.astype(float)

    # Última tentativa: se há exatamente as colunas OHLCV
    if not result and price_field in df.columns and len(tickers) >= 1:
        s = df[price_field].dropna()
        if not s.empty:
            result[tickers[0]] = s.astype(float)

    return result


def extract_snapshot_frames(data: pd.DataFrame | None, tickers: list[str]) -> dict[str, pd.DataFrame]:
    """Close, Adj Close e Dividends por ticker, no formato do snapshot (docs/snapshot_model.md).

    Só aceita a resposta MultiIndex (campo, ticker) com os três campos; qualquer outro formato
    devolve vazio e, portanto, nada é gravado no snapshot.
    """
    if not isinstance(data, pd.DataFrame) or data.empty or not isinstance(data.columns, pd.MultiIndex):
        return {}
    fields = set(data.columns.get_level_values(0))
    if not {"Close", "Adj Close", "Dividends"} <= fields:
        return {}

    frames: dict[str, pd.DataFrame] = {}
    for ticker in tickers:
        # Um ticker que falhou pode vir só em alguns campos (todo NaN), sem Dividends.
        if not all(ticker in data[f].columns for f in ("Close", "Adj Close", "Dividends")):
            continue
        frame = pd.DataFrame(
            {
                "close": data["Close"][ticker],
                "adj_close": data["Adj Close"][ticker],
                "dividends": data["Dividends"][ticker].fillna(0.0),
            }
        ).dropna(subset=["close", "adj_close"])
        if frame.empty:
            continue
        frame.index = pd.DatetimeIndex(pd.to_datetime(frame.index).tz_localize(None).normalize(), name="date")
        frames[ticker] = frame.astype(float)
    return frames


class YFinanceProvider(PriceProvider):
    name = "yfinance"
    reachability_host = ("query1.finance.yahoo.com", 443)

    def __init__(self, config: PipelineConfig | None = None):
        self.config = config or PipelineConfig()

    def is_reachable(self) -> bool:
        """Verifica se o Yahoo Finance responde, para separar falta de rede de falha do ticker."""
        try:
            socket.create_connection(self.reachability_host, timeout=5).close()
        except OSError:
            return False
        return True

    def download(
        self,
        tickers: list[str],
        start: date,
        end: date,
    ) -> ProviderDownloadResult:
        try:
            import yfinance as yf
        except ImportError as exc:
            raise ProviderError(
                "Pacote yfinance não instalado. Instale as dependências do backend."
            ) from exc

        collected_at = _utcnow_iso()
        prices: dict[str, pd.Series] = {}
        frames: dict[str, pd.DataFrame] = {}
        failed: dict[str, str] = {}
        currencies: dict[str, str] = {}
        notes: list[str] = []

        # end exclusivo em yfinance: somar 1 dia para incluir end
        end_inclusive = end
        end_download = (pd.Timestamp(end) + pd.Timedelta(days=1)).date()

        last_error: Exception | None = None
        raw: Any = None
        for attempt in range(1, self.config.max_retries + 1):
            try:
                # timeout pode não existir em todas as versões do yfinance
                download_kwargs = dict(
                    tickers=tickers,
                    start=start.isoformat(),
                    end=end_download.isoformat(),
                    auto_adjust=False,  # usamos Adj Close explicitamente
                    actions=True,  # Dividends vai para o snapshot (ADR 0008)
                    progress=False,
                    threads=True,
                    group_by="column",
                )
                try:
                    raw = yf.download(**download_kwargs, timeout=self.config.download_timeout_s)
                except TypeError:
                    raw = yf.download(**download_kwargs)
                last_error = None
                break
            except Exception as exc:  # noqa: BLE001 — retentativa documentada
                last_error = exc
                if attempt < self.config.max_retries:
                    time.sleep(self.config.retry_backoff_s * attempt)

        if last_error is not None and raw is None:
            if not self.is_reachable():
                raise NetworkUnavailableError(
                    f"Sem conexão com o Yahoo Finance: {last_error}",
                    details={"error": str(last_error)},
                )
            raise ProviderError(
                f"Falha ao baixar dados do yfinance após {self.config.max_retries} tentativas: {last_error}",
                details={"error": str(last_error)},
            )

        parsed = normalize_yfinance_frame(raw, tickers, self.config.price_field)
        raw_frames = extract_snapshot_frames(raw, tickers) if self.config.price_field == "Adj Close" else {}

        for ticker in tickers:
            series = parsed.get(ticker)
            if series is None or series.empty:
                failed[ticker] = "Resposta vazia ou ticker sem dados no intervalo."
                continue
            # Filtrar ao intervalo solicitado
            mask = (series.index.date >= start) & (series.index.date <= end)
            series = series.loc[mask]
            if series.empty:
                failed[ticker] = "Sem observações no intervalo após filtro de datas."
                continue
            prices[ticker] = series
            if ticker in raw_frames:
                frame = raw_frames[ticker]
                frames[ticker] = frame.loc[(frame.index.date >= start) & (frame.index.date <= end)]

            # Moeda best-effort (não bloqueia)
            try:
                info = yf.Ticker(ticker).fast_info
                cur = getattr(info, "currency", None) or (info.get("currency") if isinstance(info, dict) else None)
                if cur:
                    currencies[ticker] = str(cur)
            except Exception:
                currencies[ticker] = "BRL" if ticker.endswith(".SA") else "UNKNOWN"

        if not prices and not self.is_reachable():
            raise NetworkUnavailableError(
                "Sem conexão com o Yahoo Finance: nenhum ticker retornou dados.",
                details={"tickers": tickers},
            )

        return ProviderDownloadResult(
            prices=prices,
            frames=frames,
            failed=failed,
            currencies=currencies,
            source="yfinance",
            collected_at=collected_at,
            raw_notes=notes,
        )
