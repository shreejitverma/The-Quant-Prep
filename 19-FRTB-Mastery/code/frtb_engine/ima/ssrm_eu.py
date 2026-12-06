"""EU stress scenario risk measure for non-modellable risk factors: the prescribed building blocks.

MAR33.16 leaves the construction of the NMRF stress scenario to the bank and its supervisor.
The EU fills that gap with Commission Delegated Regulation (EU) 2024/397 of 20 October 2023
(OJ L, 29.1.2024), made under Article 325bk(3) of the CRR.
This module encodes its formulas, each with its article cite, so that the methods can be compared
with the plain expected shortfall of `nmrf.stress_scenario_capital`.
It is a jurisdictional module: nothing here is Basel text, and other rulebooks differ.

Conventions: a return series is the 10-business-day returns of one risk factor over the stress
period (Article 7); a calibrated shock is a positive magnitude; a loss is positive.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Sequence
from dataclasses import dataclass

from .es import BASE_HORIZON_DAYS
from .nmrf import nmrf_liquidity_horizon

SSRM_ALPHA = 0.025  # Article 11(1): alpha = 2.5%
SSRM_C_ES = 3.0  # Article 9: C_ES = 3
SSRM_UCF_BASE = 0.95  # Articles 8, 9 and 20: the factor 0.95 + 1 / sqrt(N - 1.5)
SSRM_UCF_OFFSET = 1.5
SSRM_MIN_OBS_HISTORICAL = 200  # Articles 1(a)(iv) and 3(1)(b)(i): direct and historical methods need 200 or more
SSRM_MIN_OBS_SIGMA = 12  # Article 3(1)(b)(ii): asymmetrical sigma method from 12 returns; below that, the fallback
SSRM_GRID_INNER = 0.8  # Article 3(1)(c): the grid is {4/5 CS_down, CS_down, 4/5 CS_up, CS_up}
SSRM_KAPPA_MIN = 0.9  # Article 17
SSRM_KAPPA_MAX = 5.0  # Article 17
SSRM_KAPPA_SCALE = 25.0  # Article 17: 1 / h^2 for the grid step h = 1/5
SSRM_DEFAULT_TAIL_PARAMETER = 1.04  # Article 19(c)
SSRM_FALLBACK_RW_SCALAR = 1.15  # Article 10(2)(b): risk weight x 1.15 x sqrt(10 / LH)
SSRM_OTHER_FACTOR_SCALAR = 1.35  # Article 10(6)(c): shock of a similar risk factor x 1.35 / UCF
SSRM_RHO = 0.6  # Article 16(2), the same value as MAR33.17


def es_left(series: Sequence[float], alpha: float = SSRM_ALPHA) -> float:
    """Left-tail expected shortfall estimator of Article 11(1), positive when the left tail is negative.

    ES_left(X) = -(1 / (alpha N)) x ( sum_{i=1}^{[alpha N]} X_(i) + (alpha N - [alpha N]) x X_([alpha N]+1) )

    with X_(i) the i-th smallest observation and [.] the integer part.
    Below 40 observations [alpha N] is zero and the estimate is minus the smallest observation.
    """
    values = sorted(float(x) for x in series)
    n = len(values)
    if n == 0:
        raise ValueError("empty series")
    if not 0.0 < alpha < 1.0:
        raise ValueError("alpha must be strictly between 0 and 1")
    mass = round(alpha * n, 9)
    whole = int(math.floor(mass))
    total = sum(values[:whole])
    if mass > whole:
        total += (mass - whole) * values[whole]
    return -total / mass


def es_right(series: Sequence[float], alpha: float = SSRM_ALPHA) -> float:
    """Right-tail estimator of Article 11(2): ES_right(X) = ES_left(-X)."""
    return es_left([-float(x) for x in series], alpha)


def uncertainty_compensation_factor(n: int) -> float:
    """0.95 + 1 / sqrt(N - 1.5), the estimation-error uplift of Articles 8, 9 and 20.

    It exceeds 1 for N up to 401 and falls below 1 from N = 402, tending to 0.95.
    """
    if n < 2:
        raise ValueError("need at least 2 observations")
    return SSRM_UCF_BASE + 1.0 / math.sqrt(n - SSRM_UCF_OFFSET)


@dataclass(frozen=True)
class CalibratedShocks:
    """Downward and upward calibrated shocks of one risk factor, as positive magnitudes, and the method used."""

    down: float
    up: float
    method: str
    n_down: int
    n_up: int


def historical_shocks(returns: Sequence[float]) -> CalibratedShocks:
    """Historical method (Article 8): tail ES of the returns times the uncertainty compensation factor."""
    n = len(returns)
    if n < SSRM_MIN_OBS_HISTORICAL:
        raise ValueError("the historical method needs at least 200 returns (Article 3(1)(b)(i))")
    ucf = uncertainty_compensation_factor(n)
    return CalibratedShocks(es_left(returns) * ucf, es_right(returns) * ucf, "historical", n, n)


def asymmetrical_sigma_shocks(returns: Sequence[float]) -> CalibratedShocks:
    """Asymmetrical sigma method (Article 9), for 12 to 199 returns.

    Split the returns at the median m into the subset at or below m and the subset above it.
    With mu the mean of a subset, N its size and
    sigma = sqrt( sum (Ret_i - mu)^2 / (N - 1.5) ):

        CS_down = ( -mu_down + C_ES x sigma_down ) x ( 0.95 + 1 / sqrt(N_down - 1.5) )
        CS_up   = (  mu_up   + C_ES x sigma_up   ) x ( 0.95 + 1 / sqrt(N_up   - 1.5) )
    """
    values = sorted(float(x) for x in returns)
    n = len(values)
    if n < SSRM_MIN_OBS_SIGMA:
        raise ValueError("the asymmetrical sigma method needs at least 12 returns (Article 3(1)(b)(ii))")
    mid = n // 2
    median = values[mid] if n % 2 == 1 else 0.5 * (values[mid - 1] + values[mid])
    lower = [x for x in values if x <= median]
    upper = [x for x in values if x > median]
    if len(lower) < 2 or len(upper) < 2:
        raise ValueError("each side of the median needs at least 2 returns")

    def half(subset: list[float], sign: float) -> float:
        mean = sum(subset) / len(subset)
        sigma = math.sqrt(sum((x - mean) ** 2 for x in subset) / (len(subset) - SSRM_UCF_OFFSET))
        return (sign * mean + SSRM_C_ES * sigma) * uncertainty_compensation_factor(len(subset))

    return CalibratedShocks(half(lower, -1.0), half(upper, 1.0), "asymmetrical sigma", len(lower), len(upper))


def calibrated_shocks(returns: Sequence[float]) -> CalibratedShocks:
    """Pick the method by the number of returns (Article 3(1)(b)): historical, asymmetrical sigma, or none.

    Below 12 returns the fallback method of Article 10 applies, which needs inputs this function
    does not have (a standardised risk weight or a similar risk factor), so it raises.
    """
    n = len(returns)
    if n >= SSRM_MIN_OBS_HISTORICAL:
        return historical_shocks(returns)
    if n >= SSRM_MIN_OBS_SIGMA:
        return asymmetrical_sigma_shocks(returns)
    raise ValueError("fewer than 12 returns: use the fallback method of Article 10")


def fallback_shock_from_risk_weight(risk_weight: float, liquidity_horizon_days: int) -> float:
    """Fallback for a risk factor that is also a standardised-approach risk factor (Article 10(2)).

    shock = risk weight x 1.15 x sqrt(10 / LH), the same for the downward and the upward shock.
    The division by the liquidity horizon undoes the horizon already built into the risk weight;
    the rescaling of Article 16 multiplies it back.
    """
    if risk_weight <= 0.0 or liquidity_horizon_days <= 0:
        raise ValueError("risk weight and liquidity horizon must be positive")
    return risk_weight * SSRM_FALLBACK_RW_SCALAR * math.sqrt(BASE_HORIZON_DAYS / liquidity_horizon_days)


def fallback_shock_from_similar_factor(similar_shock: float, n_similar: int) -> float:
    """Fallback from a similar risk factor with at least 12 returns (Article 10(4) to 10(6)).

    shock = similar shock x 1.35 / (0.95 + 1 / sqrt(N_other - 1.5)), where N_other is the number of
    returns (historical method) or of returns in the relevant half (asymmetrical sigma method)
    behind the similar factor's shock.
    The division removes that factor's own uncertainty compensation before 1.35 is applied.
    """
    if similar_shock <= 0.0:
        raise ValueError("the similar factor's shock must be positive")
    return similar_shock * SSRM_OTHER_FACTOR_SCALAR / uncertainty_compensation_factor(n_similar)


def tail_parameter(returns: Sequence[float], downward: bool) -> float:
    """Tail parameter phi of Article 19(a) and (b), for the historical method.

    phi = [ (1 / (alpha N)) x ( sum_{i<=[alpha N]} R_(i)^2 + (alpha N - [alpha N]) x R_([alpha N]+1)^2 ) ] / ES^2

    computed on the left tail of the returns (downward) or of their negatives (upward).
    It is the tail mean of squares over the squared tail mean, so it is at least 1.
    In every other case Article 19(c) sets phi = 1.04 (`SSRM_DEFAULT_TAIL_PARAMETER`).
    """
    values = sorted(float(x) if downward else -float(x) for x in returns)
    n = len(values)
    mass = round(SSRM_ALPHA * n, 9)
    whole = int(math.floor(mass))
    if whole < 1:
        raise ValueError("too few returns for a tail estimate")
    squares = sum(v * v for v in values[:whole])
    if mass > whole:
        squares += (mass - whole) * values[whole] ** 2
    es = es_left(values)
    return (squares / mass) / (es * es)


def nonlinearity_coefficient(loss_inner: float, loss_at_shock: float, loss_outer: float, phi: float = SSRM_DEFAULT_TAIL_PARAMETER) -> float:
    """Non-linearity coefficient kappa of Article 17(b) and (c).

    kappa = min( max( 0.9, 1 + (loss_-1 - 2 loss_0 + loss_+1) / (2 loss_0) x (phi - 1) x 25 ), 5 )

    with loss_0 the loss at the calibrated shock CS and loss_-1, loss_+1 the losses at 4/5 CS and
    6/5 CS.
    The second difference is zero for a linear position, so kappa is 1; convex losses push it above 1.
    """
    if loss_at_shock <= 0.0:
        raise ValueError("the loss at the calibrated shock must be positive")
    curvature = (loss_inner - 2.0 * loss_at_shock + loss_outer) / (2.0 * loss_at_shock)
    return min(max(SSRM_KAPPA_MIN, 1.0 + curvature * (phi - 1.0) * SSRM_KAPPA_SCALE), SSRM_KAPPA_MAX)


@dataclass(frozen=True)
class StepwiseScenario:
    """Outcome of the stepwise method for one risk factor (Articles 3, 16 and 17)."""

    shock: float  # signed extreme scenario of future shock: negative for a downward move
    stress_loss: float  # SS: the loss at that shock, before rescaling
    kappa: float
    grid: tuple[tuple[float, float], ...]  # (signed shock, loss) for the four grid points


def stepwise_scenario(
    loss: Callable[[float], float], shocks: CalibratedShocks, phi: float = SSRM_DEFAULT_TAIL_PARAMETER
) -> StepwiseScenario:
    """Stepwise method (Article 3): the worst loss over the four-point grid, and its kappa.

    `loss(shock)` is the portfolio loss when the risk factor moves by the signed `shock` with every
    other risk factor unchanged (Article 13(1)).
    Kappa is 1 when the worst point is an inner one (4/5 of a calibrated shock, Article 17(a)),
    and otherwise comes from the losses at 4/5, 1 and 6/5 of that calibrated shock.
    """
    points = (-SSRM_GRID_INNER * shocks.down, -shocks.down, SSRM_GRID_INNER * shocks.up, shocks.up)
    grid = tuple((p, float(loss(p))) for p in points)
    worst_shock, worst_loss = max(grid, key=lambda item: item[1])
    kappa = 1.0
    if worst_loss > 0.0 and worst_shock in (-shocks.down, shocks.up):
        kappa = nonlinearity_coefficient(float(loss(0.8 * worst_shock)), worst_loss, float(loss(1.2 * worst_shock)), phi)
    return StepwiseScenario(worst_shock, worst_loss, kappa, grid)


def rescaled_stress_scenario(stress_loss: float, liquidity_horizon_days: int, multiplier: float) -> float:
    """Rescaled stress scenario risk measure of Article 16(1).

    RSS = max( 0, sqrt(LH_adj / 10) x SS x multiplier ), with LH_adj = max(20, LH)

    where the multiplier is kappa for the stepwise method and the uncertainty compensation factor
    for the direct method.
    The square-root-of-time scaling to the liquidity horizon is prescribed here, unlike in MAR33.16.
    """
    horizon = nmrf_liquidity_horizon(liquidity_horizon_days)
    return max(0.0, math.sqrt(horizon / BASE_HORIZON_DAYS) * stress_loss * multiplier)


def direct_method(losses: Sequence[float], liquidity_horizon_days: int) -> float:
    """Direct method (Articles 2, 16(1)(c) and 20): right-tail ES of at least 200 losses, times the UCF, rescaled."""
    n = len(losses)
    if n < SSRM_MIN_OBS_HISTORICAL:
        raise ValueError("the direct method needs at least 200 losses (Article 1(a)(iv))")
    return rescaled_stress_scenario(es_right(losses), liquidity_horizon_days, uncertainty_compensation_factor(n))
