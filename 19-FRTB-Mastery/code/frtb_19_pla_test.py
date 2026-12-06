"""Numbers for note 19, The PLA Test in Practice.

Prints and asserts every number the note quotes, using `frtb_engine.ima.pla` and
`frtb_engine.ima.capital` and checking each result against an independent route: exact fractions
on cumulative counts, the rank-difference formula for Spearman, closed forms against bisection or
quadrature, and a second simulation written differently.
The desks and their P&L are hypothetical; the desk P&L comes from a small deterministic generator
defined here, so those numbers do not depend on any library's random stream.
The power study uses seeded numpy streams and is quoted as "about".

Run: python 19-FRTB-Mastery/code/frtb_19_pla_test.py
"""

from __future__ import annotations

import math
import sys
from fractions import Fraction
from pathlib import Path
from statistics import NormalDist

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))

from frtb_engine.ima import capital as cap  # noqa: E402
from frtb_engine.ima import pla  # noqa: E402
from frtb_engine.ima.types import Zone  # noqa: E402

N01 = NormalDist()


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

    def normals(self, n: int) -> list[float]:
        return [self.normal() for _ in range(n)]


def plain_spearman(x: list[float], y: list[float]) -> float:
    """Spearman by the rank-difference formula 1 - 6 sum d^2 / (n (n^2 - 1)); valid without ties."""
    n = len(x)
    assert len(set(x)) == n and len(set(y)) == n, "the rank-difference formula needs distinct values"
    rank_x = {v: i + 1 for i, v in enumerate(sorted(x))}
    rank_y = {v: i + 1 for i, v in enumerate(sorted(y))}
    d2 = sum((rank_x[a] - rank_y[b]) ** 2 for a, b in zip(x, y, strict=True))
    return 1.0 - 6.0 * d2 / (n * (n * n - 1))


def plain_ks_count(x: list[float], y: list[float]) -> int:
    """Largest gap between the two cumulative counts, by a merge of the two sorted samples."""
    gap = worst = 0
    merged = sorted([(v, 0) for v in x] + [(v, 1) for v in y])
    i = 0
    while i < len(merged):
        j = i
        while j < len(merged) and merged[j][0] == merged[i][0]:
            gap += 1 if merged[j][1] == 0 else -1
            j += 1
        worst = max(worst, abs(gap))
        i = j
    return worst


def plain_zone(spearman: float, ks_count: int, n: int = 250) -> str:
    """MAR32.42 on exact fractions."""
    ks = Fraction(ks_count, n)
    if spearman > 0.80 and ks < Fraction(9, 100):
        return "green"
    if spearman < 0.70 or ks > Fraction(12, 100):
        return "red"
    return "amber"


# ---------------------------------------------------------------------------
# 1. The thresholds in counts, and the printed p-values
# ---------------------------------------------------------------------------


