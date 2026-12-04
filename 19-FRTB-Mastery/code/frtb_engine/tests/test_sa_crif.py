"""Tests of the CRIF-style reader and writer, and of the SA total.

Run: python 19-FRTB-Mastery/code/frtb_engine/tests/test_sa_crif.py
"""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from frtb_engine import crif  # noqa: E402
from frtb_engine.core import RiskClass, RiskMeasure, Sensitivity  # noqa: E402
from frtb_engine.sa.capital import SaPortfolio, standardised_by_desk, standardised_capital  # noqa: E402
from frtb_engine.sa.drc import DrcPosition, SecDrcPosition  # noqa: E402
from frtb_engine.sa.rrao import EXOTIC, OTHER, RraoPosition  # noqa: E402
from frtb_engine.sa.sbm import SbmConfig  # noqa: E402

D, V, C = RiskMeasure.DELTA, RiskMeasure.VEGA, RiskMeasure.CURVATURE


def portfolio() -> SaPortfolio:
    return SaPortfolio(
        sensitivities=(
            Sensitivity("RATES", "IRS1", RiskClass.GIRR, D, "USD", "USD", "5", "OIS", 1.25e8),
            Sensitivity("RATES", "IRS1", RiskClass.GIRR, D, "USD", "USD", "", "XCCY", -3.0e7),
            Sensitivity("RATES", "SWO1", RiskClass.GIRR, V, "USD", "USD", "1", "10", 2.0e6),
            Sensitivity("RATES", "SWO1", RiskClass.GIRR, C, "USD", "USD", "", "", 0.0, 4.0e5, -1.0e5),
            Sensitivity("CREDIT", "CDS1", RiskClass.CSR_NS, D, "3", "BANKA", "5", "CDS", 6.0e7),
            Sensitivity("EQD", "OPT1", RiskClass.EQUITY, D, "8", "TECHA", "", "SPOT", -3.0e7),
            Sensitivity("EQD", "OPT1", RiskClass.EQUITY, V, "8", "TECHA", "1", "", -4.0e6),
            Sensitivity("EQD", "OPT1", RiskClass.EQUITY, C, "8", "TECHA", "", "", 0.0, 2.5e6, 1.5e6),
            Sensitivity("FXO", "FXO1", RiskClass.FX, C, "EUR", "EUR", "", "NO_REPORTING_CCY", 0.0, 3.0e5, 1.0e5),
            Sensitivity("FXO", "FXO1", RiskClass.FX, V, "EURJPY", "EURJPY", "0.5", "", 1.0e6),
            Sensitivity("COMM", "FUT1", RiskClass.COMMODITY, D, "2", "WTI", "0.25", "CUSHING", 1.0e7),
        ),
        drc_non_securitisation=(
            DrcPosition("CREDIT", "BOND1", "BANKA", "corporates", "A", "SENIOR", 2.0e7, -4.0e5, 3.0),
            DrcPosition("CREDIT", "CALL1", "BANKA", "corporates", "A", "SENIOR", 0.0, 2.0e5, 0.5, "LONG"),
            DrcPosition("RATES", "UST1", "USGOV", "sovereigns", "AA", "SENIOR", 5.0e7, 0.0, 10.0, "", None, 0.0),
        ),
        drc_securitisation_non_ctp=(SecDrcPosition("CREDIT", "RMBS1", "residential MBS / Europe", "POOL1-A", 1.0e7, 0.02, 4.0),),
        drc_securitisation_ctp=(SecDrcPosition("CREDIT", "TR1", "CDX.NA.IG", "S40 3-7", -5.0e6, 0.08, 5.0),),
        rrao=(RraoPosition("EQD", "BARR1", OTHER, 1.0e8), RraoPosition("EQD", "VARSWAP1", EXOTIC, 2.0e7, False, True)),
    )


