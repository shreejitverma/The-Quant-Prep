"""Independent-oracle tests of SbM capital allocation.

Oracles: (1) central finite differences of the scenario total when one group's positions are scaled, which uses
only `sbm_capital` and never the analytic gradient; (2) two-factor closed forms worked by hand; (3) the adding-up
identity of Euler's theorem; (4) with-and-without recomputation for the incremental method.

Run: python 19-FRTB-Mastery/code/frtb_engine/tests/test_sa_allocation.py
"""

from __future__ import annotations

import math
import random
import sys
import unittest
from dataclasses import replace
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from frtb_engine.core import RiskClass, RiskMeasure, Scenario, Sensitivity  # noqa: E402
from frtb_engine.sa import params as P  # noqa: E402
from frtb_engine.sa.allocation import (  # noqa: E402
    by_trade,
    euler_allocation,
    incremental_allocation,
    pro_rata_allocation,
    standalone_allocation,
    trade_impact,
)
from frtb_engine.sa.sbm import SbmConfig, sbm_capital, sbm_capital_by_desk  # noqa: E402

D, V, C = RiskMeasure.DELTA, RiskMeasure.VEGA, RiskMeasure.CURVATURE
CONFIG = SbmConfig(reporting_currency="USD")


def sens(rc, m, bucket, qualifier, l1="", l2="", amount=0.0, up=0.0, down=0.0, desk="D1", trade="T") -> Sensitivity:
    return Sensitivity(desk, trade, rc, m, bucket, qualifier, l1, l2, amount, up, down)


def scale(s: Sensitivity, t: float) -> Sensitivity:
    return replace(s, amount=s.amount * t, cvr_up=s.cvr_up * t, cvr_down=s.cvr_down * t)


def finite_difference(book: list[Sensitivity], group: str, scenario: Scenario, key=lambda s: s.desk, h: float = 1e-6) -> float:
    """d(scenario total)/dt at t = 1 when the positions of `group` are scaled by t: the Euler contribution by definition."""

    def total(t: float) -> float:
        return sbm_capital([scale(s, t) if key(s) == group else s for s in book], CONFIG).scenario(scenario).total

    return (total(1.0 + h) - total(1.0 - h)) / (2.0 * h)


