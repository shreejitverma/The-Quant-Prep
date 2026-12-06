"""Checks of the MAR parameter tables: formula-driven tables are re-derived, structure is verified, PSD findings are reported.

Run: python 19-FRTB-Mastery/code/frtb_engine/tests/test_sa_params.py
"""

from __future__ import annotations

import importlib.util
import math
import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from frtb_engine.core import RiskClass, RiskMeasure, Scenario  # noqa: E402
from frtb_engine.sa import params as P  # noqa: E402
from frtb_engine.sa import sbm  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parents[4]


def min_eigenvalue(matrix: np.ndarray) -> float:
    return float(np.linalg.eigvalsh(matrix).min())


class ScenarioCorrelation(unittest.TestCase):
    def test_mar21_6_by_hand(self) -> None:
        # rho = 0.5: high 0.625; low max(0, 0.375) = 0.375. rho = 0.9: high capped at 1; low max(0.8, 0.675) = 0.8.
        self.assertAlmostEqual(P.scenario_correlation(0.5, Scenario.HIGH), 0.625, places=15)
        self.assertAlmostEqual(P.scenario_correlation(0.5, Scenario.LOW), 0.375, places=15)
        self.assertEqual(P.scenario_correlation(0.9, Scenario.HIGH), 1.0)
        self.assertAlmostEqual(P.scenario_correlation(0.9, Scenario.LOW), 0.8, places=15)
        self.assertEqual(P.scenario_correlation(0.0, Scenario.LOW), 0.0)

    def test_low_formula_switches_at_80_percent(self) -> None:
        # 2 rho - 1 = 0.75 rho exactly at rho = 0.8; below it the 75% branch binds, above it the 2 rho - 1 branch.
        for rho in np.linspace(0.0, 1.0, 101):
            low = P.scenario_correlation(float(rho), Scenario.LOW)
            expected = 0.75 * rho if rho <= 0.8 else 2.0 * rho - 1.0
            self.assertAlmostEqual(low, expected, places=12)
            self.assertLessEqual(low, rho + 1e-15)
            self.assertGreaterEqual(P.scenario_correlation(float(rho), Scenario.HIGH), rho)


class GirrTables(unittest.TestCase):
    def test_table2_is_the_footnote_formula_rounded(self) -> None:
        # Independent route: evaluate max(exp(-0.03 |dT| / min T), 0.4) from scratch and round to 0.1%.
        worst = 0.0
        for i, tk in enumerate(P.GIRR_TENORS):
            for j, tl in enumerate(P.GIRR_TENORS):
                formula = 1.0 if i == j else max(math.exp(-0.03 * abs(tk - tl) / min(tk, tl)), 0.40)
                published = P.GIRR_TABLE2_PUBLISHED[i][j] / 100.0
                worst = max(worst, abs(formula - published))
                self.assertAlmostEqual(round(formula, 3), published, places=9, msg=f"{tk} vs {tl}")
                self.assertAlmostEqual(P.girr_tenor_correlation(tk, tl), formula, places=15)
        self.assertLess(worst, 0.0005)

    def test_table2_symmetric(self) -> None:
        t = np.array(P.GIRR_TABLE2_PUBLISHED)
        self.assertTrue(np.array_equal(t, t.T))

    def test_risk_weights(self) -> None:
        self.assertEqual(tuple(P.GIRR_RW), P.GIRR_TENORS)
        self.assertEqual(max(P.GIRR_RW.values()), P.GIRR_RW[0.25])
        self.assertEqual(len(P.GIRR_SPECIFIED_CURRENCIES), 7)
        cfg = sbm.SbmConfig(reporting_currency="CHF")
        # USD is specified; CHF is the reporting currency; NOK is neither.
        self.assertAlmostEqual(sbm.delta_risk_weight(RiskClass.GIRR, "USD", ("USD", "5", "OIS"), cfg), 0.011 / math.sqrt(2.0), places=15)
        self.assertAlmostEqual(
            sbm.delta_risk_weight(RiskClass.GIRR, "CHF", ("CHF", "", "INFLATION"), cfg), 0.016 / math.sqrt(2.0), places=15
        )
        self.assertEqual(sbm.delta_risk_weight(RiskClass.GIRR, "NOK", ("NOK", "0.25", "OIS"), cfg), 0.017)
        self.assertEqual(sbm.delta_risk_weight(RiskClass.GIRR, "USD", ("USD", "5", "OIS"), sbm.SbmConfig(girr_sqrt2=False)), 0.011)


