"""Default risk capital requirement of the standardised approach (MAR22).

Three default risk classes with no diversification between them (MAR22.4):
- non-securitisations (MAR22.9 to MAR22.26): gross JTD from LGD, notional and P&L; maturity scaling; offsetting
  per obligor subject to seniority; hedge benefit ratio and rating risk weights per bucket;
- securitisations outside the correlation trading portfolio (MAR22.27 to MAR22.35): JTD is the market value,
  offsetting only within the same tranche of the same pool, risk weights from the banking book framework;
- the correlation trading portfolio (MAR22.36 to MAR22.45): one bucket per index, a portfolio-wide hedge
  benefit ratio, no floor at bucket level, negative buckets recognised at 50%.

What is an input rather than a calculation
- Securitisation default risk weights. MAR22.34 and MAR22.42 take them from the banking book securitisation
  framework (CRE40 to CRE44) with a one-year maturity; the caller supplies each as a fraction of JTD in [0, 1],
  which also enforces the fair-value cap of MAR22.34(3).
- Decomposition and replication (MAR22.28, MAR22.30, MAR22.39): the caller decomposes positions and gives every
  set of mutually offsettable exposures the same `key`.
"""

from __future__ import annotations

import math
from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass

from ..core import DrcBucketResult, DrcClassResult, DrcNetPosition, DrcResult
from . import params as P


@dataclass(frozen=True)
class DrcPosition:
    """One non-securitisation exposure (MAR22.9 to MAR22.18).

    notional        bond-equivalent notional: positive for a long credit exposure (a default is a loss), negative
                    for a short one (MAR22.13); zero for a bought call on a bond (MAR22.14(2)(c)).
    pnl             cumulative mark-to-market P&L already taken = market value - notional; a loss is negative (MAR22.11, MAR22.13).
    direction       "LONG" or "SHORT"; inferred from the sign of the notional when empty, required when the notional is zero.
    maturity_years  residual maturity of the exposure (of the derivative contract for derivatives, MAR22.17).
    lgd             override of the seniority LGD, for example 1.0 where the payoff is not linked to recovery (MAR22.12(4)).
    risk_weight     override of the rating risk weight, for example 0.0 for a sovereign under national discretion (MAR22.7).
    """

    desk: str
    trade_id: str
    obligor: str
    bucket: str
    rating: str
    seniority: str
    notional: float
    pnl: float = 0.0
    maturity_years: float = 1.0
    direction: str = ""
    lgd: float | None = None
    risk_weight: float | None = None

    def __post_init__(self) -> None:
        if self.bucket not in P.DRC_NONSEC_BUCKETS:
            raise ValueError(f"unknown DRC bucket {self.bucket!r} (MAR22.22)")
        if self.rating not in P.DRC_RW:
            raise ValueError(f"unknown credit quality category {self.rating!r} (MAR22.24)")
        if self.seniority not in P.DRC_LGD:
            raise ValueError(f"unknown seniority {self.seniority!r} (MAR22.12)")
        if self.direction not in ("", "LONG", "SHORT"):
            raise ValueError(f"direction must be LONG, SHORT or empty, got {self.direction!r}")
        if not all(math.isfinite(v) for v in (self.notional, self.pnl, self.maturity_years)):
            raise ValueError(f"trade {self.trade_id!r}: notional, P&L and maturity must be finite")
        for name in ("lgd", "risk_weight"):
            value = getattr(self, name)
            if value is not None and not 0.0 <= value <= 1.0:
                raise ValueError(f"trade {self.trade_id!r}: {name} override must be a fraction in [0, 1]")
        if self.notional == 0.0 and not self.direction:
            raise ValueError(f"trade {self.trade_id!r}: a zero notional needs an explicit direction")
        if self.direction and self.notional * (1.0 if self.direction == "LONG" else -1.0) < 0.0:
            raise ValueError(
                f"trade {self.trade_id!r}: wrong sign convention, a {self.direction} exposure has the opposite notional sign (MAR22.13)"
            )
        if self.maturity_years <= 0.0:
            raise ValueError(f"trade {self.trade_id!r}: maturity must be positive")

    @property
    def is_long(self) -> bool:
        return self.direction == "LONG" if self.direction else self.notional > 0.0


