"""Independent-oracle tests for frtb_engine.rules.desk_eligibility (MAR32.19, MAR32.43, MAR32.44).

Oracles: brute-force enumeration of the exception-count grid for the multinomial failure probability, a
seeded simulation, and an exhaustive check of every three-quarter path against rules written as prose.
"""

from __future__ import annotations

import itertools
import math
import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from frtb_engine.ima.types import Zone  # noqa: E402
from frtb_engine.rules import desk_eligibility as DE  # noqa: E402


class FailureProbabilityTest(unittest.TestCase):
    def test_small_window_by_enumeration(self) -> None:
        # n = 40 makes full enumeration of (A, B) cheap; failure is A > 12 or A + B > 30.
        n, pa, pb = 40, 0.2, 0.3
        fail = 0.0
        for a in range(n + 1):
            for b in range(n - a + 1):
                if a > 12 or a + b > 30:
                    c = n - a - b
                    fail += (
                        math.factorial(n) / (math.factorial(a) * math.factorial(b) * math.factorial(c)) * pa**a * pb**b * (1 - pa - pb) ** c
                    )
        self.assertAlmostEqual(DE.desk_backtest_failure_probability(n, 1 - pa, 1 - pa - pb), fail, places=12)

    def test_simulation(self) -> None:
        rng = np.random.default_rng(9)
        p99, p975 = 0.05, 0.085
        u = rng.random((40_000, 250))
        sim = (((u < p99).sum(1) > 12) | ((u < p975).sum(1) > 30)).mean()
        exact = DE.desk_backtest_failure_probability(250, 1 - p99, 1 - p975)
        self.assertLess(abs(sim - exact), 4 * math.sqrt(exact * (1 - exact) / 40_000))

    def test_correct_model_bounds(self) -> None:
        p = DE.desk_backtest_failure_probability()
        self.assertGreaterEqual(p, DE.binomial_tail(12, 250, 0.01))
        self.assertLessEqual(p, DE.binomial_tail(12, 250, 0.01) + DE.binomial_tail(30, 250, 0.025) + 1e-15)


class StateMachineTest(unittest.TestCase):
    def prose(self, state: DE.DeskState, zone: Zone, passed: bool) -> DE.DeskState:
        # MAR32.43: red or a failed backtest sends the desk to the SA.
        if zone is Zone.RED or not passed:
            return DE.DeskState.SA
        # MAR32.43(2): back from the SA only with a green PLA and a passed backtest.
        if state is DE.DeskState.SA:
            return DE.DeskState.IMA_GREEN if zone is Zone.GREEN else DE.DeskState.SA
        # MAR32.44: amber stays in the model with a surcharge; green needs green.
        return {Zone.GREEN: DE.DeskState.IMA_GREEN, Zone.AMBER: DE.DeskState.IMA_AMBER}[zone]

    def test_every_three_quarter_path(self) -> None:
        outcomes = [DE.QuarterOutcome(z, b) for z in Zone for b in (True, False)]
        for start in DE.DeskState:
            for path in itertools.product(outcomes, repeat=3):
                state, expected = start, []
                for o in path:
                    state = self.prose(state, o.pla_zone, o.backtest_pass)
                    expected.append(state)
                self.assertEqual(DE.state_path(start, path), expected)

    def test_amber_does_not_readmit(self) -> None:
        self.assertIs(DE.next_state(DE.DeskState.SA, DE.QuarterOutcome(Zone.AMBER, True)), DE.DeskState.SA)


if __name__ == "__main__":
    unittest.main()
