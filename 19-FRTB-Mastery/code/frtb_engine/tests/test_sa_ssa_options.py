"""Tests of the MAR40 specific risk table, the equity index add-on and the option methods.

Run: python 19-FRTB-Mastery/code/frtb_engine/tests/test_sa_ssa_options.py
"""

from __future__ import annotations

import sys
import unittest
from fractions import Fraction
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from frtb_engine.sa import ssa  # noqa: E402


class SpecificRisk(unittest.TestCase):
    def test_table_1(self) -> None:
        self.assertEqual(ssa.specific_risk_weight("GOVERNMENT", "AAA_TO_AA-", 10.0), 0.0)
        self.assertEqual(ssa.specific_risk_weight("GOVERNMENT", "A+_TO_BBB-", 0.5), 0.0025)  # 6 months or less
        self.assertEqual(ssa.specific_risk_weight("GOVERNMENT", "A+_TO_BBB-", 0.51), 0.0100)
        self.assertEqual(ssa.specific_risk_weight("QUALIFYING", "", 2.0), 0.0100)  # up to and including 24 months
        self.assertEqual(ssa.specific_risk_weight("QUALIFYING", "", 2.01), 0.0160)
        self.assertEqual(ssa.specific_risk_weight("GOVERNMENT", "BELOW_B-", 1.0), 0.12)
        self.assertEqual(ssa.specific_risk_weight("OTHER", "UNRATED", 1.0), 0.08)
        self.assertEqual(ssa.specific_risk_weight("OTHER", "BELOW_BB-", 1.0), 0.12)
        with self.assertRaises(ValueError):
            ssa.specific_risk_weight("OTHER", "AAA_TO_AA-", 1.0)
        self.assertAlmostEqual(ssa.interest_rate_specific_risk([(100.0, 0.016), (-50.0, 0.08)]), 1.6 + 4.0, places=12)

    def test_index_addon(self) -> None:
        self.assertAlmostEqual(ssa.equity_index_addon([50.0, -20.0]), 0.02 * 70, places=12)


class Options(unittest.TestCase):
    def test_mar40_76_example(self) -> None:
        # 100 shares at USD 10 with a put struck at USD 11: 1,000 x 16% - (11 - 10) x 100 = 60.
        self.assertAlmostEqual(ssa.option_simplified_hedged(1000.0, 0.16, (11.0 - 10.0) * 100), 60.0, places=12)
        self.assertEqual(ssa.option_simplified_hedged(1000.0, 0.16, 500.0), 0.0)  # bounded at zero
        self.assertEqual(ssa.option_simplified_naked(1000.0, 0.16, 35.0), 35.0)
        self.assertEqual(ssa.option_simplified_naked(1000.0, 0.16, 400.0), 160.0)

    def test_delta_plus_gamma_vega(self) -> None:
        # Underlying A: a short option (gamma -0.02, VU 8) and a long one (gamma +0.005, VU 8): net impact
        # 1/2 x (-0.015) x 64 = -0.48 -> charge 0.48. Underlying B: net positive gamma -> no charge.
        # Vega: A has vegas -40 and +10 -> |25% x -30| = 7.5; B has +4 -> 1.0.
        book = {"A": [(-0.02, 8.0, -40.0), (0.005, 8.0, 10.0)], "B": [(0.01, 2.0, 4.0)]}
        gamma, vega = ssa.delta_plus_gamma_vega(book)
        self.assertAlmostEqual(gamma, float(Fraction(1, 2) * Fraction(15, 1000) * 64), places=12)
        self.assertAlmostEqual(vega, 7.5 + 1.0, places=12)
        self.assertEqual(ssa.gamma_impact(-0.02, 8.0), 0.5 * -0.02 * 64)


if __name__ == "__main__":
    unittest.main(verbosity=1)
