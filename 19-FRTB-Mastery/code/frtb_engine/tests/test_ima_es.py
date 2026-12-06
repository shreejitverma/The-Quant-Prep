"""Independent-oracle tests for frtb_engine.ima.es (MAR33.1 to MAR33.12).

Oracles: pure-Python hand computation, numerical quadrature, closed-form Student-t CDFs, a direct
block-by-block construction of the liquidity-horizon cascade, and a second transcription of the
MAR33.12 table.
Run as a script or with `python -m unittest`.
"""

from __future__ import annotations

import math
import sys
import unittest
from pathlib import Path
from statistics import NormalDist

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from frtb_engine.ima import es  # noqa: E402
from frtb_engine.ima.types import BroadRiskClass, FactorPnL  # noqa: E402

N01 = NormalDist()

# Second, independent transcription of MAR33.12 Table 2, in the page's reading order
# (left column top to bottom, then right column), as (broad class, horizon).
TABLE_2_HORIZONS = [
    ("interest rate", 10),
    ("interest rate", 20),
    ("interest rate", 60),
    ("interest rate", 60),
    ("credit spread", 20),
    ("credit spread", 40),
    ("credit spread", 40),
    ("credit spread", 60),
    ("credit spread", 120),
    ("credit spread", 120),
    ("equity", 10),
    ("equity", 20),
    ("equity", 20),
    ("equity", 60),
    ("equity", 60),
    ("fx", 10),
    ("fx", 20),
    ("fx", 40),
    ("fx", 40),
    ("commodity", 20),
    ("commodity", 20),
    ("commodity", 60),
    ("commodity", 60),
    ("commodity", 60),
    ("commodity", 120),
    ("commodity", 120),
]


def batch_standard_error(sample: np.ndarray, statistic, batches: int = 50) -> float:
    """Standard error of a statistic on the full sample, from its spread across equal batches."""
    values = [statistic(part) for part in np.array_split(sample, batches)]
    return float(np.std(values, ddof=1)) / math.sqrt(batches)


class EmpiricalEstimatorTests(unittest.TestCase):
    def test_es_whole_tail_by_hand(self) -> None:
        # 40 scenarios at 90%: m = 4, so ES is the mean of the four worst losses.
        pnl = [float(x) for x in range(-20, 20)]  # losses 20, 19, 18, 17 are the worst
        self.assertAlmostEqual(es.expected_shortfall(pnl, 0.90), (20 + 19 + 18 + 17) / 4, places=12)
        self.assertEqual(es.value_at_risk(pnl, 0.90), 16.0)  # the fifth worst loss

    def test_es_fractional_tail_by_hand(self) -> None:
        # 250 scenarios at 97.5%: m = 6.25, six worst plus a quarter of the seventh, over 6.25.
        rng = np.random.default_rng(11)
        pnl = rng.standard_normal(250)
        worst = sorted((-float(x) for x in pnl), reverse=True)
        by_hand = (sum(worst[:6]) + 0.25 * worst[6]) / 6.25
        self.assertAlmostEqual(es.expected_shortfall(pnl), by_hand, places=12)
        self.assertEqual(es.value_at_risk(pnl, 0.975), worst[6])
        self.assertEqual(es.value_at_risk(pnl, 0.99), worst[2])  # 250 x 0.01 = 2.5, third worst

    def test_es_is_the_average_of_var_above_alpha(self) -> None:
        # Acerbi-Tasche representation: ES_alpha = (1 / (1 - alpha)) x integral of VaR_u over u in (alpha, 1).
        rng = np.random.default_rng(12)
        pnl = rng.standard_t(4, size=200)
        alpha = 0.975
        grid = 200_000
        us = alpha + (np.arange(grid) + 0.5) * (1.0 - alpha) / grid
        losses_desc = np.sort(-pnl)[::-1]
        ranks = np.floor(np.round(pnl.size * (1.0 - us), 9)).astype(int)
        integral = float(losses_desc[ranks].mean())
        self.assertAlmostEqual(es.expected_shortfall(pnl, alpha), integral, places=4)

    def test_es_is_subadditive_on_a_var_counterexample(self) -> None:
        # Two independent-looking digital losses: VaR at 97.5% is zero for each but not for the sum.
        n = 1000
        a = np.zeros(n)
        b = np.zeros(n)
        a[:20] = -100.0  # 2% of scenarios
        b[20:40] = -100.0  # a different 2%
        self.assertEqual(es.value_at_risk(a, 0.975), 0.0)
        self.assertEqual(es.value_at_risk(b, 0.975), 0.0)
        self.assertEqual(es.value_at_risk(a + b, 0.975), 100.0)  # VaR is not subadditive here
        es_a, es_b, es_ab = (es.expected_shortfall(x, 0.975) for x in (a, b, a + b))
        self.assertAlmostEqual(es_a, 20 * 100 / 25, places=12)
        self.assertAlmostEqual(es_ab, 100.0, places=12)
        self.assertLessEqual(es_ab, es_a + es_b)

    def test_invalid_inputs_raise(self) -> None:
        with self.assertRaises(ValueError):
            es.expected_shortfall([], 0.975)
        with self.assertRaises(ValueError):
            es.expected_shortfall([1.0, float("nan")], 0.975)
        with self.assertRaises(ValueError):
            es.expected_shortfall([1.0, 2.0], 1.0)

    def test_overlapping_sums_against_loops(self) -> None:
        rng = np.random.default_rng(13)
        daily = rng.standard_normal((60, 3))
        out = es.overlapping_sums(daily, 10)
        self.assertEqual(out.shape, (51, 3))
        for start in range(51):
            for col in range(3):
                brute = sum(float(daily[start + k, col]) for k in range(10))
                self.assertAlmostEqual(float(out[start, col]), brute, places=10)
        self.assertEqual(es.overlapping_sums(np.arange(250.0), 10).shape, (241,))

    def test_filtered_returns_against_plain_recursion(self) -> None:
        rng = np.random.default_rng(14)
        r = [float(x) for x in rng.standard_normal(30)]
        lam = 0.94
        var = [sum(x * x for x in r) / len(r)]
        for t in range(1, len(r)):
            var.append(lam * var[-1] + (1 - lam) * r[t - 1] ** 2)
        var_now = lam * var[-1] + (1 - lam) * r[-1] ** 2
        by_hand = [x * math.sqrt(var_now / v) for x, v in zip(r, var, strict=True)]
        out = es.filtered_historical_returns(r, lam)
        for a, b in zip(out, by_hand, strict=True):
            self.assertAlmostEqual(float(a), b, places=12)
        # A series of constant magnitude has constant EWMA variance, so filtering changes nothing.
        flat = np.array([1.0, -1.0] * 20)
        np.testing.assert_allclose(es.filtered_historical_returns(flat), flat, rtol=1e-12)


