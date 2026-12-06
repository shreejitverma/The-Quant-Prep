"""Note 13: the simplified standardised approach (MAR40) against the full standardised approach on the same book.

One hypothetical small-bank trading book (four bonds, four stocks, three currencies, gold and crude oil forwards) is
capitalised twice:
- SSA: specific and general interest rate risk, equity, FX (gold included) and commodity, each times its MAR40.2
  scaling factor, through `frtb_engine.sa.ssa`;
- full SA: sensitivities from bump-and-revalue on the same bonds, then SbM + DRC through `frtb_engine.sa`.

Independent routes: the SSA ladder and charges by hand in exact fractions of the weighted positions; the SbM
recomputed with numpy correlation matrices built from MAR21 constants typed in here (not imported from params),
with the three correlation scenarios and the alternative S_b; the DRC by hand from the loss on default.

Every position, curve and rating is hypothetical. Reporting currency USD; amounts in USD millions.

Run: python 19-FRTB-Mastery/code/frtb_13_ssa.py
"""

from __future__ import annotations

import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))

from frtb_engine.core import RiskClass, RiskMeasure, Scenario, Sensitivity  # noqa: E402
from frtb_engine.sa import drc, ssa  # noqa: E402
from frtb_engine.sa.capital import SaPortfolio, standardised_capital  # noqa: E402
from frtb_engine.sa.drc import DrcPosition  # noqa: E402

M = 1e6
D = RiskMeasure.DELTA
BP = 1e-4


def close(a: float, b: float, rel: float = 1e-9, abs_tol: float = 1e-9) -> bool:
    return math.isclose(a, b, rel_tol=rel, abs_tol=abs_tol)


# ---------------------------------------------------------------------------
# The book
# ---------------------------------------------------------------------------

Z = 0.04  # flat continuously compounded USD zero rate
GIRR_T = (0.25, 0.5, 1.0, 2.0, 3.0, 5.0, 10.0, 15.0, 20.0, 30.0)
CSR_T = (0.5, 1.0, 3.0, 5.0, 10.0)

# name, issuer, face (signed), coupon, residual maturity, spread, CSR bucket, rating, SSA specific category and band
BONDS = [
    ("B1 UST 4.5y", "UST", 100 * M, 0.04, 4.5, 0.000, "1", "AA", ("GOVERNMENT", "AAA_TO_AA-")),
    ("B2 UST 1.5y short", "UST", -60 * M, 0.04, 1.5, 0.000, "1", "AA", ("GOVERNMENT", "AAA_TO_AA-")),
    ("B3 CORPB 3.5y", "CORPB", 20 * M, 0.04, 3.5, 0.012, "5", "BBB", ("QUALIFYING", "")),
    ("B4 HYCO 2.5y", "HYCO", 5 * M, 0.06, 2.5, 0.035, "13", "BB", ("OTHER", "BB+_TO_BB-")),
]
# name, market, value, equity bucket, DRC rating
STOCKS = [("A", "US", 10 * M, "8", "A"), ("B", "US", 6 * M, "5", "BBB"), ("C", "US", -4 * M, "8", "BB"), ("JP", "JP", 3 * M, "7", "A")]
FX = {"EUR": 30 * M, "JPY": -12 * M, "GBP": 5 * M}  # net open positions in USD, the JP stock included in JPY
GOLD = 4 * M
WTI = [(0.5, 10 * M), (1.0, -6 * M)]  # forwards: (delivery tenor, signed USD value)


def interp(grid: tuple[float, ...], t: float) -> np.ndarray:
    w = np.zeros(len(grid))
    if t <= grid[0]:
        w[0] = 1.0
    elif t >= grid[-1]:
        w[-1] = 1.0
    else:
        j = int(np.searchsorted(grid, t))
        a = (grid[j] - t) / (grid[j] - grid[j - 1])
        w[j - 1], w[j] = a, 1.0 - a
    return w


def flows(face: float, coupon: float, maturity: float) -> list[tuple[float, float]]:
    times = [maturity - k for k in range(int(maturity) + 1) if maturity - k > 0][::-1]
    return [(t, face * coupon + (face if t == maturity else 0.0)) for t in times]


