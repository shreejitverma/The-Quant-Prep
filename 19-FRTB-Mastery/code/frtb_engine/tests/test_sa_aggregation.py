"""Aggregation edge cases of the sensitivities-based method: scenarios, the alternative specification, invalid matrices.

Oracles: quadratic forms written out with plain loops from MAR21.4 to MAR21.7, exhaustive enumeration over sign
vectors, and hand-calculated two-factor cases. Nothing here calls the engine function it checks.

Run: python 19-FRTB-Mastery/code/frtb_engine/tests/test_sa_aggregation.py
"""

from __future__ import annotations

import math
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from frtb_engine.core import RiskClass, RiskMeasure, Scenario, Sensitivity  # noqa: E402
from frtb_engine.sa import params as P  # noqa: E402
from frtb_engine.sa.sbm import SbmConfig, SensitivityError, sbm_capital, sbm_capital_by_desk  # noqa: E402

D, V, C = RiskMeasure.DELTA, RiskMeasure.VEGA, RiskMeasure.CURVATURE
NO_SQRT2 = SbmConfig(girr_sqrt2=False, fx_sqrt2=False)


def sens(rc, m, bucket, qualifier, l1="", l2="", amount=0.0, up=0.0, down=0.0, desk="D1", trade="T") -> Sensitivity:
    return Sensitivity(desk, trade, rc, m, bucket, qualifier, l1, l2, amount, up, down)


def low(rho: float) -> float:
    return max(2.0 * rho - 1.0, 0.75 * rho)


def high(rho: float) -> float:
    return min(1.25 * rho, 1.0)


class FxVegaPairSpelling(unittest.TestCase):
    def test_both_spellings_of_one_pair_are_rejected(self) -> None:
        """EURUSD and USDEUR implied volatility is one risk factor (MAR21.14(2)): two spellings must not become two buckets.

        Before the fix the engine built two buckets joined by gamma = 60%, so an exactly offsetting position
        was charged sqrt(2 - 2 x 0.6) = 0.894 times the one-sided vega instead of netting to zero.
        """
        book = [
            sens(RiskClass.FX, V, "EURUSD", "EURUSD", "1", "", 1.0e6),
            sens(RiskClass.FX, V, "USDEUR", "USDEUR", "1", "", -1.0e6),
        ]
        with self.assertRaises(SensitivityError) as ctx:
            sbm_capital(book)
        self.assertIn("EURUSD", str(ctx.exception))
        self.assertIn("USDEUR", str(ctx.exception))

    def test_one_spelling_nets_and_distinct_pairs_still_aggregate(self) -> None:
        netted = [
            sens(RiskClass.FX, V, "EURUSD", "EURUSD", "1", "", 1.0e6),
            sens(RiskClass.FX, V, "EURUSD", "EURUSD", "1", "", -1.0e6),
        ]
        self.assertEqual(sbm_capital(netted).capital, 0.0)
        two = [
            sens(RiskClass.FX, V, "EURUSD", "EURUSD", "1", "", 1.0e6),
            sens(RiskClass.FX, V, "USDJPY", "USDJPY", "1", "", -1.0e6),
        ]
        medium = sbm_capital(two).scenario(Scenario.MEDIUM).total
        self.assertAlmostEqual(medium, 1.0e6 * math.sqrt(2.0 - 2.0 * 0.6), places=6)  # RW = 100%, gamma = 60%


