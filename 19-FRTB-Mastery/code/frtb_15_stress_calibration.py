"""Numbers for note 15, Stressed Calibration and the Reduced Risk Factor Set.

Prints and asserts every number the note quotes, using `frtb_engine.ima.stress` and
`frtb_engine.ima.es` and checking each result against an independent route (a vectorised
partition-based search written without the engine, exact fractions, or a closed form).
The bank, its positions and its 2007 to 2026 P&L history are hypothetical: the history is produced
by a small deterministic generator defined here, with volatility regimes placed at the dates of
well-known stress episodes so that the search has something to find.

Run: python 19-FRTB-Mastery/code/frtb_15_stress_calibration.py
"""

from __future__ import annotations

import math
import sys
from datetime import date, timedelta
from fractions import Fraction
from pathlib import Path
from statistics import NormalDist

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))

from frtb_engine.ima import es, stress  # noqa: E402
from frtb_engine.ima.types import BroadRiskClass, FactorPnL  # noqa: E402

N01 = NormalDist()
CASCADE_WEIGHTS = (1.0, 1.0, 2.0, 2.0, 6.0)  # (LH_j - LH_{j-1}) / 10 for 10, 20, 40, 60, 120 days
HORIZONS = (10, 20, 40, 60, 120)


def close(a: float, b: float, tol: float) -> bool:
    return abs(a - b) <= tol


class Lcg:
    """A 64-bit linear congruential generator, so the hypothetical data is identical on every machine."""

    def __init__(self, seed: int) -> None:
        self.state = seed

    def uniform(self) -> float:
        self.state = (6364136223846793005 * self.state + 1442695040888963407) % 2**64
        return ((self.state >> 11) + 0.5) / 2**53

    def normal(self) -> float:
        return N01.inv_cdf(self.uniform())


# name, MAR33.12 category, daily P&L volatility in a calm market (USD thousand), in the reduced set?
FACTORS = (
    ("USD swap curve", "interest rate: specified currencies", 1500.0, True),
    ("EUR swap curve", "interest rate: specified currencies", 900.0, True),
    ("Large-cap equity", "equity price (large cap)", 600.0, True),
    ("EUR/USD spot", "fx rate: specified currency pairs", 300.0, True),
    ("IG credit spreads", "credit spread: corporate (IG)", 700.0, True),
    ("HY credit spreads", "credit spread: corporate (HY)", 500.0, True),
    ("Equity implied volatility", "equity price (large cap): volatility", 350.0, False),
    ("Bespoke credit basis", "credit spread: other types", 400.0, False),
)
CALM_BETA = (-0.2, -0.2, 0.6, 0.3, 0.6, 0.7, 0.5, 0.5)  # loading of each P&L on the common market factor
# regime: (first day, last day, volatility multipliers, loadings). Hypothetical parameters.
REGIMES = {
    "2008-09 credit crisis": (
        date(2008, 6, 2),
        date(2009, 5, 29),
        (2.0, 2.0, 3.0, 2.0, 3.5, 3.5, 3.0, 3.0),
        (-0.85, -0.85, 0.8, 0.4, 0.85, 0.85, 0.7, 0.6),
    ),
    "2011-12 sovereign stress": (
        date(2011, 8, 1),
        date(2012, 7, 31),
        (1.3, 2.0, 1.8, 1.5, 2.0, 2.0, 1.8, 1.8),
        (-0.3, 0.2, 0.6, 0.4, 0.7, 0.7, 0.5, 0.5),
    ),
    "2020 pandemic shock": (
        date(2020, 2, 24),
        date(2020, 4, 30),
        (3.0, 3.0, 4.0, 2.5, 4.0, 4.0, 4.0, 4.0),
        (-0.3, -0.3, 0.7, 0.4, 0.8, 0.8, 0.7, 0.6),
    ),
    "2022 rates sell-off": (
        date(2022, 3, 1),
        date(2022, 12, 30),
        (3.0, 3.0, 2.0, 1.5, 2.0, 2.0, 1.5, 1.5),
        (0.7, 0.7, 0.7, 0.3, 0.7, 0.7, 0.5, 0.5),
    ),
}


