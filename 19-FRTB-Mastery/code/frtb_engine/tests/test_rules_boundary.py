"""Independent-oracle tests for frtb_engine.rules.boundary (RBC25, MAR11.3).

Oracles: closed-form run-off schedules, brute-force netting, and a finite-difference derivative of the
capital ratio for the structural FX position.
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from frtb_engine.rules import boundary as B  # noqa: E402


class SurchargeTest(unittest.TestCase):
    def test_floor_at_zero(self) -> None:
        self.assertEqual(B.reclassification_surcharge(10.0, 12.0), 0.0)
        self.assertEqual(B.reclassification_surcharge(12.0, 10.0), 2.0)

    def test_schedules(self) -> None:
        values = [100.0, 80.0, 25.0, 0.0]
        self.assertEqual(B.surcharge_schedule(8.0, values, "us_2026"), [8.0, 6.4, 2.0, 0.0])
        self.assertEqual(B.surcharge_schedule(8.0, values, "basel"), [8.0, 6.4, 2.0, 0.0])
        self.assertEqual(B.surcharge_schedule(8.0, values, "uk"), [8.0, 8.0, 8.0, 0.0])

    def test_value_increase_does_not_raise_surcharge(self) -> None:
        self.assertEqual(B.surcharge_schedule(8.0, [100.0, 120.0], "us_2026"), [8.0, 8.0])

    def test_bad_convention(self) -> None:
        with self.assertRaises(ValueError):
            B.surcharge_schedule(1.0, [1.0], "eu")


class NetShortTest(unittest.TestCase):
    def test_brute_force(self) -> None:
        exposures = {"A": 10.0, "B": 5.0, "C": 0.0}
        protection = {"A": 7.0, "B": 9.0, "D": 3.0}
        expected = {k: protection.get(k, 0.0) - exposures.get(k, 0.0) for k in set(exposures) | set(protection)}
        expected = {k: v for k, v in expected.items() if v > 0}
        self.assertEqual(B.net_short_positions(exposures, protection), expected)


class IrtTest(unittest.TestCase):
    def test_exact_match_in_aggregate(self) -> None:
        self.assertTrue(B.credit_irt_treatment(40.0, [25.0, 15.0]).recognised)
        t = B.credit_irt_treatment(40.0, [30.0])
        self.assertFalse(t.recognised or t.banking_book_hedged or t.trading_book_irt_leg_included)
        self.assertTrue(t.external_hedge_included)


class StructuralFxTest(unittest.TestCase):
    def test_ratio_derivative_vanishes(self) -> None:
        ratio, r_dom, r_for, s = 0.12, 50.0, 30.0, 1.3
        p = B.structural_fx_neutral_position(ratio, r_for)
        c_dom = ratio * (r_dom + r_for * s) - p * s

        def f(x: float) -> float:
            return (c_dom + p * x) / (r_dom + r_for * x)

        h = 1e-5
        self.assertAlmostEqual((f(s + h) - f(s - h)) / (2 * h), 0.0, places=10)
        self.assertAlmostEqual(f(2.0 * s), ratio, places=12)


if __name__ == "__main__":
    unittest.main()
