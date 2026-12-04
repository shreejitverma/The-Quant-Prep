"""Read and write a CRIF-style CSV for the standardised approach.

CRIF, the ISDA Common Risk Interchange Format, is the column-based file layout the industry uses to exchange
risk data. ISDA describes it (isda.org, "ISDA CRIF", read 2026-12-04) as a standard first developed for the
ISDA SIMM that now also carries the inputs for FRTB-SA, SA-CVA and SA-CCR capital benchmarking, with the rules
for each model set out in ISDA risk data standards. Those standards could not be fetched for this build, so this
module is "CRIF-style": it keeps the familiar sensitivity columns (RiskType, Qualifier, Bucket, Label1, Label2,
Amount, AmountCurrency, AmountUSD) and makes no claim of conformance to any ISDA CRIF version. The RiskType
vocabulary, the label conventions and the extension columns below are this engine's own, and a production feed
needs a mapping layer checked against the ISDA document.

Columns
=======
Desk, TradeID        trading desk (MAR12) and trade identifier.
RiskType             see the table below.
Qualifier, Bucket,   the risk factor, exactly as documented in `frtb_engine.sa.sbm` (currency, issuer, tranche,
Label1, Label2       commodity or pair; bucket; tenor or option maturity; curve, basis or underlying maturity).
Amount               delta or vega sensitivity (MAR21.19 to MAR21.25), or the JTD market value of a securitisation.
AmountCurrency       currency of Amount.
AmountUSD            Amount in USD; used when AmountCurrency differs from a USD reporting currency.
CVRUp, CVRDown       curvature rows: CVR+ and CVR- of MAR21.5(2), positive = loss, in the reporting currency.
Notional, PnL        DRC_NONSEC: bond-equivalent notional and cumulative P&L (MAR22.11). RRAO: gross notional (MAR23.8).
MaturityYears        DRC rows: residual maturity (MAR22.15); default 1.
CreditQuality        DRC rows: AAA, AA, A, BBB, BB, B, CCC, UNRATED or DEFAULTED (MAR22.24).
Seniority            DRC_NONSEC: COVERED, SENIOR, NON_SENIOR or EQUITY (MAR22.12).
RiskWeight           DRC securitisation rows: default risk weight as a fraction of JTD (MAR22.34, MAR22.42); optional
                     override on DRC_NONSEC (MAR22.7).
Flag                 DRC_NONSEC: LONG or SHORT when the notional is zero. RRAO: BACK_TO_BACK or LISTED_OR_CLEARABLE (MAR23.7).
                     FX curvature: NO_REPORTING_CCY may be given here or in Label2 (MAR21.98).

RiskType                                        rows it creates
<class>_DELTA, <class>_VEGA, <class>_CURV       `Sensitivity`, with <class> one of GIRR, CSR_NONSEC, CSR_SECNONCTP,
                                                CSR_SECCTP, EQ, COMM, FX
DRC_NONSEC                                      `DrcPosition`
DRC_SECNONCTP, DRC_SECCTP                       `SecDrcPosition`
RRAO_EXOTIC, RRAO_OTHER                         `RraoPosition`

Every monetary column except Amount is in the reporting currency. Errors raise `CrifError` with the row number.
"""

from __future__ import annotations

import csv
import math
from collections.abc import Iterable, Mapping
from pathlib import Path

from .core import RiskClass, RiskMeasure, Sensitivity
from .sa import params as P
from .sa.capital import SaPortfolio
from .sa.drc import DrcPosition, SecDrcPosition
from .sa.rrao import EXOTIC, OTHER, RraoPosition
from .sa.sbm import DEFAULT_CONFIG, FX_NO_REPORTING_MARKER, SbmConfig, SensitivityError, validate_sensitivity

STANDARD_COLUMNS = ("Desk", "TradeID", "RiskType", "Qualifier", "Bucket", "Label1", "Label2", "Amount", "AmountCurrency", "AmountUSD")
EXTENSION_COLUMNS = ("CVRUp", "CVRDown", "Notional", "PnL", "MaturityYears", "CreditQuality", "Seniority", "RiskWeight", "Flag")
COLUMNS = STANDARD_COLUMNS + EXTENSION_COLUMNS
REQUIRED_COLUMNS = ("Desk", "TradeID", "RiskType", "Qualifier", "Bucket")  # Qualifier and Bucket may be empty on RRAO rows

