"""Trading desk eligibility over time (MAR30.4, MAR32.19, MAR32.43, MAR32.44).

`frtb_engine.ima.capital.desk_status` classifies a desk at one date.
The rules that need history live here:

- A desk in the PLA red zone, or one that fails desk-level backtesting (more than 12 exceptions at 99% or more
  than 30 at 97.5% in the most recent 12 months, MAR32.19), goes to the standardised approach (MAR32.43).
- A desk on the standardised approach for that reason returns only when it is in the PLA green zone *and* has
  met the backtesting requirement over the past 12 months (MAR32.43(2)): an amber PLA outcome is not enough.
- A desk in the amber zone stays an IMA desk with a capital surcharge, and returns to green only once it is in
  the green zone and passes backtesting (MAR32.44); its next point-in-time outcome decides.

Each `QuarterOutcome` is the result of the quarterly tests (MAR30.4(3)(c), MAR33.44); `backtest_pass` is the
desk-level backtest over the trailing 12 months, so it already carries the 12-month look-back.
"""

from __future__ import annotations

import math
from collections.abc import Iterable
from dataclasses import dataclass
from enum import Enum

from ..ima.types import Zone

DESK_WINDOW = 250  # MAR32.18: one year of current observations
DESK_LIMIT_99 = 12  # MAR32.19
DESK_LIMIT_975 = 30  # MAR32.19


class DeskState(str, Enum):
    """Where a nominated desk's capital comes from after a quarter's tests."""

    IMA_GREEN = "IMA green"
    IMA_AMBER = "IMA amber"
    SA = "SA (ineligible)"


@dataclass(frozen=True)
class QuarterOutcome:
    """One quarter's test results for a desk: PLA zone (MAR32.42) and the desk backtest (MAR32.19)."""

    pla_zone: Zone
    backtest_pass: bool


def next_state(state: DeskState, outcome: QuarterOutcome) -> DeskState:
    """Apply MAR32.43 and MAR32.44 for one quarter."""
    if outcome.pla_zone is Zone.RED or not outcome.backtest_pass:
        return DeskState.SA
    if state is DeskState.SA:
        return DeskState.IMA_GREEN if outcome.pla_zone is Zone.GREEN else DeskState.SA
    return DeskState.IMA_GREEN if outcome.pla_zone is Zone.GREEN else DeskState.IMA_AMBER


def state_path(initial: DeskState, outcomes: Iterable[QuarterOutcome]) -> list[DeskState]:
    """States after each quarter, starting from `initial`."""
    path = []
    state = initial
    for outcome in outcomes:
        state = next_state(state, outcome)
        path.append(state)
    return path


def _log_multinomial(n: int, a: int, b: int, pa: float, pb: float) -> float:
    c = n - a - b
    pc = 1.0 - pa - pb
    return (
        math.lgamma(n + 1)
        - math.lgamma(a + 1)
        - math.lgamma(b + 1)
        - math.lgamma(c + 1)
        + a * math.log(pa)
        + b * math.log(pb)
        + (c * math.log(pc) if c else 0.0)
    )


def desk_backtest_failure_probability(n: int = DESK_WINDOW, coverage_high: float = 0.99, coverage_low: float = 0.975) -> float:
    """P(a correctly specified model fails MAR32.19 over n days), exceptions independent across days.

    Each day falls in one of three cells: a loss beyond the 99% VaR (probability 1 - 0.99), a loss between
    the 97.5% and 99% VaR (0.99 - 0.975), or neither.
    A 99% exception is also a 97.5% exception, so the counts are X99 = A and X975 = A + B with (A, B) multinomial.
    Failure is A > 12 or A + B > 30; the probability is summed exactly over the multinomial.
    """
    pa = 1.0 - coverage_high
    pb = coverage_high - coverage_low
    if not (pa > 0.0 and pb > 0.0 and pa + pb < 1.0):
        raise ValueError("need 0 < 1 - coverage_high and coverage_low < coverage_high")
    pass_prob = 0.0
    for a in range(0, DESK_LIMIT_99 + 1):
        for b in range(0, DESK_LIMIT_975 - a + 1):
            pass_prob += math.exp(_log_multinomial(n, a, b, pa, pb))
    return 1.0 - pass_prob


def binomial_tail(k: int, n: int, p: float) -> float:
    """P(X > k) for X ~ Binomial(n, p)."""
    return 1.0 - sum(math.comb(n, i) * p**i * (1.0 - p) ** (n - i) for i in range(0, k + 1))
