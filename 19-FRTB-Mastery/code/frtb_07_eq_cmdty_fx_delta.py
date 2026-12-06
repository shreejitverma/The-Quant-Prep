"""Note 07: equity, commodity and FX delta in full (MAR21.72 to MAR21.89), driven through the engine.

Every capital number is computed by the engine (`frtb_engine.sa.sbm.sbm_capital`) and again by an oracle
written in this file from the MAR21 text with its own tables and explicit loops, or by a closed form; for FX
the across-bucket sum is checked against the equicorrelation identity (1 - g) sum WS^2 + g (sum WS)^2.

Every name, position and sensitivity is hypothetical. Equity, commodity and FX sensitivities are the value
change for a 100% relative move (MAR21.21, MAR21.23, MAR21.24), roughly the delta-equivalent exposure in USD;
equity repo sensitivities are per unit of rate (MAR21.22). Reporting currency: USD unless stated.

Run: python 19-FRTB-Mastery/code/frtb_07_eq_cmdty_fx_delta.py
"""

from __future__ import annotations

import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))

from frtb_engine.core import RiskClass, RiskMeasure, Scenario, Sensitivity  # noqa: E402
from frtb_engine.sa.sbm import SbmConfig, gamma_matrix, sbm_capital  # noqa: E402

SCENARIOS = (Scenario.MEDIUM, Scenario.HIGH, Scenario.LOW)
EQ, CM, FX = RiskClass.EQUITY, RiskClass.COMMODITY, RiskClass.FX
D = RiskMeasure.DELTA

# ---------------------------------------------------------------------------
# Oracle parameters typed from MAR21.77, MAR21.78, MAR21.80, MAR21.82, MAR21.83, MAR21.85, MAR21.87 to MAR21.89
# ---------------------------------------------------------------------------

TYPED_EQ_SPOT = {1: 0.55, 2: 0.60, 3: 0.45, 4: 0.55, 5: 0.30, 6: 0.35, 7: 0.40, 8: 0.50, 9: 0.70, 10: 0.50, 11: 0.70, 12: 0.15, 13: 0.25}
TYPED_EQ_RHO = {1: 0.15, 2: 0.15, 3: 0.15, 4: 0.15, 5: 0.25, 6: 0.25, 7: 0.25, 8: 0.25, 9: 0.075, 10: 0.125, 12: 0.80, 13: 0.80}
TYPED_CM_RW = {1: 0.30, 2: 0.35, 3: 0.60, 4: 0.80, 5: 0.40, 6: 0.45, 7: 0.20, 8: 0.35, 9: 0.25, 10: 0.35, 11: 0.50}
TYPED_CM_RHO = {1: 0.55, 2: 0.95, 3: 0.40, 4: 0.80, 5: 0.60, 6: 0.65, 7: 0.55, 8: 0.45, 9: 0.15, 10: 0.40, 11: 0.15}
TYPED_FX_LIQUID = (
    "USD",
    "EUR",
    "JPY",
    "GBP",
    "AUD",
    "CAD",
    "CHF",
    "MXN",
    "CNY",
    "NZD",
    "RUB",
    "HKD",
    "SGD",
    "TRY",
    "KRW",
    "SEK",
    "ZAR",
    "INR",
    "NOK",
    "BRL",
)


def typed_adjust(rho: float, scenario: Scenario) -> float:
    if scenario is Scenario.HIGH:
        return min(1.25 * rho, 1.0)
    if scenario is Scenario.LOW:
        return max(2.0 * rho - 1.0, 0.75 * rho)
    return rho


def typed_eq_gamma(b: int, c: int) -> float:
    if b == c:
        return 1.0
    if 11 in (b, c):
        return 0.0
    if b <= 10 and c <= 10:
        return 0.15
    return 0.75 if {b, c} == {12, 13} else 0.45


def typed_cm_gamma(b: int, c: int) -> float:
    return 1.0 if b == c else (0.0 if 11 in (b, c) else 0.20)


# Equity factor: (bucket, issuer, "SPOT" or "REPO"); commodity factor: (bucket, commodity, tenor, location).
def eq_rw(f: tuple) -> float:
    spot = TYPED_EQ_SPOT[f[0]]
    return spot / 100.0 if f[2] == "REPO" else spot