CLASS_CODES = {
    "GIRR": RiskClass.GIRR,
    "CSR_NONSEC": RiskClass.CSR_NS,
    "CSR_SECNONCTP": RiskClass.CSR_SEC_NONCTP,
    "CSR_SECCTP": RiskClass.CSR_SEC_CTP,
    "EQ": RiskClass.EQUITY,
    "COMM": RiskClass.COMMODITY,
    "FX": RiskClass.FX,
}
MEASURE_CODES = {"DELTA": RiskMeasure.DELTA, "VEGA": RiskMeasure.VEGA, "CURV": RiskMeasure.CURVATURE}
SBM_RISK_TYPES = {f"{c}_{m}": (rc, rm) for c, rc in CLASS_CODES.items() for m, rm in MEASURE_CODES.items()}
_CLASS_TO_CODE = {rc: c for c, rc in CLASS_CODES.items()}
_MEASURE_TO_CODE = {rm: m for m, rm in MEASURE_CODES.items()}
DRC_RISK_TYPES = ("DRC_NONSEC", "DRC_SECNONCTP", "DRC_SECCTP")
RRAO_RISK_TYPES = {"RRAO_EXOTIC": EXOTIC, "RRAO_OTHER": OTHER}
RISK_TYPES = (*SBM_RISK_TYPES, *DRC_RISK_TYPES, *RRAO_RISK_TYPES)


class CrifError(ValueError):
    """A CRIF row cannot be turned into a valid engine input."""

    def __init__(self, row: int, message: str) -> None:
        super().__init__(f"CRIF row {row}: {message}")
        self.row = row
        self.message = message


def _number(row: Mapping[str, str], column: str, line: int, default: float | None = None) -> float:
    text = (row.get(column) or "").strip()
    if not text:
        if default is None:
            raise CrifError(line, f"missing {column}")
        return default
    try:
        value = float(text)
    except ValueError:
        raise CrifError(line, f"{column} is not a number: {text!r}") from None
    if not math.isfinite(value):
        raise CrifError(line, f"{column} must be finite, got {text!r}")
    return value


def _text(row: Mapping[str, str], column: str) -> str:
    return (row.get(column) or "").strip()


def _reporting_amount(row: Mapping[str, str], line: int, reporting_currency: str) -> float:
    amount = _number(row, "Amount", line)
    currency = _text(row, "AmountCurrency")
    if not currency:
        raise CrifError(line, "missing AmountCurrency")
    if currency == reporting_currency:
        return amount
    if reporting_currency == "USD" and _text(row, "AmountUSD"):
        return _number(row, "AmountUSD", line)
    raise CrifError(line, f"Amount is in {currency} and cannot be expressed in the reporting currency {reporting_currency} (MAR21.15)")


def _reject(row: Mapping[str, str], line: int, columns: Iterable[str], why: str) -> None:
    for column in columns:
        if _text(row, column):
            raise CrifError(line, f"{column} must be empty: {why}")


def _sbm_row(row: Mapping[str, str], line: int, config: SbmConfig) -> Sensitivity:
    risk_class, measure = SBM_RISK_TYPES[_text(row, "RiskType")]
    _reject(row, line, ("Notional", "PnL", "MaturityYears", "CreditQuality", "Seniority", "RiskWeight"), "not used by a sensitivity row")
    label2, flag = _text(row, "Label2"), _text(row, "Flag").upper()
    if flag:
        if not (risk_class is RiskClass.FX and measure is RiskMeasure.CURVATURE and flag == FX_NO_REPORTING_MARKER):
            raise CrifError(line, f"Flag {flag!r} is not valid for {_text(row, 'RiskType')}")
        label2 = FX_NO_REPORTING_MARKER
    if measure is RiskMeasure.CURVATURE:
        if _text(row, "Amount") and _number(row, "Amount", line) != 0.0:
            raise CrifError(line, "wrong convention: a curvature row carries CVRUp and CVRDown, Amount must be empty")
        amount, up, down = 0.0, _number(row, "CVRUp", line), _number(row, "CVRDown", line)
    else:
        _reject(row, line, ("CVRUp", "CVRDown"), "only curvature rows carry CVR")
        amount, up, down = _reporting_amount(row, line, config.reporting_currency), 0.0, 0.0
    try:
        s = Sensitivity(
            _text(row, "Desk"), _text(row, "TradeID"), risk_class, measure, _text(row, "Bucket"), _text(row, "Qualifier"),
            _text(row, "Label1"), label2, amount, up, down,
        )  # fmt: skip
        validate_sensitivity(s, config)
    except SensitivityError as exc:
        raise CrifError(line, str(exc)) from None
    return s


