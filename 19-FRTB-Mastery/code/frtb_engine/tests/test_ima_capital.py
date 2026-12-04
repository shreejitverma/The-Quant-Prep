"""Independent-oracle tests for frtb_engine.ima.capital (MAR33.13 to MAR33.15, MAR33.40 to MAR33.46).

Oracles: literal hand arithmetic for every formula, written out in the comments, and exact
fractions where a ratio is involved.
"""

from __future__ import annotations

import sys
import unittest
from fractions import Fraction
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from frtb_engine.ima import capital  # noqa: E402
from frtb_engine.ima.capital import EsTriple  # noqa: E402
from frtb_engine.ima.types import BroadRiskClass, DeskRecord, Zone  # noqa: E402


class ImccTests(unittest.TestCase):
    def test_imcc_by_hand(self) -> None:
        # IMCC(C) = 100; class charges 60 + 50 + 30 = 140; IMCC = 0.5 x 100 + 0.5 x 140 = 120.
        result = capital.imcc(100.0, {BroadRiskClass.INTEREST_RATE: 60.0, BroadRiskClass.CREDIT_SPREAD: 50.0, BroadRiskClass.FX: 30.0})
        self.assertAlmostEqual(result.constrained, 140.0, places=12)
        self.assertAlmostEqual(result.total, 120.0, places=12)
        # With no diversification across classes the constrained sum equals IMCC(C) and so does IMCC.
        flat = capital.imcc(140.0, {BroadRiskClass.EQUITY: 140.0})
        self.assertAlmostEqual(flat.total, 140.0, places=12)

    def test_imcc_from_es_triples(self) -> None:
        # Portfolio: 80 x max(1, 50 / 40) = 100.
        # Rates: 45 x max(1, 30 / 20) = 67.5. Equity: 40 x max(1, 18 / 24) = 40 (floored ratio).
        result = capital.imcc_from_es(
            EsTriple(80.0, 50.0, 40.0),
            {BroadRiskClass.INTEREST_RATE: EsTriple(45.0, 30.0, 20.0), BroadRiskClass.EQUITY: EsTriple(40.0, 18.0, 24.0)},
        )
        self.assertAlmostEqual(result.unconstrained, 100.0, places=12)
        self.assertAlmostEqual(result.by_class[BroadRiskClass.INTEREST_RATE], 67.5, places=12)
        self.assertAlmostEqual(result.by_class[BroadRiskClass.EQUITY], 40.0, places=12)
        self.assertAlmostEqual(result.total, 0.5 * 100.0 + 0.5 * 107.5, places=12)

    def test_rho_extremes(self) -> None:
        by_class = {BroadRiskClass.INTEREST_RATE: 60.0, BroadRiskClass.FX: 70.0}
        self.assertAlmostEqual(capital.imcc(100.0, by_class, rho=1.0).total, 100.0, places=12)
        self.assertAlmostEqual(capital.imcc(100.0, by_class, rho=0.0).total, 130.0, places=12)
        with self.assertRaises(ValueError):
            capital.imcc(-1.0, by_class)


class ModelledCapitalTests(unittest.TestCase):
    def test_average_dominates_in_calm_conditions(self) -> None:
        # Flat IMCC 100 and SES 20: latest = 120, averaged = 1.5 x 100 + 20 = 170.
        result = capital.modelled_capital([100.0] * 60, [20.0] * 60)
        self.assertAlmostEqual(result.most_recent, 120.0, places=12)
        self.assertAlmostEqual(result.averaged, 170.0, places=12)
        self.assertAlmostEqual(result.value, 170.0, places=12)

    def test_spike_makes_the_latest_observation_bind(self) -> None:
        # 59 days at IMCC 100 then one day at 400, SES 20 throughout.
        # averaged = 1.5 x (59 x 100 + 400) / 60 + 20 = 1.5 x 105 + 20 = 177.5; latest = 420.
        result = capital.modelled_capital([100.0] * 59 + [400.0], [20.0] * 60)
        self.assertAlmostEqual(result.averaged, 177.5, places=12)
        self.assertAlmostEqual(result.value, 420.0, places=12)

    def test_only_the_last_60_days_and_multiplier_on_imcc_only(self) -> None:
        imcc_series = [1000.0] * 30 + [100.0] * 60
        ses_series = [500.0] * 30 + [20.0] * 60
        result = capital.modelled_capital(imcc_series, ses_series, multiplier=2.0)
        self.assertAlmostEqual(result.averaged, 2.0 * 100.0 + 20.0, places=12)  # SES is not multiplied
        with self.assertRaises(ValueError):
            capital.modelled_capital([100.0], [20.0], multiplier=1.4)  # MAR33.42: never below 1.5
        with self.assertRaises(ValueError):
            capital.modelled_capital([100.0, 100.0], [20.0])

    def test_total_ima_capital(self) -> None:
        modelled, drc = capital.total_ima_capital([100.0] * 60, [20.0] * 60, [50.0] * 11 + [80.0])
        self.assertAlmostEqual(modelled.value + drc, 170.0 + 80.0, places=12)


