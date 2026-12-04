"""Numbers for note 20, Backtesting and the Capital Multiplier.

Prints and asserts every number the note quotes, using `frtb_engine.ima.backtest` and checking each
result against an independent route: exact binomial probabilities in fractions, the probabilities
printed in MAR99, normal quantiles from a bisection on erf, plain-Python VaR and exception counts,
and seeded simulation within four standard errors.
The desks and their P&L are hypothetical and come from a deterministic generator defined here.

Run: python 19-FRTB-Mastery/code/frtb_20_backtesting.py
"""

from __future__ import annotations

import math
import sys
from fractions import Fraction
from pathlib import Path
from statistics import NormalDist

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))

from frtb_engine.ima import backtest as bt  # noqa: E402
from frtb_engine.ima.types import Zone  # noqa: E402

N01 = NormalDist()
P99 = Fraction(1, 100)
P975 = Fraction(25, 1000)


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


def exact_pmf(k: int, n: int, p: Fraction) -> Fraction:
    return math.comb(n, k) * p**k * (1 - p) ** (n - k)


def exact_cdf(k: int, n: int, p: Fraction) -> Fraction:
    return sum((exact_pmf(i, n, p) for i in range(0, k + 1)), Fraction(0))


def exact_sf(k: int, n: int, p: Fraction) -> Fraction:
    """P(X >= k)."""
    return 1 - exact_cdf(k - 1, n, p)


def erf_quantile(alpha: float) -> float:
    """Standard normal quantile by bisection on 0.5 (1 + erf(x / sqrt 2)): an oracle that avoids NormalDist.inv_cdf."""
    lo, hi = -10.0, 10.0
    for _ in range(200):
        mid = 0.5 * (lo + hi)
        if 0.5 * (1.0 + math.erf(mid / math.sqrt(2.0))) < alpha:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


def plain_var(history: list[float], alpha: float) -> float:
    """Historical VaR without numpy: the (floor(n (1 - alpha)) + 1)-th worst loss."""
    losses = sorted((-x for x in history), reverse=True)
    return losses[int(math.floor(round(len(losses) * (1.0 - alpha), 9)))]


def plain_exceptions(pnl: list[float], var: list[float]) -> int:
    return sum(1 for p, v in zip(pnl, var, strict=True) if math.isnan(p) or math.isnan(v) or -p > v)


# ---------------------------------------------------------------------------
# 1. The binomial behind the bank-wide zones
# ---------------------------------------------------------------------------


