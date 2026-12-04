"""Independent-oracle tests for the exact-count side of frtb_engine.ima.pla.

Oracles: Fraction arithmetic on cumulative counts, brute-force enumeration of every interleaving of
two small samples, numerical integration of the bivariate normal for Spearman's rho, and a grid
search for the population KS distance.
No scipy.
"""

from __future__ import annotations

import itertools
import math
import sys
import unittest
from fractions import Fraction
from pathlib import Path
from statistics import NormalDist

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from frtb_engine.ima import pla  # noqa: E402
from frtb_engine.ima.types import Zone  # noqa: E402

N01 = NormalDist()


def fraction_ks(a: list[float], b: list[float]) -> Fraction:
    """KS distance in exact arithmetic."""
    best = Fraction(0)
    for x in a + b:
        fa = Fraction(sum(1 for v in a if v <= x), len(a))
        fb = Fraction(sum(1 for v in b if v <= x), len(b))
        best = max(best, abs(fa - fb))
    return best


class KsBoundaryRegressionTests(unittest.TestCase):
    """A KS metric of exactly 0.12 is amber (MAR32.42: red needs a value above 0.12).

    Before the fix the metric was the difference of two rounded ECDF values, and for 37 of the 221
    count pairs that are 30 steps apart that difference is 0.12000000000000001, which classified
    the desk as red.
    """

    def test_thirty_steps_is_amber_not_red(self) -> None:
        hpl = np.arange(250.0)
        rtpl = hpl + 29.5  # every RTPL value sits between two HPL values, 30 places up
        self.assertEqual(fraction_ks(list(hpl), list(rtpl)), Fraction(30, 250))
        result = pla.pla_test(hpl, rtpl)
        self.assertEqual(result.spearman, 1.0)
        self.assertEqual(result.ks, 0.12)
        self.assertIs(result.zone, Zone.AMBER)

    def test_float_subtraction_would_have_failed(self) -> None:
        # The defect being guarded against: 33/250 - 3/250 is not the float 0.12.
        self.assertGreater(33 / 250 - 3 / 250, 0.12)
        self.assertEqual(30 / 250, 0.12)

    def test_every_shift_matches_exact_fractions(self) -> None:
        hpl = np.arange(250.0)
        low, high = pla.ks_zone_counts()
        for shift in range(0, 60):
            rtpl = hpl + shift - 0.5 if shift else hpl.copy()
            exact = fraction_ks(list(hpl), list(rtpl))
            self.assertEqual(Fraction(pla.ks_count_difference(hpl, rtpl), 250), exact)
            self.assertEqual(pla.ks_statistic(hpl, rtpl), float(exact))
            zone = pla.pla_zone(1.0, pla.ks_statistic(hpl, rtpl))
            expected = Zone.GREEN if exact < Fraction(9, 100) else Zone.RED if exact > Fraction(12, 100) else Zone.AMBER
            self.assertIs(zone, expected, shift)
            self.assertEqual(zone is Zone.GREEN, shift <= low)
            self.assertEqual(zone is Zone.RED, shift >= high)

    def test_unequal_sample_sizes_use_exact_counts(self) -> None:
        rng = np.random.default_rng(8)
        a = [float(v) for v in rng.standard_normal(37)]
        b = [float(v) for v in rng.standard_normal(53) + 0.4]
        self.assertEqual(pla.ks_statistic(a, b), float(fraction_ks(a, b)))
        with self.assertRaises(ValueError):
            pla.ks_count_difference(a, b)

    def test_zone_counts(self) -> None:
        self.assertEqual(pla.ks_zone_counts(250), (22, 31))
        # 0.09 x 250 = 22.5 is not a whole number of steps; 0.12 x 250 = 30 is.
        self.assertEqual(Fraction(9, 100) * 250, Fraction(45, 2))
        self.assertEqual(Fraction(12, 100) * 250, 30)
        # n = 100: 9 steps is exactly 0.09 (amber), 12 steps exactly 0.12 (amber).
        self.assertEqual(pla.ks_zone_counts(100), (8, 13))