def business_days(start: date, end: date) -> list[date]:
    out, day = [], start
    while day <= end:
        if day.weekday() < 5:
            out.append(day)
        day += timedelta(days=1)
    return out


DAYS = business_days(date(2007, 1, 2), date(2026, 9, 30))


def daily_pnl() -> np.ndarray:
    """Hypothetical daily P&L by risk factor: one common factor plus idiosyncratic noise, with regime shifts."""
    rng = Lcg(20261204)
    out = np.zeros((len(DAYS), len(FACTORS)))
    for t, day in enumerate(DAYS):
        mult, beta = (1.0,) * len(FACTORS), CALM_BETA
        for first, last, regime_mult, regime_beta in REGIMES.values():
            if first <= day <= last:
                mult, beta = regime_mult, regime_beta
        market = rng.normal()
        for f, (_, _, vol, _) in enumerate(FACTORS):
            out[t, f] = vol * mult[f] * (beta[f] * market + math.sqrt(1.0 - beta[f] ** 2) * rng.normal())
    return out


def rolling_es(series: np.ndarray, window: int = 250) -> np.ndarray:
    """97.5% ES of every `window`-row block of a P&L series, without the engine.

    Uses a partial sort per block: the six worst outcomes plus a quarter of the seventh, over 6.25.
    """
    assert window == 250
    blocks = np.lib.stride_tricks.sliding_window_view(series, window)
    worst = np.sort(np.partition(blocks, 6, axis=1)[:, :7], axis=1)
    return np.maximum(0.0, -(worst[:, :6].sum(axis=1) + 0.25 * worst[:, 6]) / 6.25)


def rolling_liquidity_adjusted_es(pnl: np.ndarray, horizons: np.ndarray) -> np.ndarray:
    """MAR33.4 cascade for every 250-row block: sqrt(sum_j w_j x ES(P, j)^2), written without the engine."""
    total = np.zeros(pnl.shape[0] - 249)
    for lh, weight in zip(HORIZONS, CASCADE_WEIGHTS, strict=True):
        mask = horizons >= lh
        if mask.any():
            total += weight * rolling_es(pnl[:, mask].sum(axis=1)) ** 2
    return np.sqrt(total)


def window_dates(start_row: int) -> tuple[date, date]:
    """First and last daily observation behind the 250 overlapping 10-day scenarios that start at `start_row`."""
    return DAYS[start_row], DAYS[start_row + 249 + 9]


# ---------------------------------------------------------------------------
# 1. The formula and its floor (MAR33.6)
# ---------------------------------------------------------------------------


def section_1_formula() -> None:
    print("1. ES = ES_R,S x max(1, ES_F,C / ES_R,C) (MAR33.6), hypothetical inputs")
    got = stress.stress_calibrated_es(100.0, 50.0, 40.0)
    print(f"   ES_R,S 100, ES_F,C 50, ES_R,C 40: ratio {stress.stress_scaling_ratio(50.0, 40.0):.2f}, ES {got:.1f}")
    assert Fraction(100) * Fraction(50, 40) == 125 and close(got, 125.0, 1e-12)
    floored = stress.stress_calibrated_es(100.0, 50.0, 55.0)
    unfloored = Fraction(100) * Fraction(50, 55)
    print(f"   ES_R,C 55 instead: raw ratio {50 / 55:.3f} is floored at 1, ES {floored:.1f} (unfloored {float(unfloored):.1f})")
    assert close(floored, 100.0, 1e-12) and f"{float(unfloored):.1f}" == "90.9" and f"{50 / 55:.3f}" == "0.909"
    uplift = Fraction(100) / unfloored - 1
    print(f"   the floor adds {100 * float(uplift):.1f}% in that case")
    assert uplift == Fraction(1, 10)


# ---------------------------------------------------------------------------
# 2. The hypothetical bank and its current-period numbers
# ---------------------------------------------------------------------------


