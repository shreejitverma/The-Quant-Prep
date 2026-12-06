"""Independent-oracle tests of BA-CVA and SA-CVA (MAR50).

Oracles: closed forms for one counterparty, a numerical integral for the supervisory discount factor, and an
explicit correlation matrix built from the MAR50 tables typed in here (not imported) for SA-CVA.

Run: python 19-FRTB-Mastery/code/frtb_engine/tests/test_cva_capital.py
"""

from __future__ import annotations

import math
import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from frtb_engine.cva import ba_cva as ba  # noqa: E402
from frtb_engine.cva.sa_cva import CvaSensitivity, class_capital, sa_cva_capital  # noqa: E402


def simpson_df(m: float, n: int = 2000) -> float:
    h = m / n
    s = sum((1 if i in (0, n) else 4 if i % 2 else 2) * math.exp(-0.05 * i * h) for i in range(n + 1))
    return s * h / 3 / m


class BaCva(unittest.TestCase):
    def test_discount_factor(self) -> None:
        for m in (0.5, 1.0, 5.0, 12.0):
            self.assertAlmostEqual(ba.supervisory_df(m), simpson_df(m), places=10)
        self.assertEqual(ba.supervisory_df(3.0, imm=True), 1.0)

    def test_single_counterparty_reduced_equals_scva(self) -> None:
        c = ba.Counterparty("A", "FINANCIALS", "IG")
        ns = [ba.NettingSet("A", 100e6, 5.0), ba.NettingSet("A", 50e6, 2.0)]
        r = ba.ba_cva([c], ns)
        expected = 0.05 / 1.4 * (5.0 * 100e6 * simpson_df(5.0) + 2.0 * 50e6 * simpson_df(2.0))
        self.assertAlmostEqual(r.scva["A"], expected, delta=1e-6 * expected)
        self.assertAlmostEqual(r.k_reduced, r.scva["A"], places=6)  # sqrt(0.25 S^2 + 0.75 S^2) = S
        self.assertAlmostEqual(r.capital_reduced, 0.65 * r.scva["A"], places=6)
        self.assertIsNone(r.capital_full)

    def test_two_counterparties_closed_form(self) -> None:
        cps = [ba.Counterparty("A", "FINANCIALS", "IG"), ba.Counterparty("B", "SOVEREIGN", "HY_NR")]
        r = ba.ba_cva(cps, [ba.NettingSet("A", 10e6, 1.0, imm=True), ba.NettingSet("B", 20e6, 1.0, imm=True)])
        sa, sb = 0.05 / 1.4 * 10e6, 0.02 / 1.4 * 20e6
        self.assertAlmostEqual(r.k_reduced, math.sqrt(0.25 * (sa + sb) ** 2 + 0.75 * (sa**2 + sb**2)), places=6)

    def test_perfect_direct_hedge_hits_the_beta_floor(self) -> None:
        c = ba.Counterparty("A", "TECHNOLOGY", "IG")
        ns = ba.NettingSet("A", 40e6, 3.0)
        r0 = ba.ba_cva([c], [ns])
        # A direct CDS whose RW x M x B x DF equals SCVA: same RW, same maturity, notional EAD / alpha.
        h = ba.SingleNameHedge("A", "DIRECT", "TECHNOLOGY", "IG", 40e6 / 1.4, 3.0)
        r = ba.ba_cva([c], [ns], [h])
        self.assertAlmostEqual(r.k_hedged, 0.0, delta=1e-6)
        self.assertAlmostEqual(r.capital_full, 0.65 * 0.25 * r0.k_reduced, places=6)

    def test_indirect_hedge_leaves_misalignment(self) -> None:
        c = ba.Counterparty("A", "TECHNOLOGY", "IG")
        ns = ba.NettingSet("A", 40e6, 3.0)
        h = ba.SingleNameHedge("A", "SECTOR_REGION", "TECHNOLOGY", "IG", 40e6 / 1.4, 3.0)
        r = ba.ba_cva([c], [ns], [h])
        s = r.scva["A"]
        w = s  # RW_h M_h B_h DF_h equals SCVA by construction
        net = s - 0.5 * w
        expected = math.sqrt((0.5 * net) ** 2 + 0.75 * net**2 + (1 - 0.25) * w**2)
        self.assertAlmostEqual(r.k_hedged, expected, places=6)
        self.assertGreater(r.k_hedged, 0.0)

    def test_hedges_must_be_bought_protection_with_positive_maturity(self) -> None:
        # Sold protection would raise SCVA_c - SNH_c and add HMA instead of hedging (MAR50.17, MAR50.18).
        for notional, maturity in ((-1e6, 3.0), (float("nan"), 3.0), (1e6, 0.0), (1e6, float("nan"))):
            with self.assertRaises(ValueError):
                ba.SingleNameHedge("A", "DIRECT", "TECHNOLOGY", "IG", notional, maturity)
            with self.assertRaises(ValueError):
                ba.IndexHedge(notional, maturity, 0.05)

    def test_index_risk_weight(self) -> None:
        self.assertAlmostEqual(ba.index_risk_weight([("FINANCIALS", "IG")] * 3), 0.7 * 0.05, places=12)
        self.assertAlmostEqual(ba.index_risk_weight([("FINANCIALS", "IG"), ("TECHNOLOGY", "HY_NR")]), 0.7 * (0.05 + 0.055) / 2, places=12)