def eq_rho(f1: tuple, f2: tuple) -> float:
    if f1 == f2:
        return 1.0
    if f1[1] == f2[1]:
        return 0.999  # MAR21.78(1): spot against repo of one issuer
    rho = TYPED_EQ_RHO[f1[0]]
    return rho if f1[2] == f2[2] else rho * 0.999  # MAR21.78(2) to (4)


def cm_rho(f1: tuple, f2: tuple) -> float:
    if f1 == f2:
        return 1.0
    cty = 1.0 if f1[1] == f2[1] else TYPED_CM_RHO[f1[0]]
    return cty * (1.0 if f1[2] == f2[2] else 0.99) * (1.0 if f1[3] == f2[3] else 0.999)


def oracle(book: list[tuple[tuple, float]], rw, rho, gamma, other: int | None) -> dict:
    net: dict[tuple, float] = {}
    for f, s in book:
        net[f] = net.get(f, 0.0) + s
    buckets: dict[int, list[tuple[tuple, float]]] = {}
    for f, s in net.items():
        buckets.setdefault(f[0], []).append((f, rw(f) * s))
    out = {}
    for scenario in SCENARIOS:
        kb, sb = {}, {}
        for b, items in buckets.items():
            if b == other:
                kb[b] = sum(abs(w) for _, w in items)
            else:
                total = 0.0
                for fi, wi in items:
                    for fj, wj in items:
                        total += wi * wj * (1.0 if fi == fj else typed_adjust(rho(fi, fj), scenario))
                kb[b] = math.sqrt(max(total, 0.0))
            sb[b] = sum(w for _, w in items)

        def radicand(s: dict[int, float], kb: dict[int, float] = kb, scenario: Scenario = scenario) -> float:
            return sum(k * k for k in kb.values()) + sum(
                typed_adjust(gamma(b, c), scenario) * s[b] * s[c] for b in kb for c in kb if b != c
            )

        arg, used, alternative = radicand(sb), dict(sb), False
        if arg < 0.0:
            used = {b: max(min(sb[b], kb[b]), -kb[b]) for b in kb}
            arg, alternative = radicand(used), True
        out[scenario] = {"capital": math.sqrt(max(arg, 0.0)), "kb": kb, "sb": sb, "used": used, "alternative": alternative}
    return out


def close(a: float, b: float, rel: float = 1e-10, abs_tol: float = 1e-6) -> bool:
    return math.isclose(a, b, rel_tol=rel, abs_tol=abs_tol)


def check(rc: RiskClass, sens: list[Sensitivity], ref: dict, config: SbmConfig) -> dict:
    res = sbm_capital(sens, config)
    for s in SCENARIOS:
        m = res.scenario(s).get(rc, D)
        assert close(m.capital, ref[s]["capital"]), (rc, s, m.capital, ref[s]["capital"])
        assert m.alternative_sb == ref[s]["alternative"]
        for b in m.buckets:
            key = int(b.bucket) if b.bucket.isdigit() else b.bucket
            assert close(b.kb, ref[s]["kb"][key]) and close(b.sb, ref[s]["used"][key])
    medium = res.scenario(Scenario.MEDIUM).get(rc, D)
    return {
        "res": res,
        "scen": {s.value: res.scenario(s).get(rc, D).capital for s in SCENARIOS},
        "kb": {b.bucket: b.kb for b in medium.buckets},
        "sb": {b.bucket: b.sb for b in medium.buckets},
        "capital": res.capital,
        "binding": res.binding.value,
    }


USD = SbmConfig(reporting_currency="USD")

# ---------------------------------------------------------------------------
# Equity
# ---------------------------------------------------------------------------

EQ_BOOK: list[tuple[tuple, float]] = [
    ((8, "MEGATECH", "SPOT"), 20_000_000.0),  # long six-month forward on a large-cap advanced-economy technology stock
    ((8, "MEGATECH", "REPO"), -10_000_000.0),  # the same forward's repo sensitivity: about -spot x T
    ((8, "BANKCO", "SPOT"), -8_000_000.0),
    ((5, "UTILCO", "SPOT"), 6_000_000.0),
    ((12, "US-LARGE-INDEX", "SPOT"), -15_000_000.0),  # index future hedge, no look-through
    ((9, "EM-SMALLCO", "SPOT"), 1_000_000.0),
    ((11, "UNCLASSIFIED-X", "SPOT"), 2_000_000.0),
    ((11, "UNCLASSIFIED-Y", "SPOT"), -1_500_000.0),
]