class SurchargeAndAggregationTests(unittest.TestCase):
    SA = {"rates": 120.0, "credit": 80.0, "equity": 50.0, "exotics": 60.0}
    ZONES = {"rates": Zone.GREEN, "credit": Zone.AMBER, "equity": Zone.AMBER, "exotics": Zone.RED}

    def test_k_and_surcharge_by_hand(self) -> None:
        # Amber SA = 80 + 50 = 130; green and amber SA = 250; k = 0.5 x 130 / 250 = 0.26.
        # SA_G,A = 230 (diversified), IMA_G,A = 150: surcharge = 0.26 x 80 = 20.8.
        result = capital.amber_surcharge(self.SA, self.ZONES, sa_ga=230.0, ima_ga=150.0)
        self.assertEqual(Fraction(1, 2) * Fraction(130, 250), Fraction(13, 50))
        self.assertAlmostEqual(result.k, 0.26, places=12)
        self.assertAlmostEqual(result.amount, 20.8, places=12)

    def test_surcharge_bounds(self) -> None:
        # No amber desk: no surcharge. All amber: k = 0.5. Model above SA: surcharge floored at zero.
        all_green = dict.fromkeys(self.SA, Zone.GREEN)
        self.assertEqual(capital.amber_surcharge(self.SA, all_green, 230.0, 150.0).amount, 0.0)
        all_amber = dict.fromkeys(self.SA, Zone.AMBER)
        self.assertAlmostEqual(capital.amber_surcharge(self.SA, all_amber, 230.0, 150.0).k, 0.5, places=12)
        self.assertEqual(capital.amber_surcharge(self.SA, self.ZONES, sa_ga=140.0, ima_ga=150.0).amount, 0.0)
        with self.assertRaises(ValueError):
            capital.amber_surcharge(self.SA, {"rates": Zone.GREEN}, 230.0, 150.0)

    def test_acr_total_by_hand(self) -> None:
        # C_A 110 + DRC 40 = IMA_G,A 150; surcharge 20.8; C_U 60; SA all desks 280; SA_G,A 230.
        # min(150 + 20.8 + 60, 280) + max(0, 150 - 230) = 230.8 + 0 = 230.8; RWA = 2885.
        result = capital.aggregate_capital(c_a=110.0, drc=40.0, surcharge=20.8, c_u=60.0, sa_all_desks=280.0, sa_ga=230.0)
        self.assertAlmostEqual(result.ima_ga, 150.0, places=12)
        self.assertAlmostEqual(result.acr_total, 230.8, places=12)
        self.assertAlmostEqual(result.rwa, 2885.0, places=9)

    def test_cap_and_add_back_when_the_model_is_more_expensive(self) -> None:
        # IMA_G,A = 300 against SA_G,A = 230: min(300 + 0 + 60, 280) + max(0, 300 - 230) = 280 + 70 = 350.
        result = capital.aggregate_capital(c_a=250.0, drc=50.0, surcharge=0.0, c_u=60.0, sa_all_desks=280.0, sa_ga=230.0)
        self.assertAlmostEqual(result.acr_total, 350.0, places=12)
        self.assertGreater(result.acr_total, result.sa_all_desks)  # the cap does not rescue an expensive model

    def test_ima_share(self) -> None:
        self.assertAlmostEqual(capital.ima_share(20.0, 250.0), 0.08, places=12)
        self.assertFalse(capital.meets_min_ima_share(20.0, 250.0))  # MAR32.2: below 10%
        self.assertTrue(capital.meets_min_ima_share(25.0, 250.0))  # exactly 10% is "a minimum of 10%"


class DeskStatusTests(unittest.TestCase):
    def desk(self, rtpl_noise: float, breaches: int, seed: int) -> DeskRecord:
        rng = np.random.default_rng(seed)
        hpl = rng.standard_normal(250)
        hpl = np.clip(hpl, -1.9, None)  # no natural breach of a VaR of 2
        hpl[:breaches] = -5.0
        rtpl = hpl + rtpl_noise * rng.standard_normal(250)
        return DeskRecord("desk", hpl=hpl, apl=hpl.copy(), rtpl=rtpl, var_99=np.full(250, 2.5), var_975=np.full(250, 2.0), sa_capital=10.0)

    def test_green_amber_red_by_pla(self) -> None:
        green = capital.desk_status(self.desk(0.05, 0, 81))
        self.assertIs(green.zone, Zone.GREEN)
        self.assertTrue(green.eligible)
        red = capital.desk_status(self.desk(3.0, 0, 82))
        self.assertIs(red.pla.zone, Zone.RED)
        self.assertFalse(red.eligible)

    def test_backtesting_failure_overrides_a_green_pla(self) -> None:
        status = capital.desk_status(self.desk(0.05, 13, 83))  # 13 exceptions at 99%: more than 12
        self.assertEqual(status.backtest.exceptions_99, 13)
        self.assertIs(status.pla.zone, Zone.GREEN)
        self.assertFalse(status.eligible)
        self.assertIs(status.zone, Zone.RED)
        self.assertTrue(capital.desk_status(self.desk(0.05, 12, 84)).eligible)  # exactly 12 still passes

    def test_desk_record_validation(self) -> None:
        with self.assertRaises(ValueError):
            DeskRecord("bad", np.zeros(5), np.zeros(5), np.zeros(4), np.zeros(5), np.zeros(5))


if __name__ == "__main__":
    unittest.main()