@dataclass(frozen=True)
class SecDrcPosition:
    """One securitisation exposure, non-CTP or CTP (MAR22.27, MAR22.36, MAR22.37).

    bucket          MAR22.31 bucket (non-CTP) or the index (CTP, MAR22.40).
    key             netting set: exposures with the same key may offset (MAR22.29, MAR22.30, MAR22.39).
    market_value    the JTD: positive for a long credit exposure, negative for a short one.
    risk_weight     default risk weight as a fraction of JTD (MAR22.34, MAR22.42, MAR22.43).
    """

    desk: str
    trade_id: str
    bucket: str
    key: str
    market_value: float
    risk_weight: float
    maturity_years: float = 1.0

    def __post_init__(self) -> None:
        if not 0.0 <= self.risk_weight <= 1.0:
            raise ValueError(f"trade {self.trade_id!r}: risk weight must be a fraction of JTD in [0, 1]")
        if not (math.isfinite(self.market_value) and math.isfinite(self.maturity_years)):
            raise ValueError(f"trade {self.trade_id!r}: market value and maturity must be finite")
        if self.maturity_years <= 0.0:
            raise ValueError(f"trade {self.trade_id!r}: maturity must be positive")


def maturity_weight(maturity_years: float) -> float:
    """MAR22.15 and MAR22.18: a fraction of the one-year capital horizon, floored at three months and capped at one."""
    return min(max(maturity_years, P.DRC_MATURITY_FLOOR_YEARS), P.DRC_CAPITAL_HORIZON_YEARS) / P.DRC_CAPITAL_HORIZON_YEARS


def gross_jtd(position: DrcPosition) -> float:
    """MAR22.11: JTD(long) = max(LGD x notional + P&L, 0); JTD(short) = min(LGD x notional + P&L, 0). Not maturity-scaled."""
    lgd = P.DRC_LGD[position.seniority] if position.lgd is None else position.lgd
    raw = lgd * position.notional + position.pnl
    return max(raw, 0.0) if position.is_long else min(raw, 0.0)


# ---------------------------------------------------------------------------
# Instrument helpers: MAR22.14 Table 1 written out per instrument type
# ---------------------------------------------------------------------------
# Each helper returns a DrcPosition whose notional and P&L follow MAR22.11, MAR22.13 and MAR22.14, so that
# gross_jtd() equals the loss (positive) or gain (negative) of the position if the obligor defaults with the
# seniority LGD. `mtm` is always the signed value of the position to the bank.


def bond_position(
    desk: str, trade_id: str, obligor: str, bucket: str, rating: str, seniority: str, face: float, price: float, maturity_years: float
) -> DrcPosition:
    """A bond held long (face > 0) or short (face < 0); `price` is the clean price per unit of face (0.94 for 94%).

    Notional is the face value and P&L = market value - notional (MAR22.11, MAR22.14(2)(a)).
    """
    market_value = face * price
    return DrcPosition(desk, trade_id, obligor, bucket, rating, seniority, face, market_value - face, maturity_years)


def cds_position(
    desk: str,
    trade_id: str,
    obligor: str,
    bucket: str,
    rating: str,
    seniority: str,
    notional: float,
    mtm: float,
    maturity_years: float,
    protection_sold: bool,
) -> DrcPosition:
    """A single-name CDS: selling protection is a long credit exposure, buying it a short one (MAR22.10).

    The DRC notional is the CDS notional with the direction's sign (MAR22.14(2)(b)); the bond-equivalent market
    value is notional + MtM, so P&L = MtM (MAR22.14 Table 1). `notional` is the unsigned contract notional.
    """
    if notional <= 0.0:
        raise ValueError(f"trade {trade_id!r}: give the unsigned CDS notional; the direction comes from protection_sold")
    signed = notional if protection_sold else -notional
    return DrcPosition(desk, trade_id, obligor, bucket, rating, seniority, signed, mtm, maturity_years)


def bond_option_position(
    desk: str,
    trade_id: str,
    obligor: str,
    bucket: str,
    rating: str,
    seniority: str,
    kind: str,
    bought: bool,
    face: float,
    strike_price: float,
    premium: float,
    maturity_years: float,
) -> DrcPosition:
    """An option on a bond (MAR22.10, MAR22.14(2)(b) and (c), Table 1).

    kind          "PUT" or "CALL"; face is the unsigned face of the underlying bond; strike_price per unit of face;
    premium       the unsigned market value of the option.
    Sold put: long, notional = face, P&L = (strike amount - premium) - face.
    Bought put: the mirror image, short, notional = -face, P&L = face - (strike amount - premium).
    Bought call: long, notional zero, P&L = premium (default extinguishes the option's value).
    Sold call: short, notional zero, P&L = -premium.
    """
    if face <= 0.0 or premium < 0.0:
        raise ValueError(f"trade {trade_id!r}: face must be positive and the premium non-negative")
    if kind == "PUT":
        bond_equivalent_mv = strike_price * face - premium
        if bought:
            return DrcPosition(desk, trade_id, obligor, bucket, rating, seniority, -face, face - bond_equivalent_mv, maturity_years)
        return DrcPosition(desk, trade_id, obligor, bucket, rating, seniority, face, bond_equivalent_mv - face, maturity_years)
    if kind == "CALL":
        if bought:
            return DrcPosition(desk, trade_id, obligor, bucket, rating, seniority, 0.0, premium, maturity_years, direction="LONG")
        return DrcPosition(desk, trade_id, obligor, bucket, rating, seniority, 0.0, -premium, maturity_years, direction="SHORT")
    raise ValueError(f"trade {trade_id!r}: option kind must be PUT or CALL, got {kind!r}")


