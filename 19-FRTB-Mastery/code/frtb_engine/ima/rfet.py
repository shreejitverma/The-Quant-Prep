"""The risk factor eligibility test, RFET (MAR31.12 to MAR31.18).

A risk factor may enter the ES model only if it passes the RFET, a count of real price
observations (MAR31.12); passing is necessary, not sufficient, because the seven modellability
principles of MAR31.26 still apply.
A factor that fails is a non-modellable risk factor (NMRF) and is capitalised by a stress scenario
(see `nmrf.py`).

The test (MAR31.13), with at most one observation counted per day:
1. at least 24 real price observations per year, and over the previous 12 months no 90-day period
   with fewer than four; or
2. at least 100 real price observations over the previous 12 months.

Implementation choices that are not Basel text: "12 months" is 365 calendar days ending on the
assessment date, and a "90-day period" is any 90 consecutive calendar days that lie wholly inside
those 12 months.
National rulebooks transpose these counts with their own definitions of a verifiable price and of
the periods; this module encodes the Basel text only.
"""

from __future__ import annotations

import bisect
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from enum import Enum

RFET_MIN_OBS_PER_YEAR = 24  # MAR31.13(1)
RFET_MIN_OBS_PER_90_DAYS = 4  # MAR31.13(1): no 90-day period with fewer than four observations
RFET_GAP_WINDOW_DAYS = 90  # MAR31.13(1)
RFET_ALT_MIN_OBS = 100  # MAR31.13(2)
RFET_WINDOW_DAYS = 365  # "previous 12 months" as calendar days: implementation choice
RFET_MAX_LAG_DAYS = 31  # MAR31.13 footnote 2 and FAQ1: RFET and ES calibration periods differ by at most one month

# MAR31.16 Table 1: regulatory bucketing approach, lower edges; the last bucket is open-ended
# (row D ends at delta = 1.00).
RFET_BUCKET_EDGES: dict[str, tuple[float, ...]] = {
    "A": (0.0, 0.75, 1.5, 4.0, 7.0, 12.0, 18.0, 25.0, 35.0),  # IR, FX, commodity: one maturity dimension, years
    "B": (0.0, 0.75, 4.0, 10.0, 18.0, 30.0),  # IR, FX, commodity: several maturity dimensions, years
    "C": (0.0, 1.5, 3.5, 7.5, 15.0),  # credit spread and equity maturities; implied volatility expiry, years
    "D": (0.0, 0.05, 0.3, 0.7, 0.95),  # strike dimension as option delta
}


class PriceEvidence(str, Enum):
    """What a price observation is backed by (MAR31.12)."""

    OWN_TRANSACTION = "own transaction"  # MAR31.12(1): the institution itself transacted
    THIRD_PARTY_TRANSACTION = "third-party transaction"  # MAR31.12(2): verifiable arms-length transaction
    COMMITTED_QUOTE = "committed quote"  # MAR31.12(3): collected and verified through a vendor, platform or exchange
    VENDOR_PRICE = "vendor price"  # MAR31.12(4): processed through, or evidenced by, a third-party vendor
    COLLATERAL_VALUATION = "collateral reconciliation or valuation"  # MAR31.12: cannot be a real price
    INDICATIVE_QUOTE = "indicative quote"  # not committed, so it meets none of the criteria


_REAL_EVIDENCE = frozenset(
    {
        PriceEvidence.OWN_TRANSACTION,
        PriceEvidence.THIRD_PARTY_TRANSACTION,
        PriceEvidence.COMMITTED_QUOTE,
        PriceEvidence.VENDOR_PRICE,
    }
)


@dataclass(frozen=True)
class PriceObservation:
    """One candidate real price observation for a risk factor or bucket."""

    day: date
    evidence: PriceEvidence
    source: str = ""


def is_real_price(evidence: PriceEvidence) -> bool:
    """True when the evidence type meets one of the MAR31.12 criteria.

    A vendor price also needs the vendor conditions of MAR31.12(4) and MAR31.14 (identifiers,
    observation dates, an audit of the vendor); those are governance facts the caller must check.
    """
    return evidence in _REAL_EVIDENCE


def real_price_days(observations: Iterable[PriceObservation]) -> list[date]:
    """Sorted distinct days that have at least one real price (one observation per day counts, MAR31.13)."""
    return sorted({obs.day for obs in observations if is_real_price(obs.evidence)})


@dataclass(frozen=True)
class RfetResult:
    """Outcome of the RFET for one risk factor or bucket, with the counts behind it."""

    observation_days: int  # distinct observation days in the previous 12 months
    observations_per_year: float  # distinct days per year over the calibration period
    min_obs_in_90_days: int  # fewest observations in any 90-day period inside the previous 12 months
    passes_24_rule: bool  # MAR31.13(1); with a non-default min_obs_per_year, that count replaces 24
    passes_100_rule: bool  # MAR31.13(2)

    @property
    def modellable(self) -> bool:
        """Passes the RFET; the MAR31.26 principles must still be met before the factor enters the ES model."""
        return self.passes_24_rule or self.passes_100_rule


