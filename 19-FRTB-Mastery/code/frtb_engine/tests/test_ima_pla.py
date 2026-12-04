"""Independent-oracle tests for frtb_engine.ima.pla (MAR32.34 to MAR32.44).

Oracles: Spearman's rank-difference formula and a plain-Python Pearson correlation on hand-built
ranks; a brute-force Kolmogorov-Smirnov distance that counts observations at every pooled value.
No scipy.
"""

from __future__ import annotations

import math
import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from frtb_engine.ima import pla  # noqa: E402
from frtb_engine.ima.types import Zone  # noqa: E402


def plain_average_ranks(values: list[float]) -> list[float]:
    """Rank of v = (number strictly below) + (number equal + 1) / 2."""
    return [sum(1 for w in values if w < v) + (sum(1 for w in values if w == v) + 1) / 2 for v in values]


def plain_pearson(x: list[float], y: list[float]) -> float:
    mx, my = sum(x) / len(x), sum(y) / len(y)
    sxy = sum((a - mx) * (b - my) for a, b in zip(x, y, strict=True))
    sxx = sum((a - mx) ** 2 for a in x)
    syy = sum((b - my) ** 2 for b in y)
    return sxy / math.sqrt(sxx * syy)


def brute_ks(a: list[float], b: list[float]) -> float:
    best = 0.0
    for x in a + b:
        fa = sum(1 for v in a if v <= x) / len(a)
        fb = sum(1 for v in b if v <= x) / len(b)
        best = max(best, abs(fa - fb))
    return best


class SpearmanTests(unittest.TestCase):
    def test_small_example_by_hand(self) -> None:
        hpl = [10.0, -5.0, 3.0, 8.0, -1.0]  # ranks 5, 1, 3, 4, 2
        rtpl = [9.0, -4.0, 5.0, 4.0, -6.0]  # ranks 5, 2, 4, 3, 1
        self.assertEqual(list(pla.ranks(hpl)), [5.0, 1.0, 3.0, 4.0, 2.0])
        self.assertEqual(list(pla.ranks(rtpl)), [5.0, 2.0, 4.0, 3.0, 1.0])
        # d = (0, -1, -1, 1, 1), sum d^2 = 4, so r = 1 - 6 x 4 / (5 x 24) = 0.8.
        self.assertAlmostEqual(pla.spearman_correlation(hpl, rtpl), 0.8, places=12)

    def test_rank_difference_formula_without_ties(self) -> None:
        rng = np.random.default_rng(51)
        hpl = rng.standard_normal(250)
        rtpl = hpl + 0.5 * rng.standard_normal(250)
        rh = plain_average_ranks([float(v) for v in hpl])
        rr = plain_average_ranks([float(v) for v in rtpl])
        d2 = sum((a - b) ** 2 for a, b in zip(rh, rr, strict=True))
        oracle = 1.0 - 6.0 * d2 / (250 * (250**2 - 1))
        self.assertAlmostEqual(pla.spearman_correlation(hpl, rtpl), oracle, places=12)

    def test_ties_use_average_ranks(self) -> None:
        hpl = [1.0, 2.0, 2.0, 3.0, 5.0, 5.0, 5.0, 0.0]
        rtpl = [0.5, 2.0, 1.0, 1.0, 4.0, 6.0, 4.0, 0.0]
        self.assertEqual(list(pla.ranks(hpl)), plain_average_ranks(hpl))
        self.assertEqual(list(pla.ranks([2.0, 2.0, 2.0])), [2.0, 2.0, 2.0])
        oracle = plain_pearson(plain_average_ranks(hpl), plain_average_ranks(rtpl))
        self.assertAlmostEqual(pla.spearman_correlation(hpl, rtpl), oracle, places=12)

    def test_monotone_transform_and_reversal(self) -> None:
        rng = np.random.default_rng(52)
        x = rng.standard_normal(100)
        self.assertAlmostEqual(pla.spearman_correlation(x, np.exp(x)), 1.0, places=12)
        self.assertAlmostEqual(pla.spearman_correlation(x, -(x**3)), -1.0, places=12)
        with self.assertRaises(ValueError):
            pla.spearman_correlation([1.0, 1.0, 1.0], [1.0, 2.0, 3.0])


