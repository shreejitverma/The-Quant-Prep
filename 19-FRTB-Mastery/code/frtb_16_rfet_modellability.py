"""Numbers for note 16, the Risk Factor Eligibility Test and Modellability Data.

Prints and asserts every number the note quotes, using `frtb_engine.ima.rfet` and checking each
result against an independent route (a brute-force day counter written without the engine, exact
binomial tails, exact fractions).
Every observation calendar, curve and risk factor inventory here is hypothetical.

Run: python 19-FRTB-Mastery/code/frtb_16_rfet_modellability.py
"""

from __future__ import annotations

import math
import sys
from datetime import date, timedelta
from fractions import Fraction
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))

from frtb_engine.ima import rfet  # noqa: E402
from frtb_engine.ima.rfet import PriceEvidence, PriceObservation  # noqa: E402

ASSESS = date(2026, 9, 30)
YEAR_START = ASSESS - timedelta(days=364)


def day(offset: int) -> date:
    """The `offset`-th day of the 365-day window ending on the assessment date (0 is the first day)."""
    return YEAR_START + timedelta(days=offset)


def brute_force(days: set[date], min_per_year: int = 24) -> tuple[int, int, bool, bool]:
    """(observation days, fewest in any 90-day period, passes the 24 rule, passes the 100 rule) by direct counting."""
    flags = [day(k) in days for k in range(365)]
    total = sum(flags)
    fewest = min(sum(flags[s : s + 90]) for s in range(365 - 90 + 1))
    return total, fewest, total >= min_per_year and fewest >= 4, total >= 100


def check(days: list[date], min_per_year: int = 24) -> rfet.RfetResult:
    """Engine result, asserted against the brute-force counter."""
    result = rfet.rfet(days, ASSESS, min_obs_per_year=min_per_year)
    total, fewest, rule_24, rule_100 = brute_force(set(days), min_per_year)
    assert (result.observation_days, result.min_obs_in_90_days, result.passes_24_rule, result.passes_100_rule) == (
        total,
        fewest,
        rule_24,
        rule_100,
    )
    return result


# ---------------------------------------------------------------------------
# 1. The arithmetic of the two criteria (MAR31.13)
# ---------------------------------------------------------------------------


def section_1_arithmetic() -> None:
    print("1. Arithmetic of MAR31.13")
    spacing = Fraction(365, 24)
    print(f"   24 observations a year is one every {float(spacing):.1f} days; 100 is one every {365 / 100:.2f} days")
    assert f"{float(spacing):.1f}" == "15.2" and f"{365 / 100:.2f}" == "3.65"
    print(f"   100 observations are {100 * Fraction(100, 250):.0f}% of 250 business days")
    assert Fraction(100, 250) == Fraction(2, 5)

    # Fewest observations that can satisfy the 90-day condition: four per disjoint 90-day period.
    disjoint = 365 // 90
    print(f"   365 days hold {disjoint} disjoint 90-day periods, so the 90-day condition alone needs {4 * disjoint} observations")
    assert disjoint == 4 and 365 - 4 * 90 == 5
    clustered = [day(86 + 90 * k + j) for k in range(4) for j in range(4)]
    result = check(clustered)
    assert (result.observation_days, result.min_obs_in_90_days, result.modellable) == (16, 4, False)
    print(f"   16 observations in quarterly fours: fewest in 90 days {result.min_obs_in_90_days}, but 16 < 24 so the factor fails")

    # Longest gap between consecutive observations that the 24 rule tolerates.
    def with_gap(gap: int) -> rfet.RfetResult:
        """An observation on every day except the days strictly inside a gap of `gap` days mid-year."""
        left = 150
        return check([day(k) for k in range(365) if not left < k < left + gap])

    ok, too_long = with_gap(87), with_gap(88)
    print(f"   gap of 87 days between observations: fewest in 90 days {ok.min_obs_in_90_days}, passes the 24 rule: {ok.passes_24_rule}")
    print(f"   gap of 88 days: fewest in 90 days {too_long.min_obs_in_90_days}, passes the 24 rule: {too_long.passes_24_rule}")
    assert ok.passes_24_rule and ok.min_obs_in_90_days == 4
    assert not too_long.passes_24_rule and too_long.min_obs_in_90_days == 3
    assert too_long.passes_100_rule  # daily observations either side: the 100 rule does not look at gaps

    # At the start of the window the first 90 days must already hold four observations.
    late_start = check([day(k) for k in range(87, 365)])
    assert late_start.min_obs_in_90_days == 3 and not late_start.passes_24_rule
    on_time = check([day(k) for k in range(86, 365)])
    assert on_time.min_obs_in_90_days == 4 and on_time.passes_24_rule
    print("   a factor first observed on day 87 of the window (0-based) fails the 90-day condition; day 86 passes")