def default_revaluation_position(
    desk: str,
    trade_id: str,
    obligor: str,
    bucket: str,
    rating: str,
    seniority: str,
    value_now: float,
    value_if_default: float,
    maturity_years: float,
) -> DrcPosition:
    """JTD as a revaluation: value now minus value if the obligor defaults with zero recovery (FAQ1 to MAR22.5).

    Used for instruments Table 1 does not list, such as equity options. The LGD is already inside the revaluation,
    so it is set to 1 (MAR22.12(4) reasoning); a positive difference is a long exposure, a negative one a short.
    """
    loss = value_now - value_if_default
    if loss == 0.0:
        raise ValueError(f"trade {trade_id!r}: no default exposure")
    return DrcPosition(
        desk, trade_id, obligor, bucket, rating, seniority, 0.0, loss, maturity_years, direction="LONG" if loss > 0.0 else "SHORT", lgd=1.0
    )


def offset_by_seniority(longs: dict[int, float], shorts: dict[int, float]) -> tuple[float, float]:
    """Offset one obligor's scaled JTDs under MAR22.19(1) and return (net long, net short as a positive amount).

    `longs` and `shorts` map a seniority rank (larger = more junior) to a positive amount. A short may offset a
    long only where the short has the same or a lower seniority than the long, that is rank(short) >= rank(long).
    Shorts are used from the most senior (fewest eligible longs) to the most junior, which maximises the
    permitted offsetting because the eligible sets are nested.
    """
    remaining_long = dict(longs)
    net_short = 0.0
    for short_rank in sorted(shorts):
        amount = shorts[short_rank]
        for long_rank in sorted((r for r in remaining_long if r <= short_rank), reverse=True):
            used = min(amount, remaining_long[long_rank])
            remaining_long[long_rank] -= used
            amount -= used
            if amount <= 0.0:
                break
        net_short += amount
    return sum(remaining_long.values()), net_short


def net_jtd_non_securitisation(positions: Iterable[DrcPosition]) -> list[DrcNetPosition]:
    """Scale gross JTDs for maturity (MAR22.15, MAR22.18), then offset per obligor (MAR22.19 to MAR22.21).

    An obligor can end with both a net long and a net short position (long equity against a short bond):
    they are returned as two records with keys '<obligor>' and are never netted further.
    """
    longs: dict[str, dict[int, float]] = defaultdict(lambda: defaultdict(float))
    shorts: dict[str, dict[int, float]] = defaultdict(lambda: defaultdict(float))
    meta: dict[str, tuple[str, float]] = {}
    for p in positions:
        rw = P.DRC_RW[p.rating] if p.risk_weight is None else p.risk_weight
        if meta.setdefault(p.obligor, (p.bucket, rw)) != (p.bucket, rw):
            raise ValueError(f"obligor {p.obligor!r} has inconsistent bucket or risk weight across positions")
        scaled = gross_jtd(p) * maturity_weight(p.maturity_years)
        rank = P.DRC_SENIORITY_RANK[p.seniority]
        if scaled > 0.0:
            longs[p.obligor][rank] += scaled
        elif scaled < 0.0:
            shorts[p.obligor][rank] += -scaled
    out = []
    for obligor in sorted(meta):
        bucket, rw = meta[obligor]
        net_long, net_short = offset_by_seniority(longs[obligor], shorts[obligor])
        if net_long > 0.0:
            out.append(DrcNetPosition(bucket, obligor, net_long, rw))
        if net_short > 0.0:
            out.append(DrcNetPosition(bucket, obligor, -net_short, rw))
    return out


