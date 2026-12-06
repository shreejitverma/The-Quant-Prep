"""Independent-oracle tests of the standardised default risk capital requirement (MAR22).

Run: python 19-FRTB-Mastery/code/frtb_engine/tests/test_sa_drc.py
"""

from __future__ import annotations

import random
import sys
import unittest
from fractions import Fraction
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from frtb_engine.sa import drc  # noqa: E402
from frtb_engine.sa.drc import DrcPosition, SecDrcPosition  # noqa: E402

CORP = "corporates"


def pos(
    obligor: str, rating: str, seniority: str, notional: float, pnl: float = 0.0, maturity: float = 1.0, bucket: str = CORP, **kw
) -> DrcPosition:
    return DrcPosition("D1", f"{obligor}-{seniority}-{notional}", obligor, bucket, rating, seniority, notional, pnl, maturity, **kw)


class GrossJtd(unittest.TestCase):
    def test_formula_by_hand(self) -> None:
        # Long senior bond, face 10m, marked at 9.4m: JTD = max(0.75 x 10 - 0.6, 0) = 6.9m.
        self.assertAlmostEqual(drc.gross_jtd(pos("A", "BBB", "SENIOR", 10e6, -0.6e6)), 6.9e6, places=6)
        # Short the same bond: notional -10m, P&L +0.6m: JTD = min(-7.5 + 0.6, 0) = -6.9m.
        self.assertAlmostEqual(drc.gross_jtd(pos("A", "BBB", "SENIOR", -10e6, 0.6e6)), -6.9e6, places=6)
        # Equity: LGD 100%. Covered bond: LGD 25%.
        self.assertAlmostEqual(drc.gross_jtd(pos("A", "BBB", "EQUITY", 4e6)), 4e6, places=6)
        self.assertAlmostEqual(drc.gross_jtd(pos("A", "AA", "COVERED", 8e6)), 2e6, places=6)
        # A long position already written down below its recovery value has no JTD left: max(7.5 - 9, 0) = 0.
        self.assertEqual(drc.gross_jtd(pos("A", "CCC", "SENIOR", 10e6, -9e6)), 0.0)
        # Bought call on a bond (MAR22.14(2)(c)): notional 0, the loss is the option's value.
        call = pos("A", "BBB", "SENIOR", 0.0, 0.3e6, direction="LONG")
        self.assertAlmostEqual(drc.gross_jtd(call), 0.3e6, places=6)
        # MAR22.12(4): no LGD multiplication when the payoff is not linked to recovery.
        self.assertAlmostEqual(drc.gross_jtd(pos("A", "BBB", "SENIOR", 10e6, lgd=1.0)), 10e6, places=6)

    def test_maturity_weight(self) -> None:
        self.assertEqual(drc.maturity_weight(0.5), 0.5)
        self.assertEqual(drc.maturity_weight(1 / 12), 0.25)  # floored at three months (MAR22.18)
        self.assertEqual(drc.maturity_weight(0.25), 0.25)
        self.assertEqual(drc.maturity_weight(1.0), 1.0)
        self.assertEqual(drc.maturity_weight(7.0), 1.0)  # no scaling at one year or more (MAR22.15)

    def test_faq_example_equity_future_hedge_nets_to_zero(self) -> None:
        # FAQ1 to MAR22.16: a 1-month index future short 10m against cash equity long 10m held at a 3-month maturity:
        # 1/4 x 10 - 1/4 x 10 = 0.
        book = [pos("IDX", "A", "EQUITY", 10e6, maturity=0.25), pos("IDX", "A", "EQUITY", -10e6, maturity=1 / 12)]
        self.assertEqual(drc.net_jtd_non_securitisation(book), [])

    def test_validation(self) -> None:
        with self.assertRaisesRegex(ValueError, "unknown DRC bucket"):
            pos("A", "BBB", "SENIOR", 1.0, bucket="banks")
        with self.assertRaisesRegex(ValueError, "credit quality"):
            pos("A", "BBB+", "SENIOR", 1.0)
        with self.assertRaisesRegex(ValueError, "seniority"):
            pos("A", "BBB", "JUNIOR", 1.0)
        with self.assertRaisesRegex(ValueError, "explicit direction"):
            pos("A", "BBB", "SENIOR", 0.0, 1.0)
        with self.assertRaisesRegex(ValueError, "wrong sign convention"):
            pos("A", "BBB", "SENIOR", -1.0, direction="LONG")
        with self.assertRaisesRegex(ValueError, "inconsistent"):
            drc.net_jtd_non_securitisation([pos("A", "BBB", "SENIOR", 1.0), pos("A", "BB", "SENIOR", 2.0)])