def section_1_thresholds() -> None:
    print("1. Thresholds of MAR32.42 on a 250-day window")
    step = Fraction(1, 250)
    assert float(step) == pla.PLA_ECDF_STEP == 0.004
    steps_009 = Fraction(9, 100) / step
    steps_012 = Fraction(12, 100) / step
    print(f"   0.09 is {float(steps_009)} steps of 0.004 and 0.12 is {float(steps_012):.0f} steps")
    assert steps_009 == Fraction(45, 2) and steps_012 == 30
    # The five-day example of the note, by the engine and by the plain routes.
    hpl5, rtpl5 = [10.0, -5.0, 3.0, 8.0, -1.0], [9.0, -4.0, 5.0, 4.0, -6.0]
    assert close(pla.spearman_correlation(hpl5, rtpl5), 0.8, 1e-12) and close(plain_spearman(hpl5, rtpl5), 1 - 6 * 4 / (5 * 24), 1e-12)
    assert pla.ks_statistic(hpl5, rtpl5) == 0.2 and plain_ks_count(hpl5, rtpl5) == 1
    cdf_at_minus_6 = [Fraction(sum(v <= -6.0 for v in series), 5) for series in (hpl5, rtpl5)]
    assert cdf_at_minus_6 == [0, Fraction(1, 5)]
    print("   five-day example: Spearman 0.8, KS 0.2 (one step of 1/5)")
    green_max, red_min = pla.ks_zone_counts()
    top_green, first_red = green_max / 250, red_min / 250
    print(
        f"   KS green to {green_max} steps ({top_green:.3f}), amber {green_max + 1} to {red_min - 1}, red from {red_min} ({first_red:.3f})"
    )
    assert (green_max, red_min) == (22, 31)
    # Why the metric is computed on integer counts: the float difference of two ECDF values overshoots 0.12.
    assert repr(33 / 250 - 3 / 250) == "0.12000000000000001" and 30 / 250 == 0.12
    assert f"{green_max / 250:.3f}" == "0.088" and f"{red_min / 250:.3f}" == "0.124"
    # Independent route: scan every count and classify on fractions.
    scan = [plain_zone(1.0, c) for c in range(0, 251)]
    assert scan.index("amber") == 23 and scan.index("red") == 31 and scan.count("amber") == 8

    asym_009 = pla.ks_asymptotic_p_value(0.09)
    asym_012 = pla.ks_asymptotic_p_value(0.12)
    print(f"   asymptotic two-sample p-values: {asym_009:.4f} at 0.09 and {asym_012:.4f} at 0.12 (MAR32.42 prints 0.264 and 0.055)")
    # Independent route: the Kolmogorov series summed by hand for lambda = D sqrt(125).
    for d, value in ((0.09, asym_009), (0.12, asym_012)):
        lam = d * math.sqrt(125.0)
        by_hand = 2.0 * (math.exp(-2 * lam**2) - math.exp(-8 * lam**2) + math.exp(-18 * lam**2) - math.exp(-32 * lam**2))
        assert close(value, by_hand, 1e-9)
    assert f"{asym_009:.4f}" == "0.2634" and f"{asym_012:.4f}" == "0.0546"

    exact = {c: pla.ks_exact_p_value(c) for c in (23, 30, 31)}
    print(f"   exact P(D >= 23/250) = {exact[23]:.4f}, P(D >= 30/250) = {exact[30]:.4f}, P(D >= 31/250) = {exact[31]:.4f}")
    assert (f"{exact[23]:.4f}", f"{exact[30]:.4f}", f"{exact[31]:.4f}") == ("0.2409", "0.0546", "0.0427")
    # Independent route: seeded simulation of two independent samples, within 4 standard errors.
    rng = np.random.default_rng(190)
    trials = 6000
    counts = np.array([plain_ks_count(list(rng.standard_normal(250)), list(rng.standard_normal(250))) for _ in range(trials)])
    for c, p in exact.items():
        observed = float(np.mean(counts >= c))
        assert abs(observed - p) < 4 * math.sqrt(p * (1 - p) / trials), (c, observed, p)
    print(f"   so two independent samples from one distribution miss the KS green zone {100 * exact[23]:.1f}% of the time")
    assert f"{100 * exact[23]:.1f}" == "24.1"


# ---------------------------------------------------------------------------
# 2. What the thresholds mean for a jointly normal desk
# ---------------------------------------------------------------------------


def bisect(f, lo: float, hi: float) -> float:
    for _ in range(200):
        mid = 0.5 * (lo + hi)
        if f(mid) < 0.0:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


