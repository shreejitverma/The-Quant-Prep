"""Basic approach for CVA risk (MAR50.13 to MAR50.26): reduced and full versions.

Reduced (no hedges):  K_reduced = sqrt( (rho x sum_c SCVA_c)^2 + (1 - rho^2) x sum_c SCVA_c^2 ),  capital = 0.65 x K_reduced.
Full (hedges):        K_hedged = sqrt( (rho x sum_c (SCVA_c - SNH_c) - IH)^2 + (1 - rho^2) x sum_c (SCVA_c - SNH_c)^2
                                  + sum_c HMA_c ),
                      capital = 0.65 x (beta x K_reduced + (1 - beta) x K_hedged), beta = 0.25.
SCVA_c = RW_c / alpha x sum_NS M_NS x EAD_NS x DF_NS (MAR50.15); SNH_c, IH and HMA_c are MAR50.23 to MAR50.25.
"""

from __future__ import annotations

import math
from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass

from . import params as P


def supervisory_df(maturity_years: float, imm: bool = False) -> float:
    """MAR50.15 footnote 3: (1 - exp(-0.05 M)) / (0.05 M) for non-IMM banks, 1 for IMM banks."""
    if maturity_years <= 0.0:
        raise ValueError("maturity must be positive")
    if imm:
        return 1.0
    x = P.BA_DF_RATE * maturity_years
    return -math.expm1(-x) / x


def _require_hedge(notional: float, maturity_years: float) -> None:
    """Eligible hedges mitigate counterparty credit spread risk (MAR50.17, MAR50.18): bought protection with a positive maturity."""
    if not (math.isfinite(notional) and notional >= 0.0):
        raise ValueError(f"hedge notional must be finite and non-negative (bought protection), got {notional!r}")
    if not (math.isfinite(maturity_years) and maturity_years > 0.0):
        raise ValueError(f"hedge maturity must be finite and positive, got {maturity_years!r}")


@dataclass(frozen=True)
class NettingSet:
    """One netting set: EAD as for the CCR requirement and effective maturity without the five-year cap (MAR50.15)."""

    counterparty: str
    ead: float
    maturity_years: float
    imm: bool = False


@dataclass(frozen=True)
class Counterparty:
    name: str
    sector: str
    quality: str  # "IG" or "HY_NR" (MAR50.16)

    @property
    def risk_weight(self) -> float:
        return P.BA_RW[self.sector][self.quality]


@dataclass(frozen=True)
class SingleNameHedge:
    """A single-name or contingent CDS hedging counterparty `counterparty` (MAR50.18, MAR50.19, MAR50.23).

    relation is DIRECT, LEGAL or SECTOR_REGION (MAR50.26 Table 2); sector and quality are those of the reference
    name, which set RW_h. Notional is positive for bought protection.
    """

    counterparty: str
    relation: str
    sector: str
    quality: str
    notional: float
    maturity_years: float

    def __post_init__(self) -> None:
        _require_hedge(self.notional, self.maturity_years)

    @property
    def weighted(self) -> float:
        """RW_h x M_h x B_h x DF_h."""
        return P.BA_RW[self.sector][self.quality] * self.maturity_years * self.notional * supervisory_df(self.maturity_years)

    @property
    def correlation(self) -> float:
        return P.BA_HEDGE_CORRELATION[self.relation]


@dataclass(frozen=True)
class IndexHedge:
    """An index CDS (MAR50.24). risk_weight is RW_i, see `index_risk_weight`."""

    notional: float
    maturity_years: float
    risk_weight: float

    def __post_init__(self) -> None:
        _require_hedge(self.notional, self.maturity_years)

    @property
    def weighted(self) -> float:
        return self.risk_weight * self.maturity_years * self.notional * supervisory_df(self.maturity_years)


def index_risk_weight(constituents: Iterable[tuple[str, str]]) -> float:
    """MAR50.24(2): 0.7 x the name-weighted average Table 1 weight of the constituents, given as (sector, quality)."""
    weights = [P.BA_RW[sector][quality] for sector, quality in constituents]
    if not weights:
        raise ValueError("an index needs at least one constituent")
    return P.BA_INDEX_SCALAR * sum(weights) / len(weights)


def stand_alone_cva(counterparty: Counterparty, netting_sets: Iterable[NettingSet]) -> float:
    """MAR50.15: SCVA_c = RW_c / alpha x sum over the counterparty's netting sets of M x EAD x DF."""
    total = sum(
        ns.maturity_years * ns.ead * supervisory_df(ns.maturity_years, ns.imm)
        for ns in netting_sets
        if ns.counterparty == counterparty.name
    )
    return counterparty.risk_weight / P.BA_ALPHA * total


@dataclass(frozen=True)
class BaCvaResult:
    scva: dict[str, float]
    k_reduced: float
    k_hedged: float | None
    capital_reduced: float
    capital_full: float | None


def ba_cva(
    counterparties: Iterable[Counterparty],
    netting_sets: Iterable[NettingSet],
    single_name_hedges: Iterable[SingleNameHedge] = (),
    index_hedges: Iterable[IndexHedge] = (),
) -> BaCvaResult:
    """Reduced BA-CVA always; full BA-CVA as well when any hedge is given (MAR50.13, MAR50.20)."""
    cps = list(counterparties)
    sets = list(netting_sets)
    names = {c.name for c in cps}
    for ns in sets:
        if ns.counterparty not in names:
            raise ValueError(f"netting set for unknown counterparty {ns.counterparty!r}")
    scva = {c.name: stand_alone_cva(c, sets) for c in cps}
    rho = P.BA_RHO
    k_reduced = math.sqrt((rho * sum(scva.values())) ** 2 + (1.0 - rho**2) * sum(v * v for v in scva.values()))
    capital_reduced = P.BA_DISCOUNT_SCALAR * k_reduced
    sn = list(single_name_hedges)
    ih_list = list(index_hedges)
    if not sn and not ih_list:
        return BaCvaResult(scva, k_reduced, None, capital_reduced, None)
    snh: dict[str, float] = defaultdict(float)
    hma: dict[str, float] = defaultdict(float)
    for h in sn:
        if h.counterparty not in names:
            raise ValueError(f"hedge of unknown counterparty {h.counterparty!r}")
        snh[h.counterparty] += h.correlation * h.weighted  # MAR50.23
        hma[h.counterparty] += (1.0 - h.correlation**2) * h.weighted**2  # MAR50.25
    ih = sum(h.weighted for h in ih_list)  # MAR50.24
    net = {c: scva[c] - snh[c] for c in scva}
    k_hedged = math.sqrt((rho * sum(net.values()) - ih) ** 2 + (1.0 - rho**2) * sum(v * v for v in net.values()) + sum(hma.values()))
    capital_full = P.BA_DISCOUNT_SCALAR * (P.BA_BETA * k_reduced + (1.0 - P.BA_BETA) * k_hedged)
    return BaCvaResult(scva, k_reduced, k_hedged, capital_reduced, capital_full)