def max_offset_by_cut(longs: dict[int, Fraction], shorts: dict[int, Fraction]) -> Fraction:
    """Oracle for MAR22.19(1): the largest total offset is a transport problem whose minimum cut has a closed form.

    A short of rank s may offset a long of rank l only if s >= l. For any threshold t, longs with rank > t can only be
    served by shorts with rank > t, so the offset is at most L(rank <= t) + S(rank > t); the maximum is the minimum over t.
    """
    ranks = sorted(set(longs) | set(shorts))
    best = None
    for t in [min(ranks) - 1, *ranks]:
        bound = sum((v for r, v in longs.items() if r <= t), Fraction(0)) + sum((v for r, v in shorts.items() if r > t), Fraction(0))
        best = bound if best is None else min(best, bound)
    return best


class Offsetting(unittest.TestCase):
    def test_seniority_rule_by_hand(self) -> None:
        # Short equity may offset a long bond; a short bond may not offset long equity (MAR22.19(1)).
        book = [pos("A", "BBB", "SENIOR", 10e6), pos("A", "BBB", "EQUITY", -3e6)]
        net = drc.net_jtd_non_securitisation(book)
        self.assertEqual(len(net), 1)
        self.assertAlmostEqual(net[0].net_jtd, 7.5e6 - 3e6, places=6)
        book = [pos("A", "BBB", "EQUITY", 3e6), pos("A", "BBB", "SENIOR", -10e6)]
        net = drc.net_jtd_non_securitisation(book)
        self.assertEqual(sorted(round(p.net_jtd) for p in net), [-7_500_000, 3_000_000])

    def test_maturity_scaled_short_hedge(self) -> None:
        # MAR22.19(3)(b): a three-month short against a long of more than one year offsets only a quarter of its size.
        book = [pos("A", "BBB", "SENIOR", 10e6, maturity=5.0), pos("A", "BBB", "SENIOR", -10e6, maturity=0.25)]
        net = drc.net_jtd_non_securitisation(book)
        self.assertAlmostEqual(net[0].net_jtd, 7.5e6 - 0.25 * 7.5e6, places=6)

    def test_greedy_matches_the_min_cut_oracle(self) -> None:
        rng = random.Random(22)
        for _ in range(400):
            longs = {r: Fraction(rng.randrange(0, 9)) for r in range(4) if rng.random() < 0.7}
            shorts = {r: Fraction(rng.randrange(0, 9)) for r in range(4) if rng.random() < 0.7}
            if not longs and not shorts:
                continue
            net_long, net_short = drc.offset_by_seniority({r: float(v) for r, v in longs.items()}, {r: float(v) for r, v in shorts.items()})
            best = max_offset_by_cut(longs, shorts)
            self.assertEqual(Fraction(net_long), sum(longs.values(), Fraction(0)) - best)
            self.assertEqual(Fraction(net_short), sum(shorts.values(), Fraction(0)) - best)


