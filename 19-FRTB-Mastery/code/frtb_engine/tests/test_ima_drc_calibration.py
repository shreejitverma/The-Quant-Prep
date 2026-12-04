"""Independent-oracle tests for the calibration helpers of frtb_engine.ima.drc_ima.

Oracles: Plackett's identity for the bivariate normal distribution, numpy least squares, seeded
simulation within four standard errors, and the trapezoid-rule mixture of test_ima_drc.py.
"""

from __future__ import annotations

import math
import sys
import unittest
from pathlib import Path
from statistics import NormalDist

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
sys.path.insert(0, str(Path(__file__).resolve().parent))  # for the oracle shared with test_ima_drc.py

from frtb_engine.ima import drc_ima  # noqa: E402
from test_ima_drc import exact_default_count_cdf  # noqa: E402

N01 = NormalDist()


def plackett_joint_probability(pd_a: float, pd_b: float, rho: float, steps: int = 20_000) -> float:
    """P(X < a, Y < b) = Phi(a) Phi(b) + integral_0^rho phi2(a, b; r) dr (Plackett 1954), midpoint rule."""
    a, b = N01.inv_cdf(pd_a), N01.inv_cdf(pd_b)
    total = 0.0
    for i in range(steps):
        r = (i + 0.5) * rho / steps
        total += math.exp(-(a * a - 2.0 * r * a * b + b * b) / (2.0 * (1.0 - r * r))) / (2.0 * math.pi * math.sqrt(1.0 - r * r))
    return pd_a * pd_b + total * rho / steps


class PdScalingTests(unittest.TestCase):
    def test_geometric_scaling(self) -> None:
        self.assertAlmostEqual(drc_ima.scale_pd(0.02, 1.0), 0.02, places=15)
        # Four quarters compound back to the annual PD.
        quarterly = drc_ima.scale_pd(0.02, 0.25)
        self.assertAlmostEqual(1.0 - (1.0 - quarterly) ** 4, 0.02, places=14)
        # Close to, and slightly above, simple proportional scaling for a small PD.
        sixty_day = drc_ima.scale_pd(0.02, 60 / 250)
        self.assertAlmostEqual(sixty_day, -math.expm1((60 / 250) * math.log1p(-0.02)), places=15)
        self.assertGreater(sixty_day, 0.02 * 60 / 250)
        with self.assertRaises(ValueError):
            drc_ima.scale_pd(0.02, 0.0)


class JointDefaultTests(unittest.TestCase):
    def test_against_plackett(self) -> None:
        for pd_a, pd_b, rho in ((0.02, 0.02, 0.25), (0.0003, 0.05, 0.4), (0.01, 0.10, 0.6), (0.2, 0.3, 0.1)):
            self.assertAlmostEqual(
                drc_ima.joint_default_probability(pd_a, pd_b, rho) / plackett_joint_probability(pd_a, pd_b, rho), 1.0, places=6
            )

    def test_limits(self) -> None:
        self.assertEqual(drc_ima.joint_default_probability(0.02, 0.05, 0.0), 0.02 * 0.05)
        self.assertEqual(drc_ima.default_correlation(0.02, 0.05, 0.0), 0.0)
        with self.assertRaises(ValueError):
            drc_ima.joint_default_probability(0.02, 0.05, -0.1)

    def test_default_correlation_is_far_below_asset_correlation(self) -> None:
        dc = drc_ima.default_correlation(0.01, 0.01, 0.25)
        oracle = (plackett_joint_probability(0.01, 0.01, 0.25) - 1e-4) / (0.01 * 0.99)
        self.assertAlmostEqual(dc, oracle, places=7)
        self.assertLess(dc, 0.05)

    def test_simulated_pair(self) -> None:
        rng = np.random.default_rng(101)
        n = 2_000_000
        z = rng.standard_normal(n)
        x = math.sqrt(0.5) * z + math.sqrt(0.5) * rng.standard_normal(n)
        y = math.sqrt(0.5) * z + math.sqrt(0.5) * rng.standard_normal(n)
        hits = float(((x < N01.inv_cdf(0.05)) & (y < N01.inv_cdf(0.05))).mean())
        joint = drc_ima.joint_default_probability(0.05, 0.05, 0.5)
        self.assertLess(abs(hits - joint), 4.0 * math.sqrt(joint * (1.0 - joint) / n))


