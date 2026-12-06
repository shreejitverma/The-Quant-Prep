"""Independent-oracle tests of the sensitivities-based method.

Oracles: (1) a brute-force aggregator written from the raw MAR21.4 and MAR21.5 formulas with explicit double
loops and its own correlation rules typed from the text; (2) hand-calculated small portfolios; (3) sign, scaling
and limiting-case properties.

Run: python 19-FRTB-Mastery/code/frtb_engine/tests/test_sa_sbm.py
"""

from __future__ import annotations

import math
import random
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from frtb_engine.core import RiskClass, RiskMeasure, Scenario, Sensitivity  # noqa: E402
from frtb_engine.sa import sbm  # noqa: E402
from frtb_engine.sa.sbm import SbmConfig, SensitivityError, sbm_capital, sbm_capital_by_desk  # noqa: E402

D, V, C = RiskMeasure.DELTA, RiskMeasure.VEGA, RiskMeasure.CURVATURE
NO_SQRT2 = SbmConfig(girr_sqrt2=False, fx_sqrt2=False)
R2 = math.sqrt(2.0)


def sens(
    rc: RiskClass,
    m: RiskMeasure,
    bucket: str,
    qualifier: str,
    l1: str = "",
    l2: str = "",
    amount: float = 0.0,
    up: float = 0.0,
    down: float = 0.0,
    desk: str = "D1",
    trade: str = "T",
) -> Sensitivity:
    return Sensitivity(desk, trade, rc, m, bucket, qualifier, l1, l2, amount, up, down)


# ---------------------------------------------------------------------------
# Oracle: the raw formulas, written with loops and no numpy
# ---------------------------------------------------------------------------


def adjust(rho: float, scenario: str) -> float:
    if scenario == "high":
        return min(1.25 * rho, 1.0)
    if scenario == "low":
        return max(2.0 * rho - 1.0, 0.75 * rho)
    return rho


def oracle_delta(buckets: dict[str, list[tuple[object, float]]], rho, gamma, scenario: str, abs_sum: frozenset[str] = frozenset()) -> float:
    """MAR21.4(4) and (5): `buckets` maps a bucket to [(factor, WS)]; rho(bucket, f1, f2) and gamma(b, c) are medium values."""
    kb, sb = {}, {}
    for b, items in buckets.items():
        if b in abs_sum:
            kb[b] = sum(abs(ws) for _, ws in items)
        else:
            total = 0.0
            for i, (fi, wi) in enumerate(items):
                for j, (fj, wj) in enumerate(items):
                    total += wi * wj * (1.0 if i == j else adjust(rho(b, fi, fj), scenario))
            kb[b] = math.sqrt(max(total, 0.0))
        sb[b] = sum(ws for _, ws in items)

    def radicand(s: dict[str, float]) -> float:
        total = sum(k * k for k in kb.values())
        for b in kb:
            for c in kb:
                if b != c:
                    total += adjust(gamma(b, c), scenario) * s[b] * s[c]
        return total

    arg = radicand(sb)
    if arg < 0.0:
        arg = radicand({b: max(min(sb[b], kb[b]), -kb[b]) for b in kb})
    return math.sqrt(max(arg, 0.0))


def oracle_curvature(buckets: dict[str, list[tuple[float, float]]], rho, gamma, scenario: str) -> float:
    """MAR21.5(3) and (4): `buckets` maps a bucket to [(CVR+, CVR-)]; rho(bucket) and gamma(b, c) are medium delta values (squared here)."""

    def psi(a: float, b: float) -> float:
        return 0.0 if (a < 0.0 and b < 0.0) else 1.0

    kb, sb = {}, {}
    for b, items in buckets.items():
        sides = []
        for side in (0, 1):
            cvr = [x[side] for x in items]
            total = sum(max(c, 0.0) ** 2 for c in cvr)
            for i, ci in enumerate(cvr):
                for j, cj in enumerate(cvr):
                    if i != j:
                        total += adjust(rho(b) ** 2, scenario) * ci * cj * psi(ci, cj)
            sides.append(math.sqrt(max(total, 0.0)))
        sums = [sum(x[0] for x in items), sum(x[1] for x in items)]
        up = sides[0] > sides[1] or (sides[0] == sides[1] and sums[0] > sums[1])
        kb[b] = max(sides)
        sb[b] = sums[0] if up else sums[1]
    total = sum(k * k for k in kb.values())
    for b in kb:
        for c in kb:
            if b != c:
                total += adjust(gamma(b, c) ** 2, scenario) * sb[b] * sb[c] * psi(sb[b], sb[c])
    return math.sqrt(max(total, 0.0))


def only(result, rc: RiskClass, m: RiskMeasure, scenario: Scenario) -> float:
    return result.scenario(scenario).get(rc, m).capital


SCEN = {Scenario.MEDIUM: "medium", Scenario.HIGH: "high", Scenario.LOW: "low"}

# ---------------------------------------------------------------------------
# GIRR
# ---------------------------------------------------------------------------


def girr_rho(_bucket: str, f1: tuple, f2: tuple) -> float:
    """Typed from MAR21.45 to MAR21.49. A factor is (kind, tenor, curve)."""
    (k1, t1, c1), (k2, t2, c2) = f1, f2
    if "xccy" in (k1, k2):
        return 0.0
    if k1 == k2 == "infl":
        return 0.999
    if "infl" in (k1, k2):
        return 0.40
    tenor = 1.0 if t1 == t2 else max(math.exp(-0.03 * abs(t1 - t2) / min(t1, t2)), 0.40)
    return tenor if c1 == c2 else tenor * 0.999