class AnalyticBenchmarkTests(unittest.TestCase):
    def test_normal_es_against_quadrature(self) -> None:
        # ES = E[L | L > q] by the midpoint rule on the density, a route that never uses phi(z) / (1 - alpha).
        for alpha in (0.95, 0.975, 0.99):
            q = N01.inv_cdf(alpha)
            xs = q + (np.arange(400_000) + 0.5) * (12.0 - q) / 400_000
            dens = np.exp(-0.5 * xs * xs) / math.sqrt(2.0 * math.pi)
            tail = float((xs * dens).sum() * (12.0 - q) / 400_000) / (1.0 - alpha)
            self.assertAlmostEqual(es.normal_es(alpha), tail, places=8)

    def test_normal_es_975_is_close_to_var_99(self) -> None:
        ratio = es.normal_es(0.975) / es.normal_var(0.99)
        self.assertGreater(ratio, 1.0)
        self.assertLess(ratio, 1.006)
        matched = es.normal_es_confidence_matching_var(0.99)
        self.assertAlmostEqual(es.normal_es(matched), N01.inv_cdf(0.99), places=10)
        self.assertTrue(0.974 < matched < 0.975)

    def test_historical_es_converges_to_normal_es(self) -> None:
        rng = np.random.default_rng(15)
        sample = 3.0 * rng.standard_normal(1_000_000)
        estimate = es.expected_shortfall(sample)
        se = batch_standard_error(sample, es.expected_shortfall)
        self.assertLess(abs(estimate - es.normal_es(0.975, 3.0)), 4.0 * se)
        self.assertLess(se, 0.01)  # the tolerance is tight enough to mean something

    def test_student_t_cdf_against_closed_forms(self) -> None:
        for x in (0.3, 1.0, 2.5, 6.0, 25.0):
            cauchy = 0.5 + math.atan(x) / math.pi  # nu = 1
            nu2 = 0.5 + x / (2.0 * math.sqrt(2.0 + x * x))  # nu = 2
            nu3 = 0.5 + (math.atan(x / math.sqrt(3.0)) + (x / math.sqrt(3.0)) / (1.0 + x * x / 3.0)) / math.pi  # nu = 3
            self.assertAlmostEqual(es.student_t_cdf(x, 1.0), cauchy, places=10)
            self.assertAlmostEqual(es.student_t_cdf(x, 2.0), nu2, places=10)
            self.assertAlmostEqual(es.student_t_cdf(x, 3.0), nu3, places=10)
            self.assertAlmostEqual(es.student_t_cdf(-x, 3.0), 1.0 - nu3, places=10)

    def test_student_t_quantile_against_closed_forms(self) -> None:
        for alpha in (0.9, 0.975, 0.99):
            self.assertAlmostEqual(es.student_t_quantile(alpha, 1.0), math.tan(math.pi * (alpha - 0.5)), places=8)
            nu2 = (2.0 * alpha - 1.0) / math.sqrt(2.0 * alpha * (1.0 - alpha))
            self.assertAlmostEqual(es.student_t_quantile(alpha, 2.0), nu2, places=8)

    def test_student_t_es_against_quadrature(self) -> None:
        # Tail expectation by quadrature after the substitution x = q + u / (1 - u), u in (0, 1).
        for nu in (3.0, 5.0, 8.0):
            for alpha in (0.975, 0.99):
                q = es.student_t_quantile(alpha, nu)
                nodes, weights = np.polynomial.legendre.leggauss(600)
                u = 0.5 * (nodes + 1.0)
                x = q + u / (1.0 - u)
                dens = np.array([es.student_t_pdf(float(v), nu) for v in x])
                tail = float(0.5 * (weights * x * dens / (1.0 - u) ** 2).sum()) / (1.0 - alpha)
                self.assertAlmostEqual(es.student_t_es(alpha, nu) / tail, 1.0, places=5)

    def test_historical_es_converges_to_student_t_es(self) -> None:
        rng = np.random.default_rng(16)
        sample = rng.standard_t(5, size=1_000_000)
        estimate = es.expected_shortfall(sample)
        se = batch_standard_error(sample, es.expected_shortfall)
        self.assertLess(abs(estimate - es.student_t_es(0.975, 5.0)), 4.0 * se)
        self.assertLess(se, 0.01)

    def test_fat_tails_raise_es_relative_to_var(self) -> None:
        normal_ratio = es.normal_es(0.975) / es.normal_var(0.99)
        t3_ratio = es.student_t_es(0.975, 3.0) / es.student_t_var(0.99, 3.0)
        t5_ratio = es.student_t_es(0.975, 5.0) / es.student_t_var(0.99, 5.0)
        self.assertGreater(t3_ratio, t5_ratio)
        self.assertGreater(t5_ratio, normal_ratio)