class NonSecuritisation(unittest.TestCase):
    def test_bucket_by_hand_with_exact_fractions(self) -> None:
        # Hypothetical corporates book, all one-year senior bonds at par, in millions:
        # long 20 A-rated ALPHA, long 8 BB-rated BETA, short 12 BBB-rated GAMMA, short 4 B-rated DELTA.
        book = [
            pos("ALPHA", "A", "SENIOR", 20e6),
            pos("BETA", "BB", "SENIOR", 8e6),
            pos("GAMMA", "BBB", "SENIOR", -12e6),
            pos("DELTA", "B", "SENIOR", -4e6),
        ]
        result = drc.drc_non_securitisation(book)
        b = result.bucket(CORP)
        lgd = Fraction(3, 4)
        net_long, net_short = lgd * 28, lgd * 16
        hbr = net_long / (net_long + net_short)
        self.assertEqual(hbr, Fraction(7, 11))
        w_long = Fraction(3, 100) * lgd * 20 + Fraction(15, 100) * lgd * 8
        w_short = Fraction(6, 100) * lgd * 12 + Fraction(30, 100) * lgd * 4
        expected = w_long - hbr * w_short
        self.assertAlmostEqual(b.hbr, float(hbr), places=15)
        self.assertAlmostEqual(b.net_long, float(net_long) * 1e6, places=6)
        self.assertAlmostEqual(b.net_short, float(net_short) * 1e6, places=6)
        self.assertAlmostEqual(result.capital, float(expected) * 1e6, places=6)
        self.assertAlmostEqual(float(expected), 0.43363636363636, places=12)

    def test_floor_and_no_cross_bucket_hedging(self) -> None:
        # A short-only bucket is floored at zero and cannot reduce another bucket (MAR22.25, MAR22.26).
        book = [pos("CORPX", "BB", "SENIOR", 10e6), pos("SOVY", "BB", "SENIOR", -10e6, bucket="sovereigns")]
        result = drc.drc_non_securitisation(book)
        self.assertEqual(result.bucket("sovereigns").capital, 0.0)
        self.assertEqual(result.bucket("sovereigns").hbr, 0.0)
        self.assertAlmostEqual(result.capital, 0.15 * 7.5e6, places=6)

    def test_sovereign_zero_weight_override(self) -> None:
        book = [pos("UST", "AA", "SENIOR", 50e6, bucket="sovereigns", risk_weight=0.0)]
        self.assertEqual(drc.drc_non_securitisation(book).capital, 0.0)  # MAR22.7 national discretion

    def test_long_only_bucket_is_the_weighted_sum(self) -> None:
        rng = random.Random(5)
        ratings = ["AAA", "AA", "A", "BBB", "BB", "B", "CCC", "UNRATED", "DEFAULTED"]
        weights = [0.005, 0.02, 0.03, 0.06, 0.15, 0.30, 0.50, 0.15, 1.0]
        book, expected = [], 0.0
        for i in range(30):
            k = rng.randrange(9)
            notional = rng.uniform(1e6, 9e6)
            book.append(pos(f"N{i}", ratings[k], "NON_SENIOR", notional))
            expected += weights[k] * notional
        result = drc.drc_non_securitisation(book)
        self.assertEqual(result.bucket(CORP).hbr, 1.0)
        self.assertAlmostEqual(result.capital, expected, delta=1e-9 * expected)


