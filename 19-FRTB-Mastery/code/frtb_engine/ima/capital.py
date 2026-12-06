"""IMA capital aggregation (MAR33.13 to MAR33.15 and MAR33.40 to MAR33.46).

The chain, with the paragraph that defines each link:

    IMCC(C)   = ES_R,S x max(1, ES_F,C / ES_R,C)                         bank-wide, unconstrained (MAR33.6, MAR33.13)
    IMCC(C_i) = ES_R,S,i x max(1, ES_F,C,i / ES_R,C,i)                   per broad risk class (MAR33.14)
    IMCC      = rho x IMCC(C) + (1 - rho) x sum_i IMCC(C_i), rho = 0.5   (MAR33.15)
    C_A       = max( IMCC_{t-1} + SES_{t-1} ; m_c x IMCC_avg + SES_avg ) (MAR33.41), 60-day averages
    DRC       = max( latest ; 12-week average )                          (MAR33.22)
    IMA_G,A   = C_A + DRC                                                (MAR33.43)
    surcharge = k x max(0, SA_G,A - IMA_G,A), k = 0.5 x sum_amber SA_i / sum_green+amber SA_i   (MAR33.45)
    ACR_total = min( IMA_G,A + surcharge + C_U ; SA_all desks ) + max( 0 ; IMA_G,A - SA_G,A )    (MAR33.43)
    RWA       = 12.5 x ACR_total                                         (MAR33.46)

C_U is the standardised capital of the desks outside the model (MAR33.40).

The module also carries three things that sit around that chain: the weekly-ratio form of IMCC
(MAR33.15 FAQ1), the quarter-to-quarter desk zone rule (MAR32.43, MAR32.44) and the output floor
of RBC20.4, which is applied to the bank's total RWA and not inside the market risk formula.
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from .backtest import MC_BASE, DeskBacktest, desk_backtest
from .drc_ima import drc_capital_requirement
from .pla import PlaResult, pla_test
from .stress import stress_calibrated_es
from .types import BroadRiskClass, DeskRecord, Zone

IMCC_RHO = 0.5  # MAR33.15(2): the relative weight assigned to the firm's internal model
CAPITAL_AVERAGE_DAYS = 60  # MAR33.41: average of the previous 60 days
AMBER_SURCHARGE_SCALE = 0.5  # MAR33.45(1): k = 0.5 x sum of amber SA_i / sum of green and amber SA_i
MIN_IMA_SHARE = 0.10  # MAR32.2: at least 10% of aggregated market risk capital from IMA-eligible desks
RWA_MULTIPLIER = 12.5  # MAR33.46
OUTPUT_FLOOR = 0.725  # RBC20.4(2): 72.5% of RWA computed with only the standardised approaches of RBC20.11


@dataclass(frozen=True)
class EsTriple:
    """The three ES numbers behind one stress-calibrated ES (MAR33.6): ES_R,S, ES_F,C and ES_R,C."""

    reduced_stressed: float
    full_current: float
    reduced_current: float

    @property
    def stress_calibrated(self) -> float:
        return stress_calibrated_es(self.reduced_stressed, self.full_current, self.reduced_current)


@dataclass(frozen=True)
class ImccResult:
    """IMCC with its drill-down (MAR33.15)."""

    unconstrained: float  # IMCC(C)
    by_class: Mapping[BroadRiskClass, float]  # IMCC(C_i)
    rho: float

    @property
    def constrained(self) -> float:
        """Sum of the partial, non-diversifiable risk-class charges (MAR33.14)."""
        return sum(self.by_class.values())

    @property
    def total(self) -> float:
        return self.rho * self.unconstrained + (1.0 - self.rho) * self.constrained

    @property
    def undiversified_ratio(self) -> float:
        """Sum of the risk-class charges over the bank-wide charge: the ratio MAR33.15 FAQ1 allows to be updated weekly."""
        if self.unconstrained <= 0.0:
            raise ValueError("the ratio needs a positive unconstrained IMCC(C)")
        return self.constrained / self.unconstrained


def imcc_from_weekly_ratio(unconstrained: float, undiversified_ratio: float, rho: float = IMCC_RHO) -> float:
    """IMCC = IMCC(C) x (rho + (1 - rho) x ratio) (MAR33.15 FAQ1).

    IMCC(C) is computed daily; `undiversified_ratio`, the sum of the IMCC(C_i) over IMCC(C), may be
    refreshed weekly provided that does not systematically understate risk.
    """
    if not (math.isfinite(unconstrained) and math.isfinite(undiversified_ratio)) or unconstrained < 0.0 or undiversified_ratio < 0.0:
        raise ValueError("IMCC(C) and the ratio must be finite and non-negative")
    if not 0.0 <= rho <= 1.0:
        raise ValueError("rho must be in [0, 1]")
    return unconstrained * (rho + (1.0 - rho) * undiversified_ratio)


def imcc(unconstrained: float, by_class: Mapping[BroadRiskClass, float], rho: float = IMCC_RHO) -> ImccResult:
    """IMCC = rho x IMCC(C) + (1 - rho) x sum_i IMCC(C_i) (MAR33.15)."""
    if not all(math.isfinite(v) and v >= 0.0 for v in (unconstrained, *by_class.values())):
        raise ValueError("IMCC components must be finite and non-negative")
    if not 0.0 <= rho <= 1.0:
        raise ValueError("rho must be in [0, 1]")
    return ImccResult(float(unconstrained), dict(by_class), rho)


def imcc_from_es(portfolio: EsTriple, by_class: Mapping[BroadRiskClass, EsTriple], rho: float = IMCC_RHO) -> ImccResult:
    """IMCC from the ES triples: each IMCC term is ES_R,S x max(1, ES_F,C / ES_R,C) (MAR33.15).

    The risk-class ES_R,S,i must use the same stress period as the portfolio ES_R,S (MAR33.15(1)).
    """
    return imcc(portfolio.stress_calibrated, {rc: t.stress_calibrated for rc, t in by_class.items()}, rho)


@dataclass(frozen=True)
class ModelledCapital:
    """C_A of MAR33.41 and its two candidates."""

    most_recent: float  # IMCC_{t-1} + SES_{t-1}
    averaged: float  # m_c x IMCC_avg + SES_avg
    multiplier: float

    @property
    def value(self) -> float:
        return max(self.most_recent, self.averaged)


def modelled_capital(imcc_series: Sequence[float], ses_series: Sequence[float], multiplier: float = MC_BASE) -> ModelledCapital:
    """C_A = max( IMCC_{t-1} + SES_{t-1} ; m_c x IMCC_avg + SES_avg ) (MAR33.41).

    Both series are chronological with the most recent observation (t-1) last; the averages use the
    last 60 values (all of them if fewer are supplied).
    The multiplier applies to IMCC only, not to SES.
    MAR33.41 says "weighted average" in words but its formula uses plain averages IMCC_avg and
    SES_avg; a simple average is used here.
    The multiplier is at least 1.5 (MAR33.42).
    """
    if len(imcc_series) == 0 or len(imcc_series) != len(ses_series):
        raise ValueError("need matching non-empty IMCC and SES series")
    if not math.isfinite(multiplier) or multiplier < MC_BASE:
        raise ValueError("the multiplication factor must be finite and at least 1.5 (MAR33.42)")
    if not all(math.isfinite(x) for x in (*imcc_series, *ses_series)):
        raise ValueError("IMCC and SES series must be finite: a NaN would drop the averaged branch from the max")
    imcc_recent = list(imcc_series)[-CAPITAL_AVERAGE_DAYS:]
    ses_recent = list(ses_series)[-CAPITAL_AVERAGE_DAYS:]
    most_recent = float(imcc_series[-1]) + float(ses_series[-1])
    averaged = multiplier * sum(imcc_recent) / len(imcc_recent) + sum(ses_recent) / len(ses_recent)
    return ModelledCapital(most_recent, averaged, multiplier)


@dataclass(frozen=True)
class DeskStatus:
    """A desk's eligibility for the model after backtesting and the PLA test."""

    name: str
    backtest: DeskBacktest
    pla: PlaResult

    @property
    def eligible(self) -> bool:
        """Stays on the IMA: passes desk backtesting (MAR32.19) and is not in the PLA red zone (MAR32.43)."""
        return self.backtest.passes and self.pla.zone is not Zone.RED

    @property
    def zone(self) -> Zone:
        """Green or amber for an eligible desk (MAR33.41); red for any desk that goes to the standardised approach."""
        return self.pla.zone if self.eligible else Zone.RED


