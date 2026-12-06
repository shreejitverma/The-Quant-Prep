"""Standardised approach for CVA risk (MAR50.27 to MAR50.77): delta and vega, all six risk classes.

SA-CVA reuses the shape of the sensitivities-based method of MAR21 with five differences that matter in practice:
- the inputs are sensitivities of regulatory CVA and of the eligible CVA hedges, netted per risk factor as
  WS_k = RW_k x (s_k^CVA - s_k^Hdg) (MAR50.51, MAR50.52), CVA being a positive number;
- the bucket formula carries a hedging disallowance R x sum (RW_k x s_k^Hdg)^2 with R = 1% (MAR50.53(1)), so a hedge
  never removes all capital;
- the risk-class total is multiplied by m_CVA = 1 (MAR50.41), and there are no low, medium and high correlation
  scenarios;
- there is no curvature and no default risk (MAR50.27(2)), and no vega for counterparty credit spread (MAR50.45);
- risk factors are coarser: five IR tenors, one factor per bucket for reference credit, equity and commodity.

Risk factor conventions for `CvaSensitivity`
============================================
IR      bucket = currency; factor = "1", "2", "5", "10", "30" or "INFLATION" (specified currencies, MAR50.56),
        "CURVE" or "INFLATION" (other currencies, MAR50.57); vega factor = "RATES_VOL" or "INFLATION_VOL" (MAR50.58).
FX      bucket = currency other than the reporting currency; one factor (MAR50.59, MAR50.61, MAR50.62).
CCS     counterparty credit spread, delta only: bucket = "1a", "1b", "2" ... "8" (Table 5; 1a and 1b aggregate as
        bucket 1); factor = tenor "0.5", "1", "3", "5", "10"; name = entity (or index series in bucket 8);
        quality = "IG" or "HY_NR"; group = legal group of the entity (or index family in bucket 8).
RCS     reference credit spread: bucket = 1 to 17 (Table 8); one factor per bucket (MAR50.68, MAR50.69).
EQ      bucket = 1 to 13 (Table 11); one factor per bucket (MAR50.72, MAR50.73).
CMDTY   bucket = 1 to 11 (Table 13); one factor per bucket (MAR50.76, MAR50.77).

Reading flagged where applied: if the across-bucket square-root argument is negative (it cannot be for the
non-negative gamma tables when |S_b| <= K_b and the gamma matrix is positive semidefinite, but the tables are not
checked for that here), it is floored at zero and `floored` is set.
"""

from __future__ import annotations

import math
from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass

from . import params as P

RISK_CLASSES = ("IR", "FX", "CCS", "RCS", "EQ", "CMDTY")
MEASURES = ("DELTA", "VEGA")


@dataclass(frozen=True)
class CvaSensitivity:
    """Sensitivity of the aggregate regulatory CVA (`cva`) and of the eligible hedges (`hedge`) to one risk factor."""

    risk_class: str
    measure: str
    bucket: str
    factor: str = ""
    name: str = ""
    quality: str = ""
    group: str = ""
    cva: float = 0.0
    hedge: float = 0.0

    def __post_init__(self) -> None:
        if self.risk_class not in RISK_CLASSES or self.measure not in MEASURES:
            raise ValueError(f"unknown risk class or measure: {self.risk_class!r}, {self.measure!r}")
        if self.risk_class == "CCS" and self.measure == "VEGA":
            raise ValueError("counterparty credit spread has no vega requirement (MAR50.45, MAR50.63)")
        if self.risk_class == "CCS":
            if self.bucket not in P.CCS_RW:
                raise ValueError(f"unknown counterparty credit spread bucket {self.bucket!r} (MAR50.63)")
            if self.factor not in P.CCS_TENORS:
                raise ValueError(f"counterparty credit spread tenor must be one of {P.CCS_TENORS} (MAR50.65)")
            if self.quality not in ("IG", "HY_NR") or not self.name:
                raise ValueError("a counterparty credit spread sensitivity needs a name and a quality IG or HY_NR")
        if not (math.isfinite(self.cva) and math.isfinite(self.hedge)):
            raise ValueError("sensitivities must be finite")


@dataclass(frozen=True)
class CvaBucketResult:
    bucket: str
    kb: float
    sb: float
    weighted: tuple[tuple[str, float, float], ...]  # (factor key, net WS_k, hedge WS_k^Hdg)


@dataclass(frozen=True)
class CvaClassResult:
    risk_class: str
    measure: str
    capital: float
    buckets: tuple[CvaBucketResult, ...]
    floored: bool = False


