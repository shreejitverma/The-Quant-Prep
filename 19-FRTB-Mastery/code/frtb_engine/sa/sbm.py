"""Sensitivities-based method (MAR21): delta, vega and curvature for the seven risk classes.

Pipeline (MAR21.4, MAR21.5, MAR21.6, MAR21.7)
1. validate each `Sensitivity` against the regulatory risk factor definitions (MAR21.8 to MAR21.14);
2. net sensitivities to the same risk factor across trades (MAR21.4(2));
3. weight: WS_k = RW_k x s_k (MAR21.4(3)); curvature uses CVR+ and CVR- directly (MAR21.5(2));
4. aggregate within each bucket with rho (K_b, floored at zero) and across buckets with gamma;
5. repeat 4 under the medium, high and low correlation scenarios;
6. sum delta + vega + curvature over all risk classes per scenario and take the largest total.

How a `Sensitivity` maps to a regulatory risk factor
====================================================
GIRR (bucket = qualifier = ISO currency, MAR21.41; onshore and offshore curves are two curve names in one bucket)
  delta      label1 = tenor in years (MAR21.8(1)), label2 = curve name (for example OIS, IBOR3M).
             Inflation: label1 empty, label2 = INFLATION or INFLATION:<curve>.
             Cross-currency basis: label1 empty, label2 = XCCY or XCCY:<curve>.
  vega       label1 = option maturity, label2 = residual maturity of the underlying (MAR21.8(4)).
  curvature  label1 and label2 empty: one risk factor per currency (MAR21.8(5)).
CSR non-securitisation and CSR securitisation CTP (bucket = number, qualifier = issuer name)
  delta      label1 = tenor, label2 = BOND or CDS (MAR21.9(1), MAR21.11(2)).
  vega       label1 = option maturity; label2 is ignored (FAQ1 to MAR21.94).
  curvature  one risk factor per issuer, bond and CDS curves together (MAR21.9(3)).
CSR securitisation non-CTP (bucket = number, qualifier = tranche)
  as above with the tranche in place of the issuer (MAR21.10).
Equity (bucket = number, qualifier = issuer name)
  delta      label2 = SPOT or REPO (MAR21.12(1)).
  vega       label1 = option maturity (spot only, MAR21.12(2)).
  curvature  one risk factor per issuer spot price (MAR21.12(3)).
Commodity (bucket = number, qualifier = commodity)
  delta      label1 = tenor, label2 = delivery location (MAR21.13(1)).
  vega       label1 = option maturity (MAR21.13(2)).
  curvature  one risk factor per commodity (MAR21.13(3)).
FX (a variant code such as CNH is aggregated in its currency's bucket, CNY: MAR21.14(4) and its FAQ2)
  delta      bucket = qualifier = the non-reporting currency (MAR21.14(1), MAR21.86).
  vega       bucket = qualifier = the currency pair, for example EURUSD; label1 = option maturity (MAR21.14(2)).
  curvature  bucket = qualifier = currency; label2 = NO_REPORTING_CCY marks an option that does not reference
             the reporting currency, whose CVR is divided by 1.5 (MAR21.98).

Readings where the text leaves room (each is flagged where it is applied)
- Curvature correlations are the squared delta correlations, and the high and low scenarios are applied to the
  squared value (MAR21.100, MAR21.101).
- FX vega uses one bucket per currency pair: MAR21.91 reuses the delta buckets, but the vega risk factor of
  MAR21.14(2) is a pair, not a currency against the reporting currency.
- The simple-sum treatment of the CSR non-CTP "other sector" bucket (MAR21.71) is applied to vega and curvature as
  well as delta.
- GIRR vega for inflation and cross-currency basis (FAQ4 to MAR21.8) is not implemented and is rejected explicitly.
- An FX vega pair must be spelled one way across the portfolio (EURUSD or USDEUR, not both): the engine rejects a
  portfolio that uses both rather than guess a market convention.
- If the across-bucket square-root argument is still negative after the MAR21.4(5)(b) alternative specification,
  the engine floors it at zero and sets `floored` on the result so it can be escalated.
"""

from __future__ import annotations

import math
from collections import defaultdict
from collections.abc import Iterable, Sequence
from dataclasses import dataclass

import numpy as np

from ..core import (
    BucketResult,
    FactorResult,
    MeasureResult,
    RiskClass,
    RiskMeasure,
    SbmResult,
    Scenario,
    ScenarioResult,
    Sensitivity,
)
from . import params as P

FactorKey = tuple[str, str, str]  # (qualifier, label1, label2) after normalisation