def rfet(
    observation_days: Iterable[date],
    assessment: date,
    calibration_start: date | None = None,
    calibration_end: date | None = None,
    *,
    min_obs_per_year: int = RFET_MIN_OBS_PER_YEAR,
) -> RfetResult:
    """Run the RFET on real price observation dates (MAR31.13).

    The 24-per-year count is "measured over the period used to calibrate the current ES model";
    pass that period as `calibration_start` and `calibration_end` (both inclusive).
    Footnote 2 lets the RFET period differ from the calibration period by up to one month when
    observations arrive with a lag, which is why the two periods are separate arguments.
    Without them, the count uses the 365 days ending on the assessment date.
    The 90-day condition and the 100-observation alternative always use those 365 days.

    `min_obs_per_year` is 24 in the Basel text.
    It is a parameter only so that proposed national variants can be studied, such as the count of
    16 for risk factors with a liquidity horizon above 20 days in the PRA's CP9/26 (June 2026);
    the four-in-90-days condition and the 100-observation alternative are unchanged by it.
    """
    if min_obs_per_year < 1:
        raise ValueError("min_obs_per_year must be at least 1")
    trailing_start = assessment - timedelta(days=RFET_WINDOW_DAYS - 1)
    if calibration_start is None:
        calibration_start = trailing_start
    if calibration_end is None:
        calibration_end = assessment
    if calibration_start > calibration_end:
        raise ValueError("calibration_start must not be after calibration_end")
    days = sorted(set(observation_days))
    trailing = [d for d in days if trailing_start <= d <= assessment]
    in_calibration = sum(1 for d in days if calibration_start <= d <= calibration_end)
    calibration_years = ((calibration_end - calibration_start).days + 1) / RFET_WINDOW_DAYS
    per_year = in_calibration / calibration_years

    min_90 = len(trailing)
    start = trailing_start
    last_start = assessment - timedelta(days=RFET_GAP_WINDOW_DAYS - 1)
    while start <= last_start:
        end = start + timedelta(days=RFET_GAP_WINDOW_DAYS - 1)
        count = bisect.bisect_right(trailing, end) - bisect.bisect_left(trailing, start)
        min_90 = min(min_90, count)
        start += timedelta(days=1)

    passes_24 = per_year >= min_obs_per_year and min_90 >= RFET_MIN_OBS_PER_90_DAYS
    passes_100 = len(trailing) >= RFET_ALT_MIN_OBS
    return RfetResult(len(trailing), per_year, min_90, passes_24, passes_100)


def rfet_from_observations(observations: Iterable[PriceObservation], assessment: date) -> RfetResult:
    """The RFET on raw observations: drop the ones that are not real prices, then count days."""
    return rfet(real_price_days(observations), assessment)


def regulatory_bucket(row: str, value: float) -> int:
    """1-based bucket number under the regulatory bucketing approach (MAR31.16 Table 1).

    Rows A, B and C take a maturity or expiry in years; row D takes an option delta in [0, 1).
    Buckets are closed on the left and open on the right, as in the table (0.75 <= t < 1.5).
    """
    if row not in RFET_BUCKET_EDGES:
        raise KeyError(f"unknown bucket row: {row!r}")
    if value < 0.0 or (row == "D" and value >= 1.0):
        raise ValueError("value outside the bucket range")
    return bisect.bisect_right(RFET_BUCKET_EDGES[row], value)


def bucket_index(edges: Sequence[float], value: float) -> int:
    """1-based bucket number for ascending lower edges; buckets are left-closed and the last is open-ended."""
    if len(edges) == 0 or any(b <= a for a, b in zip(edges, edges[1:], strict=False)):
        raise ValueError("edges must be a non-empty strictly increasing sequence")
    if value < edges[0]:
        raise ValueError("value below the first bucket edge")
    return bisect.bisect_right(list(edges), value)


def rfet_by_edges(
    edges: Sequence[float],
    observations: Iterable[tuple[date, float]],
    assessment: date,
    *,
    min_obs_per_year: int = RFET_MIN_OBS_PER_YEAR,
) -> Mapping[int, RfetResult]:
    """The RFET per bucket for any set of non-overlapping buckets given by their lower edges.

    This is the counting step of both bucketing approaches of MAR31.16: pass a row of
    `RFET_BUCKET_EDGES` for the regulatory approach, or the bank's own edges for the own bucketing
    approach, under which each bucket must hold exactly one risk factor of the RTPL (MAR31.16(1)).
    Each observation is counted in a single bucket (MAR31.18), and buckets with no observation are
    reported as failures.
    """
    by_bucket: dict[int, list[date]] = {b: [] for b in range(1, len(edges) + 1)}
    for day, value in observations:
        by_bucket[bucket_index(edges, value)].append(day)
    return {bucket: rfet(days, assessment, min_obs_per_year=min_obs_per_year) for bucket, days in by_bucket.items()}


def rfet_by_bucket(row: str, observations: Iterable[tuple[date, float]], assessment: date) -> Mapping[int, RfetResult]:
    """The RFET per regulatory bucket for a curve (MAR31.16(2), MAR31.17).

    `observations` are (day, maturity or delta) pairs of real prices.
    Every observation allocated to a bucket counts for any risk factor in that bucket (MAR31.17),
    so a 4.5-year and a 6-year trade both support every curve point in bucket 4 of row A.
    Each observation is counted in a single bucket (MAR31.18).
    Buckets with no observation are reported too, as failures.
    """
    by_bucket: dict[int, list[date]] = {b: [] for b in range(1, len(RFET_BUCKET_EDGES[row]) + 1)}
    for day, value in observations:
        by_bucket[regulatory_bucket(row, value)].append(day)
    return {bucket: rfet(days, assessment) for bucket, days in by_bucket.items()}
