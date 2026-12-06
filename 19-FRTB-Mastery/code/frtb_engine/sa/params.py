"""Every prescribed parameter of the standardised approach, quoted from the Basel Framework.

Source: the consolidated Basel Framework on bis.org, chapters MAR20 (version published 27 March 2020),
MAR21 (version effective 1 January 2023, last updated 23 March 2026), MAR22 and MAR23 (27 March 2020)
and MAR40 (last updated 5 July 2024), fetched on 2026-12-04. Each table carries its paragraph.
Risk weights and correlations are decimals (1.7% is 0.017). Nothing here is computed from memory:
`tests/test_sa_params.py` re-derives every formula-driven table and checks the literals against it.

Two footnote formulas (footnote 13 to MAR21.46 and footnote 24 to MAR21.92) are published as images
that the bis.org page did not serve on the fetch date. The tables they generate are served, and the
formulas below reproduce those tables exactly at the published rounding (see the tests).
"""

from __future__ import annotations

import math

from ..core import RiskClass, Scenario

SQRT2 = math.sqrt(2.0)

# ---------------------------------------------------------------------------
# Correlation scenarios (MAR21.6)
# ---------------------------------------------------------------------------

HIGH_CORRELATION_MULTIPLIER = 1.25  # MAR21.6(2), capped at 100%
LOW_CORRELATION_FLOOR_FACTOR = 0.75  # MAR21.6(3): max(2 rho - 100%, 75% rho)


def scenario_correlation(rho: float, scenario: Scenario) -> float:
    """Adjust a medium-scenario correlation for the high or low scenario (MAR21.6)."""
    if scenario is Scenario.MEDIUM:
        return rho
    if scenario is Scenario.HIGH:
        return min(HIGH_CORRELATION_MULTIPLIER * rho, 1.0)
    if scenario is Scenario.LOW:
        return max(2.0 * rho - 1.0, LOW_CORRELATION_FLOOR_FACTOR * rho)
    raise ValueError(f"unknown scenario {scenario!r}")


# ---------------------------------------------------------------------------
# Tenor grids (MAR21.8 to MAR21.14)
# ---------------------------------------------------------------------------

GIRR_TENORS = (0.25, 0.5, 1.0, 2.0, 3.0, 5.0, 10.0, 15.0, 20.0, 30.0)  # MAR21.8(1)
CSR_TENORS = (0.5, 1.0, 3.0, 5.0, 10.0)  # MAR21.9(1)(b), MAR21.10(2)(b), MAR21.11(2)(b)
COMMODITY_TENORS = (0.0, 0.25, 0.5, 1.0, 2.0, 3.0, 5.0, 10.0, 15.0, 20.0, 30.0)  # MAR21.13(1)(b)
VEGA_OPTION_MATURITIES = (0.5, 1.0, 3.0, 5.0, 10.0)  # MAR21.8(4)(a) and the vega paragraphs of MAR21.9 to MAR21.14
GIRR_VEGA_UNDERLYING_MATURITIES = (0.5, 1.0, 3.0, 5.0, 10.0)  # MAR21.8(4)(b)

# ---------------------------------------------------------------------------
# GIRR delta (MAR21.41 to MAR21.50)
# ---------------------------------------------------------------------------

