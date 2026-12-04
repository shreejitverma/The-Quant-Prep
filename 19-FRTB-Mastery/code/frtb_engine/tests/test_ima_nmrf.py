"""Independent-oracle tests for frtb_engine.ima.nmrf (MAR33.16, MAR33.17).

Oracle for the aggregation: the third term of MAR33.17 is a quadratic form with a pairwise
correlation of rho squared, so it is recomputed from an explicit correlation matrix.
"""

from __future__ import annotations

import math
import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from frtb_engine.ima import nmrf  # noqa: E402
from frtb_engine.ima.nmrf import NmrfCharge, NmrfKind  # noqa: E402


class LiquidityHorizonTests(unittest.TestCase):
    def test_floor_of_20_days(self) -> None:
        self.assertEqual([nmrf.nmrf_liquidity_horizon(lh) for lh in (10, 20, 40, 60, 120)], [20, 20, 40, 60, 120])
        with self.assertRaises(ValueError):
            nmrf.nmrf_liquidity_horizon(30)


class AggregationTests(unittest.TestCase):
    def test_third_term_is_a_quadratic_form_with_correlation_rho_squared(self) -> None:
        rng = np.random.default_rng(41)
        for n in (1, 2, 5, 12):
            s = rng.uniform(0.5, 10.0, size=n)
            matrix = np.full((n, n), 0.6**2)
            np.fill_diagonal(matrix, 1.0)
            oracle = math.sqrt(float(s @ matrix @ s))
            self.assertAlmostEqual(nmrf.ses_aggregate_values([], [], list(s)).other, oracle, places=10)

    def test_hand_computed_example(self) -> None:
        # I = (3, 4) gives 5; J = (5, 12) gives 13; K = (10, 20): sqrt((0.6 x 30)^2 + 0.64 x 500) = sqrt(644).
        result = nmrf.ses_aggregate_values([3.0, 4.0], [5.0, 12.0], [10.0, 20.0])
        self.assertAlmostEqual(result.idiosyncratic_credit, 5.0, places=12)
        self.assertAlmostEqual(result.idiosyncratic_equity, 13.0, places=12)
        self.assertAlmostEqual(result.other, math.sqrt(644.0), places=12)
        self.assertAlmostEqual(result.total, 18.0 + math.sqrt(644.0), places=12)

    def test_bounds_of_the_third_term(self) -> None:
        s = [4.0, 7.0, 1.0, 9.0]
        zero_corr = math.sqrt(sum(x * x for x in s))
        self.assertAlmostEqual(nmrf.ses_aggregate_values([], [], s, rho=0.0).other, zero_corr, places=12)
        self.assertAlmostEqual(nmrf.ses_aggregate_values([], [], s, rho=1.0).other, sum(s), places=12)
        mid = nmrf.ses_aggregate_values([], [], s).other
        self.assertTrue(zero_corr < mid < sum(s))
        # One factor on its own is unaffected by the formula.
        self.assertAlmostEqual(nmrf.ses_aggregate_values([], [], [7.5]).other, 7.5, places=12)

    def test_typed_charges_route_to_the_right_term(self) -> None:
        charges = [
            NmrfCharge("issuer A idio spread", NmrfKind.IDIOSYNCRATIC_CREDIT, 3.0),
            NmrfCharge("issuer B idio spread", NmrfKind.IDIOSYNCRATIC_CREDIT, 4.0),
            NmrfCharge("stock C idio", NmrfKind.IDIOSYNCRATIC_EQUITY, 5.0),
            NmrfCharge("stock D idio", NmrfKind.IDIOSYNCRATIC_EQUITY, 12.0),
            NmrfCharge("30y inflation", NmrfKind.OTHER, 10.0),
            NmrfCharge("exotic vol point", NmrfKind.OTHER, 20.0),
        ]
        self.assertAlmostEqual(nmrf.ses_aggregate(charges).total, 18.0 + math.sqrt(644.0), places=12)

    def test_zero_correlation_bucket_is_cheaper_on_its_own(self) -> None:
        # The same charges cost more in the rho term than in a zero-correlation term: 0.36 pairwise against 0.
        s = [3.0, 4.0, 5.0, 12.0]
        zero = nmrf.ses_aggregate_values(s, [], []).total
        rho_term = nmrf.ses_aggregate_values([], [], s).total
        self.assertAlmostEqual(zero, math.sqrt(194.0), places=12)
        self.assertAlmostEqual(rho_term, math.sqrt(0.36 * 24.0**2 + 0.64 * 194.0), places=12)
        self.assertGreater(rho_term, zero)

    def test_the_three_terms_add_without_diversification(self) -> None:
        # The three square roots are summed, which is perfect correlation between the terms.
        # So a split book can cost more than the same charges pooled in the rho term:
        # 5 + 13 + sqrt(644) = 43.38 against sqrt(0.36 x 54^2 + 0.64 x 694) = 38.65.
        split = nmrf.ses_aggregate_values([3.0, 4.0], [5.0, 12.0], [10.0, 20.0]).total
        pooled = nmrf.ses_aggregate_values([], [], [3.0, 4.0, 5.0, 12.0, 10.0, 20.0]).total
        self.assertAlmostEqual(pooled, math.sqrt(0.36 * 54.0**2 + 0.64 * 694.0), places=12)
        self.assertGreater(split, pooled)
        self.assertLess(split, 3.0 + 4.0 + 5.0 + 12.0 + 10.0 + 20.0)  # still below the simple sum

    def test_many_idiosyncratic_names_diversify(self) -> None:
        # 100 equal idiosyncratic charges of 1 aggregate to sqrt(100) = 10, a tenth of their sum.
        result = nmrf.ses_aggregate_values([1.0] * 100, [], [])
        self.assertAlmostEqual(result.total, 10.0, places=12)
        # 100 equal non-idiosyncratic charges: sqrt(0.36 x 100^2 + 0.64 x 100) = sqrt(3664).
        self.assertAlmostEqual(nmrf.ses_aggregate_values([], [], [1.0] * 100).total, math.sqrt(3664.0), places=12)

    def test_negative_charge_rejected(self) -> None:
        with self.assertRaises(ValueError):
            nmrf.ses_aggregate_values([], [], [-1.0])
        with self.assertRaises(ValueError):
            NmrfCharge("x", NmrfKind.OTHER, -1.0)


class StressScenarioTests(unittest.TestCase):
    def test_scaling_to_the_nmrf_horizon(self) -> None:
        pnl = [0.0] * 39 + [-8.0]  # 40 scenarios, m = 1: the 10-day ES is 8
        self.assertAlmostEqual(nmrf.stress_scenario_capital(pnl, 10), 8.0 * math.sqrt(2.0), places=12)  # floored at 20 days
        self.assertAlmostEqual(nmrf.stress_scenario_capital(pnl, 20), 8.0 * math.sqrt(2.0), places=12)
        self.assertAlmostEqual(nmrf.stress_scenario_capital(pnl, 120), 8.0 * math.sqrt(12.0), places=12)

    def test_max_loss_fallback(self) -> None:
        self.assertEqual(nmrf.stress_scenario_capital([0.0, -1.0], 20, max_possible_loss=50.0), 50.0)

    def test_a_factor_that_only_gains_has_zero_capital(self) -> None:
        self.assertEqual(nmrf.stress_scenario_capital([1.0] * 40, 20), 0.0)


if __name__ == "__main__":
    unittest.main()