class LiquidityHorizonTests(unittest.TestCase):
    def test_table_matches_second_transcription(self) -> None:
        engine = sorted((es.broad_risk_class(c).value, lh) for c, lh in es.LH_BY_CATEGORY.items())
        self.assertEqual(engine, sorted(TABLE_2_HORIZONS))
        self.assertEqual(len(es.LH_BY_CATEGORY), 26)
        self.assertTrue(set(es.LH_BY_CATEGORY.values()) <= set(es.LIQUIDITY_HORIZONS))

    def test_specified_pairs_and_currencies(self) -> None:
        self.assertEqual(len(es.SPECIFIED_FX_PAIRS), 23)
        self.assertEqual(len(set(es.SPECIFIED_FX_PAIRS)), 23)
        self.assertEqual(sum(p.startswith("USD/") for p in es.SPECIFIED_FX_PAIRS), 19)
        self.assertEqual(len(es.SPECIFIED_IR_CURRENCIES), 7)

    def test_maturity_cap_faq4(self) -> None:
        # MAR33.12 FAQ4: interest rate volatility (60 days) on an instrument maturing in 30 days gets 40 days.
        self.assertEqual(es.liquidity_horizon("interest rate: volatility", maturity_days=30), 40)
        self.assertEqual(es.liquidity_horizon("interest rate: volatility", maturity_days=20), 20)
        self.assertEqual(es.liquidity_horizon("interest rate: volatility", maturity_days=40), 40)
        self.assertEqual(es.liquidity_horizon("interest rate: volatility", maturity_days=21), 40)
        self.assertEqual(es.liquidity_horizon("interest rate: volatility", maturity_days=60), 60)
        self.assertEqual(es.liquidity_horizon("interest rate: volatility", maturity_days=400), 60)
        self.assertEqual(es.liquidity_horizon("credit spread: other types", maturity_days=5), 10)

    def test_desk_horizon_is_a_floor(self) -> None:
        self.assertEqual(es.liquidity_horizon("equity price (large cap)", desk_horizon=40), 40)
        with self.assertRaises(ValueError):
            es.liquidity_horizon("credit spread: corporate (HY)", desk_horizon=20)
        with self.assertRaises(ValueError):
            es.liquidity_horizon("equity price (large cap)", desk_horizon=30)
        with self.assertRaises(KeyError):
            es.liquidity_horizon("equity price")

    def test_index_horizon_faq5(self) -> None:
        # MAR33.12 FAQ5: a weighted average of 12 days maps to 20 days.
        self.assertEqual(es.index_liquidity_horizon([0.8, 0.2], [10, 20]), 20)
        self.assertEqual(es.index_liquidity_horizon([1.0, 1.0], [10, 10]), 10)
        self.assertEqual(es.index_liquidity_horizon([0.5, 0.5], [40, 60]), 60)

    def test_es_run_count_of_the_imcc_faq(self) -> None:
        # MAR33.15 FAQ1: "up to 63 daily ES calculations".
        # Nested subsets collapse to the distinct horizons present: 5 for the whole portfolio plus those of each class.
        per_class = {}
        for cls, lh in TABLE_2_HORIZONS:
            per_class.setdefault(cls, set()).add(lh)
        distinct = sum(len(v) for v in per_class.values())
        self.assertEqual(distinct, 16)
        self.assertEqual(3 * (len(es.LIQUIDITY_HORIZONS) + distinct), 63)
        engine_distinct = sum(len({lh for c, lh in es.LH_BY_CATEGORY.items() if es.broad_risk_class(c) is rc}) for rc in BroadRiskClass)
        self.assertEqual(engine_distinct, 16)