class CsrTables(unittest.TestCase):
    def test_bucket_counts(self) -> None:
        self.assertEqual(sorted(P.CSR_NS_RW), list(range(1, 19)))
        self.assertEqual(sorted(P.CSR_NS_BUCKETS), list(range(1, 19)))
        self.assertEqual(sorted(P.CSR_CTP_RW), list(range(1, 17)))
        self.assertEqual(sorted(P.CSR_NONCTP_RW), list(range(1, 26)))
        self.assertEqual(sorted(P.CSR_NONCTP_BUCKETS), list(range(1, 26)))

    def test_table5_cells_typed_from_the_published_table(self) -> None:
        # (bucket b, bucket c) -> gamma = rating x sector, typed by hand from MAR21.57 Table 5.
        cases = {
            (1, 2): 0.75, (1, 3): 0.10, (1, 8): 0.10, (2, 3): 0.05, (3, 6): 0.20, (4, 6): 0.25, (5, 8): 0.15, (7, 8): 0.05,
            (1, 9): 0.50 * 1.0, (3, 11): 0.50, (1, 10): 0.50 * 0.75, (4, 14): 0.50 * 0.25, (9, 10): 0.75, (11, 12): 0.05,
            (8, 9): 0.50 * 0.10, (8, 15): 0.50 * 0.05,
            (1, 16): 0.0, (16, 17): 0.0, (16, 18): 0.0, (1, 17): 0.45, (9, 18): 0.45, (8, 17): 0.45, (17, 18): 0.75,
        }  # fmt: skip
        for (b, c), expected in cases.items():
            self.assertAlmostEqual(P.csr_ns_gamma(b, c), expected, places=15, msg=f"{b},{c}")
            self.assertEqual(P.csr_ns_gamma(b, c), P.csr_ns_gamma(c, b))

    def test_table5_has_55_distinct_pairs(self) -> None:
        pairs = {(a, b) for (a, b) in P.CSR_GAMMA_SECTOR if a != b}
        self.assertEqual(len(pairs), 11 * 10)

    def test_non_ctp_multipliers(self) -> None:
        # MAR21.65 and MAR21.66 quote the bucket 9 and 17 weights as 1.25 x 0.9% and 1.75 x 0.9%.
        self.assertAlmostEqual(P.CSR_NONCTP_RW[9], 0.01125, places=15)
        self.assertAlmostEqual(P.CSR_NONCTP_RW[17], 0.01575, places=15)
        self.assertAlmostEqual(P.CSR_NONCTP_RW[16], 0.014 * 1.25, places=15)
        self.assertAlmostEqual(P.CSR_NONCTP_RW[24], 0.014 * 1.75, places=15)
        self.assertEqual(P.CSR_NONCTP_RW[25], 0.035)


class EquityCommodityFx(unittest.TestCase):
    def test_repo_weight_is_one_hundredth_of_spot(self) -> None:
        for b, rw in P.EQUITY_RW_SPOT.items():
            self.assertAlmostEqual(P.EQUITY_RW_REPO[b], rw / 100.0, places=15)

    def test_equity_gamma(self) -> None:
        self.assertEqual(P.equity_gamma(1, 10), 0.15)
        self.assertEqual(P.equity_gamma(5, 11), 0.0)
        self.assertEqual(P.equity_gamma(11, 12), 0.0)
        self.assertEqual(P.equity_gamma(12, 13), 0.75)
        self.assertEqual(P.equity_gamma(3, 12), 0.45)
        self.assertEqual(P.equity_gamma(13, 9), 0.45)

    def test_commodity(self) -> None:
        self.assertEqual(sorted(P.COMMODITY_RW), list(range(1, 12)))
        self.assertEqual(P.commodity_gamma(1, 10), 0.20)
        self.assertEqual(P.commodity_gamma(2, 11), 0.0)
        # MAR21.83 footnote 21 example: Brent 1y Le Havre against WTI 5y Oklahoma = 95% x 99% x 99.9%.
        rho = sbm.delta_correlation(RiskClass.COMMODITY, "2", ("BRENT", "1", "LE HAVRE"), ("WTI", "5", "OKLAHOMA"))
        self.assertAlmostEqual(rho, 0.95 * 0.99 * 0.999, places=15)

    def test_fx_specified_pairs(self) -> None:
        self.assertEqual(len(P.FX_SPECIFIED_AGAINST_USD), 19)
        self.assertTrue(P.fx_pair_is_specified("EUR", "USD"))
        self.assertTrue(P.fx_pair_is_specified("USD", "BRL"))
        self.assertTrue(P.fx_pair_is_specified("EUR", "AUD"))  # footnote 23 example: a first-order cross
        self.assertFalse(P.fx_pair_is_specified("PLN", "USD"))
        self.assertFalse(P.fx_pair_is_specified("EUR", "PLN"))
        self.assertAlmostEqual(sbm.delta_risk_weight(RiskClass.FX, "EUR", ("EUR", "", "")), 0.15 / math.sqrt(2.0), places=15)
        self.assertEqual(sbm.delta_risk_weight(RiskClass.FX, "PLN", ("PLN", "", "")), 0.15)


