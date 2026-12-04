"""Independent-oracle tests for frtb_engine.ima.backtest (MAR32.4 to MAR32.19, MAR99.9 to MAR99.21).

Oracles: exact binomial probabilities with `fractions.Fraction`, compared with the percentages
printed in MAR99 Table 1 and Table 2, and plain-loop exception counts.
"""

from __future__ import annotations

import math
import sys
import unittest
from fractions import Fraction
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from frtb_engine.ima import backtest  # noqa: E402
from frtb_engine.ima.types import Zone  # noqa: E402

# MAR99.17 Table 2: cumulative probability (percent) of k or fewer exceptions in 250 days at 99% coverage.
TABLE_2_CUMULATIVE = [8.11, 28.58, 54.32, 75.81, 89.22, 95.88, 98.63, 99.60, 99.89, 99.97, 99.99]
# MAR99.11 Table 1, "exact" column for coverage 99% (percent), k = 0..9.
TABLE_1_EXACT_99 = [8.1, 20.5, 25.7, 21.5, 13.4, 6.7, 2.7, 1.0, 0.3, 0.1]
# MAR99.11 Table 1, type 2 error (percent) at coverage 97% for cut-offs k = 5, 7 (quoted in MAR99.11 and MAR99.14).
TABLE_1_TYPE2_97 = {5: 12.8, 7: 37.5}
# MAR32.9 Table 1, transcribed a second time.
TABLE_MULTIPLIERS = [1.50, 1.50, 1.50, 1.50, 1.50, 1.70, 1.76, 1.83, 1.88, 1.92]


def exact_pmf(k: int, n: int, p: Fraction) -> Fraction:
    return math.comb(n, k) * p**k * (1 - p) ** (n - k)


def exact_cdf(k: int, n: int, p: Fraction) -> Fraction:
    return sum((exact_pmf(i, n, p) for i in range(k + 1)), Fraction(0))


class BinomialZoneTests(unittest.TestCase):
    def test_library_binomial_matches_exact_fractions(self) -> None:
        p = Fraction(1, 100)
        for k in range(0, 16):
            self.assertAlmostEqual(backtest.binomial_pmf(k, 250, 0.01), float(exact_pmf(k, 250, p)), places=14)
            self.assertAlmostEqual(backtest.binomial_cdf(k, 250, 0.01), float(exact_cdf(k, 250, p)), places=13)

    def test_published_cumulative_probabilities(self) -> None:
        p = Fraction(1, 100)
        for k, printed in enumerate(TABLE_2_CUMULATIVE):
            self.assertAlmostEqual(100.0 * float(exact_cdf(k, 250, p)), printed, delta=0.0051, msg=f"k={k}")
        for k, printed in enumerate(TABLE_1_EXACT_99):
            self.assertAlmostEqual(100.0 * float(exact_pmf(k, 250, p)), printed, delta=0.051, msg=f"k={k}")

    def test_published_type_2_errors(self) -> None:
        # Accepting a model with 97% coverage when the cut-off is k or more exceptions: P(X <= k - 1), p = 3%.
        p = Fraction(3, 100)
        for cutoff, printed in TABLE_1_TYPE2_97.items():
            self.assertAlmostEqual(100.0 * float(exact_cdf(cutoff - 1, 250, p)), printed, delta=0.051)
        # Type 1 error at a cut-off of five or more for an accurate model: 10.8% (MAR99.11 notes).
        self.assertAlmostEqual(100.0 * float(1 - exact_cdf(4, 250, Fraction(1, 100))), 10.8, delta=0.051)

    def test_zone_boundaries_from_exact_probabilities(self) -> None:
        # MAR99.17: amber begins where the cumulative probability reaches 95%, red where it reaches 99.99%.
        for n in (125, 250, 500, 1000):
            p = Fraction(1, 100)
            amber = next(k for k in range(n + 1) if exact_cdf(k, n, p) >= Fraction(95, 100))
            red = next(k for k in range(n + 1) if exact_cdf(k, n, p) >= Fraction(9999, 10000))
            self.assertEqual(backtest.zone_boundaries(n), (amber, red), n)
        self.assertEqual(backtest.zone_boundaries(250), (5, 10))
        # The boundaries are tight: one exception fewer misses each threshold.
        self.assertLess(exact_cdf(4, 250, Fraction(1, 100)), Fraction(95, 100))
        self.assertLess(exact_cdf(9, 250, Fraction(1, 100)), Fraction(9999, 10000))

    def test_zone_table(self) -> None:
        for k, multiplier in enumerate(TABLE_MULTIPLIERS):
            result = backtest.bankwide_zone(k)
            self.assertEqual(result.multiplier, multiplier)
            self.assertIs(result.zone, Zone.GREEN if k <= 4 else Zone.AMBER)
        for k in (10, 11, 50):
            self.assertEqual(backtest.bankwide_zone(k), backtest.BankwideBacktest(k, Zone.RED, 2.00))
        multipliers = [backtest.bankwide_zone(k).multiplier for k in range(0, 12)]
        self.assertEqual(multipliers, sorted(multipliers))  # non-decreasing in the exception count
        with self.assertRaises(ValueError):
            backtest.bankwide_zone(-1)

    def test_multiplication_factor(self) -> None:
        self.assertEqual(backtest.multiplication_factor(0), 1.5)
        self.assertAlmostEqual(backtest.multiplication_factor(7, qualitative_add_on=0.25), 2.08, places=12)
        # The backtesting plus of MAR33.42(2) ranges from 0 to 0.5.
        pluses = [backtest.multiplication_factor(k) - backtest.MC_BASE for k in range(0, 15)]
        self.assertEqual(min(pluses), 0.0)
        self.assertEqual(max(pluses), 0.5)


