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

With 250 observations each empirical CDF moves in steps of 0.004, so the KS metric is a whole number
of steps: 0.09 is 22.5 steps and cannot occur, while 0.12 is exactly 30 steps and can.
The zones in counts are therefore green up to 22 steps, amber from 23 to 30 and red from 31
(`ks_zone_counts`), and the metric is computed on integer counts so that a desk sitting exactly on
30 steps is not pushed over the threshold by floating-point rounding.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from fractions import Fraction
from statistics import NormalDist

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


def ks_count_difference(hpl: Sequence[float] | np.ndarray, rtpl: Sequence[float] | np.ndarray) -> int:
    """Largest absolute difference between the two cumulative counts, for series of equal length.

    The KS metric of MAR32.41 is this integer times 1/n (0.004 for n = 250, MAR32.39 and MAR32.40).
    Both empirical CDFs are step functions, so the supremum is attained at one of the pooled observations.
    """
    a = np.sort(_clean(hpl, "hpl"))
    b = np.sort(_clean(rtpl, "rtpl"))
    if a.size != b.size:
        raise ValueError("hpl and rtpl must have the same length")
    pooled = np.concatenate([a, b])
    count_a = np.searchsorted(a, pooled, side="right")
    count_b = np.searchsorted(b, pooled, side="right")
    return int(np.max(np.abs(count_a - count_b)))


def ks_statistic(hpl: Sequence[float] | np.ndarray, rtpl: Sequence[float] | np.ndarray) -> float:
    """Largest absolute difference between the two empirical CDFs at any P&L value (MAR32.41).

    Each ECDF at x is the share of observations less than or equal to x (MAR32.39, MAR32.40).
    The difference is taken on integer counts and divided once, so a value such as 30/250 is
    returned as the float 0.12 and not as 0.12000000000000001: subtracting two rounded ECDF values
    can land one unit in the last place above the red threshold and misclassify an amber desk.
    """
    a = np.sort(_clean(hpl, "hpl"))
    b = np.sort(_clean(rtpl, "rtpl"))
    pooled = np.concatenate([a, b])
    count_a = np.searchsorted(a, pooled, side="right").astype(np.int64)
    count_b = np.searchsorted(b, pooled, side="right").astype(np.int64)
    numerator = int(np.max(np.abs(count_a * b.size - count_b * a.size)))
    return numerator / (a.size * b.size)


def ks_zone_counts(n: int = PLA_WINDOW) -> tuple[int, int]:
    """(largest count difference still green, smallest count difference that is red) for n observations.

    Green needs count / n < 0.09 and red needs count / n > 0.12 (MAR32.42), evaluated exactly.
    For n = 250 this gives (22, 31): 23 to 30 steps of 0.004 are amber on the KS metric.
    """
    if n < 1:
        raise ValueError("n must be positive")
    green_limit = Fraction(9, 100) * n
    red_limit = Fraction(12, 100) * n
    largest_green = math.ceil(green_limit) - 1
    smallest_red = math.floor(red_limit) + 1
    return largest_green, smallest_red


def ks_exact_p_value(count: int, n: int = PLA_WINDOW) -> float:
    """Exact P(D >= count / n) for two independent samples of size n from one continuous distribution.

    Under that null every interleaving of the pooled sample is equally likely, so the probability is
    one minus the share of lattice paths from (0, 0) to (n, n) that stay within |i - j| <= count - 1.
    The paths are counted with exact integers.
    For n = 250: P(D >= 23/250) = 0.2409 (the first value not below 0.09), P(D >= 30/250) = 0.0546
    and P(D >= 31/250) = 0.0427 (the first value above 0.12); MAR32.42 prints 0.264 and 0.055.
    """
    if n < 1:
        raise ValueError("n must be positive")
    if count <= 0:
        return 1.0
    if count > n:
        return 0.0
    band = count - 1
    # row[j] = number of admissible paths to (i, j); only |i - j| <= band is kept.
    row = [1 if j <= band else 0 for j in range(n + 1)]
    for i in range(1, n + 1):
        new = [0] * (n + 1)
        lo, hi = max(0, i - band), min(n, i + band)
        for j in range(lo, hi + 1):
            new[j] = row[j] + (new[j - 1] if j > lo else 0)
        row = new
    total = math.comb(2 * n, n)
    return (total - row[n]) / total  # one division of exact integers, so far-tail values keep their precision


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
    """Green, amber or red from the two metrics (MAR32.42).

    Out-of-range or non-finite metrics raise: both strict inequalities are false for NaN, so a NaN
    would otherwise fall through to amber.
    """
    if not (math.isfinite(spearman) and -1.0 <= spearman <= 1.0):
        raise ValueError("the Spearman metric must be a finite number in [-1, 1]")
    if not (math.isfinite(ks) and 0.0 <= ks <= 1.0):
        raise ValueError("the KS metric must be a finite number in [0, 1]")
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


# ---------------------------------------------------------------------------
# Population values of the two metrics for jointly normal P&L
# ---------------------------------------------------------------------------
#
# These closed forms are not part of the Basel text.
# They translate the MAR32.42 thresholds into statements about the risk model: how much of the
# HPL variance the RTPL must explain, and how far the RTPL scale may be from the HPL scale.

_STD_NORMAL = NormalDist()


def spearman_from_pearson(rho: float) -> float:
    """Population Spearman correlation of a bivariate normal pair with Pearson correlation rho: (6 / pi) asin(rho / 2)."""
    if not -1.0 <= rho <= 1.0:
        raise ValueError("rho must be in [-1, 1]")
    return 6.0 / math.pi * math.asin(rho / 2.0)


def pearson_from_spearman(spearman: float) -> float:
    """Inverse of `spearman_from_pearson`: the Pearson correlation that gives a population Spearman value."""
    if not -1.0 <= spearman <= 1.0:
        raise ValueError("spearman must be in [-1, 1]")
    return 2.0 * math.sin(math.pi * spearman / 6.0)


def ks_normal_scale(ratio: float) -> float:
    """Population KS distance between N(0, 1) and N(0, ratio^2): sup |Phi(x) - Phi(x / ratio)|.

    The two CDFs cross at zero and the gap peaks at x* = ratio x sqrt(2 ln(ratio) / (ratio^2 - 1)),
    where the two densities are equal.
    """
    if ratio <= 0.0:
        raise ValueError("ratio must be positive")
    if ratio == 1.0:
        return 0.0
    x_star = ratio * math.sqrt(2.0 * math.log(ratio) / (ratio * ratio - 1.0))
    return abs(_STD_NORMAL.cdf(x_star) - _STD_NORMAL.cdf(x_star / ratio))


def ks_normal_shift(shift: float) -> float:
    """Population KS distance between N(0, 1) and N(shift, 1): 2 Phi(|shift| / 2) - 1, attained midway."""
    return 2.0 * _STD_NORMAL.cdf(abs(shift) / 2.0) - 1.0