class OnshoreOffshore(unittest.TestCase):
    """MAR21.14(4) and its FAQ2 (FX: no distinction), MAR21.8(1)(c) (GIRR: two curves), MAR21.45 (basis: optional simple sum)."""

    def test_fx_delta_of_an_offshore_variant_nets_with_the_onshore_currency(self) -> None:
        for variant, onshore in (("CNH", "CNY"), ("KRO", "KRW"), ("BRO", "BRL"), ("INO", "INR")):
            flat = [sens(RiskClass.FX, D, variant, variant, amount=1.0e6), sens(RiskClass.FX, D, onshore, onshore, amount=-1.0e6)]
            self.assertEqual(sbm_capital(flat).capital, 0.0, variant)
            alone = sbm_capital([sens(RiskClass.FX, D, variant, variant, amount=1.0e6)])
            same = sbm_capital([sens(RiskClass.FX, D, onshore, onshore, amount=1.0e6)])
            self.assertEqual(alone.capital, same.capital)
            self.assertEqual(alone.scenario(Scenario.MEDIUM).get(RiskClass.FX, D).buckets[0].bucket, onshore)
        self.assertAlmostEqual(sbm_capital([sens(RiskClass.FX, D, "CNH", "CNH", amount=1.0e6)]).capital, 0.15e6 / math.sqrt(2.0), places=6)

    def test_fx_curvature_and_vega_of_a_variant_share_the_onshore_bucket(self) -> None:
        curvature = [
            sens(RiskClass.FX, C, "CNH", "CNH", up=100.0, down=40.0),
            sens(RiskClass.FX, C, "CNY", "CNY", up=-100.0, down=-40.0),
        ]
        self.assertEqual(sbm_capital(curvature).capital, 0.0)
        vega = [
            sens(RiskClass.FX, V, "USDCNH", "USDCNH", "1", "", 1.0e6),
            sens(RiskClass.FX, V, "USDCNY", "USDCNY", "1", "", -1.0e6),
        ]
        self.assertEqual(sbm_capital(vega).capital, 0.0)
        reversed_pair = [
            sens(RiskClass.FX, V, "CNHUSD", "CNHUSD", "1", "", 1.0e6),
            sens(RiskClass.FX, V, "USDCNY", "USDCNY", "1", "", -1.0e6),
        ]
        with self.assertRaises(SensitivityError):
            sbm_capital(reversed_pair)

    def test_variant_of_the_reporting_currency_is_not_an_fx_factor(self) -> None:
        with self.assertRaises(SensitivityError):
            sbm_capital([sens(RiskClass.FX, D, "CNH", "CNH", amount=1.0)], SbmConfig(reporting_currency="CNY"))

    def test_girr_bucket_must_be_the_currency_not_a_variant_code(self) -> None:
        """Onshore and offshore curves are two curves of one currency bucket (MAR21.8(1)(c)), correlated at 99.9%, not two buckets."""
        with self.assertRaises(SensitivityError) as ctx:
            sbm_capital([sens(RiskClass.GIRR, D, "CNH", "CNH", "5", "OIS", 1.0)])
        self.assertIn("CNY", str(ctx.exception))
        book = [
            sens(RiskClass.GIRR, D, "CNY", "CNY", "5", "OIS", 1.0e6),
            sens(RiskClass.GIRR, D, "CNY", "CNY", "5", "OIS-OFFSHORE", -1.0e6),
        ]
        rw = 0.011  # MAR21.42 Table 1, 5-year tenor; CNY is not a specified currency for a USD reporter
        self.assertAlmostEqual(sbm_capital(book).scenario(Scenario.MEDIUM).total, rw * 1.0e6 * math.sqrt(2.0 - 2.0 * 0.999), places=6)

    def test_cross_currency_basis_simple_sum_is_an_explicit_option(self) -> None:
        rw = 0.016  # MAR21.43
        for offshore_amount in (1.0e6, -1.0e6):
            book = [
                sens(RiskClass.GIRR, D, "INR", "INR", "", "XCCY:ONSHORE", 1.0e6),
                sens(RiskClass.GIRR, D, "INR", "INR", "", "XCCY:OFFSHORE", offshore_amount),
            ]
            default = sbm_capital(book).scenario(Scenario.MEDIUM).total
            summed = sbm_capital(book, SbmConfig(girr_xccy_simple_sum=True)).scenario(Scenario.MEDIUM).total
            self.assertAlmostEqual(default, rw * 1.0e6 * math.sqrt(2.0), places=6)  # MAR21.49: 0% between two basis curves
            self.assertAlmostEqual(summed, rw * abs(1.0e6 + offshore_amount), places=6)  # MAR21.45: simple sum
        # The option leaves yield and inflation curves alone.
        other = [
            sens(RiskClass.GIRR, D, "INR", "INR", "5", "OIS", 1.0e6),
            sens(RiskClass.GIRR, D, "INR", "INR", "", "INFLATION:CPI", 1.0e6),
        ]
        self.assertEqual(sbm_capital(other).capital, sbm_capital(other, SbmConfig(girr_xccy_simple_sum=True)).capital)