def section_1_binomial() -> None:
    print("1. Bank-wide zones: Binomial(250, 1%) (MAR99.11, MAR99.17)")
    printed_cumulative = ["8.11", "28.58", "54.32", "75.81", "89.22", "95.88", "98.63", "99.60", "99.89", "99.97", "99.99"]
    for k, printed in enumerate(printed_cumulative):
        engine = bt.binomial_cdf(k, 250, 0.01)
        exact = exact_cdf(k, 250, P99)
        assert close(engine, float(exact), 1e-13)
        assert f"{100 * engine:.2f}" == printed, (k, engine)
    print(f"   cumulative probabilities for 0 to 10 exceptions: {', '.join(printed_cumulative)} (%), as printed in MAR99.17 Table 2")
    mean = 250 * P99
    print(f"   expected exceptions for an accurate model: {float(mean)}; P(0) = {100 * bt.binomial_pmf(0, 250, 0.01):.1f}%")
    assert mean == Fraction(5, 2) and f"{100 * float(exact_pmf(0, 250, P99)):.1f}" == "8.1"

    amber, red = bt.zone_boundaries()
    assert (amber, red) == (5, 10)
    # Independent route: first k with exact cumulative probability at or above 95% and 99.99%.
    first_95 = next(k for k in range(251) if exact_cdf(k, 250, P99) >= Fraction(95, 100))
    first_9999 = next(k for k in range(251) if exact_cdf(k, 250, P99) >= Fraction(9999, 10000))
    assert (first_95, first_9999) == (5, 10)
    print(f"   amber starts at {amber} (first cumulative probability >= 95%), red at {red} (first >= 99.99%)")

    p_green = bt.binomial_cdf(4, 250, 0.01)
    p_red = bt.binomial_sf(10, 250, 0.01)
    p_amber = 1.0 - p_green - p_red
    print(f"   an accurate model is green {100 * p_green:.2f}%, amber {100 * p_amber:.2f}%, red {100 * p_red:.3f}% of the time")
    assert close(p_red, float(exact_sf(10, 250, P99)), 1e-15) and close(
        p_amber, float(exact_cdf(9, 250, P99) - exact_cdf(4, 250, P99)), 1e-12
    )
    assert (f"{100 * p_green:.2f}", f"{100 * p_amber:.2f}", f"{100 * p_red:.3f}") == ("89.22", "10.76", "0.025")
    type1 = bt.type_1_error(5)
    print(f"   type 1 error of a five-exception cut-off: {100 * type1:.1f}% (MAR99.11 Table 1 prints 10.8%)")
    assert f"{100 * type1:.1f}" == "10.8" and close(type1, 1.0 - p_green, 1e-12)

    print("   type 2 error (inaccurate model still green, fewer than 5 exceptions) by true coverage:")
    printed_type2 = {0.98: "43.9", 0.97: "12.8", 0.96: "2.7", 0.95: "0.5"}
    for coverage, printed in printed_type2.items():
        p = Fraction(str(1 - coverage)).limit_denominator(100)
        value = bt.type_2_error(5, coverage)
        assert close(value, float(exact_cdf(4, 250, p)), 1e-12)
        print(f"     coverage {coverage:.0%}: {100 * value:.1f}%")
        assert f"{100 * value:.1f}" == printed
    still_not_red = bt.type_2_error(10, 0.97)
    print(f"   a 97% model avoids the red zone {100 * still_not_red:.1f}% of the time (MAR99.11 prints 77.9%)")
    assert f"{100 * still_not_red:.1f}" == "77.9"

    print("   boundaries for other sample sizes (MAR99.17): (amber, red)")
    quoted = {125: (3, 7), 250: (5, 10), 500: (9, 15), 1000: (15, 24)}
    for n, pair in quoted.items():
        got = bt.zone_boundaries(n)
        oracle = (
            next(k for k in range(n + 1) if exact_cdf(k, n, P99) >= Fraction(95, 100)),
            next(k for k in range(n + 1) if exact_cdf(k, n, P99) >= Fraction(9999, 10000)),
        )
        print(f"     n = {n}: {got}")
        assert got == pair == oracle


# ---------------------------------------------------------------------------
# 2. The multiplier
# ---------------------------------------------------------------------------


