"""Note 05: GIRR delta in full (MAR21.8 and MAR21.41 to MAR21.50), driven through the engine and re-derived independently.

Every capital number is computed twice:
1. by the engine (`frtb_engine.sa.sbm.sbm_capital`), and
2. by an oracle written in this file from the MAR21 text with plain loops and its own parameter literals
   (nothing imported from `frtb_engine.sa.params`), or by a closed form for two-factor cases.

The rates book, its curves and every sensitivity are hypothetical. Sensitivities are given as PV01 per basis
point and converted to the regulatory sensitivity s_k = PV01 / 0.0001 (MAR21.19). Reporting currency: USD.
PV01 carries the MAR21.19 sign, the value change for a one basis point rise: receive-fixed is negative.

Run: python 19-FRTB-Mastery/code/frtb_05_girr_delta.py
"""

from __future__ import annotations

import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))

from frtb_engine.core import RiskClass, RiskMeasure, Scenario, Sensitivity  # noqa: E402
from frtb_engine.sa import params as P  # noqa: E402
from frtb_engine.sa.sbm import SbmConfig, sbm_capital  # noqa: E402

BP = 1e-4
SCENARIOS = (Scenario.MEDIUM, Scenario.HIGH, Scenario.LOW)
USD_SQRT2 = SbmConfig(reporting_currency="USD", girr_sqrt2=True, fx_sqrt2=True)
USD_NO_SQRT2 = SbmConfig(reporting_currency="USD", girr_sqrt2=False, fx_sqrt2=True)

# ---------------------------------------------------------------------------
# Oracle: parameters typed from MAR21.42 to MAR21.50 (not imported from the engine)
# ---------------------------------------------------------------------------

