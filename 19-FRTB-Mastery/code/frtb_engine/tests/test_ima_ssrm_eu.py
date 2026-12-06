"""Independent-oracle tests for frtb_engine.ima.ssrm_eu (Commission Delegated Regulation (EU) 2024/397).

Oracles: numpy recomputations written differently from the module, closed forms for the normal
distribution, and hand-computed small cases.
"""

from __future__ import annotations

import math
import sys
import unittest
from pathlib import Path
from statistics import NormalDist

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from frtb_engine.ima import es, ssrm_eu  # noqa: E402

N01 = NormalDist()


def numpy_es_left(x: np.ndarray, alpha: float = 0.025) -> float:
    """Article 11(1) through a weight vector instead of a partial sum."""
    ordered = np.sort(x)
    mass = alpha * ordered.size
    weights = np.clip(mass - np.arange(ordered.size), 0.0, 1.0)  # 1 for the first [mass] points, the remainder on the next
    return float(-(weights @ ordered) / mass)


class EstimatorTests(unittest.TestCase):
    def test_es_left_against_weight_vector_form(self) -> None:
        rng = np.random.default_rng(7)
        for n in (12, 39, 40, 41, 199, 200, 250, 517):
            x = rng.standard_normal(n)
            self.assertAlmostEqual(ssrm_eu.es_left(list(x)), numpy_es_left(x), places=12)
            self.assertAlmostEqual(ssrm_eu.es_right(list(x)), numpy_es_left(-x), places=12)

    def test_small_samples_return_the_extreme_observation(self) -> None:
        x = [0.03, -0.07, 0.01, -0.02, 0.05]
        self.assertAlmostEqual(ssrm_eu.es_left(x), 0.07, places=15)  # [0.025 x 5] = 0: minus the minimum
        self.assertAlmostEqual(ssrm_eu.es_right(x), 0.05, places=15)

    def test_hand_computed_250(self) -> None:
        # 250 points -1, -2, ..., -250 scaled: tail mass 6.25, six worst are -250..-245 and a quarter of -244.
        x = [-float(i) for i in range(1, 251)]
        self.assertAlmostEqual(ssrm_eu.es_left(x), (250 + 249 + 248 + 247 + 246 + 245 + 0.25 * 244) / 6.25, places=12)

    def test_agrees_with_the_engine_expected_shortfall(self) -> None:
        # The engine's ES estimator (a loss measure on P&L) is the same estimator as Article 11(1) on returns.
        x = np.random.default_rng(3).standard_normal(250)
        self.assertAlmostEqual(ssrm_eu.es_left(list(x)), es.expected_shortfall(x), places=12)


class UcfTests(unittest.TestCase):
    def test_values(self) -> None:
        self.assertAlmostEqual(ssrm_eu.uncertainty_compensation_factor(200), 0.95 + 198.5**-0.5, places=15)
        self.assertAlmostEqual(ssrm_eu.uncertainty_compensation_factor(12), 0.95 + 1.0 / math.sqrt(10.5), places=15)

    def test_crosses_one_between_401_and_402(self) -> None:
        # 1 / sqrt(N - 1.5) = 0.05 at N = 401.5 exactly.
        self.assertGreater(ssrm_eu.uncertainty_compensation_factor(401), 1.0)
        self.assertLess(ssrm_eu.uncertainty_compensation_factor(402), 1.0)
        self.assertAlmostEqual(1.0 / 0.05**2 + 1.5, 401.5, places=9)