def _drc_row(row: Mapping[str, str], line: int, config: SbmConfig) -> DrcPosition | SecDrcPosition:
    risk_type = _text(row, "RiskType")
    maturity = _number(row, "MaturityYears", line, 1.0)
    quality = _text(row, "CreditQuality").upper()
    try:
        if risk_type == "DRC_NONSEC":
            _reject(row, line, ("Amount", "CVRUp", "CVRDown"), "DRC_NONSEC uses Notional and PnL (MAR22.11)")
            override = _number(row, "RiskWeight", line) if _text(row, "RiskWeight") else None
            return DrcPosition(
                _text(row, "Desk"), _text(row, "TradeID"), _text(row, "Qualifier"), _text(row, "Bucket"), quality,
                _text(row, "Seniority").upper(), _number(row, "Notional", line), _number(row, "PnL", line, 0.0), maturity,
                _text(row, "Flag").upper(), None, override,
            )  # fmt: skip
        _reject(
            row, line, ("Notional", "PnL", "Seniority", "CVRUp", "CVRDown"), "securitisation JTD is the market value in Amount (MAR22.27)"
        )
        if _text(row, "RiskWeight"):
            risk_weight = _number(row, "RiskWeight", line)
        elif risk_type == "DRC_SECCTP" and quality in P.DRC_RW:
            risk_weight = P.DRC_RW[quality]  # MAR22.43: non-tranched CTP products use the non-securitisation weights
        else:
            raise CrifError(line, "missing RiskWeight (MAR22.34, MAR22.42)")
        if risk_type == "DRC_SECNONCTP" and _text(row, "Bucket") not in P.DRC_SEC_NONCTP_BUCKETS:
            raise CrifError(line, f"unknown bucket {_text(row, 'Bucket')!r} for DRC_SECNONCTP (MAR22.31)")
        return SecDrcPosition(
            _text(row, "Desk"), _text(row, "TradeID"), _text(row, "Bucket"), _text(row, "Qualifier"),
            _reporting_amount(row, line, config.reporting_currency), risk_weight, maturity,
        )  # fmt: skip
    except CrifError:
        raise
    except ValueError as exc:
        raise CrifError(line, str(exc)) from None


def _rrao_row(row: Mapping[str, str], line: int) -> RraoPosition:
    _reject(
        row,
        line,
        ("Amount", "CVRUp", "CVRDown", "PnL", "CreditQuality", "Seniority", "RiskWeight"),
        "RRAO uses the gross Notional (MAR23.8)",
    )
    flag = _text(row, "Flag").upper()
    if flag not in ("", "BACK_TO_BACK", "LISTED_OR_CLEARABLE"):
        raise CrifError(line, f"Flag {flag!r} is not valid for an RRAO row")
    try:
        return RraoPosition(
            _text(row, "Desk"), _text(row, "TradeID"), RRAO_RISK_TYPES[_text(row, "RiskType")], _number(row, "Notional", line),
            flag == "BACK_TO_BACK", flag == "LISTED_OR_CLEARABLE",
        )  # fmt: skip
    except ValueError as exc:
        raise CrifError(line, str(exc)) from None


def parse_rows(rows: Iterable[Mapping[str, str]], config: SbmConfig = DEFAULT_CONFIG, first_line: int = 2) -> SaPortfolio:
    """Turn CRIF rows (dicts keyed by column name) into an `SaPortfolio`; `first_line` numbers the first row for errors."""
    sens: list[Sensitivity] = []
    nonsec: list[DrcPosition] = []
    sec: list[SecDrcPosition] = []
    ctp: list[SecDrcPosition] = []
    rrao: list[RraoPosition] = []
    for line, row in enumerate(rows, start=first_line):
        risk_type = _text(row, "RiskType")
        optional = ("Qualifier", "Bucket") if risk_type in RRAO_RISK_TYPES else ()
        for column in REQUIRED_COLUMNS:
            if not _text(row, column) and column not in optional:
                raise CrifError(line, f"missing {column}")
        if risk_type in SBM_RISK_TYPES:
            sens.append(_sbm_row(row, line, config))
        elif risk_type == "DRC_NONSEC":
            nonsec.append(_drc_row(row, line, config))  # type: ignore[arg-type]
        elif risk_type == "DRC_SECNONCTP":
            sec.append(_drc_row(row, line, config))  # type: ignore[arg-type]
        elif risk_type == "DRC_SECCTP":
            ctp.append(_drc_row(row, line, config))  # type: ignore[arg-type]
        elif risk_type in RRAO_RISK_TYPES:
            rrao.append(_rrao_row(row, line))
        else:
            raise CrifError(line, f"unknown RiskType {risk_type!r}")
    return SaPortfolio(tuple(sens), tuple(nonsec), tuple(sec), tuple(ctp), tuple(rrao))