def section_2_normal_translation() -> None:
    print("2. Translating the thresholds for jointly normal P&L")
    rho_green = pla.pearson_from_spearman(0.80)
    rho_red = pla.pearson_from_spearman(0.70)
    print(f"   Spearman 0.80 is Pearson {rho_green:.4f}; Spearman 0.70 is Pearson {rho_red:.4f}")
    # Independent route: bisection on (6 / pi) asin(rho / 2) written out here.
    for target, value in ((0.80, rho_green), (0.70, rho_red)):
        solved = bisect(lambda r, t=target: 6.0 / math.pi * math.asin(r / 2.0) - t, 0.0, 1.0)
        assert close(value, solved, 1e-10)
    assert (f"{rho_green:.4f}", f"{rho_red:.4f}") == ("0.8135", "0.7167")

    # HPL = RTPL + e with e independent of RTPL: corr^2 = var(RTPL) / var(HPL).
    missing_green = 1.0 - rho_green**2
    missing_red = 1.0 - rho_red**2
    print(f"   missing share of HPL variance: {100 * missing_green:.1f}% at the amber boundary, {100 * missing_red:.1f}% at the red one")
    assert (f"{100 * missing_green:.1f}", f"{100 * missing_red:.1f}") == ("33.8", "48.6")
    vol_ratio_green = math.sqrt(missing_green / (1.0 - missing_green))
    vol_ratio_red = math.sqrt(missing_red / (1.0 - missing_red))
    print(f"   as volatility of the missing P&L over volatility of the RTPL: {vol_ratio_green:.3f} and {vol_ratio_red:.3f}")
    assert close(1.0 / math.sqrt(1.0 + vol_ratio_green**2), rho_green, 1e-12)
    assert (f"{vol_ratio_green:.3f}", f"{vol_ratio_red:.3f}") == ("0.715", "0.973")
    ks_at_green = pla.ks_normal_scale(1.0 / rho_green)
    print(f"   the same desk at the amber boundary has a population KS of only {ks_at_green:.3f}: Spearman binds first")
    assert f"{ks_at_green:.3f}" == "0.050"
    assert f"{1.0 / rho_green:.3f}" == "1.229"  # HPL volatility over RTPL volatility at that boundary

    # Pure scale error: RTPL = HPL / c, perfectly rank-correlated.
    c_amber = bisect(lambda c: pla.ks_normal_scale(c) - 0.09, 1.0001, 5.0)
    c_red = bisect(lambda c: pla.ks_normal_scale(c) - 0.12, 1.0001, 5.0)
    print(f"   pure volatility ratio that gives a population KS of 0.09: {c_amber:.3f}; of 0.12: {c_red:.3f}")
    # Independent route: grid search of sup |Phi(x) - Phi(x / c)|.
    grid = [i / 2000.0 for i in range(0, 12001)]
    for c, target in ((c_amber, 0.09), (c_red, 0.12)):
        brute = max(abs(N01.cdf(x) - N01.cdf(x / c)) for x in grid)
        assert close(brute, target, 1e-6)
    assert (f"{c_amber:.3f}", f"{c_red:.3f}") == ("1.457", "1.659")

    # Pure location error: a constant daily P&L in one series only.
    shift_amber = 2.0 * N01.inv_cdf(0.5 + 0.09 / 2.0)
    shift_red = 2.0 * N01.inv_cdf(0.5 + 0.12 / 2.0)
    print(f"   constant daily offset that gives a population KS of 0.09: {shift_amber:.3f} sigma; of 0.12: {shift_red:.3f} sigma")
    assert close(pla.ks_normal_shift(shift_amber), 0.09, 1e-12) and close(pla.ks_normal_shift(shift_red), 0.12, 1e-12)
    assert (f"{shift_amber:.3f}", f"{shift_red:.3f}") == ("0.226", "0.302")


# ---------------------------------------------------------------------------
# 3. Statistical power on 250 days
# ---------------------------------------------------------------------------


def zone_shares(rho: float, trials: int, seed: int, *, use_engine: bool) -> tuple[float, float, float, float, float]:
    """Shares of green, amber, red, the mean sample Spearman and its standard deviation, for HPL = RTPL + noise."""
    rng = np.random.default_rng(seed)
    noise = math.sqrt(1.0 / rho**2 - 1.0)
    tally = {"green": 0, "amber": 0, "red": 0}
    spearmans = []
    for _ in range(trials):
        rtpl = rng.standard_normal(250)
        hpl = rtpl + noise * rng.standard_normal(250)
        if use_engine:
            result = pla.pla_test(hpl, rtpl)
            tally[result.zone.value] += 1
            spearmans.append(result.spearman)
        else:
            s = plain_spearman(list(hpl), list(rtpl))
            tally[plain_zone(s, plain_ks_count(list(hpl), list(rtpl)))] += 1
            spearmans.append(s)
    arr = np.array(spearmans)
    return tally["green"] / trials, tally["amber"] / trials, tally["red"] / trials, float(arr.mean()), float(arr.std(ddof=1))


