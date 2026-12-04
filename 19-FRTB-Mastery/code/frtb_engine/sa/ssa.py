"""Simplified standardised approach (MAR40): the recalibrated Basel 2.5 standardised approach.

Capital = 1.30 x interest rate + 3.50 x equity + 1.90 x commodity + 1.20 x FX (MAR40.2).

Implemented building blocks
- equity: 8% specific risk on the gross position plus 8% general market risk on the net position of each
  national market (MAR40.42, MAR40.43);
- FX: the shorthand method, 8% of the larger of the summed net long and summed net short positions, plus the
  absolute net gold position (MAR40.60, MAR40.61);
- commodity: the simplified approach, 15% of the net plus 3% of the gross position per commodity (MAR40.72, MAR40.73);
- interest rate general market risk: the maturity method for coupons of 3% or more (MAR40.25 to MAR40.28).

Inputs rather than calculations: interest rate specific risk (MAR40.5 to MAR40.22, a table lookup by issuer
category, rating and residual maturity that depends on national discretions) and the non-delta option charges of
MAR40.74 to MAR40.86 are passed in as amounts.

The text gives the horizontal disallowance factors (MAR40.28 Table 5) but not the order in which zones are
offset against each other; this implementation offsets zones 1 and 2, then 2 and 3, then 1 and 3.
"""

from __future__ import annotations

import math
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass

from . import params as P

# Parameters added with the specific risk and option helpers (kept here so params.py stays as published by A1).
# MAR40.6 Table 1: the residual-maturity schedule (6 months or less; over 6 to 24 months; over 24 months) used by the
# A+ to BBB- government band and the qualifying category, and the flat charges of the other bands.
SSA_SPECIFIC_BY_MATURITY = ((0.5, 0.0025), (2.0, 0.0100), (math.inf, 0.0160))
SSA_SPECIFIC_GOVERNMENT = {"AAA_TO_AA-": 0.0, "BB+_TO_B-": 0.08, "BELOW_B-": 0.12, "UNRATED": 0.08}
SSA_SPECIFIC_OTHER = {"BB+_TO_BB-": 0.08, "BELOW_BB-": 0.12, "UNRATED": 0.08}
SSA_EQUITY_INDEX_ADDON = 0.02  # MAR40.47: net position in a diversified index contract
SSA_VEGA_SHIFT = 0.25  # MAR40.80(3): proportional shift in volatility of +/- 25%
# MAR40.76 footnote 32 and MAR40.80(1): charge per unit of underlying value for options.
SSA_OPTION_CHARGE = {"equity": 0.16, "fx": 0.08, "commodity": 0.15}  # equity: 8% specific + 8% general (MAR40.76 example)


def equity_capital(positions_by_market: Mapping[str, Sequence[float]]) -> float:
    """MAR40.42, MAR40.43: per national market, 8% x sum |position| + 8% x |sum position|; positions are net per issue."""
    total = 0.0
    for positions in positions_by_market.values():
        total += P.SSA_EQUITY_SPECIFIC * sum(abs(x) for x in positions) + P.SSA_EQUITY_GENERAL * abs(sum(positions))
    return total


def fx_net_open_position(net_positions: Mapping[str, float], gold: float = 0.0) -> float:
    """MAR40.60: max(sum of net long positions, sum of net short positions) + |net gold position|."""
    longs = sum(x for x in net_positions.values() if x > 0.0)
    shorts = sum(-x for x in net_positions.values() if x < 0.0)
    return max(longs, shorts) + abs(gold)


def fx_capital(net_positions: Mapping[str, float], gold: float = 0.0) -> float:
    """MAR40.61: 8% of the overall net open position."""
    return P.SSA_FX * fx_net_open_position(net_positions, gold)


