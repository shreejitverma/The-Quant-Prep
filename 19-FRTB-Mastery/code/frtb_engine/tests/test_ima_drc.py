"""Independent-oracle tests for frtb_engine.ima.drc_ima (MAR33.18 to MAR33.39).

Oracles: the exact loss distribution of a finite homogeneous portfolio (a binomial mixed over the
systematic factor, integrated by quadrature), the Vasicek large-portfolio limit, and closed-form
moments.
"""

from __future__ import annotations

import math
import sys
import unittest
from pathlib import Path
from statistics import NormalDist

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from frtb_engine.ima import drc_ima  # noqa: E402
from frtb_engine.ima.drc_ima import Obligor  # noqa: E402

N01 = NormalDist()


def exact_default_count_cdf(n: int, pd: float, rho: float) -> np.ndarray:
    """P(D <= k), k = 0..n, for n exchangeable obligors in a one-factor Gaussian model.

    Conditional on the factor z the defaults are independent with probability p(z), so D is binomial;
    the factor is integrated out with the trapezoid rule on a fine grid over [-9, 9] (the conditional
    distribution is sharp in z for large n, so a dense uniform grid is safer than Gauss-Hermite).
    """
    z = np.linspace(-9.0, 9.0, 7201)
    dz = float(z[1] - z[0])
    w = np.exp(-0.5 * z * z) / math.sqrt(2.0 * math.pi) * dz
    w[0] *= 0.5
    w[-1] *= 0.5
    c = N01.inv_cdf(pd)
    p = np.array([N01.cdf((c - math.sqrt(rho) * float(v)) / math.sqrt(1.0 - rho)) for v in z])
    p = np.clip(p, 1e-300, 1.0 - 1e-16)
    k = np.arange(n + 1)
    log_comb = np.array([math.lgamma(n + 1) - math.lgamma(i + 1) - math.lgamma(n - i + 1) for i in k])
    pmf = np.zeros(n + 1)
    for lo in range(0, z.size, 400):  # chunks of the grid, to bound memory
        pc, wc = p[lo : lo + 400], w[lo : lo + 400]
        log_pmf = log_comb[None, :] + k[None, :] * np.log(pc)[:, None] + (n - k)[None, :] * np.log1p(-pc)[:, None]
        pmf += (wc[:, None] * np.exp(log_pmf)).sum(axis=0)
    return np.cumsum(pmf)


def homogeneous(n: int, pd: float, beta_r: float, beta_i: float, jtd: float = 1.0) -> list[Obligor]:
    return [Obligor(f"o{i}", jtd, pd, 0, 0, beta_r, beta_i) for i in range(n)]


class VasicekTests(unittest.TestCase):
    def test_formula_against_conditional_pd(self) -> None:
        # The limit loss quantile is the conditional PD in the 0.1% worst state of the factor.
        pd, rho = 0.02, 0.20
        z_bad = N01.inv_cdf(0.001)
        self.assertAlmostEqual(drc_ima.vasicek_loss_quantile(pd, rho), drc_ima.conditional_pd(pd, rho, z_bad), places=12)
        # No correlation: the large portfolio always loses exactly PD.
        self.assertAlmostEqual(drc_ima.vasicek_loss_quantile(pd, 0.0), pd, places=12)

    def test_conditional_pd_integrates_back_to_pd(self) -> None:
        nodes, weights = np.polynomial.hermite.hermgauss(120)
        for pd, rho in ((0.0003, 0.3), (0.02, 0.2), (0.15, 0.45)):
            avg = sum(float(w) * drc_ima.conditional_pd(pd, rho, math.sqrt(2.0) * float(x)) for x, w in zip(nodes, weights, strict=True))
            self.assertAlmostEqual(avg / math.sqrt(math.pi), pd, places=9)

    def test_exact_finite_portfolio_converges_to_the_limit(self) -> None:
        pd, rho = 0.02, 0.20
        limit = drc_ima.vasicek_loss_quantile(pd, rho)
        gaps = []
        for n in (100, 400, 1600):
            cdf = exact_default_count_cdf(n, pd, rho)
            self.assertAlmostEqual(float(cdf[-1]), 1.0, places=9)
            quantile = int(np.searchsorted(cdf, 0.999))  # smallest k with P(D <= k) >= 99.9%
            gaps.append(quantile / n - limit)
        self.assertTrue(gaps[0] > gaps[1] > gaps[2] > 0.0, gaps)  # granularity adds risk, and fades with n
        self.assertLess(gaps[2] / limit, 0.02)