def section_3_power() -> None:
    print("3. Zone probabilities on one 250-day window, HPL = RTPL + independent normal noise")
    trials = 2000
    quoted = {
        0.95: ("100", "0", "0"),
        0.90: ("97", "3", "0"),
        0.85: ("77", "22", "1"),
        0.8135: ("29", "68", "3"),
        0.78: ("3", "88", "9"),
        0.7167: ("0", "31", "69"),
        0.65: ("0", "1", "99"),
    }
    print("   Pearson   pop. Spearman   green   amber   red    sd of sample Spearman")
    results = {}
    pop_quoted = {0.95: "0.945", 0.90: "0.891", 0.85: "0.838", 0.8135: "0.800", 0.78: "0.765", 0.7167: "0.700", 0.65: "0.632"}
    for i, rho in enumerate(quoted):
        green, amber, red, mean_s, sd_s = zone_shares(rho, trials, 300 + i, use_engine=True)
        results[rho] = (green, amber, red, mean_s, sd_s)
        pop = pla.spearman_from_pearson(rho)
        # Independent route for the population column: (6 / pi) asin(rho / 2) written out here.
        assert close(pop, 6.0 / math.pi * math.asin(rho / 2.0), 1e-15) and f"{pop:.3f}" == pop_quoted[rho]
        print(f"   {rho:<8}  {pop:.3f}           {100 * green:5.1f}   {100 * amber:5.1f}   {100 * red:5.1f}   {sd_s:.4f}")
        # The sample Spearman is centred on the closed-form population value.
        assert abs(mean_s - pla.spearman_from_pearson(rho)) < 4 * sd_s / math.sqrt(trials) + 0.004
    # Independent route: a second simulation with other seeds, plain-Python ranks and a merge-based KS.
    check_trials = 500
    for i, rho in enumerate((0.85, 0.8135, 0.7167)):
        green2, amber2, red2, _, _ = zone_shares(rho, check_trials, 900 + i, use_engine=False)
        for first, second in zip(results[rho][:3], (green2, amber2, red2), strict=True):
            pooled = 0.5 * (first + second)
            se = math.sqrt(pooled * (1 - pooled) * (1 / trials + 1 / check_trials))
            assert abs(first - second) <= 4 * se + 1e-12, (rho, first, second)
    # The quoted "about" figures: each within 4 standard errors of the simulated share.
    for rho, shares in quoted.items():
        for observed, text in zip(results[rho][:3], shares, strict=True):
            target = float(text) / 100.0
            se = math.sqrt(target * (1 - target) / trials)
            assert abs(observed - target) <= 4 * se + 0.005, (rho, observed, text)  # 0.005: quoted to a whole percent
    sd_at_boundary = results[0.8135][4]
    print(f"   sampling sd of the Spearman metric near the amber boundary: about {sd_at_boundary:.3f}")
    assert close(sd_at_boundary, 0.025, 0.002)
    # Fieller-style large-sample check of that sd: (1 - rho_s^2) x sqrt(1.06 / (n - 3)) on the Fisher scale.
    rho_s = 0.80
    approx_sd = (1 - rho_s**2) * math.sqrt(1.06 / 247.0)
    print(f"   large-sample approximation of that sd: {approx_sd:.3f}")
    assert close(sd_at_boundary, approx_sd, 0.003)
    explained, not_green = 0.85**2, results[0.85][1] + results[0.85][2]
    print(f"   Pearson 0.85 explains {100 * explained:.0f}% of HPL variance and is amber or red in about {100 * not_green:.0f}% of windows")
    assert f"{100 * explained:.0f}" == "72" and close(not_green, 0.23, 0.04)
    assert pla.ks_normal_scale(1.4) < 0.09  # a volatility ratio of 1.4 with aligned ranks is green in population
    needed = 0.80 + 1.645 * sd_at_boundary
    needed_pearson = pla.pearson_from_spearman(needed)
    print(
        f"   population Spearman for a 95% chance of clearing 0.80 on one window: about {needed:.2f} (Pearson about {needed_pearson:.2f})"
    )
    assert f"{needed:.2f}" == "0.84" and f"{needed_pearson:.2f}" == "0.85"

    # The KS metric when the two series share one distribution but are correlated.
    print("   KS false alarms when HPL and RTPL have the same distribution:")
    rng = np.random.default_rng(77)
    quoted_ks = {0.0: 24.1, 0.5: 13.0, 0.9: 0.5}
    for rho, about in quoted_ks.items():
        misses = 0
        ks_trials = 3000
        counts = []
        for _ in range(ks_trials):
            x = rng.standard_normal(250)
            y = rho * x + math.sqrt(1 - rho * rho) * rng.standard_normal(250)
            c = pla.ks_count_difference(x, y)
            counts.append(c)
            misses += c >= 23
        share = misses / ks_trials
        print(f"     correlation {rho}: P(KS not green) about {100 * share:.1f}%, mean KS {np.mean(counts) / 250:.3f}")
        target = about / 100.0
        assert abs(share - target) <= 4 * math.sqrt(target * (1 - target) / ks_trials) + 0.002, (rho, share)
    assert close(quoted_ks[0.0] / 100.0, pla.ks_exact_p_value(23), 0.0005)