TYPED_RW = {0.25: 0.017, 0.5: 0.017, 1.0: 0.016, 2.0: 0.013, 3.0: 0.012, 5.0: 0.011, 10.0: 0.011, 15.0: 0.011, 20.0: 0.011, 30.0: 0.011}
TYPED_RW_FLAT = 0.016  # MAR21.43: inflation and cross-currency basis
TYPED_SPECIFIED = ("EUR", "USD", "GBP", "AUD", "JPY", "SEK", "CAD")  # MAR21.44 footnote 12
# MAR21.46 Table 2 as printed on bis.org (percent), used only for the rounding comparison.
TYPED_TENORS = (0.25, 0.5, 1.0, 2.0, 3.0, 5.0, 10.0, 15.0, 20.0, 30.0)
TYPED_TABLE2 = (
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

# A factor is (currency, kind, tenor, curve) with kind in {"rate", "infl", "xccy"}.
Factor = tuple[str, str, float, str]


def typed_rw(f: Factor, reporting: str, sqrt2: bool) -> float:
    ccy, kind, tenor, _ = f
    rw = TYPED_RW[tenor] if kind == "rate" else TYPED_RW_FLAT
    if sqrt2 and (ccy in TYPED_SPECIFIED or ccy == reporting):
        rw = rw / math.sqrt(2.0)
    return rw


def typed_tenor_rho(t1: float, t2: float, table2: bool) -> float:
    if t1 == t2:
        return 1.0
    if table2:
        return TYPED_TABLE2[TYPED_TENORS.index(t1)][TYPED_TENORS.index(t2)] / 100.0
    return max(math.exp(-0.03 * abs(t1 - t2) / min(t1, t2)), 0.40)  # footnote 13


def typed_rho(f1: Factor, f2: Factor, table2: bool = False) -> float:
    """MAR21.45 to MAR21.49 and FAQ1 to MAR21.47."""
    if f1 == f2:
        return 1.0
    k1, k2 = f1[1], f2[1]
    if "xccy" in (k1, k2):
        return 0.0  # MAR21.49
    if k1 == "infl" and k2 == "infl":
        return 0.999  # FAQ1 to MAR21.47: two inflation curves in one currency
    if "infl" in (k1, k2):
        return 0.40  # MAR21.48
    rho = typed_tenor_rho(f1[2], f2[2], table2)
    return rho if f1[3] == f2[3] else rho * 0.999  # MAR21.45, MAR21.47


def typed_adjust(rho: float, scenario: Scenario) -> float:
    if scenario is Scenario.HIGH:
        return min(1.25 * rho, 1.0)
    if scenario is Scenario.LOW:
        return max(2.0 * rho - 1.0, 0.75 * rho)
    return rho


def oracle(book: list[tuple[Factor, float]], reporting: str = "USD", sqrt2: bool = True, table2: bool = False) -> dict:
    """GIRR delta capital per scenario from the raw MAR21.4 formulas, with explicit loops and no numpy."""
    net: dict[Factor, float] = {}
    for f, pv01 in book:
        net[f] = net.get(f, 0.0) + pv01 / BP
    by_ccy: dict[str, list[tuple[Factor, float]]] = {}
    for f, s in net.items():
        by_ccy.setdefault(f[0], []).append((f, typed_rw(f, reporting, sqrt2) * s))
    out = {}
    for scenario in SCENARIOS:
        kb, sb = {}, {}
        for ccy, items in by_ccy.items():
            total = 0.0
            for fi, wi in items:
                for fj, wj in items:
                    total += wi * wj * (1.0 if fi == fj else typed_adjust(typed_rho(fi, fj, table2), scenario))
            kb[ccy] = math.sqrt(max(total, 0.0))
            sb[ccy] = sum(w for _, w in items)
        gamma = typed_adjust(0.50, scenario)  # MAR21.50

        def radicand(s: dict[str, float], kb: dict[str, float] = kb, gamma: float = gamma) -> float:
            return sum(k * k for k in kb.values()) + sum(gamma * s[b] * s[c] for b in kb for c in kb if b != c)

        arg, alternative, used = radicand(sb), False, sb
        if arg < 0.0:
            used = {b: max(min(sb[b], kb[b]), -kb[b]) for b in kb}  # MAR21.4(5)(b)
            arg, alternative = radicand(used), True
        out[scenario] = {"capital": math.sqrt(max(arg, 0.0)), "kb": kb, "sb": sb, "sb_used": used, "alternative": alternative}
    return out


# ---------------------------------------------------------------------------
# Engine helpers
# ---------------------------------------------------------------------------


def to_sensitivities(book: list[tuple[Factor, float]], trades: list[str] | None = None) -> list[Sensitivity]:
    out = []
    for i, ((ccy, kind, tenor, curve), pv01) in enumerate(book):
        if kind == "rate":
            label1, label2 = f"{tenor:g}", curve
        else:
            label1, label2 = "", ("INFLATION:" if kind == "infl" else "XCCY:") + curve
        trade = trades[i] if trades else f"T{i + 1}"
        out.append(Sensitivity("RATES", trade, RiskClass.GIRR, RiskMeasure.DELTA, ccy, ccy, label1, label2, pv01 / BP))
    return out


def engine(book: list[tuple[Factor, float]], config: SbmConfig = USD_SQRT2):
    return sbm_capital(to_sensitivities(book), config)


def girr_capital(result, scenario: Scenario) -> float:
    return result.scenario(scenario).capital(RiskClass.GIRR, RiskMeasure.DELTA)


def close(a: float, b: float, rel: float = 1e-10, abs_tol: float = 1e-6) -> bool:
    return math.isclose(a, b, rel_tol=rel, abs_tol=abs_tol)


def check_against_oracle(book, config: SbmConfig) -> dict:
    res = engine(book, config)
    ref = oracle(book, config.reporting_currency, config.girr_sqrt2)
    for scenario in SCENARIOS:
        m = res.scenario(scenario).get(RiskClass.GIRR, RiskMeasure.DELTA)
        assert close(m.capital, ref[scenario]["capital"]), (scenario, m.capital, ref[scenario]["capital"])
        assert m.alternative_sb == ref[scenario]["alternative"]
        for b in m.buckets:
            assert close(b.kb, ref[scenario]["kb"][b.bucket]) and close(b.sb, ref[scenario]["sb_used"][b.bucket])
    return {"result": res, "oracle": ref}


# ---------------------------------------------------------------------------
# The hypothetical multi-currency rates book (PV01 per basis point, USD equivalent)
# ---------------------------------------------------------------------------

BOOK: list[tuple[Factor, float]] = [
    (("USD", "rate", 2.0, "OIS"), 25_000.0),  # pay-fixed 2y SOFR OIS
    (("USD", "rate", 5.0, "OIS"), -5_000.0),  # receive-fixed 5y SOFR OIS
    (("USD", "rate", 5.0, "OIS"), -55_000.0),  # 5y basis swap, OIS leg
    (("USD", "rate", 5.0, "TERM3M"), 55_000.0),  # 5y basis swap, term-rate leg
    (("USD", "rate", 10.0, "OIS"), 40_000.0),
    (("USD", "rate", 30.0, "OIS"), -10_000.0),
    (("EUR", "rate", 1.0, "ESTR"), 15_000.0),
    (("EUR", "rate", 10.0, "ESTR"), -35_000.0),
    (("EUR", "rate", 10.0, "EURIBOR6M"), 30_000.0),
    (("EUR", "infl", 0.0, "HICP"), -8_000.0),
    (("EUR", "xccy", 0.0, "USD"), 5_000.0),
    (("GBP", "rate", 5.0, "SONIA"), -20_000.0),
    (("GBP", "rate", 20.0, "SONIA"), 12_000.0),
    (("JPY", "rate", 10.0, "TONA"), 18_000.0),
    (("BRL", "rate", 1.0, "PRE"), -6_000.0),
    (("BRL", "rate", 3.0, "PRE"), 4_000.0),
]


def main_book() -> dict:
    with_sqrt2 = check_against_oracle(BOOK, USD_SQRT2)
    without = check_against_oracle(BOOK, USD_NO_SQRT2)
    brl_bank = check_against_oracle(BOOK, SbmConfig(reporting_currency="BRL"))
    res = with_sqrt2["result"]
    medium = res.scenario(Scenario.MEDIUM).get(RiskClass.GIRR, RiskMeasure.DELTA)
    out = {
        "kb": {b.bucket: b.kb for b in medium.buckets},
        "sb": {b.bucket: b.sb for b in medium.buckets},
        "scen": {s.value: girr_capital(res, s) for s in SCENARIOS},
        "capital": res.capital,
        "binding": res.binding.value,
        "no_sqrt2": without["result"].capital,
        "no_sqrt2_binding": without["result"].binding.value,
        "brl_bank": brl_bank["result"].capital,
        "brl_bank_sb": brl_bank["result"].scenario(Scenario.HIGH).get(RiskClass.GIRR, RiskMeasure.DELTA).bucket("BRL").sb,
        "brl_bank_binding": brl_bank["result"].binding.value,
    }
    assert close(out["brl_bank_sb"], out["sb"]["BRL"] / math.sqrt(2.0))
    # Weighted sensitivity of the USD 5y OIS factor after netting the two trades (-60,000 per bp).
    usd = medium.bucket("USD")
    ws = {(f.label1, f.label2): f.weighted for f in usd.factors}
    out["ws_usd_5y_ois"] = ws[("5", "OIS")]
    assert close(out["ws_usd_5y_ois"], 0.011 / math.sqrt(2.0) * (-60_000.0 / BP))
    # The no-sqrt2 total is not the sqrt2 total times sqrt(2): BRL keeps its full weight in both runs.
    assert not close(out["no_sqrt2"], out["capital"] * math.sqrt(2.0), rel=1e-6)
    # Specified currencies only: their buckets scale by exactly sqrt(2).
    no = without["result"].scenario(Scenario.MEDIUM).get(RiskClass.GIRR, RiskMeasure.DELTA)
    for ccy in ("USD", "EUR", "GBP", "JPY"):
        assert close(no.bucket(ccy).kb, medium.bucket(ccy).kb * math.sqrt(2.0))
    assert close(no.bucket("BRL").kb, medium.bucket("BRL").kb)
    # Independent route for the cross-currency step: a closed form with the bucket numbers from the oracle.
    ref = with_sqrt2["oracle"][Scenario.MEDIUM]
    k2 = sum(v * v for v in ref["kb"].values())
    s_sum, s_sq = sum(ref["sb"].values()), sum(v * v for v in ref["sb"].values())
    assert close(math.sqrt(k2 + 0.5 * (s_sum**2 - s_sq)), out["scen"]["medium"])
    # Table 2 as printed versus the unrounded footnote 13 formula.
    t2 = oracle(BOOK, "USD", True, table2=True)
    out["table2_capital"] = max(t2[s]["capital"] for s in SCENARIOS)
    out["table2_usd_kb"] = t2[Scenario.MEDIUM]["kb"]["USD"]
    # Second route for the two Table 2 numbers: USD K_b as a numpy quadratic form on the printed table, and the
    # requirement from the single-gamma closed form in each scenario.
    w = np.array([f.weighted for f in usd.factors])
    idx = [TYPED_TENORS.index(float(f.label1)) for f in usd.factors]
    tenor = np.array(TYPED_TABLE2)[np.ix_(idx, idx)] / 100.0
    curve = np.array([[1.0 if a.label2 == b.label2 else 0.999 for b in usd.factors] for a in usd.factors])
    assert close(math.sqrt(float(w @ (tenor * curve) @ w)), out["table2_usd_kb"])
    closed = []
    for s in SCENARIOS:
        kb2, sb = sum(v * v for v in t2[s]["kb"].values()), list(t2[s]["sb"].values())
        closed.append(math.sqrt(kb2 + typed_adjust(0.50, s) * (sum(sb) ** 2 - sum(v * v for v in sb))))
    assert close(max(closed), out["table2_capital"])
    out["formula_usd_kb"] = usd.kb
    return out


# ---------------------------------------------------------------------------
# Small books with closed forms
# ---------------------------------------------------------------------------


def curve_basis() -> dict:
    """Pay 10y OIS, receive 10y term rate with equal PV01: only the different-curve correlation separates them."""
    pv01 = 50_000.0
    book = [(("USD", "rate", 10.0, "OIS"), pv01), (("USD", "rate", 10.0, "TERM3M"), -pv01)]
    res = engine(book)
    ws = 0.011 / math.sqrt(2.0) * pv01 / BP
    closed = {
        "medium": ws * math.sqrt(2.0 * (1.0 - 0.999)),
        "high": 0.0,  # 1.25 x 99.9% is capped at 100%
        "low": ws * math.sqrt(2.0 * (1.0 - (2.0 * 0.999 - 1.0))),
    }
    got = {s.value: girr_capital(res, s) for s in SCENARIOS}
    for k in closed:
        assert close(got[k], closed[k]), (k, got[k], closed[k])
    return {"ws": ws, **got, "outright": ws}


def steepener() -> dict:
    """PV01-neutral 2s10s steepener (receive 2y, pay 10y): the weights differ, so equal PV01 is not equal weighted sensitivity."""
    pv01 = 50_000.0
    book = [(("USD", "rate", 2.0, "OIS"), -pv01), (("USD", "rate", 10.0, "OIS"), pv01)]
    res = engine(book)
    w2, w10 = -0.013 / math.sqrt(2.0) * pv01 / BP, 0.011 / math.sqrt(2.0) * pv01 / BP
    rho = math.exp(-0.03 * 8.0 / 2.0)
    got = {s.value: girr_capital(res, s) for s in SCENARIOS}
    for s in SCENARIOS:
        r = typed_adjust(rho, s)
        assert close(got[s.value], math.sqrt(w2 * w2 + w10 * w10 + 2.0 * r * w2 * w10))
    # The weighted-neutral hedge ratio: 10y PV01 = 2y PV01 x 1.3 / 1.1.
    ratio = 0.013 / 0.011
    hedged = engine([(("USD", "rate", 2.0, "OIS"), -pv01), (("USD", "rate", 10.0, "OIS"), pv01 * ratio)])
    w = abs(w2)
    assert close(girr_capital(hedged, Scenario.MEDIUM), w * math.sqrt(2.0 * (1.0 - rho)))
    # The medium-scenario minimum over the 10y notional: w10 = rho |w2|, giving |w2| sqrt(1 - rho^2).
    best = engine([(("USD", "rate", 2.0, "OIS"), -pv01), (("USD", "rate", 10.0, "OIS"), pv01 * ratio * rho)])
    assert close(girr_capital(best, Scenario.MEDIUM), w * math.sqrt(1.0 - rho * rho))
    grid = [
        girr_capital(engine([(("USD", "rate", 2.0, "OIS"), -pv01), (("USD", "rate", 10.0, "OIS"), pv01 * x / 100.0)]), Scenario.MEDIUM)
        for x in range(80, 141)
    ]
    assert min(grid) >= girr_capital(best, Scenario.MEDIUM) - 1e-6
    return {
        "rho": rho, "w2": w2, "w10": w10, **got, "binding": res.binding.value,
        "hedged_medium": girr_capital(hedged, Scenario.MEDIUM), "best_medium": girr_capital(best, Scenario.MEDIUM),
        "best_pv01": pv01 * ratio * rho,
    }  # fmt: skip


def inflation_swap() -> dict:
    """A EUR zero-coupon inflation swap receiving inflation: inflation and rate factors at 40%."""
    book = [(("EUR", "infl", 0.0, "HICP"), 60_000.0), (("EUR", "rate", 10.0, "ESTR"), -6_000.0)]
    res = engine(book)
    wi, wr = 0.016 / math.sqrt(2.0) * 60_000.0 / BP, 0.011 / math.sqrt(2.0) * -6_000.0 / BP
    got = girr_capital(res, Scenario.MEDIUM)
    assert close(got, math.sqrt(wi * wi + wr * wr + 2.0 * 0.40 * wi * wr))
    # Two inflation curves in one currency (French and euro-area HICP) at 99.9% (FAQ1 to MAR21.47).
    two = engine([(("EUR", "infl", 0.0, "HICP"), 60_000.0), (("EUR", "infl", 0.0, "FRCPI"), -60_000.0)])
    assert close(girr_capital(two, Scenario.MEDIUM), wi * math.sqrt(2.0 * 0.001))
    return {"wi": wi, "wr": wr, "medium": got, "two_curves": girr_capital(two, Scenario.MEDIUM)}


def alternative_sb() -> dict:
    """Inflation and cross-currency basis in two currencies: rho = 0 inside each bucket makes |S_b| > K_b."""
    pa, pb = 10_000.0, 8_000.0
    book = [
        (("EUR", "infl", 0.0, "HICP"), pa),
        (("EUR", "xccy", 0.0, "USD"), pa),
        (("GBP", "infl", 0.0, "RPI"), -pb),
        (("GBP", "xccy", 0.0, "USD"), -pb),
    ]
    checked = check_against_oracle(book, USD_SQRT2)
    res = checked["result"]
    c = 0.016 / math.sqrt(2.0) / BP
    wa, wb = c * pa, c * pb

    # Each bucket: two uncorrelated factors of equal weight, so K_b = sqrt(2) w and |S_b| = 2 w > K_b.
    def arg(gamma: float, clipped: bool) -> float:
        sa, sb = (math.sqrt(2.0) * wa, math.sqrt(2.0) * wb) if clipped else (2.0 * wa, 2.0 * wb)
        return 2.0 * wa * wa + 2.0 * wb * wb - 2.0 * gamma * sa * sb

    got = {s.value: girr_capital(res, s) for s in SCENARIOS}
    assert close(got["medium"], math.sqrt(arg(0.50, False)))
    assert close(got["low"], math.sqrt(arg(0.375, False)))
    assert arg(0.625, False) < 0.0
    assert close(got["high"], math.sqrt(arg(0.625, True)))
    high = res.scenario(Scenario.HIGH).get(RiskClass.GIRR, RiskMeasure.DELTA)
    assert high.alternative_sb and not res.scenario(Scenario.LOW).get(RiskClass.GIRR, RiskMeasure.DELTA).alternative_sb
    return {
        "wa": wa, "wb": wb, "ka": math.sqrt(2.0) * wa, "kb": math.sqrt(2.0) * wb, "sa": 2.0 * wa, "sb": -2.0 * wb,
        **got, "binding": res.binding.value, "raw_high_arg": arg(0.625, False),
    }  # fmt: skip


def non_psd() -> dict:
    """Published Table 2 is not positive semidefinite: a +/-1 weighted vector gives a negative K_b^2."""
    table = np.array(TYPED_TABLE2) / 100.0
    ws = np.array([-1, 0, 1, 1, 0, -1, -1, -1, 1, 1], dtype=float)
    quad = sum(ws[i] * ws[j] * table[i][j] for i in range(10) for j in range(10))
    eig = np.linalg.eigvalsh(table)
    assert close(quad, float(ws @ table @ ws))
    t = np.array(TYPED_TENORS)
    formula = np.maximum(np.exp(-0.03 * np.abs(t[:, None] - t[None, :]) / np.minimum(t[:, None], t[None, :])), 0.40)
    eig_formula = np.linalg.eigvalsh(formula)
    # Exactly two negative eigenvalues in each matrix, confirmed with the general (non-symmetric) solver.
    for matrix, values in ((table, eig), (formula, eig_formula)):
        assert values[1] < 0.0 < values[2]
        assert np.allclose(np.sort(np.linalg.eigvals(matrix).real)[:2], values[:2], atol=1e-9)
    # Same witness through the engine: weighted sensitivities of +/-1 on ten tenors of a non-specified currency.
    book = [(("NOK", "rate", tenor, "OIS"), sign / TYPED_RW[tenor] * BP) for sign, tenor in zip(ws, TYPED_TENORS, strict=True) if sign]
    res = engine(book)
    bucket = res.scenario(Scenario.MEDIUM).get(RiskClass.GIRR, RiskMeasure.DELTA).bucket("NOK")
    quad_formula = float(ws @ formula @ ws)
    assert quad < 0.0 and quad_formula < 0.0 and bucket.kb == 0.0
    # The engine's own correlation (unrounded formula) agrees with the independent formula matrix.
    assert np.allclose(formula, [[P.girr_tenor_correlation(a, b) for b in TYPED_TENORS] for a in TYPED_TENORS], atol=1e-15)
    return {"quad": quad, "quad_formula": quad_formula, "eig": eig[:2], "eig_formula": eig_formula[:2], "kb": bucket.kb}


def table2_rounding() -> dict:
    worst, where = 0.0, None
    for i, a in enumerate(TYPED_TENORS):
        for j, b in enumerate(TYPED_TENORS):
            d = abs(typed_tenor_rho(a, b, False) - TYPED_TABLE2[i][j] / 100.0)
            if d > worst:
                worst, where = d, (a, b)
    one_five = math.exp(-0.03 * 4.0 / 1.0)
    assert abs(one_five - 0.887) < 0.0005 and abs(one_five - P.girr_tenor_correlation(1.0, 5.0)) < 1e-15
    return {"worst": worst, "where": where, "one_five": one_five, "one_five_other_curve": one_five * 0.999}


def floor_reach() -> None:
    """The 40% floor binds only above a tenor ratio of about 31.5: 0.5y vs 15y is unfloored, 0.5y vs 20y is floored."""
    assert P.girr_tenor_correlation(0.5, 15.0) > 0.40 and P.girr_tenor_correlation(1.0, 30.0) > 0.40
    assert P.girr_tenor_correlation(0.5, 20.0) == 0.40 and P.girr_tenor_correlation(0.25, 10.0) == 0.40
    # The quoted crossing ratio of 31.5: the kernel is still above 40% there and below it at 31.6.
    assert math.exp(-0.03 * (31.5 - 1.0)) > 0.40 > math.exp(-0.03 * (31.6 - 1.0))


def risk_weights() -> dict:
    reduced = {t: rw / math.sqrt(2.0) for t, rw in TYPED_RW.items()}
    for t in TYPED_TENORS:
        assert P.GIRR_RW[t] == TYPED_RW[t]
    assert P.GIRR_RW_INFLATION == P.GIRR_RW_XCCY_BASIS == TYPED_RW_FLAT
    assert set(P.GIRR_SPECIFIED_CURRENCIES) == set(TYPED_SPECIFIED)
    return {"reduced": reduced, "flat_reduced": TYPED_RW_FLAT / math.sqrt(2.0)}


# ---------------------------------------------------------------------------
# Quoted numbers
# ---------------------------------------------------------------------------

QUOTED: dict[str, object] = {
    "rw_reduced_pct": [1.2021, 1.1314, 0.9192, 0.8485, 0.7778],
    "rw_flat_reduced_pct": 1.1314,
    "ws_usd_5y_ois": -4666905,
    "kb": {"BRL": 532982, "EUR": 1490721, "GBP": 798213, "JPY": 1400071, "USD": 4237666},
    "sb": {"BRL": -480000, "EUR": 968736, "GBP": -622254, "JPY": 1400071, "USD": 4242641},
    "scen": {"medium": 5242038, "high": 5334585, "low": 5147827},
    "capital": 5334585,
    "binding": "high",
    "no_sqrt2": 7667479,
    "no_sqrt2_binding": "high",
    "brl_bank": 5421726,
    "brl_bank_sb": -339411,
    "brl_bank_binding": "high",
    "table2_capital": 5334664,
    "table2_usd_kb": 4237834,
    "formula_usd_kb": 4237666,
    "basis": {"ws": 3889087, "medium": 173925, "high": 0, "low": 245967},
    "steep_rho": 0.88692,
    "steep": {
        "w2": -4596194,
        "w10": 3889087,
        "medium": 2131336,
        "high": 707107,
        "low": 2930049,
        "hedged_medium": 2185775,
        "best_medium": 2123084,
        "best_pv01": 52409,
    },
    "steep_binding": "low",
    "infl": {"wi": 6788225, "wr": -466690, "medium": 6615391, "two_curves": 303579},
    "alt": {
        "wa": 1131371,
        "wb": 905097,
        "ka": 1600000,
        "kb": 1280000,
        "sa": 2262742,
        "sb": -1810193,
        "medium": 320000,
        "high": 1280000,
        "low": 1061320,
        "raw_high_arg": -921600000000,
    },
    "alt_binding": "high",
    "psd_quad": -1.044,
    "psd_quad_formula": -1.0433,
    "psd_eig": [-0.1651, -0.1061],
    "psd_eig_formula": [-0.165, -0.1063],
    "round_worst": 0.000475,
    "round_where": (0.25, 5.0),
    "one_five": 0.88692,
    "one_five_other_curve": 0.88603,
    "basis_low_pct_of_leg": 6.3,
    "floor_tenor_ratio": 31.5,
    "alt_high_over_medium": 4.0,
    "rho_1y_2y_and_10y_20y": [0.9704, 0.9704],
}


def report() -> dict[str, object]:
    floor_reach()
    rw = risk_weights()
    book = main_book()
    basis = curve_basis()
    steep = steepener()
    infl = inflation_swap()
    alt = alternative_sb()
    psd = non_psd()
    rnd = table2_rounding()
    r0 = lambda x: round(float(x))  # noqa: E731
    return {
        "rw_reduced_pct": [round(rw["reduced"][t] * 100, 4) for t in (0.25, 1.0, 2.0, 3.0, 5.0)],
        "rw_flat_reduced_pct": round(rw["flat_reduced"] * 100, 4),
        "ws_usd_5y_ois": r0(book["ws_usd_5y_ois"]),
        "kb": {k: r0(v) for k, v in book["kb"].items()},
        "sb": {k: r0(v) for k, v in book["sb"].items()},
        "scen": {k: r0(v) for k, v in book["scen"].items()},
        "capital": r0(book["capital"]),
        "binding": book["binding"],
        "no_sqrt2": r0(book["no_sqrt2"]),
        "no_sqrt2_binding": book["no_sqrt2_binding"],
        "brl_bank": r0(book["brl_bank"]),
        "brl_bank_sb": r0(book["brl_bank_sb"]),
        "brl_bank_binding": book["brl_bank_binding"],
        "table2_capital": r0(book["table2_capital"]),
        "table2_usd_kb": r0(book["table2_usd_kb"]),
        "formula_usd_kb": r0(book["formula_usd_kb"]),
        "basis": {k: r0(basis[k]) for k in ("ws", "medium", "high", "low")},
        "steep_rho": round(steep["rho"], 5),
        "steep": {k: r0(steep[k]) for k in ("w2", "w10", "medium", "high", "low", "hedged_medium", "best_medium", "best_pv01")},
        "steep_binding": steep["binding"],
        "infl": {k: r0(infl[k]) for k in ("wi", "wr", "medium", "two_curves")},
        "alt": {k: r0(alt[k]) for k in ("wa", "wb", "ka", "kb", "sa", "sb", "medium", "high", "low", "raw_high_arg")},
        "alt_binding": alt["binding"],
        "psd_quad": round(float(psd["quad"]), 3),
        "psd_quad_formula": round(psd["quad_formula"], 4),
        "psd_eig": [round(float(x), 4) for x in psd["eig"]],
        "psd_eig_formula": [round(float(x), 4) for x in psd["eig_formula"]],
        "round_worst": round(rnd["worst"], 6),
        "round_where": rnd["where"],
        "one_five": round(rnd["one_five"], 5),
        "one_five_other_curve": round(rnd["one_five_other_curve"], 5),
        "basis_low_pct_of_leg": round(basis["low"] / basis["ws"] * 100.0, 1),
        "floor_tenor_ratio": round(1.0 + math.log(1.0 / 0.40) / 0.03, 1),
        "alt_high_over_medium": round(alt["high"] / alt["medium"], 6),
        "rho_1y_2y_and_10y_20y": [round(P.girr_tenor_correlation(1.0, 2.0), 4), round(P.girr_tenor_correlation(10.0, 20.0), 4)],
    }


def main() -> None:
    got = report()
    for key, value in got.items():
        print(f"{key}: {value}")
    if QUOTED:
        for key, value in QUOTED.items():
            assert got[key] == value, (key, got[key], value)
        assert set(QUOTED) == set(got)
        print("\nAll note 05 numbers verified.")


if __name__ == "__main__":
    main()