class SimulationTests(unittest.TestCase):
    def test_two_factor_simulation_against_exact_distribution(self) -> None:
        # Region and industry loadings 0.3 and 0.4 on shared factors: systematic R-squared 0.09 + 0.16 = 0.25.
        n, pd = 400, 0.02
        obligors = homogeneous(n, pd, 0.3, 0.4)
        self.assertAlmostEqual(obligors[0].systematic_r_squared, 0.25, places=12)
        self.assertAlmostEqual(drc_ima.pairwise_asset_correlation(obligors[0], obligors[1]), 0.25, places=12)
        sims = 200_000
        result = drc_ima.drc_model_measure(obligors, sims, seed=71)
        cdf = exact_default_count_cdf(n, pd, 0.25)
        se = math.sqrt(0.001 * 0.999 / sims)
        k_sim = int(round(result.var_999))
        self.assertEqual(result.var_999, float(k_sim))  # unit jump-to-default amounts: the loss is a default count
        # The simulated 99.9% quantile must sit where the exact CDF crosses 99.9%, within 4 standard errors.
        self.assertGreaterEqual(float(cdf[k_sim]), 0.999 - 4.0 * se)
        self.assertLessEqual(float(cdf[k_sim - 1]), 0.999 + 4.0 * se)
        # Tail probabilities at a few thresholds, each within 4 binomial standard errors.
        for k in (20, 40, 60, 80):
            exact_tail = 1.0 - float(cdf[k])
            simulated = float(np.mean(result.losses > k))
            self.assertLess(abs(simulated - exact_tail), 4.0 * math.sqrt(exact_tail * (1.0 - exact_tail) / sims), k)
        # Expected loss reconciles to n x PD.
        loss_se = float(result.losses.std(ddof=1)) / math.sqrt(sims)
        self.assertLess(abs(result.expected_loss - n * pd), 4.0 * loss_se)

    def test_simulation_is_seeded_and_chunk_stable_in_distribution(self) -> None:
        obligors = homogeneous(50, 0.05, 0.3, 0.4)
        a = drc_ima.simulate_default_losses(obligors, 5_000, seed=72)
        b = drc_ima.simulate_default_losses(obligors, 5_000, seed=72)
        np.testing.assert_array_equal(a, b)
        c = drc_ima.simulate_default_losses(obligors, 5_000, seed=73)
        self.assertFalse(np.array_equal(a, c))

    def test_pd_floor(self) -> None:
        # MAR33.24(2): a 0.01% PD is floored at 0.03%.
        self.assertEqual(Obligor("aaa", 1.0, 0.0001, 0, 0, 0.3, 0.4).floored_pd, 0.0003)
        self.assertEqual(Obligor("bb", 1.0, 0.02, 0, 0, 0.3, 0.4).floored_pd, 0.02)
        sims = 400_000
        zero_pd = [Obligor(f"s{i}", 1.0, 0.0, i % 3, i % 4, 0.3, 0.4) for i in range(100)]
        losses = drc_ima.simulate_default_losses(zero_pd, sims, seed=74)
        expected = 100 * 0.0003
        se = float(losses.std(ddof=1)) / math.sqrt(sims)
        self.assertLess(abs(float(losses.mean()) - expected), 4.0 * se)
        self.assertGreater(float(losses.mean()), 0.0)  # sovereign-style zero PDs still attract default risk

    def test_default_correlation_matches_bivariate_normal(self) -> None:
        # Joint default probability of two obligors with asset correlation rho, by one-dimensional quadrature:
        # P(both) = integral of p(z)^2 phi(z) dz.
        pd, rho = 0.05, 0.25
        nodes, weights = np.polynomial.hermite.hermgauss(120)
        joint = sum(float(w) * drc_ima.conditional_pd(pd, rho, math.sqrt(2.0) * float(x)) ** 2 for x, w in zip(nodes, weights, strict=True))
        joint /= math.sqrt(math.pi)
        sims = 400_000
        losses = drc_ima.simulate_default_losses(homogeneous(2, pd, 0.3, 0.4), sims, seed=75)
        simulated = float(np.mean(losses == 2.0))
        self.assertLess(abs(simulated - joint), 4.0 * math.sqrt(joint * (1.0 - joint) / sims))
        self.assertGreater(joint, 1.5 * pd * pd)  # well above the independent case

    def test_different_regions_and_industries_are_less_correlated(self) -> None:
        a = Obligor("a", 1.0, 0.02, 0, 0, 0.3, 0.4)
        same_region = Obligor("b", 1.0, 0.02, 0, 1, 0.3, 0.4)
        unrelated = Obligor("c", 1.0, 0.02, 1, 1, 0.3, 0.4)
        self.assertAlmostEqual(drc_ima.pairwise_asset_correlation(a, same_region), 0.09, places=12)
        self.assertAlmostEqual(drc_ima.pairwise_asset_correlation(a, unrelated), 0.0, places=12)
        concentrated = [Obligor(f"c{i}", 1.0, 0.02, 0, 0, 0.3, 0.4) for i in range(200)]
        spread = [Obligor(f"d{i}", 1.0, 0.02, i % 5, i % 8, 0.3, 0.4) for i in range(200)]
        var_conc = drc_ima.drc_model_measure(concentrated, 100_000, seed=76).var_999
        var_spread = drc_ima.drc_model_measure(spread, 100_000, seed=76).var_999
        self.assertGreater(var_conc, 1.3 * var_spread)

    def test_short_positions_hedge_only_through_joint_defaults(self) -> None:
        # MAR33.26: offsetting across different obligors comes from modelling defaults, not from pre-netting.
        longs = [Obligor(f"l{i}", 1.0, 0.02, 0, 0, 0.3, 0.4) for i in range(100)]
        shorts = [Obligor(f"s{i}", -1.0, 0.02, 0, 0, 0.3, 0.4) for i in range(100)]
        long_only = drc_ima.drc_model_measure(longs, 100_000, seed=77).var_999
        hedged = drc_ima.drc_model_measure(longs + shorts, 100_000, seed=77).var_999
        self.assertGreater(hedged, 0.0)  # the net jump-to-default is zero, the default risk is not
        self.assertLess(hedged, 0.6 * long_only)

    def test_validation(self) -> None:
        with self.assertRaises(ValueError):
            Obligor("x", 1.0, 0.02, 0, 0, 0.0, 0.4)  # no region loading: MAR33.20 FAQ3
        with self.assertRaises(ValueError):
            Obligor("x", 1.0, 0.02, 0, 0, 0.8, 0.7)  # loadings exceed total variance
        with self.assertRaises(ValueError):
            Obligor("x", 1.0, 1.2, 0, 0, 0.3, 0.4)
        with self.assertRaises(ValueError):
            drc_ima.simulate_default_losses([], 10, seed=1)


class CapitalRequirementTests(unittest.TestCase):
    def test_greater_of_latest_and_twelve_week_average(self) -> None:
        rising = [100.0] * 11 + [160.0]
        self.assertEqual(drc_ima.drc_capital_requirement(rising), 160.0)  # the average is 105
        falling = [160.0] * 11 + [100.0]
        self.assertAlmostEqual(drc_ima.drc_capital_requirement(falling), (11 * 160.0 + 100.0) / 12.0, places=12)
        # Only the last 12 weeks enter the average.
        long_history = [1000.0] * 20 + falling
        self.assertAlmostEqual(drc_ima.drc_capital_requirement(long_history), 155.0, places=12)
        with self.assertRaises(ValueError):
            drc_ima.drc_capital_requirement([])


if __name__ == "__main__":
    unittest.main()