def bond_value(
    face: float, coupon: float, maturity: float, spread: float, dz: np.ndarray | None = None, ds: np.ndarray | None = None
) -> float:
    v = 0.0
    for t, cf in flows(face, coupon, maturity):
        z = Z + (0.0 if dz is None else float(interp(GIRR_T, t) @ dz))
        s = spread + (0.0 if ds is None else float(interp(CSR_T, t) @ ds))
        v += cf * math.exp(-(z + s) * t)
    return v


def bond_sensitivities() -> tuple[list[Sensitivity], dict[str, float]]:
    """MAR21.19 and MAR21.20 bump quotients on the GIRR and CSR grids; also checks them against a closed form."""
    sens: list[Sensitivity] = []
    mv = {}
    for name, issuer, face, cpn, mat, spr, bucket, _, _ in BONDS:
        base = bond_value(face, cpn, mat, spr)
        mv[name] = base
        for grid, rc, label2, key in ((GIRR_T, RiskClass.GIRR, "OIS", "dz"), (CSR_T, RiskClass.CSR_NS, "BOND", "ds")):
            for k, t in enumerate(grid):
                e = np.zeros(len(grid))
                e[k] = BP
                bumped = bond_value(face, cpn, mat, spr, **{key: e})
                s = (bumped - base) / BP
                # Independent closed form: sum cf DF(t) (exp(-w_k(t) bp t) - 1) / bp.
                closed = sum(
                    cf * math.exp(-(Z + spr) * tt) * math.expm1(-interp(grid, tt)[k] * BP * tt) / BP for tt, cf in flows(face, cpn, mat)
                )
                assert close(s, closed, rel=1e-7, abs_tol=1e-3)
                if abs(s) > 1e-6:
                    if rc is RiskClass.GIRR:
                        sens.append(Sensitivity("BONDS", name, rc, D, "USD", "USD", f"{t:g}", label2, s))
                    else:
                        sens.append(Sensitivity("BONDS", name, rc, D, bucket, issuer, f"{t:g}", label2, s))
    return sens, mv


def other_sensitivities() -> list[Sensitivity]:
    out = []
    for name, _, value, bucket, _ in STOCKS:
        out.append(Sensitivity("EQUITY", name, RiskClass.EQUITY, D, bucket, name, "", "SPOT", value))  # linear: s = value (MAR21.21)
    for ccy, value in FX.items():
        out.append(Sensitivity("FX", ccy, RiskClass.FX, D, ccy, ccy, "", "", value))  # MAR21.24
    out.append(Sensitivity("COMMODITY", "GOLD", RiskClass.COMMODITY, D, "7", "GOLD", "0", "LONDON", GOLD))
    for t, value in WTI:
        out.append(Sensitivity("COMMODITY", f"WTI {t:g}y", RiskClass.COMMODITY, D, "2", "WTI", f"{t:g}", "CUSHING", value))
    return out


def drc_positions(mv: dict[str, float]) -> list[DrcPosition]:
    out = []
    for name, issuer, face, _, mat, _, _, rating, _ in BONDS:
        bucket = "sovereigns" if issuer == "UST" else "corporates"
        out.append(drc.bond_position("BONDS", name, issuer, bucket, rating, "SENIOR", face, mv[name] / face, mat))
    for name, _, value, _, rating in STOCKS:
        out.append(DrcPosition("EQUITY", name, name, "corporates", rating, "EQUITY", value, 0.0, 2.0))  # cash equity > 1 year (MAR22.16)
    return out


# ---------------------------------------------------------------------------
# SSA
# ---------------------------------------------------------------------------