class KsExactPValueTests(unittest.TestCase):
    def test_against_enumeration_of_all_interleavings(self) -> None:
        for n in (3, 5, 7):
            total = math.comb(2 * n, n)
            worst: dict[int, int] = {}
            for first in itertools.combinations(range(2 * n), n):
                members = set(first)
                gap = peak = 0
                for position in range(2 * n):
                    gap += 1 if position in members else -1
                    peak = max(peak, abs(gap))
                worst[peak] = worst.get(peak, 0) + 1
            for count in range(0, n + 2):
                brute = Fraction(sum(v for k, v in worst.items() if k >= count), total)
                self.assertAlmostEqual(pla.ks_exact_p_value(count, n), float(brute), places=12)

    def test_values_at_the_thresholds_and_the_printed_p_values(self) -> None:
        self.assertEqual(f"{pla.ks_exact_p_value(23):.4f}", "0.2409")
        self.assertEqual(f"{pla.ks_exact_p_value(30):.4f}", "0.0546")
        self.assertEqual(f"{pla.ks_exact_p_value(31):.4f}", "0.0427")
        # MAR32.42 prints 0.055 for 0.12, which is the exact P(D >= 30/250) to three decimals,
        # and 0.264 for 0.09, which only the asymptotic formula reproduces.
        self.assertEqual(f"{pla.ks_exact_p_value(30):.3f}", "0.055")
        self.assertEqual(f"{pla.ks_asymptotic_p_value(0.09):.3f}", "0.263")
        self.assertLess(pla.ks_exact_p_value(23), 0.264)

    def test_monotone_and_bounded(self) -> None:
        values = [pla.ks_exact_p_value(c, 40) for c in range(0, 42)]
        self.assertEqual(values[0], 1.0)
        self.assertEqual(values[1], 1.0)  # two samples without ties always differ by at least one step
        self.assertEqual(values[-1], 0.0)
        self.assertTrue(all(a >= b for a, b in zip(values, values[1:], strict=False)))
        self.assertAlmostEqual(values[40], 2 / math.comb(80, 40), delta=1e-15)  # complete separation, either way

    def test_far_tail_keeps_precision(self) -> None:
        # Complete separation of two samples of 250 has probability 2 / C(500, 250), far below 1e-16.
        self.assertEqual(pla.ks_exact_p_value(250), 2 / math.comb(500, 250))
        self.assertGreater(pla.ks_exact_p_value(120), 0.0)

    def test_simulation_agrees(self) -> None:
        rng = np.random.default_rng(2026)
        trials = 4000
        hits = 0
        for _ in range(trials):
            hits += pla.ks_count_difference(rng.standard_normal(250), rng.standard_normal(250)) >= 23
        p = pla.ks_exact_p_value(23)
        self.assertLess(abs(hits / trials - p), 4 * math.sqrt(p * (1 - p) / trials))


class NormalPopulationTests(unittest.TestCase):
    def test_spearman_from_pearson_against_quadrature(self) -> None:
        # Spearman's rho is 12 E[Phi(X) Phi(Y)] - 3; integrate over X and the independent part of Y.
        nodes, weights = np.polynomial.hermite_e.hermegauss(80)
        weights = weights / weights.sum()
        for rho in (0.3, 0.7167, 0.8135, 0.95):
            total = 0.0
            for x, wx in zip(nodes, weights, strict=True):
                for z, wz in zip(nodes, weights, strict=True):
                    y = rho * x + math.sqrt(1 - rho * rho) * z
                    total += wx * wz * N01.cdf(float(x)) * N01.cdf(float(y))
            self.assertAlmostEqual(pla.spearman_from_pearson(rho), 12 * total - 3, places=7)

    def test_inverse_and_thresholds(self) -> None:
        for s in (-0.5, 0.0, 0.7, 0.8, 1.0):
            self.assertAlmostEqual(pla.spearman_from_pearson(pla.pearson_from_spearman(s)), s, places=12)
        self.assertEqual(f"{pla.pearson_from_spearman(0.8):.4f}", "0.8135")
        self.assertEqual(f"{pla.pearson_from_spearman(0.7):.4f}", "0.7167")

    def test_ks_normal_scale_against_grid_search(self) -> None:
        grid = np.linspace(0.0, 8.0, 160_001)
        for ratio in (0.6, 0.8, 1.25, 1.5, 2.0):
            brute = max(abs(N01.cdf(float(x)) - N01.cdf(float(x) / ratio)) for x in grid[::40])
            self.assertAlmostEqual(pla.ks_normal_scale(ratio), brute, places=6)
        self.assertEqual(pla.ks_normal_scale(1.0), 0.0)
        # Scaling by c or by 1 / c is the same distance after rescaling the axis.
        self.assertAlmostEqual(pla.ks_normal_scale(1.5), pla.ks_normal_scale(1 / 1.5), places=12)

    def test_ks_normal_shift_against_grid_search(self) -> None:
        grid = np.linspace(-6.0, 6.0, 4001)
        for shift in (0.1, 0.3, -0.5):
            brute = max(abs(N01.cdf(float(x)) - N01.cdf(float(x) - shift)) for x in grid)
            self.assertAlmostEqual(pla.ks_normal_shift(shift), brute, places=6)


if __name__ == "__main__":
    unittest.main()