CSR_CLASSES = (RiskClass.CSR_NS, RiskClass.CSR_SEC_NONCTP, RiskClass.CSR_SEC_CTP)
SCENARIOS = (Scenario.MEDIUM, Scenario.HIGH, Scenario.LOW)
FX_NO_REPORTING_MARKER = "NO_REPORTING_CCY"
# MAR21.14(4): no distinction between onshore and offshore variants of a currency for FX delta, vega and curvature;
# FAQ2 to MAR21.14 extends this to deliverable and non-deliverable variants and names KRO/KRW, BRO/BRL and INO/INR.
# CNH is the market code for offshore renminbi; it is not named in the text and is listed here as the commonest case.
FX_CURRENCY_VARIANTS: tuple[tuple[str, str], ...] = (("CNH", "CNY"), ("KRO", "KRW"), ("BRO", "BRL"), ("INO", "INR"))


class SensitivityError(ValueError):
    """A sensitivity does not describe a valid regulatory risk factor."""


@dataclass(frozen=True)
class SbmConfig:
    """Bank-level elections that change SbM parameters.

    reporting_currency        MAR21.15; also joins the GIRR specified currencies (MAR21.44 footnote 12).
    girr_sqrt2                divide GIRR risk weights of specified currencies by sqrt(2) (MAR21.44, a discretion).
    fx_sqrt2                  divide the FX risk weight of specified pairs and their first-order crosses by sqrt(2) (MAR21.88).
    covered_bonds_aa          issuers in CSR bucket 8 rated AA- or higher that take the optional 1.5% (MAR21.53 footnote 17).
    fx_curvature_scalar_all   divide every FX CVR by 1.5: the alternative of MAR21.98, which needs supervisory approval.
    fx_currency_variants      (variant code, currency) pairs treated as one FX risk factor (MAR21.14(4) and its FAQ2).
    girr_xccy_simple_sum      net all cross-currency basis curves of a currency, onshore and offshore, into one risk
                              factor: the simple sum of weighted sensitivities that MAR21.45 allows. Off by default,
                              in which case two basis curves are aggregated at 0% correlation (MAR21.49).
    """

    reporting_currency: str = "USD"
    girr_sqrt2: bool = True
    fx_sqrt2: bool = True
    covered_bonds_aa: frozenset[str] = frozenset()
    fx_curvature_scalar_all: bool = False
    fx_currency_variants: tuple[tuple[str, str], ...] = FX_CURRENCY_VARIANTS
    girr_xccy_simple_sum: bool = False


DEFAULT_CONFIG = SbmConfig()

# ---------------------------------------------------------------------------
# Labels and validation
# ---------------------------------------------------------------------------


def parse_tenor(label: str) -> float:
    """Parse a tenor label into years: '0.25', '5', '3m', '6M', '10y'."""
    text = label.strip().lower()
    if not text:
        raise SensitivityError("missing tenor")
    try:
        if text.endswith("m"):
            return float(text[:-1]) / 12.0
        if text.endswith("y"):
            return float(text[:-1])
        return float(text)
    except ValueError:
        raise SensitivityError(f"cannot parse tenor {label!r}") from None


def tenor_label(years: float) -> str:
    """Canonical tenor label: 0.25 -> '0.25', 5.0 -> '5'."""
    return f"{years:g}"


def _grid_tenor(label: str, grid: Sequence[float], what: str) -> float:
    years = parse_tenor(label)
    for g in grid:
        if abs(years - g) < 1e-9:
            return g
    allowed = ", ".join(tenor_label(g) for g in grid)
    raise SensitivityError(f"{what} {label!r} is not a prescribed vertex ({allowed})")


def girr_kind(label2: str) -> str:
    """RATE, INFLATION or XCCY from a GIRR delta label2."""
    head = label2.upper().split(":", 1)[0]
    return head if head in ("INFLATION", "XCCY") else "RATE"


def _bucket_number(s: Sensitivity, table: dict[int, object]) -> int:
    try:
        number = int(s.bucket)
    except ValueError:
        raise SensitivityError(f"unknown bucket {s.bucket!r} for {s.risk_class.value}") from None
    if number not in table or str(number) != s.bucket.strip():
        raise SensitivityError(f"unknown bucket {s.bucket!r} for {s.risk_class.value}")
    return number


def _is_currency(code: str) -> bool:
    return len(code) == 3 and code.isalpha() and code.isupper()


def fx_currency(code: str, config: SbmConfig = DEFAULT_CONFIG) -> str:
    """The currency an FX code stands for: an onshore, offshore or non-deliverable variant maps to its currency (MAR21.14(4))."""
    return dict(config.fx_currency_variants).get(code, code)


def canonical_bucket(s: Sensitivity, config: SbmConfig = DEFAULT_CONFIG) -> str:
    """Bucket a sensitivity is aggregated in: as given, except that FX currency variants share their currency's bucket."""
    bucket = s.bucket.strip()
    if s.risk_class is not RiskClass.FX:
        return bucket
    if s.measure is RiskMeasure.VEGA and len(bucket) == 6:
        return fx_currency(bucket[:3], config) + fx_currency(bucket[3:], config)
    return fx_currency(bucket, config)