class Girr(unittest.TestCase):
    def test_two_tenor_curve_trade_by_hand(self) -> None:
        # Hypothetical: s(2y) = -1,000,000,000 and s(10y) = +800,000,000, risk weights 1.3% and 1.1%, no sqrt(2).
        # WS = -13,000,000 and +8,800,000; rho = exp(-0.03 x 8 / 2) = exp(-0.12).
        book = [sens(RiskClass.GIRR, D, "USD", "USD", "2", "OIS", -1e9), sens(RiskClass.GIRR, D, "USD", "USD", "10", "OIS", 8e8)]
        result = sbm_capital(book, NO_SQRT2)
        rho = math.exp(-0.12)
        for scenario, r in ((Scenario.MEDIUM, rho), (Scenario.HIGH, 1.0), (Scenario.LOW, 2.0 * rho - 1.0)):
            expected = math.sqrt(13e6**2 + 8.8e6**2 - 2.0 * r * 13e6 * 8.8e6)
            self.assertAlmostEqual(result.scenario(scenario).total, expected, places=4)
        self.assertAlmostEqual(result.scenario(Scenario.HIGH).total, 4_200_000.0, places=4)  # perfect hedge: |13.0m - 8.8m|
        self.assertIs(result.binding, Scenario.LOW)
        # The sqrt(2) election scales every weight, hence the capital, by exactly 1 / sqrt(2).
        self.assertAlmostEqual(sbm_capital(book).capital, result.capital / R2, places=4)

    def test_against_brute_force_with_all_factor_kinds(self) -> None:
        # (bucket, kind, tenor, curve, sensitivity); hypothetical amounts.
        rows = [
            ("USD", "rate", 0.25, "OIS", 4.0e8),
            ("USD", "rate", 2.0, "OIS", -9.0e8),
            ("USD", "rate", 10.0, "OIS", 6.5e8),
            ("USD", "rate", 2.0, "IBOR3M", 3.0e8),
            ("USD", "rate", 30.0, "IBOR3M", -2.0e8),
            ("USD", "infl", None, "INFLATION", 1.5e8),
            ("USD", "xccy", None, "XCCY", -2.5e8),
            ("EUR", "rate", 1.0, "OIS", -5.0e8),
            ("EUR", "rate", 5.0, "OIS", 7.0e8),
            ("EUR", "infl", None, "INFLATION:DE", 1.0e8),
            ("EUR", "infl", None, "INFLATION:FR", -0.8e8),
            ("EUR", "xccy", None, "XCCY", 1.2e8),
            ("BRL", "rate", 3.0, "OIS", 2.0e8),
            ("BRL", "rate", 15.0, "OIS", -1.0e8),
        ]
        weights = {
            0.25: 0.017,
            0.5: 0.017,
            1.0: 0.016,
            2.0: 0.013,
            3.0: 0.012,
            5.0: 0.011,
            10.0: 0.011,
            15.0: 0.011,
            20.0: 0.011,
            30.0: 0.011,
        }
        book, buckets = [], {}
        for ccy, kind, tenor, curve, amount in rows:
            book.append(sens(RiskClass.GIRR, D, ccy, ccy, "" if tenor is None else f"{tenor:g}", curve, amount))
            rw = weights[tenor] if kind == "rate" else 0.016
            if ccy in ("USD", "EUR"):  # specified currencies: divided by sqrt(2); BRL is not specified
                rw /= R2
            buckets.setdefault(ccy, []).append(((kind, tenor, curve), rw * amount))
        result = sbm_capital(book)
        for scenario, name in SCEN.items():
            expected = oracle_delta(buckets, girr_rho, lambda b, c: 0.50, name)
            self.assertAlmostEqual(only(result, RiskClass.GIRR, D, scenario), expected, delta=1e-6 * expected)

    def test_netting_across_trades_and_desks(self) -> None:
        a = sens(RiskClass.GIRR, D, "USD", "USD", "5", "OIS", 1e8, desk="A")
        b = sens(RiskClass.GIRR, D, "USD", "USD", "5y", "ois", -1e8, desk="B")  # same factor: label case and '5y' normalise
        self.assertEqual(sbm_capital([a, b]).capital, 0.0)
        by_desk = sbm_capital_by_desk([a, b])
        self.assertAlmostEqual(by_desk["A"].capital, 1e8 * 0.011 / R2, places=6)
        self.assertAlmostEqual(by_desk["A"].capital, by_desk["B"].capital, places=9)

    def test_published_table2_witness_is_floored(self) -> None:
        # The +/-1 vector that makes the published Table 2 quadratic form negative: K_b must be floored at zero.
        signs = [-1, 0, 1, 1, 0, -1, -1, -1, 1, 1]
        tenors = (0.25, 0.5, 1.0, 2.0, 3.0, 5.0, 10.0, 15.0, 20.0, 30.0)
        weights = (0.017, 0.017, 0.016, 0.013, 0.012, 0.011, 0.011, 0.011, 0.011, 0.011)
        book = [
            sens(RiskClass.GIRR, D, "NOK", "NOK", f"{t:g}", "OIS", sg / w) for sg, t, w in zip(signs, tenors, weights, strict=True) if sg
        ]
        result = sbm_capital(book, NO_SQRT2)
        bucket = result.scenario(Scenario.MEDIUM).get(RiskClass.GIRR, D).bucket("NOK")
        self.assertEqual(bucket.kb, 0.0)
        self.assertAlmostEqual(bucket.sb, 0.0, places=12)
        self.assertEqual(result.scenario(Scenario.MEDIUM).total, 0.0)


# ---------------------------------------------------------------------------
# Credit spread risk
# ---------------------------------------------------------------------------