def random_book(seed: int) -> list[Sensitivity]:
    """A multi-desk book touching every aggregation branch: all measures, buckets without correlations, the FX scalar."""
    rng = random.Random(seed)
    desks = ("RATES", "CREDIT", "EQD", "MACRO")

    def amt(size: float) -> float:
        return rng.uniform(-size, size)

    def desk() -> str:
        return rng.choice(desks)

    book: list[Sensitivity] = []
    for ccy in ("USD", "EUR", "BRL"):
        for tenor in ("0.25", "2", "10", "30"):
            book.append(sens(RiskClass.GIRR, D, ccy, ccy, tenor, "OIS", amt(5e7), desk=desk()))
        book.append(sens(RiskClass.GIRR, D, ccy, ccy, "5", "IBOR3M", amt(5e7), desk=desk()))
        book.append(sens(RiskClass.GIRR, D, ccy, ccy, "", "INFLATION", amt(2e7), desk=desk()))
        for opt, und in (("1", "5"), ("5", "10"), ("0.5", "1")):
            book.append(sens(RiskClass.GIRR, V, ccy, ccy, opt, und, amt(1e6), desk=desk()))
        book.append(sens(RiskClass.GIRR, C, ccy, ccy, up=amt(4e5), down=amt(4e5), desk=desk()))
    for bucket, names in (("4", ("F1", "F2")), ("12", ("H1", "H2", "H3")), ("16", ("O1", "O2")), ("17", ("IDX",))):
        for name in names:
            book.append(sens(RiskClass.CSR_NS, D, bucket, name, "5", "CDS", amt(3e7), desk=desk()))
            book.append(sens(RiskClass.CSR_NS, D, bucket, name, "3", "BOND", amt(3e7), desk=desk()))
            book.append(sens(RiskClass.CSR_NS, V, bucket, name, "1", "", amt(5e5), desk=desk()))
            book.append(sens(RiskClass.CSR_NS, C, bucket, name, up=amt(3e5), down=amt(3e5), desk=desk()))
    for bucket, names in (("3", ("T1", "T2")), ("25", ("X1", "X2"))):
        for name in names:
            book.append(sens(RiskClass.CSR_SEC_NONCTP, D, bucket, name, "5", "BOND", amt(2e7), desk=desk()))
            book.append(sens(RiskClass.CSR_SEC_NONCTP, C, bucket, name, up=amt(2e5), down=amt(2e5), desk=desk()))
    for bucket, names in (("8", ("AAA", "BBB", "CCC")), ("9", ("SML",)), ("11", ("OTH1", "OTH2")), ("12", ("SPX",))):
        for name in names:
            book.append(sens(RiskClass.EQUITY, D, bucket, name, "", "SPOT", amt(1e7), desk=desk()))
            book.append(sens(RiskClass.EQUITY, D, bucket, name, "", "REPO", amt(1e8), desk=desk()))
            for opt in ("0.5", "3"):
                book.append(sens(RiskClass.EQUITY, V, bucket, name, opt, "", amt(1e6), desk=desk()))
            book.append(sens(RiskClass.EQUITY, C, bucket, name, up=amt(8e5), down=amt(8e5), desk=desk()))
    for bucket, name in (("2", "WTI"), ("2", "BRENT"), ("7", "GOLD"), ("11", "MISC")):
        book.append(sens(RiskClass.COMMODITY, D, bucket, name, "1", "X", amt(1e7), desk=desk()))
        book.append(sens(RiskClass.COMMODITY, V, bucket, name, "1", "", amt(5e5), desk=desk()))
        book.append(sens(RiskClass.COMMODITY, C, bucket, name, up=amt(5e5), down=amt(5e5), desk=desk()))
    for ccy in ("EUR", "JPY", "BRL"):
        book.append(sens(RiskClass.FX, D, ccy, ccy, amount=amt(2e7), desk=desk()))
        book.append(sens(RiskClass.FX, C, ccy, ccy, up=amt(4e5), down=amt(4e5), desk=desk()))
        book.append(sens(RiskClass.FX, C, ccy, ccy, "", "NO_REPORTING_CCY", up=amt(4e5), down=amt(4e5), desk=desk()))
    for pair in ("EURUSD", "USDJPY"):
        book.append(sens(RiskClass.FX, V, pair, pair, "1", "", amt(8e5), desk=desk()))
    return [replace(s, trade_id=f"T{i}") for i, s in enumerate(book)]


class EulerByHand(unittest.TestCase):
    def test_two_names_in_one_equity_bucket(self) -> None:
        """Bucket 8: RW 50%, rho 25% (MAR21.77, MAR21.78). Contribution of k is WS_k (WS_k + rho WS_l) / K."""
        book = [
            sens(RiskClass.EQUITY, D, "8", "A", "", "SPOT", 4.0e6, desk="LONG"),
            sens(RiskClass.EQUITY, D, "8", "B", "", "SPOT", -2.0e6, desk="HEDGE"),
        ]
        ws_a, ws_b = 0.5 * 4.0e6, 0.5 * -2.0e6
        for scenario, rho in ((Scenario.MEDIUM, 0.25), (Scenario.HIGH, 0.3125), (Scenario.LOW, 0.1875)):
            k = math.sqrt(ws_a**2 + ws_b**2 + 2.0 * rho * ws_a * ws_b)
            alloc = euler_allocation(book, scenario=scenario, config=CONFIG)
            self.assertAlmostEqual(alloc["LONG"], ws_a * (ws_a + rho * ws_b) / k, places=6)
            self.assertAlmostEqual(alloc["HEDGE"], ws_b * (ws_b + rho * ws_a) / k, places=6)
            self.assertAlmostEqual(alloc.allocated, k, places=6)
        self.assertIs(euler_allocation(book, config=CONFIG).scenario, Scenario.LOW)  # a hedged pair binds under low correlations

    def test_a_hedge_gets_a_negative_contribution(self) -> None:
        """A small short against a large long in the same name family: WS_b (WS_b + rho WS_a) < 0 when |WS_b| < rho |WS_a|."""
        book = [
            sens(RiskClass.COMMODITY, D, "2", "WTI", "1", "X", 10.0e6, desk="LONG"),
            sens(RiskClass.COMMODITY, D, "2", "BRENT", "1", "X", -3.0e6, desk="HEDGE"),
        ]
        alloc = euler_allocation(book, config=CONFIG)
        self.assertLess(alloc["HEDGE"], 0.0)
        self.assertGreater(alloc["LONG"], alloc.total)
        self.assertAlmostEqual(alloc.allocated, alloc.total, places=6)

    def test_curvature_two_buckets_with_psi(self) -> None:
        """Two currencies, one net long gamma: GIRR curvature gamma is 0.5^2 = 25%; psi keeps the cross term (one S_b positive)."""
        book = [
            sens(RiskClass.GIRR, C, "USD", "USD", up=100.0, down=40.0, desk="A"),
            sens(RiskClass.GIRR, C, "EUR", "EUR", up=-30.0, down=-80.0, desk="B"),
        ]
        alloc = euler_allocation(book, scenario=Scenario.MEDIUM, config=CONFIG)
        # USD selects up (K = 100, S = 100); EUR has K+ = K- = 0 and sum CVR+ > sum CVR-, so up (S = -30).
        total = math.sqrt(100.0**2 + 0.0 + 2.0 * 0.25 * 100.0 * -30.0)
        self.assertAlmostEqual(alloc.total, total, places=9)
        self.assertAlmostEqual(alloc["A"], 100.0 * (100.0 + 0.25 * -30.0) / total, places=9)
        self.assertAlmostEqual(alloc["B"], -30.0 * (0.25 * 100.0) / total, places=9)