# MAR21.42 Table 1: risk weight per tenor of a risk-free yield curve.
GIRR_RW = {0.25: 0.017, 0.5: 0.017, 1.0: 0.016, 2.0: 0.013, 3.0: 0.012, 5.0: 0.011, 10.0: 0.011, 15.0: 0.011, 20.0: 0.011, 30.0: 0.011}
GIRR_RW_INFLATION = 0.016  # MAR21.43
GIRR_RW_XCCY_BASIS = 0.016  # MAR21.43
# MAR21.44 footnote 12: currencies whose GIRR risk weights may be divided by sqrt(2), at the bank's discretion,
# together with the bank's domestic reporting currency.
GIRR_SPECIFIED_CURRENCIES = frozenset({"EUR", "USD", "GBP", "AUD", "JPY", "SEK", "CAD"})
GIRR_RHO_DIFFERENT_CURVE = 0.999  # MAR21.45 (same tenor) and MAR21.47 (multiplies Table 2 for different tenors)
GIRR_TENOR_THETA = 0.03  # MAR21.46 footnote 13
GIRR_TENOR_RHO_FLOOR = 0.40  # MAR21.46 footnote 13 (visible as the 40.0% entries of Table 2)
GIRR_RHO_INFLATION_VS_RATE = 0.40  # MAR21.48
GIRR_RHO_XCCY_VS_ANY = 0.0  # MAR21.49
GIRR_GAMMA = 0.50  # MAR21.50

# MAR21.46 Table 2 exactly as published (percent, one decimal), rows and columns in GIRR_TENORS order.
GIRR_TABLE2_PUBLISHED = (
    (100.0, 97.0, 91.4, 81.1, 71.9, 56.6, 40.0, 40.0, 40.0, 40.0),
    (97.0, 100.0, 97.0, 91.4, 86.1, 76.3, 56.6, 41.9, 40.0, 40.0),
    (91.4, 97.0, 100.0, 97.0, 94.2, 88.7, 76.3, 65.7, 56.6, 41.9),
    (81.1, 91.4, 97.0, 100.0, 98.5, 95.6, 88.7, 82.3, 76.3, 65.7),
    (71.9, 86.1, 94.2, 98.5, 100.0, 98.0, 93.2, 88.7, 84.4, 76.3),
    (56.6, 76.3, 88.7, 95.6, 98.0, 100.0, 97.0, 94.2, 91.4, 86.1),
    (40.0, 56.6, 76.3, 88.7, 93.2, 97.0, 100.0, 98.5, 97.0, 94.2),
    (40.0, 41.9, 65.7, 82.3, 88.7, 94.2, 98.5, 100.0, 99.0, 97.0),
    (40.0, 40.0, 56.6, 76.3, 84.4, 91.4, 97.0, 99.0, 100.0, 98.5),
    (40.0, 40.0, 41.9, 65.7, 76.3, 86.1, 94.2, 97.0, 98.5, 100.0),
)


def girr_tenor_correlation(tenor_k: float, tenor_l: float) -> float:
    """MAR21.46 footnote 13: max(exp(-theta |Tk - Tl| / min(Tk, Tl)), 40%), theta = 3%.

    The engine uses the unrounded formula; Table 2 is the same numbers rounded to 0.1%.
    """
    if tenor_k == tenor_l:
        return 1.0
    return max(math.exp(-GIRR_TENOR_THETA * abs(tenor_k - tenor_l) / min(tenor_k, tenor_l)), GIRR_TENOR_RHO_FLOOR)


# ---------------------------------------------------------------------------
# CSR non-securitisation delta (MAR21.51 to MAR21.57)
# ---------------------------------------------------------------------------

