"""Note 22: FRTB and CVA - SA-CVA on the sensitivities-based structure, BA-CVA, and where CVA hedges are capitalised.

A hypothetical USD-reporting bank has two counterparties (a 5-year swap with a bank, a 3-year EUR forward with an
industrial) and two eligible CVA hedges (a single-name CDS on the bank counterparty and an index CDS). A small
regulatory CVA model produces the CVA and hedge sensitivities by bump-and-revalue; then:
- SA-CVA through `frtb_engine.cva.sa_cva`, checked against numpy matrices built from MAR50 constants typed here;
- BA-CVA, reduced and full, through `frtb_engine.cva.ba_cva`, with EAD and effective maturity derived IMM-style from
  the same exposure profiles, checked against the MAR50.14 to MAR50.26 formulas written out again;
- the hedges treated as ineligible: SA-CVA without them, plus their FRTB-SA credit spread delta and DRC in the
  trading book, checked against a hand aggregation.

Closed-form checks on the sensitivities: CVA is linear in FX spot and in each volatility in this model, so the FX
delta and the vegas equal CVA itself; the sum of the tenor bumps matches a parallel bump to first order.

Every trade, curve and parameter is hypothetical. Amounts in USD.

Run: python 19-FRTB-Mastery/code/frtb_22_cva.py
"""

from __future__ import annotations

import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))

from frtb_engine.core import RiskClass, RiskMeasure, Sensitivity  # noqa: E402
from frtb_engine.cva import ba_cva as ba  # noqa: E402
from frtb_engine.cva.sa_cva import CvaSensitivity, sa_cva_capital  # noqa: E402
from frtb_engine.sa.drc import cds_position, drc_non_securitisation  # noqa: E402
from frtb_engine.sa.sbm import sbm_capital  # noqa: E402

BP = 1e-4
LGD = 0.60  # market-consensus expected LGD (MAR50.32(3)(c)), hypothetical
IR_NODES = (1.0, 2.0, 5.0, 10.0, 30.0)  # MAR50.56(1)
CS_NODES = (0.5, 1.0, 3.0, 5.0, 10.0)  # MAR50.65(1)
ZERO = np.full(5, 0.04)
SIGMA_N = 0.01  # normal swap rate volatility, 100 bp
SIGMA_FX = 0.10  # EURUSD volatility
FX_SPOT = 1.10
PHI0 = 1.0 / math.sqrt(2.0 * math.pi)
DT = 0.25

SPREADS = {
    "BANKCO": np.array([0.006, 0.007, 0.009, 0.010, 0.012]),
    "INDCO": np.array([0.004, 0.005, 0.007, 0.008, 0.0095]),
    "CDXIG": np.full(5, 0.006),
}


def close(a: float, b: float, rel: float = 1e-9, abs_tol: float = 1e-6) -> bool:
    return math.isclose(a, b, rel_tol=rel, abs_tol=abs_tol)


def lin(nodes: tuple[float, ...], values: np.ndarray, t: float) -> float:
    return float(np.interp(t, nodes, values))


def df(t: float, zero: np.ndarray) -> float:
    return math.exp(-lin(IR_NODES, zero, t) * t)


def survival(t: float, spreads: np.ndarray) -> float:
    """Q(t) = exp(-s(t) t / LGD): the credit triangle with the spread interpolated linearly in maturity."""
    return math.exp(-lin(CS_NODES, spreads, t) * t / LGD)


def ee_swap(t: float, zero: np.ndarray, sigma: float, notional: float = 1e9, maturity: float = 5.0) -> float:
    """Expected positive exposure of an at-the-money swap: N sigma sqrt(t) phi(0) x forward annuity (Bachelier)."""
    pay = [DT * k for k in range(1, int(maturity / DT) + 1) if DT * k > t + 1e-12]
    annuity = sum(DT * df(u, zero) for u in pay) / df(t, zero)
    return notional * sigma * math.sqrt(t) * PHI0 * annuity


def ee_fx(t: float, spot: float, sigma: float, notional_eur: float = 500e6) -> float:
    """Expected positive exposure of an at-the-money EUR forward, in USD: spot x N x sigma sqrt(t) phi(0)."""
    return spot * notional_eur * sigma * math.sqrt(t) * PHI0