def eq_sens(book: list[tuple[tuple, float]]) -> list[Sensitivity]:
    return [Sensitivity("EQD", f"E{i + 1}", EQ, D, str(b), name, "", kind, s) for i, ((b, name, kind), s) in enumerate(book)]


def equity() -> dict:
    out = check(EQ, eq_sens(EQ_BOOK), oracle(EQ_BOOK, eq_rw, eq_rho, typed_eq_gamma, 11), USD)
    medium = out["res"].scenario(Scenario.MEDIUM).get(EQ, D)
    ws = {(f.qualifier, f.label2): f.weighted for f in medium.bucket("8").factors}
    out["ws8"] = ws
    w_spot, w_repo, w_bank = ws[("MEGATECH", "SPOT")], ws[("MEGATECH", "REPO")], ws[("BANKCO", "SPOT")]
    assert close(w_spot, 0.50 * 20_000_000.0) and close(w_repo, 0.0050 * -10_000_000.0) and close(w_bank, 0.50 * -8_000_000.0)
    # Bucket 8 by hand: three factors with the MAR21.78 correlations written out.
    k8 = math.sqrt(
        w_spot**2 + w_repo**2 + w_bank**2 + 2 * 0.999 * w_spot * w_repo + 2 * 0.25 * w_spot * w_bank + 2 * 0.25 * 0.999 * w_repo * w_bank
    )
    assert close(k8, out["kb"]["8"])
    assert close(out["kb"]["11"], 0.70 * (2_000_000.0 + 1_500_000.0))
    # Without the index hedge.
    no_hedge = [x for x in EQ_BOOK if x[0][0] != 12]
    out["no_hedge"] = check(EQ, eq_sens(no_hedge), oracle(no_hedge, eq_rw, eq_rho, typed_eq_gamma, 11), USD)["capital"]
    return out


def equity_gamma_psd() -> dict:
    buckets = list(range(1, 14))
    out = {}
    for s in SCENARIOS:
        typed = np.array([[1.0 if b == c else typed_adjust(typed_eq_gamma(b, c), s) for c in buckets] for b in buckets])
        engine = gamma_matrix(EQ, D, [str(b) for b in buckets], s) + np.eye(13)
        assert np.allclose(typed, engine, atol=1e-15)
        out[s.value] = float(np.linalg.eigvalsh(typed).min())
    # A witness: weighted sensitivity +1m in each of buckets 1 to 10 and -3m in each index bucket, one name per bucket.
    x = np.array([1.0] * 10 + [0.0, -3.0, -3.0])
    high = np.array([[1.0 if b == c else typed_adjust(typed_eq_gamma(b, c), Scenario.HIGH) for c in buckets] for b in buckets])
    out["witness"] = float(x @ high @ x)
    book = [((b, f"NAME-{b}", "SPOT"), 1e6 * x[b - 1] / TYPED_EQ_SPOT[b]) for b in buckets if x[b - 1]]
    got = check(EQ, eq_sens(book), oracle(book, eq_rw, eq_rho, typed_eq_gamma, 11), USD)
    flags = {sc.value: got["res"].scenario(sc).get(EQ, D).alternative_sb for sc in SCENARIOS}
    assert out["witness"] < 0.0 and flags == {"medium": False, "high": True, "low": False}
    assert got["res"].scenario(Scenario.HIGH).get(EQ, D).floored  # single-name buckets: clipping S_b to K_b changes nothing
    out["witness_medium_m"] = got["scen"]["medium"] / 1e6
    out["witness_high_m"] = got["scen"]["high"] / 1e6
    out["witness_low_m"] = got["scen"]["low"] / 1e6
    out["witness_binding"] = got["binding"]
    return out


# ---------------------------------------------------------------------------
# Commodity
# ---------------------------------------------------------------------------