# MAR21.51 Table 3: bucket -> (credit quality, sector).
CSR_NS_BUCKETS = {
    1: ("IG", "Sovereigns including central banks, multilateral development banks"),
    2: ("IG", "Local government, government-backed non-financials, education, public administration"),
    3: ("IG", "Financials including government-backed financials"),
    4: ("IG", "Basic materials, energy, industrials, agriculture, manufacturing, mining and quarrying"),
    5: ("IG", "Consumer goods and services, transportation and storage, administrative and support service activities"),
    6: ("IG", "Technology, telecommunications"),
    7: ("IG", "Health care, utilities, professional and technical activities"),
    8: ("IG", "Covered bonds"),
    9: ("HY/NR", "Sovereigns including central banks, multilateral development banks"),
    10: ("HY/NR", "Local government, government-backed non-financials, education, public administration"),
    11: ("HY/NR", "Financials including government-backed financials"),
    12: ("HY/NR", "Basic materials, energy, industrials, agriculture, manufacturing, mining and quarrying"),
    13: ("HY/NR", "Consumer goods and services, transportation and storage, administrative and support service activities"),
    14: ("HY/NR", "Technology, telecommunications"),
    15: ("HY/NR", "Health care, utilities, professional and technical activities"),
    16: ("any", "Other sector"),
    17: ("IG", "IG indices"),
    18: ("HY", "HY indices"),
}
# MAR21.53 Table 4.
CSR_NS_RW = {
    1: 0.005, 2: 0.010, 3: 0.050, 4: 0.030, 5: 0.030, 6: 0.020, 7: 0.015, 8: 0.025, 9: 0.020,
    10: 0.040, 11: 0.120, 12: 0.070, 13: 0.085, 14: 0.055, 15: 0.050, 16: 0.120, 17: 0.015, 18: 0.050,
}  # fmt: skip
CSR_NS_RW_COVERED_AA = 0.015  # MAR21.53 footnote 17: optional for covered bonds rated AA- or higher
CSR_NS_OTHER_BUCKET = 16  # MAR21.56: sum of absolute weighted sensitivities, no correlations
CSR_NS_INDEX_BUCKETS = (17, 18)
CSR_NS_RHO_NAME = 0.35  # MAR21.54(1), buckets 1 to 15
CSR_NS_RHO_NAME_INDEX = 0.80  # MAR21.55(1), buckets 17 and 18
CSR_NS_RHO_TENOR = 0.65  # MAR21.54(2), MAR21.55(2)
CSR_NS_RHO_BASIS = 0.999  # MAR21.54(3), MAR21.55(3)
CSR_NS_GAMMA_RATING = 0.50  # MAR21.57(1): both buckets in 1 to 15 with a different rating category

# MAR21.57 Table 5, upper triangle as published (percent). Sector groups in table order.
CSR_SECTOR_GROUPS = ("1/9", "2/10", "3/11", "4/12", "5/13", "6/14", "7/15", "8", "16", "17", "18")
_CSR_TABLE5_UPPER = {
    "1/9": (75, 10, 20, 25, 20, 15, 10, 0, 45, 45),
    "2/10": (5, 15, 20, 15, 10, 10, 0, 45, 45),
    "3/11": (5, 15, 20, 5, 20, 0, 45, 45),
    "4/12": (20, 25, 5, 5, 0, 45, 45),
    "5/13": (25, 5, 15, 0, 45, 45),
    "6/14": (5, 20, 0, 45, 45),
    "7/15": (5, 0, 45, 45),
    "8": (0, 45, 45),
    "16": (0, 0),
    "17": (75,),
    "18": (),
}


def _build_sector_gamma() -> dict[tuple[str, str], float]:
    out: dict[tuple[str, str], float] = {}
    for i, row in enumerate(CSR_SECTOR_GROUPS):
        out[(row, row)] = 1.0
        for j, pct in enumerate(_CSR_TABLE5_UPPER[row]):
            col = CSR_SECTOR_GROUPS[i + 1 + j]
            out[(row, col)] = out[(col, row)] = pct / 100.0
    return out


CSR_GAMMA_SECTOR = _build_sector_gamma()


def csr_sector_group(bucket: int) -> str:
    """Sector group of a CSR non-securitisation (or CTP) bucket in Table 5: buckets b and b + 8 share a sector for b = 1..7."""
    if 1 <= bucket <= 7:
        return f"{bucket}/{bucket + 8}"
    if 9 <= bucket <= 15:
        return f"{bucket - 8}/{bucket}"
    if bucket in (8, 16, 17, 18):
        return str(bucket)
    raise ValueError(f"unknown CSR bucket {bucket}")


def csr_rating_category(bucket: int) -> str:
    """IG for buckets 1 to 8, HY/NR for 9 to 15 (MAR21.51 Table 3); other buckets carry no rating split in MAR21.57(1)."""
    if 1 <= bucket <= 8:
        return "IG"
    if 9 <= bucket <= 15:
        return "HY/NR"
    return "none"