# ---------------------------------------------------------------------------
# 2. Six hypothetical observation calendars
# ---------------------------------------------------------------------------


def section_2_calendars() -> None:
    print("2. Six hypothetical risk factors")
    calendars: dict[str, list[date]] = {
        "A: 24 evenly spaced": [day(364 - 15 * k) for k in range(24)],
        "B: 23 evenly spaced": [day(364 - 15 * k) for k in range(23)],
        "C: 40 with a summer gap": [day(k) for k in range(0, 140, 7)] + [day(k) for k in range(232, 365, 7)] + [day(361)],
        "D: 100 in a four-month season": [day(200 + k) for k in range(100)],
        "E: 99 in a four-month season": [day(200 + k) for k in range(99)],
        "F: 28 at four quarter-ends": [day(q - j) for q in (89, 181, 273, 364) for j in range(7)],
    }
    quoted = {}
    for name, days in calendars.items():
        r = check(days)
        verdict = "modellable" if r.modellable else "NMRF"
        quoted[name[0]] = (r.observation_days, r.min_obs_in_90_days, r.passes_24_rule, r.passes_100_rule)
        print(f"   {name:<30} days {r.observation_days:>3}  fewest in 90 days {r.min_obs_in_90_days:>2}  ->  {verdict}")
    assert quoted == {
        "A": (24, 5, True, False),
        "B": (23, 4, False, False),
        "C": (40, 0, False, False),
        "D": (100, 0, False, True),
        "E": (99, 0, False, False),
        "F": (28, 5, True, False),
    }
    burst_spacing = [(day(b) - day(a)).days for a, b in ((89, 181), (181, 273), (273, 364))]
    print(f"   D: {365 - 100} days of the year have no observation; F: bursts end {burst_spacing} days apart")
    assert 365 - 100 == 265 and burst_spacing == [92, 92, 91]
    gap_c = (day(232) - day(133)).days
    print(f"   C: the gap between consecutive observations is {gap_c} days, above the 87-day limit")
    assert gap_c == 99


# ---------------------------------------------------------------------------
# 3. Real price evidence (MAR31.12) and the one-per-day rule
# ---------------------------------------------------------------------------


def section_3_evidence() -> None:
    print("3. Which records count (MAR31.12)")
    records = (
        [PriceObservation(day(10 + 36 * k), PriceEvidence.OWN_TRANSACTION, "own blotter") for k in range(10)]
        + [PriceObservation(day(20 + 29 * k), PriceEvidence.VENDOR_PRICE, "pooled vendor feed") for k in range(12)]
        + [PriceObservation(day(10 + 36 * k), PriceEvidence.THIRD_PARTY_TRANSACTION, "trade repository") for k in range(6)]
        + [PriceObservation(day(5 + 9 * k), PriceEvidence.INDICATIVE_QUOTE, "broker run") for k in range(30)]
        + [PriceObservation(day(3 + 30 * k), PriceEvidence.COLLATERAL_VALUATION, "margin call") for k in range(12)]
        + [PriceObservation(day(350 + 6 * k), PriceEvidence.COMMITTED_QUOTE, "trading platform") for k in range(3)]
    )
    real = [r for r in records if rfet.is_real_price(r.evidence)]
    days = rfet.real_price_days(records)
    by_hand = {r.day for r in records if r.evidence not in (PriceEvidence.INDICATIVE_QUOTE, PriceEvidence.COLLATERAL_VALUATION)}
    print(f"   {len(records)} records, {len(real)} of them real prices, on {len(days)} distinct days")
    assert (len(records), len(real), len(days)) == (73, 31, 25) and set(days) == by_hand
    result = rfet.rfet_from_observations(records, ASSESS)
    total, fewest, rule_24, _ = brute_force(by_hand)
    assert (result.observation_days, result.min_obs_in_90_days, result.passes_24_rule) == (total, fewest, rule_24)
    fewest_real = result.min_obs_in_90_days
    print(f"   RFET on the real prices: {result.observation_days} days, fewest in 90 days {fewest_real}, modellable: {result.modellable}")
    assert result.modellable and (result.observation_days, result.min_obs_in_90_days) == (25, 5)
    own_only = rfet.rfet_from_observations([r for r in records if r.evidence is PriceEvidence.OWN_TRANSACTION], ASSESS)
    print(f"   on the bank's own 10 transactions alone: modellable: {own_only.modellable}")
    assert own_only.observation_days == 10 and not own_only.modellable
    everything = {r.day for r in records}
    print(f"   if indicative quotes and margin valuations were wrongly counted: {len(everything)} days")
    assert len(everything) == 66