def section_2_multiplier() -> None:
    print("2. The multiplication factor (MAR32.9 Table 1, MAR33.42, MAR99.21)")
    table = [bt.bankwide_zone(k).multiplier for k in range(0, 11)]
    print(f"   table for 0 to 10 exceptions: {table}")
    assert table == [1.5, 1.5, 1.5, 1.5, 1.5, 1.7, 1.76, 1.83, 1.88, 1.92, 2.0]
    assert bt.bankwide_zone(4).zone is Zone.GREEN and bt.bankwide_zone(5).zone is Zone.AMBER and bt.bankwide_zone(10).zone is Zone.RED
    assert bt.bankwide_zone(40).multiplier == 2.0

    z99, z98 = erf_quantile(0.99), erf_quantile(0.98)
    print(f"   normal 99th over 98th percentile: {z99:.4f} / {z98:.4f} = {z99 / z98:.4f} (MAR99.21 says approximately 1.14)")
    assert (f"{z99:.4f}", f"{z98:.4f}", f"{z99 / z98:.4f}") == ("2.3263", "2.0537", "1.1327")
    print("   exceptions  implied coverage  1.5 x z(99%) / z(coverage)  table")
    quoted = {
        5: ("98.0", "1.699", "1.70"),
        6: ("97.6", "1.765", "1.76"),
        7: ("97.2", "1.826", "1.83"),
        8: ("96.8", "1.884", "1.88"),
        9: ("96.4", "1.940", "1.92"),
    }
    for k, (cov, scaled, tab) in quoted.items():
        coverage = 1 - Fraction(k, 250)
        value = bt.coverage_scaling_multiplier(k)
        oracle = 1.5 * z99 / erf_quantile(float(coverage))
        assert close(value, oracle, 1e-9)
        print(f"     {k}           {100 * float(coverage):.1f}%             {value:.3f}                    {bt.BANKWIDE_MULTIPLIER[k]:.2f}")
        assert (f"{100 * float(coverage):.1f}", f"{value:.3f}", f"{bt.BANKWIDE_MULTIPLIER[k]:.2f}") == (cov, scaled, tab)
    matches = [k for k in range(5, 10) if f"{bt.coverage_scaling_multiplier(k):.2f}" == f"{bt.BANKWIDE_MULTIPLIER[k]:.2f}"]
    near = [k for k in range(5, 10) if abs(bt.coverage_scaling_multiplier(k) - bt.BANKWIDE_MULTIPLIER[k]) < 0.005]
    print(f"   the normal scaling reproduces the table within 0.005 for {near} exceptions; nine gives 1.94 against 1.92")
    assert near == matches == [5, 6, 7, 8]

    print("   effect on the averaged IMCC term of C_A (m_c x IMCC_avg):")
    for k, text in ((5, "13.3"), (9, "28.0"), (10, "33.3")):
        uplift = Fraction(str(bt.bankwide_zone(k).multiplier)) / Fraction(3, 2) - 1
        print(f"     {k} exceptions: +{100 * float(uplift):.1f}%")
        assert f"{100 * float(uplift):.1f}" == text
    assert bt.multiplication_factor(6, qualitative_add_on=0.2) == 1.96

    # The note's reading of a 6-against-APL, 4-against-HPL result.
    six_or_more = bt.binomial_sf(6, 250, 0.01)
    uplift_six = bt.bankwide_zone(max(6, 4)).multiplier / 1.5 - 1.0
    print(f"   six exceptions: P(6 or more) = {100 * six_or_more:.2f}% for an accurate model; uplift {100 * uplift_six:.1f}%")
    assert close(six_or_more, float(1 - exact_cdf(5, 250, P99)), 1e-13)
    assert (f"{100 * six_or_more:.2f}", f"{100 * uplift_six:.1f}") == ("4.12", "17.3")

    expected = bt.expected_multiplier()
    exact = sum(exact_pmf(k, 250, P99) * (Fraction(str(bt.BANKWIDE_MULTIPLIER[k])) if k < 10 else Fraction(2)) for k in range(251))
    print(f"   expected multiplier of an accurate model: {expected:.4f}, {100 * (expected / 1.5 - 1):.1f}% above 1.5")
    assert close(expected, float(exact), 1e-12) and f"{expected:.4f}" == "1.5253" and f"{100 * (expected / 1.5 - 1):.1f}" == "1.7"


# ---------------------------------------------------------------------------
# 3. Desk-level thresholds
# ---------------------------------------------------------------------------


def bisect(f, lo: float, hi: float) -> float:
    for _ in range(200):
        mid = 0.5 * (lo + hi)
        if f(mid) < 0.0:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


