"""Stressed calibration with a reduced set of risk factors (MAR33.5 to MAR33.8).

The bank cannot run its full ES model on 2008 data because many current risk factors have no
history that far back.
MAR33.5 therefore prescribes an indirect approach:

1. choose a reduced set of risk factors with a long enough history (MAR33.5(2)), subject to
   supervisory approval and to the modellability data standards of MAR31.12 to MAR31.24;
2. find the 12-month stress period for the current portfolio on that reduced set (MAR33.6, MAR33.7);
3. scale the stressed reduced-set ES by the current full-to-reduced ratio, floored at 1 (MAR33.6):
   ES = ES_R,S x max(1, ES_F,C / ES_R,C).

The reduced set must explain at least 75% of the full ES, measured as the average of
ES_R,C / ES_F,C over the preceding 12 weeks (MAR33.5(2) and MAR33.5 FAQ3), at the group level
(MAR33.5 FAQ2).
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from .es import ES_CONFIDENCE, liquidity_adjusted_es
from .types import BroadRiskClass, FactorPnL

REDUCED_SET_MIN_COVERAGE = 0.75  # MAR33.5(2): reduced set explains at least 75% of the full ES
REDUCED_SET_COVERAGE_WEEKS = 12  # MAR33.5(2) and FAQ3: averaged over the preceding 12-week period
STRESS_RATIO_FLOOR = 1.0  # MAR33.6: the ratio ES_F,C / ES_R,C is floored at 1
STRESS_WINDOW_DAYS = 250  # MAR33.6: a 12-month period; 250 trading days is an implementation choice
STRESS_HISTORY_START_YEAR = 2007  # MAR33.7: the observation horizon must span back to and include 2007
IMCC_RHO = 0.5  # MAR33.15(2); repeated here because MAR33.5 FAQ1 makes IMCC the stress-period indicator


@dataclass(frozen=True)
class StressPeriod:
    """Result of the stress-period search.

    `start` and `stop` index the scenario rows of the reduced-set history (stop exclusive).
    `indicator` is the maximised quantity for the chosen window and `es_reduced_stressed` is the
    portfolio ES_R,S on it.
    `candidates` holds (start, indicator) for every window tried, so the search can be audited.
    """

    start: int
    stop: int
    indicator: float
    es_reduced_stressed: float
    candidates: tuple[tuple[int, float], ...]


def stress_scaling_ratio(es_full_current: float, es_reduced_current: float) -> float:
    """max(1, ES_F,C / ES_R,C) (MAR33.6).

    Non-finite inputs raise: max(1.0, nan) is 1.0 in Python, so a NaN ES would otherwise turn into a
    ratio of exactly 1 and silently drop the omitted factors from capital.
    """
    if not (math.isfinite(es_full_current) and math.isfinite(es_reduced_current)):
        raise ValueError("ES_F,C and ES_R,C must be finite")
    if es_reduced_current <= 0.0:
        raise ValueError("ES_R,C must be positive")
    if es_full_current < 0.0:
        raise ValueError("ES_F,C must be non-negative")
    return max(STRESS_RATIO_FLOOR, es_full_current / es_reduced_current)


def stress_calibrated_es(es_reduced_stressed: float, es_full_current: float, es_reduced_current: float) -> float:
    """ES = ES_R,S x max(1, ES_F,C / ES_R,C) (MAR33.6)."""
    if not math.isfinite(es_reduced_stressed) or es_reduced_stressed < 0.0:
        raise ValueError("ES_R,S must be finite and non-negative")
    return es_reduced_stressed * stress_scaling_ratio(es_full_current, es_reduced_current)


def reduced_set_coverage(es_reduced_current: Sequence[float], es_full_current: Sequence[float]) -> float:
    """Average of ES_R,C / ES_F,C over the supplied observations (MAR33.5 FAQ3).

    Pass the measurements of the preceding 12 weeks; the standard does not fix their frequency, so
    daily (about 60 values) and weekly (12 values) series are both seen in practice.
    Note that this averages the ratios, it is not the ratio of the averages.
    """
    if len(es_reduced_current) != len(es_full_current) or len(es_full_current) == 0:
        raise ValueError("need matching non-empty series")
    if not all(math.isfinite(f) and f > 0.0 for f in es_full_current):
        raise ValueError("every ES_F,C must be finite and positive")
    if not all(math.isfinite(r) and r >= 0.0 for r in es_reduced_current):
        raise ValueError("every ES_R,C must be finite and non-negative")
    ratios = [r / f for r, f in zip(es_reduced_current, es_full_current, strict=True)]
    return sum(ratios) / len(ratios)


def reduced_set_passes(es_reduced_current: Sequence[float], es_full_current: Sequence[float]) -> bool:
    """True when the average coverage is at least 75% (MAR33.5(2))."""
    return reduced_set_coverage(es_reduced_current, es_full_current) >= REDUCED_SET_MIN_COVERAGE


def _imcc_indicator(window: FactorPnL, ratio: float, class_ratios: Mapping[BroadRiskClass, float], rho: float, alpha: float) -> float:
    unconstrained = liquidity_adjusted_es(window, alpha).total * ratio
    constrained = 0.0
    for risk_class in BroadRiskClass:
        part = window.for_risk_class(risk_class)
        if part is not None:
            constrained += liquidity_adjusted_es(part, alpha).total * class_ratios.get(risk_class, 1.0)
    return rho * unconstrained + (1.0 - rho) * constrained


def stress_period_search(
    reduced_history: FactorPnL,
    *,
    window: int = STRESS_WINDOW_DAYS,
    step: int = 1,
    ratio: float = 1.0,
    class_ratios: Mapping[BroadRiskClass, float] | None = None,
    rho: float = IMCC_RHO,
    alpha: float = ES_CONFIDENCE,
) -> StressPeriod:
    """Find the 12-month window that maximises the stress indicator for the current portfolio.

    `reduced_history` holds the current portfolio's 10-day P&L on the reduced set for every
    scenario date of the observation horizon, which must reach back to 2007 (MAR33.7);
    observations inside a window are equally weighted (MAR33.7).

    Which quantity is maximised:
    - by default the portfolio's liquidity-adjusted ES_R,S, the reading of MAR33.7 ("the 12-month
      period of stress ... in which the portfolio experiences the largest loss");
    - with `class_ratios` given, the IMCC of MAR33.15, which MAR33.5 FAQ1 names as the indicator
      to maximise: rho x ES_R,S x ratio + (1 - rho) x sum_i ES_R,S,i x ratio_i.
      `ratio` and `class_ratios` are the floored ES_F,C / ES_R,C scalings, which do not depend on
      the stress window; a missing class ratio is taken as 1.
    The two readings can pick different windows when the constrained term is dominated by a risk
    class whose own worst year differs from the portfolio's.

    `step` moves the window start by that many scenario rows; 1 is exhaustive, and banks often use
    a coarser grid (5 or 21 days) to limit the number of ES runs.
    The first window with the maximal indicator wins ties.
    """
    n = reduced_history.n_scenarios
    if window < 1 or window > n:
        raise ValueError("window must be between 1 and the number of scenarios")
    if step < 1:
        raise ValueError("step must be at least 1")
    best_start, best_value = 0, -1.0
    candidates = []
    for start in range(0, n - window + 1, step):
        rows = reduced_history.rows(start, start + window)
        if class_ratios is None:
            value = liquidity_adjusted_es(rows, alpha).total
        else:
            value = _imcc_indicator(rows, ratio, class_ratios, rho, alpha)
        candidates.append((start, value))
        if value > best_value:
            best_start, best_value = start, value
    chosen = reduced_history.rows(best_start, best_start + window)
    return StressPeriod(
        start=best_start,
        stop=best_start + window,
        indicator=best_value,
        es_reduced_stressed=liquidity_adjusted_es(chosen, alpha).total,
        candidates=tuple(candidates),
    )