def csr_ns_gamma(bucket_b: int, bucket_c: int) -> float:
    """MAR21.57: gamma = gamma(rating) x gamma(sector)."""
    if bucket_b == bucket_c:
        return 1.0
    both_1_to_15 = 1 <= bucket_b <= 15 and 1 <= bucket_c <= 15
    rating = CSR_NS_GAMMA_RATING if both_1_to_15 and csr_rating_category(bucket_b) != csr_rating_category(bucket_c) else 1.0
    return rating * CSR_GAMMA_SECTOR[(csr_sector_group(bucket_b), csr_sector_group(bucket_c))]


# ---------------------------------------------------------------------------
# CSR securitisation: correlation trading portfolio (MAR21.58 to MAR21.61)
# ---------------------------------------------------------------------------

# MAR21.59 Table 6. Buckets 1 to 16 only: the index buckets 17 and 18 do not exist for the CTP (MAR21.58(1)).
CSR_CTP_RW = {
    1: 0.040, 2: 0.040, 3: 0.080, 4: 0.050, 5: 0.040, 6: 0.030, 7: 0.020, 8: 0.060,
    9: 0.130, 10: 0.130, 11: 0.160, 12: 0.100, 13: 0.120, 14: 0.120, 15: 0.120, 16: 0.130,
}  # fmt: skip
CSR_CTP_OTHER_BUCKET = 16
CSR_CTP_RHO_BASIS = 0.99  # MAR21.60(1); name 35% and tenor 65% are unchanged (MAR21.60(2))
# Across buckets the CTP reuses csr_ns_gamma (MAR21.61).

# ---------------------------------------------------------------------------
# CSR securitisation: non-CTP (MAR21.62 to MAR21.71)
# ---------------------------------------------------------------------------

CSR_NONCTP_SECTORS = (
    "RMBS - Prime", "RMBS - Mid-prime", "RMBS - Sub-prime", "CMBS",
    "ABS - Student loans", "ABS - Credit cards", "ABS - Auto", "CLO non-CTP",
)  # fmt: skip
# MAR21.62 Table 7: buckets 1 to 8 senior IG, 9 to 16 non-senior IG, 17 to 24 high yield and non-rated, 25 other sector.
CSR_NONCTP_BUCKETS = {
    **{b: ("Senior IG", CSR_NONCTP_SECTORS[b - 1]) for b in range(1, 9)},
    **{b: ("Non-senior IG", CSR_NONCTP_SECTORS[b - 9]) for b in range(9, 17)},
    **{b: ("HY/NR", CSR_NONCTP_SECTORS[b - 17]) for b in range(17, 25)},
    25: ("any", "Other sector"),
}
# MAR21.64 Table 8 (buckets 1 to 8).
CSR_NONCTP_RW_SENIOR_IG = {1: 0.009, 2: 0.015, 3: 0.020, 4: 0.020, 5: 0.008, 6: 0.012, 7: 0.012, 8: 0.014}
CSR_NONCTP_NON_SENIOR_MULTIPLIER = 1.25  # MAR21.65
CSR_NONCTP_HY_MULTIPLIER = 1.75  # MAR21.66
CSR_NONCTP_RW_OTHER = 0.035  # MAR21.67
CSR_NONCTP_RW = {
    **CSR_NONCTP_RW_SENIOR_IG,
    **{b + 8: rw * CSR_NONCTP_NON_SENIOR_MULTIPLIER for b, rw in CSR_NONCTP_RW_SENIOR_IG.items()},
    **{b + 16: rw * CSR_NONCTP_HY_MULTIPLIER for b, rw in CSR_NONCTP_RW_SENIOR_IG.items()},
    25: CSR_NONCTP_RW_OTHER,
}
CSR_NONCTP_OTHER_BUCKET = 25  # MAR21.69 and MAR21.71: no correlations inside, simple sum with buckets 1 to 24
CSR_NONCTP_RHO_TRANCHE = 0.40  # MAR21.68(1)
CSR_NONCTP_RHO_TENOR = 0.80  # MAR21.68(2)
CSR_NONCTP_RHO_BASIS = 0.999  # MAR21.68(3)
CSR_NONCTP_GAMMA = 0.0  # MAR21.70, buckets 1 to 24