class CascadeTests(unittest.TestCase):
    CATEGORIES = (
        "interest rate: specified currencies",  # 10
        "equity price (small cap)",  # 20
        "credit spread: corporate (IG)",  # 40
        "credit spread: corporate (HY)",  # 60
        "credit spread: other types",  # 120
    )

    def factors(self):
        return tuple(es.make_risk_factor(f"rf{i}", c) for i, c in enumerate(self.CATEGORIES))

    def test_scaling_factors(self) -> None:
        expected = [1.0, 1.0, math.sqrt(2.0), math.sqrt(2.0), math.sqrt(6.0)]
        for a, b in zip(es.cascade_scaling_factors(), expected, strict=True):
            self.assertAlmostEqual(a, b, places=14)
        # The squared factors sum to the longest horizon over the base horizon: 1 + 1 + 2 + 2 + 6 = 12.
        self.assertAlmostEqual(sum(f * f for f in es.cascade_scaling_factors()), 120 / 10, places=12)

    def test_single_horizon_portfolios(self) -> None:
        # A factor of horizon LH appears in every level up to LH, so the cascade is ES x sqrt(LH / 10).
        for j, lh in enumerate(es.LIQUIDITY_HORIZONS):
            levels = [7.0 if k <= j else 0.0 for k in range(5)]
            self.assertAlmostEqual(es.cascade(levels).total, 7.0 * math.sqrt(lh / 10.0), places=12)

    def test_gaussian_cascade_equals_block_construction_exactly(self) -> None:
        # Direct construction: split 120 days into twelve independent 10-day blocks; factor i moves in
        # block b only while 10 x b <= LH_i. The variance of the total is the sum of block variances.
        sig = np.array([4.0, 3.0, 2.0, 5.0, 1.5])
        corr = np.array(
            [
                [1.0, 0.3, -0.2, 0.1, 0.0],
                [0.3, 1.0, 0.4, 0.2, 0.1],
                [-0.2, 0.4, 1.0, 0.5, 0.3],
                [0.1, 0.2, 0.5, 1.0, 0.6],
                [0.0, 0.1, 0.3, 0.6, 1.0],
            ]
        )
        cov = corr * np.outer(sig, sig)
        horizons = np.array([f.liquidity_horizon for f in self.factors()])
        self.assertEqual(list(horizons), [10, 20, 40, 60, 120])
        block_variance = 0.0
        for block in range(1, 13):
            alive = horizons >= 10 * block
            block_variance += float(cov[np.ix_(alive, alive)].sum())
        es_unit = N01.pdf(N01.inv_cdf(0.975)) / 0.025
        direct = es_unit * math.sqrt(block_variance)
        levels = [es_unit * math.sqrt(float(cov[np.ix_(horizons >= lh, horizons >= lh)].sum())) for lh in es.LIQUIDITY_HORIZONS]
        self.assertAlmostEqual(es.cascade(levels).total, direct, places=10)

    def test_independent_factors_scale_each_variance_by_its_horizon(self) -> None:
        sig = np.array([4.0, 3.0, 2.0, 5.0, 1.5])
        lhs = np.array([10, 20, 40, 60, 120])
        es_unit = N01.pdf(N01.inv_cdf(0.975)) / 0.025
        levels = [es_unit * math.sqrt(float((sig[lhs >= lh] ** 2).sum())) for lh in es.LIQUIDITY_HORIZONS]
        expected = es_unit * math.sqrt(float((sig**2 * lhs / 10.0).sum()))
        self.assertAlmostEqual(es.cascade(levels).total, expected, places=10)

    def test_engine_on_simulated_pnl_matches_block_simulation(self) -> None:
        # Route 1: the engine's cascade on a large simulated 10-day factor P&L sample.
        # Route 2: simulate the twelve blocks path by path and take the ES of the liquidated P&L.
        sig = np.array([4.0, 3.0, 2.0, 5.0, 1.5])
        chol = np.linalg.cholesky(
            np.array(
                [
                    [1.0, 0.3, -0.2, 0.1, 0.0],
                    [0.3, 1.0, 0.4, 0.2, 0.1],
                    [-0.2, 0.4, 1.0, 0.5, 0.3],
                    [0.1, 0.2, 0.5, 1.0, 0.6],
                    [0.0, 0.1, 0.3, 0.6, 1.0],
                ]
            )
        )
        factors = self.factors()
        horizons = np.array([f.liquidity_horizon for f in factors])
        rng = np.random.default_rng(17)
        n = 400_000
        ten_day = (rng.standard_normal((n, 5)) @ chol.T) * sig
        engine = es.liquidity_adjusted_es(FactorPnL(factors, ten_day))

        total = np.zeros(n)
        for block in range(1, 13):
            alive = horizons >= 10 * block
            moves = (rng.standard_normal((n, 5)) @ chol.T) * sig
            total += moves[:, alive].sum(axis=1)
        direct = es.expected_shortfall(total)
        se_direct = batch_standard_error(total, es.expected_shortfall)
        # The engine number is itself an estimate; allow for both errors (the level errors are of the same order).
        self.assertLess(abs(engine.total - direct), 4.0 * 2.0 * se_direct)
        self.assertLess(se_direct / direct, 0.005)
        # Level 1 is the plain 10-day ES of the whole portfolio.
        self.assertAlmostEqual(engine.levels[0], es.expected_shortfall(ten_day.sum(axis=1)), places=10)

    def test_levels_are_nested_subsets(self) -> None:
        factors = self.factors()
        pnl = np.zeros((40, 5))
        pnl[0] = [-10.0, -20.0, -30.0, -40.0, -50.0]  # one bad scenario; 97.5% of 40 gives m = 1
        result = es.liquidity_adjusted_es(FactorPnL(factors, pnl))
        self.assertEqual(result.levels, (150.0, 140.0, 120.0, 90.0, 50.0))
        by_hand = math.sqrt(150.0**2 + 140.0**2 + 2 * 120.0**2 + 2 * 90.0**2 + 6 * 50.0**2)
        self.assertAlmostEqual(result.total, by_hand, places=10)

    def test_full_revaluation_entry_point_agrees_for_linear_pnl(self) -> None:
        factors = self.factors()
        rng = np.random.default_rng(18)
        pnl = rng.standard_normal((500, 5))
        fp = FactorPnL(factors, pnl)
        horizons = np.array([f.liquidity_horizon for f in factors])
        level_vectors = [pnl[:, horizons >= lh].sum(axis=1) for lh in es.LIQUIDITY_HORIZONS]
        self.assertAlmostEqual(es.cascade_from_level_pnl(level_vectors).total, es.liquidity_adjusted_es(fp).total, places=12)

    def test_cascade_rejects_bad_input(self) -> None:
        with self.assertRaises(ValueError):
            es.cascade([1.0, 2.0])
        with self.assertRaises(ValueError):
            es.cascade([1.0, -1.0, 0.0, 0.0, 0.0])


if __name__ == "__main__":
    unittest.main()