def net_jtd_securitisation(positions: Iterable[SecDrcPosition]) -> list[DrcNetPosition]:
    """Maturity-scale and net exposures that share a netting key (MAR22.29, MAR22.30, MAR22.39)."""
    net: dict[tuple[str, str], float] = defaultdict(float)
    weights: dict[tuple[str, str], float] = {}
    for p in positions:
        k = (p.bucket, p.key)
        if weights.setdefault(k, p.risk_weight) != p.risk_weight:
            raise ValueError(f"netting set {p.key!r} has inconsistent risk weights")
        net[k] += p.market_value * maturity_weight(p.maturity_years)
    return [DrcNetPosition(b, key, amount, weights[(b, key)]) for (b, key), amount in sorted(net.items()) if amount != 0.0]


def hedge_benefit_ratio(net_positions: Iterable[DrcNetPosition]) -> float:
    """MAR22.23: HBR = sum net long JTD / (sum net long JTD + sum |net short JTD|), unweighted; 0 when there are no positions."""
    items = list(net_positions)
    long_sum = sum(p.net_jtd for p in items if p.net_jtd > 0.0)
    short_sum = sum(-p.net_jtd for p in items if p.net_jtd < 0.0)
    return long_sum / (long_sum + short_sum) if long_sum + short_sum > 0.0 else 0.0


def _bucket_results(net_positions: list[DrcNetPosition], hbr_override: float | None, floor: bool) -> tuple[DrcBucketResult, ...]:
    by_bucket: dict[str, list[DrcNetPosition]] = defaultdict(list)
    for p in net_positions:
        by_bucket[p.bucket].append(p)
    out = []
    for bucket in sorted(by_bucket):
        items = by_bucket[bucket]
        hbr = hedge_benefit_ratio(items) if hbr_override is None else hbr_override
        net_long = sum(p.net_jtd for p in items if p.net_jtd > 0.0)
        net_short = sum(-p.net_jtd for p in items if p.net_jtd < 0.0)
        w_long = sum(p.risk_weight * p.net_jtd for p in items if p.net_jtd > 0.0)
        w_short = sum(p.risk_weight * -p.net_jtd for p in items if p.net_jtd < 0.0)
        capital = w_long - hbr * w_short  # MAR22.25, MAR22.44
        if floor:
            capital = max(capital, 0.0)
        out.append(DrcBucketResult(bucket, net_long, net_short, hbr, w_long, w_short, capital, tuple(items)))
    return tuple(out)


def drc_non_securitisation(positions: Iterable[DrcPosition]) -> DrcClassResult:
    """MAR22.22 to MAR22.26: DRC_b = max(sum RW x net long - HBR x sum RW x |net short|, 0), summed over buckets."""
    buckets = _bucket_results(net_jtd_non_securitisation(positions), None, floor=True)
    return DrcClassResult("non-securitisation", sum(b.capital for b in buckets), buckets)


def drc_securitisation_non_ctp(positions: Iterable[SecDrcPosition]) -> DrcClassResult:
    """MAR22.33 and MAR22.35: the non-securitisation formula per MAR22.31 bucket, summed over buckets."""
    items = list(positions)
    for p in items:
        if p.bucket not in P.DRC_SEC_NONCTP_BUCKETS:
            raise ValueError(f"unknown securitisation (non-CTP) DRC bucket {p.bucket!r} (MAR22.31)")
    buckets = _bucket_results(net_jtd_securitisation(items), None, floor=True)
    return DrcClassResult("securitisation non-CTP", sum(b.capital for b in buckets), buckets)


def drc_securitisation_ctp(positions: Iterable[SecDrcPosition]) -> DrcClassResult:
    """MAR22.44 and MAR22.45.

    DRC_b = sum RW x net long - HBR_ctp x sum RW x |net short| with no floor, HBR_ctp from every CTP position;
    DRC_CTP = max(sum_b (max(DRC_b, 0) + 0.5 x min(DRC_b, 0)), 0).
    """
    net = net_jtd_securitisation(positions)
    buckets = _bucket_results(net, hedge_benefit_ratio(net), floor=False)
    w = P.DRC_CTP_NEGATIVE_BUCKET_WEIGHT
    total = max(sum(max(b.capital, 0.0) + w * min(b.capital, 0.0) for b in buckets), 0.0)
    return DrcClassResult("securitisation CTP", total, buckets)


def drc_capital(
    non_securitisation: Iterable[DrcPosition] = (),
    securitisation_non_ctp: Iterable[SecDrcPosition] = (),
    securitisation_ctp: Iterable[SecDrcPosition] = (),
) -> DrcResult:
    """Total DRC: the simple sum of the three default risk classes (MAR22.4)."""
    ns = drc_non_securitisation(non_securitisation)
    sec = drc_securitisation_non_ctp(securitisation_non_ctp)
    ctp = drc_securitisation_ctp(securitisation_ctp)
    return DrcResult(ns.capital + sec.capital + ctp.capital, ns, sec, ctp)