def cva(ee, maturity: float, spreads: np.ndarray, zero: np.ndarray) -> float:
    """MAR50.32: LGD x sum over the grid of discounted EE x the default probability in each interval."""
    total, q_prev = 0.0, 1.0
    for k in range(1, int(maturity / DT) + 1):
        t = DT * k
        q = survival(t, spreads)
        total += df(t, zero) * ee(t) * (q_prev - q)
        q_prev = q
    return LGD * total


def cds_value(spreads: np.ndarray, zero: np.ndarray, coupon: float, notional: float, maturity: float = 5.0) -> float:
    """Value to the protection buyer: protection leg minus quarterly premium leg (no accrual on default)."""
    prot, prem, q_prev = 0.0, 0.0, 1.0
    for k in range(1, int(maturity / DT) + 1):
        t = DT * k
        q = survival(t, spreads)
        prot += df(t, zero) * (q_prev - q)
        prem += DT * df(t, zero) * q
        q_prev = q
    return notional * (LGD * prot - coupon * prem)


# ---------------------------------------------------------------------------
# The CVA portfolio and its sensitivities
# ---------------------------------------------------------------------------


def cva1(spreads=None, zero=ZERO, sigma=SIGMA_N) -> float:
    return cva(lambda t: ee_swap(t, zero, sigma), 5.0, SPREADS["BANKCO"] if spreads is None else spreads, zero)


def cva2(spreads=None, zero=ZERO, spot=FX_SPOT, sigma=SIGMA_FX) -> float:
    return cva(lambda t: ee_fx(t, spot, sigma), 3.0, SPREADS["INDCO"] if spreads is None else spreads, zero)


HEDGES = {  # name -> (reference curve, coupon, notional): bought protection
    "BANKCO CDS": ("BANKCO", 0.010, 10e6),
    "CDXIG index CDS": ("CDXIG", 0.006, 10e6),
}


def hedge_value(name: str, spreads=None, zero=ZERO) -> float:
    ref, c, n = HEDGES[name]
    return cds_value(SPREADS[ref] if spreads is None else spreads, zero, c, n)


def bump(vec: np.ndarray, k: int, h: float = BP) -> np.ndarray:
    out = vec.copy()
    out[k] += h
    return out


def sensitivities() -> tuple[list[CvaSensitivity], dict[str, float]]:
    base = {"BANKCO": cva1(), "INDCO": cva2()}
    # Discrete integration by parts: weight changes rather than default probability increments.
    for name, maturity, exposure in (
        ("BANKCO", 5.0, lambda t: ee_swap(t, ZERO, SIGMA_N)),
        ("INDCO", 3.0, lambda t: ee_fx(t, FX_SPOT, SIGMA_FX)),
    ):
        times = np.arange(DT, maturity + DT / 2, DT)
        weights = np.array([df(t, ZERO) * exposure(t) for t in times])
        probabilities = np.array([survival(t, SPREADS[name]) for t in times])
        expected = LGD * (weights[0] + np.diff(weights) @ probabilities[:-1] - weights[-1] * probabilities[-1])
        assert close(base[name], expected)
    hbase = {h: hedge_value(h) for h in HEDGES}
    out: list[CvaSensitivity] = []
    # Counterparty credit spread delta (MAR50.65): CVA of each counterparty, hedge of each reference name.
    meta = {"BANKCO": ("2", "IG", "BANKCO"), "INDCO": ("3", "IG", "INDCO"), "CDXIG": ("8", "IG", "CDXIG")}
    parallel = {}
    for name, fn in (("BANKCO", cva1), ("INDCO", cva2)):
        sens = [(fn(spreads=bump(SPREADS[name], k)) - base[name]) / BP for k in range(5)]
        parallel[name] = (fn(spreads=SPREADS[name] + BP) - base[name]) / BP
        bucket, q, group = meta[name]
        for k, t in enumerate(CS_NODES):
            out.append(CvaSensitivity("CCS", "DELTA", bucket, f"{t:g}", name, q, group, cva=sens[k]))
    for h, (ref, _, _) in HEDGES.items():
        bucket, q, group = meta[ref]
        for k, t in enumerate(CS_NODES):
            s = (hedge_value(h, spreads=bump(SPREADS[ref], k)) - hbase[h]) / BP
            out.append(CvaSensitivity("CCS", "DELTA", bucket, f"{t:g}", ref, q, "CDXIG" if ref == "CDXIG" else group, hedge=s))
    # The sum of tenor bumps is the parallel bump to first order.
    for name in base:
        tenor_sum = sum(s.cva for s in out if s.name == name)
        assert abs(tenor_sum - parallel[name]) < 1e-3 * abs(parallel[name])
    # Interest rate delta (MAR50.56): 1 bp on each USD tenor, for CVA and for the hedges.
    for k, t in enumerate(IR_NODES):
        z = bump(ZERO, k)
        s_cva = (cva1(zero=z) - base["BANKCO"] + cva2(zero=z) - base["INDCO"]) / BP
        s_hdg = sum((hedge_value(h, zero=z) - hbase[h]) / BP for h in HEDGES)
        out.append(CvaSensitivity("IR", "DELTA", "USD", f"{t:g}", cva=s_cva, hedge=s_hdg))
    # Interest rate vega (MAR50.58): relative 1% shift of all rate volatilities.
    s_vega_ir = (cva1(sigma=SIGMA_N * 1.01) - base["BANKCO"]) / 0.01
    assert close(s_vega_ir, base["BANKCO"], rel=1e-9)  # CVA is linear in sigma here
    out.append(CvaSensitivity("IR", "VEGA", "USD", "RATES_VOL", cva=s_vega_ir))
    # FX delta and vega (MAR50.61, MAR50.62).
    s_fx = (cva2(spot=FX_SPOT * 1.01) - base["INDCO"]) / 0.01
    s_fxv = (cva2(sigma=SIGMA_FX * 1.01) - base["INDCO"]) / 0.01
    assert close(s_fx, base["INDCO"], rel=1e-9) and close(s_fxv, base["INDCO"], rel=1e-9)
    out.append(CvaSensitivity("FX", "DELTA", "EUR", cva=s_fx))
    out.append(CvaSensitivity("FX", "VEGA", "EUR", cva=s_fxv))
    return out, {**base, **{f"hedge {h}": v for h, v in hbase.items()}}