def section_2_bank() -> tuple[FactorPnL, FactorPnL, np.ndarray]:
    print("2. Hypothetical bank: 8 risk factor groups, 6 of them in the reduced set (USD thousand)")
    daily = daily_pnl()
    ten_day = es.overlapping_sums(daily, 10)
    n_days, n_windows = len(DAYS), ten_day.shape[0]
    print(f"   {n_days:,} business days from {DAYS[0]} to {DAYS[-1]}; {n_windows:,} overlapping 10-day scenarios")
    assert n_windows == n_days - 9 and (f"{n_days:,}", f"{n_windows:,}") == ("5,152", "5,143")
    assert DAYS[0] == date(2007, 1, 2) and DAYS[-1] == date(2026, 9, 30)

    factors = tuple(es.make_risk_factor(name, category) for name, category, _, _ in FACTORS)
    for f, (_, _, vol, reduced) in zip(factors, FACTORS, strict=True):
        print(f"   {f.name:<26} LH {f.liquidity_horizon:>3}  calm daily vol {vol:>7,.0f}  {'reduced set' if reduced else 'full set only'}")
    assert [f.liquidity_horizon for f in factors] == [10, 10, 10, 10, 40, 60, 20, 120]
    full = FactorPnL(factors, ten_day)
    reduced = full.select([r for *_, r in FACTORS])
    assert len(reduced.factors) == 6

    cur_full, cur_reduced = full.rows(n_windows - 250, n_windows), reduced.rows(n_windows - 250, n_windows)
    es_fc = es.liquidity_adjusted_es(cur_full).total
    es_rc = es.liquidity_adjusted_es(cur_reduced).total
    horizons = np.array([f.liquidity_horizon for f in factors])
    in_reduced = np.array([r for *_, r in FACTORS])
    oracle_fc = rolling_liquidity_adjusted_es(ten_day, horizons)[-1]
    oracle_rc = rolling_liquidity_adjusted_es(ten_day[:, in_reduced], horizons[in_reduced])[-1]
    assert close(es_fc, float(oracle_fc), 1e-6) and close(es_rc, float(oracle_rc), 1e-6)
    print(f"   current 12 months: ES_F,C = {es_fc:,.0f}, ES_R,C = {es_rc:,.0f}")
    print(f"   coverage ES_R,C / ES_F,C = {100 * es_rc / es_fc:.1f}%, scaling ratio ES_F,C / ES_R,C = {es_fc / es_rc:.4f}")
    assert (f"{es_fc:,.0f}", f"{es_rc:,.0f}") == ("22,420", "18,160")
    assert f"{100 * es_rc / es_fc:.1f}" == "81.0" and f"{es_fc / es_rc:.4f}" == "1.2346"
    print(f"   the omitted groups add {100 * (es_fc / es_rc - 1):.1f}% to the current ES")
    assert f"{100 * (es_fc / es_rc - 1):.1f}" == "23.5"
    return full, reduced, ten_day


def class_scaling(full: FactorPnL, reduced: FactorPnL) -> tuple[float, dict[BroadRiskClass, float]]:
    """Floored ES_F,C / ES_R,C for the portfolio and for each broad risk class, on the current 12 months."""
    n = full.n_scenarios
    cur_full, cur_reduced = full.rows(n - 250, n), reduced.rows(n - 250, n)
    ratio = stress.stress_scaling_ratio(es.liquidity_adjusted_es(cur_full).total, es.liquidity_adjusted_es(cur_reduced).total)
    by_class = {}
    for risk_class in BroadRiskClass:
        part_full, part_reduced = cur_full.for_risk_class(risk_class), cur_reduced.for_risk_class(risk_class)
        if part_full is not None and part_reduced is not None:
            by_class[risk_class] = stress.stress_scaling_ratio(
                es.liquidity_adjusted_es(part_full).total, es.liquidity_adjusted_es(part_reduced).total
            )
    return ratio, by_class


# ---------------------------------------------------------------------------
# 3. The stress-period search: MAR33.7 against MAR33.5 FAQ1
# ---------------------------------------------------------------------------