class Vega(unittest.TestCase):
    def test_table13_is_the_footnote_formula(self) -> None:
        for key, lh in P.VEGA_LIQUIDITY_HORIZON.items():
            formula = min(0.55 * math.sqrt(lh / 10.0), 1.0)
            self.assertAlmostEqual(round(formula, 4), P.VEGA_RW_PUBLISHED[key], places=12, msg=key)
        self.assertAlmostEqual(P.vega_risk_weight(RiskClass.EQUITY, "5"), 0.55 * math.sqrt(2.0), places=15)
        self.assertEqual(round(100.0 * P.vega_risk_weight(RiskClass.EQUITY, "5"), 4), 77.7817)  # published as 77.78%
        self.assertEqual(P.vega_risk_weight(RiskClass.EQUITY, "9"), 1.0)
        self.assertEqual(P.vega_risk_weight(RiskClass.EQUITY, "11"), 1.0)
        self.assertAlmostEqual(P.vega_risk_weight(RiskClass.EQUITY, "13"), 0.7778, places=4)
        self.assertEqual(P.vega_risk_weight(RiskClass.FX), 1.0)

    def test_maturity_correlation(self) -> None:
        self.assertAlmostEqual(P.vega_maturity_correlation(1.0, 5.0), math.exp(-0.04), places=15)
        self.assertEqual(P.vega_maturity_correlation(3.0, 3.0), 1.0)


class DrcAndOthers(unittest.TestCase):
    def test_drc_tables(self) -> None:
        self.assertEqual(len(P.DRC_RW), 9)
        self.assertEqual(len(P.DRC_SEC_NONCTP_BUCKETS), 1 + 11 * 4 + 1)
        self.assertEqual(P.DRC_LGD, {"EQUITY": 1.0, "NON_SENIOR": 1.0, "SENIOR": 0.75, "COVERED": 0.25})
        weights = [P.DRC_RW[r] for r in ("AAA", "AA", "A", "BBB", "BB", "B", "CCC", "DEFAULTED")]
        self.assertEqual(weights, sorted(weights))

    def test_ssa_tables(self) -> None:
        self.assertEqual(len(P.SSA_MATURITY_BANDS), 13)
        self.assertEqual([z for _, _, z in P.SSA_MATURITY_BANDS], [1] * 4 + [2] * 3 + [3] * 6)
        self.assertEqual(P.SSA_SCALING, {"interest_rate": 1.3, "equity": 3.5, "commodity": 1.9, "fx": 1.2})