@dataclass(frozen=True)
class SaCvaResult:
    capital: float
    classes: tuple[CvaClassResult, ...]

    def get(self, risk_class: str, measure: str) -> CvaClassResult | None:
        for c in self.classes:
            if c.risk_class == risk_class and c.measure == measure:
                return c
        return None


def _aggregation_bucket(s: CvaSensitivity) -> str:
    return "1" if s.risk_class == "CCS" and s.bucket in ("1a", "1b") else s.bucket


def _factor_key(s: CvaSensitivity) -> tuple[str, ...]:
    if s.risk_class == "CCS":
        return (s.name, s.factor)
    if s.risk_class == "IR":
        return (s.factor,)
    return ("",)


def risk_weight(s: CvaSensitivity, reporting_currency: str = "USD") -> float:
    """RW_k for one sensitivity (MAR50.56 to MAR50.77)."""
    rc, m = s.risk_class, s.measure
    if rc == "IR":
        if m == "VEGA":
            if s.factor not in ("RATES_VOL", "INFLATION_VOL"):
                raise ValueError(f"IR vega factor must be RATES_VOL or INFLATION_VOL, got {s.factor!r}")
            return P.IR_RW_VEGA
        specified = s.bucket in P.IR_SPECIFIED_CURRENCIES or s.bucket == reporting_currency
        if specified:
            if s.factor not in P.IR_RW_SPECIFIED:
                raise ValueError(f"{s.bucket} is a specified currency: factor must be a tenor of {P.IR_TENORS} or INFLATION (MAR50.56)")
            return P.IR_RW_SPECIFIED[s.factor]
        if s.factor not in ("CURVE", "INFLATION"):
            raise ValueError(f"{s.bucket} is not a specified currency: factor must be CURVE or INFLATION (MAR50.57)")
        return P.IR_RW_OTHER
    if rc == "FX":
        if s.bucket == reporting_currency:
            raise ValueError("there is no FX bucket for the reporting currency (MAR50.59)")
        return P.FX_RW_DELTA if m == "DELTA" else P.FX_RW_VEGA
    if rc == "CCS":
        return P.CCS_RW[s.bucket][s.quality]
    b = int(s.bucket)
    if rc == "RCS":
        return P.RCS_RW_DELTA[b] if m == "DELTA" else P.RCS_RW_VEGA
    if rc == "EQ":
        if m == "DELTA":
            return P.EQ_RW_DELTA[b]
        return P.EQ_RW_VEGA_LARGE if b in P.EQ_LARGE_CAP_BUCKETS else P.EQ_RW_VEGA_OTHER
    return P.CMDTY_RW_DELTA[b] if m == "DELTA" else P.CMDTY_RW_VEGA


def _ir_rho(k: str, l: str, specified: bool, measure: str) -> float:  # noqa: E741
    if k == l:
        return 1.0
    if measure == "VEGA":
        return P.IR_RHO_VEGA
    if not specified:
        return P.IR_RHO_OTHER
    if "INFLATION" in (k, l):
        return P.IR_RHO_INFLATION
    i, j = P.IR_TENORS.index(k), P.IR_TENORS.index(l)
    return P.IR_RHO_SPECIFIED[(P.IR_TENORS[min(i, j)], P.IR_TENORS[max(i, j)])]


def _ccs_rho(a: CvaSensitivity, b: CvaSensitivity) -> float:
    """MAR50.65(4) and (5): rho_tenor x rho_name x rho_quality."""
    tenor = 1.0 if a.factor == b.factor else P.CCS_RHO_TENOR_DIFFERENT
    if _aggregation_bucket(a) == "8":
        if a.name == b.name:
            name = 1.0
        elif a.group and a.group == b.group:
            name = P.CCS_RHO_INDEX_DISTINCT_SERIES
        else:
            name = P.CCS_RHO_INDEX_OTHER
    elif a.name == b.name:
        name = 1.0
    elif a.group and a.group == b.group:
        name = P.CCS_RHO_NAME_RELATED
    else:
        name = P.CCS_RHO_NAME_UNRELATED
    quality = 1.0 if a.quality == b.quality else P.CCS_RHO_QUALITY_DIFFERENT
    return tenor * name * quality