# ---------------------------------------------------------------------------
# Equity (MAR21.72 to MAR21.80)
# ---------------------------------------------------------------------------

# MAR21.72 Table 9: bucket -> (market cap, economy, sector).
EQUITY_BUCKETS = {
    1: ("Large", "Emerging", "Consumer goods and services, transportation and storage, administrative and support, healthcare, utilities"),
    2: ("Large", "Emerging", "Telecommunications, industrials"),
    3: ("Large", "Emerging", "Basic materials, energy, agriculture, manufacturing, mining and quarrying"),
    4: ("Large", "Emerging", "Financials including government-backed financials, real estate activities, technology"),
    5: ("Large", "Advanced", "Consumer goods and services, transportation and storage, administrative and support, healthcare, utilities"),
    6: ("Large", "Advanced", "Telecommunications, industrials"),
    7: ("Large", "Advanced", "Basic materials, energy, agriculture, manufacturing, mining and quarrying"),
    8: ("Large", "Advanced", "Financials including government-backed financials, real estate activities, technology"),
    9: ("Small", "Emerging", "All sectors described under bucket numbers 1 to 4"),
    10: ("Small", "Advanced", "All sectors described under bucket numbers 5 to 8"),
    11: ("any", "any", "Other sector"),
    12: ("Large", "Advanced", "Large market cap, advanced economy equity indices (non-sector specific)"),
    13: ("any", "any", "Other equity indices (non-sector specific)"),
}
EQUITY_LARGE_CAP_THRESHOLD_USD = 2e9  # MAR21.74
# MAR21.77 Table 10: spot risk weights; the repo risk weight is one hundredth of the spot weight in every bucket.
EQUITY_RW_SPOT = {1: 0.55, 2: 0.60, 3: 0.45, 4: 0.55, 5: 0.30, 6: 0.35, 7: 0.40, 8: 0.50, 9: 0.70, 10: 0.50, 11: 0.70, 12: 0.15, 13: 0.25}
EQUITY_RW_REPO = {
    1: 0.0055, 2: 0.0060, 3: 0.0045, 4: 0.0055, 5: 0.0030, 6: 0.0035, 7: 0.0040, 8: 0.0050,
    9: 0.0070, 10: 0.0050, 11: 0.0070, 12: 0.0015, 13: 0.0025,
}  # fmt: skip
EQUITY_OTHER_BUCKET = 11  # MAR21.79
EQUITY_INDEX_BUCKETS = (12, 13)
# MAR21.78(2): correlation between two different issuers in the same bucket (both spot, or both repo by MAR21.78(3)).
EQUITY_RHO = {1: 0.15, 2: 0.15, 3: 0.15, 4: 0.15, 5: 0.25, 6: 0.25, 7: 0.25, 8: 0.25, 9: 0.075, 10: 0.125, 12: 0.80, 13: 0.80}
EQUITY_RHO_SPOT_REPO = 0.999  # MAR21.78(1) same issuer; MAR21.78(4) multiplies EQUITY_RHO for different issuers


def equity_gamma(bucket_b: int, bucket_c: int) -> float:
    """MAR21.80: 15% within buckets 1 to 10, 0% with bucket 11, 75% between 12 and 13, 45% otherwise."""
    if bucket_b == bucket_c:
        return 1.0
    if EQUITY_OTHER_BUCKET in (bucket_b, bucket_c):
        return 0.0
    if bucket_b <= 10 and bucket_c <= 10:
        return 0.15
    if {bucket_b, bucket_c} == {12, 13}:
        return 0.75
    return 0.45


