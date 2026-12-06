"""Tests of the MAR22.14 Table 1 instrument helpers against the economic loss on default.

Oracle: the loss on default is computed directly as the value of the position now minus its value just after the
obligor defaults with recovery R = 1 - LGD, written from the payoff and not through MAR22.11.

Run: python 19-FRTB-Mastery/code/frtb_engine/tests/test_sa_drc_instruments.py
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from frtb_engine.sa import drc  # noqa: E402

CORP = "corporates"
LGD = {"SENIOR": 0.75, "NON_SENIOR": 1.0, "COVERED": 0.25}


class InstrumentHelpers(unittest.TestCase):
    def test_bond_long_and_short_equal_loss_on_default(self) -> None:
        for face in (10e6, -10e6):
            for price in (0.80, 0.94, 1.03):
                for seniority, lgd in LGD.items():
                    p = drc.bond_position("D", "b", "X", CORP, "BBB", seniority, face, price, 5.0)
                    loss = face * price - face * (1.0 - lgd)  # value now minus recovery value
                    expected = max(loss, 0.0) if face > 0 else min(loss, 0.0)
                    self.assertAlmostEqual(drc.gross_jtd(p), expected, places=4)

    def test_cds_seller_and_buyer(self) -> None:
        # Seller of protection on 10m with MtM -0.4m (spreads widened): pays 7.5m at default and loses -0.4m -> loss 7.1m.
        sold = drc.cds_position("D", "c1", "X", CORP, "BBB", "SENIOR", 10e6, -0.4e6, 5.0, protection_sold=True)
        self.assertAlmostEqual(drc.gross_jtd(sold), 0.75 * 10e6 + (-0.4e6), places=4)
        # Buyer with MtM +0.4m: receives 7.5m, gives up the 0.4m asset -> gain 7.1m -> JTD -7.1m.
        bought = drc.cds_position("D", "c2", "X", CORP, "BBB", "SENIOR", 10e6, 0.4e6, 5.0, protection_sold=False)
        self.assertAlmostEqual(drc.gross_jtd(bought), -(0.75 * 10e6 - 0.4e6), places=4)
        with self.assertRaisesRegex(ValueError, "unsigned"):
            drc.cds_position("D", "c3", "X", CORP, "BBB", "SENIOR", -1.0, 0.0, 5.0, protection_sold=True)

    def test_bond_options(self) -> None:
        face, strike, premium = 10e6, 0.95, 0.2e6
        recovery_value = face * (1.0 - 0.75)
        # Sold put: at default the bank pays strike x face for a bond worth R x face, and its -premium liability goes.
        sold_put = drc.bond_option_position("D", "p1", "X", CORP, "BBB", "SENIOR", "PUT", False, face, strike, premium, 1.0)
        loss = (strike * face - recovery_value) - premium
        self.assertAlmostEqual(drc.gross_jtd(sold_put), loss, places=4)
        bought_put = drc.bond_option_position("D", "p2", "X", CORP, "BBB", "SENIOR", "PUT", True, face, strike, premium, 1.0)
        self.assertAlmostEqual(drc.gross_jtd(bought_put), -loss, places=4)
        bought_call = drc.bond_option_position("D", "c1", "X", CORP, "BBB", "SENIOR", "CALL", True, face, 1.0, premium, 1.0)
        self.assertAlmostEqual(drc.gross_jtd(bought_call), premium, places=6)
        sold_call = drc.bond_option_position("D", "c2", "X", CORP, "BBB", "SENIOR", "CALL", False, face, 1.0, premium, 1.0)
        self.assertAlmostEqual(drc.gross_jtd(sold_call), -premium, places=6)
        # A sold put that is deep out of the money with a low strike: lower strike, lower JTD (MAR22.14 Table 1 note).
        low = drc.bond_option_position("D", "p3", "X", CORP, "BBB", "SENIOR", "PUT", False, face, 0.30, 0.01e6, 1.0)
        self.assertLess(drc.gross_jtd(low), drc.gross_jtd(sold_put))
        self.assertAlmostEqual(drc.gross_jtd(low), max(0.30 * face - recovery_value - 0.01e6, 0.0), places=4)
        with self.assertRaisesRegex(ValueError, "PUT or CALL"):
            drc.bond_option_position("D", "x", "X", CORP, "BBB", "SENIOR", "STRADDLE", True, face, 1.0, 0.0, 1.0)

    def test_default_revaluation(self) -> None:
        # Bought equity call worth 1.2m: the stock goes to zero, the call to zero -> loss 1.2m, long.
        call = drc.default_revaluation_position("D", "eq-c", "X", CORP, "BB", "EQUITY", 1.2e6, 0.0, 0.25)
        self.assertTrue(call.is_long)
        self.assertAlmostEqual(drc.gross_jtd(call), 1.2e6, places=6)
        # Bought put worth 0.5m that pays a discounted strike of 9.8m at default -> gain 9.3m, short.
        put = drc.default_revaluation_position("D", "eq-p", "X", CORP, "BB", "EQUITY", 0.5e6, 9.8e6, 0.25)
        self.assertFalse(put.is_long)
        self.assertAlmostEqual(drc.gross_jtd(put), -9.3e6, places=6)
        with self.assertRaisesRegex(ValueError, "no default exposure"):
            drc.default_revaluation_position("D", "z", "X", CORP, "BB", "EQUITY", 1.0, 1.0, 1.0)


if __name__ == "__main__":
    unittest.main(verbosity=1)