class Scenarios(unittest.TestCase):
    def test_hedged_pair_binds_low_and_directional_pair_binds_high(self) -> None:
        """Two equity names in bucket 5 (rho = 25%, RW = 30%), by hand in the three scenarios."""
        rw, rho = 0.30, 0.25
        for b_amount, expected in ((-1.0e6, Scenario.LOW), (1.0e6, Scenario.HIGH)):
            book = [
                sens(RiskClass.EQUITY, D, "5", "A", "", "SPOT", 1.0e6),
                sens(RiskClass.EQUITY, D, "5", "B", "", "SPOT", b_amount),
            ]
            res = sbm_capital(book)
            self.assertIs(res.binding, expected)
            ws_a, ws_b = rw * 1.0e6, rw * b_amount
            for scenario, r in ((Scenario.MEDIUM, rho), (Scenario.HIGH, high(rho)), (Scenario.LOW, low(rho))):
                hand = math.sqrt(ws_a**2 + ws_b**2 + 2.0 * r * ws_a * ws_b)
                self.assertAlmostEqual(res.scenario(scenario).total, hand, places=6)

    def test_maximum_is_taken_on_the_portfolio_total_not_per_risk_class(self) -> None:
        """MAR21.7: sum the classes inside each scenario, then take the largest sum."""
        book = [
            sens(RiskClass.EQUITY, D, "5", "A", "", "SPOT", 1.0e6),
            sens(RiskClass.EQUITY, D, "5", "B", "", "SPOT", -1.0e6),  # hedged: worst under low correlations
            sens(RiskClass.COMMODITY, D, "7", "GOLD", "1", "LDN", 1.0e6),
            sens(RiskClass.COMMODITY, D, "7", "SILVER", "1", "LDN", 1.0e6),  # directional: worst under high
        ]
        res = sbm_capital(book)
        per_class_max = sum(max(s.capital(rc) for s in res.scenarios) for rc in (RiskClass.EQUITY, RiskClass.COMMODITY))
        self.assertAlmostEqual(res.capital, max(s.total for s in res.scenarios), places=9)
        self.assertGreater(per_class_max, res.capital * 1.001)


class AlternativeSpecification(unittest.TestCase):
    def test_five_long_ig_names_against_five_short_hy_names(self) -> None:
        """CSR buckets 5 (IG consumer sector) and 13 (HY, same sector): gamma = 50%, rho(name) = 35%, one tenor, one curve."""
        n, ws = 5, 1.0
        rw5, rw13 = P.CSR_NS_RW[5], P.CSR_NS_RW[13]
        book = [sens(RiskClass.CSR_NS, D, "5", f"IG{i}", "5", "CDS", ws / rw5) for i in range(n)]
        book += [sens(RiskClass.CSR_NS, D, "13", f"HY{i}", "5", "CDS", -ws / rw13) for i in range(n)]
        m = sbm_capital(book).scenario(Scenario.MEDIUM).get(RiskClass.CSR_NS, D)
        kb2 = n * ws * ws * (1.0 + (n - 1) * 0.35)  # 12
        first_pass = 2.0 * kb2 + 2.0 * 0.5 * (n * ws) * (-n * ws)  # 24 - 25 = -1
        self.assertLess(first_pass, 0.0)
        self.assertTrue(m.alternative_sb)
        self.assertFalse(m.floored)
        self.assertAlmostEqual(m.capital, math.sqrt(2.0 * kb2 - 2.0 * 0.5 * kb2), places=9)  # S_b clipped to +-K_b
        self.assertAlmostEqual(m.bucket("5").sb, math.sqrt(kb2), places=9)
        self.assertAlmostEqual(m.bucket("13").sb, -math.sqrt(kb2), places=9)

    def test_alternative_is_not_used_when_the_first_pass_is_positive(self) -> None:
        book = [sens(RiskClass.CSR_NS, D, "5", f"IG{i}", "5", "CDS", 100.0) for i in range(4)]
        book += [sens(RiskClass.CSR_NS, D, "13", f"HY{i}", "5", "CDS", -100.0 * P.CSR_NS_RW[5] / P.CSR_NS_RW[13]) for i in range(4)]
        m = sbm_capital(book).scenario(Scenario.MEDIUM).get(RiskClass.CSR_NS, D)
        kb2 = 4 * 9.0 * (1.0 + 3 * 0.35)
        self.assertFalse(m.alternative_sb)
        self.assertAlmostEqual(m.capital, math.sqrt(2.0 * kb2 - 2.0 * 0.5 * 12.0 * 12.0), places=9)