_BUCKET_TABLES: dict[RiskClass, dict[int, object]] = {
    RiskClass.CSR_NS: P.CSR_NS_RW,
    RiskClass.CSR_SEC_CTP: P.CSR_CTP_RW,
    RiskClass.CSR_SEC_NONCTP: P.CSR_NONCTP_RW,
    RiskClass.EQUITY: P.EQUITY_RW_SPOT,
    RiskClass.COMMODITY: P.COMMODITY_RW,
}


def factor_key(s: Sensitivity, config: SbmConfig = DEFAULT_CONFIG) -> FactorKey:
    """Validate a sensitivity and return its normalised risk factor key inside its bucket.

    Raises `SensitivityError` naming the problem: unknown bucket, missing or off-grid tenor, wrong label.
    """
    rc, m = s.risk_class, s.measure
    if not s.qualifier.strip():
        raise SensitivityError("missing qualifier")
    q = s.qualifier.strip()
    if rc is RiskClass.GIRR:
        if not _is_currency(s.bucket) or q != s.bucket:
            raise SensitivityError(f"GIRR bucket and qualifier must be the same ISO currency code, got {s.bucket!r} and {q!r}")
        if fx_currency(q, config) != q:
            raise SensitivityError(
                f"GIRR bucket {q} is a variant of {fx_currency(q, config)}: onshore and offshore curves are two curves of one "
                f"currency (MAR21.8(1)(c)), so use bucket {fx_currency(q, config)} with a distinct curve name"
            )
        if m is RiskMeasure.DELTA:
            kind = girr_kind(s.label2)
            if kind == "RATE":
                if not s.label2.strip():
                    raise SensitivityError("GIRR delta needs a curve name in label2 (or INFLATION / XCCY)")
                return (q, tenor_label(_grid_tenor(s.label1, P.GIRR_TENORS, "GIRR tenor")), s.label2.strip().upper())
            if s.label1.strip():
                raise SensitivityError(f"GIRR {kind} has no term structure (MAR21.8): label1 must be empty")
            if kind == "XCCY" and config.girr_xccy_simple_sum:
                return (q, "", "XCCY")  # MAR21.45: onshore and offshore basis curves added into one risk factor
            return (q, "", s.label2.strip().upper())
        if m is RiskMeasure.VEGA:
            if girr_kind(s.label2) != "RATE":
                raise SensitivityError("GIRR vega for inflation and cross-currency basis (FAQ4 to MAR21.8) is not implemented")
            opt = _grid_tenor(s.label1, P.VEGA_OPTION_MATURITIES, "option maturity")
            und = _grid_tenor(s.label2, P.GIRR_VEGA_UNDERLYING_MATURITIES, "underlying residual maturity")
            return (q, tenor_label(opt), tenor_label(und))
        if s.label1.strip() or girr_kind(s.label2) != "RATE":
            raise SensitivityError(
                "GIRR curvature is one risk factor per currency: label1 must be empty, and inflation and cross-currency"
                " basis have no curvature risk (MAR21.8(5)(b))"
            )
        return (q, "", "")
    if rc is RiskClass.FX:
        if m is RiskMeasure.VEGA:
            if len(q) != 6 or not _is_currency(q[:3]) or not _is_currency(q[3:]) or q[:3] == q[3:] or s.bucket != q:
                raise SensitivityError(f"FX vega bucket and qualifier must be the same currency pair such as EURUSD, got {s.bucket!r}")
            pair = canonical_bucket(s, config)
            if pair[:3] == pair[3:]:
                raise SensitivityError(f"FX vega pair {q} joins two variants of one currency: there is no FX risk factor (MAR21.14(4))")
            return (pair, tenor_label(_grid_tenor(s.label1, P.VEGA_OPTION_MATURITIES, "option maturity")), "")
        if not _is_currency(s.bucket) or q != s.bucket:
            raise SensitivityError(f"FX bucket and qualifier must be the same ISO currency code, got {s.bucket!r} and {q!r}")
        if fx_currency(q, config) == fx_currency(config.reporting_currency, config) and not (
            m is RiskMeasure.CURVATURE and config.fx_curvature_scalar_all
        ):
            raise SensitivityError(f"FX risk factor {q} is the reporting currency: there is no exchange rate to shock (MAR21.14)")
        if m is RiskMeasure.CURVATURE and s.label2.strip().upper() not in ("", FX_NO_REPORTING_MARKER):
            raise SensitivityError(f"FX curvature label2 must be empty or {FX_NO_REPORTING_MARKER}")
        return (fx_currency(q, config), "", "")
    # bucketed classes: CSR (three kinds), equity, commodity
    number = _bucket_number(s, _BUCKET_TABLES[rc])
    if rc is RiskClass.EQUITY and m is not RiskMeasure.DELTA and s.label2.strip().upper() == "REPO":
        raise SensitivityError("equity repo rates have no vega or curvature risk (MAR21.12)")
    if m is RiskMeasure.CURVATURE:
        return (q, "", "")
    if m is RiskMeasure.VEGA:
        return (q, tenor_label(_grid_tenor(s.label1, P.VEGA_OPTION_MATURITIES, "option maturity")), "")
    if rc in CSR_CLASSES:
        curve = s.label2.strip().upper()
        if curve not in ("BOND", "CDS"):
            raise SensitivityError(f"CSR delta label2 must be BOND or CDS, got {s.label2!r}")
        return (q, tenor_label(_grid_tenor(s.label1, P.CSR_TENORS, "CSR tenor")), curve)
    if rc is RiskClass.EQUITY:
        kind = s.label2.strip().upper()
        if kind not in ("SPOT", "REPO"):
            raise SensitivityError(f"equity delta label2 must be SPOT or REPO, got {s.label2!r}")
        return (q, "", kind)
    assert rc is RiskClass.COMMODITY and number
    return (q, tenor_label(_grid_tenor(s.label1, P.COMMODITY_TENORS, "commodity tenor")), s.label2.strip().upper())