# ---------------------------------------------------------------------------
# 4. Five hypothetical desks
# ---------------------------------------------------------------------------


def build_desks() -> dict[str, tuple[list[float], list[float]]]:
    """HPL and RTPL (250 days, USD thousand) for five hypothetical desks, each with one named defect."""
    gen = Lcg(20261204)
    n = 250
    desks: dict[str, tuple[list[float], list[float]]] = {}

    # A. Rates flow: the risk model omits only a small basis.
    core = gen.normals(n)
    basis = gen.normals(n)
    desks["A rates flow"] = ([900.0 * c + 120.0 * b for c, b in zip(core, basis, strict=True)], [900.0 * c for c in core])

    # B. Credit trading: bond-CDS basis is not a risk factor of the ES model.
    spread = gen.normals(n)
    cds_basis = gen.normals(n)
    desks["B credit, basis missing"] = (
        [600.0 * s + 470.0 * b for s, b in zip(spread, cds_basis, strict=True)],
        [600.0 * s for s in spread],
    )

    # C. Hedged exotics: the modelled factor is hedged down to 15% of its gross size; the residual is unmodelled.
    market = gen.normals(n)
    residual = gen.normals(n)
    desks["C hedged exotics"] = (
        [0.15 * 1000.0 * m + 260.0 * r for m, r in zip(market, residual, strict=True)],
        [0.15 * 1000.0 * m for m in market],
    )

    # D. Short-gamma options: theta is in the HPL but the RTPL is computed from risk factor moves only.
    move = gen.normals(n)
    theta = 140.0
    gamma_pnl = [400.0 * x - 70.0 * (x * x) for x in move]
    desks["D options, theta mismatch"] = ([theta + g for g in gamma_pnl], gamma_pnl)

    # E. Asia desk: HPL marks at the Tokyo close, the risk system snapshots at the London close.
    asia = gen.normals(n + 1)  # moves during Asian hours
    europe = gen.normals(n + 1)  # moves between the Tokyo close and the London close
    hpl_e = [500.0 * (europe[t] + asia[t + 1]) for t in range(n)]  # Tokyo close to Tokyo close
    rtpl_e = [500.0 * (asia[t + 1] + europe[t + 1]) for t in range(n)]  # London close to London close
    desks["E Asia desk, snapshot mismatch"] = (hpl_e, rtpl_e)
    return desks