def desk_status(desk: DeskRecord) -> DeskStatus:
    """Run desk-level backtesting and the PLA test on a desk's most recent 250 days.

    This is a point-in-time classification.
    The path-dependent rules are for the caller to track: a desk leaves the amber zone, or returns
    from the standardised approach, only once it is back in the PLA green zone and has met the
    backtesting requirement over the past 12 months (MAR32.43, MAR32.44).
    """
    return DeskStatus(
        name=desk.name,
        backtest=desk_backtest(desk.apl, desk.hpl, desk.var_99, desk.var_975),
        pla=pla_test(desk.hpl, desk.rtpl),
    )


def next_desk_zone(previous: Zone, pla_zone: Zone, backtest_passes: bool) -> Zone:
    """A desk's zone for the coming quarter from its previous zone and this quarter's tests (MAR32.19, MAR32.43, MAR32.44).

    Red here means "capitalised under the standardised approach", whatever the cause.
    - A desk that fails desk-level backtesting goes to the standardised approach (MAR32.19).
    - A desk already out of the model returns only with a green PLA outcome and a passed backtest
      over the past 12 months (MAR32.43(2)); an amber outcome does not readmit it.
    - Otherwise the desk takes the zone of its PLA metrics: an amber desk that produces green
      metrics and passes backtesting is green again (MAR32.44(1)).
    """
    if not backtest_passes:
        return Zone.RED
    if previous is Zone.RED:
        return Zone.GREEN if pla_zone is Zone.GREEN else Zone.RED
    return pla_zone