def validate_sensitivity(s: Sensitivity, config: SbmConfig = DEFAULT_CONFIG) -> None:
    """Raise `SensitivityError` if `s` is not a valid regulatory risk factor."""
    factor_key(s, config)


# ---------------------------------------------------------------------------
# Risk weights
# ---------------------------------------------------------------------------


def girr_sqrt2_applies(currency: str, config: SbmConfig) -> bool:
    return config.girr_sqrt2 and (currency in P.GIRR_SPECIFIED_CURRENCIES or currency == config.reporting_currency)


def fx_sqrt2_applies(currency: str, config: SbmConfig) -> bool:
    return config.fx_sqrt2 and P.fx_pair_is_specified(fx_currency(currency, config), fx_currency(config.reporting_currency, config))


def delta_risk_weight(risk_class: RiskClass, bucket: str, key: FactorKey, config: SbmConfig = DEFAULT_CONFIG) -> float:
    """Delta risk weight of a normalised risk factor.

    MAR21.42 to MAR21.44 (GIRR), MAR21.53 (CSR), MAR21.59 (CTP), MAR21.64 to MAR21.67 (non-CTP), MAR21.77 (equity),
    MAR21.82 (commodity), MAR21.87 and MAR21.88 (FX).
    """
    qualifier, label1, label2 = key
    if risk_class is RiskClass.GIRR:
        kind = girr_kind(label2)
        rw = P.GIRR_RW[float(label1)] if kind == "RATE" else (P.GIRR_RW_INFLATION if kind == "INFLATION" else P.GIRR_RW_XCCY_BASIS)
        return rw / P.SQRT2 if girr_sqrt2_applies(bucket, config) else rw
    if risk_class is RiskClass.FX:
        return P.FX_RW / P.SQRT2 if fx_sqrt2_applies(bucket, config) else P.FX_RW
    b = int(bucket)
    if risk_class is RiskClass.CSR_NS:
        if b == 8 and qualifier in config.covered_bonds_aa:
            return P.CSR_NS_RW_COVERED_AA
        return P.CSR_NS_RW[b]
    if risk_class is RiskClass.CSR_SEC_CTP:
        return P.CSR_CTP_RW[b]
    if risk_class is RiskClass.CSR_SEC_NONCTP:
        return P.CSR_NONCTP_RW[b]
    if risk_class is RiskClass.EQUITY:
        return P.EQUITY_RW_REPO[b] if label2 == "REPO" else P.EQUITY_RW_SPOT[b]
    return P.COMMODITY_RW[b]


def curvature_risk_weight(risk_class: RiskClass, bucket: str, config: SbmConfig = DEFAULT_CONFIG) -> float:
    """Size of the curvature shock (MAR21.98, MAR21.99).

    FX and equity: a relative shift equal to the delta risk weight. GIRR, CSR and commodity: a parallel shift of
    the whole curve by the highest prescribed delta risk weight of the bucket (relative for commodities, FAQ1 to
    MAR21.99). For GIRR the bank's sqrt(2) election is carried through, which is a reading: the text says
    "highest prescribed delta risk weight for each bucket" without addressing MAR21.44.
    """
    if risk_class is RiskClass.GIRR:
        rw = max(P.GIRR_RW.values())
        return rw / P.SQRT2 if girr_sqrt2_applies(bucket, config) else rw
    if risk_class is RiskClass.EQUITY:
        return P.EQUITY_RW_SPOT[int(bucket)]
    return delta_risk_weight(risk_class, bucket, ("", "", ""), config)


# ---------------------------------------------------------------------------
# Correlations (medium scenario)
# ---------------------------------------------------------------------------