# ---------------------------------------------------------------------------
# 4. Bucketing a curve and a surface (MAR31.16 to MAR31.18)
# ---------------------------------------------------------------------------


def section_4_buckets() -> None:
    print("4. Bucketing (MAR31.16 Table 1)")
    sizes = {row: len(edges) for row, edges in rfet.RFET_BUCKET_EDGES.items()}
    print(f"   buckets per row: {sizes}")
    assert sizes == {"A": 9, "B": 6, "C": 5, "D": 5}
    surface, cube = sizes["C"] * sizes["D"], sizes["B"] * sizes["C"] * sizes["D"]
    print(f"   an implied volatility surface (C x D) has {surface} buckets; a swaption cube (B x C x D) has {cube}")
    print(f"   minimum observation-days a year to keep every bucket modellable: {24 * surface:,} and {24 * cube:,}")
    assert (surface, cube, 24 * surface, 24 * cube) == (25, 150, 600, 3600)

    # A hypothetical issuer credit spread curve with eight tenor points and one year of bond and CDS trades.
    tenors = (1.0, 2.0, 3.0, 5.0, 7.0, 10.0, 20.0, 30.0)
    trades: list[tuple[date, float]] = []
    trades += [(day(3 + 7 * k), 4.6 + 0.4 * (k % 3)) for k in range(52)]  # weekly, around the 5-year point
    trades += [(day(5 + 13 * k), 9.2 + 0.5 * (k % 2)) for k in range(28)]  # every 13 days, around 10 years
    trades += [(day(8 + 18 * k), 6.6 + 0.3 * (k % 2)) for k in range(20)]  # every 18 days, around 7 years
    trades += [(day(11 + 20 * k), 2.1 + 0.6 * (k % 2)) for k in range(18)]  # every 20 days, 2 to 3 years
    trades += [(day(20 + 45 * k), 0.9) for k in range(8)]  # eight a year at 1 year
    trades += [(day(40 + 60 * k), 25.0) for k in range(6)]  # six a year at the long end
    assert len(trades) == 132

    shared = (4.6, 6.9, 5.0, 7.0)
    shared_buckets = [rfet.regulatory_bucket("C", x) for x in shared]
    assert shared_buckets == [3, 3, 3, 3] and all(3.5 <= x < 7.5 for x in shared)
    print(f"   {len(trades)} trades; 4.6y and 6.9y share row C bucket {shared_buckets[0]} [3.5, 7.5) with 5y and 7y")

    regulatory = rfet.rfet_by_bucket("C", trades, ASSESS)
    assert regulatory == rfet.rfet_by_edges(rfet.RFET_BUCKET_EDGES["C"], trades, ASSESS)
    edges_c = rfet.RFET_BUCKET_EDGES["C"]
    print("   regulatory row C:")
    reg_points = 0
    for bucket, result in regulatory.items():
        lo = edges_c[bucket - 1]
        hi = edges_c[bucket] if bucket < len(edges_c) else math.inf
        in_bucket = {d for d, t in trades if lo <= t < hi}
        total, fewest, rule_24, rule_100 = brute_force(in_bucket)
        assert (result.observation_days, result.min_obs_in_90_days, result.modellable) == (total, fewest, rule_24 or rule_100)
        points = [t for t in tenors if lo <= t < hi]
        reg_points += len(points) if result.modellable else 0
        print(f"   bucket {bucket} [{lo}, {hi}): {total:>3} days, tenor points {points}, modellable: {result.modellable}")
    assert [r.observation_days for r in regulatory.values()] == [8, 18, 69, 28, 6]
    assert [r.modellable for r in regulatory.values()] == [False, False, True, True, False]
    nmrf_buckets = sum(1 for r in regulatory.values() if not r.modellable)
    print(f"   NMRF tenor points {len(tenors) - reg_points}, NMRF buckets {nmrf_buckets}")
    assert (len(tenors) - reg_points, nmrf_buckets) == (5, 3)

    # Own bucketing: one bucket per tenor point, with edges at the midpoints between tenor points.
    own_edges = (0.0, *(0.5 * (a + b) for a, b in zip(tenors, tenors[1:], strict=False)))
    assert len(own_edges) == len(tenors)
    own = rfet.rfet_by_edges(own_edges, trades, ASSESS)
    own_points = sum(1 for r in own.values() if r.modellable)
    print("   own bucketing, one tenor point per bucket:")
    for tenor, result in zip(tenors, own.values(), strict=True):
        fewest = result.min_obs_in_90_days
        print(f"   {tenor:>4.0f}y: {result.observation_days:>3} days, fewest in 90 days {fewest:>2}, modellable: {result.modellable}")
    assert [r.observation_days for r in own.values()] == [8, 9, 9, 52, 20, 28, 0, 6]
    assert [r.modellable for r in own.values()] == [False, False, False, True, False, True, False, False]
    n = len(tenors)
    print(f"   modellable tenor points: {reg_points} of {n} under the regulatory buckets, {own_points} of {n} under own buckets")
    assert (reg_points, own_points) == (3, 2)

    # The 2 to 3 year sector: 18 observations split 9 and 9 by the own buckets.
    sector = rfet.rfet_by_edges((1.5, 3.5), [(d, t) for d, t in trades if 1.5 <= t < 3.5], ASSESS)[1]
    print(f"   2y and 3y points share {sector.observation_days} observations; the regulatory bucket is six short of 24")
    assert sector.observation_days == 18 and 24 - sector.observation_days == 6

    # Footnote 7 of MAR31.18: a four-year bond issued eight months ago.
    original, remaining = 4.0, 4.0 - 8.0 / 12.0
    b_orig, b_now = rfet.regulatory_bucket("C", original), rfet.regulatory_bucket("C", remaining)
    print(f"   a 4-year bond issued 8 months ago: bucket {b_orig} at issue, remaining maturity {remaining:.2f} years is bucket {b_now}")
    assert (b_orig, b_now) == (3, 2) and f"{remaining:.2f}" == "3.33"


