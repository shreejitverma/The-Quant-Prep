"""Backtesting at desk and bank-wide level (MAR32.4 to MAR32.19, MAR99.9 to MAR99.21).

Capital is an expected shortfall, but backtesting is on one-day value-at-risk: the one-day VaR is
compared with the actual P&L (APL) and the hypothetical P&L (HPL) over the prior 12 months
(MAR32.4), and the number of exceptions is the greater of the APL and HPL counts (MAR32.5(1),
MAR32.18(2), MAR99.8).

- Desk level (MAR32.18, MAR32.19): VaR at 97.5% and at 99%; more than 12 exceptions at 99% or more
  than 30 at 97.5% in the most recent 12 months sends the desk to the standardised approach.
- Bank-wide (MAR32.5, MAR32.9): VaR at 99%; the exception count over 250 days sets the zone and
  the multiplier of MAR33.41 (1.50 in the green zone up to 2.00 in the red zone).
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np

from .es import value_at_risk
from .types import Zone

BACKTEST_WINDOW = 250  # MAR32.3(3) and MAR32.9: 12 months, 250 trading days
BANKWIDE_CONFIDENCE = 0.99  # MAR32.5
DESK_CONFIDENCES = (0.975, 0.99)  # MAR32.18
DESK_MAX_EXCEPTIONS_99 = 12  # MAR32.19: more than 12 exceptions at the 99th percentile fails
DESK_MAX_EXCEPTIONS_975 = 30  # MAR32.19: more than 30 exceptions at the 97.5th percentile fails

MC_BASE = 1.5  # MAR33.42: the multiplication factor m_c is 1.5 before add-ons
# MAR32.9 Table 1 (repeated as MAR99.17 Table 2): multiplier by bank-wide exceptions in 250 days.
BANKWIDE_MULTIPLIER = {0: 1.50, 1: 1.50, 2: 1.50, 3: 1.50, 4: 1.50, 5: 1.70, 6: 1.76, 7: 1.83, 8: 1.88, 9: 1.92}
BANKWIDE_RED_MULTIPLIER = 2.00  # MAR32.9 Table 1: 10 or more exceptions
AMBER_CUMULATIVE_PROBABILITY = 0.95  # MAR99.17: amber begins where P(X <= k) reaches 95%
RED_CUMULATIVE_PROBABILITY = 0.9999  # MAR99.17: red begins where P(X <= k) reaches 99.99%


@dataclass(frozen=True)
class DeskBacktest:
    """Desk-level backtesting outcome (MAR32.18, MAR32.19)."""

    exceptions_99: int
    exceptions_975: int
    n_observations: int

    @property
    def passes(self) -> bool:
        """False when the desk must move to the standardised approach (MAR32.19)."""
        return self.exceptions_99 <= DESK_MAX_EXCEPTIONS_99 and self.exceptions_975 <= DESK_MAX_EXCEPTIONS_975


@dataclass(frozen=True)
class BankwideBacktest:
    """Bank-wide backtesting outcome (MAR32.9)."""

    exceptions: int
    zone: Zone
    multiplier: float


def count_exceptions(pnl: Sequence[float] | np.ndarray, var: Sequence[float] | np.ndarray) -> int:
    """Days on which the loss exceeds the VaR forecast for that day.

    VaR is a positive number, so an exception is -pnl > var; a loss exactly equal to VaR is not one.
    A day whose P&L or VaR is missing (NaN) counts as an exception (MAR32.5(2), MAR32.18(2)).
    """
    p = np.asarray(pnl, dtype=float)
    v = np.asarray(var, dtype=float)
    if p.shape != v.shape or p.ndim != 1:
        raise ValueError("pnl and var must be one-dimensional series of equal length")
    missing = np.isnan(p) | np.isnan(v)
    with np.errstate(invalid="ignore"):
        breach = -p > v
    return int(np.count_nonzero(missing | breach))


def backtest_exceptions(apl: Sequence[float] | np.ndarray, hpl: Sequence[float] | np.ndarray, var: Sequence[float] | np.ndarray) -> int:
    """Overall exceptions: APL and HPL counted separately, then the greater of the two (MAR32.5(1), MAR99.8)."""
    return max(count_exceptions(apl, var), count_exceptions(hpl, var))


def nmrf_exception_can_be_disregarded(loss: float, nmrf_capital: float) -> bool:
    """Whether an exception caused by a non-modellable risk factor may be set aside (MAR32.6).

    The NMRF capital requirement must exceed the actual or hypothetical loss of the day: the full
    loss, not the excess over VaR (MAR32.6 FAQ1: with a loss of 1.5 and a VaR of 1, an NMRF charge
    of 0.8 is not enough).
    The supervisor must also be notified and not object, and the bank must evidence that the NMRF
    caused the loss; those are conditions the caller has to establish.
    """
    return nmrf_capital > loss


def rolling_historical_var(pnl: Sequence[float] | np.ndarray, alpha: float, lookback: int = BACKTEST_WINDOW) -> np.ndarray:
    """One-day historical VaR forecasts: entry t uses the `lookback` days before day t, equally weighted.

    The first `lookback` entries are NaN because no forecast exists yet, so slice them off before
    counting exceptions (a NaN would count as one).
    MAR32.18 asks for a VaR "calibrated to the most recent 12 months' data, equally weighted".
    """
    arr = np.asarray(pnl, dtype=float)
    if arr.ndim != 1:
        raise ValueError("pnl must be one-dimensional")
    out = np.full(arr.size, np.nan)
    for t in range(lookback, arr.size):
        out[t] = value_at_risk(arr[t - lookback : t], alpha)
    return out


def desk_backtest(
    apl: Sequence[float] | np.ndarray,
    hpl: Sequence[float] | np.ndarray,
    var_99: Sequence[float] | np.ndarray,
    var_975: Sequence[float] | np.ndarray,
    window: int = BACKTEST_WINDOW,
) -> DeskBacktest:
    """Desk-level backtest over the most recent `window` days (MAR32.18, MAR32.19)."""
    series = [np.asarray(x, dtype=float) for x in (apl, hpl, var_99, var_975)]
    if any(s.ndim != 1 or s.size != series[0].size for s in series):
        raise ValueError("all series must be one-dimensional and equally long")
    if series[0].size < window:
        raise ValueError(f"desk backtesting needs {window} observations, got {series[0].size}")
    a, h, v99, v975 = (s[-window:] for s in series)
    return DeskBacktest(backtest_exceptions(a, h, v99), backtest_exceptions(a, h, v975), window)


def bankwide_zone(exceptions: int) -> BankwideBacktest:
    """Zone and multiplier from bank-wide 99% exceptions over 250 days (MAR32.9 Table 1)."""
    if exceptions < 0:
        raise ValueError("exceptions must be non-negative")
    if exceptions >= 10:
        return BankwideBacktest(exceptions, Zone.RED, BANKWIDE_RED_MULTIPLIER)
    zone = Zone.GREEN if exceptions <= 4 else Zone.AMBER
    return BankwideBacktest(exceptions, zone, BANKWIDE_MULTIPLIER[exceptions])


def multiplication_factor(exceptions: int, qualitative_add_on: float = 0.0) -> float:
    """m_c of MAR33.41: the backtesting-dependent multiplier plus any qualitative add-on (MAR33.42).

    MAR32.9 Table 1 gives the multiplier including the base of 1.5, so the backtesting "plus" of
    MAR33.42(2) is the table value minus 1.5 and ranges from 0 to 0.5.
    """
    if qualitative_add_on < 0.0:
        raise ValueError("a qualitative add-on cannot be negative")
    return bankwide_zone(exceptions).multiplier + qualitative_add_on


def binomial_pmf(k: int, n: int, p: float) -> float:
    """P(X = k) for X ~ Binomial(n, p)."""
    if not 0 <= k <= n:
        return 0.0
    return math.comb(n, k) * p**k * (1.0 - p) ** (n - k)


def binomial_cdf(k: int, n: int, p: float) -> float:
    """P(X <= k) for X ~ Binomial(n, p)."""
    return sum(binomial_pmf(i, n, p) for i in range(0, min(k, n) + 1))


def zone_boundaries(n_observations: int = BACKTEST_WINDOW, coverage: float = BANKWIDE_CONFIDENCE) -> tuple[int, int]:
    """First exception counts of the amber and red zones for any sample size (MAR99.17).

    Amber begins at the smallest k with P(X <= k) >= 95% and red at the smallest k with
    P(X <= k) >= 99.99%, for X ~ Binomial(n, 1 - coverage).
    For 250 observations this gives (5, 10), the boundaries of MAR32.9 Table 1.
    """
    p = 1.0 - coverage
    amber = red = None
    cumulative = 0.0
    for k in range(0, n_observations + 1):
        cumulative += binomial_pmf(k, n_observations, p)
        if amber is None and cumulative >= AMBER_CUMULATIVE_PROBABILITY:
            amber = k
        if cumulative >= RED_CUMULATIVE_PROBABILITY:
            red = k
            break
    if amber is None or red is None:
        raise ValueError("sample too small to define the zones")
    return amber, red