CM_BOOK: list[tuple[tuple, float]] = [
    ((2, "WTI", 1.0, "CUSHING"), 5_000_000.0),
    ((2, "WTI", 2.0, "CUSHING"), -2_000_000.0),
    ((2, "BRENT", 1.0, "NORTH-SEA"), -4_500_000.0),
    ((7, "GOLD", 0.0, "LONDON"), 3_000_000.0),  # spot goes to the 0-year tenor (FAQ2 to MAR21.13)
    ((7, "SILVER", 0.0, "LONDON"), -1_000_000.0),
    ((3, "POWER-DE-PEAK", 0.25, "DE"), 2_000_000.0),
    ((3, "POWER-DE-OFFPEAK", 0.25, "DE"), -2_000_000.0),
    ((6, "NATGAS", 0.5, "HENRY-HUB"), 1_500_000.0),
]


def cm_sens(book: list[tuple[tuple, float]]) -> list[Sensitivity]:
    return [Sensitivity("CMDTY", f"C{i + 1}", CM, D, str(b), name, f"{t:g}", loc, s) for i, ((b, name, t, loc), s) in enumerate(book)]


def commodity() -> dict:
    out = check(CM, cm_sens(CM_BOOK), oracle(CM_BOOK, lambda f: TYPED_CM_RW[f[0]], cm_rho, typed_cm_gamma, None), USD)
    # Bucket 3: peak and off-peak power are distinct commodities (MAR21.84(1)), so rho = 40%.
    w = 0.60 * 2_000_000.0
    assert close(out["kb"]["3"], w * math.sqrt(2.0 * (1.0 - 0.40)))
    # Footnote 21: Brent one-year Le Havre against WTI five-year Oklahoma.
    out["fn21"] = 0.95 * 0.99 * 0.999
    fn21 = [((2, "BRENT", 1.0, "LE-HAVRE"), 1_000_000.0), ((2, "WTI", 5.0, "OKLAHOMA"), 1_000_000.0)]
    got = check(CM, cm_sens(fn21), oracle(fn21, lambda f: TYPED_CM_RW[f[0]], cm_rho, typed_cm_gamma, None), USD)
    assert close(got["scen"]["medium"], 0.35 * 1_000_000.0 * math.sqrt(2.0 * (1.0 + out["fn21"])))
    # A pure location spread: WTI Cushing against WTI Houston, same tenor.
    loc = [((2, "WTI", 1.0, "CUSHING"), 5_000_000.0), ((2, "WTI", 1.0, "HOUSTON"), -5_000_000.0)]
    got = check(CM, cm_sens(loc), oracle(loc, lambda f: TYPED_CM_RW[f[0]], cm_rho, typed_cm_gamma, None), USD)
    ws = 0.35 * 5_000_000.0
    assert close(got["scen"]["medium"], ws * math.sqrt(2.0 * 0.001))
    out["location_spread"] = got["scen"]
    # A calendar spread: WTI one-year against WTI two-year, same location.
    cal = [((2, "WTI", 1.0, "CUSHING"), 5_000_000.0), ((2, "WTI", 2.0, "CUSHING"), -5_000_000.0)]
    got = check(CM, cm_sens(cal), oracle(cal, lambda f: TYPED_CM_RW[f[0]], cm_rho, typed_cm_gamma, None), USD)
    assert close(got["scen"]["medium"], ws * math.sqrt(2.0 * 0.01))
    out["calendar_spread"] = got["scen"]
    # WTI against Brent, same tenor: the 95% commodity correlation and the 99.9% location factor.
    wb = [((2, "WTI", 1.0, "CUSHING"), 5_000_000.0), ((2, "BRENT", 1.0, "NORTH-SEA"), -5_000_000.0)]
    got = check(CM, cm_sens(wb), oracle(wb, lambda f: TYPED_CM_RW[f[0]], cm_rho, typed_cm_gamma, None), USD)
    assert close(got["scen"]["medium"], ws * math.sqrt(2.0 * (1.0 - 0.95 * 0.999)))
    out["wti_brent"] = got["scen"]
    return out


# ---------------------------------------------------------------------------
# FX
# ---------------------------------------------------------------------------