def section_4_desks() -> dict[str, pla.PlaResult]:
    print("4. Five hypothetical desks, 250 days each")
    desks = build_desks()
    quoted = {
        "A rates flow": ("0.991", "0.032", "green"),
        "B credit, basis missing": ("0.744", "0.080", "amber"),
        "C hedged exotics": ("0.564", "0.180", "red"),
        "D options, theta mismatch": ("1.000", "0.188", "red"),
        "E Asia desk, snapshot mismatch": ("0.519", "0.048", "red"),
    }
    results = {}
    for name, (hpl, rtpl) in desks.items():
        result = pla.pla_test(hpl, rtpl)
        results[name] = result
        count = plain_ks_count(hpl, rtpl)
        # Independent route: rank-difference Spearman, merge-based KS count, zone on exact fractions.
        assert close(result.spearman, plain_spearman(hpl, rtpl), 1e-12)
        assert result.ks == count / 250
        assert result.zone.value == plain_zone(result.spearman, count)
        print(f"   {name:<32} Spearman {result.spearman:.3f}  KS {result.ks:.3f} ({count} steps)  {result.zone.value}")
        assert (f"{result.spearman:.3f}", f"{result.ks:.3f}", result.zone.value) == quoted[name], name

    # Desk B: what the model would have to explain.
    share_b = 470.0**2 / (600.0**2 + 470.0**2)
    rho_b = 600.0 / math.sqrt(600.0**2 + 470.0**2)
    pop_b = pla.spearman_from_pearson(rho_b)
    print(f"   desk B: the basis is {100 * share_b:.1f}% of HPL variance; population Pearson {rho_b:.3f}, Spearman {pop_b:.3f}")
    assert f"{100 * share_b:.1f}" == "38.0" and f"{rho_b:.3f}" == "0.787" and f"{pop_b:.3f}" == "0.773"
    assert close(rho_b**2, 1.0 - share_b, 1e-12)

    # Desk C: the hedge shrinks the modelled P&L, not the unmodelled one.
    rho_c = 150.0 / math.sqrt(150.0**2 + 260.0**2)
    rho_c_unhedged = 1000.0 / math.sqrt(1000.0**2 + 260.0**2)
    print(f"   desk C: population Pearson {rho_c:.3f} hedged against {rho_c_unhedged:.3f} for the same book unhedged")
    assert f"{rho_c:.3f}" == "0.500" and f"{rho_c_unhedged:.3f}" == "0.968"
    assert pla.spearman_from_pearson(rho_c_unhedged) > 0.80 > 0.70 > pla.spearman_from_pearson(rho_c)
    # ... and its KS: the RTPL is half as volatile as the HPL.
    ks_c = pla.ks_normal_scale(1.0 / rho_c)
    print(f"   desk C: volatility ratio {1 / rho_c:.2f} gives a population KS of {ks_c:.3f}")
    assert f"{1 / rho_c:.2f}" == "2.00" and f"{ks_c:.3f}" == "0.161"

    # Desk D: a pure offset. Spearman is exactly 1 because HPL - RTPL is a constant.
    hpl_d, rtpl_d = desks["D options, theta mismatch"]
    assert max(abs((h - r) - 140.0) for h, r in zip(hpl_d, rtpl_d, strict=True)) < 1e-9
    sd_d = float(np.std(rtpl_d, ddof=1))
    print(f"   desk D: theta of 140 a day is {140.0 / sd_d:.2f} standard deviations of the RTPL ({sd_d:.0f})")
    assert f"{140.0 / sd_d:.2f}" == "0.34" and f"{sd_d:.0f}" == "414"
    # Model value of that standard deviation: Var(400 x - 70 x^2) = 400^2 + 2 x 70^2 for standard normal x.
    assert close(sd_d, math.sqrt(400.0**2 + 2 * 70.0**2), 4 * math.sqrt(400.0**2 + 2 * 70.0**2) / math.sqrt(2 * 249))

    # Desk E: one of the two sessions is shared, so the population correlation is one half.
    assert pla.spearman_from_pearson(0.5) < 0.70
    print(f"   desk E: population Pearson 0.5, Spearman {pla.spearman_from_pearson(0.5):.3f}")
    assert f"{pla.spearman_from_pearson(0.5):.3f}" == "0.483"
    return results