class Csr(unittest.TestCase):
    def test_non_securitisation_against_brute_force(self) -> None:
        # (bucket, issuer, tenor, curve, CS01-based sensitivity); hypothetical.
        rows = [
            (3, "BANKA", 5.0, "CDS", 6.0e7),
            (3, "BANKA", 5.0, "BOND", -4.0e7),
            (3, "BANKB", 10.0, "CDS", 3.0e7),
            (3, "BANKB", 3.0, "BOND", 1.0e7),
            (11, "HYBANK", 5.0, "CDS", -5.0e7),
            (4, "MINER", 1.0, "BOND", 2.0e7),
            (16, "ODD1", 5.0, "BOND", 1.5e7),
            (16, "ODD2", 5.0, "CDS", -2.5e7),
            (17, "IGIDXA", 5.0, "CDS", -8.0e7),
            (17, "IGIDXB", 5.0, "CDS", 3.0e7),
            (18, "HYIDX", 5.0, "CDS", 2.0e7),
            (1, "SOV", 10.0, "BOND", 9.0e7),
        ]
        rw = {1: 0.005, 3: 0.05, 4: 0.03, 11: 0.12, 16: 0.12, 17: 0.015, 18: 0.05}
        book, buckets = [], {}
        for b, issuer, tenor, curve, amount in rows:
            book.append(sens(RiskClass.CSR_NS, D, str(b), issuer, f"{tenor:g}", curve, amount))
            buckets.setdefault(str(b), []).append(((issuer, tenor, curve), rw[b] * amount))

        def rho(bucket: str, f1: tuple, f2: tuple) -> float:
            name = 1.0 if f1[0] == f2[0] else (0.80 if bucket in ("17", "18") else 0.35)
            return name * (1.0 if f1[1] == f2[1] else 0.65) * (1.0 if f1[2] == f2[2] else 0.999)

        # gamma typed from Table 5 for the pairs that occur: sector cells and the 50% rating factor.
        sector = {
            (1, 3): 0.10,
            (1, 4): 0.20,
            (3, 4): 0.05,
            (1, 17): 0.45,
            (3, 17): 0.45,
            (4, 17): 0.45,
            (1, 18): 0.45,
            (3, 18): 0.45,
            (4, 18): 0.45,
            (17, 18): 0.75,
        }

        def gamma(b: str, c: str) -> float:
            x, y = sorted((int(b), int(c)))
            if 16 in (x, y):
                return 0.0
            if (x, y) == (3, 11):
                return 0.50 * 1.0  # same sector, different rating
            if y == 11:  # bucket 11 has the sector of bucket 3 and a different rating from IG buckets
                return 0.50 * sector[tuple(sorted((x, 3)))]
            if x == 11:
                return sector[(3, y)]  # index buckets: rating factor is 1
            return sector[(x, y)]

        result = sbm_capital(book)
        for scenario, name in SCEN.items():
            expected = oracle_delta(buckets, rho, gamma, name, abs_sum=frozenset({"16"}))
            self.assertAlmostEqual(only(result, RiskClass.CSR_NS, D, scenario), expected, delta=1e-6 * expected)

    def test_footnote_18_example(self) -> None:
        # MAR21.54 footnote 18: 5y bond curve of one name against the 10y CDS curve of another: 35% x 65% x 99.90%.
        rho = sbm.delta_correlation(RiskClass.CSR_NS, "6", ("APPLE", "5", "BOND"), ("GOOGLE", "10", "CDS"))
        self.assertAlmostEqual(rho, 0.35 * 0.65 * 0.999, places=15)
        ctp = sbm.delta_correlation(RiskClass.CSR_SEC_CTP, "6", ("APPLE", "5", "BOND"), ("APPLE", "5", "CDS"))
        self.assertEqual(ctp, 0.99)  # MAR21.60(1)
        tranche = sbm.delta_correlation(RiskClass.CSR_SEC_NONCTP, "1", ("T1", "5", "BOND"), ("T2", "10", "BOND"))
        self.assertAlmostEqual(tranche, 0.40 * 0.80, places=15)  # MAR21.68

    def test_alternative_specification_long_ig_short_hy_financials(self) -> None:
        # Ten IG banks short, ten HY banks long, one tenor and curve each: within-bucket rho 35% makes K_b far smaller
        # than |S_b|, and gamma(3, 11) = 50% then drives the radicand negative with the unclipped sums.
        book = []
        for i in range(10):
            book.append(sens(RiskClass.CSR_NS, D, "3", f"IG{i}", "5", "CDS", -2.4e7))
            book.append(sens(RiskClass.CSR_NS, D, "11", f"HY{i}", "5", "CDS", 1.0e7))
        result = sbm_capital(book)
        n = 10
        ws3, ws11 = 0.05 * -2.4e7, 0.12 * 1.0e7
        for scenario, name in SCEN.items():
            r = adjust(0.35, name)
            k3 = abs(ws3) * math.sqrt(n + n * (n - 1) * r)
            k11 = abs(ws11) * math.sqrt(n + n * (n - 1) * r)
            g = adjust(0.5, name)
            raw = k3**2 + k11**2 + 2.0 * g * (n * ws3) * (n * ws11)
            m = result.scenario(scenario).get(RiskClass.CSR_NS, D)
            self.assertEqual(m.alternative_sb, raw < 0.0)
            if raw < 0.0:
                expected = math.sqrt(k3**2 + k11**2 - 2.0 * g * k3 * k11)  # S_b clipped to -K_3 and +K_11
            else:
                expected = math.sqrt(raw)
            self.assertAlmostEqual(m.capital, expected, delta=1e-9 * expected)
            self.assertFalse(m.floored)
        self.assertTrue(result.scenario(Scenario.LOW).get(RiskClass.CSR_NS, D).alternative_sb)

    def test_non_ctp_other_bucket_is_added_outside_the_square_root(self) -> None:
        book = [
            sens(RiskClass.CSR_SEC_NONCTP, D, "1", "RMBS-A", "5", "BOND", 1e8),
            sens(RiskClass.CSR_SEC_NONCTP, D, "12", "CMBS-B", "5", "BOND", -4e7),
            sens(RiskClass.CSR_SEC_NONCTP, D, "25", "ODD-C", "5", "BOND", 2e7),
            sens(RiskClass.CSR_SEC_NONCTP, D, "25", "ODD-D", "3", "BOND", -1e7),
        ]
        k1, k12 = 0.009 * 1e8, 0.02 * 1.25 * 4e7
        k25 = 0.035 * (2e7 + 1e7)  # MAR21.69: sum of absolute values
        expected = math.sqrt(k1**2 + k12**2) + k25  # MAR21.70 gamma = 0; MAR21.71 simple sum
        result = sbm_capital(book)
        for scenario in Scenario:  # no correlation enters, so the three scenarios agree
            self.assertAlmostEqual(only(result, RiskClass.CSR_SEC_NONCTP, D, scenario), expected, places=6)

    def test_ctp_uses_table_6_and_has_no_index_buckets(self) -> None:
        one = sbm_capital([sens(RiskClass.CSR_SEC_CTP, D, "11", "NAME", "5", "CDS", 1e7)])
        self.assertAlmostEqual(one.capital, 0.16 * 1e7, places=6)
        with self.assertRaises(SensitivityError):
            sbm_capital([sens(RiskClass.CSR_SEC_CTP, D, "17", "IDX", "5", "CDS", 1e7)])

    def test_covered_bond_election(self) -> None:
        s = sens(RiskClass.CSR_NS, D, "8", "PFANDBRIEF", "5", "BOND", 1e8)
        self.assertAlmostEqual(sbm_capital([s]).capital, 0.025 * 1e8, places=6)
        self.assertAlmostEqual(sbm_capital([s], SbmConfig(covered_bonds_aa=frozenset({"PFANDBRIEF"}))).capital, 0.015 * 1e8, places=6)