def section_3_desk_thresholds() -> None:
    print("3. Desk-level test: more than 12 at 99% or more than 30 at 97.5% (MAR32.19)")
    mean99, mean975 = 250 * P99, 250 * P975
    print(f"   expected exceptions of an accurate desk model: {float(mean99)} at 99%, {float(mean975)} at 97.5%")
    assert mean99 == Fraction(5, 2) and mean975 == Fraction(25, 4)
    assert bt.DeskBacktest(12, 30, 250).passes and not bt.DeskBacktest(13, 0, 250).passes and not bt.DeskBacktest(0, 31, 250).passes
    fail99 = bt.binomial_sf(13, 250, 0.01)
    fail975 = bt.binomial_sf(31, 250, 0.025)
    print(f"   P(13 or more | 1%) = {fail99:.2e}; P(31 or more | 2.5%) = {fail975:.1e}")
    assert close(fail99 / float(exact_sf(13, 250, P99)), 1.0, 1e-9) and close(fail975 / float(exact_sf(31, 250, P975)), 1.0, 1e-9)
    assert f"{fail99:.2e}" == "1.94e-06" and f"{fail975:.1e}" == "3.9e-13"
    rate99, rate975 = Fraction(13, 250), Fraction(31, 250)
    mult99, mult975 = float(rate99 / P99), float(rate975 / P975)
    print(
        f"   failing counts as rates: {100 * float(rate99):.1f}% and {100 * float(rate975):.1f}%, {mult99:.1f} and {mult975:.2f} x nominal"
    )
    assert (f"{100 * float(rate99):.1f}", f"{100 * float(rate975):.1f}") == ("5.2", "12.4")
    assert (f"{mult99:.1f}", f"{mult975:.2f}") == ("5.2", "4.96")

    # True exception rate at which the desk fails half the time, and the VaR understatement that implies for a normal P&L.
    half99 = bisect(lambda p: bt.binomial_sf(13, 250, p) - 0.5, 1e-4, 0.5)
    half975 = bisect(lambda p: bt.binomial_sf(31, 250, p) - 0.5, 1e-4, 0.5)
    under99 = erf_quantile(0.99) / erf_quantile(1 - half99)
    under975 = erf_quantile(0.975) / erf_quantile(1 - half975)
    print(f"   50% chance of failing needs a true rate of {100 * half99:.2f}% at 99% (true volatility {under99:.2f} x the model's)")
    print(f"   and {100 * half975:.2f}% at 97.5% (true volatility {under975:.2f} x the model's): the 99% test binds first for normal tails")
    assert (f"{100 * half99:.2f}", f"{under99:.2f}", f"{100 * half975:.2f}", f"{under975:.2f}") == ("5.06", "1.42", "12.25", "1.69")
    # Independent route: the median of a binomial is close to its mean, so the rates sit near 12.67/250 and 30.67/250.
    assert close(half99, 12.67 / 250, 0.0005) and close(half975, 30.67 / 250, 0.0005)

    print("   volatility understated by a factor f, normal P&L, independent days:")
    print("     f     rate at 99%   P(desk fails at 99%)   P(desk fails at 97.5%)   P(bank amber or red)   expected multiplier")
    quoted = {
        1.0: ("1.00", "0.0002", "0.0000", "10.8", "1.525"),
        1.2: ("2.63", "1.59", "0.0006", "78.8", "1.766"),
        1.3: ("3.68", "13.45", "0.0558", "95.4", "1.895"),
        1.5: ("6.05", "74.97", "8.21", "99.9", "1.993"),
    }
    for f, texts in quoted.items():
        r99 = 1.0 - N01.cdf(N01.inv_cdf(0.99) / f)
        r975 = 1.0 - N01.cdf(N01.inv_cdf(0.975) / f)
        # Independent route for the rates: erf.
        assert close(r99, 0.5 * math.erfc(erf_quantile(0.99) / f / math.sqrt(2.0)), 1e-12)
        d99, d975 = bt.binomial_sf(13, 250, r99), bt.binomial_sf(31, 250, r975)
        bank = bt.binomial_sf(5, 250, r99)
        m = bt.expected_multiplier(true_coverage=1.0 - r99)
        by_hand = sum(bt.binomial_pmf(k, 250, r99) * table_value(k) for k in range(251))
        assert close(m, by_hand, 1e-12)
        got = (
            f"{100 * r99:.2f}",
            f"{100 * d99:.2f}" if f > 1.0 else f"{100 * d99:.4f}",
            f"{100 * d975:.4f}" if f < 1.4 else f"{100 * d975:.2f}",
        )
        print(
            f"     {f}   {got[0]}%         {got[1]}%                 {got[2]}%                  {100 * bank:.1f}%                  {m:.3f}"
        )
        assert (*got, f"{100 * bank:.1f}", f"{m:.3f}") == texts, (f, got, bank, m)