class Securitisation(unittest.TestCase):
    def test_non_ctp_by_hand(self) -> None:
        bucket = "residential MBS / Europe"
        book = [
            SecDrcPosition("D", "t1", bucket, "POOL1-A", 30e6, 0.02),
            SecDrcPosition("D", "t2", bucket, "POOL1-A", -10e6, 0.02),  # same tranche: offsets
            SecDrcPosition("D", "t3", bucket, "POOL1-B", -8e6, 0.05),  # different tranche of the same pool: no offset (MAR22.29(2))
            SecDrcPosition("D", "t4", "corporates", "CLO9-M", 5e6, 0.10, 0.5),  # six months: half weight
        ]
        result = drc.drc_securitisation_non_ctp(book)
        # Net long 20m at 2%, net short 8m at 5%: HBR = 20 / 28; 400,000 - (5 / 7) x 400,000 = 800,000 / 7.
        self.assertAlmostEqual(result.bucket(bucket).hbr, 5.0 / 7.0, places=15)
        self.assertAlmostEqual(result.bucket(bucket).capital, 800_000.0 / 7.0, places=6)
        self.assertAlmostEqual(result.bucket("corporates").capital, 0.10 * 2.5e6, places=6)
        with self.assertRaisesRegex(ValueError, "unknown securitisation"):
            drc.drc_securitisation_non_ctp([SecDrcPosition("D", "t", "RMBS", "k", 1.0, 0.1)])
        with self.assertRaisesRegex(ValueError, r"\[0, 1\]"):
            SecDrcPosition("D", "t", bucket, "k", 1.0, 12.5)

    def test_ctp_text_example(self) -> None:
        # MAR22.45: an index bucket at +100 and another at -100 give 100 - 0.5 x 100 = 50.
        # Build it: bucket A long 100 at RW 100%; bucket B short with HBR_ctp x RW x |short| = 100.
        # HBR_ctp = 100 / (100 + 400) = 0.2, so a short of 400 at RW 125% would be needed; use RW 100% and short 500:
        # HBR_ctp = 100 / 600 = 1/6, DRC_B = -(1/6) x 500 = -83.33..., total = 100 - 0.5 x 83.33... = 58.33...
        book = [
            SecDrcPosition("D", "a", "CDX.NA.IG", "S40 0-3", 100.0, 1.0),
            SecDrcPosition("D", "b", "ITRAXX.EUR", "S41 3-6", -500.0, 1.0),
        ]
        result = drc.drc_securitisation_ctp(book)
        self.assertAlmostEqual(result.bucket("CDX.NA.IG").capital, 100.0, places=12)
        self.assertAlmostEqual(result.bucket("ITRAXX.EUR").capital, -500.0 / 6.0, places=12)
        self.assertAlmostEqual(result.capital, 100.0 - 0.5 * 500.0 / 6.0, places=12)
        # The aggregation rule alone, on the text's +100 / -100: max(100, 0) + 0.5 x min(-100, 0) = 50.
        self.assertEqual(max(max(100.0, 0.0) + 0.5 * min(100.0, 0.0) + max(-100.0, 0.0) + 0.5 * min(-100.0, 0.0), 0.0), 50.0)

    def test_ctp_total_is_floored_and_hbr_is_portfolio_wide(self) -> None:
        short_only = [SecDrcPosition("D", "a", "CDX.NA.HY", "S40 15-25", -50.0, 0.4)]
        result = drc.drc_securitisation_ctp(short_only)
        self.assertEqual(result.capital, 0.0)
        self.assertEqual(result.bucket("CDX.NA.HY").hbr, 0.0)
        # Within one index bucket with both sides, the CTP HBR still counts the other bucket's positions.
        book = [
            SecDrcPosition("D", "a", "X", "k1", 60.0, 0.5), SecDrcPosition("D", "b", "X", "k2", -20.0, 0.5),
            SecDrcPosition("D", "c", "Y", "k3", 40.0, 0.1), SecDrcPosition("D", "d", "Y", "k4", -80.0, 0.1),
        ]  # fmt: skip
        result = drc.drc_securitisation_ctp(book)
        hbr = Fraction(100, 200)
        x = Fraction(30) - hbr * Fraction(10)
        y = Fraction(4) - hbr * Fraction(8)
        self.assertEqual(result.bucket("X").hbr, 0.5)
        self.assertAlmostEqual(result.bucket("X").capital, float(x), places=12)
        self.assertAlmostEqual(result.bucket("Y").capital, float(y), places=12)
        self.assertAlmostEqual(result.capital, float(max(x, 0) + max(y, 0) + Fraction(1, 2) * (min(x, 0) + min(y, 0))), places=12)

    def test_total_is_a_simple_sum(self) -> None:
        ns = [pos("ALPHA", "A", "SENIOR", 20e6)]
        sec = [SecDrcPosition("D", "t", "corporates", "k", 5e6, 0.10)]
        ctp = [SecDrcPosition("D", "t", "CDX.NA.IG", "k", 2e6, 0.25)]
        total = drc.drc_capital(ns, sec, ctp)
        self.assertAlmostEqual(total.capital, 0.03 * 15e6 + 0.5e6 + 0.5e6, places=6)
        self.assertEqual(drc.drc_capital().capital, 0.0)


class InputValidation(unittest.TestCase):
    def test_non_finite_inputs_raise_instead_of_dropping_out(self) -> None:
        # A NaN maturity on the short hedge would fail both sign tests and leave the long unhedged.
        nan, inf = float("nan"), float("inf")
        for kw in ({"pnl": nan}, {"maturity": nan}, {"maturity": inf}):
            with self.assertRaisesRegex(ValueError, "finite"):
                pos("A", "A", "SENIOR", -1e8, **kw)
        with self.assertRaisesRegex(ValueError, "finite"):
            pos("A", "A", "SENIOR", nan, direction="LONG")
        for bad in (nan, -0.1, 1.5):
            with self.assertRaisesRegex(ValueError, "lgd override"):
                pos("A", "A", "SENIOR", 1e8, lgd=bad)
            with self.assertRaisesRegex(ValueError, "risk_weight override"):
                pos("A", "A", "SENIOR", 1e8, risk_weight=bad)
        for kw in ({"market_value": nan}, {"maturity_years": nan}):
            args = {"market_value": 1e6, "maturity_years": 1.0} | kw
            with self.assertRaisesRegex(ValueError, "finite"):
                SecDrcPosition("D", "t", "1", "k", args["market_value"], 0.1, args["maturity_years"])

    def test_boundary_overrides_accepted(self) -> None:
        # MAR22.12(4) LGD of 100% and the MAR22.7 sovereign zero weight sit on the edges of [0, 1].
        self.assertEqual(drc.gross_jtd(pos("A", "A", "SENIOR", 1e6, lgd=1.0)), 1e6)
        self.assertEqual(pos("A", "A", "SENIOR", 1e6, risk_weight=0.0).risk_weight, 0.0)


if __name__ == "__main__":
    unittest.main(verbosity=1)