def _gamma(risk_class: str, b: str, c: str) -> float:
    if risk_class == "IR":
        return P.IR_GAMMA
    if risk_class == "FX":
        return P.FX_GAMMA
    if risk_class == "CCS":
        return P.CCS_GAMMA[(min(b, c), max(b, c))]
    if risk_class == "RCS":
        return P.rcs_gamma(int(b), int(c))
    if risk_class == "EQ":
        return P.eq_gamma(int(b), int(c))
    return P.cmdty_gamma(int(b), int(c))


def _net_by_factor(items: list[CvaSensitivity]) -> list[tuple[CvaSensitivity, float, float]]:
    """Net CVA and hedge sensitivities to the same risk factor; return (representative, s_cva, s_hdg)."""
    net: dict[tuple[str, ...], list] = {}
    for s in items:
        key = _factor_key(s)
        if key in net:
            rep = net[key][0]
            if (rep.bucket, rep.quality, rep.group) != (s.bucket, s.quality, s.group):
                raise ValueError(f"risk factor {key} carries inconsistent bucket, quality or group")
            net[key][1] += s.cva
            net[key][2] += s.hedge
        else:
            net[key] = [s, s.cva, s.hedge]
    return [(v[0], v[1], v[2]) for _, v in sorted(net.items())]


def _validate_multiplier(multiplier: float) -> None:
    if not math.isfinite(multiplier) or multiplier < P.SA_MULTIPLIER:
        raise ValueError("SA-CVA multiplier must be finite and at least 1 (MAR50.41)")


def class_capital(
    sensitivities: Iterable[CvaSensitivity],
    risk_class: str,
    measure: str,
    reporting_currency: str = "USD",
    multiplier: float = P.SA_MULTIPLIER,
) -> CvaClassResult:
    """MAR50.47 to MAR50.53 for one risk class and one measure."""
    _validate_multiplier(multiplier)
    by_bucket: dict[str, list[CvaSensitivity]] = defaultdict(list)
    for s in sensitivities:
        if s.risk_class == risk_class and s.measure == measure:
            by_bucket[_aggregation_bucket(s)].append(s)
    buckets = []
    for bucket in sorted(by_bucket, key=lambda x: (len(x), x)):
        factors = _net_by_factor(by_bucket[bucket])
        rw = [risk_weight(s, reporting_currency) for s, _, _ in factors]
        ws = [w * (c - h) for w, (_, c, h) in zip(rw, factors, strict=True)]  # MAR50.51, MAR50.52
        ws_hdg = [w * h for w, (_, _, h) in zip(rw, factors, strict=True)]
        specified = bucket in P.IR_SPECIFIED_CURRENCIES or bucket == reporting_currency
        total = 0.0
        for i, (si, _, _) in enumerate(factors):
            for j, (sj, _, _) in enumerate(factors):
                if risk_class == "IR":
                    rho = _ir_rho(si.factor, sj.factor, specified, measure)
                elif risk_class == "CCS":
                    rho = 1.0 if i == j else _ccs_rho(si, sj)
                else:
                    rho = 1.0  # one risk factor per bucket
                total += rho * ws[i] * ws[j]
        total += P.SA_HEDGING_DISALLOWANCE * sum(x * x for x in ws_hdg)  # MAR50.53(1)
        kb = math.sqrt(max(total, 0.0))
        sb = max(min(sum(ws), kb), -kb)  # MAR50.53(3)
        keys = tuple(("/".join(_factor_key(s)).strip("/"), w, h) for (s, _, _), w, h in zip(factors, ws, ws_hdg, strict=True))
        buckets.append(CvaBucketResult(bucket, kb, sb, keys))
    inner = sum(b.kb**2 for b in buckets)
    for b in buckets:
        for c in buckets:
            if b.bucket != c.bucket:
                inner += _gamma(risk_class, b.bucket, c.bucket) * b.sb * c.sb
    floored = inner < 0.0
    return CvaClassResult(risk_class, measure, multiplier * math.sqrt(max(inner, 0.0)), tuple(buckets), floored)


def sa_cva_capital(
    sensitivities: Iterable[CvaSensitivity], reporting_currency: str = "USD", multiplier: float = P.SA_MULTIPLIER
) -> SaCvaResult:
    """MAR50.42 to MAR50.45: the simple sum of delta and vega capital over the risk classes."""
    _validate_multiplier(multiplier)
    items = list(sensitivities)
    present = sorted({(s.risk_class, s.measure) for s in items}, key=lambda x: (RISK_CLASSES.index(x[0]), MEASURES.index(x[1])))
    classes = tuple(class_capital(items, rc, m, reporting_currency, multiplier) for rc, m in present)
    return SaCvaResult(sum(c.capital for c in classes), classes)
