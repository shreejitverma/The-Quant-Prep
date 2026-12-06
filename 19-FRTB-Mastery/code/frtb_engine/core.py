"""Core types shared by the standardised (sa/) and internal-models (ima/) halves of the engine.

This module is deliberately small and stable: enums for the regulatory vocabulary of MAR21.1,
the `Sensitivity` record that every SbM calculation starts from, and the result dataclasses that
keep the full drill-down (scenario -> risk class -> measure -> bucket -> risk factor), so any
capital number can be traced back to the inputs that produced it.

Conventions
- Amounts are in the bank's reporting currency (MAR21.15).
- A delta or vega `amount` is the regulatory sensitivity s_k of MAR21.19 to MAR21.25: positive when the
  instrument gains value as the risk factor rises.
- Curvature records carry the two scenario losses CVR+ and CVR- of MAR21.5(2) in `cvr_up` and `cvr_down`
  (positive = loss beyond delta) and leave `amount` at zero.
- All result objects are immutable; tuples are used instead of lists so results can be shared safely.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from enum import Enum

__all__ = [
    "RWA_MULTIPLIER",
    "RiskClass",
    "RiskMeasure",
    "Scenario",
    "Sensitivity",
    "FactorResult",
    "BucketResult",
    "MeasureResult",
    "ScenarioResult",
    "SbmResult",
    "DrcNetPosition",
    "DrcBucketResult",
    "DrcClassResult",
    "DrcResult",
    "RraoLine",
    "RraoResult",
    "CapitalResult",
]

RWA_MULTIPLIER = 12.5  # MAR20.1: RWA = 12.5 x capital requirement


class RiskClass(str, Enum):
    """The seven SbM risk classes of MAR21.1(1)."""

    GIRR = "GIRR"
    CSR_NS = "CSR_NS"
    CSR_SEC_NONCTP = "CSR_SEC_NONCTP"
    CSR_SEC_CTP = "CSR_SEC_CTP"
    EQUITY = "EQUITY"
    COMMODITY = "COMMODITY"
    FX = "FX"


class RiskMeasure(str, Enum):
    """The three SbM risk measures of MAR20.4(1)."""

    DELTA = "DELTA"
    VEGA = "VEGA"
    CURVATURE = "CURVATURE"


class Scenario(str, Enum):
    """The three correlation scenarios of MAR21.6."""

    MEDIUM = "medium"
    HIGH = "high"
    LOW = "low"


@dataclass(frozen=True)
class Sensitivity:
    """One trade-level sensitivity to one regulatory risk factor.

    The meaning of `bucket`, `qualifier`, `label1` and `label2` per risk class and measure is fixed by
    `frtb_engine.sa.sbm` (see its module docstring); in short:

    ============== ========= ========================== ========================= =========================
    risk class     bucket    qualifier                  label1                    label2
    ============== ========= ========================== ========================= =========================
    GIRR           currency  currency                   tenor / option maturity   curve name, INFLATION,
                                                                                  XCCY; vega: underlying
                                                                                  residual maturity
    CSR (all)      number    issuer or tranche          tenor / option maturity   BOND or CDS
    EQUITY         number    issuer                     option maturity (vega)    SPOT or REPO
    COMMODITY      number    commodity                  tenor / option maturity   delivery location
    FX             currency  currency                   option maturity (vega)    (curvature marker)
                   (vega: the currency pair in both)
    ============== ========= ========================== ========================= =========================
    """

    desk: str
    trade_id: str
    risk_class: RiskClass
    measure: RiskMeasure
    bucket: str
    qualifier: str
    label1: str = ""
    label2: str = ""
    amount: float = 0.0
    cvr_up: float = 0.0
    cvr_down: float = 0.0

    def __post_init__(self) -> None:
        if not isinstance(self.risk_class, RiskClass) or not isinstance(self.measure, RiskMeasure):
            raise TypeError("risk_class must be a RiskClass and measure a RiskMeasure")
        for name in ("amount", "cvr_up", "cvr_down"):
            if not math.isfinite(getattr(self, name)):
                raise ValueError(f"{name} must be finite for trade {self.trade_id!r}")
        if self.measure is RiskMeasure.CURVATURE:
            if self.amount != 0.0:
                raise ValueError(f"curvature record {self.trade_id!r} carries CVR+ and CVR-; amount must be 0")
        elif self.cvr_up != 0.0 or self.cvr_down != 0.0:
            raise ValueError(f"cvr_up and cvr_down are only valid on curvature records (trade {self.trade_id!r})")


# ---------------------------------------------------------------------------
# Sensitivities-based method results (MAR21)
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class FactorResult:
    """One net risk factor inside a bucket: s_k, RW_k and WS_k = RW_k * s_k (MAR21.4(2) and (3)).

    For curvature, `sensitivity`, `risk_weight` and `weighted` are zero and `cvr_up` / `cvr_down` hold the net CVR_k.
    """

    qualifier: str
    label1: str
    label2: str
    sensitivity: float
    risk_weight: float
    weighted: float
    cvr_up: float = 0.0
    cvr_down: float = 0.0


@dataclass(frozen=True)
class BucketResult:
    """Bucket-level risk position K_b and the signed sum S_b used across buckets (MAR21.4(4), (5); MAR21.5(3), (4)).

    `sb` is the value actually used in the across-bucket formula, so it reflects the alternative specification
    of MAR21.4(5)(b) when that was triggered. Curvature buckets also report `kb_up`, `kb_down` and which
    scenario was selected ("up" or "down").
    """

    bucket: str
    kb: float
    sb: float
    factors: tuple[FactorResult, ...]
    kb_up: float | None = None
    kb_down: float | None = None
    selected: str = ""


@dataclass(frozen=True)
class MeasureResult:
    """Capital for one (risk class, measure) under one correlation scenario.

    `alternative_sb` is True when the MAR21.4(5)(b) alternative specification was used.
    `floored` is True when the square-root argument was still negative and had to be floored at zero,
    which the text prescribes for curvature (MAR21.5(4)) but not for delta and vega: escalate it.
    """

    risk_class: RiskClass
    measure: RiskMeasure
    scenario: Scenario
    capital: float
    buckets: tuple[BucketResult, ...]
    alternative_sb: bool = False
    floored: bool = False

    def bucket(self, name: str) -> BucketResult:
        for b in self.buckets:
            if b.bucket == name:
                return b
        raise KeyError(f"no bucket {name!r} in {self.risk_class.value} {self.measure.value}")


@dataclass(frozen=True)
class ScenarioResult:
    """All (risk class, measure) results under one correlation scenario and their simple sum (MAR21.7(1))."""

    scenario: Scenario
    total: float
    measures: tuple[MeasureResult, ...]

    def get(self, risk_class: RiskClass, measure: RiskMeasure) -> MeasureResult | None:
        for m in self.measures:
            if m.risk_class is risk_class and m.measure is measure:
                return m
        return None

    def capital(self, risk_class: RiskClass, measure: RiskMeasure | None = None) -> float:
        """Capital of one risk class under this scenario, for one measure or summed over the three."""
        return sum(m.capital for m in self.measures if m.risk_class is risk_class and (measure is None or m.measure is measure))


@dataclass(frozen=True)
class SbmResult:
    """SbM capital: the largest of the three scenario totals (MAR21.7(2))."""

    capital: float
    binding: Scenario
    scenarios: tuple[ScenarioResult, ...]

    def scenario(self, scenario: Scenario) -> ScenarioResult:
        for s in self.scenarios:
            if s.scenario is scenario:
                return s
        raise KeyError(scenario)


# ---------------------------------------------------------------------------
# Default risk capital results (MAR22)
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class DrcNetPosition:
    """A net jump-to-default position after offsetting: positive = net long, negative = net short (MAR22.19 to MAR22.21)."""

    bucket: str
    key: str
    net_jtd: float
    risk_weight: float


@dataclass(frozen=True)
class DrcBucketResult:
    """One DRC bucket: unweighted net long and short JTD, the hedge benefit ratio and the bucket capital (MAR22.23, MAR22.25)."""

    bucket: str
    net_long: float
    net_short: float
    hbr: float
    weighted_long: float
    weighted_short: float
    capital: float
    positions: tuple[DrcNetPosition, ...]


@dataclass(frozen=True)
class DrcClassResult:
    """DRC of one default risk class: non-securitisations, securitisations (non-CTP) or securitisations (CTP)."""

    name: str
    capital: float
    buckets: tuple[DrcBucketResult, ...]

    def bucket(self, name: str) -> DrcBucketResult:
        for b in self.buckets:
            if b.bucket == name:
                return b
        raise KeyError(f"no DRC bucket {name!r} in {self.name}")


@dataclass(frozen=True)
class DrcResult:
    """Total DRC: the simple sum of the three default risk classes, with no diversification (MAR22.4)."""

    capital: float
    non_securitisation: DrcClassResult
    securitisation_non_ctp: DrcClassResult
    securitisation_ctp: DrcClassResult


# ---------------------------------------------------------------------------
# Residual risk add-on results (MAR23) and the total
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class RraoLine:
    """One instrument's RRAO contribution; `excluded` names the MAR23.7 exclusion that zeroed it, if any."""

    desk: str
    trade_id: str
    kind: str
    gross_notional: float
    risk_weight: float
    add_on: float
    excluded: str = ""


@dataclass(frozen=True)
class RraoResult:
    """RRAO: the simple sum of gross notionals times the risk weight (MAR23.8)."""

    capital: float
    lines: tuple[RraoLine, ...]


@dataclass(frozen=True)
class CapitalResult:
    """Standardised approach capital = SbM + DRC + RRAO (MAR20.4) and RWA = 12.5 x capital (MAR20.1)."""

    capital: float
    rwa: float
    sbm: SbmResult
    drc: DrcResult
    rrao: RraoResult