class CalibratedShockTests(unittest.TestCase):
    def test_historical_method(self) -> None:
        x = np.random.default_rng(11).standard_normal(250) * 0.02
        shocks = ssrm_eu.historical_shocks(list(x))
        ucf = 0.95 + 1.0 / math.sqrt(250 - 1.5)
        self.assertAlmostEqual(shocks.down, numpy_es_left(x) * ucf, places=12)
        self.assertAlmostEqual(shocks.up, numpy_es_left(-x) * ucf, places=12)
        with self.assertRaises(ValueError):
            ssrm_eu.historical_shocks(list(x[:199]))

    def test_sigma_method_against_numpy(self) -> None:
        rng = np.random.default_rng(5)
        for n in (12, 13, 60, 199):
            x = rng.standard_t(4, size=n) * 0.01
            m = float(np.median(x))
            lo, hi = x[x <= m], x[x > m]
            down = (-lo.mean() + 3.0 * math.sqrt(((lo - lo.mean()) ** 2).sum() / (lo.size - 1.5))) * (0.95 + (lo.size - 1.5) ** -0.5)
            up = (hi.mean() + 3.0 * math.sqrt(((hi - hi.mean()) ** 2).sum() / (hi.size - 1.5))) * (0.95 + (hi.size - 1.5) ** -0.5)
            got = ssrm_eu.asymmetrical_sigma_shocks(list(x))
            self.assertAlmostEqual(got.down, float(down), places=12)
            self.assertAlmostEqual(got.up, float(up), places=12)
            self.assertEqual((got.n_down, got.n_up), (lo.size, hi.size))

    def test_sigma_method_large_sample_normal_limit(self) -> None:
        # Half-normal: mean sqrt(2/pi), variance 1 - 2/pi. The pre-UCF shock tends to that mean plus 3 standard deviations.
        limit = math.sqrt(2.0 / math.pi) + 3.0 * math.sqrt(1.0 - 2.0 / math.pi)
        x = np.random.default_rng(19).standard_normal(400_000)
        m = float(np.median(x))
        lo = x[x <= m]
        pre_ucf = -lo.mean() + 3.0 * math.sqrt(((lo - lo.mean()) ** 2).sum() / (lo.size - 1.5))
        self.assertAlmostEqual(float(pre_ucf), limit, delta=0.01)
        # It is deliberately above the normal 97.5% ES.
        self.assertGreater(limit, N01.pdf(N01.inv_cdf(0.975)) / 0.025)

    def test_method_selection(self) -> None:
        rng = np.random.default_rng(2)
        self.assertEqual(ssrm_eu.calibrated_shocks(list(rng.standard_normal(200))).method, "historical")
        self.assertEqual(ssrm_eu.calibrated_shocks(list(rng.standard_normal(199))).method, "asymmetrical sigma")
        self.assertEqual(ssrm_eu.calibrated_shocks(list(rng.standard_normal(12))).method, "asymmetrical sigma")
        with self.assertRaises(ValueError):
            ssrm_eu.calibrated_shocks(list(rng.standard_normal(11)))

    def test_fallbacks(self) -> None:
        # Risk weight 1.7% (hand value): 0.017 x 1.15 x sqrt(10 / 40) = 0.009775.
        self.assertAlmostEqual(ssrm_eu.fallback_shock_from_risk_weight(0.017, 40), 0.009775, places=12)
        self.assertAlmostEqual(ssrm_eu.fallback_shock_from_risk_weight(0.017, 10), 0.01955, places=12)
        # Similar factor shocked 4% from 30 returns in its half: 0.04 x 1.35 / (0.95 + 1 / sqrt(28.5)).
        self.assertAlmostEqual(ssrm_eu.fallback_shock_from_similar_factor(0.04, 30), 0.054 / (0.95 + 28.5**-0.5), places=12)