# ---------------------------------------------------------------------------
# Equity, commodity, FX delta
# ---------------------------------------------------------------------------


class EquityCommodityFx(unittest.TestCase):
    def test_equity_against_brute_force(self) -> None:
        rows = [
            (8, "TECHA", "SPOT", 5.0e7),
            (8, "TECHA", "REPO", -2.0e9),
            (8, "TECHB", "SPOT", -3.0e7),
            (8, "TECHB", "REPO", 1.0e9),
            (5, "RETAIL", "SPOT", 2.0e7),
            (9, "EMSMALL", "SPOT", -1.0e7),
            (9, "EMSMALL2", "SPOT", 0.6e7),
            (11, "FUNDX", "SPOT", 0.8e7),
            (11, "FUNDY", "SPOT", -0.5e7),
            (12, "SPX", "SPOT", -6.0e7),
            (13, "EMIDX", "SPOT", 1.5e7),
        ]
        spot = {5: 0.30, 8: 0.50, 9: 0.70, 11: 0.70, 12: 0.15, 13: 0.25}
        inside = {5: 0.25, 8: 0.25, 9: 0.075, 12: 0.80, 13: 0.80}
        book, buckets = [], {}
        for b, name, kind, amount in rows:
            book.append(sens(RiskClass.EQUITY, D, str(b), name, "", kind, amount))
            rw = spot[b] if kind == "SPOT" else spot[b] / 100.0
            buckets.setdefault(str(b), []).append(((name, kind), rw * amount))

        def rho(bucket: str, f1: tuple, f2: tuple) -> float:
            if f1[0] == f2[0]:
                return 0.999  # spot against repo, same issuer
            base = inside[int(bucket)]
            return base if f1[1] == f2[1] else base * 0.999

        def gamma(b: str, c: str) -> float:
            x, y = sorted((int(b), int(c)))
            if 11 in (x, y):
                return 0.0
            if y <= 10:
                return 0.15
            return 0.75 if (x, y) == (12, 13) else 0.45

        result = sbm_capital(book)
        for scenario, name in SCEN.items():
            expected = oracle_delta(buckets, rho, gamma, name, abs_sum=frozenset({"11"}))
            self.assertAlmostEqual(only(result, RiskClass.EQUITY, D, scenario), expected, delta=1e-6 * expected)

    def test_commodity_against_brute_force(self) -> None:
        rows = [
            (2, "WTI", 1.0, "CUSHING", 4.0e7),
            (2, "WTI", 2.0, "CUSHING", -3.0e7),
            (2, "BRENT", 1.0, "SULLOM VOE", -2.0e7),
            (2, "WTI", 1.0, "HOUSTON", 1.0e7),
            (7, "GOLD", 0.0, "LONDON", 5.0e7),
            (7, "SILVER", 0.25, "LONDON", -1.0e7),
            (11, "POTASH", 1.0, "", 0.5e7),
            (11, "RARE EARTH", 1.0, "", -0.2e7),
        ]
        rw = {2: 0.35, 7: 0.20, 11: 0.50}
        cty = {2: 0.95, 7: 0.55, 11: 0.15}
        book, buckets = [], {}
        for b, name, tenor, loc, amount in rows:
            book.append(sens(RiskClass.COMMODITY, D, str(b), name, f"{tenor:g}", loc, amount))
            buckets.setdefault(str(b), []).append(((name, tenor, loc), rw[b] * amount))

        def rho(bucket: str, f1: tuple, f2: tuple) -> float:
            return (1.0 if f1[0] == f2[0] else cty[int(bucket)]) * (1.0 if f1[1] == f2[1] else 0.99) * (1.0 if f1[2] == f2[2] else 0.999)

        result = sbm_capital(book)
        for scenario, name in SCEN.items():
            expected = oracle_delta(buckets, rho, lambda b, c: 0.0 if "11" in (b, c) else 0.20, name)
            self.assertAlmostEqual(only(result, RiskClass.COMMODITY, D, scenario), expected, delta=1e-6 * expected)

    def test_fx_three_currencies_by_hand(self) -> None:
        # USD reporting: EUR and JPY are specified pairs (15% / sqrt 2), PLN is not (15%). gamma = 60%.
        book = [
            sens(RiskClass.FX, D, "EUR", "EUR", amount=1.0e8),
            sens(RiskClass.FX, D, "JPY", "JPY", amount=-0.6e8),
            sens(RiskClass.FX, D, "PLN", "PLN", amount=0.3e8),
        ]
        ws = [0.15 / R2 * 1.0e8, 0.15 / R2 * -0.6e8, 0.15 * 0.3e8]
        result = sbm_capital(book)
        for scenario, name in SCEN.items():
            g = adjust(0.60, name)
            expected = math.sqrt(sum(w * w for w in ws) + 2.0 * g * (ws[0] * ws[1] + ws[0] * ws[2] + ws[1] * ws[2]))
            self.assertAlmostEqual(only(result, RiskClass.FX, D, scenario), expected, places=4)

    def test_reporting_currency_is_not_an_fx_factor(self) -> None:
        with self.assertRaisesRegex(SensitivityError, "reporting currency"):
            sbm_capital([sens(RiskClass.FX, D, "USD", "USD", amount=1.0)])
        eur = SbmConfig(reporting_currency="EUR")
        self.assertAlmostEqual(sbm_capital([sens(RiskClass.FX, D, "USD", "USD", amount=1e8)], eur).capital, 0.15 / R2 * 1e8, places=6)