def section_3_search(full: FactorPnL, reduced: FactorPnL, ten_day: np.ndarray) -> None:
    print("3. Stress-period search over every 12-month window since 2007")
    ratio, class_ratios = class_scaling(full, reduced)
    for risk_class, value in class_ratios.items():
        print(f"   current scaling ratio, {risk_class.value:<13} {value:.4f}")
    assert [f"{class_ratios[c]:.4f}" for c in (BroadRiskClass.INTEREST_RATE, BroadRiskClass.FX)] == ["1.0000", "1.0000"]
    assert f"{class_ratios[BroadRiskClass.CREDIT_SPREAD]:.4f}" == "1.3099" and f"{class_ratios[BroadRiskClass.EQUITY]:.4f}" == "1.5285"
    # Independent route for the ratios: the current block of the partial-sort cascade, per class, floored at 1.
    all_horizons = np.array([f.liquidity_horizon for f in full.factors])
    all_classes = [f.risk_class for f in full.factors]
    in_reduced_all = np.array([r for *_, r in FACTORS])
    oracle_class_ratios = {}
    for risk_class in class_ratios:
        cols = np.array([c is risk_class for c in all_classes])
        cols_reduced = cols & in_reduced_all
        es_full_class = float(rolling_liquidity_adjusted_es(ten_day[:, cols], all_horizons[cols])[-1])
        es_reduced_class = float(rolling_liquidity_adjusted_es(ten_day[:, cols_reduced], all_horizons[cols_reduced])[-1])
        oracle_class_ratios[risk_class] = max(1.0, es_full_class / es_reduced_class)
    assert all(close(class_ratios[c], oracle_class_ratios[c], 1e-9) for c in class_ratios)
    oracle_ratio = max(
        1.0,
        float(rolling_liquidity_adjusted_es(ten_day, all_horizons)[-1])
        / float(rolling_liquidity_adjusted_es(ten_day[:, in_reduced_all], all_horizons[in_reduced_all])[-1]),
    )
    assert close(ratio, oracle_ratio, 1e-9)

    by_es = stress.stress_period_search(reduced)
    by_imcc = stress.stress_period_search(reduced, ratio=ratio, class_ratios=class_ratios)
    n_candidates = len(by_es.candidates)
    print(f"   candidate windows with a one-day step: {n_candidates:,}")
    assert n_candidates == reduced.n_scenarios - 249 and f"{n_candidates:,}" == "4,894"

    # Independent route: the whole search redone with partial sorts, no engine code.
    in_reduced = np.array([r for *_, r in FACTORS])
    horizons = np.array([f.liquidity_horizon for f in full.factors])[in_reduced]
    red = ten_day[:, in_reduced]
    oracle_es = rolling_liquidity_adjusted_es(red, horizons)
    classes = [f.risk_class for f in reduced.factors]
    oracle_constrained = np.zeros_like(oracle_es)
    for risk_class, value in oracle_class_ratios.items():
        cols = np.array([c is risk_class for c in classes])
        oracle_constrained += value * rolling_liquidity_adjusted_es(red[:, cols], horizons[cols])
    oracle_imcc = 0.5 * oracle_ratio * oracle_es + 0.5 * oracle_constrained
    assert np.allclose([v for _, v in by_es.candidates], oracle_es, rtol=1e-10)
    assert np.allclose([v for _, v in by_imcc.candidates], oracle_imcc, rtol=1e-10)
    assert int(np.argmax(oracle_es)) == by_es.start and int(np.argmax(oracle_imcc)) == by_imcc.start

    for label, result in (("MAR33.7 (largest portfolio ES_R,S)", by_es), ("MAR33.5 FAQ1 (largest IMCC)", by_imcc)):
        first, last = window_dates(result.start)
        imcc_here = float(oracle_imcc[result.start])
        print(f"   {label:<36} {first} to {last}: ES_R,S {result.es_reduced_stressed:>8,.0f}, IMCC {imcc_here:>8,.0f}")
    assert window_dates(by_es.start) == (date(2022, 4, 11), date(2023, 4, 6))
    assert window_dates(by_imcc.start) == (date(2008, 5, 14), date(2009, 5, 11))
    es_a, es_b = by_es.es_reduced_stressed, by_imcc.es_reduced_stressed
    imcc_a, imcc_b = float(oracle_imcc[by_es.start]), by_imcc.indicator
    assert (f"{es_a:,.0f}", f"{es_b:,.0f}", f"{imcc_a:,.0f}", f"{imcc_b:,.0f}") == ("51,051", "48,975", "71,853", "88,735")
    print(f"   portfolio ES_R,S differs by {100 * (es_a / es_b - 1):.1f}%; IMCC differs by {100 * (imcc_b / imcc_a - 1):.1f}%")
    print(f"   choosing the window by portfolio ES would understate IMCC by {100 * (1 - imcc_a / imcc_b):.1f}%")
    assert f"{100 * (es_a / es_b - 1):.1f}" == "4.2" and f"{100 * (imcc_b / imcc_a - 1):.1f}" == "23.5"
    assert f"{100 * (1 - imcc_a / imcc_b):.1f}" == "19.0"

    # IMCC decomposition on the two windows, by hand from the oracle arrays.
    for label, start in (("2022-23 window", by_es.start), ("2008-09 window", by_imcc.start)):
        unconstrained = ratio * float(oracle_es[start])
        constrained = float(oracle_constrained[start])
        mix = constrained / unconstrained
        print(f"   {label}: unconstrained {unconstrained:>8,.0f}, constrained {constrained:>8,.0f}, ratio {mix:.2f}")
        assert close(0.5 * unconstrained + 0.5 * constrained, float(oracle_imcc[start]), 1e-6)
    u_22, c_22 = ratio * float(oracle_es[by_es.start]), float(oracle_constrained[by_es.start])
    u_08, c_08 = ratio * float(oracle_es[by_imcc.start]), float(oracle_constrained[by_imcc.start])
    assert (f"{u_22:,.0f}", f"{c_22:,.0f}", f"{u_08:,.0f}", f"{c_08:,.0f}") == ("63,028", "80,678", "60,465", "117,004")
    assert (f"{c_22 / u_22:.2f}", f"{c_08 / u_08:.2f}") == ("1.28", "1.94")

    # Best window per episode: the latest start whose 259 daily observations cover the whole regime wins or loses on vol alone.
    print("   best window per hypothetical episode (portfolio ES_R,S, IMCC):")
    quoted = {}
    for name, (first, last, _, _) in REGIMES.items():
        starts = [s for s in range(n_candidates) if DAYS[s] <= last and DAYS[s + 258] >= first]
        best_es = max(float(oracle_es[s]) for s in starts)
        best_imcc = max(float(oracle_imcc[s]) for s in starts)
        quoted[name] = (f"{best_es:,.0f}", f"{best_imcc:,.0f}")
        print(f"   {name:<26} {best_es:>8,.0f} {best_imcc:>8,.0f}")
    assert quoted == {
        "2008-09 credit crisis": ("48,975", "88,735"),
        "2011-12 sovereign stress": ("31,013", "47,430"),
        "2020 pandemic shock": ("46,808", "67,528"),
        "2022 rates sell-off": ("51,051", "71,853"),
    }

    # Coarser search grids.
    for step in (5, 21, 63):
        coarse = stress.stress_period_search(reduced, step=step, ratio=ratio, class_ratios=class_ratios)
        oracle = float(oracle_imcc[::step].max())
        assert close(coarse.indicator, oracle, 1e-6 * oracle)
        found = 100 * coarse.indicator / imcc_b
        print(f"   step {step:>2}: {len(coarse.candidates):>4} windows, best IMCC {coarse.indicator:>8,.0f} ({found:.2f}% of exhaustive)")
    grid = {step: stress.stress_period_search(reduced, step=step, ratio=ratio, class_ratios=class_ratios) for step in (5, 21, 63)}
    assert [len(grid[s].candidates) for s in (5, 21, 63)] == [979, 234, 78]
    assert [f"{100 * grid[s].indicator / imcc_b:.2f}" for s in (5, 21, 63)] == ["100.00", "100.00", "99.96"]

    runs_es, runs_imcc = n_candidates * 5, n_candidates * (5 + 16)
    print(f"   partial ES runs for an exhaustive search: {runs_es:,} (portfolio ES) or up to {runs_imcc:,} (IMCC, 21 per window)")
    assert (f"{runs_es:,}", f"{runs_imcc:,}") == ("24,470", "102,774")