class PositiveSemiDefiniteness(unittest.TestCase):
    """The text prescribes correlations pair by pair; nothing guarantees a valid matrix. These tests record what is true."""

    def gamma(self, risk_class: RiskClass, buckets: list[str], scenario: Scenario, measure: RiskMeasure = RiskMeasure.DELTA) -> np.ndarray:
        return sbm.gamma_matrix(risk_class, measure, buckets, scenario) + np.eye(len(buckets))

    def test_girr_tenor_matrix_is_not_psd(self) -> None:
        # Straight from the published Table 2: two negative eigenvalues, so K_b^2 can be negative before the floor.
        published = np.array(P.GIRR_TABLE2_PUBLISHED) / 100.0
        eigenvalues = np.linalg.eigvalsh(published)
        print(f"  GIRR Table 2 as published: eigenvalues {eigenvalues[0]:+.4f}, {eigenvalues[1]:+.4f}, {eigenvalues[2]:+.4f}, ...")
        self.assertEqual(int((eigenvalues < -1e-6).sum()), 2)
        self.assertAlmostEqual(float(eigenvalues[0]), -0.1651, places=4)
        self.assertAlmostEqual(float(eigenvalues[1]), -0.1061, places=4)
        # An explicit witness: weighted sensitivities of +/-1 across the ten tenors with a negative quadratic form.
        ws = np.array([-1, 0, 1, 1, 0, -1, -1, -1, 1, 1], dtype=float)
        by_loops = sum(ws[i] * ws[j] * published[i][j] for i in range(10) for j in range(10))
        self.assertAlmostEqual(by_loops, -1.044, places=9)
        self.assertAlmostEqual(float(ws @ published @ ws), by_loops, places=9)
        keys = [("USD", sbm.tenor_label(t), "OIS") for t in P.GIRR_TENORS]
        found = {}
        for scenario in Scenario:
            found[scenario] = min_eigenvalue(sbm.correlation_matrix(RiskClass.GIRR, RiskMeasure.DELTA, "USD", keys, scenario))
            print(f"  GIRR tenor rho (unrounded formula), {scenario.value}: min eigenvalue {found[scenario]:+.6f}")
        self.assertTrue(all(v < -0.03 for v in found.values()))
        # The 40% floor is not the cause: the unfloored kernel exp(-theta |dT| / min T) is not positive definite either.
        t = np.array(P.GIRR_TENORS)
        unfloored = np.exp(-0.03 * np.abs(t[:, None] - t[None, :]) / np.minimum(t[:, None], t[None, :]))
        self.assertAlmostEqual(min_eigenvalue(unfloored), -0.149534, places=6)

    def test_csr_gamma_is_not_psd_in_medium_and_high(self) -> None:
        buckets = [str(b) for b in range(1, 19)]
        found = {s: min_eigenvalue(self.gamma(RiskClass.CSR_NS, buckets, s)) for s in Scenario}
        for scenario, value in found.items():
            print(f"  CSR non-securitisation gamma, {scenario.value}: min eigenvalue {value:+.6f}")
        self.assertAlmostEqual(found[Scenario.MEDIUM], -0.220290, places=6)
        self.assertAlmostEqual(found[Scenario.HIGH], -0.525362, places=6)
        self.assertAlmostEqual(found[Scenario.LOW], 0.084783, places=6)

    def test_equity_and_commodity_gamma(self) -> None:
        eq = {s: min_eigenvalue(self.gamma(RiskClass.EQUITY, [str(b) for b in range(1, 14)], s)) for s in Scenario}
        cm = {s: min_eigenvalue(self.gamma(RiskClass.COMMODITY, [str(b) for b in range(1, 12)], s)) for s in Scenario}
        for scenario in Scenario:
            print(f"  equity gamma, {scenario.value}: {eq[scenario]:+.6f}; commodity gamma, {scenario.value}: {cm[scenario]:+.6f}")
        self.assertTrue(all(v > 0.0 for v in cm.values()))
        self.assertGreater(eq[Scenario.MEDIUM], 0.0)
        self.assertGreater(eq[Scenario.LOW], 0.0)
        self.assertAlmostEqual(eq[Scenario.HIGH], -0.230874, places=6)  # 45% x 1.25 and 75% x 1.25 are jointly inconsistent

    def test_single_parameter_matrices_are_psd(self) -> None:
        # GIRR (50%) and FX (60%) gamma are equicorrelation matrices: PSD for any rho in [0, 1], in all three scenarios.
        for risk_class, names in (
            (RiskClass.GIRR, ["USD", "EUR", "JPY", "GBP", "CHF"]),
            (RiskClass.FX, ["EUR", "JPY", "GBP", "CHF", "PLN"]),
        ):
            for scenario in Scenario:
                self.assertGreater(min_eigenvalue(self.gamma(risk_class, names, scenario)), 0.0)