_OTHER_BUCKETS = {
    RiskClass.CSR_NS: P.CSR_NS_OTHER_BUCKET,
    RiskClass.CSR_SEC_CTP: P.CSR_CTP_OTHER_BUCKET,
    RiskClass.CSR_SEC_NONCTP: P.CSR_NONCTP_OTHER_BUCKET,
    RiskClass.EQUITY: P.EQUITY_OTHER_BUCKET,
}


def is_other_bucket(risk_class: RiskClass, bucket: str) -> bool:
    """Buckets aggregated without correlations (MAR21.56, MAR21.69, MAR21.79); the CTP inherits MAR21.56 through MAR21.58(1)."""
    return risk_class in _OTHER_BUCKETS and int(bucket) == _OTHER_BUCKETS[risk_class]


def _name_correlation(risk_class: RiskClass, bucket: str) -> float:
    """Correlation between two different names (issuers, tranches, commodities) in one bucket."""
    b = int(bucket)
    if risk_class in (RiskClass.CSR_NS, RiskClass.CSR_SEC_CTP):
        return P.CSR_NS_RHO_NAME_INDEX if b in P.CSR_NS_INDEX_BUCKETS else P.CSR_NS_RHO_NAME
    if risk_class is RiskClass.CSR_SEC_NONCTP:
        return P.CSR_NONCTP_RHO_TRANCHE
    if risk_class is RiskClass.EQUITY:
        return P.EQUITY_RHO[b]
    return P.COMMODITY_RHO_CTY[b]


def _girr_delta_rho(k: FactorKey, l: FactorKey) -> float:  # noqa: E741
    kind_k, kind_l = girr_kind(k[2]), girr_kind(l[2])
    if "XCCY" in (kind_k, kind_l):
        return P.GIRR_RHO_XCCY_VS_ANY  # MAR21.49
    if kind_k == kind_l == "INFLATION":
        return P.GIRR_RHO_DIFFERENT_CURVE  # FAQ1 to MAR21.47
    if "INFLATION" in (kind_k, kind_l):
        return P.GIRR_RHO_INFLATION_VS_RATE  # MAR21.48
    rho = P.girr_tenor_correlation(float(k[1]), float(l[1]))  # MAR21.46
    return rho if k[2] == l[2] else rho * P.GIRR_RHO_DIFFERENT_CURVE  # MAR21.45, MAR21.47


def delta_correlation(risk_class: RiskClass, bucket: str, k: FactorKey, l: FactorKey) -> float:  # noqa: E741
    """Medium-scenario rho between two different delta risk factors of one bucket."""
    if k == l:
        return 1.0
    if risk_class is RiskClass.GIRR:
        return _girr_delta_rho(k, l)
    if risk_class is RiskClass.FX:
        raise ValueError("an FX delta bucket holds a single risk factor")
    same_name = k[0] == l[0]
    if risk_class in CSR_CLASSES:
        ctp, nonctp = risk_class is RiskClass.CSR_SEC_CTP, risk_class is RiskClass.CSR_SEC_NONCTP
        name = 1.0 if same_name else _name_correlation(risk_class, bucket)
        tenor = 1.0 if k[1] == l[1] else (P.CSR_NONCTP_RHO_TENOR if nonctp else P.CSR_NS_RHO_TENOR)
        basis_value = P.CSR_CTP_RHO_BASIS if ctp else (P.CSR_NONCTP_RHO_BASIS if nonctp else P.CSR_NS_RHO_BASIS)
        basis = 1.0 if k[2] == l[2] else basis_value
        return name * tenor * basis  # MAR21.54, MAR21.55, MAR21.60, MAR21.68
    if risk_class is RiskClass.EQUITY:
        same_kind = k[2] == l[2]
        if same_name:
            return P.EQUITY_RHO_SPOT_REPO  # MAR21.78(1): spot against repo of the same issuer
        rho = _name_correlation(risk_class, bucket)  # MAR21.78(2), (3)
        return rho if same_kind else rho * P.EQUITY_RHO_SPOT_REPO  # MAR21.78(4)
    cty = 1.0 if same_name else _name_correlation(risk_class, bucket)
    tenor = 1.0 if k[1] == l[1] else P.COMMODITY_RHO_TENOR
    basis = 1.0 if k[2] == l[2] else P.COMMODITY_RHO_BASIS
    return cty * tenor * basis  # MAR21.83


def vega_correlation(risk_class: RiskClass, bucket: str, k: FactorKey, l: FactorKey) -> float:  # noqa: E741
    """Medium-scenario rho between two different vega risk factors of one bucket (MAR21.93, MAR21.94)."""
    if k == l:
        return 1.0
    option = P.vega_maturity_correlation(float(k[1]), float(l[1]))
    if risk_class is RiskClass.GIRR:
        return min(option * P.vega_maturity_correlation(float(k[2]), float(l[2])), 1.0)
    if risk_class is RiskClass.FX or k[0] == l[0]:
        delta = 1.0
    else:
        delta = _name_correlation(risk_class, bucket)
    return min(delta * option, 1.0)


