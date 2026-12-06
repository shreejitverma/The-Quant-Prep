"""Residual risk add-on (MAR23): gross notional times 1.0% (exotic underlying) or 0.1% (other residual risks)."""

from __future__ import annotations

import math
from collections.abc import Iterable
from dataclasses import dataclass

from ..core import RraoLine, RraoResult
from . import params as P

EXOTIC = "EXOTIC"  # MAR23.3: underlying outside delta, vega, curvature and DRC (longevity, weather, future realised volatility)
OTHER = "OTHER"  # MAR23.4: gap, correlation or behavioural risk; CTP instruments that are not eligible hedges
RISK_WEIGHTS = {EXOTIC: P.RRAO_RW_EXOTIC, OTHER: P.RRAO_RW_OTHER}


@dataclass(frozen=True)
class RraoPosition:
    """One instrument bearing residual risk.

    gross_notional        the instrument's gross notional, never negative: RRAO has no netting (MAR23.8(2)).
    back_to_back          the trade exactly matches a third-party trade; both are excluded (MAR23.7).
    listed_or_clearable   listed or eligible for central clearing: excluded for OTHER, still included for EXOTIC (MAR23.7).
    """

    desk: str
    trade_id: str
    kind: str
    gross_notional: float
    back_to_back: bool = False
    listed_or_clearable: bool = False

    def __post_init__(self) -> None:
        if self.kind not in RISK_WEIGHTS:
            raise ValueError(f"RRAO kind must be {EXOTIC} or {OTHER}, got {self.kind!r}")
        if not math.isfinite(self.gross_notional):
            raise ValueError(f"trade {self.trade_id!r}: gross notional must be finite")
        if self.gross_notional < 0.0:
            raise ValueError(f"trade {self.trade_id!r}: wrong sign convention, RRAO uses the gross (unsigned) notional (MAR23.8)")


def rrao_capital(positions: Iterable[RraoPosition]) -> RraoResult:
    """MAR23.8(2): the simple sum of gross notionals times the risk weight, after the MAR23.7 exclusions."""
    lines = []
    for p in positions:
        rw = RISK_WEIGHTS[p.kind]
        if p.back_to_back:
            excluded = "back-to-back (MAR23.7)"
        elif p.listed_or_clearable and p.kind == OTHER:
            excluded = "listed or eligible for central clearing (MAR23.7)"
        else:
            excluded = ""
        lines.append(RraoLine(p.desk, p.trade_id, p.kind, p.gross_notional, rw, 0.0 if excluded else rw * p.gross_notional, excluded))
    return RraoResult(sum(line.add_on for line in lines), tuple(lines))


# ---------------------------------------------------------------------------
# Classification (MAR23.3 to MAR23.6)
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class RraoTraits:
    """What a product-control or risk-methodology team records about a trade to decide its RRAO treatment.

    exotic_underlying       the underlying is outside every SbM and DRC risk factor (MAR23.3 and footnote 1:
                            longevity, weather, natural disasters, future realised volatility).
    has_vega_or_curvature   the instrument carries a vega or curvature requirement (first limb of MAR23.4(1)).
    vanilla_replicable      the payoff is a finite linear combination of vanilla options on a single equity price,
                            commodity price, exchange rate, bond price, CDS price or interest rate swap (MAR23.4(1)).
    ctp_non_hedge           in the correlation trading portfolio and not an eligible CTP hedge (MAR23.4(2)).
    retail_behavioural      exercise or prepayment lies with a retail client (MAR23.5(3)).
    The exemptions of MAR23.6 (cheapest-to-deliver, smile, multi-underlying vanilla correlation, dividend risk on a
    non-dividend underlying) do not appear as flags: on their own they never make vanilla_replicable False.
    """

    exotic_underlying: bool = False
    has_vega_or_curvature: bool = False
    vanilla_replicable: bool = True
    ctp_non_hedge: bool = False
    retail_behavioural: bool = False


def classify(traits: RraoTraits) -> str:
    """Return EXOTIC, OTHER or "" (no RRAO) from the MAR23.3 and MAR23.4 tests, exotic taking precedence.

    An instrument with an exotic underlying takes the 1.0% weight whatever else it bears: MAR23.8(2)(a) and (b) give
    one weight per instrument, and the higher one is the prudent reading where both definitions are met.
    Retail behavioural risk is an example of the MAR23.4 criteria (MAR23.5(3)), not a separate test: it counts only for
    an instrument with a vega or curvature requirement, where it makes the payoff non-replicable by vanilla options.
    """
    if traits.exotic_underlying:
        return EXOTIC
    if traits.ctp_non_hedge:
        return OTHER
    if traits.has_vega_or_curvature and (not traits.vanilla_replicable or traits.retail_behavioural):
        return OTHER
    return ""