def section_5_remediation() -> None:
    print("5. The same desks after the permitted fix")
    desks = build_desks()
    fixed: dict[str, tuple[list[float], list[float]]] = {}

    # D: passage of time treated consistently in HPL and RTPL (MAR32.27).
    hpl_d, rtpl_d = desks["D options, theta mismatch"]
    fixed["D with theta in the RTPL"] = (hpl_d, [r + 140.0 for r in rtpl_d])

    # E: RTPL snapshot aligned to the HPL snapshot (MAR32.31 FAQ1); what remains is a small pricing difference.
    hpl_e, _ = desks["E Asia desk, snapshot mismatch"]
    gen = Lcg(4242)
    fixed["E with the snapshot aligned"] = (hpl_e, [h + 60.0 * gen.normal() for h in hpl_e])

    # B: the basis added as a risk factor; it is non-modellable, so it enters the RTPL and is capitalised in SES.
    gen_b = Lcg(777)
    hpl_b, _ = desks["B credit, basis missing"]
    fixed["B with the basis as an NMRF"] = (hpl_b, [h + 90.0 * gen_b.normal() for h in hpl_b])

    quoted = {
        "D with theta in the RTPL": ("1.000", "0.000", "green"),
        "E with the snapshot aligned": ("0.996", "0.024", "green"),
        "B with the basis as an NMRF": ("0.992", "0.032", "green"),
    }
    for name, (hpl, rtpl) in fixed.items():
        result = pla.pla_test(hpl, rtpl)
        count = plain_ks_count(hpl, rtpl)
        assert result.zone.value == plain_zone(plain_spearman(hpl, rtpl), count)
        print(f"   {name:<32} Spearman {result.spearman:.3f}  KS {result.ks:.3f}  {result.zone.value}")
        assert (f"{result.spearman:.3f}", f"{result.ks:.3f}", result.zone.value) == quoted[name], name

    # What is not permitted: aligning the HPL to the RTPL, or netting off "operational noise" (MAR32.33).
    # Desk C has no data fix: the unmodelled residual is real, so the remedy is a model change or a desk change.
    hpl_c, rtpl_c = desks["C hedged exotics"]
    assert pla.pla_test(hpl_c, rtpl_c).zone is Zone.RED


# ---------------------------------------------------------------------------
# 6. The amber surcharge
# ---------------------------------------------------------------------------


def section_6_surcharge() -> None:
    print("6. Amber-zone capital surcharge (MAR33.45), USD million, hypothetical")
    sa_by_desk = {"rates": 40.0, "credit": 25.0, "fx": 15.0, "equity": 20.0, "exotics": 30.0}
    zones = {"rates": Zone.GREEN, "credit": Zone.AMBER, "fx": Zone.GREEN, "equity": Zone.GREEN, "exotics": Zone.RED}
    sa_ga, ima_ga = 80.0, 50.0  # the four in-model desks as one portfolio
    s = cap.amber_surcharge(sa_by_desk, zones, sa_ga, ima_ga)
    k_exact = Fraction(1, 2) * Fraction(25, 40 + 25 + 15 + 20)
    print(f"   k = 0.5 x 25 / 100 = {s.k:.3f}; surcharge = {s.k:.3f} x (80 - 50) = {s.amount:.2f}")
    assert Fraction(s.k).limit_denominator(10_000) == k_exact == Fraction(1, 8)
    assert close(s.amount, float(k_exact * (80 - 50)), 1e-12) and f"{s.amount:.2f}" == "3.75"
    print(f"   the surcharge is {100 * s.amount / ima_ga:.1f}% of the model's own number and returns {100 * s.k:.1f}% of the model benefit")
    assert f"{100 * s.amount / ima_ga:.1f}" == "7.5"

    # The red desk's SA_i is not in the denominator.
    assert sum(v for d, v in sa_by_desk.items() if zones[d] is not Zone.RED) == 100.0
    # Every in-model desk amber: k = 0.5, half of the benefit is handed back.
    all_amber = {d: (Zone.RED if z is Zone.RED else Zone.AMBER) for d, z in zones.items()}
    s_all = cap.amber_surcharge(sa_by_desk, all_amber, sa_ga, ima_ga)
    print(f"   all four in-model desks amber: k = {s_all.k:.2f}, surcharge {s_all.amount:.2f}")
    assert s_all.k == 0.5 and s_all.amount == 15.0
    # The rates desk turning amber as well.
    two = dict(zones, rates=Zone.AMBER)
    s_two = cap.amber_surcharge(sa_by_desk, two, sa_ga, ima_ga)
    print(f"   rates amber as well: k = {s_two.k:.3f}, surcharge {s_two.amount:.2f}")
    assert Fraction(s_two.k).limit_denominator(10_000) == Fraction(65, 200) and f"{s_two.amount:.2f}" == "9.75"
    # No benefit, no surcharge.
    assert cap.amber_surcharge(sa_by_desk, zones, 45.0, 50.0).amount == 0.0

    # Cliff: amber against red for the credit desk, holding the other inputs fixed.
    # Red: the desk leaves the model. Hypothetical re-run numbers for the three remaining desks:
    sa_ga_without, ima_ga_without, c_u_with_credit = 62.0, 41.0, 48.0
    c_u_before = 30.0
    acr_amber = cap.aggregate_capital(c_a=42.0, drc=8.0, surcharge=s.amount, c_u=c_u_before, sa_all_desks=105.0, sa_ga=sa_ga)
    acr_red = cap.aggregate_capital(c_a=34.0, drc=7.0, surcharge=0.0, c_u=c_u_with_credit, sa_all_desks=105.0, sa_ga=sa_ga_without)
    assert acr_amber.ima_ga == ima_ga and acr_red.ima_ga == ima_ga_without
    print(f"   ACR with credit amber: {acr_amber.acr_total:.2f}; with credit red: {acr_red.acr_total:.2f}")
    assert close(acr_amber.acr_total, 50.0 + 3.75 + 30.0, 1e-12) and close(acr_red.acr_total, 41.0 + 48.0, 1e-12)
    assert (f"{acr_amber.acr_total:.2f}", f"{acr_red.acr_total:.2f}") == ("83.75", "89.00")
    assert f"{ima_ga + c_u_before:.2f}" == "80.00"  # all four desks green
    print(f"   amber costs {acr_amber.acr_total - 80.0:.2f} over all-green; red costs {acr_red.acr_total - 80.0:.2f}")