def simplified(mv: dict[str, float]) -> dict[str, float]:
    print("[1] Simplified standardised approach (MAR40), USD millions")
    specific = ssa.interest_rate_specific_risk(
        [(mv[name], ssa.specific_risk_weight(cat, band, mat)) for name, _, _, _, mat, _, _, _, (cat, band) in BONDS]
    )
    ladder = ssa.interest_rate_general_risk([(mat, mv[name]) for name, _, _, _, mat, _, _, _, _ in BONDS])
    # Independent route: bands by hand. B1 4.5y -> 4-5y (2.75%, zone 3); B2 1.5y -> 1-2y (1.25%, zone 2);
    # B3 3.5y -> 3-4y (2.25%, zone 2); B4 2.5y -> 2-3y (1.75%, zone 2). One position per band: no vertical disallowance.
    w1, w2, w3, w4 = 0.0275 * mv["B1 UST 4.5y"], 0.0125 * mv["B2 UST 1.5y short"], 0.0225 * mv["B3 CORPB 3.5y"], 0.0175 * mv["B4 HYCO 2.5y"]
    z2_long, z2_short = w3 + w4, -w2
    within = 0.30 * min(z2_long, z2_short)
    z2, z3 = z2_long - z2_short, w1
    between = 0.40 * min(abs(z2), abs(z3)) if z2 * z3 < 0 else 0.0
    net = abs(z2 + z3)
    print(f"  zone 2: weighted long {z2_long / M:.6f}, weighted short {z2_short / M:.6f}, residual {z2 / M:.6f}; zone 3 {z3 / M:.6f}")
    assert (round(z2_long / M, 6), round(z2_short / M, 6), round(z2 / M, 6), round(z3 / M, 6)) == (0.526759, 0.763982, -0.237223, 2.79545)
    assert ladder.vertical == 0.0 and close(ladder.horizontal_within_zones, within) and close(ladder.horizontal_between_zones, between)
    assert close(ladder.net_position, net)
    assert close(specific, 0.016 * mv["B3 CORPB 3.5y"] + 0.08 * mv["B4 HYCO 2.5y"])
    ir = specific + ladder.capital
    print(
        f"  IR: specific {specific / M:.6f} + general (net {net / M:.6f}, within-zone {within / M:.6f}, "
        f"between-zone {between / M:.6f}) = {ir / M:.6f}"
    )
    markets: dict[str, list[float]] = {}
    for _, market, value, _, _ in STOCKS:
        markets.setdefault(market, []).append(value)
    eq = ssa.equity_capital(markets)
    assert close(eq, 0.08 * (20 * M + 3 * M) + 0.08 * (12 * M + 3 * M))
    fx = ssa.fx_capital(FX, gold=GOLD)
    assert close(fx, 0.08 * (35 * M + 4 * M))
    cty = ssa.commodity_capital({"WTI": (10 * M, 6 * M)})
    assert close(cty, 0.15 * 4 * M + 0.03 * 16 * M)
    result = ssa.simplified_capital(interest_rate=ir, equity=eq, commodity=cty, fx=fx)
    hand = 1.30 * ir + 3.50 * eq + 1.90 * cty + 1.20 * fx
    assert close(result.capital, hand)
    for k in ("interest_rate", "equity", "fx", "commodity"):
        print(f"  {k:<14} unscaled {result.unscaled[k] / M:>9.6f}  scaled {result.scaled[k] / M:>9.6f}")
    print(f"  SSA capital = {result.capital / M:.6f}; RWA = {result.rwa / M:.4f}")
    out = {k: v / M for k, v in result.scaled.items()}
    out.update({f"u_{k}": v / M for k, v in result.unscaled.items()})
    out["ssa"] = result.capital / M
    return out


# ---------------------------------------------------------------------------
# Full SA and its oracle
# ---------------------------------------------------------------------------


def scen(rho: float, s: str) -> float:
    """MAR21.6: high = min(1.25 rho, 1); low = max(2 rho - 1, 0.75 rho)."""
    if s == "medium":
        return rho
    if s == "high":
        return min(1.25 * rho, 1.0)
    return max(2.0 * rho - 1.0, 0.75 * rho)


def aggregate(buckets: dict[str, list[tuple[tuple, float]]], rho, gamma, s: str) -> float:
    """K = sqrt(sum K_b^2 + sum gamma S_b S_c), with the MAR21.4(5)(b) alternative S_b if the argument is negative."""
    kb, sb = {}, {}
    for b, items in buckets.items():
        ws = np.array([w for _, w in items])
        r = np.array([[1.0 if i == j else scen(rho(b, items[i][0], items[j][0]), s) for j in range(len(items))] for i in range(len(items))])
        kb[b] = math.sqrt(max(ws @ r @ ws, 0.0))
        sb[b] = float(ws.sum())
    names = list(buckets)

    def inner(sv: dict[str, float]) -> float:
        return sum(kb[b] ** 2 for b in names) + sum(scen(gamma(b, c), s) * sv[b] * sv[c] for b in names for c in names if b != c)

    x = inner(sb)
    if x < 0:
        x = inner({b: max(min(sb[b], kb[b]), -kb[b]) for b in names})
    return math.sqrt(max(x, 0.0))


