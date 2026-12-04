"""Independent-oracle tests for frtb_engine.ima.stress (MAR33.5 to MAR33.8).

Oracles: a brute-force window loop written with plain Python ES, planted stress blocks whose
position is known by construction, and literal arithmetic for the scaling.
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from frtb_engine.ima import es, stress  # noqa: E402
from frtb_engine.ima.types import BroadRiskClass, FactorPnL  # noqa: E402


def plain_es(pnl: list[float], alpha: float = 0.975) -> float:
    """ES written without numpy, as an oracle."""
    losses = sorted((-x for x in pnl), reverse=True)
    m = round(len(losses) * (1.0 - alpha), 9)
    whole = int(m)
    return (sum(losses[:whole]) + (m - whole) * (losses[whole] if m > whole else 0.0)) / m


class ScalingTests(unittest.TestCase):
    def test_ratio_is_floored_at_one(self) -> None:
        self.assertEqual(stress.stress_scaling_ratio(8.0, 10.0), 1.0)  # reduced set shows more risk than the full set
        self.assertAlmostEqual(stress.stress_scaling_ratio(12.0, 10.0), 1.2, places=12)
        self.assertAlmostEqual(stress.stress_calibrated_es(20.0, 12.0, 10.0), 24.0, places=12)
        self.assertAlmostEqual(stress.stress_calibrated_es(20.0, 8.0, 10.0), 20.0, places=12)
        with self.assertRaises(ValueError):
            stress.stress_scaling_ratio(1.0, 0.0)

    def test_coverage_is_the_average_of_ratios(self) -> None:
        reduced = [6.0, 9.0]
        full = [10.0, 10.0]
        self.assertAlmostEqual(stress.reduced_set_coverage(reduced, full), 0.75, places=12)
        self.assertTrue(stress.reduced_set_passes(reduced, full))  # exactly 75% passes: "at least equal to 75%"
        # Average of ratios differs from the ratio of averages when the denominators differ.
        reduced, full = [8.0, 14.0], [10.0, 20.0]
        self.assertAlmostEqual(stress.reduced_set_coverage(reduced, full), (0.8 + 0.7) / 2, places=12)
        self.assertNotAlmostEqual(stress.reduced_set_coverage(reduced, full), 22.0 / 30.0, places=6)
        self.assertFalse(stress.reduced_set_passes([7.0, 7.4], [10.0, 10.0]))


class StressSearchTests(unittest.TestCase):
    def test_search_matches_brute_force_on_one_factor(self) -> None:
        rng = np.random.default_rng(21)
        pnl = rng.standard_t(4, size=400)
        factor = es.make_risk_factor("usd rates", "interest rate: specified currencies")  # horizon 10: cascade = plain ES
        result = stress.stress_period_search(FactorPnL((factor,), pnl.reshape(-1, 1)), window=120)
        values = [plain_es([float(x) for x in pnl[s : s + 120]]) for s in range(0, 400 - 120 + 1)]
        best = max(range(len(values)), key=lambda s: values[s])
        self.assertEqual(result.start, best)
        self.assertEqual(result.stop, best + 120)
        self.assertAlmostEqual(result.indicator, values[best], places=10)
        self.assertEqual(len(result.candidates), 281)
        for (start, value), oracle in zip(result.candidates, values, strict=True):
            self.assertAlmostEqual(value, oracle, places=10, msg=f"window {start}")

    def test_planted_stress_block_is_found(self) -> None:
        rng = np.random.default_rng(22)
        calm = rng.standard_normal((1500, 2))
        calm[700:950] *= 4.0  # a year of four-times volatility, rows 700 to 949
        factors = (
            es.make_risk_factor("eur rates", "interest rate: specified currencies"),
            es.make_risk_factor("ig credit", "credit spread: corporate (IG)"),
        )
        result = stress.stress_period_search(FactorPnL(factors, calm), window=250, step=5)
        self.assertTrue(600 <= result.start <= 800, result.start)
        outside = stress.stress_period_search(FactorPnL(factors, calm[:450]), window=250, step=5)
        self.assertGreater(result.es_reduced_stressed, 2.5 * outside.es_reduced_stressed)

    def test_imcc_indicator_can_pick_a_different_window(self) -> None:
        # Rates and equity are stressed in different, well-separated years (five-times and four-times
        # volatility). The portfolio ES is largest in the rates year; with a large equity
        # full-to-reduced ratio the IMCC indicator of MAR33.5 FAQ1 is largest in the equity year.
        rng = np.random.default_rng(23)
        n = 1400
        rates = rng.standard_normal(n)
        equity = rng.standard_normal(n)
        rates[100:350] *= 5.0
        equity[900:1150] *= 4.0
        factors = (
            es.make_risk_factor("usd rates", "interest rate: specified currencies"),
            es.make_risk_factor("spx", "equity price (large cap)"),
        )
        history = FactorPnL(factors, np.column_stack([rates, equity]))
        by_loss = stress.stress_period_search(history, window=250, step=10)
        by_imcc = stress.stress_period_search(
            history,
            window=250,
            step=10,
            ratio=1.0,
            class_ratios={BroadRiskClass.INTEREST_RATE: 1.0, BroadRiskClass.EQUITY: 3.0},
        )
        self.assertTrue(50 <= by_loss.start <= 150, by_loss.start)
        self.assertTrue(850 <= by_imcc.start <= 950, by_imcc.start)
        # Oracle for the IMCC indicator of the chosen window, written out by hand.
        rows = slice(by_imcc.start, by_imcc.stop)
        total = plain_es([float(a + b) for a, b in zip(rates[rows], equity[rows], strict=True)])
        by_hand = 0.5 * total + 0.5 * (plain_es([float(a) for a in rates[rows]]) + 3.0 * plain_es([float(b) for b in equity[rows]]))
        self.assertAlmostEqual(by_imcc.indicator, by_hand, places=9)

    def test_bad_arguments(self) -> None:
        factor = es.make_risk_factor("usd rates", "interest rate: specified currencies")
        history = FactorPnL((factor,), np.ones((10, 1)))
        with self.assertRaises(ValueError):
            stress.stress_period_search(history, window=11)
        with self.assertRaises(ValueError):
            stress.stress_period_search(history, window=5, step=0)


if __name__ == "__main__":
    unittest.main()