@dataclass(frozen=True)
class Surcharge:
    """The PLA amber-zone capital surcharge (MAR33.45)."""

    k: float
    amount: float


def amber_surcharge(sa_by_desk: Mapping[str, float], zones: Mapping[str, Zone], sa_ga: float, ima_ga: float) -> Surcharge:
    """Capital surcharge = k x max(0, SA_G,A - IMA_G,A), k = 0.5 x sum_amber SA_i / sum_green+amber SA_i (MAR33.45).

    `sa_by_desk` holds the standalone standardised capital SA_i of each desk and `zones` its zone;
    red desks are ignored because they are outside the model.
    `sa_ga` is the standardised capital of all green and amber desks taken together as one
    portfolio, which is generally less than the sum of the SA_i because the standardised approach
    diversifies across desks; `ima_ga` is C_A + DRC for the same desks.
    """
    if set(sa_by_desk) != set(zones):
        raise ValueError("sa_by_desk and zones must cover the same desks")
    if not all(math.isfinite(v) and v >= 0.0 for v in (*sa_by_desk.values(), sa_ga, ima_ga)):
        raise ValueError("capital amounts must be finite and non-negative")
    amber = sum(sa_by_desk[d] for d, z in zones.items() if z is Zone.AMBER)
    in_model = sum(sa_by_desk[d] for d, z in zones.items() if z is not Zone.RED)
    if in_model <= 0.0:
        return Surcharge(0.0, 0.0)
    k = AMBER_SURCHARGE_SCALE * amber / in_model
    return Surcharge(k, k * max(0.0, sa_ga - ima_ga))


@dataclass(frozen=True)
class AggregateCapital:
    """ACR_total of MAR33.43 with its components."""

    c_a: float
    drc: float
    surcharge: float
    c_u: float
    sa_all_desks: float
    sa_ga: float

    @property
    def ima_ga(self) -> float:
        """IMA_G,A = C_A + DRC (MAR33.43)."""
        return self.c_a + self.drc

    @property
    def acr_total(self) -> float:
        """min( IMA_G,A + surcharge + C_U ; SA_all desks ) + max( 0 ; IMA_G,A - SA_G,A ) (MAR33.43)."""
        capped = min(self.ima_ga + self.surcharge + self.c_u, self.sa_all_desks)
        return capped + max(0.0, self.ima_ga - self.sa_ga)

    @property
    def uncapped(self) -> float:
        """IMA_G,A + surcharge + C_U: the simple sum inside the min of MAR33.43."""
        return self.ima_ga + self.surcharge + self.c_u

    @property
    def cap_binds(self) -> bool:
        """True when the simple sum exceeds the all-desk standardised requirement, so the min returns SA_all desks."""
        return self.uncapped > self.sa_all_desks

    @property
    def add_back(self) -> float:
        """max(0, IMA_G,A - SA_G,A): the excess of the model over the standardised number for the same desks."""
        return max(0.0, self.ima_ga - self.sa_ga)

    @property
    def rwa(self) -> float:
        """Risk-weighted assets: 12.5 x the capital requirement (MAR33.46)."""
        return RWA_MULTIPLIER * self.acr_total