class KsTests(unittest.TestCase):
    def test_small_example_by_hand(self) -> None:
        # ECDFs step by 1/4; the largest gap is 1/4 (for example at x = 1: 0.25 against 0).
        self.assertAlmostEqual(pla.ks_statistic([1.0, 2.0, 3.0, 4.0], [1.5, 2.5, 3.5, 10.0]), 0.25, places=12)
        # Disjoint supports give the maximum distance of 1.
        self.assertAlmostEqual(pla.ks_statistic([1.0, 2.0], [3.0, 4.0]), 1.0, places=12)
        self.assertAlmostEqual(pla.ks_statistic([1.0, 2.0, 3.0], [3.0, 1.0, 2.0]), 0.0, places=12)

    def test_against_brute_force(self) -> None:
        rng = np.random.default_rng(53)
        for scale in (1.0, 1.3, 2.0):
            a = [float(v) for v in rng.standard_normal(250)]
            b = [float(v) for v in scale * rng.standard_normal(250)]
            b[:20] = a[:20]  # some shared values, to exercise ties across the samples
            self.assertAlmostEqual(pla.ks_statistic(a, b), brute_ks(a, b), places=12)

    def test_ecdf_step_is_one_over_250(self) -> None:
        self.assertEqual(pla.PLA_ECDF_STEP * pla.PLA_WINDOW, 1.0)
        rng = np.random.default_rng(54)
        a, b = rng.standard_normal(250), rng.standard_normal(250)
        steps = pla.ks_statistic(a, b) / pla.PLA_ECDF_STEP
        self.assertAlmostEqual(steps, round(steps), places=9)  # the metric is a whole number of 0.004 steps

    def test_printed_p_values(self) -> None:
        # MAR32.42 prints p-values 0.264 and 0.055 next to the thresholds.
        # Oracle: the first two terms of the Kolmogorov series by hand, with lambda = D x sqrt(125).
        for d, printed in ((0.09, 0.264), (0.12, 0.055)):
            lam2 = d * d * 125.0
            two_terms = 2.0 * (math.exp(-2.0 * lam2) - math.exp(-8.0 * lam2))
            self.assertAlmostEqual(pla.ks_asymptotic_p_value(d), two_terms, places=6)
            self.assertLess(abs(pla.ks_asymptotic_p_value(d) - printed), 0.001)


class ZoneTests(unittest.TestCase):
    def test_zones_and_strict_boundaries(self) -> None:
        self.assertIs(pla.pla_zone(0.95, 0.05), Zone.GREEN)
        self.assertIs(pla.pla_zone(0.80, 0.05), Zone.AMBER)  # "above 0.80" is strict
        self.assertIs(pla.pla_zone(0.95, 0.09), Zone.AMBER)  # "below 0.09" is strict
        self.assertIs(pla.pla_zone(0.70, 0.12), Zone.AMBER)  # red needs less than 0.7 or above 0.12
        self.assertIs(pla.pla_zone(0.6999, 0.05), Zone.RED)
        self.assertIs(pla.pla_zone(0.95, 0.1201), Zone.RED)
        self.assertIs(pla.pla_zone(0.75, 0.10), Zone.AMBER)
        self.assertIs(pla.pla_zone(0.85, 0.10), Zone.AMBER)  # one metric green, the other amber

    def test_pla_test_end_to_end(self) -> None:
        rng = np.random.default_rng(55)
        hpl = rng.standard_normal(300)
        perfect = pla.pla_test(hpl, hpl.copy())
        self.assertEqual((perfect.spearman, perfect.ks, perfect.zone), (1.0, 0.0, Zone.GREEN))
        unrelated = pla.pla_test(hpl, rng.standard_normal(300))
        self.assertIs(unrelated.zone, Zone.RED)
        # A risk model that captures the direction but only half the size: ranks agree, distributions do not.
        half = pla.pla_test(hpl, 0.5 * hpl)
        self.assertAlmostEqual(half.spearman, 1.0, places=12)
        self.assertGreater(half.ks, pla.PLA_RED_KS)
        self.assertIs(half.zone, Zone.RED)
        # Only the most recent 250 days are used.
        tail_only = pla.pla_test(np.concatenate([rng.standard_normal(50), hpl[-250:]]), np.concatenate([np.zeros(50), hpl[-250:]]))
        self.assertIs(tail_only.zone, Zone.GREEN)
        with self.assertRaises(ValueError):
            pla.pla_test(hpl[:100], hpl[:100])


if __name__ == "__main__":
    unittest.main()
