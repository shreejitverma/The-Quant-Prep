"""Independent-oracle tests for frtb_engine.rules.validation.

Oracles: the Kupiec statistic in relative-entropy form, a chi-square(1) tail from the normal distribution,
a day-by-day Markov likelihood for Christoffersen, a hand-written PIT p-value with logistic tails, a
brute-force uniformity distance and a seeded simulation of the Kupiec statistic under the null.
"""

from __future__ import annotations

import math
import sys
import unittest
from pathlib import Path
from statistics import NormalDist

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from frtb_engine.rules import validation as V  # noqa: E402


class KupiecTest(unittest.TestCase):
    def test_statistic_matches_relative_entropy_form(self) -> None:
        for n, x, p in ((250, 7, 0.01), (250, 12, 0.025), (500, 3, 0.01), (250, 1, 0.01)):
            q = x / n
            lr = 2.0 * (x * math.log(q / p) + (n - x) * math.log((1 - q) / (1 - p)))
            self.assertAlmostEqual(V.kupiec_pof(x, n, p).statistic, lr, places=10)

    def test_zero_exceptions(self) -> None:
        self.assertAlmostEqual(V.kupiec_pof(0, 250, 0.01).statistic, -2.0 * 250 * math.log(0.99), places=12)

    def test_p_value_is_chi_square_one_tail(self) -> None:
        test = V.kupiec_pof(9, 250, 0.01)
        self.assertAlmostEqual(test.p_value, 2.0 * (1.0 - NormalDist().cdf(math.sqrt(test.statistic))), places=12)

    def test_null_distribution_by_simulation(self) -> None:
        # Under H0 the rejection rate at 5% with n = 1000 and p = 0.05 is close to 5% (discreteness aside).
        rng = np.random.default_rng(5)
        counts = rng.binomial(1000, 0.05, 20_000)
        rate = np.mean([V.kupiec_pof(int(c), 1000, 0.05).p_value < 0.05 for c in counts])
        self.assertLess(abs(rate - 0.05), 0.012)

    def test_critical_count(self) -> None:
        c = V.kupiec_critical_count(250, 0.01)
        self.assertGreaterEqual(V.kupiec_pof(c - 1, 250, 0.01).p_value, 0.05)
        self.assertLess(V.kupiec_pof(c, 250, 0.01).p_value, 0.05)

    def test_rejects_bad_input(self) -> None:
        with self.assertRaises(ValueError):
            V.kupiec_pof(5, 4, 0.01)
        with self.assertRaises(ValueError):
            V.kupiec_pof(1, 10, 1.0)


class ChristoffersenTest(unittest.TestCase):
    def markov_lr(self, hits: list[int]) -> float:
        trans = list(zip(hits[:-1], hits[1:], strict=True))
        pi = sum(b for _, b in trans) / len(trans)
        from_zero = [b for a, b in trans if a == 0]
        from_one = [b for a, b in trans if a == 1]
        p01 = sum(from_zero) / len(from_zero)
        p11 = sum(from_one) / len(from_one) if from_one else 0.0

        def ll(prob: float, outcome: int) -> float:
            q = prob if outcome else 1 - prob
            return 0.0 if q == 1.0 else math.log(q)

        null = sum(ll(pi, b) for _, b in trans)
        alt = sum(ll(p11 if a else p01, b) for a, b in trans)
        return 2.0 * (alt - null)

    def test_against_markov_likelihood(self) -> None:
        rng = np.random.default_rng(11)
        for _ in range(20):
            hits = (rng.random(300) < 0.03).astype(int).tolist()
            if sum(hits) == 0:
                continue
            self.assertAlmostEqual(V.christoffersen_independence(hits).statistic, self.markov_lr(hits), places=9)

    def test_transition_counts(self) -> None:
        self.assertEqual(V.transition_counts([0, 1, 1, 0, 0, 1]), (1, 2, 1, 1))

    def test_conditional_coverage_adds(self) -> None:
        hits = [0] * 100 + [1, 1] + [0] * 148
        cc = V.conditional_coverage(hits, 0.01)
        self.assertAlmostEqual(cc.statistic, V.kupiec_pof(2, 250, 0.01).statistic + V.christoffersen_independence(hits).statistic)
        self.assertAlmostEqual(cc.p_value, math.exp(-cc.statistic / 2.0))


class PitTest(unittest.TestCase):
    def test_interior_points_and_knots(self) -> None:
        xs = np.array([-3.0, -1.0, 0.5, 2.0])
        self.assertAlmostEqual(V.pit_p_value(-1.0, xs), 2 / 5)
        self.assertAlmostEqual(V.pit_p_value(-0.25, xs), 0.5 * 2 / 5 + 0.5 * 3 / 5)

    def test_tails_are_continuous_and_bounded(self) -> None:
        xs = np.array([-3.0, -1.0, 0.5, 2.0])
        self.assertAlmostEqual(V.pit_p_value(-3.0 - 1e-12, xs), 1 / 5, places=9)
        self.assertAlmostEqual(V.pit_p_value(2.0 + 1e-12, xs), 4 / 5, places=9)
        self.assertLess(V.pit_p_value(-300.0, xs), 1e-6)
        self.assertGreater(V.pit_p_value(300.0, xs), 1 - 1e-6)
        a = (1 / 5) / (4 / 5)
        x = -6.0
        self.assertAlmostEqual(V.pit_p_value(x, xs), a ** (x / -3.0) / (1 + a ** (x / -3.0)))

    def test_tail_needs_straddling_scenarios(self) -> None:
        with self.assertRaises(ValueError):
            V.pit_p_value(0.0, np.array([1.0, 2.0, 3.0]))

    def test_uniformity_against_brute_force(self) -> None:
        rng = np.random.default_rng(3)
        u = rng.random(57).tolist()
        n = len(u)
        brute = max(max(abs(sum(v <= x for v in u) / n - x), abs(sum(v < x for v in u) / n - x)) for x in u)
        self.assertAlmostEqual(V.uniformity_ks(u), brute, places=12)

    def test_loss_overshooting_ratio(self) -> None:
        lor = V.loss_overshooting_ratios([-3.0, 1.0, -1.5], [2.0, 2.0, 1.0])
        self.assertEqual(lor.tolist(), [0.5, 0.5])


if __name__ == "__main__":
    unittest.main()