def table_value(k: int) -> float:
    """MAR32.9 Table 1 typed out again as an oracle."""
    return {5: 1.70, 6: 1.76, 7: 1.83, 8: 1.88, 9: 1.92}.get(k, 1.50 if k < 5 else 2.00)


# ---------------------------------------------------------------------------
# 4. Simulated desks
# ---------------------------------------------------------------------------


def desk_series(seed: int, vol_path: list[float], intraday_vol: float) -> tuple[list[float], list[float]]:
    """(HPL, APL) per day in USD thousand: HPL is the static-position P&L, APL adds intraday trading."""
    gen = Lcg(seed)
    hpl, apl = [], []
    for vol in vol_path:
        h = vol * gen.normal()
        hpl.append(h)
        apl.append(h + intraday_vol * gen.normal())
    return hpl, apl


def run_desk(name: str, hpl: list[float], apl: list[float]) -> tuple[bt.DeskBacktest, dict[str, int], list[int]]:
    var99 = bt.rolling_historical_var(hpl, 0.99)
    var975 = bt.rolling_historical_var(hpl, 0.975)
    result = bt.desk_backtest(apl, hpl, var99, var975)
    # Independent route: plain-Python VaR and counting over the last 250 days.
    n = len(hpl)
    p_var99 = [plain_var(hpl[t - 250 : t], 0.99) for t in range(n - 250, n)]
    p_var975 = [plain_var(hpl[t - 250 : t], 0.975) for t in range(n - 250, n)]
    counts = {
        "hpl99": plain_exceptions(hpl[-250:], p_var99),
        "apl99": plain_exceptions(apl[-250:], p_var99),
        "hpl975": plain_exceptions(hpl[-250:], p_var975),
        "apl975": plain_exceptions(apl[-250:], p_var975),
    }
    assert result.exceptions_99 == max(counts["hpl99"], counts["apl99"])
    assert result.exceptions_975 == max(counts["hpl975"], counts["apl975"])
    days = [int(d) for d in bt.exception_days(np.asarray(hpl[-250:]), var99[-250:])]
    assert len(days) == counts["hpl99"]
    print(
        f"   {name:<28} 99%: HPL {counts['hpl99']:>2}, APL {counts['apl99']:>2} -> {result.exceptions_99:>2};"
        f" 97.5%: HPL {counts['hpl975']:>2}, APL {counts['apl975']:>2} -> {result.exceptions_975:>2};  {'ok' if result.passes else 'FAIL'}"
    )
    return result, counts, days