def commodity_capital(long_short_by_commodity: Mapping[str, tuple[float, float]]) -> float:
    """MAR40.72, MAR40.73: per commodity, 15% x |long - short| + 3% x (long + short); both legs are positive amounts."""
    total = 0.0
    for commodity, (long, short) in long_short_by_commodity.items():
        if long < 0.0 or short < 0.0:
            raise ValueError(f"{commodity}: long and short legs are entered as positive amounts")
        total += P.SSA_COMMODITY_DIRECTIONAL * abs(long - short) + P.SSA_COMMODITY_BASIS * (long + short)
    return total


@dataclass(frozen=True)
class MaturityLadderResult:
    """Components of the maturity method for one currency (MAR40.23)."""

    net_position: float
    vertical: float
    horizontal_within_zones: float
    horizontal_between_zones: float

    @property
    def capital(self) -> float:
        return self.net_position + self.vertical + self.horizontal_within_zones + self.horizontal_between_zones


def _band_index(maturity_years: float) -> int:
    for i, (upper, _, _) in enumerate(P.SSA_MATURITY_BANDS):
        if maturity_years <= upper:
            return i
    raise AssertionError("unreachable: the last band is unbounded")


def _offset(a: float, b: float) -> tuple[float, float, float]:
    """Offset two signed amounts: return (matched, residual a, residual b)."""
    if a * b >= 0.0:
        return 0.0, a, b
    matched = min(abs(a), abs(b))
    sign_a = 1.0 if a > 0.0 else -1.0
    return matched, a - sign_a * matched, b + sign_a * matched


def interest_rate_general_risk(positions: Iterable[tuple[float, float]]) -> MaturityLadderResult:
    """Maturity method for one currency (MAR40.25 to MAR40.28), coupons of 3% or more.

    `positions` holds (residual maturity in years, signed market value). Steps: weight by Table 4; 10% vertical
    disallowance on the matched amount in each band; horizontal disallowances within and between zones (Table 5);
    plus the absolute residual net weighted position.
    """
    n = len(P.SSA_MATURITY_BANDS)
    longs, shorts = [0.0] * n, [0.0] * n
    for maturity, value in positions:
        i = _band_index(maturity)
        weighted = value * P.SSA_MATURITY_BANDS[i][1]
        if weighted >= 0.0:
            longs[i] += weighted
        else:
            shorts[i] += -weighted
    vertical = P.SSA_VERTICAL_DISALLOWANCE * sum(min(lo, sh) for lo, sh in zip(longs, shorts, strict=True))
    zone_net = {}
    within = 0.0
    for zone in (1, 2, 3):
        nets = [longs[i] - shorts[i] for i in range(n) if P.SSA_MATURITY_BANDS[i][2] == zone]
        zone_long, zone_short = sum(x for x in nets if x > 0.0), sum(-x for x in nets if x < 0.0)
        within += P.SSA_HORIZONTAL_WITHIN_ZONE[zone] * min(zone_long, zone_short)
        zone_net[zone] = zone_long - zone_short
    m12, z1, z2 = _offset(zone_net[1], zone_net[2])
    m23, z2, z3 = _offset(z2, zone_net[3])
    m13, z1, z3 = _offset(z1, z3)
    between = P.SSA_HORIZONTAL_ADJACENT_ZONES * (m12 + m23) + P.SSA_HORIZONTAL_ZONES_1_AND_3 * m13
    return MaturityLadderResult(abs(z1 + z2 + z3), vertical, within, between)


@dataclass(frozen=True)
class SsaResult:
    """Simplified standardised approach capital with the unscaled and scaled risk-class requirements (MAR40.2)."""

    unscaled: dict[str, float]
    scaled: dict[str, float]
    capital: float
    rwa: float


def simplified_capital(interest_rate: float = 0.0, equity: float = 0.0, commodity: float = 0.0, fx: float = 0.0) -> SsaResult:
    """MAR40.2: sum of the four risk-class requirements (each including its option add-ons) times its scaling factor."""
    unscaled = {"interest_rate": interest_rate, "equity": equity, "commodity": commodity, "fx": fx}
    for name, value in unscaled.items():
        if value < 0.0:
            raise ValueError(f"{name} capital requirement cannot be negative")
    scaled = {name: P.SSA_SCALING[name] * value for name, value in unscaled.items()}
    capital = sum(scaled.values())
    return SsaResult(unscaled, scaled, capital, 12.5 * capital)  # MAR40.1


