"""Stress-scenario capital for non-modellable risk factors, SES (MAR33.16 and MAR33.17).

Each NMRF gets a stress scenario "calibrated to be at least as prudent as the ES calibration used
for modelled risks (ie a loss calibrated to a 97.5% confidence threshold over a period of stress)"
(MAR33.16).
The Basel text does not prescribe how to build that scenario; jurisdictions add their own detail
(in the EU, the stress scenario risk measure of Article 325bk CRR and its technical standards).
`stress_scenario_capital` is therefore a simple, clearly labelled implementation choice, while the
liquidity-horizon floor and the aggregation formula below are Basel text.
"""

from __future__ import annotations

import math
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from enum import Enum

import numpy as np

from .es import BASE_HORIZON_DAYS, ES_CONFIDENCE, LIQUIDITY_HORIZONS, expected_shortfall

NMRF_MIN_LH_DAYS = 20  # MAR33.16(1): the greater of the MAR33.12 horizon and 20 days
SES_RHO = 0.6  # MAR33.17(4)


class NmrfKind(str, Enum):
    """Which term of the MAR33.17 aggregation a non-modellable risk factor falls in."""

    IDIOSYNCRATIC_CREDIT = "idiosyncratic credit spread"  # the I factors, zero correlation (MAR33.16(2))
    IDIOSYNCRATIC_EQUITY = "idiosyncratic equity"  # the J factors, zero correlation (MAR33.16(2))
    OTHER = "other"  # the K factors, aggregated with rho = 0.6


@dataclass(frozen=True)
class NmrfCharge:
    """The stress scenario capital requirement of one NMRF (or one bucket, where MAR33.16 allows)."""

    name: str
    kind: NmrfKind
    ses: float

    def __post_init__(self) -> None:
        if self.ses < 0.0 or not math.isfinite(self.ses):
            raise ValueError("a stress scenario capital requirement must be a finite non-negative loss")


@dataclass(frozen=True)
class SesResult:
    """The three terms of MAR33.17 and their sum."""

    idiosyncratic_credit: float
    idiosyncratic_equity: float
    other: float

    @property
    def total(self) -> float:
        return self.idiosyncratic_credit + self.idiosyncratic_equity + self.other


def nmrf_liquidity_horizon(liquidity_horizon_days: int) -> int:
    """Stress-scenario horizon of an NMRF: the greater of its MAR33.12 horizon and 20 days (MAR33.16(1))."""
    if liquidity_horizon_days not in LIQUIDITY_HORIZONS:
        raise ValueError("liquidity horizon must be one of 10, 20, 40, 60, 120 days")
    return max(liquidity_horizon_days, NMRF_MIN_LH_DAYS)


def stress_scenario_capital(
    stress_pnl_10d: Sequence[float] | np.ndarray,
    liquidity_horizon_days: int,
    *,
    max_possible_loss: float | None = None,
    alpha: float = ES_CONFIDENCE,
) -> float:
    """A simple stress scenario capital number for one NMRF. Implementation choice, not Basel text.

    Takes the portfolio's 10-day P&L from shocking only this risk factor over the 12-month stress
    period chosen for its risk class (MAR33.16: one common period per risk class), computes the
    97.5% ES, and scales it by sqrt(max(LH, 20) / 10) to the NMRF horizon of MAR33.16(1).
    The square-root-of-time scaling is an assumption of this function.
    An NMRF usually has too few observations for this to be done on its own history, which is why
    real implementations shock a proxy, a fitted distribution or an extreme-move scenario instead.

    `max_possible_loss` is the fallback of MAR33.16(3): when no scenario acceptable to the
    supervisor can be produced the bank must use the maximum possible loss, so pass it and it is
    returned as is.
    """
    if max_possible_loss is not None:
        if not math.isfinite(max_possible_loss) or max_possible_loss < 0.0:
            raise ValueError("max_possible_loss must be finite and non-negative")
        return float(max_possible_loss)
    horizon = nmrf_liquidity_horizon(liquidity_horizon_days)
    es_10d = max(0.0, expected_shortfall(stress_pnl_10d, alpha))
    return es_10d * math.sqrt(horizon / BASE_HORIZON_DAYS)


def ses_aggregate_values(
    idiosyncratic_credit: Sequence[float],
    idiosyncratic_equity: Sequence[float],
    other: Sequence[float],
    rho: float = SES_RHO,
) -> SesResult:
    """Aggregate NMRF capital (MAR33.17).

    SES = sqrt(sum_i ISES_i^2) + sqrt(sum_j ISES_j^2) + sqrt( (rho x sum_k SES_k)^2 + (1 - rho^2) x sum_k SES_k^2 )

    The first two terms are the idiosyncratic credit spread and idiosyncratic equity NMRFs that the
    bank has shown may be aggregated with zero correlation (MAR33.16(2)); a factor without that
    demonstration belongs in `other`.
    The third term lies between the zero-correlation sum (rho = 0) and the simple sum (rho = 1).
    """
    for values in (idiosyncratic_credit, idiosyncratic_equity, other):
        if not all(math.isfinite(v) and v >= 0.0 for v in values):
            raise ValueError("stress scenario capital requirements must be finite and non-negative")
    if not 0.0 <= rho <= 1.0:
        raise ValueError("rho must be in [0, 1]")
    term_i = math.sqrt(sum(v * v for v in idiosyncratic_credit))
    term_j = math.sqrt(sum(v * v for v in idiosyncratic_equity))
    total_k = sum(other)
    squares_k = sum(v * v for v in other)
    term_k = math.sqrt((rho * total_k) ** 2 + (1.0 - rho * rho) * squares_k)
    return SesResult(term_i, term_j, term_k)


def ses_aggregate(charges: Iterable[NmrfCharge], rho: float = SES_RHO) -> SesResult:
    """MAR33.17 aggregation of typed NMRF charges."""
    by_kind: dict[NmrfKind, list[float]] = {kind: [] for kind in NmrfKind}
    for charge in charges:
        by_kind[charge.kind].append(charge.ses)
    return ses_aggregate_values(
        by_kind[NmrfKind.IDIOSYNCRATIC_CREDIT],
        by_kind[NmrfKind.IDIOSYNCRATIC_EQUITY],
        by_kind[NmrfKind.OTHER],
        rho,
    )