class Section17Comparison(unittest.TestCase):
    """Compare every shared table with the section 17 overview script and fail on any discrepancy."""

    def test_tables_agree(self) -> None:
        path = REPO_ROOT / "17-Regulatory-Capital-Basel-and-FRTB" / "code" / "frtb_sbm.py"
        if not path.exists():
            self.skipTest("section 17 script not present")
        spec = importlib.util.spec_from_file_location("frtb_sbm_section17", path)
        assert spec and spec.loader
        old = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = old
        spec.loader.exec_module(old)
        self.assertEqual(dict(old.GIRR_RW), P.GIRR_RW)
        self.assertEqual(old.GIRR_RW_INFLATION_XCCY, P.GIRR_RW_INFLATION)
        self.assertEqual(dict(old.CSR_NS_RW), P.CSR_NS_RW)
        self.assertEqual(dict(old.CSR_CTP_RW), P.CSR_CTP_RW)
        for b, rw in P.CSR_NONCTP_RW.items():
            self.assertAlmostEqual(old.CSR_NONCTP_RW[b], rw, places=15)
        self.assertEqual(dict(old.EQ_RW_SPOT), P.EQUITY_RW_SPOT)
        self.assertEqual(dict(old.CTY_RW), P.COMMODITY_RW)
        self.assertEqual(dict(old.CTY_RHO), P.COMMODITY_RHO_CTY)
        self.assertEqual(old.FX_RW, P.FX_RW)
        self.assertEqual(old.VEGA_RW_SIGMA, P.VEGA_RW_SIGMA)
        self.assertEqual({k.upper().replace("-", "_"): v for k, v in old.DRC_LGD.items()}, P.DRC_LGD)
        self.assertEqual({k.upper(): v for k, v in old.DRC_RW.items()}, P.DRC_RW)
        self.assertEqual(old.RRAO_RW, {"exotic": P.RRAO_RW_EXOTIC, "other": P.RRAO_RW_OTHER})
        for b in range(1, 19):
            for c in range(1, 19):
                self.assertAlmostEqual(old.csr_ns_gamma(str(b), str(c)), P.csr_ns_gamma(b, c), places=15, msg=f"{b},{c}")


# ---------------------------------------------------------------------------
# The published tables, extracted mechanically from the bis.org chapter pages fetched on 2026-12-04 (cell text verbatim).
# They are a second, independent transcription: params.py was typed by hand from the same pages.
# ---------------------------------------------------------------------------