class LoadingCalibrationTests(unittest.TestCase):
    def test_against_numpy_least_squares(self) -> None:
        rng = np.random.default_rng(55)
        f_r = rng.standard_normal(500)
        f_i = 0.4 * f_r + rng.standard_normal(500)  # correlated factors
        x = 0.5 * f_r + 0.3 * f_i + rng.standard_normal(500)

        def standardise(v: np.ndarray) -> np.ndarray:
            return (v - v.mean()) / v.std()

        design = np.column_stack([standardise(f_r), standardise(f_i)])
        coef, *_ = np.linalg.lstsq(design, standardise(x), rcond=None)
        fitted = design @ coef
        got = drc_ima.calibrate_factor_loadings(x, f_r, f_i)
        self.assertAlmostEqual(got.beta_region, float(coef[0]), places=10)
        self.assertAlmostEqual(got.beta_industry, float(coef[1]), places=10)
        self.assertAlmostEqual(got.r_squared, float(fitted.var() / standardise(x).var()), places=10)
        self.assertAlmostEqual(got.factor_correlation, float(np.corrcoef(f_r, f_i)[0, 1]), places=12)

    def test_recovers_known_loadings(self) -> None:
        rng = np.random.default_rng(77)
        n = 200_000
        f_r, f_i, eps = rng.standard_normal((3, n))
        b_r, b_i = 0.45, 0.35
        x = b_r * f_r + b_i * f_i + math.sqrt(1.0 - b_r**2 - b_i**2) * eps
        got = drc_ima.calibrate_factor_loadings(x, f_r, f_i)
        tolerance = 4.0 * math.sqrt((1.0 - b_r**2 - b_i**2) / n)  # four standard errors of a regression coefficient
        self.assertLess(abs(got.beta_region - b_r), tolerance)
        self.assertLess(abs(got.beta_industry - b_i), tolerance)
        self.assertAlmostEqual(got.r_squared, b_r**2 + b_i**2, delta=0.01)

    def test_validation(self) -> None:
        with self.assertRaises(ValueError):
            drc_ima.calibrate_factor_loadings([1.0, 2.0, 3.0], [1.0, 2.0, 3.0], [2.0, 4.0, 6.0])  # collinear factors
        with self.assertRaises(ValueError):
            drc_ima.calibrate_factor_loadings([1.0, 2.0], [1.0, 2.0], [2.0, 1.0])
        with self.assertRaises(ValueError):
            drc_ima.calibrate_factor_loadings([1.0, 1.0, 1.0], [1.0, 2.0, 3.0], [2.0, 1.0, 5.0])


class HomogeneousPoolTests(unittest.TestCase):
    def test_against_trapezoid_mixture(self) -> None:
        for n, pd, rho in ((50, 0.02, 0.25), (200, 0.01, 0.15), (1000, 0.02, 0.25)):
            cdf = exact_default_count_cdf(n, pd, rho)
            oracle = int(np.searchsorted(cdf, 0.999, side="left"))
            self.assertEqual(drc_ima.homogeneous_pool_loss_quantile(n, pd, rho), oracle)

    def test_two_obligors_by_hand(self) -> None:
        # P(K = 2) = joint default probability; with PD 30% and rho 0.5 it is about 0.149, so the 99.9% quantile is 2.
        self.assertEqual(drc_ima.homogeneous_pool_loss_quantile(2, 0.3, 0.5), 2)
        # With PD 1% and rho 0 the joint probability is 1e-4 < 0.1%, so the quantile is 1.
        self.assertEqual(drc_ima.homogeneous_pool_loss_quantile(2, 0.01, 0.0), 1)

    def test_converges_to_vasicek_from_above(self) -> None:
        limit = drc_ima.vasicek_loss_quantile(0.02, 0.25)
        rates = [drc_ima.homogeneous_pool_loss_quantile(n, 0.02, 0.25) / n for n in (50, 500, 5000)]
        self.assertTrue(rates[0] > rates[1] > rates[2] > limit)
        self.assertAlmostEqual(rates[2], limit, delta=0.01)


if __name__ == "__main__":
    unittest.main()