# ---------------------------------------------------------------------------
# Independent SA-CVA aggregation from typed MAR50 constants
# ---------------------------------------------------------------------------


def oracle_sa_cva(sens: list[CvaSensitivity], with_hedges: bool = True) -> dict[str, float]:
    r = 0.01  # MAR50.53
    out = {}
    # IR delta, USD (specified): Table 3 weights and Table 4 correlations.
    rw = {"1": 0.0111, "2": 0.0093, "5": 0.0074, "10": 0.0074, "30": 0.0074}
    tab = {"1": [1, 0.91, 0.72, 0.55, 0.31], "2": [0.91, 1, 0.87, 0.72, 0.45], "5": [0.72, 0.87, 1, 0.91, 0.68]}
    tab["10"] = [0.55, 0.72, 0.91, 1, 0.83]
    tab["30"] = [0.31, 0.45, 0.68, 0.83, 1]
    order = ["1", "2", "5", "10", "30"]
    ir = {s.factor: s for s in sens if s.risk_class == "IR" and s.measure == "DELTA"}
    ws = np.array([rw[f] * (ir[f].cva - (ir[f].hedge if with_hedges else 0.0)) for f in order])
    wh = np.array([rw[f] * (ir[f].hedge if with_hedges else 0.0) for f in order])
    out["IR delta"] = math.sqrt(ws @ np.array([tab[f] for f in order]) @ ws + r * wh @ wh)
    # IR vega: one factor, RW 100%; FX delta 11% and FX vega 100%: one factor, one bucket each.
    out["IR vega"] = next(s.cva for s in sens if s.risk_class == "IR" and s.measure == "VEGA") * 1.00
    out["FX delta"] = next(s.cva for s in sens if s.risk_class == "FX" and s.measure == "DELTA") * 0.11
    out["FX vega"] = next(s.cva for s in sens if s.risk_class == "FX" and s.measure == "VEGA") * 1.00
    # Counterparty credit spread: buckets 2 (financials, 5%), 3 (industrials, 3%), 8 (qualified index, 1.5%).
    ccs_rw = {"2": 0.05, "3": 0.03, "8": 0.015}
    kb, sb = {}, {}
    for b in ("2", "3", "8"):
        items = {}
        for s in sens:
            if s.risk_class == "CCS" and s.bucket == b:
                c, h = items.get(s.factor, (0.0, 0.0))
                items[s.factor] = (c + s.cva, h + (s.hedge if with_hedges else 0.0))
        if not any(c or h for c, h in items.values()):
            continue
        tenors = sorted(items, key=float)
        w = np.array([ccs_rw[b] * (items[t][0] - items[t][1]) for t in tenors])
        h = np.array([ccs_rw[b] * items[t][1] for t in tenors])
        rho = np.array([[1.0 if a == c else 0.90 for c in tenors] for a in tenors])  # one name per bucket here
        kb[b] = math.sqrt(max(w @ rho @ w + r * h @ h, 0.0))
        sb[b] = max(min(float(w.sum()), kb[b]), -kb[b])
    gamma = {frozenset({"2", "3"}): 0.05, frozenset({"2", "8"}): 0.45, frozenset({"3", "8"}): 0.45}  # MAR50.64 Table 6
    inner = sum(k * k for k in kb.values()) + sum(gamma[frozenset({b, c})] * sb[b] * sb[c] for b in kb for c in kb if b != c)
    out["CCS delta"] = math.sqrt(max(inner, 0.0))
    out["total"] = sum(out.values())
    return out