class RoundTrip(unittest.TestCase):
    def test_write_then_read_is_identity(self) -> None:
        original = portfolio()
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "book.csv"
            crif.write_crif(path, original)
            header = path.read_text(encoding="utf-8").splitlines()[0].split(",")
            self.assertEqual(tuple(header), crif.COLUMNS)
            self.assertEqual(
                header[:10],
                ["Desk", "TradeID", "RiskType", "Qualifier", "Bucket", "Label1", "Label2", "Amount", "AmountCurrency", "AmountUSD"],
            )
            back = crif.read_crif(path)
        self.assertEqual(back, original)
        self.assertEqual(standardised_capital(back).capital, standardised_capital(original).capital)

    def test_total_is_sum_of_components_and_rwa(self) -> None:
        result = standardised_capital(portfolio())
        self.assertAlmostEqual(result.capital, result.sbm.capital + result.drc.capital + result.rrao.capital, places=6)
        self.assertAlmostEqual(result.rwa, 12.5 * result.capital, places=6)
        # RRAO by hand: 0.1% x 100m + 1.0% x 20m (a listed instrument with an exotic underlying stays in).
        self.assertAlmostEqual(result.rrao.capital, 100_000.0 + 200_000.0, places=6)
        # DRC non-securitisation by hand: BANKA long = 0.75 x 20m - 0.4m = 14.6m, plus the call 0.2m scaled by 0.5; RW(A) = 3%. USGOV at 0%.
        self.assertAlmostEqual(result.drc.non_securitisation.capital, 0.03 * (14.6e6 + 0.1e6), places=6)
        self.assertAlmostEqual(result.drc.securitisation_non_ctp.capital, 0.02 * 1.0e7, places=6)
        self.assertEqual(result.drc.securitisation_ctp.capital, 0.0)  # short only

    def test_by_desk(self) -> None:
        p = portfolio()
        self.assertEqual(p.desks, ("COMM", "CREDIT", "EQD", "FXO", "RATES"))
        desks = standardised_by_desk(p)
        self.assertEqual(tuple(desks), p.desks)
        self.assertAlmostEqual(desks["COMM"].capital, 0.35 * 1.0e7, places=6)
        self.assertEqual(desks["COMM"].drc.capital, 0.0)
        self.assertAlmostEqual(standardised_capital(p.for_desks(p.desks)).capital, standardised_capital(p).capital, places=9)


BASE = dict.fromkeys(crif.COLUMNS, "")


def row(**kw: str) -> dict[str, str]:
    return {**BASE, "Desk": "D", "TradeID": "T", **kw}