def section_4_desks() -> None:
    print("4. Hypothetical desks: 250 days of calibration, then 250 days of backtesting on a rolling one-year historical VaR")
    calm = [1000.0] * 500
    shift = [1000.0] * 400 + [2600.0] * 100  # volatility rises 2.6 times for the last 100 days
    hpl_a, apl_a = desk_series(11, calm, 150.0)
    hpl_b, apl_b = desk_series(11, calm, 900.0)
    hpl_c, apl_c = desk_series(23, shift, 150.0)
    res_a, cnt_a, _ = run_desk("A stable, little intraday", hpl_a, apl_a)
    res_b, cnt_b, _ = run_desk("B same HPL, active intraday", hpl_b, apl_b)
    res_c, cnt_c, days_c = run_desk("C volatility regime shift", hpl_c, apl_c)
    assert (res_a.exceptions_99, res_a.exceptions_975, res_a.passes) == (3, 6, True)
    assert (cnt_a["hpl99"], cnt_a["apl99"], cnt_a["hpl975"], cnt_a["apl975"]) == (3, 2, 6, 6)
    assert (cnt_b["hpl99"], cnt_b["apl99"], cnt_b["hpl975"], cnt_b["apl975"]) == (3, 13, 6, 15)
    assert (res_b.exceptions_99, res_b.exceptions_975, res_b.passes) == (13, 15, False)
    assert cnt_b["hpl99"] == cnt_a["hpl99"]  # the HPL series is the same; only the APL differs
    assert (res_c.exceptions_99, res_c.exceptions_975, res_c.passes) == (11, 18, True)
    assert (cnt_c["hpl99"], cnt_c["apl99"], cnt_c["hpl975"], cnt_c["apl975"]) == (9, 11, 16, 18)
    in_shift = sum(1 for d in days_c if d >= 150)
    print(f"   desk C: {in_shift} of its {cnt_c['hpl99']} HPL exceptions at 99% fall in the 100 days after the shift")
    assert (in_shift, cnt_c["hpl99"]) == (7, 9)
    first_twenty = sum(1 for d in days_c if 150 <= d < 170)
    print(f"   {first_twenty} of them in the first 20 days: exceptions cluster while the one-year window catches up")
    assert first_twenty == 4

    # Desk B: variance of the APL against the HPL the VaR was calibrated on.
    ratio = math.sqrt(1000.0**2 + 900.0**2) / 1000.0
    rate = 1.0 - N01.cdf(N01.inv_cdf(0.99) / ratio)
    print(f"   desk B: APL volatility is {ratio:.3f} x HPL volatility, an expected APL exception rate of {100 * rate:.2f}% at 99%")
    assert f"{ratio:.3f}" == "1.345" and f"{100 * rate:.2f}" == "4.19"

    # Missing data counts as an exception (MAR32.18(2)).
    var99 = bt.rolling_historical_var(hpl_a, 0.99)
    var975 = bt.rolling_historical_var(hpl_a, 0.975)
    broken = np.array(apl_a, dtype=float)
    broken[[300, 301, 420]] = np.nan
    res_missing = bt.desk_backtest(broken, hpl_a, var99, var975)
    print(f"   desk A with three days of missing APL: {res_missing.exceptions_99} exceptions at 99% instead of {res_a.exceptions_99}")
    assert res_missing.exceptions_99 == cnt_a["apl99"] + 3 == 5  # the APL count rises from 2 to 5 and overtakes the HPL count of 3

    # The quantile estimator: the third worst of 250 is exceeded with probability 3/251, not 1%.
    p_out99, p_out975 = Fraction(3, 251), Fraction(7, 251)
    print(f"   third-worst-of-250 VaR: out-of-sample exceedance {100 * float(p_out99):.3f}%, expected {250 * float(p_out99):.2f} a year")
    print(f"   seventh-worst-of-250 VaR: {100 * float(p_out975):.3f}%, expected {250 * float(p_out975):.2f} a year against 6.25")
    assert (f"{100 * float(p_out99):.3f}", f"{250 * float(p_out99):.2f}") == ("1.195", "2.99")
    assert (f"{100 * float(p_out975):.3f}", f"{250 * float(p_out975):.2f}") == ("2.789", "6.97")
    # Independent route: seeded simulation of 251 exchangeable draws.
    rng = np.random.default_rng(2020)
    draws = rng.standard_normal((40_000, 251))
    history, tomorrow = draws[:, :250], draws[:, 250]
    third_worst = np.sort(history, axis=1)[:, 2]
    seventh_worst = np.sort(history, axis=1)[:, 6]
    for hits, p in ((tomorrow < third_worst, float(p_out99)), (tomorrow < seventh_worst, float(p_out975))):
        assert abs(float(hits.mean()) - p) < 4 * math.sqrt(p * (1 - p) / 40_000)


# ---------------------------------------------------------------------------
# 5. Disregarding an exception caused by a non-modellable risk factor
# ---------------------------------------------------------------------------


