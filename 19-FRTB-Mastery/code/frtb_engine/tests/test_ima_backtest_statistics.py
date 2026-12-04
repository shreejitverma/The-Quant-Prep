"""Independent-oracle tests for the statistical helpers of frtb_engine.ima.backtest.

Oracles: exact Fraction binomials, the probabilities printed in MAR99.11 Table 1, a bisection on
the normal CDF written with math.erf, and a chi-squared(1) tail obtained by simulating squared normals.
"""

from __future__ import annotations

import math
import sys
import unittest
from fractions import Fraction
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from frtb_engine.ima import backtest as bt  # noqa: E402


def exact_pmf(k: int, n: int, p: Fraction) -> Fraction:
    return math.comb(n, k) * p**k * (1 - p) ** (n - k)


def erf_quantile(alpha: float) -> float:
    """Standard normal quantile by bisection on 0.5 (1 + erf(x / sqrt 2))."""
    lo, hi = -10.0, 10.0
    for _ in range(200):
        mid = 0.5 * (lo + hi)
        if 0.5 * (1.0 + math.erf(mid / math.sqrt(2.0))) < alpha:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


class ExceptionDayTests(unittest.TestCase):
    def test_days_listed_and_disregarded(self) -> None:
        pnl = np.array([1.0, -3.0, -1.0, np.nan, -2.5, 0.5])
        var = np.array([2.0, 2.0, 2.0, 2.0, 2.0, np.nan])
        self.assertEqual(list(bt.exception_days(pnl, var)), [1, 3, 4, 5])
        self.assertEqual(bt.count_exceptions(pnl, var), 4)
        self.assertEqual(bt.count_exceptions(pnl, var, disregard=[4]), 3)
        self.assertEqual(bt.count_exceptions(pnl, var, disregard={0, 2}), 4)  # not exception days: nothing to remove

    def test_disregard_accepts_arrays_and_rejects_bad_indices(self) -> None:
        pnl, var = [-5.0, 0.0, -5.0], [1.0, 1.0, 1.0]
        self.assertEqual(bt.count_exceptions(pnl, var, disregard=np.array([0])), 1)
        self.assertEqual(bt.count_exceptions(pnl, var, disregard=np.array([0, 2])), 0)
        with self.assertRaises(ValueError):
            bt.count_exceptions(pnl, var, disregard=[3])

    def test_overall_count_with_disregard(self) -> None:
        var = np.full(6, 2.0)
        apl = np.array([-3.0, 0.0, -3.0, 0.0, 0.0, 0.0])
        hpl = np.array([-3.0, -3.0, -3.0, -3.0, 0.0, 0.0])
        self.assertEqual(bt.backtest_exceptions(apl, hpl, var), 4)
        # Day 3 set aside under MAR32.6: HPL falls to 3 and still exceeds the APL count of 2.
        self.assertEqual(bt.backtest_exceptions(apl, hpl, var, disregard=[3]), 3)
        self.assertEqual(bt.backtest_exceptions(apl, hpl, var, disregard=[0, 1, 2, 3]), 0)


class ErrorProbabilityTests(unittest.TestCase):
    def test_type_1_matches_the_published_column(self) -> None:
        published = {1: "91.9", 2: "71.4", 3: "45.7", 4: "24.2", 5: "10.8", 6: "4.1", 7: "1.4", 8: "0.4", 9: "0.1", 10: "0.0"}
        for cutoff, printed in published.items():
            self.assertEqual(f"{100 * bt.type_1_error(cutoff):.1f}", printed)

    def test_type_1_and_type_2_against_exact_fractions(self) -> None:
        for cutoff in (1, 5, 10, 13):
            exact = sum(exact_pmf(k, 250, Fraction(1, 100)) for k in range(cutoff, 251))
            self.assertAlmostEqual(bt.type_1_error(cutoff), float(exact), delta=1e-15)
        for coverage, p in ((0.98, Fraction(2, 100)), (0.95, Fraction(5, 100))):
            exact = sum(exact_pmf(k, 250, p) for k in range(0, 7))
            self.assertAlmostEqual(bt.type_2_error(7, coverage), float(exact), places=13)

    def test_type_2_published_values(self) -> None:
        # MAR99.11 Table 1: cut-off of 5 with 97% coverage 12.8%; cut-off of 7 with 97% coverage 37.5%.
        self.assertEqual(f"{100 * bt.type_2_error(5, 0.97):.1f}", "12.8")
        self.assertEqual(f"{100 * bt.type_2_error(7, 0.97):.1f}", "37.5")
        self.assertEqual(f"{100 * bt.type_2_error(10, 0.98):.1f}", "97.0")

    def test_large_samples_do_not_overflow(self) -> None:
        # C(2000, 1000) is beyond the float range; P(X >= 1) = 1 - 0.99^2000 by hand.
        self.assertAlmostEqual(bt.binomial_sf(1, 2000, 0.01), 1.0 - 0.99**2000, places=10)
        self.assertAlmostEqual(bt.binomial_cdf(2000, 2000, 0.3), 1.0, places=9)
        cumulative, exact = Fraction(0), []
        for k in range(60):
            cumulative += exact_pmf(k, 2000, Fraction(1, 100))
            if not exact and cumulative >= Fraction(95, 100):
                exact.append(k)
            if cumulative >= Fraction(9999, 10000):
                exact.append(k)
                break
        self.assertEqual(bt.zone_boundaries(2000), tuple(exact))
        self.assertEqual(tuple(exact), (28, 38))

    def test_sf_complements_cdf(self) -> None:
        for k in range(0, 20):
            self.assertAlmostEqual(bt.binomial_sf(k, 250, 0.025) + bt.binomial_cdf(k - 1, 250, 0.025), 1.0, places=12)
        self.assertEqual(bt.binomial_sf(-3, 10, 0.3), bt.binomial_sf(0, 10, 0.3))


