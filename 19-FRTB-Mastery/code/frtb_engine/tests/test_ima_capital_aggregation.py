"""Independent-oracle tests for the aggregation helpers of frtb_engine.ima.capital.

Oracles: hand arithmetic in exact fractions, the worked table of RBC20.13, and an exhaustive
truth table for the desk zone rule written out from MAR32.19, MAR32.43 and MAR32.44.
"""

from __future__ import annotations

import sys
import unittest
from fractions import Fraction
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from frtb_engine.ima import capital as cap  # noqa: E402
from frtb_engine.ima.types import BroadRiskClass, Zone  # noqa: E402


class WeeklyRatioTests(unittest.TestCase):
    def test_ratio_form_equals_the_mar33_15_formula(self) -> None:
        by_class = {BroadRiskClass.INTEREST_RATE: 40.0, BroadRiskClass.CREDIT_SPREAD: 55.0, BroadRiskClass.EQUITY: 25.0}
        result = cap.imcc(80.0, by_class)
        self.assertEqual(Fraction(result.undiversified_ratio).limit_denominator(1000), Fraction(120, 80))
        # 0.5 x 80 + 0.5 x 120 = 100, and 80 x (0.5 + 0.5 x 1.5) = 100.
        self.assertAlmostEqual(result.total, 100.0, places=12)
        self.assertAlmostEqual(cap.imcc_from_weekly_ratio(80.0, result.undiversified_ratio), 100.0, places=12)

    def test_stale_ratio_moves_imcc_one_for_one_with_imcc_c(self) -> None:
        self.assertAlmostEqual(cap.imcc_from_weekly_ratio(90.0, 1.5), 90.0 * 1.25, places=12)
        self.assertAlmostEqual(cap.imcc_from_weekly_ratio(90.0, 1.0), 90.0, places=12)  # one risk class: no penalty
        self.assertAlmostEqual(cap.imcc_from_weekly_ratio(90.0, 1.5, rho=1.0), 90.0, places=12)
        with self.assertRaises(ValueError):
            cap.imcc_from_weekly_ratio(-1.0, 1.5)
        with self.assertRaises(ValueError):
            _ = cap.imcc(0.0, {}).undiversified_ratio


class DeskZoneRuleTests(unittest.TestCase):
    def test_full_truth_table(self) -> None:
        g, a, r = Zone.GREEN, Zone.AMBER, Zone.RED
        expected = {
            # (previous, PLA metrics, backtest passes): next zone
            (g, g, True): g,
            (g, a, True): a,
            (g, r, True): r,
            (a, g, True): g,  # MAR32.44(1): green metrics and a passed backtest end the amber status
            (a, a, True): a,
            (a, r, True): r,
            (r, g, True): g,  # MAR32.43(2): readmitted
            (r, a, True): r,  # MAR32.43(2): an amber outcome does not readmit a desk that is out
            (r, r, True): r,
        }
        for (previous, metrics, passes), outcome in expected.items():
            self.assertIs(cap.next_desk_zone(previous, metrics, passes), outcome)
        for previous in Zone:
            for metrics in Zone:
                self.assertIs(cap.next_desk_zone(previous, metrics, False), r)  # MAR32.19

    def test_path_dependence(self) -> None:
        # The same amber metrics give amber for a desk in the model and red for a desk that is out.
        self.assertIsNot(cap.next_desk_zone(Zone.GREEN, Zone.AMBER, True), cap.next_desk_zone(Zone.RED, Zone.AMBER, True))


class AggregateShapeTests(unittest.TestCase):
    def test_cap_and_add_back_properties(self) -> None:
        cheap = cap.aggregate_capital(c_a=60.0, drc=10.0, surcharge=5.0, c_u=30.0, sa_all_desks=150.0, sa_ga=130.0)
        self.assertEqual(cheap.uncapped, 105.0)
        self.assertFalse(cheap.cap_binds)
        self.assertEqual(cheap.add_back, 0.0)
        self.assertEqual(cheap.acr_total, 105.0)
        capped = cap.aggregate_capital(c_a=120.0, drc=20.0, surcharge=0.0, c_u=30.0, sa_all_desks=150.0, sa_ga=130.0)
        self.assertTrue(capped.cap_binds)
        self.assertEqual(capped.add_back, 10.0)
        self.assertEqual(capped.acr_total, 150.0 + 10.0)

    def test_acr_is_never_below_the_cheaper_of_the_two_routes(self) -> None:
        for ima in (20.0, 80.0, 130.0, 200.0):
            for c_u in (0.0, 30.0, 90.0):
                result = cap.aggregate_capital(c_a=ima, drc=0.0, surcharge=0.0, c_u=c_u, sa_all_desks=150.0, sa_ga=130.0)
                self.assertGreaterEqual(result.acr_total, min(ima + c_u, 150.0))
                # When the model costs more than the standardised approach for its own desks, the
                # requirement exceeds the all-standardised number: the cap never removes that excess.
                if ima > 130.0:
                    self.assertGreater(result.acr_total, min(result.uncapped, 150.0))

    def test_marginal_variant_against_hand_numbers(self) -> None:
        # SA all desks 150, SA of the modelled desks 130: the non-modelled desks add 20 at the margin.
        self.assertEqual(cap.marginal_sa_aggregate(70.0, 150.0, 130.0), 90.0)
        basel = cap.aggregate_capital(c_a=60.0, drc=10.0, surcharge=0.0, c_u=30.0, sa_all_desks=150.0, sa_ga=130.0)
        self.assertEqual(basel.acr_total - cap.marginal_sa_aggregate(70.0, 150.0, 130.0), 30.0 - 20.0)
        with self.assertRaises(ValueError):
            cap.marginal_sa_aggregate(-1.0, 150.0, 130.0)


class OutputFloorTests(unittest.TestCase):
    def test_rbc20_13_illustration(self) -> None:
        # RBC20.13 Table 1: pre-floor RWA 62 + 2 + 12 = 76, standardised RWA 124 + 4 + 12 = 140, floored RWA 101.5.
        pre_floor = 62 + 2 + 12
        standardised = 124 + 4 + 12
        self.assertEqual(Fraction(725, 1000) * standardised, Fraction(203, 2))
        self.assertEqual(cap.floored_rwa(pre_floor, standardised), 101.5)

    def test_floor_not_binding_and_validation(self) -> None:
        self.assertEqual(cap.floored_rwa(120.0, 140.0), 120.0)
        self.assertEqual(cap.floored_rwa(100.0, 140.0, floor=0.5), 100.0)
        with self.assertRaises(ValueError):
            cap.floored_rwa(-1.0, 140.0)
        with self.assertRaises(ValueError):
            cap.floored_rwa(1.0, 140.0, floor=1.5)
        for bad in ((100.0, float("nan")), (float("nan"), 100.0), (float("inf"), 100.0)):
            with self.assertRaises(ValueError):
                cap.floored_rwa(*bad)
        with self.assertRaises(ValueError):
            cap.marginal_sa_aggregate(float("nan"), 150.0, 130.0)
        with self.assertRaises(ValueError):
            cap.imcc_from_weekly_ratio(80.0, float("nan"))


if __name__ == "__main__":
    unittest.main()