def oracle_sbm(sens: list[Sensitivity]) -> dict[str, dict[str, float]]:
    """Delta SbM per class and scenario from typed MAR21 constants."""
    sq2 = math.sqrt(2.0)
    girr_rw = {0.25: 1.7, 0.5: 1.7, 1: 1.6, 2: 1.3, 3: 1.2, 5: 1.1, 10: 1.1, 15: 1.1, 20: 1.1, 30: 1.1}  # MAR21.42, percent
    csr_rw = {"1": 0.005, "5": 0.03, "13": 0.085}  # MAR21.53 Table 4
    eq_rw = {"5": 0.30, "7": 0.40, "8": 0.50}  # MAR21.77 Table 10
    cty_rw = {"2": 0.35, "7": 0.20}  # MAR21.82 Table 11
    buckets: dict[str, dict[str, list]] = {k: {} for k in ("GIRR", "CSR", "EQ", "FX", "CTY")}
    net: dict[tuple, float] = {}
    for s in sens:
        net[(s.risk_class, s.bucket, s.qualifier, s.label1)] = net.get((s.risk_class, s.bucket, s.qualifier, s.label1), 0.0) + s.amount
    for (rc, b, q, l1), amt in sorted(net.items(), key=str):
        if rc is RiskClass.GIRR:
            t = float(l1)
            buckets["GIRR"].setdefault(b, []).append(((t,), girr_rw[t] / 100 / sq2 * amt))  # MAR21.44 sqrt(2) election
        elif rc is RiskClass.CSR_NS:
            buckets["CSR"].setdefault(b, []).append(((q, float(l1)), csr_rw[b] * amt))
        elif rc is RiskClass.EQUITY:
            buckets["EQ"].setdefault(b, []).append(((q,), eq_rw[b] * amt))
        elif rc is RiskClass.FX:
            buckets["FX"].setdefault(b, []).append(((q,), 0.15 / sq2 * amt))  # MAR21.87, MAR21.88 specified pairs
        else:
            buckets["CTY"].setdefault(b, []).append(((q, float(l1)), cty_rw[b] * amt))

    def girr_rho(b, k, q):  # MAR21.46: max(exp(-3% |Tk - Tl| / min(Tk, Tl)), 40%), one curve
        return max(math.exp(-0.03 * abs(k[0] - q[0]) / min(k[0], q[0])), 0.40)

    def csr_rho(b, k, q):  # MAR21.54: name 35% if different issuers, tenor 65% if different tenors
        return (1.0 if k[0] == q[0] else 0.35) * (1.0 if k[1] == q[1] else 0.65)

    def csr_gamma(b, c):  # MAR21.57: sector 1 vs 5 is 25%; ratings IG/HY halve
        sector = {frozenset({"1", "5"}): 0.25, frozenset({"5", "13"}): 1.0, frozenset({"1", "13"}): 0.25}[frozenset({b, c})]
        rating = 0.5 if "13" in (b, c) else 1.0
        return sector * rating

    def eq_rho(b, k, q):  # MAR21.78: 25% for large-cap advanced buckets 5 to 8
        return 0.25

    def cty_rho(b, k, q):  # MAR21.83: same commodity, different tenor 99%
        return (1.0 if k[0] == q[0] else 0.0) * (1.0 if k[1] == q[1] else 0.99)

    specs = {
        "GIRR": (girr_rho, lambda b, c: 0.5),
        "CSR": (csr_rho, csr_gamma),
        "EQ": (eq_rho, lambda b, c: 0.15),  # MAR21.80
        "FX": (lambda b, k, q: 1.0, lambda b, c: 0.60),  # MAR21.89
        "CTY": (cty_rho, lambda b, c: 0.20),  # MAR21.85
    }
    return {s: {rc: aggregate(buckets[rc], *specs[rc], s) for rc in specs} for s in ("medium", "high", "low")}


