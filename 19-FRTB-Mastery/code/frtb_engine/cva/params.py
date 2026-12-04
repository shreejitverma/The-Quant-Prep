"""Every prescribed parameter of the CVA framework used by this package, quoted from MAR50.

Source: the consolidated Basel Framework on bis.org, chapter MAR50 (version effective 1 January 2023, last updated
8 July 2020, the July 2020 targeted revisions), fetched on 2026-12-04. Each table carries its paragraph.
Risk weights and correlations are decimals (1.11% is 0.0111).
"""

from __future__ import annotations

# ---------------------------------------------------------------------------
# BA-CVA (MAR50.13 to MAR50.26)
# ---------------------------------------------------------------------------

BA_DISCOUNT_SCALAR = 0.65  # MAR50.14 and MAR50.20: DS_BA-CVA
BA_RHO = 0.50  # MAR50.14: correlation of each counterparty spread with the single systematic factor
BA_ALPHA = 1.4  # MAR50.15 footnote 4: converts EAD back to EEPE
BA_DF_RATE = 0.05  # MAR50.15 footnote 3: DF = (1 - exp(-0.05 M)) / (0.05 M) for non-IMM banks
BA_BETA = 0.25  # MAR50.20: floor on hedging recognition in the full version
BA_INDEX_SCALAR = 0.7  # MAR50.24(2): index risk weight = 0.7 x the (name-weighted average) Table 1 weight
MATERIALITY_THRESHOLD_EUR = 100e9  # MAR50.9: aggregate notional of non-centrally cleared derivatives

SECTORS = (
    "SOVEREIGN",  # sovereigns including central banks and multilateral development banks
    "LOCAL_GOV",  # local government, government-backed non-financials, education and public administration
    "FINANCIALS",  # financials including government-backed financials
    "BASIC_MATERIALS",  # basic materials, energy, industrials, agriculture, manufacturing, mining and quarrying
    "CONSUMER",  # consumer goods and services, transportation and storage, administrative and support services
    "TECHNOLOGY",  # technology, telecommunications
    "HEALTH",  # health care, utilities, professional and technical activities
    "OTHER",  # other sector
)

# MAR50.16 Table 1: supervisory risk weights RW_c by sector and credit quality (IG, HY and NR).
BA_RW = {
    "SOVEREIGN": {"IG": 0.005, "HY_NR": 0.020},
    "LOCAL_GOV": {"IG": 0.010, "HY_NR": 0.040},
    "FINANCIALS": {"IG": 0.050, "HY_NR": 0.120},
    "BASIC_MATERIALS": {"IG": 0.030, "HY_NR": 0.070},
    "CONSUMER": {"IG": 0.030, "HY_NR": 0.085},
    "TECHNOLOGY": {"IG": 0.020, "HY_NR": 0.055},
    "HEALTH": {"IG": 0.015, "HY_NR": 0.050},
    "OTHER": {"IG": 0.050, "HY_NR": 0.120},
}

# MAR50.26 Table 2: correlation r_hc between the counterparty spread and a single-name hedge.
BA_HEDGE_CORRELATION = {"DIRECT": 1.00, "LEGAL": 0.80, "SECTOR_REGION": 0.50}

# ---------------------------------------------------------------------------
# SA-CVA (MAR50.27 to MAR50.77)
# ---------------------------------------------------------------------------

SA_HEDGING_DISALLOWANCE = 0.01  # MAR50.53: R
SA_MULTIPLIER = 1.0  # MAR50.41: m_CVA, which a supervisor may raise

