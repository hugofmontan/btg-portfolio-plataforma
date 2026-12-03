"""Fixtures compartilhadas: μ, Σ e r_f sintéticos pequenos."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest


@pytest.fixture
def mu3() -> pd.Series:
    return pd.Series({"A": 0.10, "B": 0.15, "C": 0.08})


@pytest.fixture
def cov3() -> pd.DataFrame:
    s = np.array([0.10, 0.20, 0.05])
    corr = np.array([[1.0, 0.3, 0.1], [0.3, 1.0, 0.0], [0.1, 0.0, 1.0]])
    cov = np.outer(s, s) * corr
    return pd.DataFrame(cov, index=["A", "B", "C"], columns=["A", "B", "C"])


@pytest.fixture
def rf3() -> float:
    return 0.06