# ---------------------------------------------------------------------------
# Vega
# ---------------------------------------------------------------------------


class Vega(unittest.TestCase):
    def test_girr_vega_against_brute_force(self) -> None:
        rows = [
            ("USD", 1.0, 5.0, 3.0e6),
            ("USD", 5.0, 5.0, -2.0e6),
            ("USD", 0.5, 10.0, 1.0e6),
            ("EUR", 3.0, 1.0, -1.5e6),
            ("EUR", 10.0, 10.0, 2.5e6),
        ]
        book = [sens(RiskClass.GIRR, V, c, c, f"{o:g}", f"{u:g}", a) for c, o, u, a in rows]
        buckets = {}
        for c, o, u, a in rows:
            buckets.setdefault(c, []).append(((o, u), 1.0 * a))  # RW 100%

        def rho(_b: str, f1: tuple, f2: tuple) -> float:
            opt = math.exp(-0.01 * abs(f1[0] - f2[0]) / min(f1[0], f2[0]))
            und = math.exp(-0.01 * abs(f1[1] - f2[1]) / min(f1[1], f2[1]))
            return min(opt * und, 1.0)

        result = sbm_capital(book)
        for scenario, name in SCEN.items():
            expected = oracle_delta(buckets, rho, lambda b, c: 0.50, name)
            self.assertAlmostEqual(only(result, RiskClass.GIRR, V, scenario), expected, delta=1e-6 * expected)

    def test_equity_vega_by_hand(self) -> None:
        # Bucket 8 (large cap): RW = 55% x sqrt(20 / 10). Two names, maturities 1y and 0.5y:
        # rho = 25% x exp(-0.01 x 0.5 / 0.5) = 25% x exp(-0.01).
        book = [sens(RiskClass.EQUITY, V, "8", "TECHA", "1", "", -4.0e6), sens(RiskClass.EQUITY, V, "8", "TECHB", "0.5", "", 1.5e6)]
        rw = 0.55 * math.sqrt(2.0)
        wa, wb = rw * -4.0e6, rw * 1.5e6
        result = sbm_capital(book)
        for scenario, name in SCEN.items():
            r = adjust(0.25 * math.exp(-0.01), name)
            self.assertAlmostEqual(only(result, RiskClass.EQUITY, V, scenario), math.sqrt(wa**2 + wb**2 + 2.0 * r * wa * wb), places=4)
        small = sbm_capital([sens(RiskClass.EQUITY, V, "10", "SMALLCO", "1", "", 1.0e6)])
        self.assertAlmostEqual(small.capital, 1.0e6, places=6)  # 60-day horizon: RW capped at 100%

    def test_fx_and_commodity_vega(self) -> None:
        fx = [
            sens(RiskClass.FX, V, "EURUSD", "EURUSD", "1", "", 2.0e6),
            sens(RiskClass.FX, V, "EURUSD", "EURUSD", "3", "", -1.0e6),
            sens(RiskClass.FX, V, "USDJPY", "USDJPY", "1", "", 0.5e6),
        ]
        r = math.exp(-0.01 * 2.0 / 1.0)
        k_eur = math.sqrt(2.0e6**2 + 1.0e6**2 - 2.0 * r * 2.0e6 * 1.0e6)
        expected = math.sqrt(k_eur**2 + 0.5e6**2 + 2.0 * 0.60 * (2.0e6 - 1.0e6) * 0.5e6)
        self.assertAlmostEqual(only(sbm_capital(fx), RiskClass.FX, V, Scenario.MEDIUM), expected, places=4)
        cm = [sens(RiskClass.COMMODITY, V, "2", "WTI", "1", "", 1.0e6), sens(RiskClass.COMMODITY, V, "2", "BRENT", "1", "", -1.0e6)]
        self.assertAlmostEqual(
            only(sbm_capital(cm), RiskClass.COMMODITY, V, Scenario.MEDIUM), 1.0e6 * math.sqrt(2.0 - 2.0 * 0.95), places=4
        )

    def test_inflation_vega_is_rejected_explicitly(self) -> None:
        with self.assertRaisesRegex(SensitivityError, "not implemented"):
            sbm_capital([sens(RiskClass.GIRR, V, "USD", "USD", "1", "INFLATION", 1.0)])