def curvature_correlation(risk_class: RiskClass, bucket: str, k: FactorKey, l: FactorKey) -> float:  # noqa: E741
    """Medium-scenario curvature rho: the squared delta correlation along the name dimension (MAR21.100)."""
    if k == l:
        return 1.0
    if risk_class in (RiskClass.GIRR, RiskClass.FX):
        raise ValueError("a GIRR or FX curvature bucket holds a single risk factor")
    return _name_correlation(risk_class, bucket) ** 2


def bucket_gamma(risk_class: RiskClass, bucket_b: str, bucket_c: str) -> float:
    """Medium-scenario delta and vega gamma between two different buckets (MAR21.50, .57, .61, .70, .80, .85, .89, .95)."""
    if risk_class is RiskClass.GIRR:
        return P.GIRR_GAMMA
    if risk_class is RiskClass.FX:
        return P.FX_GAMMA
    b, c = int(bucket_b), int(bucket_c)
    if risk_class in (RiskClass.CSR_NS, RiskClass.CSR_SEC_CTP):
        return P.csr_ns_gamma(b, c)
    if risk_class is RiskClass.CSR_SEC_NONCTP:
        return P.CSR_NONCTP_GAMMA
    if risk_class is RiskClass.EQUITY:
        return P.equity_gamma(b, c)
    return P.commodity_gamma(b, c)


def correlation_matrix(
    risk_class: RiskClass, measure: RiskMeasure, bucket: str, keys: Sequence[FactorKey], scenario: Scenario
) -> np.ndarray:
    """Scenario-adjusted rho matrix of one bucket, with a unit diagonal."""
    fn = {RiskMeasure.DELTA: delta_correlation, RiskMeasure.VEGA: vega_correlation, RiskMeasure.CURVATURE: curvature_correlation}[measure]
    n = len(keys)
    rho = np.eye(n)
    for i in range(n):
        for j in range(i + 1, n):
            rho[i, j] = rho[j, i] = P.scenario_correlation(fn(risk_class, bucket, keys[i], keys[j]), scenario)
    return rho


def gamma_matrix(risk_class: RiskClass, measure: RiskMeasure, buckets: Sequence[str], scenario: Scenario) -> np.ndarray:
    """Scenario-adjusted gamma matrix across buckets with a zero diagonal; squared first for curvature (MAR21.101)."""
    n = len(buckets)
    gamma = np.zeros((n, n))
    for i in range(n):
        for j in range(i + 1, n):
            g = bucket_gamma(risk_class, buckets[i], buckets[j])
            if measure is RiskMeasure.CURVATURE:
                g = g * g
            gamma[i, j] = gamma[j, i] = P.scenario_correlation(g, scenario)
    return gamma


# ---------------------------------------------------------------------------
# Netting
# ---------------------------------------------------------------------------

GroupKey = tuple[RiskClass, RiskMeasure]


def effective_cvr(s: Sensitivity, config: SbmConfig = DEFAULT_CONFIG) -> tuple[float, float]:
    """CVR+ and CVR- of one record as they enter the aggregation: FX records under the 1.5 scalar are divided (MAR21.98)."""
    fx_curvature = s.risk_class is RiskClass.FX and s.measure is RiskMeasure.CURVATURE
    if fx_curvature and (config.fx_curvature_scalar_all or s.label2.strip().upper() == FX_NO_REPORTING_MARKER):
        return s.cvr_up / P.FX_CURVATURE_SCALAR, s.cvr_down / P.FX_CURVATURE_SCALAR
    return s.cvr_up, s.cvr_down


def net_sensitivities(
    sensitivities: Iterable[Sensitivity], config: SbmConfig = DEFAULT_CONFIG
) -> dict[GroupKey, dict[str, dict[FactorKey, tuple[float, float, float]]]]:
    """Net to one record per regulatory risk factor (MAR21.4(2)).

    Returns {(risk class, measure): {bucket: {factor key: (net amount, net CVR+, net CVR-)}}}.
    """
    out: dict[GroupKey, dict[str, dict[FactorKey, list[float]]]] = defaultdict(lambda: defaultdict(dict))
    for s in sensitivities:
        key = factor_key(s, config)
        up, down = effective_cvr(s, config)
        cell = out[(s.risk_class, s.measure)][canonical_bucket(s, config)].setdefault(key, [0.0, 0.0, 0.0])
        cell[0] += s.amount
        cell[1] += up
        cell[2] += down
    _reject_reversed_fx_vega_pairs(out.get((RiskClass.FX, RiskMeasure.VEGA), {}))
    return {g: {b: {k: (v[0], v[1], v[2]) for k, v in f.items()} for b, f in buckets.items()} for g, buckets in out.items()}