# ---------------------------------------------------------------------------
# Commodity (MAR21.81 to MAR21.85)
# ---------------------------------------------------------------------------

# MAR21.82 Table 11: bucket -> (name, risk weight).
COMMODITY_BUCKETS = {
    1: ("Energy - solid combustibles", 0.30),
    2: ("Energy - liquid combustibles", 0.35),
    3: ("Energy - electricity and carbon trading", 0.60),
    4: ("Freight", 0.80),
    5: ("Metals - non-precious", 0.40),
    6: ("Gaseous combustibles", 0.45),
    7: ("Precious metals (including gold)", 0.20),
    8: ("Grains and oilseed", 0.35),
    9: ("Livestock and dairy", 0.25),
    10: ("Softs and other agriculturals", 0.35),
    11: ("Other commodity", 0.50),
}
COMMODITY_RW = {b: rw for b, (_, rw) in COMMODITY_BUCKETS.items()}
# MAR21.83 Table 12: correlation between two distinct commodities in the same bucket.
COMMODITY_RHO_CTY = {1: 0.55, 2: 0.95, 3: 0.40, 4: 0.80, 5: 0.60, 6: 0.65, 7: 0.55, 8: 0.45, 9: 0.15, 10: 0.40, 11: 0.15}
COMMODITY_RHO_TENOR = 0.99  # MAR21.83(2)
COMMODITY_RHO_BASIS = 0.999  # MAR21.83(3): different delivery location
COMMODITY_OTHER_BUCKET = 11


def commodity_gamma(bucket_b: int, bucket_c: int) -> float:
    """MAR21.85: 20% within buckets 1 to 10, 0% if either is bucket 11."""
    if bucket_b == bucket_c:
        return 1.0
    return 0.0 if COMMODITY_OTHER_BUCKET in (bucket_b, bucket_c) else 0.20


# ---------------------------------------------------------------------------
# FX (MAR21.86 to MAR21.89)
# ---------------------------------------------------------------------------

FX_RW = 0.15  # MAR21.87
# MAR21.88 footnote 22: the specified pairs are USD against each of these currencies. Footnote 23 extends the
# sqrt(2) discretion to first-order crosses of the specified pairs (for example EUR/AUD).
FX_SPECIFIED_AGAINST_USD = frozenset(
    {"EUR", "JPY", "GBP", "AUD", "CAD", "CHF", "MXN", "CNY", "NZD", "RUB", "HKD", "SGD", "TRY", "KRW", "SEK", "ZAR", "INR", "NOK", "BRL"}
)
FX_GAMMA = 0.60  # MAR21.89
FX_CURVATURE_SCALAR = 1.5  # MAR21.98: CVR of options not referencing the reporting (or base) currency may be divided by 1.5


def fx_pair_is_specified(currency: str, reporting_currency: str) -> bool:
    """True if the pair is a specified pair (footnote 22) or a first-order cross of two specified pairs (footnote 23)."""
    if currency == reporting_currency:
        return False
    liquid = FX_SPECIFIED_AGAINST_USD | {"USD"}
    return currency in liquid and reporting_currency in liquid


# ---------------------------------------------------------------------------
# Vega (MAR21.90 to MAR21.95)
# ---------------------------------------------------------------------------