# Interest rate (MAR50.54 to MAR50.58)
IR_GAMMA = 0.50  # MAR50.55
IR_SPECIFIED_CURRENCIES = frozenset({"USD", "EUR", "GBP", "AUD", "CAD", "SEK", "JPY"})  # MAR50.56, plus the reporting currency
IR_TENORS = ("1", "2", "5", "10", "30")  # MAR50.56(1), years
IR_RW_SPECIFIED = {"1": 0.0111, "2": 0.0093, "5": 0.0074, "10": 0.0074, "30": 0.0074, "INFLATION": 0.0111}  # MAR50.56 Table 3
# MAR50.56 Table 4: correlations for specified currencies (upper triangle as published).
IR_RHO_SPECIFIED = {
    ("1", "2"): 0.91, ("1", "5"): 0.72, ("1", "10"): 0.55, ("1", "30"): 0.31,
    ("2", "5"): 0.87, ("2", "10"): 0.72, ("2", "30"): 0.45,
    ("5", "10"): 0.91, ("5", "30"): 0.68,
    ("10", "30"): 0.83,
}  # fmt: skip
IR_RHO_INFLATION = 0.40  # MAR50.56 Table 4: inflation against every tenor
IR_RW_OTHER = 0.0158  # MAR50.57(3): parallel curve shift and inflation, other currencies
IR_RHO_OTHER = 0.40  # MAR50.57(4)
IR_RW_VEGA = 1.00  # MAR50.58(3)
IR_RHO_VEGA = 0.40  # MAR50.58(4)

# FX (MAR50.59 to MAR50.62)
FX_GAMMA = 0.60  # MAR50.60
FX_RW_DELTA = 0.11  # MAR50.61(3)
FX_RW_VEGA = 1.00  # MAR50.62(3)

# Counterparty credit spread (MAR50.63 to MAR50.65), delta only.
CCS_TENORS = ("0.5", "1", "3", "5", "10")  # MAR50.65(1)
CCS_BUCKETS = ("1", "2", "3", "4", "5", "6", "7", "8")  # MAR50.63 Table 5; bucket 1 has sub-sectors 1a and 1b
# MAR50.65 Table 7: risk weight by bucket (1a, 1b, 2 to 8) and credit quality; the same for every tenor.
CCS_RW = {
    "1a": {"IG": 0.005, "HY_NR": 0.020},
    "1b": {"IG": 0.010, "HY_NR": 0.040},
    "2": {"IG": 0.050, "HY_NR": 0.120},
    "3": {"IG": 0.030, "HY_NR": 0.070},
    "4": {"IG": 0.030, "HY_NR": 0.085},
    "5": {"IG": 0.020, "HY_NR": 0.055},
    "6": {"IG": 0.015, "HY_NR": 0.050},
    "7": {"IG": 0.050, "HY_NR": 0.120},
    "8": {"IG": 0.015, "HY_NR": 0.050},
}
# MAR50.64 Table 6: cross-bucket correlations (upper triangle as published).
CCS_GAMMA = {
    ("1", "2"): 0.10, ("1", "3"): 0.20, ("1", "4"): 0.25, ("1", "5"): 0.20, ("1", "6"): 0.15, ("1", "7"): 0.0, ("1", "8"): 0.45,
    ("2", "3"): 0.05, ("2", "4"): 0.15, ("2", "5"): 0.20, ("2", "6"): 0.05, ("2", "7"): 0.0, ("2", "8"): 0.45,
    ("3", "4"): 0.20, ("3", "5"): 0.25, ("3", "6"): 0.05, ("3", "7"): 0.0, ("3", "8"): 0.45,
    ("4", "5"): 0.25, ("4", "6"): 0.05, ("4", "7"): 0.0, ("4", "8"): 0.45,
    ("5", "6"): 0.05, ("5", "7"): 0.0, ("5", "8"): 0.45,
    ("6", "7"): 0.0, ("6", "8"): 0.45,
    ("7", "8"): 0.0,
}  # fmt: skip
# MAR50.65(4) and (5): rho_kl = rho_tenor x rho_name x rho_quality.
CCS_RHO_TENOR_DIFFERENT = 0.90
CCS_RHO_NAME_RELATED = 0.90  # buckets 1 to 7: distinct but legally related names
CCS_RHO_NAME_UNRELATED = 0.50  # buckets 1 to 7
CCS_RHO_INDEX_DISTINCT_SERIES = 0.90  # bucket 8: same index, distinct series
CCS_RHO_INDEX_OTHER = 0.80  # bucket 8: different indices
CCS_RHO_QUALITY_DIFFERENT = 0.80