class EulerAgainstFiniteDifferences(unittest.TestCase):
    def test_every_desk_every_scenario_on_random_books(self) -> None:
        for seed in (11, 12, 13):
            book = random_book(seed)
            result = sbm_capital(book, CONFIG)
            for scenario in Scenario:
                alloc = euler_allocation(book, scenario=scenario, config=CONFIG)
                total = result.scenario(scenario).total
                self.assertAlmostEqual(alloc.allocated / total, 1.0, places=10)
                for desk, value in alloc.contributions:
                    fd = finite_difference(book, desk, scenario)
                    self.assertAlmostEqual(value / total, fd / total, places=6, msg=f"seed {seed} {scenario} {desk}")

    def test_trade_level_contributions_add_up_and_match_finite_differences(self) -> None:
        book = random_book(21)
        alloc = euler_allocation(book, key=by_trade, config=CONFIG)
        self.assertEqual(len(alloc.contributions), len(book))
        self.assertAlmostEqual(alloc.allocated / alloc.total, 1.0, places=10)
        rng = random.Random(5)
        for s in rng.sample(book, 25):
            fd = finite_difference(book, s.trade_id, alloc.scenario, key=by_trade)
            self.assertAlmostEqual(alloc[s.trade_id] / alloc.total, fd / alloc.total, places=6, msg=str(s))

    def test_alternative_specification_branch(self) -> None:
        """Five long IG and five short HY names of one sector (buckets 5 and 13): S_b is clipped to +-K_b, so dS_b follows dK_b."""
        book = [sens(RiskClass.CSR_NS, D, "5", f"IG{i}", "5", "CDS", (1.0 + 0.1 * i) / P.CSR_NS_RW[5], desk="IG") for i in range(5)]
        book += [sens(RiskClass.CSR_NS, D, "13", f"HY{i}", "5", "CDS", -(1.0 + 0.1 * i) / P.CSR_NS_RW[13], desk="HY") for i in range(5)]
        medium = sbm_capital(book, CONFIG).scenario(Scenario.MEDIUM).get(RiskClass.CSR_NS, D)
        self.assertTrue(medium.alternative_sb)
        alloc = euler_allocation(book, scenario=Scenario.MEDIUM, config=CONFIG)
        self.assertAlmostEqual(alloc.allocated, alloc.total, places=9)
        for desk in ("IG", "HY"):
            self.assertAlmostEqual(alloc[desk], finite_difference(book, desk, Scenario.MEDIUM), places=6)

    def test_floored_scenario_allocates_nothing(self) -> None:
        ws = {b: 1.0 for b in range(1, 16)} | {17: -4.0, 18: -4.0}
        book = [
            sens(RiskClass.CSR_NS, D, str(b), f"N{b}", "5", "CDS", w / P.CSR_NS_RW[b], desk="X" if b < 17 else "IDX") for b, w in ws.items()
        ]
        medium = euler_allocation(book, scenario=Scenario.MEDIUM, config=CONFIG)
        self.assertEqual(medium.total, 0.0)
        self.assertEqual(medium.as_dict(), {"IDX": 0.0, "X": 0.0})
        binding = euler_allocation(book, config=CONFIG)
        self.assertIs(binding.scenario, Scenario.LOW)
        self.assertAlmostEqual(binding.allocated, binding.total, places=9)
        self.assertGreater(binding.total, 0.0)