def _reject_reversed_fx_vega_pairs(buckets: Iterable[str]) -> None:
    """The implied volatility of EURUSD and of USDEUR is one risk factor (MAR21.14(2)), so it needs one spelling.

    Two spellings would become two buckets joined by gamma = 60% (MAR21.89) and offsetting vega would not net.
    """
    pairs = set(buckets)
    for pair in sorted(pairs):
        reverse = pair[3:] + pair[:3]
        if pair < reverse and reverse in pairs:
            raise SensitivityError(f"FX vega pair is spelled both {pair} and {reverse}: use one spelling so the sensitivities net")


def _bucket_sort_key(bucket: str) -> tuple[int, int, str]:
    return (0, int(bucket), "") if bucket.isdigit() else (1, 0, bucket)


# ---------------------------------------------------------------------------
# Aggregation
# ---------------------------------------------------------------------------


def _require_finite(value: float, what: str) -> float:
    """Raise on NaN or infinity: max(x, nan) is x in Python, so a non-finite term would otherwise vanish silently."""
    if not math.isfinite(value):
        raise ValueError(f"{what} is not finite ({value!r}): a NaN input or a floating-point overflow")
    return value


def psi(a: float, b: float) -> float:
    """MAR21.5(3)(b), (4)(b): 0 if both arguments are negative, 1 otherwise."""
    return 0.0 if a < 0.0 and b < 0.0 else 1.0


def _delta_vega_bucket(
    risk_class: RiskClass, measure: RiskMeasure, bucket: str, factors: Sequence[FactorResult], scenario: Scenario
) -> BucketResult:
    ws = np.array([f.weighted for f in factors])
    sb = float(ws.sum())
    if is_other_bucket(risk_class, bucket):
        kb = _require_finite(float(np.abs(ws).sum()), f"K_b of bucket {bucket}")  # MAR21.56(1), MAR21.69(1), MAR21.79(1)
    else:
        keys = [(f.qualifier, f.label1, f.label2) for f in factors]
        rho = correlation_matrix(risk_class, measure, bucket, keys, scenario)
        kb = math.sqrt(max(_require_finite(float(ws @ rho @ ws), f"K_b^2 of bucket {bucket}"), 0.0))  # MAR21.4(4)
    return BucketResult(bucket, kb, _require_finite(sb, f"S_b of bucket {bucket}"), tuple(factors))


def _curvature_side(cvr: np.ndarray, rho: np.ndarray) -> float:
    """K_b+ or K_b- of MAR21.5(3): sqrt(max(0, sum max(CVR_k, 0)^2 + sum_{k != l} rho_kl CVR_k CVR_l psi))."""
    total = float((np.maximum(cvr, 0.0) ** 2).sum())
    n = len(cvr)
    for i in range(n):
        for j in range(n):
            if i != j:
                total += rho[i, j] * cvr[i] * cvr[j] * psi(cvr[i], cvr[j])
    return math.sqrt(max(_require_finite(total, "curvature K_b^2"), 0.0))


def _curvature_bucket(risk_class: RiskClass, bucket: str, factors: Sequence[FactorResult], scenario: Scenario) -> BucketResult:
    up = np.array([f.cvr_up for f in factors])
    down = np.array([f.cvr_down for f in factors])
    if is_other_bucket(risk_class, bucket):
        kb_up = _require_finite(float(np.maximum(up, 0.0).sum()), f"K_b+ of bucket {bucket}")  # MAR21.56(2), .69(2), .79(2)
        kb_down = _require_finite(float(np.maximum(down, 0.0).sum()), f"K_b- of bucket {bucket}")
    else:
        keys = [(f.qualifier, f.label1, f.label2) for f in factors]
        rho = correlation_matrix(risk_class, RiskMeasure.CURVATURE, bucket, keys, scenario)
        kb_up, kb_down = _curvature_side(up, rho), _curvature_side(down, rho)
    if kb_up != kb_down:
        select_up = kb_up > kb_down
    else:
        select_up = float(up.sum()) > float(down.sum())  # MAR21.5(3)(a)(iii)
    sb = _require_finite(float(up.sum()) if select_up else float(down.sum()), f"S_b of bucket {bucket}")  # MAR21.5(4)(a)
    return BucketResult(bucket, max(kb_up, kb_down), sb, tuple(factors), kb_up, kb_down, "up" if select_up else "down")