def full_sa(mv: dict[str, float]) -> dict[str, float]:
    print("\n[2] Full standardised approach on the same book, USD millions")
    bond_sens, _ = bond_sensitivities()
    sens = bond_sens + other_sensitivities()
    book = drc_positions(mv)
    result = standardised_capital(SaPortfolio(sensitivities=tuple(sens), drc_non_securitisation=tuple(book)))
    oracle = oracle_sbm(sens)
    rc_map = {"GIRR": RiskClass.GIRR, "CSR": RiskClass.CSR_NS, "EQ": RiskClass.EQUITY, "FX": RiskClass.FX, "CTY": RiskClass.COMMODITY}
    for s, scenario in (("medium", Scenario.MEDIUM), ("high", Scenario.HIGH), ("low", Scenario.LOW)):
        sr = result.sbm.scenario(scenario)
        for k, rc in rc_map.items():
            assert close(sr.capital(rc, D), oracle[s][k], rel=1e-9, abs_tol=1e-3), (s, k, sr.capital(rc, D), oracle[s][k])
        assert close(sr.total, sum(oracle[s].values()), rel=1e-9, abs_tol=1e-3)
    totals = {s: sum(v.values()) for s, v in oracle.items()}
    binding = max(totals, key=totals.get)
    assert close(result.sbm.capital, totals[binding], rel=1e-9) and result.sbm.binding.value == binding
    for s in ("medium", "high", "low"):
        parts = "  ".join(f"{k} {oracle[s][k] / M:.6f}" for k in rc_map)
        print(f"  {s:<6} {parts}  total {totals[s] / M:.6f}")
    print(f"  SbM = {result.sbm.capital / M:.6f} ({binding} correlation scenario binds)")
    # DRC by hand: UST long 4.5y and short 1.5y are both > 1 year, same seniority: offset (MAR22.19).
    jtd = {name: 0.75 * face + (mv[name] - face) for name, _, face, *_ in BONDS}
    ust = jtd["B1 UST 4.5y"] + jtd["B2 UST 1.5y short"]
    corp_long = {"CORPB": (jtd["B3 CORPB 3.5y"], 0.06), "HYCO": (jtd["B4 HYCO 2.5y"], 0.15)}
    eq_jtd = {"A": (10 * M, 0.03), "B": (6 * M, 0.06), "JP": (3 * M, 0.03)}
    longs = list(corp_long.values()) + list(eq_jtd.values())
    shorts = [(4 * M, 0.15)]  # short stock C, BB
    lsum, ssum = sum(x for x, _ in longs), sum(x for x, _ in shorts)
    hbr = lsum / (lsum + ssum)
    corp = max(sum(x * w for x, w in longs) - hbr * sum(x * w for x, w in shorts), 0.0)
    sov = 0.02 * ust
    assert close(result.drc.non_securitisation.bucket("corporates").capital, corp, rel=1e-12)
    assert close(result.drc.non_securitisation.bucket("sovereigns").capital, sov, rel=1e-12)
    print(f"  DRC: sovereigns {sov / M:.6f} (net UST JTD {ust / M:.6f} at 2%), corporates {corp / M:.6f} (HBR {hbr:.6f})")
    assert close(result.capital, result.sbm.capital + corp + sov, rel=1e-12)
    print(f"  full SA capital = {result.capital / M:.6f}; RWA = {result.rwa / M:.4f}")
    out = {f"{s}_{k}": v / M for s, d in oracle.items() for k, v in d.items()}
    out.update({"sbm": result.sbm.capital / M, "drc_sov": sov / M, "drc_corp": corp / M, "sa": result.capital / M, "binding": binding})
    # With the MAR22.7 zero weight on the US sovereign the DRC sovereign bucket disappears.
    zero_book = tuple(DrcPosition(**{**p.__dict__, "risk_weight": 0.0}) if p.obligor == "UST" else p for p in book)
    zero = SaPortfolio(sensitivities=tuple(sens), drc_non_securitisation=zero_book)
    out["sa_zero_sov"] = standardised_capital(zero).capital / M
    assert close(out["sa_zero_sov"], out["sa"] - out["drc_sov"], rel=1e-12)
    return out