class Errors(unittest.TestCase):
    def check(self, pattern: str, config: SbmConfig | None = None, **kw: str) -> None:
        with self.assertRaisesRegex(crif.CrifError, pattern):
            crif.parse_rows([row(**kw)], config or SbmConfig())

    def test_explicit_errors_carry_the_row_number(self) -> None:
        good = row(RiskType="GIRR_DELTA", Qualifier="USD", Bucket="USD", Label1="5", Label2="OIS", Amount="1", AmountCurrency="USD")
        bad = row(RiskType="EQ_DELTA", Qualifier="X", Bucket="14", Label2="SPOT", Amount="1", AmountCurrency="USD")
        with self.assertRaises(crif.CrifError) as ctx:
            crif.parse_rows([good, bad])
        self.assertEqual(ctx.exception.row, 3)
        self.assertIn("unknown bucket", str(ctx.exception))

    def test_each_error(self) -> None:
        self.check("unknown RiskType", RiskType="GIRR_GAMMA", Qualifier="USD", Bucket="USD")
        self.check("missing tenor", RiskType="GIRR_DELTA", Qualifier="USD", Bucket="USD", Label2="OIS", Amount="1", AmountCurrency="USD")
        self.check(
            "not a prescribed vertex",
            RiskType="CSR_NONSEC_DELTA",
            Qualifier="X",
            Bucket="3",
            Label1="7",
            Label2="CDS",
            Amount="1",
            AmountCurrency="USD",
        )
        self.check("missing Amount", RiskType="FX_DELTA", Qualifier="EUR", Bucket="EUR", AmountCurrency="USD")
        self.check("not a number", RiskType="FX_DELTA", Qualifier="EUR", Bucket="EUR", Amount="1,5", AmountCurrency="USD")
        self.check("must be finite", RiskType="FX_DELTA", Qualifier="EUR", Bucket="EUR", Amount="nan", AmountCurrency="USD")
        self.check("missing AmountCurrency", RiskType="FX_DELTA", Qualifier="EUR", Bucket="EUR", Amount="1")
        self.check("cannot be expressed in the reporting currency", SbmConfig(reporting_currency="CHF"),
                   RiskType="FX_DELTA", Qualifier="EUR", Bucket="EUR", Amount="1", AmountCurrency="EUR", AmountUSD="1.1")  # fmt: skip
        self.check("wrong convention", RiskType="EQ_CURV", Qualifier="X", Bucket="8", Amount="5", CVRUp="1", CVRDown="1")
        self.check("missing CVRUp", RiskType="EQ_CURV", Qualifier="X", Bucket="8", CVRDown="1")
        self.check(
            "only curvature rows",
            RiskType="EQ_DELTA",
            Qualifier="X",
            Bucket="8",
            Label2="SPOT",
            Amount="1",
            AmountCurrency="USD",
            CVRUp="1",
        )
        self.check("wrong sign convention", RiskType="RRAO_OTHER", Notional="-5")
        self.check("missing Notional", RiskType="RRAO_EXOTIC")
        self.check("not valid for an RRAO", RiskType="RRAO_EXOTIC", Notional="5", Flag="NETTED")
        self.check(
            "unknown DRC bucket", RiskType="DRC_NONSEC", Qualifier="X", Bucket="banks", CreditQuality="A", Seniority="SENIOR", Notional="1"
        )
        self.check(
            "credit quality",
            RiskType="DRC_NONSEC",
            Qualifier="X",
            Bucket="corporates",
            CreditQuality="A+",
            Seniority="SENIOR",
            Notional="1",
        )
        self.check(
            "wrong sign convention",
            RiskType="DRC_NONSEC",
            Qualifier="X",
            Bucket="corporates",
            CreditQuality="A",
            Seniority="SENIOR",
            Notional="-1",
            Flag="LONG",
        )
        self.check("missing RiskWeight", RiskType="DRC_SECNONCTP", Qualifier="K", Bucket="corporates", Amount="1", AmountCurrency="USD")
        self.check(
            "unknown bucket", RiskType="DRC_SECNONCTP", Qualifier="K", Bucket="RMBS", Amount="1", AmountCurrency="USD", RiskWeight="0.1"
        )
        self.check("missing Qualifier", RiskType="EQ_DELTA", Bucket="8", Label2="SPOT", Amount="1", AmountCurrency="USD")
        self.check("missing Desk", Desk="", RiskType="RRAO_OTHER", Notional="5")

    def test_amount_usd_is_used_for_a_usd_reporting_bank(self) -> None:
        p = crif.parse_rows([row(RiskType="FX_DELTA", Qualifier="EUR", Bucket="EUR", Amount="100", AmountCurrency="EUR", AmountUSD="110")])
        self.assertEqual(p.sensitivities[0].amount, 110.0)

    def test_non_tranched_ctp_takes_the_rating_weight(self) -> None:
        p = crif.parse_rows(
            [
                row(
                    RiskType="DRC_SECCTP",
                    Qualifier="CDX.IG.S40 index",
                    Bucket="CDX.NA.IG",
                    Amount="100",
                    AmountCurrency="USD",
                    CreditQuality="BBB",
                )
            ]
        )
        self.assertEqual(p.drc_securitisation_ctp[0].risk_weight, 0.06)  # MAR22.43

    def test_header_checks(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "bad.csv"
            path.write_text("Desk,TradeID,RiskType,Qualifier\nD,T,FX_DELTA,EUR\n", encoding="utf-8")
            with self.assertRaisesRegex(crif.CrifError, "missing column"):
                crif.read_crif(path)
            path.write_text("Desk,TradeID,RiskType,Qualifier,Bucket,Gamma\n", encoding="utf-8")
            with self.assertRaisesRegex(crif.CrifError, "unknown column"):
                crif.read_crif(path)


if __name__ == "__main__":
    unittest.main(verbosity=1)