# ---------------------------------------------------------------------------
# 7. A desk through eight quarters
# ---------------------------------------------------------------------------


def section_7_through_time() -> None:
    print("7. Desk B through eight quarterly tests (basis volatility rises, then the basis is modelled)")
    gen = Lcg(1907)
    quarter = 63
    n_days = 250 + 8 * quarter
    # Volatility of the unmodelled basis per day: calm, then stressed, then captured by the model.
    hpl, rtpl = [], []
    for t in range(n_days):
        s = gen.normal()
        b = gen.normal()
        if t < 250 + 1 * quarter:
            basis_vol, modelled = 250.0, False
        elif t < 250 + 5 * quarter:
            basis_vol, modelled = 620.0, False
        else:
            basis_vol, modelled = 620.0, True
        hpl.append(600.0 * s + basis_vol * b)
        rtpl.append(600.0 * s + (basis_vol * b if modelled else 0.0) + 40.0 * gen.normal())
    quoted = [
        ("0.926", "0.048", "green", "green"),
        ("0.872", "0.060", "green", "green"),
        ("0.806", "0.080", "green", "green"),
        ("0.743", "0.104", "amber", "amber"),
        ("0.688", "0.108", "red", "red"),
        ("0.759", "0.084", "amber", "red"),
        ("0.839", "0.064", "green", "green"),
        ("0.926", "0.044", "green", "green"),
    ]
    status = Zone.GREEN
    oracle_status = "green"
    for q in range(1, 9):
        end = 250 + q * quarter
        result = pla.pla_test(hpl[:end], rtpl[:end])
        status = cap.next_desk_zone(status, result.zone, backtest_passes=True)
        # Independent route: the readmission rule written as a lookup (MAR32.43(2)).
        h, r = hpl[end - 250 : end], rtpl[end - 250 : end]
        metrics = plain_zone(plain_spearman(h, r), plain_ks_count(h, r))
        oracle_status = ("green" if metrics == "green" else "red") if oracle_status == "red" else metrics
        assert status.value == oracle_status
        print(f"   Q{q}: Spearman {result.spearman:.3f}  KS {result.ks:.3f}  metrics {result.zone.value:<5}  desk status {status.value}")
        assert (f"{result.spearman:.3f}", f"{result.ks:.3f}", result.zone.value, status.value) == quoted[q - 1], q
    print("   Q6 shows the path dependence: amber metrics, but a desk that is out needs green metrics to return")


def main() -> None:
    section_1_thresholds()
    section_2_normal_translation()
    section_3_power()
    section_4_desks()
    section_5_remediation()
    section_6_surcharge()
    section_7_through_time()
    print("All note 19 numbers verified.")


if __name__ == "__main__":
    main()