# ---------------------------------------------------------------------------
# Curvature
# ---------------------------------------------------------------------------


class Curvature(unittest.TestCase):
    def test_single_factor(self) -> None:
        # One risk factor: K_b = max(CVR+, CVR-, 0) and the risk class charge is K_b.
        r = sbm_capital([sens(RiskClass.GIRR, C, "USD", "USD", up=3.0e6, down=-1.0e6)])
        self.assertAlmostEqual(r.capital, 3.0e6, places=6)
        r = sbm_capital([sens(RiskClass.EQUITY, C, "8", "TECHA", up=-2.0e6, down=-0.5e6)])
        self.assertEqual(r.capital, 0.0)  # a long option position: both scenarios gain, no curvature charge

    def test_equity_against_brute_force(self) -> None:
        rows = [
            ("8", 4.0e6, 1.0e6),
            ("8", -1.5e6, 2.5e6),
            ("8", -0.4e6, -0.3e6),
            ("5", 0.8e6, -0.2e6),
            ("12", -3.0e6, 1.2e6),
            ("12", 0.5e6, 0.4e6),
        ]
        book = [sens(RiskClass.EQUITY, C, b, f"N{i}", up=u, down=d) for i, (b, u, d) in enumerate(rows)]
        buckets = {}
        for b, u, d in rows:
            buckets.setdefault(b, []).append((u, d))
        inside = {"5": 0.25, "8": 0.25, "12": 0.80}

        def gamma(b: str, c: str) -> float:
            return 0.15 if int(b) <= 10 and int(c) <= 10 else 0.45

        result = sbm_capital(book)
        for scenario, name in SCEN.items():
            expected = oracle_curvature(buckets, lambda b: inside[b], gamma, name)
            self.assertAlmostEqual(only(result, RiskClass.EQUITY, C, scenario), expected, delta=1e-6 * expected)

    def test_two_currencies_by_hand_with_psi(self) -> None:
        # GIRR curvature: one factor per currency; gamma^2 = 25% (MAR21.101 quotes 50%^2 = 25%).
        both_positive = [
            sens(RiskClass.GIRR, C, "USD", "USD", up=3.0e6, down=1.0e6),
            sens(RiskClass.GIRR, C, "EUR", "EUR", up=4.0e6, down=0.5e6),
        ]
        self.assertAlmostEqual(
            sbm_capital(both_positive).scenario(Scenario.MEDIUM).total, math.sqrt(9e12 + 16e12 + 2 * 0.25 * 12e12), places=3
        )
        # EUR is a long-gamma book: K_EUR = 0, S_EUR = max-side sum is negative; USD positive. psi = 1, so the negative S_b offsets.
        mixed = [sens(RiskClass.GIRR, C, "USD", "USD", up=3.0e6, down=1.0e6), sens(RiskClass.GIRR, C, "EUR", "EUR", up=-2.0e6, down=-4.0e6)]
        m = sbm_capital(mixed).scenario(Scenario.MEDIUM).get(RiskClass.GIRR, C)
        self.assertEqual(m.bucket("EUR").kb, 0.0)
        self.assertEqual(m.bucket("EUR").selected, "up")  # tie at K = 0: sum CVR+ (-2m) > sum CVR- (-4m)
        self.assertAlmostEqual(m.capital, math.sqrt(9e12 + 2 * 0.25 * 3.0e6 * -2.0e6), places=3)
        # Both books long gamma: psi = 0 removes the cross term and the charge is zero.
        both_negative = [
            sens(RiskClass.GIRR, C, "USD", "USD", up=-3.0e6, down=-1.0e6),
            sens(RiskClass.GIRR, C, "EUR", "EUR", up=-2.0e6, down=-4.0e6),
        ]
        self.assertEqual(sbm_capital(both_negative).capital, 0.0)

    def test_other_bucket_and_fx_scalar(self) -> None:
        other = [sens(RiskClass.EQUITY, C, "11", "F1", up=1.0e6, down=-2.0e6), sens(RiskClass.EQUITY, C, "11", "F2", up=-0.5e6, down=3.0e6)]
        self.assertAlmostEqual(sbm_capital(other).capital, max(1.0e6, 3.0e6), places=6)  # MAR21.79(2)
        plain = sbm_capital([sens(RiskClass.FX, C, "EUR", "EUR", up=3.0e6, down=1.0e6)])
        marked = sbm_capital([sens(RiskClass.FX, C, "EUR", "EUR", l2="NO_REPORTING_CCY", up=3.0e6, down=1.0e6)])
        self.assertAlmostEqual(plain.capital, 3.0e6, places=6)
        self.assertAlmostEqual(marked.capital, 2.0e6, places=6)  # MAR21.98: divided by 1.5
        every = sbm_capital([sens(RiskClass.FX, C, "EUR", "EUR", up=3.0e6, down=1.0e6)], SbmConfig(fx_curvature_scalar_all=True))
        self.assertAlmostEqual(every.capital, 2.0e6, places=6)
        # MAR21.98 alternative: shocking the reporting currency against all others is allowed as its own bucket.
        with_reporting = sbm_capital(
            [
                sens(RiskClass.FX, C, "EUR", "EUR", up=3.0e6, down=1.0e6),
                sens(RiskClass.FX, C, "USD", "USD", up=3.0e6, down=1.0e6),
            ],
            SbmConfig(reporting_currency="USD", fx_curvature_scalar_all=True),
        )
        self.assertAlmostEqual(
            with_reporting.scenario(Scenario.MEDIUM).total,
            2.0e6 * math.sqrt(2.0 + 2.0 * 0.36),
            places=6,
        )
        with self.assertRaises(SensitivityError):
            sbm_capital([sens(RiskClass.FX, C, "USD", "USD", up=3.0e6, down=1.0e6)], SbmConfig(reporting_currency="USD"))

    def test_curvature_shock_sizes(self) -> None:
        self.assertEqual(sbm.curvature_risk_weight(RiskClass.GIRR, "NOK"), 0.017)
        self.assertAlmostEqual(sbm.curvature_risk_weight(RiskClass.GIRR, "USD"), 0.017 / R2, places=15)
        self.assertEqual(sbm.curvature_risk_weight(RiskClass.EQUITY, "8"), 0.50)
        self.assertEqual(sbm.curvature_risk_weight(RiskClass.COMMODITY, "7"), 0.20)  # FAQ1 to MAR21.99: gold moves by 20%
        self.assertEqual(sbm.curvature_risk_weight(RiskClass.CSR_NS, "11"), 0.12)
        self.assertEqual(sbm.curvature_risk_weight(RiskClass.FX, "PLN"), 0.15)
        # The 1.5% AA covered-bond option is not the highest delta weight of bucket 8 (MAR21.53: 2.5%).
        covered = SbmConfig(covered_bonds_aa=frozenset({"PF"}))
        self.assertEqual(sbm.curvature_risk_weight(RiskClass.CSR_NS, "8", covered), 0.025)