def section_5_nmrf() -> None:
    print("5. NMRF-driven exceptions (MAR32.6 and FAQ1)")
    loss, var = 1.5, 1.0
    assert not bt.nmrf_exception_can_be_disregarded(loss, 0.8)
    assert bt.nmrf_exception_can_be_disregarded(loss, 1.6)
    assert not bt.nmrf_exception_can_be_disregarded(loss, 1.5)  # must exceed, not equal
    excess = loss - var
    print(f"   FAQ example: loss 1.5, VaR 1.0, desk-level NMRF capital 0.8: not disregarded (0.8 < 1.5), although 0.8 > excess {excess}")
    assert excess == 0.5 and excess < 0.8
    # The note's second case: loss 3.0, VaR 2.0; capital of 3.4 qualifies, 2.5 exceeds only the excess of 1.0.
    assert bt.nmrf_exception_can_be_disregarded(3.0, 3.4) and not bt.nmrf_exception_can_be_disregarded(3.0, 2.5)
    assert 3.0 - 2.0 == 1.0 and 3.0 > 2.5 > 3.0 - 2.0
    # A desk on 13 exceptions with one qualifying NMRF day drops to 12 and stays in the model.
    var_series = np.full(250, 2.0)
    pnl = np.zeros(250)
    exception_idx = [5, 30, 31, 60, 88, 101, 140, 141, 170, 199, 210, 230, 249]
    pnl[exception_idx] = -3.0
    before = bt.count_exceptions(pnl, var_series)
    after = bt.count_exceptions(pnl, var_series, disregard=[140])
    print(f"   a desk with {before} exceptions at 99% and one agreed NMRF day: {after}, so it stays in the model")
    assert (before, after) == (13, 12)
    assert not bt.DeskBacktest(before, 0, 250).passes and bt.DeskBacktest(after, 0, 250).passes


# ---------------------------------------------------------------------------
# 6. A two-sided test alongside the traffic light
# ---------------------------------------------------------------------------


def section_5b_expected_cost() -> None:
    weak = bt.expected_multiplier(true_coverage=N01.cdf(N01.inv_cdf(0.99) / 1.2))
    accurate = bt.expected_multiplier()
    print(
        f"   averaged IMCC term of 100: expected {100 * accurate:.2f} if accurate, {100 * weak / 1.5 - 100:.1f}% above the floor at f = 1.2"
    )
    assert (f"{100 * accurate:.2f}", f"{100 * weak / 1.5 - 100:.1f}") == ("152.53", "17.7")
    assert close(weak, sum(bt.binomial_pmf(k, 250, 1 - N01.cdf(N01.inv_cdf(0.99) / 1.2)) * table_value(k) for k in range(251)), 1e-12)


def section_6_kupiec() -> None:
    print("6. Kupiec proportion-of-failures test on 250 days at 99% (not Basel text; MAR32.13 permits other tests)")
    critical = erf_quantile(0.975) ** 2  # the 95% point of chi-squared(1) is the square of the 97.5% normal quantile
    print(f"   5% critical value of chi-squared(1): {critical:.3f}")
    assert f"{critical:.3f}" == "3.841"
    quoted = {
        0: ("5.03", "0.025"),
        1: ("1.18", "0.278"),
        4: ("0.77", "0.380"),
        5: ("1.96", "0.162"),
        6: ("3.56", "0.059"),
        7: ("5.50", "0.019"),
        10: ("12.96", "0.000"),
    }
    accepted = []
    for x in range(0, 13):
        lr, p_value = bt.kupiec_pof(x, 250, 0.99)
        # Independent route: the likelihood ratio from binomial probabilities, the p-value from erf.
        if x > 0:
            q = x / 250
            ratio = (0.99 ** (250 - x) * 0.01**x) / ((1 - q) ** (250 - x) * q**x)
            assert close(lr, -2.0 * math.log(ratio), 1e-9)
        assert close(p_value, 2.0 * (1.0 - 0.5 * (1.0 + math.erf(math.sqrt(lr) / math.sqrt(2.0)))), 1e-12)
        if lr < critical:
            accepted.append(x)
        if x in quoted:
            print(f"     {x:>2} exceptions: LR {lr:.2f}, p-value {p_value:.3f}")
            assert (f"{lr:.2f}", f"{p_value:.3f}") == quoted[x]
    print(f"   not rejected at 5%: {accepted[0]} to {accepted[-1]} exceptions; zero exceptions is rejected, unlike the traffic light")
    assert accepted == [1, 2, 3, 4, 5, 6]


def main() -> None:
    section_1_binomial()
    section_2_multiplier()
    section_3_desk_thresholds()
    section_4_desks()
    section_5_nmrf()
    section_5b_expected_cost()
    section_6_kupiec()
    print("All note 20 numbers verified.")


if __name__ == "__main__":
    main()
