"""Expected shortfall and the liquidity-horizon cascade (MAR33.1 to MAR33.12).

Every regulatory constant is quoted from the consolidated Basel Framework chapter MAR33
(version effective 1 January 2023, last updated 5 June 2020) and cites its paragraph.

What the standard fixes: the 97.5th percentile one-tailed confidence level (MAR33.3), the 10-day
base horizon computed without scaling from a shorter horizon (MAR33.4(5)), overlapping observations
being allowed (MAR33.4(7)), the five horizon lengths (MAR33.4 Table 1), the horizon of each risk
factor category (MAR33.12 Table 2) and the cascade formula (MAR33.4).
What it leaves to the bank: the model type (MAR33.9) and therefore the discrete ES estimator.
Choices made here that are not Basel text are labelled "implementation choice".
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from statistics import NormalDist

import numpy as np

from .types import BroadRiskClass, FactorPnL, RiskFactor

_STD_NORMAL = NormalDist()
_GAUSS_LEGENDRE = np.polynomial.legendre.leggauss(400)  # nodes and weights for the Student-t CDF quadrature

ES_CONFIDENCE = 0.975  # MAR33.3: 97.5th percentile, one-tailed
BASE_HORIZON_DAYS = 10  # MAR33.4(2): T, the base horizon
LIQUIDITY_HORIZONS = (10, 20, 40, 60, 120)  # MAR33.4 Table 1: LH_1 to LH_5

# MAR33.12 Table 2: liquidity horizon n (days) by risk factor category.
LH_BY_CATEGORY: dict[str, int] = {
    "interest rate: specified currencies": 10,  # EUR, USD, GBP, AUD, JPY, SEK, CAD and the bank's domestic currency
    "interest rate: unspecified currencies": 20,
    "interest rate: volatility": 60,
    "interest rate: other types": 60,
    "credit spread: sovereign (IG)": 20,
    "credit spread: sovereign (HY)": 40,
    "credit spread: corporate (IG)": 40,
    "credit spread: corporate (HY)": 60,
    "credit spread: volatility": 120,
    "credit spread: other types": 120,
    "equity price (large cap)": 10,
    "equity price (small cap)": 20,
    "equity price (large cap): volatility": 20,
    "equity price (small cap): volatility": 60,
    "equity: other types": 60,
    "fx rate: specified currency pairs": 10,
    "fx rate: currency pairs": 20,
    "fx: volatility": 40,
    "fx: other types": 40,
    "energy and carbon emissions trading price": 20,
    "precious metals and non-ferrous metals price": 20,
    "other commodities price": 60,
    "energy and carbon emissions trading price: volatility": 60,
    "precious metals and non-ferrous metals price: volatility": 60,
    "other commodities price: volatility": 120,
    "commodity: other types": 120,
}

# MAR33.12 FAQ1: equity repo and dividend risk factors (large cap 20 days, all others 60 days).
# These are FAQ assignments, not rows of Table 2, so they are kept apart from LH_BY_CATEGORY.
LH_EQUITY_REPO_DIVIDEND_LARGE_CAP = 20
LH_EQUITY_REPO_DIVIDEND_OTHER = 60

# MAR33.12 footnote 1: the specified currency pairs; first-order crosses of them get the same horizon.
SPECIFIED_FX_PAIRS = (
    "USD/EUR",
    "USD/JPY",
    "USD/GBP",
    "USD/AUD",
    "USD/CAD",
    "USD/CHF",
    "USD/MXN",
    "USD/CNY",
    "USD/NZD",
    "USD/RUB",
    "USD/HKD",
    "USD/SGD",
    "USD/TRY",
    "USD/KRW",
    "USD/SEK",
    "USD/ZAR",
    "USD/INR",
    "USD/NOK",
    "USD/BRL",
    "EUR/JPY",
    "EUR/GBP",
    "EUR/CHF",
    "JPY/AUD",
)

# MAR33.12 Table 2, first row: the specified interest rate currencies (plus the bank's domestic currency).
SPECIFIED_IR_CURRENCIES = ("EUR", "USD", "GBP", "AUD", "JPY", "SEK", "CAD")


# ---------------------------------------------------------------------------
# Liquidity horizons (MAR33.12)
# ---------------------------------------------------------------------------


def broad_risk_class(category: str) -> BroadRiskClass:
    """Map a MAR33.12 Table 2 category to its MAR33.14 broad risk class."""
    if category not in LH_BY_CATEGORY:
        raise KeyError(f"unknown risk factor category: {category!r}")
    if category.startswith("interest rate"):
        return BroadRiskClass.INTEREST_RATE
    if category.startswith("credit spread"):
        return BroadRiskClass.CREDIT_SPREAD
    if category.startswith("equity"):
        return BroadRiskClass.EQUITY
    if category.startswith("fx"):
        return BroadRiskClass.FX
    return BroadRiskClass.COMMODITY


def next_liquidity_horizon(days: float) -> int:
    """Shortest regulatory horizon (10, 20, 40, 60, 120) that is at least `days`; 120 beyond that."""
    if not days > 0.0:
        raise ValueError("days must be positive")
    for lh in LIQUIDITY_HORIZONS:
        if days <= lh:
            return lh
    return LIQUIDITY_HORIZONS[-1]


def liquidity_horizon(category: str, maturity_days: float | None = None, desk_horizon: int | None = None) -> int:
    """Liquidity horizon in days for a risk factor (MAR33.12).

    The Table 2 value is a floor that a desk may raise to 20, 40, 60 or 120 days with supervisory
    approval (MAR33.12(3)); pass that choice as `desk_horizon`.
    The horizon is capped at the maturity of the instrument (MAR33.12(3)); FAQ4 makes the cap precise:
    if the instrument matures before the horizon, use the next longer regulatory length compared
    with the maturity, so interest rate volatility (60 days) on a 30-day instrument gets 40 days.
    A maturity equal to a regulatory length is read as that length: the cap is the maturity itself, and
    "next longer" only rounds a maturity that falls between lengths up to one (as FAQ5 does for indices).
    """
    if category not in LH_BY_CATEGORY:
        raise KeyError(f"unknown risk factor category: {category!r}")
    lh = LH_BY_CATEGORY[category]
    if desk_horizon is not None:
        if desk_horizon not in LIQUIDITY_HORIZONS:
            raise ValueError("a desk horizon must be one of 10, 20, 40, 60, 120 days")
        if desk_horizon < lh:
            raise ValueError(f"the Table 2 horizon of {lh} days is a floor; {desk_horizon} is shorter")
        lh = desk_horizon
    if maturity_days is not None:
        return min(lh, next_liquidity_horizon(maturity_days))
    return lh


def index_liquidity_horizon(weights: Sequence[float], horizons: Sequence[int]) -> int:
    """Liquidity horizon of a multi-sector credit or equity index (MAR33.12 FAQ5).

    The weighted average of the constituents' horizons, rounded up to the shortest regulatory
    horizon that is equal to or longer than it (a 12-day average gives 20 days).
    """
    if len(weights) != len(horizons) or len(weights) == 0:
        raise ValueError("weights and horizons must be non-empty and of equal length")
    if any(w < 0.0 for w in weights) or sum(weights) <= 0.0:
        raise ValueError("weights must be non-negative with a positive sum")
    average = sum(w * h for w, h in zip(weights, horizons, strict=True)) / sum(weights)
    return next_liquidity_horizon(average)


def make_risk_factor(
    name: str,
    category: str,
    *,
    maturity_days: float | None = None,
    desk_horizon: int | None = None,
    modellable: bool = True,
) -> RiskFactor:
    """Build a RiskFactor with its MAR33.12 horizon and MAR33.14 risk class."""
    return RiskFactor(
        name=name,
        category=category,
        risk_class=broad_risk_class(category),
        liquidity_horizon=liquidity_horizon(category, maturity_days, desk_horizon),
        modellable=modellable,
    )


# ---------------------------------------------------------------------------
# Empirical VaR and ES
# ---------------------------------------------------------------------------


def _tail_mass(n: int, alpha: float) -> float:
    """n(1 - alpha), rounded so that 250 x 0.025 is exactly 6.25 and not 6.250000000000005."""
    if not 0.0 < alpha < 1.0:
        raise ValueError("alpha must be strictly between 0 and 1")
    return round(n * (1.0 - alpha), 9)


def _losses_descending(pnl: Sequence[float] | np.ndarray) -> np.ndarray:
    arr = np.asarray(pnl, dtype=float)
    if arr.ndim != 1 or arr.size == 0:
        raise ValueError("pnl must be a non-empty one-dimensional series")
    if not np.isfinite(arr).all():
        raise ValueError("pnl contains NaN or infinite values")
    return np.sort(-arr)[::-1]


def value_at_risk(pnl: Sequence[float] | np.ndarray, alpha: float) -> float:
    """Historical VaR: the lower alpha-quantile of the loss distribution, as a positive loss.

    With m = n(1 - alpha), this is the (floor(m) + 1)-th worst loss, for example the 3rd worst of
    250 at 99% and the 7th worst of 250 at 97.5%.
    Implementation choice: Basel does not prescribe the quantile estimator.
    """
    losses = _losses_descending(pnl)
    m = _tail_mass(losses.size, alpha)
    k = int(math.floor(m))
    if k >= losses.size:
        raise ValueError("alpha too low for the sample size")
    return float(losses[k])


def expected_shortfall(pnl: Sequence[float] | np.ndarray, alpha: float = ES_CONFIDENCE) -> float:
    """Historical ES at confidence alpha (MAR33.3 sets alpha = 0.975), as a positive loss.

    With m = n(1 - alpha): the average of the floor(m) worst losses plus a weight m - floor(m) on
    the next one, divided by m.
    That equals the average of the empirical VaR over confidence levels above alpha, so it is
    consistent with `value_at_risk`, continuous in alpha and coherent on the empirical measure.
    For 250 scenarios at 97.5%, m = 6.25: the six worst losses plus a quarter of the seventh, over 6.25.
    Implementation choice: Basel does not prescribe the discrete estimator.
    """
    losses = _losses_descending(pnl)
    m = _tail_mass(losses.size, alpha)
    if m <= 0.0:
        raise ValueError("alpha too high for the sample size")
    whole = int(math.floor(m))
    total = float(losses[:whole].sum())
    frac = m - whole
    if frac > 0.0:
        total += frac * float(losses[whole])
    return total / m


def overlapping_sums(daily: Sequence[float] | np.ndarray, horizon: int = BASE_HORIZON_DAYS) -> np.ndarray:
    """Rolling `horizon`-day sums along axis 0: n daily rows give n - horizon + 1 overlapping windows.

    MAR33.4(7) allows the base-horizon changes to be "determined by overlapping observations", and
    MAR33.4(5) forbids scaling from a shorter horizon, so a 10-day P&L vector must come from 10-day
    moves and not from one-day moves times sqrt(10).
    Summing is exact for additive quantities (log returns, absolute rate changes, linear P&L).
    """
    arr = np.asarray(daily, dtype=float)
    if horizon < 1:
        raise ValueError("horizon must be at least 1")
    if arr.shape[0] < horizon:
        raise ValueError("fewer daily observations than the horizon")
    csum = np.cumsum(arr, axis=0)
    out = csum[horizon - 1 :].copy()
    out[1:] -= csum[:-horizon]
    return out


def filtered_historical_returns(daily: Sequence[float] | np.ndarray, decay: float = 0.94) -> np.ndarray:
    """Volatility-updated (filtered) historical returns, per column (Hull and White 1998).

    Each daily return r_t is rescaled to today's volatility: r_t x sigma_now / sigma_t, with sigma
    from an exponentially weighted moving average of squared returns,
    sigma^2_{t+1} = decay x sigma^2_t + (1 - decay) x r_t^2, seeded with the full-sample mean square.
    sigma_t uses returns up to t - 1 and sigma_now uses all of them, so nothing looks ahead.

    Supervisory caveat (MAR32.18 FAQ1): volatility scaling "that results in a shorter observation
    period being used is not allowed"; a bank may scale up the volatility of all observations of a
    risk factor to reflect a recent stress period only after ex ante notification to the supervisor.
    The decay of 0.94 is the RiskMetrics daily convention, not a Basel parameter.
    """
    arr = np.asarray(daily, dtype=float)
    if arr.ndim not in (1, 2) or arr.shape[0] < 2:
        raise ValueError("need a one- or two-dimensional series with at least two observations")
    if not 0.0 < decay < 1.0:
        raise ValueError("decay must be strictly between 0 and 1")
    var = np.empty_like(arr)
    var[0] = np.mean(arr**2, axis=0)
    for t in range(1, arr.shape[0]):
        var[t] = decay * var[t - 1] + (1.0 - decay) * arr[t - 1] ** 2
    var_now = decay * var[-1] + (1.0 - decay) * arr[-1] ** 2
    if np.any(var <= 0.0):
        raise ValueError("a column has zero variance; it cannot be volatility-filtered")
    return arr * np.sqrt(var_now / var)


# ---------------------------------------------------------------------------
# The cascade (MAR33.4)
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class LiquidityAdjustedES:
    """The MAR33.4 calculation with its drill-down.

    `levels[j-1]` is ES_T(P, j): the 10-day ES with only the factors whose horizon is at least LH_j
    shocked (so `levels[0]` is ES_T(P), every factor shocked).
    `scaled[j-1]` is that level times sqrt((LH_j - LH_{j-1}) / T), with factor 1 for j = 1.
    `total` is the liquidity-adjusted ES, the square root of the sum of squares of `scaled`.
    """

    levels: tuple[float, ...]
    scaled: tuple[float, ...]
    total: float


def cascade_scaling_factors() -> tuple[float, ...]:
    """sqrt((LH_j - LH_{j-1}) / T) for j = 1..5, taking the j = 1 factor as 1 (MAR33.4)."""
    out = [1.0]
    for j in range(1, len(LIQUIDITY_HORIZONS)):
        out.append(math.sqrt((LIQUIDITY_HORIZONS[j] - LIQUIDITY_HORIZONS[j - 1]) / BASE_HORIZON_DAYS))
    return tuple(out)


def cascade(levels: Sequence[float]) -> LiquidityAdjustedES:
    """Liquidity-adjusted ES from the five base-horizon partial ES values (MAR33.4).

    ES = sqrt( ES_T(P)^2 + sum_{j>=2} ( ES_T(P, j) x sqrt((LH_j - LH_{j-1}) / T) )^2 )
    """
    if len(levels) != len(LIQUIDITY_HORIZONS):
        raise ValueError("need one partial ES per liquidity horizon (5 values)")
    if any(x < 0.0 for x in levels):
        raise ValueError("partial ES values are losses and must be non-negative")
    scaled = tuple(float(x) * f for x, f in zip(levels, cascade_scaling_factors(), strict=True))
    return LiquidityAdjustedES(tuple(float(x) for x in levels), scaled, math.sqrt(sum(s * s for s in scaled)))


def partial_es_levels(factor_pnl: FactorPnL, alpha: float = ES_CONFIDENCE) -> tuple[float, ...]:
    """ES_T(P, j) for j = 1..5 from factor-attributed 10-day P&L.

    Level j shocks the subset Q(p, j): the factors whose horizon is at least LH_j (MAR33.4(6)).
    A level with no factor is zero, and a level whose ES would be negative (a subset that gains in
    its own tail) is floored at zero, since a capital contribution cannot be negative.
    """
    horizons = np.array([f.liquidity_horizon for f in factor_pnl.factors])
    out = []
    for lh in LIQUIDITY_HORIZONS:
        mask = horizons >= lh
        out.append(max(0.0, expected_shortfall(factor_pnl.subset_total(mask), alpha)) if mask.any() else 0.0)
    return tuple(out)


def liquidity_adjusted_es(factor_pnl: FactorPnL, alpha: float = ES_CONFIDENCE) -> LiquidityAdjustedES:
    """The MAR33.4 liquidity-adjusted ES of a factor-attributed 10-day P&L set."""
    return cascade(partial_es_levels(factor_pnl, alpha))


def cascade_from_level_pnl(level_pnl: Sequence[Sequence[float] | np.ndarray], alpha: float = ES_CONFIDENCE) -> LiquidityAdjustedES:
    """The cascade from five full-revaluation P&L vectors, one per level j (MAR33.4(4)).

    Use this when the pricing is non-linear: vector j is the portfolio repriced with only the
    factors of horizon at least LH_j shocked and all others held constant.
    Pass an all-zero vector for a level with no factor.
    """
    if len(level_pnl) != len(LIQUIDITY_HORIZONS):
        raise ValueError("need one P&L vector per liquidity horizon (5 vectors)")
    return cascade([max(0.0, expected_shortfall(v, alpha)) for v in level_pnl])


# ---------------------------------------------------------------------------
# Analytic benchmarks (not Basel text; used to sanity-check estimators and in the notes)
# ---------------------------------------------------------------------------


def normal_var(alpha: float, sigma: float = 1.0) -> float:
    """VaR at confidence alpha of a zero-mean normal P&L: sigma x z_alpha."""
    return sigma * _STD_NORMAL.inv_cdf(alpha)


def normal_es(alpha: float, sigma: float = 1.0) -> float:
    """ES at confidence alpha of a zero-mean normal P&L: sigma x phi(z_alpha) / (1 - alpha)."""
    return sigma * _STD_NORMAL.pdf(_STD_NORMAL.inv_cdf(alpha)) / (1.0 - alpha)


def normal_es_confidence_matching_var(var_alpha: float = 0.99) -> float:
    """The confidence level at which a normal ES equals the normal VaR at `var_alpha`, by bisection."""
    target = normal_var(var_alpha)
    lo, hi = 0.5, var_alpha
    for _ in range(200):
        mid = 0.5 * (lo + hi)
        if normal_es(mid) < target:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


def student_t_pdf(x: float, nu: float) -> float:
    """Density of the standard Student-t distribution with nu degrees of freedom."""
    log_c = math.lgamma((nu + 1.0) / 2.0) - math.lgamma(nu / 2.0) - 0.5 * math.log(nu * math.pi)
    return math.exp(log_c - (nu + 1.0) / 2.0 * math.log1p(x * x / nu))


def student_t_cdf(x: float, nu: float) -> float:
    """CDF of the standard Student-t, by Gauss-Legendre quadrature of the density on [0, |x|]."""
    if nu <= 0.0:
        raise ValueError("nu must be positive")
    if x == 0.0:
        return 0.5
    nodes, weights = _GAUSS_LEGENDRE
    upper = abs(x)
    points = 0.5 * upper * (nodes + 1.0)
    log_c = math.lgamma((nu + 1.0) / 2.0) - math.lgamma(nu / 2.0) - 0.5 * math.log(nu * math.pi)
    density = np.exp(log_c - (nu + 1.0) / 2.0 * np.log1p(points * points / nu))
    half = 0.5 * upper * float(weights @ density)
    return 0.5 + half if x > 0.0 else 0.5 - half


def student_t_quantile(alpha: float, nu: float) -> float:
    """Quantile of the standard Student-t for alpha >= 0.5, by bracketing and bisection on the CDF."""
    if not 0.5 <= alpha < 1.0:
        raise ValueError("alpha must be in [0.5, 1)")
    hi = 1.0
    while student_t_cdf(hi, nu) < alpha:
        hi *= 2.0
        if hi > 1.0e6:
            raise ValueError("quantile is too far in the tail for this method")
    lo = 0.0 if hi == 1.0 else hi / 2.0
    for _ in range(100):
        mid = 0.5 * (lo + hi)
        if student_t_cdf(mid, nu) < alpha:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


def student_t_var(alpha: float, nu: float, scale: float = 1.0) -> float:
    """VaR at confidence alpha of a zero-mean Student-t P&L with the given scale."""
    return scale * student_t_quantile(alpha, nu)


def student_t_es(alpha: float, nu: float, scale: float = 1.0) -> float:
    """ES of a zero-mean Student-t P&L: scale x f(q) / (1 - alpha) x (nu + q^2) / (nu - 1), nu > 1.

    q is the alpha-quantile and f the density of the standard t (McNeil, Frey and Embrechts,
    Quantitative Risk Management, revised edition 2015, the expected shortfall examples of chapter 2).
    """
    if nu <= 1.0:
        raise ValueError("ES of a Student-t needs nu > 1")
    q = student_t_quantile(alpha, nu)
    return scale * student_t_pdf(q, nu) / (1.0 - alpha) * (nu + q * q) / (nu - 1.0)
