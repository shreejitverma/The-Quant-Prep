"""Residual risk add-on (MAR23): gross notional times 1.0% (exotic underlying) or 0.1% (other residual risks)."""

from __future__ import annotations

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