def read_crif(path: str | Path, config: SbmConfig = DEFAULT_CONFIG) -> SaPortfolio:
    """Read a CRIF-style CSV file into an `SaPortfolio`, validating every row."""
    with open(path, newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        header = reader.fieldnames or []
        missing = [c for c in REQUIRED_COLUMNS if c not in header]
        if missing:
            raise CrifError(1, f"missing column(s) {', '.join(missing)}")
        unknown = [c for c in header if c not in COLUMNS]
        if unknown:
            raise CrifError(1, f"unknown column(s) {', '.join(unknown)}")
        return parse_rows(reader, config)


def _fmt(value: float) -> str:
    return repr(float(value))


def to_rows(portfolio: SaPortfolio, reporting_currency: str = "USD") -> list[dict[str, str]]:
    """Rows for `portfolio`, one dict per row with every column of `COLUMNS` (empty string where unused)."""
    rows: list[dict[str, str]] = []

    def base(desk: str, trade_id: str, risk_type: str, qualifier: str = "", bucket: str = "") -> dict[str, str]:
        row = dict.fromkeys(COLUMNS, "")
        row.update(Desk=desk, TradeID=trade_id, RiskType=risk_type, Qualifier=qualifier, Bucket=bucket)
        return row

    def amount(row: dict[str, str], value: float) -> None:
        row.update(Amount=_fmt(value), AmountCurrency=reporting_currency)
        if reporting_currency == "USD":
            row["AmountUSD"] = _fmt(value)

    for s in portfolio.sensitivities:
        row = base(s.desk, s.trade_id, f"{_CLASS_TO_CODE[s.risk_class]}_{_MEASURE_TO_CODE[s.measure]}", s.qualifier, s.bucket)
        row.update(Label1=s.label1, Label2=s.label2)
        if s.measure is RiskMeasure.CURVATURE:
            row.update(CVRUp=_fmt(s.cvr_up), CVRDown=_fmt(s.cvr_down))
        else:
            amount(row, s.amount)
        rows.append(row)
    for p in portfolio.drc_non_securitisation:
        if p.lgd is not None:
            raise ValueError(f"trade {p.trade_id!r}: an LGD override has no CRIF column")
        row = base(p.desk, p.trade_id, "DRC_NONSEC", p.obligor, p.bucket)
        row.update(
            Notional=_fmt(p.notional),
            PnL=_fmt(p.pnl),
            MaturityYears=_fmt(p.maturity_years),
            CreditQuality=p.rating,
            Seniority=p.seniority,
            Flag=p.direction,
        )
        if p.risk_weight is not None:
            row["RiskWeight"] = _fmt(p.risk_weight)
        rows.append(row)
    for risk_type, items in (("DRC_SECNONCTP", portfolio.drc_securitisation_non_ctp), ("DRC_SECCTP", portfolio.drc_securitisation_ctp)):
        for q in items:
            row = base(q.desk, q.trade_id, risk_type, q.key, q.bucket)
            amount(row, q.market_value)
            row.update(MaturityYears=_fmt(q.maturity_years), RiskWeight=_fmt(q.risk_weight))
            rows.append(row)
    kind_to_type = {kind: risk_type for risk_type, kind in RRAO_RISK_TYPES.items()}
    for r in portfolio.rrao:
        row = base(r.desk, r.trade_id, kind_to_type[r.kind])
        row.update(
            Notional=_fmt(r.gross_notional),
            Flag="BACK_TO_BACK" if r.back_to_back else ("LISTED_OR_CLEARABLE" if r.listed_or_clearable else ""),
        )
        rows.append(row)
    return rows


def write_crif(path: str | Path, portfolio: SaPortfolio, reporting_currency: str = "USD") -> None:
    """Write `portfolio` as a CRIF-style CSV that `read_crif` reads back to an equal portfolio."""
    with open(path, "w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=COLUMNS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(to_rows(portfolio, reporting_currency))
