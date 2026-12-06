"""Tests of the residual risk add-on (MAR23) and the simplified standardised approach (MAR40).

Run: python 19-FRTB-Mastery/code/frtb_engine/tests/test_sa_rrao_ssa.py
"""

from __future__ import annotations

import sys
import unittest
from fractions import Fraction
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from frtb_engine.sa import ssa  # noqa: E402
from frtb_engine.sa.rrao import EXOTIC, OTHER, RraoPosition, rrao_capital  # noqa: E402


class Rrao(unittest.TestCase):
    def test_weights_and_exclusions(self) -> None:
        book = [
            RraoPosition("D", "longevity swap", EXOTIC, 50e6),  # 1.0%
            RraoPosition("D", "barrier option", OTHER, 200e6),  # 0.1%
            RraoPosition("D", "back-to-back barrier", OTHER, 300e6, back_to_back=True),  # excluded
            RraoPosition("D", "listed digital", OTHER, 80e6, listed_or_clearable=True),  # excluded for OTHER
            RraoPosition("D", "listed variance future", EXOTIC, 40e6, listed_or_clearable=True),  # still included for EXOTIC
            RraoPosition("D", "back-to-back weather", EXOTIC, 10e6, back_to_back=True),  # excluded
        ]
        result = rrao_capital(book)
        expected = Fraction(1, 100) * 50_000_000 + Fraction(1, 1000) * 200_000_000 + Fraction(1, 100) * 40_000_000
        self.assertAlmostEqual(result.capital, float(expected), places=6)
        self.assertEqual(expected, 1_100_000)
        self.assertEqual([bool(line.excluded) for line in result.lines], [False, False, True, True, False, True])
        self.assertEqual(rrao_capital([]).capital, 0.0)

    def test_no_netting_and_sign_convention(self) -> None:
        two = rrao_capital([RraoPosition("D", "a", OTHER, 100e6), RraoPosition("D", "b", OTHER, 100e6)])
        self.assertAlmostEqual(two.capital, 200_000.0, places=6)  # an offsetting pair that is not back-to-back still adds
        with self.assertRaisesRegex(ValueError, "wrong sign convention"):
            RraoPosition("D", "a", OTHER, -1.0)
        with self.assertRaisesRegex(ValueError, "kind"):
            RraoPosition("D", "a", "GAP", 1.0)
        for bad in (float("nan"), float("inf")):
            with self.assertRaisesRegex(ValueError, "finite"):
                RraoPosition("D", "a", OTHER, bad)


class Simplified(unittest.TestCase):
    def test_fx_shorthand_reproduces_mar40_table_9(self) -> None:
        # MAR40.61 Table 9: JPY +50, EUR +100, GBP +150, CAD -20, USD -180, gold -35 -> (300 + 35) x 8% = 26.8.
        net = {"JPY": 50.0, "EUR": 100.0, "GBP": 150.0, "CAD": -20.0, "USD": -180.0}
        self.assertEqual(ssa.fx_net_open_position(net, gold=-35.0), 335.0)
        self.assertAlmostEqual(ssa.fx_capital(net, gold=-35.0), 26.8, places=12)

    def test_equity(self) -> None:
        # One market, positions +100, -40, +10: specific 8% x 150, general 8% x 70.
        self.assertAlmostEqual(ssa.equity_capital({"US": [100.0, -40.0, 10.0]}), 0.08 * 150 + 0.08 * 70, places=12)
        # Two markets do not net in general market risk (MAR40.42: "an equity market").
        self.assertAlmostEqual(ssa.equity_capital({"US": [100.0], "JP": [-100.0]}), 2 * (8.0 + 8.0), places=12)

    def test_commodity_simplified(self) -> None:
        self.assertAlmostEqual(ssa.commodity_capital({"WTI": (120.0, 100.0)}), 0.15 * 20 + 0.03 * 220, places=12)
        with self.assertRaises(ValueError):
            ssa.commodity_capital({"WTI": (-1.0, 0.0)})

    def test_maturity_ladder_single_band(self) -> None:
        # MAR40.27 example scaled into the 5-7 year band (weight 3.25%): weighted long 100 and short 90
        # -> vertical disallowance 10% x 90 = 9, net 10.
        r = ssa.interest_rate_general_risk([(6.0, 100.0 / 0.0325), (6.0, -90.0 / 0.0325)])
        self.assertAlmostEqual(r.vertical, 9.0, places=9)
        self.assertAlmostEqual(r.net_position, 10.0, places=9)
        self.assertEqual((r.horizontal_within_zones, r.horizontal_between_zones), (0.0, 0.0))
        self.assertAlmostEqual(r.capital, 19.0, places=9)

    def test_maturity_must_be_finite_and_non_negative(self) -> None:
        # A negative maturity would otherwise land in the 0% band (MAR40.26 Table 4 starts at zero).
        for bad in (-2.0, float("nan"), float("inf")):
            with self.assertRaisesRegex(ValueError, "residual maturity"):
                ssa.interest_rate_general_risk([(bad, 1e9)])
            with self.assertRaisesRegex(ValueError, "residual maturity"):
                ssa.specific_risk_weight("QUALIFYING", residual_maturity_years=bad)
        self.assertEqual(ssa.interest_rate_general_risk([(0.0, 1e9)]).capital, 0.0)

    def test_maturity_ladder_zones_by_hand(self) -> None:
        # Weighted positions by band, hand-built: zone 1: +7 (6-12m at 0.70%); zone 2: -12.5 (1-2y at 1.25%) and +17.5 (2-3y at 1.75%);
        # zone 3: -37.5 (7-10y at 3.75%).
        positions = [(0.75, 1000.0), (1.5, -1000.0), (2.5, 1000.0), (8.0, -1000.0)]
        r = ssa.interest_rate_general_risk(positions)
        self.assertEqual(r.vertical, 0.0)
        within = 0.30 * 12.5  # zone 2: long 17.5 against short 12.5, matched 12.5 at 30%
        self.assertAlmostEqual(r.horizontal_within_zones, within, places=9)
        # Zone nets: z1 = +7, z2 = +5, z3 = -37.5. Zones 1 and 2 have the same sign: nothing to match.
        # Zones 2 and 3: matched 5 at 40%; zones 1 and 3: matched 7 at 100%. Residual net = -25.5.
        self.assertAlmostEqual(r.horizontal_between_zones, 0.40 * 5.0 + 1.00 * 7.0, places=9)
        self.assertAlmostEqual(r.net_position, 25.5, places=9)
        self.assertAlmostEqual(r.capital, within + 9.0 + 25.5, places=9)
        # Cross-check the net: it is the absolute sum of all weighted positions.
        self.assertAlmostEqual(r.net_position, abs(7.0 - 12.5 + 17.5 - 37.5), places=9)

    def test_scaling_factors(self) -> None:
        r = ssa.simplified_capital(interest_rate=100.0, equity=10.0, commodity=20.0, fx=26.8)
        expected = Fraction(13, 10) * 100 + Fraction(7, 2) * 10 + Fraction(19, 10) * 20 + Fraction(6, 5) * Fraction(268, 10)
        self.assertAlmostEqual(r.capital, float(expected), places=9)
        self.assertAlmostEqual(r.capital, 235.16, places=9)
        self.assertAlmostEqual(r.rwa, 12.5 * 235.16, places=9)
        with self.assertRaises(ValueError):
            ssa.simplified_capital(fx=-1.0)


if __name__ == "__main__":
    unittest.main(verbosity=1)
