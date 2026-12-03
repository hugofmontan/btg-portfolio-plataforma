"""Configuração do pipeline e defaults oficiais do grupo."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from datetime import date, timedelta
from pathlib import Path
from typing import Literal

METHODOLOGY_VERSION = "1.0.0"

# Carteira oficial do Grupo 4 (ver config/ativos_oficiais.yaml e SPEC §2.3).
OFFICIAL_TICKERS: list[str] = [
    "PETR4.SA",
    "VALE3.SA",
    "ITUB4.SA",
    "WEGE3.SA",
    "ABEV3.SA",
]

# Alias mantido para compatibilidade; aponta para a lista oficial.
PROVISIONAL_TICKERS: list[str] = OFFICIAL_TICKERS

OFFICIAL_TEST_START = "2024-01-02"
OFFICIAL_TEST_END = "2025-12-31"

PriceField = Literal["Adj Close", "Close"]
Source = Literal["auto", "snapshot", "yfinance"]

ARTIFACT_ROOT = Path(__file__).resolve().parents[2]


def _default_snapshot_dir() -> str:
    return os.environ.get("MARKET_DATA_SNAPSHOT_DIR") or str(ARTIFACT_ROOT / "snapshot")


@dataclass
class PipelineConfig:
    """Parâmetros operacionais e de política do pipeline.

    Decisões principais:
    - price_field="Adj Close": preços já ajustados por dividendos/splits no Yahoo;
      evita aplicar um segundo fator de ajuste (ajuste duplicado).
    - max_tickers=30: limite razoável para análise exploratória local.
    - download_timeout_s / max_retries: resiliência a falhas transitórias do provedor.
    - snapshot_dir: snapshot versionado de preços (SPEC §6.4); padrão MARKET_DATA_SNAPSHOT_DIR
      ou snapshot/ na raiz do artefato.
    """

    price_field: PriceField = "Adj Close"
    max_tickers: int = 30
    download_timeout_s: float = 60.0
    max_retries: int = 3
    retry_backoff_s: float = 1.5
    max_history_years: int = 40
    wealth_base: float = 1.0
    business_days_per_year: int = 252
    min_observations: int = 2
    data_dir: str = "data/analyses"
    provider_name: str = "yfinance"
    snapshot_dir: str = field(default_factory=_default_snapshot_dir)


def default_start_end(years: int = 2) -> tuple[date, date]:
    """Período inicial sugerido na interface (~2 anos)."""
    end = date.today()
    start = end - timedelta(days=365 * years)
    return start, end
