"""Non-finite values in the sensitivities-based method must raise, not change the answer silently.

Python's max() keeps its first argument when the second is NaN, so max(K_b+, nan) is K_b+.
Before these guards a NaN CVR- in a single curvature bucket returned the upward K_b as the bucket capital
(MAR21.5(3)(a)), two finite CVR- values whose cross term overflowed to inf - inf did the same through
sbm_capital, and an overflowing delta quadratic form returned a NaN capital; none of them raised.

Run: python 19-FRTB-Mastery/code/frtb_engine/tests/test_sa_sbm_nonfinite.py
"""

from __future__ import annotations

import math
import sys
import unittest
import warnings
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from frtb_engine.core import RiskClass, RiskMeasure, Scenario, Sensitivity  # noqa: E402
from frtb_engine.sa import allocation, sbm  # noqa: E402

D, C = RiskMeasure.DELTA, RiskMeasure.CURVATURE
NAN, INF = math.nan, math.inf


def curvature(name: str, up: float, down: float, trade: str = "T") -> Sensitivity:
    return Sensitivity("D1", trade, RiskClass.EQUITY, C, "8", name, cvr_up=up, cvr_down=down)


class MeasureCapitalInputTests(unittest.TestCase):
    def test_nan_cvr_down_in_one_bucket_raises(self) -> None:
        # Before the fix: K_b+ = 100, K_b- = nan, select_up = 100 > nan is False, kb = max(100, nan) = 100.
        net = {"8": {("A", "", ""): (0.0, 100.0, NAN)}}
        for scenario in (Scenario.MEDIUM, Scenario.HIGH, Scenario.LOW):
            with self.assertRaises(ValueError):
                sbm.measure_capital(RiskClass.EQUITY, C, net, scenario)

    def test_non_finite_net_amounts_raise(self) -> None:
        for bad in (NAN, INF, -INF):
            for measure, cell in ((D, (bad, 0.0, 0.0)), (C, (0.0, bad, 1.0)), (C, (0.0, 1.0, bad))):
                key = ("A", "", "SPOT") if measure is D else ("A", "", "")
                with self.assertRaises(ValueError):
                    sbm.measure_capital(RiskClass.EQUITY, measure, {"8": {key: cell}}, Scenario.MEDIUM)

    def test_finite_inputs_unchanged(self) -> None:
        # The guard must not alter ordinary results: K_b = max(K_b+, K_b-) = 100 for a single factor.
        net = {"8": {("A", "", ""): (0.0, 100.0, 60.0)}}
        self.assertEqual(sbm.measure_capital(RiskClass.EQUITY, C, net, Scenario.MEDIUM).capital, 100.0)


class OverflowTests(unittest.TestCase):
    def setUp(self) -> None:
        self._warnings = warnings.catch_warnings()
        self._warnings.__enter__()
        warnings.simplefilter("ignore", RuntimeWarning)  # numpy warns on the overflow before the guard raises

    def tearDown(self) -> None:
        self._warnings.__exit__(None, None, None)

    def test_curvature_cross_term_overflow_raises(self) -> None:
        # Two names with CVR- = -1e308 and CVR+ = 1: rho x (-1e308) x (-1e308) x psi is inf x 0 = nan inside K_b-.
        # Before the fix sbm_capital returned about 1.47, the upward K_b, as if the downward side did not exist.
        book = [curvature("A", 1.0, -1e308, "T1"), curvature("B", 1.0, -1e308, "T2")]
        with self.assertRaises(ValueError):
            sbm.sbm_capital(book)

    def test_netting_overflow_raises(self) -> None:
        # Two finite records on one risk factor net to inf (MAR21.4(2)); before the fix the capital was nan.
        book = [Sensitivity("D1", f"T{i}", RiskClass.EQUITY, D, "8", "A", "", "SPOT", 1e308) for i in range(2)]
        with self.assertRaises(ValueError):
            sbm.sbm_capital(book)

    def test_allocation_inherits_the_guard(self) -> None:
        book = [curvature("A", 1.0, -1e308, "T1"), curvature("B", 1.0, -1e308, "T2")]
        with self.assertRaises(ValueError):
            allocation.factor_gradients(book, Scenario.MEDIUM)


if __name__ == "__main__":
    unittest.main()