# ---------------------------------------------------------------------------
# 4. The 75% rule (MAR33.5(2), FAQ2, FAQ3)
# ---------------------------------------------------------------------------


def section_4_coverage(full: FactorPnL, reduced: FactorPnL, ten_day: np.ndarray) -> None:
    print("4. Reduced-set coverage over the preceding 12 weeks")
    in_reduced = np.array([r for *_, r in FACTORS])
    horizons = np.array([f.liquidity_horizon for f in full.factors])
    es_f = rolling_liquidity_adjusted_es(ten_day, horizons)[-60:]
    es_r = rolling_liquidity_adjusted_es(ten_day[:, in_reduced], horizons[in_reduced])[-60:]
    n = full.n_scenarios
    engine_f = [es.liquidity_adjusted_es(full.rows(n - 250 - k, n - k)).total for k in range(59, -1, -1)]
    engine_r = [es.liquidity_adjusted_es(reduced.rows(n - 250 - k, n - k)).total for k in range(59, -1, -1)]
    assert np.allclose(engine_f, es_f, rtol=1e-10) and np.allclose(engine_r, es_r, rtol=1e-10)
    coverage = stress.reduced_set_coverage(engine_r, engine_f)
    ratios = es_r / es_f
    print(f"   12 weeks x 5 days = {12 * 5} daily measurements; average of ES_R,C / ES_F,C = {100 * coverage:.1f}%")
    print(f"   daily ratio ranges from {100 * ratios.min():.1f}% to {100 * ratios.max():.1f}%; passes 75%: {coverage >= 0.75}")
    assert close(coverage, float(ratios.mean()), 1e-12) and stress.reduced_set_passes(engine_r, engine_f)
    assert f"{100 * coverage:.1f}" == "78.5" and (f"{100 * ratios.min():.1f}", f"{100 * ratios.max():.1f}") == ("77.2", "81.0")

    # Dropping the HY factor from the reduced set (say its stress-period data failed review).
    keep = in_reduced.copy()
    keep[5] = False
    es_r_small = rolling_liquidity_adjusted_es(ten_day[:, keep], horizons[keep])[-60:]
    small = stress.reduced_set_coverage(list(es_r_small), list(es_f))
    print(f"   without HY credit spreads in the reduced set: coverage {100 * small:.1f}%, passes: {small >= 0.75}")
    assert f"{100 * small:.1f}" == "66.0" and not stress.reduced_set_passes(list(es_r_small), list(es_f))

    # Average of ratios is not the ratio of averages (exact fractions).
    pairs_a = [(Fraction(60), Fraction(100)), (Fraction(180), Fraction(200))]
    pairs_b = [(Fraction(90), Fraction(100)), (Fraction(120), Fraction(200))]
    for label, pairs in (("A", pairs_a), ("B", pairs_b)):
        avg_ratio = sum(r / f for r, f in pairs) / len(pairs)
        ratio_avg = sum(r for r, _ in pairs) / sum(f for _, f in pairs)
        engine = stress.reduced_set_coverage([float(r) for r, _ in pairs], [float(f) for _, f in pairs])
        print(f"   example {label}: average of ratios {float(avg_ratio):.2%}, ratio of averages {float(ratio_avg):.2%}")
        assert close(engine, float(avg_ratio), 1e-12)
    assert sum(r / f for r, f in pairs_a) / 2 == Fraction(3, 4) and Fraction(240, 300) == Fraction(4, 5)
    assert sum(r / f for r, f in pairs_b) / 2 == Fraction(3, 4) and Fraction(210, 300) == Fraction(7, 10)

    # What 75% of ES means in variance terms when the omitted factors are uncorrelated with the reduced set.
    share = Fraction(3, 4) ** 2
    print(f"   Gaussian, uncorrelated omitted factors: an ES ratio of 75% is a variance share of {float(share):.4f}")
    print(f"   so the omitted factors may carry up to {100 * float(1 - share):.2f}% of the variance")
    assert share == Fraction(9, 16) and f"{100 * float(1 - share):.2f}" == "43.75"
    sigma_r, sigma_o = 3.0, math.sqrt(7.0)  # variance 9 and 7: share 9/16
    assert close(es.normal_es(0.975, sigma_r) / es.normal_es(0.975, math.hypot(sigma_r, sigma_o)), 0.75, 1e-12)


