"""IMA-specific value types.

The internal models approach works on P&L vectors, not on sensitivities, so its inputs differ from
the standardised approach's `Sensitivity` records.
This module is self-contained on purpose: it imports nothing from the rest of `frtb_engine`.

Sign convention everywhere in `ima`: P&L is positive for a gain, and every risk measure
(VaR, ES, SES, DRC) is reported as a positive loss number.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

import numpy as np


class Zone(str, Enum):
    """Traffic-light zone, used both for backtesting (MAR32.8) and for the PLA test (MAR32.42)."""

    GREEN = "green"
    AMBER = "amber"
    RED = "red"


class BroadRiskClass(str, Enum):
    """The five broad regulatory risk classes of the constrained ES (MAR33.14)."""

    INTEREST_RATE = "interest rate"
    CREDIT_SPREAD = "credit spread"
    EQUITY = "equity"
    FX = "fx"
    COMMODITY = "commodity"


@dataclass(frozen=True)
class RiskFactor:
    """One risk factor of the ES model.

    `category` is a key of `es.LH_BY_CATEGORY` (MAR33.12 Table 2).
    `liquidity_horizon` is the horizon actually used, in days: the table value, or a longer desk
    choice, or the capped value for a short-dated instrument; it is always one of 10, 20, 40, 60, 120.
    Build instances with `es.make_risk_factor`, which applies those rules.
    """

    name: str
    category: str
    risk_class: BroadRiskClass
    liquidity_horizon: int
    modellable: bool = True


@dataclass(frozen=True, eq=False)
class FactorPnL:
    """Scenario P&L attributed to risk factors: `pnl[s, f]` is the P&L of scenario s from factor f.

    Rows are scenarios in chronological order (for historical simulation, one row per overlapping
    10-day window); columns line up with `factors`.
    The P&L of a subset of factors is the row sum over that subset.
    That additivity is exact for a sensitivity-based (linear) P&L and an approximation otherwise:
    a full-revaluation engine should instead reprice with only the subset shocked (MAR33.4(4)) and
    pass the resulting vectors to `es.cascade_from_level_pnl`.
    """

    factors: tuple[RiskFactor, ...]
    pnl: np.ndarray

    def __post_init__(self) -> None:
        arr = np.asarray(self.pnl, dtype=float)
        if arr.ndim != 2 or arr.shape[1] != len(self.factors):
            raise ValueError(f"pnl must have shape (n_scenarios, {len(self.factors)}), got {arr.shape}")
        if arr.shape[0] == 0:
            raise ValueError("pnl has no scenarios")
        if not np.isfinite(arr).all():
            raise ValueError("pnl contains NaN or infinite values")
        object.__setattr__(self, "pnl", arr)

    @property
    def n_scenarios(self) -> int:
        return int(self.pnl.shape[0])

    def total(self) -> np.ndarray:
        """Portfolio P&L per scenario with every factor shocked."""
        return self.pnl.sum(axis=1)

    def subset_total(self, keep: list[bool] | np.ndarray) -> np.ndarray:
        """P&L per scenario with only the flagged factors shocked; zeros when none is flagged."""
        mask = np.asarray(keep, dtype=bool)
        if mask.shape != (len(self.factors),):
            raise ValueError("mask length must equal the number of factors")
        return self.pnl[:, mask].sum(axis=1)

    def select(self, keep: list[bool] | np.ndarray) -> FactorPnL:
        """A new FactorPnL restricted to the flagged factors (must keep at least one)."""
        mask = np.asarray(keep, dtype=bool)
        if mask.shape != (len(self.factors),):
            raise ValueError("mask length must equal the number of factors")
        if not mask.any():
            raise ValueError("selection keeps no factor")
        kept = tuple(f for f, m in zip(self.factors, mask, strict=True) if m)
        return FactorPnL(kept, self.pnl[:, mask])

    def for_risk_class(self, risk_class: BroadRiskClass) -> FactorPnL | None:
        """Factors of one broad risk class, or None when the portfolio has none."""
        mask = [f.risk_class is risk_class for f in self.factors]
        return self.select(mask) if any(mask) else None

    def rows(self, start: int, stop: int) -> FactorPnL:
        """Scenarios start (inclusive) to stop (exclusive), for stress-window searches."""
        if not 0 <= start < stop <= self.n_scenarios:
            raise ValueError("row range outside the scenario history")
        return FactorPnL(self.factors, self.pnl[start:stop])


@dataclass(frozen=True, eq=False)
class DeskRecord:
    """One trading desk's daily series for the eligibility tests (MAR32).

    All series are chronological and equally long, one entry per trading day.
    `hpl`, `apl` and `rtpl` are the hypothetical, actual and risk-theoretical P&L (MAR32.22 to MAR32.29).
    `var_99` and `var_975` are the one-day VaR forecasts made for each day, as positive numbers (MAR32.18).
    `sa_capital` is the desk's standalone standardised capital, the SA_i of MAR33.45.
    """

    name: str
    hpl: np.ndarray
    apl: np.ndarray
    rtpl: np.ndarray
    var_99: np.ndarray
    var_975: np.ndarray
    sa_capital: float = 0.0

    def __post_init__(self) -> None:
        n = None
        for field in ("hpl", "apl", "rtpl", "var_99", "var_975"):
            arr = np.asarray(getattr(self, field), dtype=float)
            if arr.ndim != 1:
                raise ValueError(f"{field} must be one-dimensional")
            if n is None:
                n = arr.shape[0]
            elif arr.shape[0] != n:
                raise ValueError("all desk series must have the same length")
            object.__setattr__(self, field, arr)
        if self.sa_capital < 0.0:
            raise ValueError("sa_capital must be non-negative")