VEGA_RW_SIGMA = 0.55  # MAR21.92 footnote 24
VEGA_ALPHA = 0.01  # MAR21.93(1)(a) and (2)(a)
# MAR21.92 Table 13: regulatory liquidity horizon in days and the published risk weight.
VEGA_LIQUIDITY_HORIZON = {
    "GIRR": 60,
    "CSR_NS": 120,
    "CSR_SEC_CTP": 120,
    "CSR_SEC_NONCTP": 120,
    "EQUITY_LARGE_CAP_AND_INDICES": 20,
    "EQUITY_SMALL_CAP_AND_OTHER": 60,
    "COMMODITY": 120,
    "FX": 40,
}
VEGA_RW_PUBLISHED = {
    "GIRR": 1.0,
    "CSR_NS": 1.0,
    "CSR_SEC_CTP": 1.0,
    "CSR_SEC_NONCTP": 1.0,
    "EQUITY_LARGE_CAP_AND_INDICES": 0.7778,
    "EQUITY_SMALL_CAP_AND_OTHER": 1.0,
    "COMMODITY": 1.0,
    "FX": 1.0,
}
# MAR21.92 FAQ1: the 20-day horizon applies to buckets 1 to 8, 12 and 13; the 60-day horizon to 9, 10 and 11.
EQUITY_VEGA_LARGE_CAP_BUCKETS = frozenset({1, 2, 3, 4, 5, 6, 7, 8, 12, 13})


def vega_table_key(risk_class: RiskClass, bucket: str = "") -> str:
    """Row of Table 13 that applies to a vega risk factor."""
    if risk_class is RiskClass.EQUITY:
        return "EQUITY_LARGE_CAP_AND_INDICES" if int(bucket) in EQUITY_VEGA_LARGE_CAP_BUCKETS else "EQUITY_SMALL_CAP_AND_OTHER"
    return risk_class.value


def vega_risk_weight(risk_class: RiskClass, bucket: str = "") -> float:
    """MAR21.92 footnote 24: RW = min(RW_sigma x sqrt(LH) / sqrt(10), 100%), RW_sigma = 55%.

    Only the 20-day row is below the cap: 55% x sqrt(2) = 77.7817...%, published as 77.78%. The engine keeps the unrounded value.
    """
    lh = VEGA_LIQUIDITY_HORIZON[vega_table_key(risk_class, bucket)]
    return min(VEGA_RW_SIGMA * math.sqrt(lh) / math.sqrt(10.0), 1.0)


def vega_maturity_correlation(t_k: float, t_l: float) -> float:
    """MAR21.93: exp(-alpha |Tk - Tl| / min(Tk, Tl)), alpha = 1%; used for option maturity and for underlying maturity."""
    if t_k == t_l:
        return 1.0
    return math.exp(-VEGA_ALPHA * abs(t_k - t_l) / min(t_k, t_l))


# ---------------------------------------------------------------------------
# Default risk capital (MAR22)
# ---------------------------------------------------------------------------

DRC_NONSEC_BUCKETS = ("corporates", "sovereigns", "local governments and municipalities")  # MAR22.22
# MAR22.24 Table 2: default risk weight by credit quality category.
DRC_RW = {"AAA": 0.005, "AA": 0.02, "A": 0.03, "BBB": 0.06, "BB": 0.15, "B": 0.30, "CCC": 0.50, "UNRATED": 0.15, "DEFAULTED": 1.00}
# MAR22.12: loss given default by seniority.
DRC_LGD = {"EQUITY": 1.00, "NON_SENIOR": 1.00, "SENIOR": 0.75, "COVERED": 0.25}
# Seniority order used by the offsetting rule of MAR22.19(1): a short may offset a long of the same or higher seniority.
# A larger rank is more junior.
DRC_SENIORITY_RANK = {"COVERED": 0, "SENIOR": 1, "NON_SENIOR": 2, "EQUITY": 3}
DRC_CAPITAL_HORIZON_YEARS = 1.0  # MAR22.15
DRC_MATURITY_FLOOR_YEARS = 0.25  # MAR22.18
# MAR22.31: securitisation (non-CTP) buckets are "corporates" plus 11 asset classes x 4 regions.
DRC_SEC_ASSET_CLASSES = (
    "asset-backed commercial paper", "auto loans/leases", "residential MBS", "credit cards", "commercial MBS",
    "collateralised loan obligations", "CDO-squared", "small and medium enterprises", "student loans", "other retail", "other wholesale",
)  # fmt: skip
DRC_SEC_REGIONS = ("Asia", "Europe", "North America", "all other")
DRC_SEC_CORPORATES_BUCKET = "corporates"
DRC_SEC_OTHER_BUCKET = "other"  # MAR22.32(2)
DRC_SEC_NONCTP_BUCKETS = (
    DRC_SEC_CORPORATES_BUCKET,
    *(f"{a} / {r}" for a in DRC_SEC_ASSET_CLASSES for r in DRC_SEC_REGIONS),
    DRC_SEC_OTHER_BUCKET,
)
DRC_CTP_NEGATIVE_BUCKET_WEIGHT = 0.5  # MAR22.45