def aggregate_capital(
    *,
    c_a: float,
    drc: float,
    surcharge: float,
    c_u: float,
    sa_all_desks: float,
    sa_ga: float,
) -> AggregateCapital:
    """Assemble ACR_total (MAR33.43).

    `c_u` is the standardised capital of the desks outside the model (MAR33.40), `sa_all_desks` the
    standardised capital of every desk of the bank together, and `sa_ga` that of the green and
    amber desks together.
    The first term caps the mixed requirement at the all-standardised number; the second adds back
    any excess of the model's own number over the standardised number for the same desks, so a
    model that costs more than the standardised approach is never capped away entirely.
    """
    amounts = (c_a, drc, surcharge, c_u, sa_all_desks, sa_ga)
    if not all(math.isfinite(x) and x >= 0.0 for x in amounts):
        raise ValueError("capital amounts must be finite and non-negative: min() and max() drop a NaN silently")
    return AggregateCapital(*(float(x) for x in amounts))


def total_ima_capital(
    imcc_series: Sequence[float],
    ses_series: Sequence[float],
    drc_weekly: Sequence[float],
    multiplier: float = MC_BASE,
) -> tuple[ModelledCapital, float]:
    """C_A (MAR33.41) and the DRC requirement (MAR33.22); their sum is IMA_G,A."""
    return modelled_capital(imcc_series, ses_series, multiplier), drc_capital_requirement(drc_weekly)


def ima_share(ima_eligible_capital: float, acr_total: float) -> float:
    """Share of the aggregated market risk capital requirement that comes from IMA-eligible desks.

    MAR32.2 requires at least 10%, assessed quarterly, for the bank to remain eligible for the IMA.
    The text does not give a formula; the reading here is capital of the eligible desks
    (IMA_G,A plus any surcharge) over ACR_total.
    """
    if acr_total <= 0.0:
        raise ValueError("ACR_total must be positive")
    return ima_eligible_capital / acr_total


def meets_min_ima_share(ima_eligible_capital: float, acr_total: float) -> bool:
    """True when the IMA share is at least 10% (MAR32.2)."""
    return ima_share(ima_eligible_capital, acr_total) >= MIN_IMA_SHARE


def marginal_sa_aggregate(ima_ga: float, sa_all_desks: float, sa_ga: float) -> float:
    """IMA_G,A + (SA_all desks - SA_G,A). Not the Basel formula: a jurisdictional variant.

    The standardised requirement of the desks outside the model is replaced by the marginal
    standardised requirement they add to the whole book, so diversification between modelled and
    non-modelled desks inside the standardised approach is kept.
    The US proposal of March 2026 uses this form for its non-default requirement (proposed
    section __.204(c)), and the PRA proposed the same adjustment in CP9/26 (June 2026).
    Basel MAR33.43 instead adds C_U, the standalone standardised requirement of those desks.
    """
    amounts = (ima_ga, sa_all_desks, sa_ga)
    if not all(math.isfinite(x) for x in amounts) or min(amounts) < 0.0:
        raise ValueError("capital amounts must be finite and non-negative")
    return ima_ga + (sa_all_desks - sa_ga)


def floored_rwa(nominated_rwa: float, standardised_rwa: float, floor: float = OUTPUT_FLOOR) -> float:
    """Bank-wide RWA after the output floor: max(nominated RWA, 72.5% of all-standardised RWA) (RBC20.4).

    Both arguments are totals across credit, market and operational risk.
    For a bank that uses the IMA, the market risk element of `standardised_rwa` is the standardised
    approach for all desks (RBC20.11(5)), that is 12.5 x SA_all desks.
    """
    if not (math.isfinite(nominated_rwa) and math.isfinite(standardised_rwa)) or nominated_rwa < 0.0 or standardised_rwa < 0.0:
        raise ValueError("RWA amounts must be finite and non-negative")
    if not 0.0 <= floor <= 1.0:
        raise ValueError("floor must be in [0, 1]")
    return max(nominated_rwa, floor * standardised_rwa)