class MultiplierTests(unittest.TestCase):
    def test_coverage_scaling_against_erf_quantiles(self) -> None:
        z99 = erf_quantile(0.99)
        for k in range(5, 10):
            oracle = 1.5 * z99 / erf_quantile(1.0 - k / 250)
            self.assertAlmostEqual(bt.coverage_scaling_multiplier(k), oracle, places=9)

    def test_coverage_scaling_against_the_table(self) -> None:
        # Five to eight exceptions reproduce MAR32.9 Table 1 to two decimals; nine does not.
        for k in (5, 6, 7, 8):
            self.assertLess(abs(bt.coverage_scaling_multiplier(k) - bt.BANKWIDE_MULTIPLIER[k]), 0.005)
        self.assertEqual(f"{bt.coverage_scaling_multiplier(9):.2f}", "1.94")
        self.assertEqual(bt.BANKWIDE_MULTIPLIER[9], 1.92)
        # MAR99.21: "the ratio of the 99th percentile to the 98th percentile is approximately 1.14".
        self.assertEqual(f"{bt.coverage_scaling_multiplier(5, base=1.0):.2f}", "1.13")
        with self.assertRaises(ValueError):
            bt.coverage_scaling_multiplier(0)

    def test_expected_multiplier_against_exact_fractions(self) -> None:
        table = {k: Fraction(str(v)) for k, v in bt.BANKWIDE_MULTIPLIER.items()}
        p = Fraction(1, 100)
        exact = sum(exact_pmf(k, 250, p) * table.get(k, Fraction(2)) for k in range(251))
        self.assertAlmostEqual(bt.expected_multiplier(), float(exact), places=12)
        self.assertGreater(bt.expected_multiplier(true_coverage=0.98), bt.expected_multiplier())
        with self.assertRaises(ValueError):
            bt.expected_multiplier(n_observations=500)


class KupiecTests(unittest.TestCase):
    def test_likelihood_ratio_by_hand(self) -> None:
        x, n, p = 9, 250, 0.01
        by_hand = -2 * ((n - x) * math.log((1 - p) / (1 - x / n)) + x * math.log(p / (x / n)))
        lr, p_value = bt.kupiec_pof(x, n, 0.99)
        self.assertAlmostEqual(lr, by_hand, places=10)
        self.assertGreater(lr, 0.0)
        self.assertLess(p_value, 0.01)

    def test_zero_at_the_expected_rate_and_two_sided(self) -> None:
        lr, p_value = bt.kupiec_pof(10, 1000, 0.99)
        self.assertAlmostEqual(lr, 0.0, places=12)
        self.assertAlmostEqual(p_value, 1.0, places=6)
        lr_none, _ = bt.kupiec_pof(0, 250, 0.99)
        self.assertAlmostEqual(lr_none, -2 * 250 * math.log(0.99), places=10)  # too few exceptions also count against the model

    def test_p_value_is_the_chi_squared_one_tail(self) -> None:
        rng = np.random.default_rng(14)
        draws = rng.standard_normal(400_000) ** 2
        for x in (5, 7):
            lr, p_value = bt.kupiec_pof(x, 250, 0.99)
            simulated = float(np.mean(draws >= lr))
            self.assertLess(abs(simulated - p_value), 4 * math.sqrt(p_value * (1 - p_value) / draws.size))


if __name__ == "__main__":
    unittest.main()