# Reference credit spread (MAR50.66 to MAR50.69): one risk factor per bucket for delta and for vega.
RCS_RW_DELTA = {
    1: 0.005, 2: 0.010, 3: 0.050, 4: 0.030, 5: 0.030, 6: 0.020, 7: 0.015,
    8: 0.020, 9: 0.040, 10: 0.120, 11: 0.070, 12: 0.085, 13: 0.055, 14: 0.050,
    15: 0.120, 16: 0.015, 17: 0.050,
}  # fmt: skip  # MAR50.68 Table 10
RCS_RW_VEGA = 1.00  # MAR50.69(3)
# MAR50.67 Table 9 by sector group: groups 1 to 7 hold buckets b and b + 7; 15, 16 and 17 stand alone.
_RCS_TABLE9 = {
    (1, 2): 0.75, (1, 3): 0.10, (1, 4): 0.20, (1, 5): 0.25, (1, 6): 0.20, (1, 7): 0.15,
    (2, 3): 0.05, (2, 4): 0.15, (2, 5): 0.20, (2, 6): 0.15, (2, 7): 0.10,
    (3, 4): 0.05, (3, 5): 0.15, (3, 6): 0.20, (3, 7): 0.05,
    (4, 5): 0.20, (4, 6): 0.25, (4, 7): 0.05,
    (5, 6): 0.25, (5, 7): 0.05,
    (6, 7): 0.05,
}  # fmt: skip
RCS_GAMMA_GROUP_VS_15 = 0.0
RCS_GAMMA_GROUP_VS_INDEX = 0.45  # groups 1 to 7 against buckets 16 and 17
RCS_GAMMA_15_VS_INDEX = 0.0
RCS_GAMMA_16_17 = 0.75
RCS_GAMMA_QUALITY_DIVISOR = 2.0  # MAR50.67(2): buckets 1 to 14 of different credit quality


def rcs_gamma(b: int, c: int) -> float:
    """MAR50.67: cross-bucket correlation for reference credit spread risk (delta and vega)."""
    if b == c:
        return 1.0
    b, c = min(b, c), max(b, c)
    if c <= 14:
        gb, gc = (b - 1) % 7 + 1, (c - 1) % 7 + 1
        base = 1.0 if gb == gc else _RCS_TABLE9[(min(gb, gc), max(gb, gc))]
        return base / RCS_GAMMA_QUALITY_DIVISOR if (b <= 7) != (c <= 7) else base
    if b <= 14 and c == 15:
        return RCS_GAMMA_GROUP_VS_15
    if b <= 14:
        return RCS_GAMMA_GROUP_VS_INDEX
    if b == 15:
        return RCS_GAMMA_15_VS_INDEX
    return RCS_GAMMA_16_17


# Equity (MAR50.70 to MAR50.73)
EQ_RW_DELTA = {
    1: 0.55,
    2: 0.60,
    3: 0.45,
    4: 0.55,
    5: 0.30,
    6: 0.35,
    7: 0.40,
    8: 0.50,
    9: 0.70,
    10: 0.50,
    11: 0.70,
    12: 0.15,
    13: 0.25,
}  # Table 12
EQ_RW_VEGA_LARGE = 0.78  # MAR50.73(3): large market capitalisation buckets
EQ_RW_VEGA_OTHER = 1.00
# Reading: "large market capitalisation buckets" are 1 to 8 (large single names) and 12 (large-cap advanced-economy indices).
EQ_LARGE_CAP_BUCKETS = frozenset({1, 2, 3, 4, 5, 6, 7, 8, 12})


def eq_gamma(b: int, c: int) -> float:
    """MAR50.71: 15% within 1 to 10, 75% between 12 and 13, 45% between 12 or 13 and 1 to 10, 0% with bucket 11."""
    if b == c:
        return 1.0
    if 11 in (b, c):
        return 0.0
    if {b, c} == {12, 13}:
        return 0.75
    if b in (12, 13) or c in (12, 13):
        return 0.45
    return 0.15


# Commodity (MAR50.74 to MAR50.77)
CMDTY_RW_DELTA = {1: 0.30, 2: 0.35, 3: 0.60, 4: 0.80, 5: 0.40, 6: 0.45, 7: 0.20, 8: 0.35, 9: 0.25, 10: 0.35, 11: 0.50}  # Table 14
CMDTY_RW_VEGA = 1.00  # MAR50.77(3)


def cmdty_gamma(b: int, c: int) -> float:
    """MAR50.75: 20% within buckets 1 to 10, 0% with bucket 11."""
    if b == c:
        return 1.0
    return 0.0 if 11 in (b, c) else 0.20