# ---------------------------------------------------------------------------
# BA-CVA with IMM-style EAD and effective maturity from the same profiles
# ---------------------------------------------------------------------------


def imm_ead_and_maturity(ee, maturity: float) -> tuple[float, float]:
    """EEPE over the first year (or the life if shorter), EAD = 1.4 x EEPE, and M as in CRE53.20 without the cap."""
    grid = [DT * k for k in range(1, int(maturity / DT) + 1)]
    eff, running = [], 0.0
    for t in grid:
        running = max(running, ee(t)) if t <= 1.0 + 1e-12 else running
        eff.append(running)
    first = [i for i, t in enumerate(grid) if t <= 1.0 + 1e-12]
    eepe = sum(eff[i] for i in first) / len(first)
    num = sum(eff[i] * DT * df(grid[i], ZERO) for i in first) + sum(ee(t) * DT * df(t, ZERO) for t in grid if t > 1.0 + 1e-12)
    den = sum(eff[i] * DT * df(grid[i], ZERO) for i in first)
    return 1.4 * eepe, max(num / den, 1.0)


def ba_section() -> dict[str, float]:
    ead1, m1 = imm_ead_and_maturity(lambda t: ee_swap(t, ZERO, SIGMA_N), 5.0)
    ead2, m2 = imm_ead_and_maturity(lambda t: ee_fx(t, FX_SPOT, SIGMA_FX), 3.0)
    cps = [ba.Counterparty("BANKCO", "FINANCIALS", "IG"), ba.Counterparty("INDCO", "BASIC_MATERIALS", "IG")]
    sets = [ba.NettingSet("BANKCO", ead1, m1, imm=True), ba.NettingSet("INDCO", ead2, m2, imm=True)]
    # Hypothetical index composition (125 names): 25 financials, 30 consumer, 20 technology, 25 basic materials, 25 health.
    comp = [("FINANCIALS", "IG")] * 25 + [("CONSUMER", "IG")] * 30 + [("TECHNOLOGY", "IG")] * 20
    comp += [("BASIC_MATERIALS", "IG")] * 25 + [("HEALTH", "IG")] * 25
    rw_index = ba.index_risk_weight(comp)
    sn = [ba.SingleNameHedge("BANKCO", "DIRECT", "FINANCIALS", "IG", 10e6, 5.0)]
    ih = [ba.IndexHedge(10e6, 5.0, rw_index)]
    res = ba.ba_cva(cps, sets, sn, ih)
    # Oracle: the formulas written out again.
    s1, s2 = 0.05 / 1.4 * m1 * ead1, 0.03 / 1.4 * m2 * ead2  # DF = 1 for an IMM bank (MAR50.15)
    k_red = math.sqrt((0.5 * (s1 + s2)) ** 2 + 0.75 * (s1**2 + s2**2))
    dfh = (1 - math.exp(-0.05 * 5.0)) / (0.05 * 5.0)
    snh = 1.0 * 0.05 * 5.0 * 10e6 * dfh
    ih_val = (0.7 * (25 * 0.05 + 30 * 0.03 + 20 * 0.02 + 25 * 0.03 + 25 * 0.015) / 125) * 5.0 * 10e6 * dfh
    k_hdg = math.sqrt((0.5 * ((s1 - snh) + s2) - ih_val) ** 2 + 0.75 * ((s1 - snh) ** 2 + s2**2) + 0.0)  # HMA = 0 for a direct hedge
    assert close(res.scva["BANKCO"], s1) and close(res.scva["INDCO"], s2)
    assert close(res.k_reduced, k_red) and close(res.k_hedged, k_hdg)
    assert close(res.capital_reduced, 0.65 * k_red) and close(res.capital_full, 0.65 * (0.25 * k_red + 0.75 * k_hdg))
    print("\n[3] BA-CVA (IMM-style EAD and M from the same exposure profiles)")
    print(f"  BANKCO: EAD {ead1:,.0f}, M {m1:.4f}, SCVA {s1:,.0f};  INDCO: EAD {ead2:,.0f}, M {m2:.4f}, SCVA {s2:,.0f}")
    print(f"  index RW = 0.7 x name-weighted average = {rw_index:.5f}; SNH {snh:,.0f}, IH {ih_val:,.0f}")
    print(
        f"  reduced: 0.65 x {k_red:,.0f} = {res.capital_reduced:,.0f};"
        f"  full: 0.65 x (0.25 x {k_red:,.0f} + 0.75 x {k_hdg:,.0f}) = {res.capital_full:,.0f}"
    )
    return {
        "ead1": ead1,
        "m1": m1,
        "ead2": ead2,
        "m2": m2,
        "scva1": s1,
        "scva2": s2,
        "rw_index": rw_index,
        "ba_reduced": res.capital_reduced,
        "ba_full": res.capital_full,
        "k_hedged": k_hdg,
    }


