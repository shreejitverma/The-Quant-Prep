"""The P&L attribution (PLA) test (MAR32.20 to MAR32.44).

The test compares, per trading desk, the daily risk-theoretical P&L (RTPL, from the risk model's
risk factors and pricers) with the daily hypothetical P&L (HPL, from the front-office pricers on
static positions) over the most recent 250 trading days (MAR32.35), with two metrics (MAR32.34):

- the Spearman correlation of the two series (MAR32.36 to MAR32.38), and
- the Kolmogorov-Smirnov distance between their empirical distributions (MAR32.39 to MAR32.41).

Zones (MAR32.42): green if correlation > 0.80 and KS < 0.09; red if correlation < 0.70 or
KS > 0.12; amber otherwise.
Note the strict inequalities: a correlation of exactly 0.80 or a KS of exactly 0.09 is amber, and a
correlation of exactly 0.70 or a KS of exactly 0.12 is amber, not red.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np

from .types import Zone

PLA_WINDOW = 250  # MAR32.35: most recent 250 trading days
PLA_ECDF_STEP = 0.004  # MAR32.39 and MAR32.40: the ECDF is 0.004 x the count, ie 1/250
PLA_GREEN_MIN_SPEARMAN = 0.80  # MAR32.42(1)(a): correlation metric above 0.80
PLA_GREEN_MAX_KS = 0.09  # MAR32.42(1)(b): KS metric below 0.09 (p-value 0.264)
PLA_RED_SPEARMAN = 0.70  # MAR32.42(2): red if the correlation metric is less than 0.7
PLA_RED_KS = 0.12  # MAR32.42(2): red if the KS metric is above 0.12 (p-value 0.055)


@dataclass(frozen=True)
class PlaResult:
    """PLA metrics and zone for one desk."""

    spearman: float
    ks: float
    zone: Zone
    n_observations: int


def _clean(series: Sequence[float] | np.ndarray, name: str) -> np.ndarray:
    arr = np.asarray(series, dtype=float)
    if arr.ndim != 1 or arr.size < 2:
        raise ValueError(f"{name} must be a one-dimensional series with at least two observations")
    if not np.isfinite(arr).all():
        raise ValueError(f"{name} contains NaN or infinite values")
    return arr


def ranks(series: Sequence[float] | np.ndarray) -> np.ndarray:
    """Ranks by size, the lowest value receiving rank 1 (MAR32.36).

    Tied values share the average of the ranks they span; the Basel text is silent on ties, and
    average ranks are the standard convention for Spearman's coefficient.
    """
    arr = _clean(series, "series")
    order = np.argsort(arr, kind="stable")
    out = np.empty(arr.size, dtype=float)
    sorted_vals = arr[order]
    i = 0
    while i < arr.size:
        j = i
        while j + 1 < arr.size and sorted_vals[j + 1] == sorted_vals[i]:
            j += 1
        out[order[i : j + 1]] = 0.5 * (i + j) + 1.0
        i = j + 1
    return out


def spearman_correlation(hpl: Sequence[float] | np.ndarray, rtpl: Sequence[float] | np.ndarray) -> float:
    """Spearman correlation: cov(R_HPL, R_RTPL) / (sigma_R_HPL x sigma_R_RTPL) on the ranks (MAR32.38)."""
    r_h = ranks(_clean(hpl, "hpl"))
    r_r = ranks(_clean(rtpl, "rtpl"))
    if r_h.size != r_r.size:
        raise ValueError("hpl and rtpl must have the same length")
    d_h = r_h - r_h.mean()
    d_r = r_r - r_r.mean()
    denom = math.sqrt(float(d_h @ d_h) * float(d_r @ d_r))
    if denom == 0.0:
        raise ValueError("a constant series has no rank correlation")
    return float(d_h @ d_r) / denom


def ks_statistic(hpl: Sequence[float] | np.ndarray, rtpl: Sequence[float] | np.ndarray) -> float:
    """Largest absolute difference between the two empirical CDFs at any P&L value (MAR32.41).

    Each ECDF at x is the share of observations less than or equal to x (MAR32.39, MAR32.40).
    Both are step functions, so the supremum is attained at one of the pooled observations.
    """
    a = np.sort(_clean(hpl, "hpl"))
    b = np.sort(_clean(rtpl, "rtpl"))
    pooled = np.concatenate([a, b])
    cdf_a = np.searchsorted(a, pooled, side="right") / a.size
    cdf_b = np.searchsorted(b, pooled, side="right") / b.size
    return float(np.max(np.abs(cdf_a - cdf_b)))


def ks_asymptotic_p_value(statistic: float, n: int = PLA_WINDOW, m: int = PLA_WINDOW) -> float:
    """Asymptotic two-sample KS p-value: Q(lambda) = 2 sum_{k>=1} (-1)^(k-1) exp(-2 k^2 lambda^2).

    lambda = D x sqrt(n m / (n + m)).
    With n = m = 250 this gives 0.2634 at D = 0.09 and 0.0546 at D = 0.12, within 0.001 of the
    p-values printed in MAR32.42 (0.264 and 0.055).
    The p-values assume independent samples, which HPL and RTPL of the same desk are not, so they
    are a labelling of the thresholds rather than a valid significance level.
    """
    if statistic <= 0.0:
        return 1.0
    lam = statistic * math.sqrt(n * m / (n + m))
    total = 0.0
    for k in range(1, 101):
        total += (-1.0) ** (k - 1) * math.exp(-2.0 * k * k * lam * lam)
    return min(1.0, max(0.0, 2.0 * total))


def pla_zone(spearman: float, ks: float) -> Zone:
    """Green, amber or red from the two metrics (MAR32.42)."""
    if spearman > PLA_GREEN_MIN_SPEARMAN and ks < PLA_GREEN_MAX_KS:
        return Zone.GREEN
    if spearman < PLA_RED_SPEARMAN or ks > PLA_RED_KS:
        return Zone.RED
    return Zone.AMBER


def pla_test(hpl: Sequence[float] | np.ndarray, rtpl: Sequence[float] | np.ndarray, window: int = PLA_WINDOW) -> PlaResult:
    """Run the PLA test on the most recent `window` days of the two series (MAR32.35)."""
    h = _clean(hpl, "hpl")
    r = _clean(rtpl, "rtpl")
    if h.size != r.size:
        raise ValueError("hpl and rtpl must have the same length")
    if h.size < window:
        raise ValueError(f"the PLA test needs {window} observations, got {h.size}")
    h, r = h[-window:], r[-window:]
    rho = spearman_correlation(h, r)
    ks = ks_statistic(h, r)
    return PlaResult(rho, ks, pla_zone(rho, ks), window)