class NonLinearityTests(unittest.TestCase):
    def test_linear_loss_has_kappa_one(self) -> None:
        self.assertAlmostEqual(ssrm_eu.nonlinearity_coefficient(80.0, 100.0, 120.0), 1.0, places=12)

    def test_quadratic_loss_by_hand(self) -> None:
        # loss = s^2 at s = 0.8, 1, 1.2: second difference 0.08, over 2 x 1 is 0.04, x 0.04 x 25 = 0.04.
        self.assertAlmostEqual(ssrm_eu.nonlinearity_coefficient(0.64, 1.0, 1.44), 1.04, places=12)
        self.assertAlmostEqual(ssrm_eu.nonlinearity_coefficient(0.64, 1.0, 1.44, phi=1.5), 1.5, places=12)

    def test_floor_and_cap(self) -> None:
        self.assertEqual(ssrm_eu.nonlinearity_coefficient(120.0, 100.0, 20.0, phi=2.0), 0.9)  # strongly concave
        self.assertEqual(ssrm_eu.nonlinearity_coefficient(1.0, 100.0, 4000.0, phi=2.0), 5.0)  # strongly convex

    def test_tail_parameter(self) -> None:
        x = np.random.default_rng(23).standard_normal(1000)
        ordered = np.sort(x)
        mass = 25.0
        es_tail = -ordered[:25].sum() / mass
        phi = (ordered[:25] ** 2).sum() / mass / es_tail**2
        self.assertAlmostEqual(ssrm_eu.tail_parameter(list(x), downward=True), float(phi), places=12)
        self.assertGreaterEqual(ssrm_eu.tail_parameter(list(x), downward=False), 1.0)
        # A constant tail has no dispersion: phi is exactly 1.
        self.assertAlmostEqual(ssrm_eu.tail_parameter([-2.0] * 40 + [0.0] * 160, downward=True), 1.0, places=12)

    def test_normal_tail_parameter_is_below_the_default(self) -> None:
        # E[Z^2 | Z > q] = 1 + q phi(q) / (1 - alpha) for a standard normal; over ES^2 it is about 1.021.
        q = N01.inv_cdf(0.975)
        es_n = N01.pdf(q) / 0.025
        closed_form = (1.0 + q * N01.pdf(q) / 0.025) / es_n**2
        sample = ssrm_eu.tail_parameter(list(np.random.default_rng(29).standard_normal(400_000)), downward=True)
        self.assertAlmostEqual(sample, closed_form, delta=0.002)
        self.assertLess(closed_form, ssrm_eu.SSRM_DEFAULT_TAIL_PARAMETER)  # the 1.04 default assumes a fatter tail than normal


class StepwiseTests(unittest.TestCase):
    def test_linear_long_position(self) -> None:
        shocks = ssrm_eu.CalibratedShocks(0.05, 0.04, "test", 100, 100)
        result = ssrm_eu.stepwise_scenario(lambda s: -1000.0 * s, shocks)
        self.assertAlmostEqual(result.shock, -0.05, places=15)
        self.assertAlmostEqual(result.stress_loss, 50.0, places=12)
        self.assertAlmostEqual(result.kappa, 1.0, places=12)
        self.assertEqual(len(result.grid), 4)

    def test_inner_point_gets_kappa_one(self) -> None:
        # A loss that peaks at 80% of the downward shock: a bounded-loss payoff.
        shocks = ssrm_eu.CalibratedShocks(0.10, 0.10, "test", 100, 100)
        result = ssrm_eu.stepwise_scenario(lambda s: 10.0 - 1000.0 * abs(s + 0.08), shocks)
        self.assertAlmostEqual(result.shock, -0.08, places=15)
        self.assertEqual(result.kappa, 1.0)

    def test_convex_short_option_like_loss(self) -> None:
        shocks = ssrm_eu.CalibratedShocks(0.10, 0.20, "test", 100, 100)
        result = ssrm_eu.stepwise_scenario(lambda s: 500.0 * s + 5000.0 * s * s, shocks)
        self.assertAlmostEqual(result.shock, 0.20, places=15)
        l_in, l_0, l_out = (500.0 * s + 5000.0 * s * s for s in (0.16, 0.20, 0.24))
        expected = 1.0 + (l_in - 2 * l_0 + l_out) / (2 * l_0) * 0.04 * 25.0
        self.assertAlmostEqual(result.kappa, expected, places=12)
        self.assertGreater(result.kappa, 1.0)


class RescalingTests(unittest.TestCase):
    def test_rescaling(self) -> None:
        self.assertAlmostEqual(ssrm_eu.rescaled_stress_scenario(100.0, 10, 1.0), 100.0 * math.sqrt(2.0), places=12)  # 20-day floor
        self.assertAlmostEqual(ssrm_eu.rescaled_stress_scenario(100.0, 120, 1.1), 110.0 * math.sqrt(12.0), places=12)
        self.assertEqual(ssrm_eu.rescaled_stress_scenario(-5.0, 40, 1.0), 0.0)

    def test_direct_method(self) -> None:
        losses = np.random.default_rng(31).standard_normal(250) * 10.0
        expected = numpy_es_left(-losses) * (0.95 + 248.5**-0.5) * math.sqrt(60 / 10)
        self.assertAlmostEqual(ssrm_eu.direct_method(list(losses), 60), expected, places=10)
        with self.assertRaises(ValueError):
            ssrm_eu.direct_method(list(losses[:150]), 60)


if __name__ == "__main__":
    unittest.main()