# ---------------------------------------------------------------------------
# The hedges in the trading book (ineligible) under FRTB-SA
# ---------------------------------------------------------------------------


def hedges_in_trading_book(sens: list[CvaSensitivity]) -> dict[str, float]:
    """CSR non-securitisation delta: BANKCO CDS in bucket 3 (financials, 5%), the index CDS in bucket 17 (IG indices, 1.5%)."""
    tb: list[Sensitivity] = []
    for s in sens:
        if s.risk_class == "CCS" and s.hedge:
            bucket, issuer = ("3", "BANKCO") if s.name == "BANKCO" else ("17", "CDXIG")
            tb.append(
                Sensitivity("CVA HEDGES", f"{issuer} CDS", RiskClass.CSR_NS, RiskMeasure.DELTA, bucket, issuer, s.factor, "CDS", s.hedge)
            )
    sbm = sbm_capital(tb)
    # Oracle: one issuer per bucket, tenor correlation 65% (MAR21.54(2)); gamma between bucket 3 and 17 is 45% (Table 5).
    res = {}
    for scen in ("medium", "high", "low"):

        def adj(x: float, s: str = scen) -> float:
            return x if s == "medium" else (min(1.25 * x, 1.0) if s == "high" else max(2 * x - 1, 0.75 * x))

        kb, sb = {}, {}
        for b, rw in (("3", 0.05), ("17", 0.015)):
            w = np.array([rw * s.amount for s in tb if s.bucket == b])
            rho = np.where(np.eye(len(w)) == 1, 1.0, adj(0.65))
            kb[b], sb[b] = math.sqrt(max(w @ rho @ w, 0.0)), float(w.sum())
        inner = kb["3"] ** 2 + kb["17"] ** 2 + 2 * adj(0.45) * sb["3"] * sb["17"]
        if inner < 0:
            sb = {b: max(min(sb[b], kb[b]), -kb[b]) for b in sb}
            inner = kb["3"] ** 2 + kb["17"] ** 2 + 2 * adj(0.45) * sb["3"] * sb["17"]
        res[scen] = math.sqrt(max(inner, 0.0))
    assert close(sbm.capital, max(res.values()), rel=1e-9)
    # DRC: both are bought protection, so short JTD only, and a bucket with no long has no charge (MAR22.25).
    drc = drc_non_securitisation(
        [
            cds_position("CVA HEDGES", "BANKCO CDS", "BANKCO", "corporates", "A", "SENIOR", 10e6, hedge_value("BANKCO CDS"), 5.0, False),
            cds_position("CVA HEDGES", "CDXIG", "CDXIG", "corporates", "A", "SENIOR", 10e6, hedge_value("CDXIG index CDS"), 5.0, False),
        ]
    )
    assert drc.capital == 0.0
    return {"csr": sbm.capital, "drc": drc.capital}