# ---------------------------------------------------------------------------
# 5. Why pooled data matters: pass probability against trading frequency
# ---------------------------------------------------------------------------


def binomial_tail(n: int, p: float, k_min: int) -> float:
    """P(Binomial(n, p) >= k_min), summed exactly."""
    return sum(math.comb(n, k) * p**k * (1.0 - p) ** (n - k) for k in range(k_min, n + 1))


def section_5_pooling() -> None:
    print("5. Pass probability when each day independently has an observation (seeded simulation, 4,000 years per rate)")
    rng = np.random.default_rng(16)
    n_paths = 4000
    quoted = {}
    for rate in (12, 24, 36, 48, 60):
        p = rate / 365.0
        count_only = binomial_tail(365, p, 24)
        passes = 0
        passes_16 = 0
        for path in range(n_paths):
            flags = rng.random(365) < p
            days = [day(int(k)) for k in np.flatnonzero(flags)]
            result = rfet.rfet(days, ASSESS)
            passes += result.modellable
            passes_16 += rfet.rfet(days, ASSESS, min_obs_per_year=16).modellable
            if path % 400 == 0:  # the engine against the brute-force counter on a subsample
                total, fewest, rule_24, rule_100 = brute_force(set(days))
                assert result.modellable == (rule_24 or rule_100) and result.min_obs_in_90_days == fewest
        share, share_16 = passes / n_paths, passes_16 / n_paths
        se = math.sqrt(max(count_only * (1.0 - count_only), 1e-12) / n_paths)
        assert share <= count_only + 4.0 * se  # the 90-day condition can only remove passes
        assert share_16 >= share
        quoted[rate] = (f"{100 * count_only:.1f}", f"{100 * share:.0f}", f"{100 * share_16:.0f}")
        print(
            f"   {rate:>2} expected observation days a year: P(count >= 24) = {100 * count_only:5.1f}%, "
            f"passes about {100 * share:.0f}%, with a count of 16 about {100 * share_16:.0f}%"
        )
    assert quoted == {
        12: ("0.1", "0", "0"),
        24: ("53.0", "20", "21"),
        36: ("98.9", "77", "77"),
        48: ("100.0", "96", "96"),
        60: ("100.0", "100", "100"),
    }
    print("   pooling five dealers that each see one trade a month, on different days: 12 -> 60 expected days")
    assert 5 * 12 == 60


