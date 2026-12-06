"""Trading book and banking book boundary rules (Basel Framework RBC25 and MAR11.3).

- Reclassification: a capital benefit from switching books is never allowed; the reduction measured at the
  switch becomes a disclosed Pillar 1 surcharge (RBC25.15).
  How it runs off differs by jurisdiction, so the schedule takes an explicit convention:
  * "basel"     RBC25.15: "allowed to run off as the positions mature or expire, in a manner agreed with the
                supervisor"; modelled here as proportional to the notional still outstanding, which is one
                reading the supervisor could agree to.
  * "uk"        PRA Rulebook, Trading Book (CRR) Part, Article 104a(4) (in force 1 January 2027): an additional
                own funds requirement equal to the net reduction, held until the positions mature or expire.
  * "us_2026"   US joint proposal of 27 March 2026, section __.204(f)(2)(iv): the add-on "may decrease over
                time, proportionate to the decrease in the balance sheet value of the position".
- Net short banking book credit or equity position: protection in excess of the hedged exposure belongs in
  the trading book (RBC25.6(2) and its FAQ2; footnote 8 to RBC25.24).
- Internal risk transfer of credit or equity risk: recognised only when the trading book's external hedge
  exactly matches the IRT in aggregate (RBC25.21); the legs that enter market risk follow RBC25.22 and RBC25.23.
- Structural FX (MAR11.3): the exclusion is limited to the position that neutralises the capital ratio's
  sensitivity to the exchange rate.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass

RUNOFF_CONVENTIONS = ("basel", "uk", "us_2026")


def reclassification_surcharge(capital_before: float, capital_after: float) -> float:
    """RBC25.15: the reduction in total capital (banking plus trading book) caused by the switch, floored at zero."""
    if capital_before < 0.0 or capital_after < 0.0:
        raise ValueError("capital requirements cannot be negative")
    return max(0.0, capital_before - capital_after)


def surcharge_schedule(initial: float, outstanding: Sequence[float], convention: str) -> list[float]:
    """Surcharge at each date given the outstanding amount of the reclassified positions at those dates.

    `outstanding[0]` is the amount at the switch date; a zero means the positions have matured or expired.
    For "basel" and "us_2026" the outstanding amount is a notional and a balance sheet value respectively; both
    scale the surcharge proportionally. RBC25.15 leaves the run-off to be agreed with the supervisor, so the "basel"
    proportional shape is this engine's assumption, not the text. For "uk" the full surcharge stays until the amount
    reaches zero.
    """
    if convention not in RUNOFF_CONVENTIONS:
        raise ValueError(f"convention must be one of {RUNOFF_CONVENTIONS}")
    if not outstanding or outstanding[0] <= 0.0 or any(a < 0.0 for a in outstanding):
        raise ValueError("outstanding amounts must start positive and stay non-negative")
    if initial < 0.0:
        raise ValueError("the surcharge cannot be negative")
    base = outstanding[0]
    if convention == "uk":
        return [initial if a > 0.0 else 0.0 for a in outstanding]
    return [initial * min(a, base) / base for a in outstanding]


def net_short_positions(exposures: Mapping[str, float], protection: Mapping[str, float]) -> dict[str, float]:
    """Protection bought in the banking book beyond the exposure it hedges, per obligor (RBC25.6(2)).

    Both maps hold non-negative amounts by obligor; the result holds the over-hedge that must be moved to, or
    capitalised in, the trading book. Obligors with no over-hedge are omitted.
    """
    if any(v < 0.0 for v in exposures.values()) or any(v < 0.0 for v in protection.values()):
        raise ValueError("exposures and protection must be non-negative amounts")
    out = {}
    for name, bought in protection.items():
        excess = bought - exposures.get(name, 0.0)
        if excess > 0.0:
            out[name] = excess
    return out


@dataclass(frozen=True)
class IrtTreatment:
    """Capital treatment of a credit or equity internal risk transfer from the banking to the trading book."""

    recognised: bool
    banking_book_hedged: bool  # the banking book exposure is treated as hedged (RBC25.22)
    trading_book_irt_leg_included: bool  # the IRT's trading book leg is in market risk capital
    external_hedge_included: bool  # the external hedge is in market risk capital (always, RBC25.22 and RBC25.23)


def credit_irt_treatment(irt_notional: float, external_notionals: Sequence[float], tolerance: float = 0.0) -> IrtTreatment:
    """RBC25.21 to RBC25.23 for a credit or equity IRT.

    The IRT is recognised only if the aggregate external hedge exactly matches it (RBC25.21(1)(a), (2)(a) and (3)); `tolerance`
    defaults to zero because the text says "exactly". The other RBC25.21 conditions (an eligible third-party
    protection provider and the CRE22 requirements) are the caller's to establish.
    """
    if irt_notional <= 0.0 or any(n <= 0.0 for n in external_notionals):
        raise ValueError("notionals must be positive")
    matched = abs(sum(external_notionals) - irt_notional) <= tolerance
    if matched:
        return IrtTreatment(True, True, True, True)
    return IrtTreatment(False, False, False, True)


def structural_fx_neutral_position(capital_ratio: float, foreign_rwa: float) -> float:
    """Foreign-currency position that leaves the capital ratio unchanged for a small FX move (MAR11.3(3)).

    With capital C = C_dom + P S and RWA = R_dom + R_for S (S the price of one unit of foreign currency),
    dRatio/dS = 0 gives P = (C / RWA) x R_for: the capital ratio times the foreign-currency RWA, both in
    foreign-currency units.
    With that P the domestic capital is ratio x R_dom as well, so the ratio is unchanged for every S, not
    only for small moves: capital and RWA then have the same currency mix.
    """
    if capital_ratio < 0.0 or foreign_rwa < 0.0:
        raise ValueError("ratio and RWA must be non-negative")
    return capital_ratio * foreign_rwa