class OtherMethods(unittest.TestCase):
    def setUp(self) -> None:
        self.book = random_book(31)
        self.total = sbm_capital(self.book, CONFIG).capital

    def test_standalone_matches_desk_level_capital(self) -> None:
        alone = standalone_allocation(self.book, config=CONFIG)
        desks = sbm_capital_by_desk(self.book, CONFIG)
        self.assertEqual(alone.as_dict(), {d: r.capital for d, r in desks.items()})
        self.assertIsNone(alone.scenario)
        self.assertLess(alone.unallocated, 0.0)  # diversification across desks on this book

    def test_pro_rata_adds_up_and_keeps_standalone_proportions(self) -> None:
        alone = standalone_allocation(self.book, config=CONFIG)
        pro = pro_rata_allocation(self.book, config=CONFIG)
        self.assertAlmostEqual(pro.allocated, self.total, places=6)
        for desk, value in pro.contributions:
            self.assertAlmostEqual(value / self.total, alone[desk] / alone.allocated, places=12)

    def test_incremental_is_with_minus_without(self) -> None:
        inc = incremental_allocation(self.book, config=CONFIG)
        for desk, value in inc.contributions:
            without = sbm_capital([s for s in self.book if s.desk != desk], CONFIG).capital
            self.assertAlmostEqual(value, self.total - without, places=6)
        self.assertGreater(abs(inc.unallocated), 1.0)  # incremental contributions do not add up

    def test_empty_book(self) -> None:
        for fn in (euler_allocation, standalone_allocation, pro_rata_allocation, incremental_allocation):
            alloc = fn([], config=CONFIG)
            self.assertEqual(alloc.total, 0.0)
            self.assertEqual(alloc.contributions, ())


class TradeImpact(unittest.TestCase):
    def test_marginal_converges_to_incremental_as_the_trade_shrinks(self) -> None:
        book = random_book(41)
        candidate = [
            sens(RiskClass.EQUITY, D, "8", "AAA", "", "SPOT", 1.0, trade="NEW"),
            sens(RiskClass.EQUITY, V, "8", "AAA", "3", "", 0.2, trade="NEW"),
            sens(RiskClass.EQUITY, D, "5", "NEWNAME", "", "SPOT", -0.5, trade="NEW"),  # a risk factor the book does not hold
        ]
        gaps = []
        for size in (1e6, 1e4, 1e2):
            impact = trade_impact(book, [scale(s, size) for s in candidate], CONFIG)
            self.assertIs(impact.scenario_before, impact.scenario_after)
            gaps.append(abs(impact.incremental - impact.marginal) / size)
        self.assertLess(gaps[1], gaps[0])
        self.assertLess(gaps[2], gaps[1] + 1e-9)
        self.assertLess(gaps[2], 1e-3)

    def test_offsetting_trade_has_negative_marginal_and_incremental(self) -> None:
        book = [sens(RiskClass.FX, D, "EUR", "EUR", amount=50.0e6), sens(RiskClass.FX, D, "JPY", "JPY", amount=10.0e6)]
        impact = trade_impact(book, [sens(RiskClass.FX, D, "EUR", "EUR", amount=-5.0e6, trade="HEDGE")], CONFIG)
        self.assertLess(impact.marginal, 0.0)
        self.assertLess(impact.incremental, 0.0)
        self.assertGreater(impact.incremental, impact.marginal)  # capital is convex along the trade direction here


if __name__ == "__main__":
    unittest.main()