def kb_oracle(ws: list[float], rho: np.ndarray, ws_hdg: list[float]) -> float:
    w = np.array(ws)
    return float(np.sqrt(w @ rho @ w + 0.01 * np.sum(np.array(ws_hdg) ** 2)))


class SaCva(unittest.TestCase):
    def test_multiplier_cannot_reduce_capital(self) -> None:
        sensitivities = [CvaSensitivity("FX", "DELTA", "EUR", cva=100.0)]
        for multiplier in (0.99, float("nan"), float("inf")):
            with self.subTest(multiplier=multiplier), self.assertRaises(ValueError):
                class_capital(sensitivities, "FX", "DELTA", multiplier=multiplier)
            with self.subTest(multiplier=multiplier), self.assertRaises(ValueError):
                sa_cva_capital([], multiplier=multiplier)
        self.assertAlmostEqual(sa_cva_capital(sensitivities, multiplier=1.5).capital, 16.5)

    def test_fx_perfect_hedge_keeps_the_disallowance(self) -> None:
        s = [CvaSensitivity("FX", "DELTA", "EUR", cva=100.0, hedge=100.0)]
        r = class_capital(s, "FX", "DELTA")
        self.assertAlmostEqual(r.capital, math.sqrt(0.01) * 0.11 * 100.0, places=12)  # = 1.1

    def test_ir_specified_currency_matrix(self) -> None:
        # USD tenors 1, 5, 30 and inflation; Table 3 weights and Table 4 correlations typed in here.
        cva = {"1": 1000.0, "5": -400.0, "30": 250.0, "INFLATION": 80.0}
        hdg = {"1": 300.0, "5": 0.0, "30": -50.0, "INFLATION": 0.0}
        rw = {"1": 0.0111, "5": 0.0074, "30": 0.0074, "INFLATION": 0.0111}
        order = ["1", "30", "5", "INFLATION"]  # the engine sorts factors as strings
        rho = np.array([[1, 0.31, 0.72, 0.40], [0.31, 1, 0.68, 0.40], [0.72, 0.68, 1, 0.40], [0.40, 0.40, 0.40, 1]])
        ws = [rw[k] * (cva[k] - hdg[k]) for k in order]
        wh = [rw[k] * hdg[k] for k in order]
        sens = [CvaSensitivity("IR", "DELTA", "USD", k, cva=cva[k], hedge=hdg[k]) for k in cva]
        r = class_capital(sens, "IR", "DELTA")
        self.assertAlmostEqual(r.capital, kb_oracle(ws, rho, wh), places=10)

    def test_ccs_rho_products_and_bucket_1_subsectors(self) -> None:
        # Bucket 2: names A and B (unrelated, both IG) at 1y and 5y; A also has a related name A2 rated HY_NR.
        s = [
            CvaSensitivity("CCS", "DELTA", "2", "1", "A", "IG", "GA", cva=10_000.0),
            CvaSensitivity("CCS", "DELTA", "2", "5", "A", "IG", "GA", cva=30_000.0, hedge=25_000.0),
            CvaSensitivity("CCS", "DELTA", "2", "5", "A2", "HY_NR", "GA", cva=5_000.0),
            CvaSensitivity("CCS", "DELTA", "2", "5", "B", "IG", "GB", cva=8_000.0),
        ]
        keys = [("A", "1"), ("A", "5"), ("A2", "5"), ("B", "5")]
        rw = [0.05, 0.05, 0.12, 0.05]
        net = [10_000.0, 5_000.0, 5_000.0, 8_000.0]
        hdg = [0.0, 25_000.0, 0.0, 0.0]
        rho = np.array(
            [
                [1, 0.9, 0.9 * 0.9 * 0.8, 0.9 * 0.5],
                [0.9, 1, 0.9 * 0.8, 0.5],
                [0.9 * 0.9 * 0.8, 0.9 * 0.8, 1, 0.5 * 0.8],
                [0.9 * 0.5, 0.5, 0.5 * 0.8, 1],
            ]
        )
        ws = [w * n for w, n in zip(rw, net, strict=True)]
        wh = [w * h for w, h in zip(rw, hdg, strict=True)]
        r = class_capital(s, "CCS", "DELTA")
        self.assertEqual(len(r.buckets), 1)
        self.assertEqual([k for k, _, _ in r.buckets[0].weighted], [f"{a}/{t}" for a, t in keys])
        self.assertAlmostEqual(r.capital, kb_oracle(ws, rho, wh), places=8)
        # 1a and 1b are one aggregation bucket with different risk weights.
        sov = [CvaSensitivity("CCS", "DELTA", "1a", "5", "S", "IG", cva=1e6), CvaSensitivity("CCS", "DELTA", "1b", "5", "M", "IG", cva=1e6)]
        r1 = class_capital(sov, "CCS", "DELTA")
        self.assertEqual([b.bucket for b in r1.buckets], ["1"])
        self.assertAlmostEqual(r1.capital, math.sqrt(5e3**2 + 1e4**2 + 2 * 0.5 * 5e3 * 1e4), places=6)

    def test_across_buckets_with_clipping(self) -> None:
        # Equity buckets 5 and 6: one factor each, so K_b = |WS_b| and S_b = WS_b; gamma 15%.
        s = [CvaSensitivity("EQ", "DELTA", "5", cva=1000.0), CvaSensitivity("EQ", "DELTA", "6", cva=-500.0)]
        r = class_capital(s, "EQ", "DELTA")
        a, b = 0.30 * 1000.0, 0.35 * -500.0
        self.assertAlmostEqual(r.capital, math.sqrt(a * a + b * b + 2 * 0.15 * a * b), places=9)
        # IR other currency: curve and inflation both 100 at rho 40% -> K_b = 1.58 x sqrt(2.8) < sum WS = 3.16, so S_b = K_b.
        o = [CvaSensitivity("IR", "DELTA", "NOK", "CURVE", cva=100.0), CvaSensitivity("IR", "DELTA", "NOK", "INFLATION", cva=100.0)]
        usd = [CvaSensitivity("IR", "DELTA", "USD", "5", cva=100.0)]
        r2 = class_capital(o + usd, "IR", "DELTA")
        kb_nok = 1.58 * math.sqrt(2.8)
        nok = next(x for x in r2.buckets if x.bucket == "NOK")
        self.assertAlmostEqual(nok.sb, kb_nok, places=12)
        self.assertAlmostEqual(r2.capital, math.sqrt(kb_nok**2 + 0.74**2 + 2 * 0.5 * kb_nok * 0.74), places=9)

    def test_reference_credit_gamma_halving_and_total(self) -> None:
        # Bucket 3 (IG financials) and bucket 10 (HY financials): same sector, different quality -> 100% / 2.
        s = [CvaSensitivity("RCS", "DELTA", "3", cva=200.0), CvaSensitivity("RCS", "DELTA", "10", cva=100.0)]
        r = class_capital(s, "RCS", "DELTA")
        a, b = 0.05 * 200.0, 0.12 * 100.0
        self.assertAlmostEqual(r.capital, math.sqrt(a * a + b * b + 2 * 0.5 * a * b), places=9)
        total = sa_cva_capital(s + [CvaSensitivity("FX", "VEGA", "EUR", cva=10.0)])
        self.assertAlmostEqual(total.capital, r.capital + 10.0, places=9)

    def test_validation(self) -> None:
        with self.assertRaisesRegex(ValueError, "no vega"):
            CvaSensitivity("CCS", "VEGA", "2", "5", "A", "IG")
        with self.assertRaisesRegex(ValueError, "tenor"):
            CvaSensitivity("CCS", "DELTA", "2", "7", "A", "IG")
        with self.assertRaisesRegex(ValueError, "reporting currency"):
            class_capital([CvaSensitivity("FX", "DELTA", "USD", cva=1.0)], "FX", "DELTA")
        with self.assertRaisesRegex(ValueError, "specified currency"):
            class_capital([CvaSensitivity("IR", "DELTA", "USD", "CURVE", cva=1.0)], "IR", "DELTA")


if __name__ == "__main__":
    unittest.main(verbosity=1)