# ---------------------------------------------------------------------------
# Residual risk add-on (MAR23)
# ---------------------------------------------------------------------------

RRAO_RW_EXOTIC = 0.01  # MAR23.8(2)(a): instruments with an exotic underlying
RRAO_RW_OTHER = 0.001  # MAR23.8(2)(b): instruments bearing other residual risks

# ---------------------------------------------------------------------------
# Simplified standardised approach (MAR40)
# ---------------------------------------------------------------------------

# MAR40.2: scaling factors applied to the four risk-class capital requirements.
SSA_SCALING = {"interest_rate": 1.30, "equity": 3.50, "commodity": 1.90, "fx": 1.20}
SSA_EQUITY_SPECIFIC = 0.08  # MAR40.43, on the gross position
SSA_EQUITY_GENERAL = 0.08  # MAR40.43, on the net position per national market
SSA_FX = 0.08  # MAR40.61, on the overall net open position
SSA_COMMODITY_DIRECTIONAL = 0.15  # MAR40.72, simplified approach, on the net position per commodity
SSA_COMMODITY_BASIS = 0.03  # MAR40.73, simplified approach, on the gross position per commodity
# MAR40.26 Table 4 (coupon 3% or more): (upper bound of the time band in years, risk weight, zone).
SSA_MATURITY_BANDS = (
    (1 / 12, 0.0000, 1), (0.25, 0.0020, 1), (0.5, 0.0040, 1), (1.0, 0.0070, 1),
    (2.0, 0.0125, 2), (3.0, 0.0175, 2), (4.0, 0.0225, 2),
    (5.0, 0.0275, 3), (7.0, 0.0325, 3), (10.0, 0.0375, 3), (15.0, 0.0450, 3), (20.0, 0.0525, 3), (math.inf, 0.0600, 3),
)  # fmt: skip
SSA_VERTICAL_DISALLOWANCE = 0.10  # MAR40.27
# MAR40.28 Table 5: horizontal disallowances.
SSA_HORIZONTAL_WITHIN_ZONE = {1: 0.40, 2: 0.30, 3: 0.30}
SSA_HORIZONTAL_ADJACENT_ZONES = 0.40
SSA_HORIZONTAL_ZONES_1_AND_3 = 1.00
# MAR40.6 Table 1: the residual-maturity schedule (6 months or less; over 6 to 24 months; over 24 months) used by the
# A+ to BBB- government band and the qualifying category, and the flat charges of the other bands.
SSA_SPECIFIC_BY_MATURITY = ((0.5, 0.0025), (2.0, 0.0100), (math.inf, 0.0160))
SSA_SPECIFIC_GOVERNMENT = {"AAA_TO_AA-": 0.0, "BB+_TO_B-": 0.08, "BELOW_B-": 0.12, "UNRATED": 0.08}
SSA_SPECIFIC_OTHER = {"BB+_TO_BB-": 0.08, "BELOW_BB-": 0.12, "UNRATED": 0.08}
SSA_EQUITY_INDEX_ADDON = 0.02  # MAR40.47: net position in a diversified index contract
SSA_VEGA_SHIFT = 0.25  # MAR40.80(6): proportional shift in volatility of +/- 25%
