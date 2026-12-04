"""Model validation statistics for FRTB internal models.

Sources
- Kupiec, P. H. (1995), "Techniques for verifying the accuracy of risk measurement models", Journal of
  Derivatives 3(2): the proportion-of-failures likelihood-ratio test.
- Christoffersen, P. (1998), "Evaluating interval forecasts", International Economic Review 39(4): the
  first-order Markov independence test of the exception sequence.
- ECB guide to internal models (June 2026), Market risk CRR3 chapter, paragraph 76 and footnote 17
  (probability-integral-transform p-values with logistic tails), paragraph 76(c) (ES/VaR ratio) and
  paragraph 77(c) (loss overshooting ratio).

Conventions: P&L is positive for a gain; VaR and ES are positive loss numbers; an exception (overshooting)
is a day with -P&L > VaR, as in `frtb_engine.ima.backtest`.
Chi-square tail probabilities use the closed form for one degree of freedom, P(X > x) = erfc(sqrt(x / 2)),
and for two degrees of freedom, exp(-x / 2); no scipy.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class LikelihoodRatioTest:
    """A likelihood-ratio statistic, its degrees of freedom and asymptotic chi-square p-value."""

    statistic: float
    dof: int
    p_value: float


def chi2_sf(x: float, dof: int) -> float:
    """Upper tail P(X > x) of a chi-square variable with 1 or 2 degrees of freedom."""
    if x < 0.0:
        raise ValueError("a chi-square statistic cannot be negative")
    if dof == 1:
        return math.erfc(math.sqrt(x / 2.0))
    if dof == 2:
        return math.exp(-x / 2.0)
    raise ValueError("only 1 or 2 degrees of freedom are supported")


def _xlogy(x: float, y: float) -> float:
    """x log y with the convention 0 log 0 = 0."""
    return 0.0 if x == 0 else x * math.log(y)


def kupiec_pof(exceptions: int, n: int, p: float) -> LikelihoodRatioTest:
    """Kupiec proportion-of-failures test of H0: the exception probability is p.

    LR = -2 [ ln L(p) - ln L(x / n) ] with L(q) = (1 - q)^(n - x) q^x; asymptotically chi-square(1).
    """
    if not 0 <= exceptions <= n or n <= 0:
        raise ValueError("need 0 <= exceptions <= n and n > 0")
    if not 0.0 < p < 1.0:
        raise ValueError("p must be in (0, 1)")
    x = exceptions
    q = x / n
    log_null = _xlogy(n - x, 1.0 - p) + _xlogy(x, p)
    log_alt = _xlogy(n - x, 1.0 - q) + _xlogy(x, q)
    lr = max(0.0, -2.0 * (log_null - log_alt))
    return LikelihoodRatioTest(lr, 1, chi2_sf(lr, 1))


def transition_counts(hits: Sequence[int] | np.ndarray) -> tuple[int, int, int, int]:
    """(n00, n01, n10, n11): counts of consecutive-day pairs, i then j, in a 0/1 exception sequence."""
    h = [int(v) for v in hits]
    if any(v not in (0, 1) for v in h):
        raise ValueError("hits must be 0 or 1")
    counts = {(0, 0): 0, (0, 1): 0, (1, 0): 0, (1, 1): 0}
    for a, b in zip(h[:-1], h[1:], strict=True):
        counts[(a, b)] += 1
    return counts[(0, 0)], counts[(0, 1)], counts[(1, 0)], counts[(1, 1)]


def christoffersen_independence(hits: Sequence[int] | np.ndarray) -> LikelihoodRatioTest:
    """Christoffersen test of H0: exceptions are independent against a first-order Markov alternative.

    LR = -2 [ ln L(pi) - ln L(pi_01, pi_11) ], pi_01 = n01 / (n00 + n01), pi_11 = n11 / (n10 + n11),
    pi = (n01 + n11) / (n00 + n01 + n10 + n11); asymptotically chi-square(1).
    """
    n00, n01, n10, n11 = transition_counts(hits)
    total = n00 + n01 + n10 + n11
    if total == 0:
        raise ValueError("need at least two observations")
    pi = (n01 + n11) / total
    pi01 = n01 / (n00 + n01) if n00 + n01 else 0.0
    pi11 = n11 / (n10 + n11) if n10 + n11 else 0.0
    log_null = _xlogy(n00 + n10, 1.0 - pi) + _xlogy(n01 + n11, pi)
    log_alt = _xlogy(n00, 1.0 - pi01) + _xlogy(n01, pi01) + _xlogy(n10, 1.0 - pi11) + _xlogy(n11, pi11)
    lr = max(0.0, -2.0 * (log_null - log_alt))
    return LikelihoodRatioTest(lr, 1, chi2_sf(lr, 1))


def conditional_coverage(exceptions_hits: Sequence[int] | np.ndarray, p: float) -> LikelihoodRatioTest:
    """Christoffersen conditional coverage: LR_cc = LR_pof + LR_ind, chi-square(2)."""
    h = np.asarray(exceptions_hits, dtype=int)
    pof = kupiec_pof(int(h.sum()), int(h.size), p)
    ind = christoffersen_independence(h)
    lr = pof.statistic + ind.statistic
    return LikelihoodRatioTest(lr, 2, chi2_sf(lr, 2))


def pit_p_value(pnl: float, scenarios: Sequence[float] | np.ndarray) -> float:
    """Probability-integral-transform p-value of a realised P&L in the simulated P&L distribution.

    ECB guide to internal models (June 2026), Market risk CRR3, footnote 17: with the simulated P&L
    sorted ascending x_1 <= ... <= x_n and p_k = k / (n + 1),

        p(x) = (x_{k+1} - x) / (x_{k+1} - x_k) p_k + (x - x_k) / (x_{k+1} - x_k) p_{k+1},  x_k <= x <= x_{k+1}
        p(x) = a_1^(x / x_1) / (1 + a_1^(x / x_1)),  a_1 = p_1 / (1 - p_1),                 x < x_1
        p(x) = a_n^(x / x_n) / (1 + a_n^(x / x_n)),  a_n = p_n / (1 - p_n),                 x > x_n

    The logistic tails meet the interior at x_1 and x_n and tend to 0 and 1, but only when x_1 < 0 < x_n:
    a scenario set whose worst outcome is a gain (or whose best is a loss) makes the tail formula meaningless,
    so that case raises.
    """
    xs = np.sort(np.asarray(scenarios, dtype=float))
    n = xs.size
    if n < 2 or not np.isfinite(xs).all():
        raise ValueError("need at least two finite scenarios")
    x = float(pnl)
    p = np.arange(1, n + 1) / (n + 1)
    x1, xn = float(xs[0]), float(xs[-1])
    if x < x1 or x > xn:
        if not (x1 < 0.0 < xn):
            raise ValueError("the logistic tails of footnote 17 need x_1 < 0 < x_n")
        anchor, pk = (x1, p[0]) if x < x1 else (xn, p[-1])
        a = (pk / (1.0 - pk)) ** (x / anchor)
        return float(a / (1.0 + a))
    k = int(np.searchsorted(xs, x, side="right")) - 1
    if k >= n - 1:
        return float(p[-1])
    lo, hi = float(xs[k]), float(xs[k + 1])
    if hi == lo:
        return float(p[k])
    w = (x - lo) / (hi - lo)
    return float((1.0 - w) * p[k] + w * p[k + 1])


def uniformity_ks(p_values: Sequence[float] | np.ndarray) -> float:
    """One-sample Kolmogorov-Smirnov distance between the p-values and the uniform distribution on [0, 1]."""
    u = np.sort(np.asarray(p_values, dtype=float))
    n = u.size
    if n == 0 or (u < 0.0).any() or (u > 1.0).any():
        raise ValueError("p-values must be a non-empty sample in [0, 1]")
    i = np.arange(1, n + 1)
    return float(max(np.max(i / n - u), np.max(u - (i - 1) / n)))


def loss_overshooting_ratios(pnl: Sequence[float] | np.ndarray, var: Sequence[float] | np.ndarray) -> np.ndarray:
    """LOR = (-P&L - VaR) / VaR on each overshooting day (ECB guide, Market risk CRR3, paragraph 77(c))."""
    p = np.asarray(pnl, dtype=float)
    v = np.asarray(var, dtype=float)
    if p.shape != v.shape or p.ndim != 1:
        raise ValueError("pnl and var must be one-dimensional series of equal length")
    if (v <= 0.0).any():
        raise ValueError("VaR must be positive")
    over = -p > v
    return (-p[over] - v[over]) / v[over]


def kupiec_critical_count(n: int, p: float, level: float = 0.05) -> int:
    """Smallest exception count above n p at which the Kupiec test rejects at `level`."""
    for x in range(int(math.floor(n * p)) + 1, n + 1):
        if kupiec_pof(x, n, p).p_value < level:
            return x
    raise ValueError("no rejection region above the expected count")