# ---------------------------------------------------------------------------
# Interest rate specific risk (MAR40.6 Table 1)
# ---------------------------------------------------------------------------


def specific_risk_weight(category: str, band: str = "", residual_maturity_years: float = 0.0) -> float:
    """MAR40.6 Table 1: the specific risk charge as a fraction of the position's market value.

    category  "GOVERNMENT", "QUALIFYING" or "OTHER"; band is "A+_TO_BBB-" or a key of SSA_SPECIFIC_GOVERNMENT
    or SSA_SPECIFIC_OTHER (ignored for QUALIFYING). The A+ to BBB- government band and the qualifying
    category use the residual-maturity schedule 0.25%, 1.00%, 1.60%. National discretions (MAR40.7, MAR40.8,
    MAR40.13) are not applied.
    """
    if category == "QUALIFYING" or (category == "GOVERNMENT" and band == "A+_TO_BBB-"):
        for upper, weight in SSA_SPECIFIC_BY_MATURITY:
            if residual_maturity_years <= upper:
                return weight
    if category == "GOVERNMENT" and band in SSA_SPECIFIC_GOVERNMENT:
        return SSA_SPECIFIC_GOVERNMENT[band]
    if category == "OTHER" and band in SSA_SPECIFIC_OTHER:
        return SSA_SPECIFIC_OTHER[band]
    raise ValueError(f"unknown specific risk category or band: {category!r}, {band!r} (MAR40.6)")


def interest_rate_specific_risk(positions: Iterable[tuple[float, float]]) -> float:
    """Sum of |net position per issue| x its specific risk weight; `positions` holds (market value, weight) per issue (MAR40.5)."""
    return sum(abs(value) * weight for value, weight in positions)


def equity_index_addon(net_index_positions: Iterable[float]) -> float:
    """MAR40.47: 2% of the net long or short position in each diversified index contract."""
    return SSA_EQUITY_INDEX_ADDON * sum(abs(x) for x in net_index_positions)


# ---------------------------------------------------------------------------
# Options (MAR40.74 to MAR40.80)
# ---------------------------------------------------------------------------


def option_simplified_hedged(underlying_value: float, charge: float, in_the_money: float) -> float:
    """MAR40.76 Table 11, long cash and long put (or short cash and long call): value x charge - ITM amount, floored at 0."""
    return max(underlying_value * charge - max(in_the_money, 0.0), 0.0)


def option_simplified_naked(underlying_value: float, charge: float, option_value: float) -> float:
    """MAR40.76 Table 11, long call or long put: the lesser of value x charge and the option's market value."""
    return min(underlying_value * charge, option_value)


def gamma_impact(gamma: float, variation_of_underlying: float) -> float:
    """MAR40.80(1): the Taylor term 1/2 x gamma x VU^2 for one option."""
    return 0.5 * gamma * variation_of_underlying**2


def delta_plus_gamma_vega(options_by_underlying: Mapping[str, Sequence[tuple[float, float, float]]]) -> tuple[float, float]:
    """MAR40.80: gamma and vega capital of the delta-plus method.

    `options_by_underlying` maps an underlying (as defined in MAR40.80(2)) to its options as
    (gamma, VU, vega x implied volatility). Gamma: sum the gamma impacts per underlying and charge the absolute
    value of each negative net. Vega: per underlying, |sum of vega x 25% of volatility|, summed over underlyings.
    """
    gamma_capital = 0.0
    vega_capital = 0.0
    for options in options_by_underlying.values():
        net_gamma = sum(gamma_impact(g, vu) for g, vu, _ in options)
        gamma_capital += -net_gamma if net_gamma < 0.0 else 0.0
        vega_capital += abs(SSA_VEGA_SHIFT * sum(v for _, _, v in options))
    return gamma_capital, vega_capital