# ---------------------------------------------------------------------------
# Properties, scenarios and validation
# ---------------------------------------------------------------------------


def random_book(rng: random.Random, n: int) -> list[Sensitivity]:
    out = []
    for i in range(n):
        amount = rng.uniform(-1e7, 1e7)
        pick = rng.randrange(7)
        if pick == 0:
            ccy = rng.choice(["USD", "EUR", "BRL"])
            out.append(
                sens(
                    RiskClass.GIRR, D, ccy, ccy, rng.choice(["0.25", "1", "5", "30"]), rng.choice(["OIS", "IBOR3M"]), amount, trade=f"T{i}"
                )
            )
        elif pick == 1:
            out.append(
                sens(
                    RiskClass.CSR_NS,
                    D,
                    rng.choice(["2", "3", "11", "16", "17"]),
                    rng.choice("ABC"),
                    rng.choice(["1", "5"]),
                    rng.choice(["BOND", "CDS"]),
                    amount,
                    trade=f"T{i}",
                )
            )
        elif pick == 2:
            out.append(
                sens(
                    RiskClass.EQUITY,
                    D,
                    rng.choice(["1", "8", "11", "12"]),
                    rng.choice("ABC"),
                    "",
                    rng.choice(["SPOT", "REPO"]),
                    amount,
                    trade=f"T{i}",
                )
            )
        elif pick == 3:
            out.append(
                sens(
                    RiskClass.COMMODITY,
                    D,
                    rng.choice(["2", "7", "11"]),
                    rng.choice("ABC"),
                    rng.choice(["0", "1"]),
                    rng.choice(["X", "Y"]),
                    amount,
                    trade=f"T{i}",
                )
            )
        elif pick == 4:
            ccy = rng.choice(["EUR", "JPY", "PLN"])
            out.append(sens(RiskClass.FX, D, ccy, ccy, amount=amount, trade=f"T{i}"))
        elif pick == 5:
            out.append(
                sens(RiskClass.EQUITY, V, rng.choice(["8", "9"]), rng.choice("ABC"), rng.choice(["0.5", "3"]), "", amount, trade=f"T{i}")
            )
        else:
            out.append(
                sens(RiskClass.EQUITY, C, rng.choice(["8", "12"]), rng.choice("ABC"), up=amount, down=rng.uniform(-1e7, 1e7), trade=f"T{i}")
            )
    return out