# Net open position in each currency, in USD equivalent at spot; the book is self-financed (positions sum to zero).
FX_POSITIONS = {
    "EUR": 30_000_000.0,
    "JPY": -20_000_000.0,
    "GBP": 10_000_000.0,
    "DKK": 5_000_000.0,
    "BRL": -4_000_000.0,
    "USD": -21_000_000.0,
}


def typed_fx_specified(ccy: str, reporting: str) -> bool:
    return ccy in TYPED_FX_LIQUID and reporting in TYPED_FX_LIQUID


def fx_capital(reporting: str, sqrt2: bool = True) -> dict:
    """FX delta capital of the same economic book for a bank reporting in `reporting` (USD-equivalent units).

    The FX sensitivity to currency c is the reporting-currency value of the net position in c (MAR21.24); the
    position in the reporting currency itself carries no FX risk factor (MAR21.14(1), MAR21.86).
    """
    config = SbmConfig(reporting_currency=reporting, fx_sqrt2=sqrt2)
    items = [(c, s) for c, s in FX_POSITIONS.items() if c != reporting]
    sens = [Sensitivity("FXD", f"F{i}", FX, D, c, c, "", "", s) for i, (c, s) in enumerate(items)]
    res = sbm_capital(sens, config)
    ws = [(0.15 / math.sqrt(2.0) if sqrt2 and typed_fx_specified(c, reporting) else 0.15) * s for c, s in items]
    scen = {}
    for sc in SCENARIOS:
        g = typed_adjust(0.60, sc)
        identity = math.sqrt((1.0 - g) * sum(w * w for w in ws) + g * sum(ws) ** 2)
        got = res.scenario(sc).get(FX, D).capital
        assert close(got, identity), (reporting, sc, got, identity)
        scen[sc.value] = got
    return {"scen": scen, "capital": res.capital, "binding": res.binding.value, "ws": dict(zip([c for c, _ in items], ws, strict=True))}


def fx() -> dict:
    out = {r: fx_capital(r) for r in ("USD", "EUR", "GBP", "CHF", "DKK")}
    out["USD_no_sqrt2"] = fx_capital("USD", sqrt2=False)
    # A single specified pair: K = 15% / sqrt(2) x |s|.
    single = sbm_capital([Sensitivity("FXD", "F", FX, D, "EUR", "EUR", "", "", 10_000_000.0)], USD)
    assert close(single.capital, 0.15 / math.sqrt(2.0) * 10_000_000.0)
    out["single"] = single.capital
    return out


QUOTED: dict[str, object] = {
    "eq_ws8": {"BANKCO SPOT": -4000000, "MEGATECH REPO": -50000, "MEGATECH SPOT": 10000000},
    "eq_kb": {"5": 1800000, "8": 9752097, "9": 700000, "11": 2450000, "12": 2250000},
    "eq_sb": {"5": 1800000, "8": 5950000, "9": 700000, "11": 350000, "12": -2250000},
    "eq_scen": {"medium": 9880671, "high": 9464879, "low": 10279658},
    "eq_capital": 10279658,
    "eq_binding": "low",
    "eq_no_hedge": 10650930,
    "eq_gamma_min_eig": {"medium": 0.015301, "high": -0.230874, "low": 0.261476},
    "eq_witness": {"witness": -5.75, "witness_medium_m": 1.0, "witness_high_m": 0.0, "witness_low_m": 2.7839},
    "eq_witness_binding": "low",
    "cm_kb": {"2": 669116, "3": 1314534, "6": 675000, "7": 517687},
    "cm_sb": {"2": -525000, "3": 0, "6": 675000, "7": 400000},
    "cm_scen": {"medium": 1667810, "high": 1503018, "low": 1817723},
    "cm_capital": 1817723,
    "cm_binding": "low",
    "cm_fn21": 0.9395595,
    "cm_location": {"medium": 78262, "high": 0, "low": 110680},
    "cm_calendar": {"medium": 247487, "high": 0, "low": 350000},
    "cm_wti_brent": {"medium": 558631, "high": 0, "low": 790024},
    "fx": {
        "USD": {"medium": 3192155, "high": 2934994, "low": 3430089},
        "EUR": {"medium": 3129963, "high": 3068167, "low": 3190563},
        "GBP": {"medium": 2925040, "high": 2369100, "low": 3391030},
        "CHF": {"medium": 2934357, "high": 2323710, "low": 3438208},
        "DKK": {"medium": 4129225, "high": 3296589, "low": 4820114},
        "USD_no_sqrt2": {"medium": 4350000, "high": 3943032, "low": 4722023},
    },
    "fx_capital": {"USD": 3430089, "EUR": 3190563, "GBP": 3391030, "CHF": 3438208, "DKK": 4820114, "USD_no_sqrt2": 4722023},
    "fx_binding": {"USD": "low", "EUR": "low", "GBP": "low", "CHF": "low", "DKK": "low", "USD_no_sqrt2": "low"},
    "fx_ws_usd": {"EUR": 3181981, "JPY": -2121320, "GBP": 1060660, "DKK": 750000, "BRL": -424264},
    "fx_single": 1060660,
    "eq_hedge_saving": 371272,
    "eq_gamma_index_low_pct": 33.75,
    "eq_gamma_high_pct": [18.75, 56.25, 93.75],
    "fx_rw_reduced_pct": 10.607,
}