class ExceptionCountTests(unittest.TestCase):
    def test_counts_against_a_plain_loop(self) -> None:
        rng = np.random.default_rng(61)
        pnl = rng.standard_normal(250)
        var = np.full(250, 1.8)
        loop = sum(1 for p, v in zip(pnl, var, strict=True) if -float(p) > float(v))
        self.assertEqual(backtest.count_exceptions(pnl, var), loop)
        self.assertGreater(loop, 0)

    def test_loss_equal_to_var_is_not_an_exception(self) -> None:
        self.assertEqual(backtest.count_exceptions([-2.0, -2.0001, 3.0], [2.0, 2.0, 2.0]), 1)

    def test_missing_data_counts_as_an_exception(self) -> None:
        # MAR32.5(2): a day whose P&L or VaR is not available counts as an outlier.
        self.assertEqual(backtest.count_exceptions([1.0, float("nan"), 1.0], [2.0, 2.0, float("nan")]), 2)

    def test_overall_count_is_the_greater_of_apl_and_hpl(self) -> None:
        var = [1.0] * 6
        apl = [-2.0, 0.0, 0.0, -2.0, 0.0, 0.0]  # 2 exceptions
        hpl = [0.0, -2.0, -2.0, 0.0, -2.0, 0.0]  # 3 exceptions on different days
        self.assertEqual(backtest.backtest_exceptions(apl, hpl, var), 3)  # not 5: the counts are not pooled

    def test_desk_thresholds(self) -> None:
        # MAR32.19: more than 12 at 99% or more than 30 at 97.5% fails.
        self.assertTrue(backtest.DeskBacktest(12, 30, 250).passes)
        self.assertFalse(backtest.DeskBacktest(13, 30, 250).passes)
        self.assertFalse(backtest.DeskBacktest(12, 31, 250).passes)

    def test_desk_backtest_uses_the_last_250_days(self) -> None:
        n = 300
        var99, var975 = np.full(n, 2.0), np.full(n, 1.5)
        hpl = np.zeros(n)
        apl = np.zeros(n)
        hpl[:40] = -5.0  # old breaches, outside the window
        hpl[60:73] = -1.8  # 13 days beyond the 97.5% VaR only
        apl[100:105] = -3.0  # 5 days beyond both
        result = backtest.desk_backtest(apl, hpl, var99, var975)
        self.assertEqual((result.exceptions_99, result.exceptions_975), (5, 13))
        self.assertTrue(result.passes)
        with self.assertRaises(ValueError):
            backtest.desk_backtest(apl[:100], hpl[:100], var99[:100], var975[:100])

    def test_nmrf_exception_faq_example(self) -> None:
        # MAR32.6 FAQ1: loss 1.5, VaR 1.0; an NMRF charge of 0.8 covers the excess but not the loss.
        self.assertFalse(backtest.nmrf_exception_can_be_disregarded(loss=1.5, nmrf_capital=0.8))
        self.assertTrue(backtest.nmrf_exception_can_be_disregarded(loss=1.5, nmrf_capital=1.6))

    def test_rolling_var_against_brute_force(self) -> None:
        rng = np.random.default_rng(62)
        pnl = rng.standard_normal(320)
        out = backtest.rolling_historical_var(pnl, 0.99)
        self.assertTrue(np.isnan(out[:250]).all())
        for t in (250, 280, 319):
            third_worst = sorted(-float(x) for x in pnl[t - 250 : t])[-3]
            self.assertEqual(out[t], third_worst)

    def test_accurate_model_exception_rate(self) -> None:
        # A correct 99% VaR on i.i.d. normal P&L breaches 1% of the time: about 2.5 per 250 days.
        rng = np.random.default_rng(63)
        n = 400_000
        pnl = rng.standard_normal(n)
        var = np.full(n, 2.3263478740408408)
        rate = backtest.count_exceptions(pnl, var) / n
        self.assertLess(abs(rate - 0.01), 4.0 * math.sqrt(0.01 * 0.99 / n))


if __name__ == "__main__":
    unittest.main()