class InvalidMatrices(unittest.TestCase):
    # MAR21.57 Table 5 as served by bis.org on 2026-12-04, upper triangle, in percent. Sector groups in order:
    # 1/9, 2/10, 3/11, 4/12, 5/13, 6/14, 7/15, 8, 16, 17, 18.
    TABLE5 = (
        (75, 10, 20, 25, 20, 15, 10, 0, 45, 45),
        (5, 15, 20, 15, 10, 10, 0, 45, 45),
        (5, 15, 20, 5, 20, 0, 45, 45),
        (20, 25, 5, 5, 0, 45, 45),
        (25, 5, 15, 0, 45, 45),
        (5, 20, 0, 45, 45),
        (5, 0, 45, 45),
        (0, 45, 45),
        (0, 0),
        (75,),
    )

    @classmethod
    def gamma(cls, b: int, c: int) -> float:
        """Medium gamma between two different CSR non-securitisation buckets, from the typed table."""

        def group(x: int) -> int:
            if x <= 7:
                return x - 1
            if 9 <= x <= 15:
                return x - 9
            return {8: 7, 16: 8, 17: 9, 18: 10}[x]

        gb, gc = sorted((group(b), group(c)))
        sector = 1.0 if gb == gc else cls.TABLE5[gb][gc - gb - 1] / 100.0
        both = b <= 15 and c <= 15
        rating = 0.5 if both and (b <= 8) != (c <= 8) else 1.0
        return rating * sector

    def test_single_names_hedged_with_indices_get_zero_capital_in_two_scenarios(self) -> None:
        """One name long in each sector bucket 1 to 15, short four units in each index bucket 17 and 18.

        With one name per bucket K_b = |S_b|, so the alternative specification changes nothing; the published
        gamma matrix is not positive semidefinite and the square-root argument is negative under the medium and
        high scenarios. The arguments are recomputed here with loops over the typed Table 5.
        """
        ws = {b: 1.0 for b in range(1, 16)} | {17: -4.0, 18: -4.0}
        buckets = sorted(ws)

        def argument(adjust) -> float:
            total = sum(w * w for w in ws.values())
            for b in buckets:
                for c in buckets:
                    if b != c:
                        total += adjust(self.gamma(b, c)) * ws[b] * ws[c]
            return total

        medium, hi, lo = argument(lambda g: g), argument(high), argument(low)
        self.assertAlmostEqual(medium, -5.85, places=9)
        self.assertAlmostEqual(hi, -19.0625, places=9)
        self.assertAlmostEqual(lo, 7.3625, places=9)
        book = [sens(RiskClass.CSR_NS, D, str(b), f"N{b}", "5", "CDS", w / P.CSR_NS_RW[b]) for b, w in ws.items()]
        res = sbm_capital(book)
        for scenario in (Scenario.MEDIUM, Scenario.HIGH):
            m = res.scenario(scenario).get(RiskClass.CSR_NS, D)
            self.assertTrue(m.alternative_sb)
            self.assertTrue(m.floored)
            self.assertEqual(m.capital, 0.0)
        self.assertIs(res.binding, Scenario.LOW)
        self.assertAlmostEqual(res.capital, math.sqrt(lo), places=9)

    def test_vega_maturity_matrix_is_not_positive_semidefinite(self) -> None:
        """MAR21.93 on the five prescribed option maturities: short the 0.5y and 10y wings, long the middle.

        The quadratic form of (-2, 1, 2, 1, -2) is negative with the formula typed here, so K_b is floored at
        zero and an open FX vega position of gross 8 carries no vega capital in any scenario.
        """
        grid = (0.5, 1.0, 3.0, 5.0, 10.0)
        w = (-2.0, 1.0, 2.0, 1.0, -2.0)

        def form(adjust) -> float:
            total = 0.0
            for i, a in enumerate(grid):
                for j, b in enumerate(grid):
                    rho = 1.0 if i == j else adjust(math.exp(-0.01 * abs(a - b) / min(a, b)))
                    total += w[i] * w[j] * rho
            return total

        self.assertAlmostEqual(form(lambda r: r), -0.2257, places=4)
        self.assertAlmostEqual(form(high), 0.0, places=12)  # every entry is above 80%, so all become 100% and the net is zero
        self.assertLess(form(low), form(lambda r: r))
        book = [sens(RiskClass.FX, V, "EURUSD", "EURUSD", f"{g:g}", "", x) for g, x in zip(grid, w, strict=True)]
        res = sbm_capital(book)
        self.assertEqual(res.capital, 0.0)
        one_sided = [s for s in book if s.amount > 0]
        self.assertGreater(sbm_capital(one_sided).capital, 3.9)

    def test_desk_split_can_cost_less_than_the_whole_inside_one_girr_bucket(self) -> None:
        """Table 2 is not positive semidefinite, so K_b is not a norm and the standalone sum can fall below the total.

        Desk A holds a vector v whose quadratic form is negative in all three scenarios (capital zero); desk B holds
        u - v with u one unit at 15 years. The forms are recomputed with the unrounded footnote formula of MAR21.46.
        The inequality holds for the capital requirement itself, after the maximum over scenarios.
        """
        tenors = (0.25, 0.5, 1.0, 2.0, 3.0, 5.0, 10.0, 15.0, 20.0, 30.0)
        v = (0.0, -1.0, 1.0, -1.0, 1.0, 0.0, 1.0, -1.0, -1.0, 1.0)
        u = (0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0)
        w = tuple(a - b for a, b in zip(u, v, strict=True))

        def rho(a: float, b: float) -> float:
            return 1.0 if a == b else max(math.exp(-0.03 * abs(a - b) / min(a, b)), 0.40)

        def k(x: tuple[float, ...], adjust) -> float:
            form = sum(x[i] * x[j] * (1.0 if i == j else adjust(rho(tenors[i], tenors[j]))) for i in range(10) for j in range(10))
            return math.sqrt(max(form, 0.0))

        scenarios = (lambda r: r, high, low)
        self.assertEqual(max(k(v, f) for f in scenarios), 0.0)
        book = []
        for t, a, b in zip(tenors, v, w, strict=True):
            if a:
                book.append(sens(RiskClass.GIRR, D, "USD", "USD", f"{t:g}", "OIS", a / P.GIRR_RW[t], desk="A"))
            if b:
                book.append(sens(RiskClass.GIRR, D, "USD", "USD", f"{t:g}", "OIS", b / P.GIRR_RW[t], desk="B"))
        desks = sbm_capital_by_desk(book, NO_SQRT2)
        whole = sbm_capital(book, NO_SQRT2).capital
        self.assertEqual(desks["A"].capital, 0.0)
        self.assertAlmostEqual(desks["B"].capital, max(k(w, f) for f in scenarios), places=9)
        self.assertAlmostEqual(whole, 1.0, places=9)
        self.assertGreater(whole, desks["A"].capital + desks["B"].capital + 0.3)

    def test_open_girr_book_with_zero_delta_capital_in_every_scenario(self) -> None:
        tenors = (0.5, 1.0, 3.0, 5.0, 15.0, 30.0)
        z = (-1.0, 1.0, 1.0, -1.0, -1.0, 1.0)

        def rho(a: float, b: float) -> float:
            return 1.0 if a == b else max(math.exp(-0.03 * abs(a - b) / min(a, b)), 0.40)

        for adjust in (lambda r: r, high, low):
            form = sum(z[i] * z[j] * (1.0 if i == j else adjust(rho(tenors[i], tenors[j]))) for i in range(6) for j in range(6))
            self.assertLess(form, -0.1)
        book = [sens(RiskClass.GIRR, D, "USD", "USD", f"{t:g}", "OIS", a / P.GIRR_RW[t]) for t, a in zip(tenors, z, strict=True)]
        self.assertEqual(sbm_capital(book, NO_SQRT2).capital, 0.0)
        self.assertGreater(sbm_capital(book[:1], NO_SQRT2).capital, 0.99)


if __name__ == "__main__":
    unittest.main()