def report() -> dict[str, object]:
    e = equity()
    psd = equity_gamma_psd()
    c = commodity()
    f = fx()
    r0 = lambda x: round(float(x))  # noqa: E731
    return {
        "eq_ws8": {f"{k[0]} {k[1]}": r0(v) for k, v in e["ws8"].items()},
        "eq_kb": {k: r0(v) for k, v in e["kb"].items()},
        "eq_sb": {k: r0(v) for k, v in e["sb"].items()},
        "eq_scen": {k: r0(v) for k, v in e["scen"].items()},
        "eq_capital": r0(e["capital"]),
        "eq_binding": e["binding"],
        "eq_no_hedge": r0(e["no_hedge"]),
        "eq_gamma_min_eig": {k: round(psd[k], 6) for k in ("medium", "high", "low")},
        "eq_witness": {k: round(psd[k], 4) for k in ("witness", "witness_medium_m", "witness_high_m", "witness_low_m")},
        "eq_witness_binding": psd["witness_binding"],
        "cm_kb": {k: r0(v) for k, v in c["kb"].items()},
        "cm_sb": {k: r0(v) for k, v in c["sb"].items()},
        "cm_scen": {k: r0(v) for k, v in c["scen"].items()},
        "cm_capital": r0(c["capital"]),
        "cm_binding": c["binding"],
        "cm_fn21": round(c["fn21"], 7),
        "cm_location": {k: r0(v) for k, v in c["location_spread"].items()},
        "cm_calendar": {k: r0(v) for k, v in c["calendar_spread"].items()},
        "cm_wti_brent": {k: r0(v) for k, v in c["wti_brent"].items()},
        "fx": {r: {k: r0(v) for k, v in f[r]["scen"].items()} for r in ("USD", "EUR", "GBP", "CHF", "DKK", "USD_no_sqrt2")},
        "fx_capital": {r: r0(f[r]["capital"]) for r in ("USD", "EUR", "GBP", "CHF", "DKK", "USD_no_sqrt2")},
        "fx_binding": {r: f[r]["binding"] for r in ("USD", "EUR", "GBP", "CHF", "DKK", "USD_no_sqrt2")},
        "fx_ws_usd": {k: r0(v) for k, v in f["USD"]["ws"].items()},
        "fx_single": r0(f["single"]),
        "eq_hedge_saving": r0(e["no_hedge"] - e["capital"]),
        "eq_gamma_index_low_pct": round(typed_adjust(0.45, Scenario.LOW) * 100, 2),
        "eq_gamma_high_pct": [round(typed_adjust(g, Scenario.HIGH) * 100, 2) for g in (0.15, 0.45, 0.75)],
        "fx_rw_reduced_pct": round(15.0 / math.sqrt(2.0), 3),
    }


def main() -> None:
    got = report()
    for key, value in got.items():
        print(f"{key}: {value}")
    if QUOTED:
        for key, value in QUOTED.items():
            assert got[key] == value, (key, got[key], value)
        assert set(QUOTED) == set(got)
        print("\nAll note 07 numbers verified.")


if __name__ == "__main__":
    main()