BIS_GIRR_RW = ["1.7%", "1.7%", "1.6%", "1.3%", "1.2%", "1.1%", "1.1%", "1.1%", "1.1%", "1.1%"]
BIS_GIRR_TABLE2 = [
    ["100.0%", "97.0%", "91.4%", "81.1%", "71.9%", "56.6%", "40.0%", "40.0%", "40.0%", "40.0%"],
    ["97.0%", "100.0%", "97.0%", "91.4%", "86.1%", "76.3%", "56.6%", "41.9%", "40.0%", "40.0%"],
    ["91.4%", "97.0%", "100.0%", "97.0%", "94.2%", "88.7%", "76.3%", "65.7%", "56.6%", "41.9%"],
    ["81.1%", "91.4%", "97.0%", "100.0%", "98.5%", "95.6%", "88.7%", "82.3%", "76.3%", "65.7%"],
    ["71.9%", "86.1%", "94.2%", "98.5%", "100.0%", "98.0%", "93.2%", "88.7%", "84.4%", "76.3%"],
    ["56.6%", "76.3%", "88.7%", "95.6%", "98.0%", "100.0%", "97.0%", "94.2%", "91.4%", "86.1%"],
    ["40.0%", "56.6%", "76.3%", "88.7%", "93.2%", "97.0%", "100.0%", "98.5%", "97.0%", "94.2%"],
    ["40.0%", "41.9%", "65.7%", "82.3%", "88.7%", "94.2%", "98.5%", "100.0%", "99.0%", "97.0%"],
    ["40.0%", "40.0%", "56.6%", "76.3%", "84.4%", "91.4%", "97.0%", "99.0%", "100.0%", "98.5%"],
    ["40.0%", "40.0%", "41.9%", "65.7%", "76.3%", "86.1%", "94.2%", "97.0%", "98.5%", "100.0%"],
]
BIS_CSR_NS_RW = [
    "0.5%",
    "1.0%",
    "5.0%",
    "3.0%",
    "3.0%",
    "2.0%",
    "1.5%",
    "2.5%",
    "2.0%",
    "4.0%",
    "12.0%",
    "7.0%",
    "8.5%",
    "5.5%",
    "5.0%",
    "12.0%",
    "1.5%",
    "5.0%",
]
BIS_CSR_TABLE5 = [
    ["1 / 9", "", "75%", "10%", "20%", "25%", "20%", "15%", "10%", "0%", "45%", "45%"],
    ["2 / 10", "", "", "5%", "15%", "20%", "15%", "10%", "10%", "0%", "45%", "45%"],
    ["3 / 11", "", "", "", "5%", "15%", "20%", "5%", "20%", "0%", "45%", "45%"],
    ["4 / 12", "", "", "", "", "20%", "25%", "5%", "5%", "0%", "45%", "45%"],
    ["5 / 13", "", "", "", "", "", "25%", "5%", "15%", "0%", "45%", "45%"],
    ["6 / 14", "", "", "", "", "", "", "5%", "20%", "0%", "45%", "45%"],
    ["7 / 15", "", "", "", "", "", "", "", "5%", "0%", "45%", "45%"],
    ["8", "", "", "", "", "", "", "", "", "0%", "45%", "45%"],
    ["16", "", "", "", "", "", "", "", "", "", "0%", "0%"],
    ["17", "", "", "", "", "", "", "", "", "", "", "75%"],
    ["18", "", "", "", "", "", "", "", "", "", "", ""],
]
BIS_CSR_CTP_RW = [
    "4.0%",
    "4.0%",
    "8.0%",
    "5.0%",
    "4.0%",
    "3.0%",
    "2.0%",
    "6.0%",
    "13.0%",
    "13.0%",
    "16.0%",
    "10.0%",
    "12.0%",
    "12.0%",
    "12.0%",
    "13.0%",
]
BIS_CSR_NONCTP_RW_1_TO_8 = ["0.9%", "1.5%", "2.0%", "2.0%", "0.8%", "1.2%", "1.2%", "1.4%"]
BIS_EQUITY_RW = [
    ["55%", "0.55%"],
    ["60%", "0.60%"],
    ["45%", "0.45%"],
    ["55%", "0.55%"],
    ["30%", "0.30%"],
    ["35%", "0.35%"],
    ["40%", "0.40%"],
    ["50%", "0.50%"],
    ["70%", "0.70%"],
    ["50%", "0.50%"],
    ["70%", "0.70%"],
    ["15%", "0.15%"],
    ["25%", "0.25%"],
]
BIS_COMMODITY_RW = ["30%", "35%", "60%", "80%", "40%", "45%", "20%", "35%", "25%", "35%", "50%"]
BIS_COMMODITY_RHO = ["55%", "95%", "40%", "80%", "60%", "65%", "55%", "45%", "15%", "40%", "15%"]
BIS_VEGA_TABLE13 = [
    ["GIRR", "60", "100%"],
    ["CSR non-securitisations", "120", "100%"],
    ["CSR securitisations (CTP)", "120", "100%"],
    ["CSR securitisations (non-CTP)", "120", "100%"],
    ["Equity (large cap and indices)", "20", "77.78%"],
    ["Equity (small cap and other sector)", "60", "100%"],
    ["Commodity", "120", "100%"],
    ["FX", "40", "100%"],
]
BIS_DRC_RW = [
    ["AAA", "0.5%"],
    ["AA", "2%"],
    ["A", "3%"],
    ["BBB", "6%"],
    ["BB", "15%"],
    ["B", "30%"],
    ["CCC", "50%"],
    ["Unrated", "15%"],
    ["Defaulted", "100%"],
]
BIS_MAR40_TABLE4 = [
    ["1 month or less", "0.00%"],
    ["1 to 3 months", "0.20%"],
    ["3 to 6 months", "0.40%"],
    ["6 to 12 months", "0.70%"],
    ["1 to 2 years", "1.25%"],
    ["2 to 3 years", "1.75%"],
    ["3 to 4 years", "2.25%"],
    ["4 to 5 years", "2.75%"],
    ["5 to 7 years", "3.25%"],
    ["7 to 10 years", "3.75%"],
    ["10 to 15 years", "4.50%"],
    ["15 to 20 years", "5.25%"],
    ["Over 20 years", "6.00%"],
]