def main() -> None:
    sens, base = sensitivities()
    print("[1] Regulatory CVA and hedges (USD)")
    for k, v in base.items():
        print(f"  {k:<26} {v:>14,.0f}")
    cs: dict[tuple[str, str], tuple[float, float]] = {}
    for s in sens:
        if s.risk_class == "CCS":
            c, h = cs.get((s.name, s.factor), (0.0, 0.0))
            cs[(s.name, s.factor)] = (c + s.cva, h + s.hedge)
    print("  counterparty credit spread sensitivities per unit of spread, CVA / hedge:")
    for name in ("BANKCO", "INDCO", "CDXIG"):
        row = "  ".join(f"{t}y {cs[(name, t)][0]:,.0f} / {cs[(name, t)][1]:,.0f}" for t in ("0.5", "1", "3", "5"))
        print(f"    {name:<7} {row}")

    print("\n[2] SA-CVA (MAR50.42 to MAR50.77), m_CVA = 1")
    res = sa_cva_capital(sens)
    oracle = oracle_sa_cva(sens)
    engine = {f"{c.risk_class} {c.measure.lower()}": c.capital for c in res.classes}
    mapping = {"IR delta": "IR delta", "IR vega": "IR vega", "FX delta": "FX delta", "FX vega": "FX vega", "CCS delta": "CCS delta"}
    for k, ek in mapping.items():
        assert close(engine[ek], oracle[k], rel=1e-9), (k, engine[ek], oracle[k])
        print(f"  {k:<10} {engine[ek]:>12,.0f}")
    assert close(res.capital, oracle["total"], rel=1e-9)
    print(f"  SA-CVA = {res.capital:,.0f}")
    no_hedge = sa_cva_capital([CvaSensitivity(**{**s.__dict__, "hedge": 0.0}) for s in sens if s.cva != 0.0])
    oracle_nh = oracle_sa_cva(sens, with_hedges=False)
    assert close(no_hedge.capital, oracle_nh["total"], rel=1e-9)
    ccs_nh = no_hedge.get("CCS", "DELTA").capital
    print(f"  without the hedges: SA-CVA = {no_hedge.capital:,.0f} (counterparty credit spread {ccs_nh:,.0f})")

    ba_res = ba_section()
    tb = hedges_in_trading_book(sens)
    print("\n[4] If the hedges were ineligible: SA-CVA without them plus FRTB-SA on them in the trading book")
    print(f"  CSR delta on the CDS hedges {tb['csr']:,.0f}; DRC {tb['drc']:,.0f}")
    print(
        f"  eligible: SA-CVA {res.capital:,.0f};"
        f"  ineligible: {no_hedge.capital:,.0f} + {tb['csr']:,.0f} = {no_hedge.capital + tb['csr']:,.0f}"
    )

    # Numbers quoted in the note.
    quoted = {
        "cva1": base["BANKCO"],
        "cva2": base["INDCO"],
        "sa": res.capital,
        "sa_nh": no_hedge.capital,
        "ccs": res.get("CCS", "DELTA").capital,
        "ccs_nh": ccs_nh,
        "tb_csr": tb["csr"],
        **ba_res,
    }
    expected = {
        "cva1": 470_749, "cva2": 546_761, "sa": 3_151_315, "sa_nh": 4_380_137, "ccs": 2_050_942, "ccs_nh": 3_279_051,
        "tb_csr": 2_569_266, "ead1": 16_888_966, "ead2": 23_600_545, "scva1": 2_611_718, "scva2": 2_295_470,
        "ba_reduced": 2_524_797, "ba_full": 1_637_720, "k_hedged": 2_064_658,
    }  # fmt: skip
    for k, v in expected.items():
        assert round(quoted[k]) == v, (k, quoted[k])
    assert round(quoted["m1"], 4) == 4.3299 and round(quoted["m2"], 4) == 4.539 and round(quoted["rw_index"], 5) == 0.02058
    assert round(engine["IR vega"] + engine["FX vega"]) == 1_017_509 and round(quoted["sa_nh"] + quoted["tb_csr"]) == 6_949_402
    assert round(engine["IR delta"]) == 22_719 and round(engine["FX delta"]) == 60_144
    assert round(base["hedge BANKCO CDS"]) == -5_445 and round(base["hedge CDXIG index CDS"]) == 330
    assert (
        round(cs[("BANKCO", "5")][0]) == 22_545_889
        and round(cs[("BANKCO", "3")][0]) == 26_222_385
        and round(cs[("BANKCO", "5")][1]) == 39_454_981
    )
    print("\nAll note 22 numbers verified.")


if __name__ == "__main__":
    main()