# ---------------------------------------------------------------------------
# 6. A hypothetical risk factor inventory: NMRF counts under the Basel and the proposed counts
# ---------------------------------------------------------------------------


def section_6_inventory() -> None:
    print("6. Hypothetical inventory of 600 risk factors (seeded)")
    rng = np.random.default_rng(1606)
    n_factors = 600
    population_median = 40.0
    rates = np.exp(rng.normal(math.log(population_median), 1.0, n_factors))  # expected observation days a year, lognormal
    long_horizon = rng.random(n_factors) < 0.5  # liquidity horizon above 20 days
    fails_basel = fails_variant = 0
    for rate, is_long in zip(rates, long_horizon, strict=True):
        flags = rng.random(365) < min(1.0, rate / 365.0)
        days = [day(int(k)) for k in np.flatnonzero(flags)]
        basel = rfet.rfet(days, ASSESS)
        variant = rfet.rfet(days, ASSESS, min_obs_per_year=16) if is_long else basel
        _, _, rule_24, rule_100 = brute_force(set(days))
        assert basel.modellable == (rule_24 or rule_100)
        fails_basel += not basel.modellable
        fails_variant += not variant.modellable
    print(
        f"   expected observation days: population median {population_median:.0f}, sample median {np.median(rates):.0f};"
        f" {int(long_horizon.sum())} factors have a horizon above 20 days"
    )
    print(f"   NMRFs under the Basel count of 24: {fails_basel} ({100 * fails_basel / n_factors:.1f}%)")
    print(f"   NMRFs with 16 for horizons above 20 days: {fails_variant} ({100 * fails_variant / n_factors:.1f}%)")
    assert fails_variant <= fails_basel
    assert (fails_basel, fails_variant, int(long_horizon.sum())) == (256, 255, 291)
    assert (f"{np.median(rates):.0f}", f"{100 * fails_basel / n_factors:.1f}", f"{100 * fails_variant / n_factors:.1f}") == (
        "36",
        "42.7",
        "42.5",
    )


# ---------------------------------------------------------------------------
# 7. Sourced figures
# ---------------------------------------------------------------------------


def section_7_sources() -> None:
    print("7. Sourced figures")
    # BCBS Basel III Monitoring Report, March 2025 (data as of 30 June 2024), Group 1 banks, revised IMA.
    modellable, nmrf, drc = Fraction("40.9"), Fraction("21.3"), Fraction("37.9")
    total = float(modellable + nmrf + drc)
    print(f"   IMA capital shares: modellable {float(modellable)}%, NMRF {float(nmrf)}%, DRC {float(drc)}% (sum {total}%)")
    assert modellable + nmrf + drc == Fraction("100.1")
    to_es, non_default = float(nmrf / modellable), 100 * float(nmrf / (nmrf + modellable))
    print(f"   NMRF capital is {to_es:.2f} of modellable ES capital and {non_default:.1f}% of non-default IMA capital")
    assert f"{to_es:.2f}" == "0.52" and f"{non_default:.1f}" == "34.2"
    # US proposal (91 FR 14952): 16 real prices for horizons above 20 days, pro-rated for new issues.
    prorated = Fraction(16) * Fraction(6, 12)
    print(f"   US proposal: a bond issued six months ago needs {prorated} real prices (16 pro-rated)")
    assert prorated == 8
    print(f"   footnote 2 of MAR31.13: the RFET period may end up to one month earlier ({rfet.RFET_MAX_LAG_DAYS} days in the engine)")
    assert rfet.RFET_MAX_LAG_DAYS == 31


def main() -> None:
    section_1_arithmetic()
    section_2_calendars()
    section_3_evidence()
    section_4_buckets()
    section_5_pooling()
    section_6_inventory()
    section_7_sources()
    print("All note 16 numbers asserted.")


if __name__ == "__main__":
    main()