def _across_buckets(risk_class: RiskClass, measure: RiskMeasure, buckets: list[BucketResult], scenario: Scenario) -> MeasureResult:
    additive = [b for b in buckets if risk_class is RiskClass.CSR_SEC_NONCTP and is_other_bucket(risk_class, b.bucket)]  # MAR21.71
    core = [b for b in buckets if b not in additive]
    kb = np.array([b.kb for b in core])
    sb = np.array([b.sb for b in core])
    gamma = gamma_matrix(risk_class, measure, [b.bucket for b in core], scenario)
    alternative = floored = False
    if measure is RiskMeasure.CURVATURE:
        cross = sum(gamma[i, j] * sb[i] * sb[j] * psi(sb[i], sb[j]) for i in range(len(core)) for j in range(len(core)) if i != j)
        arg = _require_finite(float((kb**2).sum() + cross), "across-bucket argument")  # MAR21.5(4), floored at zero by the formula
    else:
        arg = _require_finite(float((kb**2).sum() + sb @ gamma @ sb), "across-bucket argument")  # MAR21.4(5)
        if arg < 0.0:
            sb = np.clip(sb, -kb, kb)  # MAR21.4(5)(b): S_b = max(min(sum WS_k, K_b), -K_b)
            arg = _require_finite(float((kb**2).sum() + sb @ gamma @ sb), "across-bucket argument")
            alternative = True
            core = [BucketResult(b.bucket, b.kb, float(s), b.factors) for b, s in zip(core, sb, strict=True)]
        if arg < 0.0:
            floored = True  # not prescribed by the text: reported, never silent
    capital = _require_finite(math.sqrt(max(arg, 0.0)) + sum(b.kb for b in additive), "capital")
    return MeasureResult(risk_class, measure, scenario, capital, tuple(core + additive), alternative, floored)


def _factor_results(
    risk_class: RiskClass, measure: RiskMeasure, bucket: str, net: dict[FactorKey, tuple[float, float, float]], config: SbmConfig
) -> list[FactorResult]:
    out = []
    for key in sorted(net):
        amount, up, down = net[key]
        if measure is RiskMeasure.CURVATURE:
            out.append(FactorResult(key[0], key[1], key[2], 0.0, 0.0, 0.0, up, down))
            continue
        rw = delta_risk_weight(risk_class, bucket, key, config) if measure is RiskMeasure.DELTA else P.vega_risk_weight(risk_class, bucket)
        out.append(FactorResult(key[0], key[1], key[2], amount, rw, rw * amount))
    return out


def measure_capital(
    risk_class: RiskClass,
    measure: RiskMeasure,
    net: dict[str, dict[FactorKey, tuple[float, float, float]]],
    scenario: Scenario,
    config: SbmConfig = DEFAULT_CONFIG,
) -> MeasureResult:
    """Capital of one (risk class, measure) under one scenario from netted risk factors.

    Every net amount, CVR+ and CVR- must be finite, and so must every intermediate quadratic form: a NaN CVR-
    would otherwise lose the max(K_b+, K_b-) comparison and leave a finite, wrong capital.
    """
    for bucket, factors in net.items():
        for key, values in factors.items():
            for value in values:
                _require_finite(value, f"net sensitivity {risk_class.value} {measure.value} bucket {bucket} factor {key}")
    buckets = []
    for bucket in sorted(net, key=_bucket_sort_key):
        factors = _factor_results(risk_class, measure, bucket, net[bucket], config)
        if measure is RiskMeasure.CURVATURE:
            buckets.append(_curvature_bucket(risk_class, bucket, factors, scenario))
        else:
            buckets.append(_delta_vega_bucket(risk_class, measure, bucket, factors, scenario))
    return _across_buckets(risk_class, measure, buckets, scenario)


def sbm_capital(sensitivities: Iterable[Sensitivity], config: SbmConfig = DEFAULT_CONFIG) -> SbmResult:
    """SbM capital of a portfolio: the largest of the three scenario totals (MAR21.7).

    An empty portfolio returns zero capital with the medium scenario reported as binding.
    Ties between scenarios resolve in the order medium, high, low.
    """
    net = net_sensitivities(sensitivities, config)
    order = [(rc, m) for rc in RiskClass for m in RiskMeasure if (rc, m) in net]
    scenarios = []
    for scenario in SCENARIOS:
        measures = tuple(measure_capital(rc, m, net[(rc, m)], scenario, config) for rc, m in order)
        total = _require_finite(sum(r.capital for r in measures), f"{scenario.value} scenario total")
        scenarios.append(ScenarioResult(scenario, total, measures))
    binding = max(scenarios, key=lambda s: s.total)  # max keeps the first of equal totals
    return SbmResult(binding.total, binding.scenario, tuple(scenarios))


def sbm_capital_by_desk(sensitivities: Iterable[Sensitivity], config: SbmConfig = DEFAULT_CONFIG) -> dict[str, SbmResult]:
    """SbM capital of each desk as a standalone portfolio, each with its own binding scenario (MAR21.7(2)(b))."""
    by_desk: dict[str, list[Sensitivity]] = defaultdict(list)
    for s in sensitivities:
        by_desk[s.desk].append(s)
    return {desk: sbm_capital(items, config) for desk, items in sorted(by_desk.items())}