def pct(text: str) -> float:
    assert text.endswith("%"), text
    return float(text[:-1]) / 100.0


class PublishedTables(unittest.TestCase):
    def assert_table(self, published: list[str], ours: list[float]) -> None:
        self.assertEqual(len(published), len(ours))
        for i, (text, value) in enumerate(zip(published, ours, strict=True)):
            self.assertAlmostEqual(pct(text), value, places=12, msg=f"entry {i + 1}: published {text}")

    def test_risk_weight_tables(self) -> None:
        self.assert_table(BIS_GIRR_RW, [P.GIRR_RW[t] for t in P.GIRR_TENORS])  # MAR21.42 Table 1
        self.assert_table(BIS_CSR_NS_RW, [P.CSR_NS_RW[b] for b in range(1, 19)])  # MAR21.53 Table 4
        self.assert_table(BIS_CSR_CTP_RW, [P.CSR_CTP_RW[b] for b in range(1, 17)])  # MAR21.59 Table 6
        self.assert_table(BIS_CSR_NONCTP_RW_1_TO_8, [P.CSR_NONCTP_RW[b] for b in range(1, 9)])  # MAR21.64 Table 8
        self.assert_table([row[0] for row in BIS_EQUITY_RW], [P.EQUITY_RW_SPOT[b] for b in range(1, 14)])  # MAR21.77 Table 10
        self.assert_table([row[1] for row in BIS_EQUITY_RW], [P.EQUITY_RW_REPO[b] for b in range(1, 14)])
        self.assert_table(BIS_COMMODITY_RW, [P.COMMODITY_RW[b] for b in range(1, 12)])  # MAR21.82 Table 11
        self.assert_table(BIS_COMMODITY_RHO, [P.COMMODITY_RHO_CTY[b] for b in range(1, 12)])  # MAR21.83 Table 12

    def test_girr_table2(self) -> None:
        for i, row in enumerate(BIS_GIRR_TABLE2):
            self.assert_table(row, [x / 100.0 for x in P.GIRR_TABLE2_PUBLISHED[i]])  # MAR21.46 Table 2

    def test_csr_table5(self) -> None:
        # MAR21.57 Table 5 is published as an upper triangle; each row lists its sector group then one cell per column.
        groups = [row[0].replace(" ", "") for row in BIS_CSR_TABLE5]
        self.assertEqual(tuple(groups), P.CSR_SECTOR_GROUPS)
        cells = 0
        for i, row in enumerate(BIS_CSR_TABLE5):
            for j, text in enumerate(row[1:]):
                if text:
                    self.assertGreater(j, i)
                    self.assertAlmostEqual(
                        pct(text), P.CSR_GAMMA_SECTOR[(groups[i], groups[j])], places=12, msg=f"{groups[i]} x {groups[j]}"
                    )
                    cells += 1
        self.assertEqual(cells, 55)

    def test_vega_table13(self) -> None:
        keys = list(P.VEGA_LIQUIDITY_HORIZON)
        self.assertEqual(len(BIS_VEGA_TABLE13), len(keys))
        for (name, horizon, weight), key in zip(BIS_VEGA_TABLE13, keys, strict=True):
            self.assertEqual(int(horizon), P.VEGA_LIQUIDITY_HORIZON[key], msg=name)
            self.assertAlmostEqual(pct(weight), P.VEGA_RW_PUBLISHED[key], places=12, msg=name)

    def test_drc_and_mar40(self) -> None:
        self.assertEqual({name.upper(): pct(weight) for name, weight in BIS_DRC_RW}, P.DRC_RW)  # MAR22.24 Table 2
        self.assert_table([weight for _, weight in BIS_MAR40_TABLE4], [w for _, w, _ in P.SSA_MATURITY_BANDS])  # MAR40.26 Table 4


if __name__ == "__main__":
    unittest.main(verbosity=1)