class Properties(unittest.TestCase):
    def test_homogeneity_sign_symmetry_and_order_invariance(self) -> None:
        rng = random.Random(20261204)
        for _ in range(25):
            book = random_book(rng, 30)
            base = sbm_capital(book)
            self.assertGreaterEqual(base.capital, 0.0)
            self.assertEqual(base.capital, max(s.total for s in base.scenarios))
            scaled = sbm_capital(
                [
                    Sensitivity(
                        s.desk,
                        s.trade_id,
                        s.risk_class,
                        s.measure,
                        s.bucket,
                        s.qualifier,
                        s.label1,
                        s.label2,
                        3.0 * s.amount,
                        3.0 * s.cvr_up,
                        3.0 * s.cvr_down,
                    )
                    for s in book
                ]
            )
            self.assertAlmostEqual(scaled.capital, 3.0 * base.capital, delta=1e-9 * max(base.capital, 1.0))
            shuffled = list(book)
            rng.shuffle(shuffled)
            self.assertAlmostEqual(sbm_capital(shuffled).capital, base.capital, delta=1e-9 * max(base.capital, 1.0))
            # Delta and vega are even in the sign of the whole book; curvature is not, so drop it for this check.
            linear = [s for s in book if s.measure is not C]
            flipped = [
                Sensitivity(s.desk, s.trade_id, s.risk_class, s.measure, s.bucket, s.qualifier, s.label1, s.label2, -s.amount)
                for s in linear
            ]
            self.assertAlmostEqual(sbm_capital(flipped).capital, sbm_capital(linear).capital, delta=1e-9 * max(base.capital, 1.0))

    def test_scenario_total_is_the_sum_of_its_parts(self) -> None:
        rng = random.Random(7)
        result = sbm_capital(random_book(rng, 60))
        for scenario in result.scenarios:
            self.assertAlmostEqual(scenario.total, sum(m.capital for m in scenario.measures), places=6)
            for m in scenario.measures:
                for b in m.buckets:
                    self.assertGreaterEqual(b.kb, 0.0)

    def test_desk_standalone_sum_is_at_least_the_portfolio(self) -> None:
        # Delta and vega aggregation of netted, correlated positions: splitting the book by desk cannot reduce the
        # sum of desk-level maxima below the bank-level charge when every correlation matrix involved is PSD.
        # Use a single GIRR bucket and tenor pair plus FX, where the matrices are PSD.
        book = [
            sens(RiskClass.GIRR, D, "USD", "USD", "2", "OIS", -1e9, desk="A"),
            sens(RiskClass.GIRR, D, "USD", "USD", "10", "OIS", 8e8, desk="B"),
            sens(RiskClass.FX, D, "EUR", "EUR", amount=1e8, desk="A"),
            sens(RiskClass.FX, D, "JPY", "JPY", amount=-9e7, desk="B"),
        ]
        desks = sbm_capital_by_desk(book)
        self.assertEqual(sorted(desks), ["A", "B"])
        self.assertGreater(sum(r.capital for r in desks.values()), sbm_capital(book).capital)

    def test_empty_portfolio(self) -> None:
        r = sbm_capital([])
        self.assertEqual((r.capital, r.binding), (0.0, Scenario.MEDIUM))

    def test_high_scenario_makes_rho_above_80_percent_a_perfect_hedge(self) -> None:
        # WTI against Brent: rho = 95%, high = min(1.1875, 1) = 1, so equal and opposite WS cost nothing in the high scenario.
        book = [sens(RiskClass.COMMODITY, D, "2", "WTI", "1", "X", 1e7), sens(RiskClass.COMMODITY, D, "2", "BRENT", "1", "X", -1e7)]
        r = sbm_capital(book)
        self.assertAlmostEqual(r.scenario(Scenario.HIGH).total, 0.0, places=6)
        self.assertAlmostEqual(r.scenario(Scenario.LOW).total, 0.35 * 1e7 * math.sqrt(2.0 - 2.0 * 0.90), places=4)
        self.assertIs(r.binding, Scenario.LOW)


class Validation(unittest.TestCase):
    def check(self, pattern: str, *args, **kwargs) -> None:
        with self.assertRaisesRegex(SensitivityError, pattern):
            sbm.validate_sensitivity(sens(*args, **kwargs))

    def test_explicit_errors(self) -> None:
        self.check("unknown bucket", RiskClass.CSR_NS, D, "19", "X", "5", "CDS", 1.0)
        self.check("unknown bucket", RiskClass.EQUITY, D, "0", "X", "", "SPOT", 1.0)
        self.check("unknown bucket", RiskClass.COMMODITY, D, "energy", "X", "1", "", 1.0)
        self.check("missing tenor", RiskClass.GIRR, D, "USD", "USD", "", "OIS", 1.0)
        self.check("not a prescribed vertex", RiskClass.GIRR, D, "USD", "USD", "7", "OIS", 1.0)
        self.check("not a prescribed vertex", RiskClass.CSR_NS, D, "3", "X", "2", "CDS", 1.0)
        self.check("BOND or CDS", RiskClass.CSR_NS, D, "3", "X", "5", "", 1.0)
        self.check("SPOT or REPO", RiskClass.EQUITY, D, "8", "X", "", "", 1.0)
        self.check("same ISO currency", RiskClass.GIRR, D, "USD", "EUR", "5", "OIS", 1.0)
        self.check("no term structure", RiskClass.GIRR, D, "USD", "USD", "5", "INFLATION", 1.0)
        self.check("option maturity", RiskClass.EQUITY, V, "8", "X", "2", "", 1.0)
        self.check("currency pair", RiskClass.FX, V, "EUR", "EUR", "1", "", 1.0)
        self.check("missing qualifier", RiskClass.EQUITY, D, "8", " ", "", "SPOT", 1.0)
        # MAR21.8(5)(b): no curvature for inflation or cross-currency basis; one GIRR curvature factor per currency.
        self.check("no curvature risk", RiskClass.GIRR, C, "USD", "USD", "", "INFLATION", up=1e6)
        self.check("no curvature risk", RiskClass.GIRR, C, "USD", "USD", "", "XCCY", up=1e6)
        self.check("label1 must be empty", RiskClass.GIRR, C, "USD", "USD", "5", "", up=1e6)
        # MAR21.12: equity repo rates carry delta risk only.
        self.check("no vega or curvature", RiskClass.EQUITY, C, "8", "X", "", "REPO", up=1e6)
        self.check("no vega or curvature", RiskClass.EQUITY, V, "8", "X", "1", "REPO", 1.0)

    def test_sensitivity_record_invariants(self) -> None:
        with self.assertRaisesRegex(ValueError, "amount must be 0"):
            sens(RiskClass.EQUITY, C, "8", "X", amount=1.0, up=1.0)
        with self.assertRaisesRegex(ValueError, "only valid on curvature"):
            sens(RiskClass.EQUITY, D, "8", "X", "", "SPOT", 1.0, up=1.0)
        with self.assertRaisesRegex(ValueError, "finite"):
            sens(RiskClass.EQUITY, D, "8", "X", "", "SPOT", float("nan"))


if __name__ == "__main__":
    unittest.main(verbosity=1)