# ---------------------------------------------------------------------------
# 5. Biases of the ratio scaling
# ---------------------------------------------------------------------------


def section_5_biases() -> None:
    print("5. When ES_R,S x ES_F,C / ES_R,C is not the stressed full ES (Gaussian, uncorrelated omitted block)")
    sigma_r, sigma_o = 3.0, 4.0
    k = es.normal_es(0.975)
    es_rc, es_fc = k * sigma_r, k * math.hypot(sigma_r, sigma_o)
    ratio = stress.stress_scaling_ratio(es_fc, es_rc)
    print(f"   current: reduced vol 3, omitted vol 4, full vol 5; ratio {ratio:.4f}")
    assert close(ratio, 5.0 / 3.0, 1e-12)
    stress_mult = 3.0  # the reduced set is three times as volatile in the stress period
    es_rs = k * sigma_r * stress_mult
    estimate = stress.stress_calibrated_es(es_rs, es_fc, es_rc)
    quoted, vols = [], []
    for label, omitted_mult in (("omitted block also x3", 3.0), ("omitted block x1.5", 1.5), ("omitted block x5", 5.0)):
        truth = k * math.hypot(sigma_r * stress_mult, sigma_o * omitted_mult)
        # Independent route: the same comparison in volatility units with exact arithmetic where possible.
        vol_truth = math.sqrt(81.0 + 16.0 * omitted_mult**2)
        assert close(estimate / truth, 15.0 / vol_truth, 1e-12)
        error = round(100 * (estimate / truth - 1), 1) + 0.0  # adding 0.0 turns -0.0 into 0.0
        quoted.append(f"{error:+.1f}")
        vols.append(f"{vol_truth:.2f}")
        print(f"   {label:<22} true stressed vol {vol_truth:6.2f}, scaled estimate 15.00, error {error:+.1f}%")
    assert quoted == ["+0.0", "+38.7", "-31.6"] and vols == ["15.00", "10.82", "21.93"]

    # The floor: a reduced set that leaves out a hedge.
    es_fc_h, es_rc_h, es_rs_h = 40.0, 60.0, 150.0
    floored = stress.stress_calibrated_es(es_rs_h, es_fc_h, es_rc_h)
    proportional = Fraction(150) * Fraction(40, 60)
    print(f"   hedge left out: ES_F,C 40 < ES_R,C 60; floored ES {floored:.0f} against proportional {float(proportional):.0f}")
    print(f"   overstatement from the floor: {100 * (floored / float(proportional) - 1):.0f}%")
    assert proportional == 100 and close(floored, 150.0, 1e-12)

    # Sampling noise of the ratio itself (seeded simulation, quoted as "about").
    rng = np.random.default_rng(15)
    n_paths = 4000
    daily_r = rng.standard_normal((n_paths, 259)) * sigma_r
    daily_o = rng.standard_normal((n_paths, 259)) * sigma_o
    cs_r, cs_f = np.cumsum(daily_r, axis=1), np.cumsum(daily_r + daily_o, axis=1)
    ten_r = cs_r[:, 9:] - np.concatenate([np.zeros((n_paths, 1)), cs_r[:, :-10]], axis=1)
    ten_f = cs_f[:, 9:] - np.concatenate([np.zeros((n_paths, 1)), cs_f[:, :-10]], axis=1)
    assert ten_r.shape == (n_paths, 250)

    def row_es(block: np.ndarray) -> np.ndarray:
        worst = np.sort(np.partition(block, 6, axis=1)[:, :7], axis=1)
        return -(worst[:, :6].sum(axis=1) + 0.25 * worst[:, 6]) / 6.25

    es_r_hat, es_f_hat = row_es(ten_r), row_es(ten_f)
    assert close(float(es_r_hat[17]), es.expected_shortfall(ten_r[17]), 1e-9)
    ratio_hat = es_f_hat / es_r_hat
    cv_f = float(es_f_hat.std() / es_f_hat.mean())
    cv_ratio = float(ratio_hat.std() / ratio_hat.mean())
    print(f"   one-year estimates over {n_paths:,} seeded histories: true ratio {5 / 3:.3f}, mean estimate about {ratio_hat.mean():.2f}")
    print(f"   coefficient of variation: ES_F,C about {100 * cv_f:.0f}%, the ratio about {100 * cv_ratio:.0f}%")
    # Consistency of the two halves of the simulation within four standard errors.
    half_a, half_b = ratio_hat[: n_paths // 2], ratio_hat[n_paths // 2 :]
    se = math.sqrt(half_a.var() / half_a.size + half_b.var() / half_b.size)
    assert abs(float(half_a.mean() - half_b.mean())) < 4.0 * se
    # "Biased upward": the mean estimate exceeds the true ratio by more than four standard errors.
    se_mean = float(ratio_hat.std()) / math.sqrt(n_paths)
    assert float(ratio_hat.mean()) - 5.0 / 3.0 > 4.0 * se_mean
    # "Does not cancel the noise": the ratio's CV exceeds that of ES_F,C by more than four standard errors
    # (large-sample standard error of a coefficient of variation: cv x sqrt((1 + 2 cv^2) / (2 n))).
    se_cv_f = cv_f * math.sqrt((1 + 2 * cv_f**2) / (2 * n_paths))
    se_cv_ratio = cv_ratio * math.sqrt((1 + 2 * cv_ratio**2) / (2 * n_paths))
    assert cv_ratio - cv_f > 4.0 * math.hypot(se_cv_f, se_cv_ratio)
    assert (f"{ratio_hat.mean():.2f}", f"{100 * cv_f:.0f}", f"{100 * cv_ratio:.0f}") == ("1.72", "19", "22")
    share_floored = float((ratio_hat < 1.0).mean())
    print(f"   share of histories in which the raw ratio is below 1: about {100 * share_floored:.0f}%")
    assert f"{100 * share_floored:.0f}" == "1"


# ---------------------------------------------------------------------------
# 6. Sourced figures
# ---------------------------------------------------------------------------


def section_6_sources() -> None:
    print("6. Sourced figures on stress-period choice under Basel 2.5 stressed VaR")
    # EBA/REP/2026/11 (June 2026), Table 8: average interquartile range of sVaR, all banks against the 22 banks on 2008-09.
    table_8 = {
        "Equity": (32, 18),
        "Interest rate": (21, 14),
        "FX": (26, 11),
        "Commodities": (21, 12),
        "Credit spread": (36, 29),
        "CTP": (22, 10),
    }
    for name, (all_banks, same_period) in table_8.items():
        print(f"   {name:<14} all banks {all_banks}%  same stress period {same_period}%")
    assert all(same < everyone for everyone, same in table_8.values())
    drops = [everyone - same for everyone, same in table_8.values()]
    print(f"   dispersion falls in all {len(table_8)} asset classes, by {min(drops)} to {max(drops)} percentage points")
    assert (len(table_8), min(drops), max(drops)) == (6, 7, 15)
    # ECB TRIM project report (April 2021): 31 market risk investigations; five institutions used a period other than 2008-09.
    print(f"   TRIM: 5 of 31 institutions ({100 * Fraction(5, 31):.0f}%) used a stressed period other than 2008-2009 for some entity")
    assert round(100 * Fraction(5, 31)) == 16
    print(f"   12 weeks = {12 * 5} business days, the averaging window Article 325bc(2)(a) CRR writes as 60 business days")


def main() -> None:
    section_1_formula()
    full, reduced, ten_day = section_2_bank()
    section_3_search(full, reduced, ten_day)
    section_4_coverage(full, reduced, ten_day)
    section_5_biases()
    section_6_sources()
    print("All note 15 numbers asserted.")


if __name__ == "__main__":
    main()