def check_interview_examples() -> None:
    # MAR40.61 Table 9 example, recomputed by the residual route of footnote 23 to MAR40.60.
    currencies = {"JPY": 50, "EUR": 100, "GBP": 150, "CAD": -20, "USD": -180}
    residual = -sum(currencies.values())
    fx = ssa.fx_capital(currencies, gold=-35)
    assert close(fx, (sum(abs(v) for v in (*currencies.values(), residual)) / 2 + 35) * 0.08)
    assert f"{fx:.1f}" == "26.8"

    # MAR40.27: create matched weighted longs and shorts in the same 1-to-2-year band.
    ir = ssa.interest_rate_general_risk([(1.5, 100 / 0.0125), (1.5, -90 / 0.0125)])
    assert close(ir.vertical, 0.1 * (190 - 10) / 2) and close(ir.net_position, 10.0)
    assert f"{ir.vertical:.0f}" == "9" and f"{ir.net_position:.0f}" == "10"

    # MAR40.76: the equity underlying charge less the put's intrinsic value at spot.
    equity_put = ssa.option_simplified_hedged(100 * 10, 0.16, 100 * (11 - 10))
    assert close(equity_put, 100 * ((1 + 0.08 + 0.08) * 10 - 11))
    assert f"{equity_put:.0f}" == "60"
    print(f"  MAR40 interview examples: FX {fx:.1f}, vertical disallowance {ir.vertical:.0f}, hedged equity put {equity_put:.0f}")


def main() -> None:
    _, mv = bond_sensitivities()
    for name, value in mv.items():
        print(f"  market value {name:<18} {value / M:>10.6f}")
    s = simplified(mv)
    f = full_sa(mv)
    print("\n[3] Comparison by risk class, USD millions (SA at the binding scenario)")
    b = f["binding"]
    rows = [
        ("rates and credit spread", s["interest_rate"], f[f"{b}_GIRR"] + f[f"{b}_CSR"]),
        ("equity", s["equity"], f[f"{b}_EQ"]),
        ("FX (gold in SSA only)", s["fx"], f[f"{b}_FX"]),
        ("commodity (gold in SA only)", s["commodity"], f[f"{b}_CTY"]),
        ("default risk (inside SSA specific risk)", 0.0, f["drc_sov"] + f["drc_corp"]),
    ]
    for label, a, c in rows:
        print(f"  {label:<42} SSA {a:>9.6f}   SA {c:>9.6f}")
    assert close(sum(a for _, a, _ in rows), s["ssa"]) and close(sum(c for _, _, c in rows), f["sa"])
    unscaled = sum(s[f"u_{k}"] for k in ("interest_rate", "equity", "fx", "commodity"))
    print(f"  SSA total {s['ssa']:.6f} (unscaled {unscaled:.6f}) against full SA {f['sa']:.6f}: ratio {s['ssa'] / f['sa']:.4f}")
    # EU transitional multiplier of 0.9 on SbM and on SSA until 31 December 2029 (Delegated Regulation 2026/1221 Article 495s).
    eu_ssa, eu_sa = 0.9 * s["ssa"], 0.9 * f["sbm"] + f["drc_sov"] + f["drc_corp"]
    print(f"  with the EU 0.9 multiplier: SSA {eu_ssa:.6f}, full SA {eu_sa:.6f}")
    # Numbers quoted in the note.
    assert round(s["ssa"], 6) == 21.012245 and round(f["sa"], 6) == 18.988236 and b == "low"
    assert round(s["u_interest_rate"], 6) == 3.520189 and round(unscaled, 6) == 10.760189
    assert round(f["sbm"], 6) == 16.740605 and round(f["drc_sov"], 6) == 0.610683 and round(f["drc_corp"], 6) == 1.636949
    assert round(rows[0][2], 6) == 6.199324 and round(rows[1][2], 6) == 5.6957 and round(f["sa_zero_sov"], 6) == 18.377553
    assert round(eu_ssa, 6) == 18.911021 and round(eu_sa, 6) == 17.314176
    check_interview_examples()
    print("\nAll note 13 numbers verified.")


if __name__ == "__main__":
    main()
