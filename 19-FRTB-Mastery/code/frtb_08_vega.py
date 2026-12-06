"""Note 08: vega risk in depth (MAR21.8 to MAR21.14, MAR21.25 to MAR21.30, MAR21.38, MAR21.90 to MAR21.95).

Every number the note quotes is printed here and asserted against a second route that does not use the same
function: a bump against an analytic Greek, a closed form against a root search, exact fractions against
floating point, a Kronecker product against the engine's matrix, and plain double loops typed from the MAR21.4
formulas against the engine's aggregation.

All portfolios, volatilities and market inputs are hypothetical. Reporting currency: USD.

Run: python 19-FRTB-Mastery/code/frtb_08_vega.py
"""

from __future__ import annotations

import math
import sys
from fractions import Fraction
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))

from frtb_engine.core import RiskClass, RiskMeasure, Scenario, Sensitivity  # noqa: E402
from frtb_engine.sa import params as P  # noqa: E402
from frtb_engine.sa.sbm import SbmConfig, correlation_matrix, sbm_capital  # noqa: E402

V = RiskMeasure.VEGA
GRID = (0.5, 1.0, 3.0, 5.0, 10.0)  # MAR21.8(4): option maturity and residual underlying maturity vertices
CONFIG = SbmConfig(reporting_currency="USD")
SCENARIOS = (Scenario.MEDIUM, Scenario.HIGH, Scenario.LOW)


def close(a: float, b: float, rel: float = 1e-9, abs_tol: float = 1e-6) -> bool:
    return math.isclose(a, b, rel_tol=rel, abs_tol=abs_tol)


def money(x: float) -> str:
    return f"{x:,.0f}"


def norm_cdf(x: float) -> float:
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def norm_pdf(x: float) -> float:
    return math.exp(-0.5 * x * x) / math.sqrt(2.0 * math.pi)


def adjust(rho: float, scenario: Scenario) -> float:
    """MAR21.6, typed here so the loops below do not depend on the engine's scenario function."""
    if scenario is Scenario.HIGH:
        return min(1.25 * rho, 1.0)
    if scenario is Scenario.LOW:
        return max(2.0 * rho - 1.0, 0.75 * rho)
    return rho


def rho_maturity(a: float, b: float) -> float:
    """MAR21.93: exp(-1% x |Ta - Tb| / min(Ta, Tb)), written as exp(-1% x (max/min - 1))."""
    return math.exp(-0.01 * (max(a, b) / min(a, b) - 1.0))


def jacobi_min_eigenvalue(matrix: list[list[float]]) -> float:
    """Smallest eigenvalue of a symmetric matrix by cyclic Jacobi rotations in plain Python (no LAPACK)."""
    a = [list(map(float, row)) for row in matrix]
    n = len(a)
    for _ in range(100):
        if sum(a[i][j] ** 2 for i in range(n) for j in range(n) if i != j) < 1e-26:
            break
        for p in range(n - 1):
            for q in range(p + 1, n):
                if a[p][q] == 0.0:
                    continue
                theta = (a[q][q] - a[p][p]) / (2.0 * a[p][q])
                t = math.copysign(1.0, theta) / (abs(theta) + math.sqrt(theta * theta + 1.0))
                c = 1.0 / math.sqrt(t * t + 1.0)
                s = t * c
                for k in range(n):
                    a[k][p], a[k][q] = c * a[k][p] - s * a[k][q], s * a[k][p] + c * a[k][q]
                for k in range(n):
                    a[p][k], a[q][k] = c * a[p][k] - s * a[q][k], s * a[p][k] + c * a[q][k]
    return min(a[i][i] for i in range(n))


def bs_by_integration(spot: float, strike: float, t: float, vol: float, r: float, q: float, call: bool = True) -> float:
    """Black-Scholes price as the discounted expected payoff under the log-normal density.

    Simpson's rule (20000 panels) over the exercise region only, where the integrand is smooth, so the price is
    accurate to about 1e-12 relative instead of the O(h^2) error of integrating across the payoff kink.
    """
    n = 20_000
    drift, sd = (r - q - 0.5 * vol * vol) * t, vol * math.sqrt(t)
    kink = (math.log(strike / spot) - drift) / sd  # standard normal value at which the option is at the money at expiry
    lo, hi = (kink, max(kink, sd) + 12.0) if call else (min(kink, 0.0) - 12.0, kink)
    h = (hi - lo) / n
    total = 0.0
    for i in range(n + 1):
        z = lo + i * h
        terminal = spot * math.exp(drift + sd * z)
        payoff = terminal - strike if call else strike - terminal
        total += (1 if i in (0, n) else 4 if i % 2 else 2) * payoff * norm_pdf(z)
    return math.exp(-r * t) * total * h / 3.0


# ---------------------------------------------------------------------------
# 1. The definition: vega times implied volatility (MAR21.25)
# ---------------------------------------------------------------------------


def bs_price(spot: float, strike: float, t: float, vol: float, r: float, q: float, call: bool = True) -> float:
    d1 = (math.log(spot / strike) + (r - q + 0.5 * vol * vol) * t) / (vol * math.sqrt(t))
    d2 = d1 - vol * math.sqrt(t)
    if call:
        return spot * math.exp(-q * t) * norm_cdf(d1) - strike * math.exp(-r * t) * norm_cdf(d2)
    return strike * math.exp(-r * t) * norm_cdf(-d2) - spot * math.exp(-q * t) * norm_cdf(-d1)


def bs_vega(spot: float, strike: float, t: float, vol: float, r: float, q: float) -> float:
    d1 = (math.log(spot / strike) + (r - q + 0.5 * vol * vol) * t) / (vol * math.sqrt(t))
    return spot * math.exp(-q * t) * norm_pdf(d1) * math.sqrt(t)


def definition() -> dict[str, float]:
    print("1. Vega sensitivity of a long position in 100,000 one-year at-the-money calls (hypothetical)")
    n, spot, strike, t, vol, r, q = 100_000, 100.0, 100.0, 1.0, 0.25, 0.03, 0.01
    vega = n * bs_vega(spot, strike, t, vol, r, q)
    s_analytic = vega * vol
    # Route 2: the one-percentage-point difference quotient written into CRR Article 325s and the PRA rule.
    bump = n * (bs_price(spot, strike, t, vol + 0.01, r, q) - bs_price(spot, strike, t, vol, r, q)) / 0.01
    s_bump = bump * vol
    # Route 3: a central difference small enough to be the derivative.
    h = 1e-5
    central = n * (bs_price(spot, strike, t, vol + h, r, q) - bs_price(spot, strike, t, vol - h, r, q)) / (2.0 * h)
    assert close(central, vega, rel=1e-8)
    gap = s_bump / s_analytic - 1.0
    # The forward difference quotient is the average of the analytic vega over [sigma, sigma + 0.01] (Simpson, 200 panels).
    m = 200
    weights = [1 if i in (0, m) else 4 if i % 2 else 2 for i in range(m + 1)]
    simpson = sum(w * n * bs_vega(spot, strike, t, vol + 0.01 * i / m, r, q) for i, w in enumerate(weights)) / (3 * m)
    assert close(bump, simpson, rel=1e-9)
    ws = P.vega_risk_weight(RiskClass.EQUITY, "8") * s_analytic
    assert close(ws, 0.55 * math.sqrt(20.0 / 10.0) * s_analytic, rel=1e-12)  # footnote 24 to MAR21.92 typed here
    print(f"   vega per 1.00 of volatility  {money(vega)}  ({money(vega / 100.0)} per volatility point)")
    print(f"   s_k = vega x sigma           {money(s_analytic)}   (analytic)")
    print(f"   s_k from a 1 point bump      {money(s_bump)}   ({gap * 100:+.4f}% against analytic)")
    print(f"   weighted at 77.78% (bucket 8) {money(ws)}")
    # A 1 volatility point move is worth vega x 0.01; the risk weight is a 77.78% relative move, 19.4 points here.
    print(f"   implied shock in volatility points {P.vega_risk_weight(RiskClass.EQUITY, '8') * vol * 100:.2f}")
    assert close(P.vega_risk_weight(RiskClass.EQUITY, "8") * vol * 100, 55.0 * math.sqrt(2.0) * vol, rel=1e-12)
    return {
        "vega": vega,
        "vega_per_pt": vega / 100.0,
        "s": s_analytic,
        "s_bump": s_bump,
        "gap_pct": gap * 100,
        "ws": ws,
        "shock_pts": P.vega_risk_weight(RiskClass.EQUITY, "8") * vol * 100,
    }


# ---------------------------------------------------------------------------
# 2. Normal against log-normal volatility (MAR21.28 footnote 9)
# ---------------------------------------------------------------------------


def black_fwd(f: float, k: float, t: float, vol: float) -> float:
    """Undiscounted Black (log-normal) payer price per unit annuity."""
    d1 = (math.log(f / k) + 0.5 * vol * vol * t) / (vol * math.sqrt(t))
    return f * norm_cdf(d1) - k * norm_cdf(d1 - vol * math.sqrt(t))


def bachelier_fwd(f: float, k: float, t: float, vol_n: float) -> float:
    """Undiscounted Bachelier (normal) payer price per unit annuity."""
    sd = vol_n * math.sqrt(t)
    d = (f - k) / sd
    return (f - k) * norm_cdf(d) + sd * norm_pdf(d)


def implied_normal(price: float, f: float, k: float, t: float) -> float:
    lo, hi = 1e-8, 1.0
    for _ in range(200):
        mid = 0.5 * (lo + hi)
        if bachelier_fwd(f, k, t, mid) < price:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


def normal_vs_lognormal() -> dict[str, float]:
    print("\n2. The same swaption under a log-normal and a normal model (per unit annuity, hypothetical)")
    f, t, vol = 0.04, 5.0, 0.30
    out: dict[str, float] = {}
    for label, k in (("atm", 0.04), ("otm", 0.06)):
        price = black_fwd(f, k, t, vol)
        vol_n = implied_normal(price, f, k, t)
        assert close(bachelier_fwd(f, k, t, vol_n), price, rel=1e-10, abs_tol=1e-14)
        h = 1e-6
        s_ln = (black_fwd(f, k, t, vol + h) - black_fwd(f, k, t, vol - h)) / (2 * h) * vol
        hn = 1e-8
        s_n = (bachelier_fwd(f, k, t, vol_n + hn) - bachelier_fwd(f, k, t, vol_n - hn)) / (2 * hn) * vol_n
        out[f"{label}_vol_n_bp"] = vol_n * 1e4
        out[f"{label}_ratio"] = s_ln / s_n
        # Second route: the ratio is the elasticity of the implied normal volatility to the log-normal one, taken by
        # re-solving the normal volatility after bumping the log-normal volatility (no Bachelier vega involved).
        hv = 1e-5
        up_n = implied_normal(black_fwd(f, k, t, vol + hv), f, k, t)
        down_n = implied_normal(black_fwd(f, k, t, vol - hv), f, k, t)
        assert close(s_ln / s_n, (up_n - down_n) / (2.0 * hv) * vol / vol_n, rel=1e-7)
        print(f"   strike {k:.2%}: normal vol {vol_n * 1e4:7.2f} bp, s(log-normal) / s(normal) = {s_ln / s_n:.5f}")
    # Closed form at the money: the Bachelier price is linear in the normal volatility, so s(normal) is the price,
    # and s(log-normal) = F phi(d) sigma sqrt(T) with d = sigma sqrt(T) / 2. The ratio is 2 d phi(d) / (2 Phi(d) - 1).
    d = 0.5 * vol * math.sqrt(t)
    closed = 2.0 * d * norm_pdf(d) / (2.0 * norm_cdf(d) - 1.0)
    assert close(out["atm_ratio"], closed, rel=1e-6)
    assert close(out["atm_vol_n_bp"], f * (2.0 * norm_cdf(d) - 1.0) * math.sqrt(2.0 * math.pi / t) * 1e4, rel=1e-8)
    # To leading order at the money the ratio is the elasticity of normal to log-normal volatility, 1 - sigma^2 T / 12,
    # with only a weak O(ln(F/K)^2 / 120) strike correction to that term.
    leading = 1.0 - vol * vol * t / 12.0
    out["leading"] = leading
    assert abs(out["atm_ratio"] - leading) < 2e-3 and abs(out["otm_ratio"] - leading) < 2e-3
    assert out["atm_ratio"] < 0.97 and out["otm_ratio"] < 0.97
    out["one_year"] = 1.0 - vol * vol * 1.0 / 12.0
    print(f"   closed form at the money     {closed:.5f}; leading order 1 - sigma^2 T / 12 = {leading:.5f}")
    print(f"   the same leading order for a 1-year option at 30%: {out['one_year']:.5f}")
    return out


# ---------------------------------------------------------------------------
# 3. Risk weights (MAR21.92 Table 13 and footnote 24)
# ---------------------------------------------------------------------------


def risk_weights() -> dict[str, float]:
    print("\n3. Vega risk weights: min(55% x sqrt(LH / 10), 100%)")
    rows = (
        ("GIRR", RiskClass.GIRR, ""),
        ("CSR (all three)", RiskClass.CSR_NS, "1"),
        ("Equity large cap and indices", RiskClass.EQUITY, "8"),
        ("Equity small cap and other", RiskClass.EQUITY, "9"),
        ("Commodity", RiskClass.COMMODITY, "1"),
        ("FX", RiskClass.FX, "EURUSD"),
    )
    published = {"GIRR": (60, 1.0), "CSR (all three)": (120, 1.0), "Equity large cap and indices": (20, 0.7778),
                 "Equity small cap and other": (60, 1.0), "Commodity": (120, 1.0), "FX": (40, 1.0)}  # fmt: skip
    out: dict[str, float] = {}
    for name, rc, bucket in rows:
        lh, table = published[name]
        uncapped_sq = Fraction(55, 100) ** 2 * Fraction(lh, 10)  # exact: the cap binds iff this exceeds 1
        uncapped = math.sqrt(uncapped_sq)
        rw = P.vega_risk_weight(rc, bucket)
        assert (rw == 1.0) == (uncapped_sq > 1)
        assert close(rw, min(uncapped, 1.0), rel=1e-12)
        assert round(rw, 4) == table
        out[name] = uncapped
        print(f"   {name:30s} LH {lh:3d}  uncapped {uncapped * 100:7.2f}%  applied {rw * 100:6.2f}%")
    assert Fraction(55, 100) ** 2 * Fraction(20, 10) == Fraction(121, 200)  # 0.605: the only row below the cap
    # Liquidity horizon at which the cap starts to bind: 0.55^2 x LH / 10 = 1.
    lh_cap = float(10 / Fraction(55, 100) ** 2)
    print(f"   the cap binds for any LH above {lh_cap:.2f} days")
    out["lh_cap"] = lh_cap
    return out


# ---------------------------------------------------------------------------
# 4. Correlations (MAR21.93, MAR21.94) and what the scenarios do to them
# ---------------------------------------------------------------------------


def correlations() -> dict[str, float]:
    print("\n4. Option-maturity correlation exp(-1% x |Tk - Tl| / min(Tk, Tl))")
    m = np.array([[rho_maturity(a, b) for b in GRID] for a in GRID])
    for a, row in zip(GRID, m, strict=True):
        print(f"   {a:>4g}y  " + "  ".join(f"{x * 100:6.2f}%" for x in row))
    for i, a in enumerate(GRID):
        for j, b in enumerate(GRID):
            assert close(m[i, j], P.vega_maturity_correlation(a, b), rel=1e-12)
    lowest = float(m.min())
    assert close(lowest, math.exp(-0.19), rel=1e-12)  # 0.5y against 10y: |9.5| / 0.5 = 19
    # GIRR: the 25 x 25 matrix is the Kronecker product of the option and underlying matrices (MAR21.93).
    keys = [("USD", f"{o:g}", f"{u:g}") for o in GRID for u in GRID]
    engine = correlation_matrix(RiskClass.GIRR, V, "USD", keys, Scenario.MEDIUM)
    assert np.allclose(engine, np.kron(m, m), rtol=0, atol=1e-12)
    eigenvalues = np.linalg.eigvalsh(m)
    eig_5, eig_25 = float(eigenvalues[0]), float(np.linalg.eigvalsh(engine)[0])
    # The 5 x 5 matrix has a negative eigenvalue, so the smallest eigenvalue of the Kronecker product is
    # (smallest) x (largest), not (smallest) squared.
    assert eig_5 < 0.0 and close(eig_25, eig_5 * float(eigenvalues[-1]), rel=1e-8, abs_tol=1e-12)
    out = {"lowest": lowest, "girr_lowest": lowest * lowest, "eig_5": eig_5, "eig_25": eig_25}
    for i, a in enumerate(GRID):
        for j, b in enumerate(GRID):
            if i < j:
                out[f"m_{a:g}_{b:g}"] = float(m[i, j])
    print(f"   lowest entry {lowest * 100:.2f}% (0.5y against 10y); lowest GIRR product {lowest * lowest * 100:.2f}%")
    print(f"   smallest eigenvalue: 5 x 5 {eig_5:.6f}, GIRR 25 x 25 {eig_25:.6f}: neither matrix is positive semidefinite")
    # Independent route for the eigenvalues: plain-Python Jacobi on matrices typed from rho_maturity and adjust(),
    # against numpy (LAPACK) on the engine's matrices.
    for scenario in SCENARIOS:
        typed = [
            [1.0 if (o1, u1) == (o2, u2) else adjust(rho_maturity(o1, o2) * rho_maturity(u1, u2), scenario) for o2 in GRID for u2 in GRID]
            for o1 in GRID
            for u1 in GRID
        ]
        lapack = float(np.linalg.eigvalsh(correlation_matrix(RiskClass.GIRR, V, "USD", keys, scenario))[0])
        assert close(jacobi_min_eigenvalue(typed), lapack, rel=1e-9, abs_tol=1e-12)
    assert close(jacobi_min_eigenvalue([[rho_maturity(a, b) for b in GRID] for a in GRID]), eig_5, rel=1e-9, abs_tol=1e-12)
    # A witness in small integers: short the 0.5y and 10y wings, long the middle of one name's vega term structure.
    witness = (-2.0, 1.0, 2.0, 1.0, -2.0)
    form = sum(witness[i] * witness[k] * (1.0 if i == k else rho_maturity(GRID[i], GRID[k])) for i in range(5) for k in range(5))
    assert form < 0.0
    unit = 1_000_000.0
    book = [
        Sensitivity("FXO", f"W{i}", RiskClass.FX, V, "EURUSD", "EURUSD", f"{g:g}", "", w * unit)
        for i, (g, w) in enumerate(zip(GRID, witness, strict=True))
    ]
    result = sbm_capital(book, CONFIG)
    assert result.scenario(Scenario.MEDIUM).total == 0.0  # K_b^2 is negative and floored at zero (MAR21.4(4))
    fx_keys = [("EURUSD", f"{g:g}", "") for g in GRID]
    w_vec = np.array(witness)
    out["witness_form"] = form
    out["witness_gross"] = sum(abs(w) for w in witness) * unit
    for scenario in SCENARIOS:
        f_s = sum(
            witness[i] * witness[k] * (1.0 if i == k else adjust(rho_maturity(GRID[i], GRID[k]), scenario))
            for i in range(5)
            for k in range(5)
        )
        hand = unit * math.sqrt(max(f_s, 0.0))
        assert close(result.scenario(scenario).total, hand, rel=1e-9)
        # The quadratic form itself, which the engine floors away, through the engine's correlation matrix.
        assert close(f_s, float(w_vec @ correlation_matrix(RiskClass.FX, V, "EURUSD", fx_keys, scenario) @ w_vec), rel=1e-12, abs_tol=1e-12)
        out[f"witness_{scenario.value}"] = hand
        out[f"witness_form_{scenario.value}"] = f_s
    print(
        f"   witness (-2, +1, +2, +1, -2) x 1,000,000 of FX vega on one pair:"
        f" quadratic form {form:.4f}, gross {money(out['witness_gross'])}"
    )
    print(
        f"   its vega capital: medium {money(out['witness_medium'])}, high {money(out['witness_high'])}, low {money(out['witness_low'])}"
        f" (forms {out['witness_form_medium']:.4f}, {out['witness_form_high']:.4f}, {out['witness_form_low']:.4f})"
    )
    for scenario in (Scenario.HIGH, Scenario.LOW):
        single = np.array([[1.0 if a == b else adjust(rho_maturity(a, b), scenario) for b in GRID] for a in GRID])
        girr = correlation_matrix(RiskClass.GIRR, V, "USD", keys, scenario)
        out[f"{scenario.value}_single_min"] = float(single.min())
        out[f"{scenario.value}_girr_min"] = float(girr.min())
        out[f"{scenario.value}_girr_eig"] = float(np.linalg.eigvalsh(girr)[0])
        print(
            f"   {scenario.value:6s}: lowest single-name entry {single.min() * 100:6.2f}%, lowest GIRR entry {girr.min() * 100:6.2f}%,"
            f" smallest GIRR eigenvalue {out[f'{scenario.value}_girr_eig']:.6f}"
        )
    # Every entry of the 5 x 5 matrix is at least 80%, so 1.25 x rho is capped at 100% everywhere.
    assert lowest > 0.80 and out["high_single_min"] == 1.0
    assert close(out["high_girr_min"], 1.25 * lowest * lowest, rel=1e-12)
    assert close(out["low_single_min"], 2.0 * lowest - 1.0, rel=1e-12)
    assert close(out["low_girr_min"], 0.75 * lowest * lowest, rel=1e-12)  # 68.39% is below 80%, so the 0.75 branch applies
    return out


# ---------------------------------------------------------------------------
# 5. Mapping a volatility surface to the vertices (footnote 3 to MAR21.8, footnote 8 to MAR21.25)
# ---------------------------------------------------------------------------


def vertex_weights(t: float) -> dict[float, float]:
    """Linear interpolation weights of a maturity on the vega grid, flat outside it (a convention, see the note)."""
    if t <= GRID[0]:
        return {GRID[0]: 1.0}
    if t >= GRID[-1]:
        return {GRID[-1]: 1.0}
    for lo, hi in zip(GRID, GRID[1:], strict=False):
        if lo <= t <= hi:
            w_hi = (t - lo) / (hi - lo)
            return {lo: 1.0 - w_hi, hi: w_hi} if 0.0 < w_hi < 1.0 else ({hi: 1.0} if w_hi == 1.0 else {lo: 1.0})
    raise AssertionError("unreachable")


def map_swaption(expiry: float, tenor: float, s: float) -> dict[tuple[float, float], float]:
    return {(o, u): s * wo * wu for o, wo in vertex_weights(expiry).items() for u, wu in vertex_weights(tenor).items()}


def mapping() -> dict[str, object]:
    print("\n5. Mapping to the prescribed vertices by linear interpolation")
    cases = {"2y": 2.0, "4y": 4.0, "7y": 7.0, "3m": 0.25, "15y": 15.0}
    out: dict[str, object] = {}
    for name, t in cases.items():
        w = vertex_weights(t)
        assert close(sum(w.values()), 1.0, rel=1e-12)
        if GRID[0] <= t <= GRID[-1]:
            assert close(sum(v * x for v, x in w.items()), t, rel=1e-12)  # the weights reproduce the maturity
        out[name] = w
        print(f"   {name:>4s} -> " + ", ".join(f"{v:g}y: {x:.3f}" for v, x in w.items()))
    cube = map_swaption(2.0, 7.0, 800_000.0)
    assert close(sum(cube.values()), 800_000.0, rel=1e-12)
    expected = {(1.0, 5.0): 240_000.0, (1.0, 10.0): 160_000.0, (3.0, 5.0): 240_000.0, (3.0, 10.0): 160_000.0}
    assert all(close(cube[k], v) for k, v in expected.items()) and len(cube) == 4
    out["cube_2y7y"] = cube
    print("   a 2y into 7y swaption with s = 800,000 -> " + ", ".join(f"{o:g}y x {u:g}y: {money(x)}" for (o, u), x in cube.items()))
    return out


# ---------------------------------------------------------------------------
# 6. The smile is not a risk factor: a risk reversal
# ---------------------------------------------------------------------------


def smile() -> dict[str, float]:
    print("\n6. A one-year risk reversal on one equity (hypothetical skew): long 110 calls, short 90 puts")
    spot, t, r, q = 100.0, 1.0, 0.03, 0.01
    vol_call, vol_put = 0.22, 0.28
    s_call_unit = bs_vega(spot, 110.0, t, vol_call, r, q) * vol_call
    s_put_unit = bs_vega(spot, 90.0, t, vol_put, r, q) * vol_put
    n_call = 100_000.0
    n_put = n_call * s_call_unit / s_put_unit  # sized so that the net regulatory vega is zero
    s_call, s_put = n_call * s_call_unit, -n_put * s_put_unit
    assert close(s_call + s_put, 0.0, abs_tol=1e-6)
    book = [
        Sensitivity("EQD", "RR-CALL", RiskClass.EQUITY, V, "8", "XYZ", "1", "", s_call),
        Sensitivity("EQD", "RR-PUT", RiskClass.EQUITY, V, "8", "XYZ", "1", "", s_put),
    ]
    capital = sbm_capital(book, CONFIG).capital
    assert capital < 1e-6
    gross = P.vega_risk_weight(RiskClass.EQUITY, "8") * (abs(s_call) + abs(s_put))

    def value(dv_call: float, dv_put: float) -> float:
        return n_call * bs_price(spot, 110.0, t, vol_call + dv_call, r, q) - n_put * bs_price(
            spot, 90.0, t, vol_put + dv_put, r, q, call=False
        )

    base = value(0.0, 0.0)
    parallel = value(0.25 * vol_call, 0.25 * vol_put) - base  # every volatility up 25% in relative terms
    steepen = value(-0.02, 0.02) - base  # put volatility up 2 points, call volatility down 2 points
    # Independent first-order estimates: a relative move m costs m x (s_call + s_put) = 0; the twist costs
    # -0.02 x vega_call - 0.02 x |vega_put|.
    twist_estimate = -0.02 * s_call / vol_call + 0.02 * s_put / vol_put
    assert abs(parallel) < 0.02 * abs(steepen) + 0.02 * gross
    assert close(steepen, twist_estimate, rel=2e-2)
    # Exact second route for the two P&L numbers: every price by numerical integration of the payoff.

    def value_int(dv_call: float, dv_put: float) -> float:
        return n_call * bs_by_integration(spot, 110.0, t, vol_call + dv_call, r, q) - n_put * bs_by_integration(
            spot, 90.0, t, vol_put + dv_put, r, q, call=False
        )

    base_int = value_int(0.0, 0.0)
    assert close(parallel, value_int(0.25 * vol_call, 0.25 * vol_put) - base_int, rel=0.0, abs_tol=1e-3)
    assert close(steepen, value_int(-0.02, 0.02) - base_int, rel=0.0, abs_tol=1e-3)
    # s(call) and s(put) by central differences of the price instead of the analytic vega; s(put) fixes n_put and gross.
    hv = 1e-5
    fd_vega = (bs_price(spot, 110.0, t, vol_call + hv, r, q) - bs_price(spot, 110.0, t, vol_call - hv, r, q)) / (2.0 * hv)
    assert close(s_call, n_call * fd_vega * vol_call, rel=1e-8)
    fd_vega_put = (bs_price(spot, 90.0, t, vol_put + hv, r, q, call=False) - bs_price(spot, 90.0, t, vol_put - hv, r, q, call=False)) / (
        2.0 * hv
    )
    assert close(n_put, s_call / (fd_vega_put * vol_put), rel=1e-8)
    print(f"   puts sold per 100,000 calls bought  {money(n_put)}")
    print(f"   s(call) {money(s_call)}, s(put) {money(s_put)}, net 0 -> vega capital {capital:,.0f}")
    print(f"   weighted gross vega if the two strikes did not net  {money(gross)}")
    print(f"   P&L of +25% relative on both volatilities  {money(parallel)}")
    print(f"   P&L of a 2-point skew steepening           {money(steepen)}   (first-order estimate {money(twist_estimate)})")
    return {"n_put": n_put, "s_call": s_call, "s_put": s_put, "gross": gross, "parallel": parallel, "steepen": steepen}


# ---------------------------------------------------------------------------
# 7. A swaption cube: GIRR vega by hand and by engine
# ---------------------------------------------------------------------------


def loops_vega(
    buckets: dict[str, dict[tuple, float]], rho, gamma: float, scenario: Scenario
) -> tuple[float, dict[str, tuple[float, float]]]:
    """MAR21.4(4) and (5) with explicit loops. `buckets` maps bucket -> {factor: weighted sensitivity}."""
    kb, sb = {}, {}
    for b, factors in buckets.items():
        total = 0.0
        for fk, wk in factors.items():
            for fl, wl in factors.items():
                total += wk * wl * (1.0 if fk == fl else adjust(rho(fk, fl), scenario))
        kb[b], sb[b] = math.sqrt(max(total, 0.0)), sum(factors.values())
    arg = sum(k * k for k in kb.values())
    names = list(buckets)
    for b in names:
        for c in names:
            if b != c:
                arg += adjust(gamma, scenario) * sb[b] * sb[c]
    assert arg >= 0.0  # the alternative specification is not needed in these examples
    return math.sqrt(arg), {b: (kb[b], sb[b]) for b in names}


def swaption_cube() -> dict[str, object]:
    print("\n7. A swaption and cap book (hypothetical), s = vega x implied volatility in USD")
    trades = (
        ("USD", "long 1y x 10y payer", 1.0, 10.0, 2_000_000.0),
        ("USD", "short 5y x 5y straddle", 5.0, 5.0, -1_500_000.0),
        ("USD", "long 2y x 7y receiver", 2.0, 7.0, 800_000.0),
        ("USD", "short 10y x 10y payer", 10.0, 10.0, -1_000_000.0),
        ("USD", "long 3y caplet strip on 3m", 3.0, 0.25, 500_000.0),
        ("EUR", "long 5y x 10y payer", 5.0, 10.0, 1_200_000.0),
    )
    net: dict[str, dict[tuple[float, float], float]] = {"USD": {}, "EUR": {}}
    book = []
    for i, (ccy, name, expiry, tenor, s) in enumerate(trades):
        for (o, u), amount in map_swaption(expiry, tenor, s).items():
            net[ccy][(o, u)] = net[ccy].get((o, u), 0.0) + amount
            book.append(Sensitivity("RATES-OPT", f"SWPN-{i}", RiskClass.GIRR, V, ccy, ccy, f"{o:g}", f"{u:g}", amount))
        print(f"   {ccy} {name:28s} {expiry:>4g}y x {tenor:>5g}y  {money(s):>12s}")
    print("   net USD vertices: " + ", ".join(f"{o:g}x{u:g}: {money(x)}" for (o, u), x in sorted(net["USD"].items())))

    def rho(k: tuple[float, float], l: tuple[float, float]) -> float:  # noqa: E741
        return min(rho_maturity(k[0], l[0]) * rho_maturity(k[1], l[1]), 1.0)

    result = sbm_capital(book, CONFIG)
    out: dict[str, object] = {"vertices_usd": len(net["USD"])}
    for scenario in SCENARIOS:
        hand, per_bucket = loops_vega(net, rho, 0.5, scenario)  # GIRR risk weight is 100%, gamma is 50% (MAR21.50, MAR21.95)
        m = result.scenario(scenario).get(RiskClass.GIRR, V)
        assert close(m.capital, hand, rel=1e-10)
        for ccy in ("USD", "EUR"):
            assert close(m.bucket(ccy).kb, per_bucket[ccy][0], rel=1e-10)
            assert close(m.bucket(ccy).sb, per_bucket[ccy][1], rel=1e-10)
        out[scenario.value] = hand
        out[f"{scenario.value}_kb_usd"] = per_bucket["USD"][0]
        # The engine nets the eleven mapped records itself (MAR21.4(2)); its net vertices must equal the hand netting.
        engine_net = {(float(f.label1), float(f.label2)): f.sensitivity for f in m.bucket("USD").factors}
        assert engine_net.keys() == net["USD"].keys()
        assert all(close(engine_net[k], v, rel=1e-12) for k, v in net["USD"].items())
        print(
            f"   {scenario.value:6s}: K(USD) {money(per_bucket['USD'][0]):>11s}  K(EUR) {money(per_bucket['EUR'][0]):>11s}"
            f"  GIRR vega {money(hand):>11s}"
        )
    out["s_usd"] = sum(net["USD"].values())
    out["gross_usd"] = sum(abs(x) for x in net["USD"].values())
    for (o, u), val in net["USD"].items():
        out[f"usd_{o:g}x{u:g}"] = val
    out["binding"] = result.binding.value
    assert result.binding is max(SCENARIOS, key=lambda s: out[s.value])
    print(f"   S(USD) {money(out['s_usd'])}, gross {money(out['gross_usd'])}; binding scenario: {result.binding.value}")
    return out


# ---------------------------------------------------------------------------
# 8. An equity vega book across a large-cap and a small-cap bucket
# ---------------------------------------------------------------------------


def equity_book() -> dict[str, float]:
    print("\n8. Equity vega: bucket 8 (large cap, 20-day horizon) and bucket 9 (small cap, 60-day horizon)")
    positions = (
        ("8", "ALPHA", 1.0, 1_000_000.0),
        ("8", "ALPHA", 3.0, -600_000.0),
        ("8", "BETA", 1.0, -500_000.0),
        ("9", "GAMMA", 0.5, 400_000.0),
    )
    rw = {"8": 0.55 * math.sqrt(2.0), "9": 1.0}  # 55% x sqrt(20/10), and the 100% cap for the 60-day horizon
    delta_rho = {"8": 0.25, "9": 0.075}  # MAR21.78: rho between two names of bucket 8 and of bucket 9
    weighted: dict[str, dict[tuple[str, float], float]] = {"8": {}, "9": {}}
    book = []
    for i, (bucket, name, maturity, s) in enumerate(positions):
        weighted[bucket][(name, maturity)] = rw[bucket] * s
        book.append(Sensitivity("EQD", f"OPT-{i}", RiskClass.EQUITY, V, bucket, name, f"{maturity:g}", "", s))
        print(f"   bucket {bucket} {name:6s} {maturity:>4g}y  s = {money(s):>10s}  WS = {money(rw[bucket] * s):>10s}")

    def make_rho(bucket: str):
        def rho(k: tuple[str, float], l: tuple[str, float]) -> float:  # noqa: E741
            name = 1.0 if k[0] == l[0] else delta_rho[bucket]
            return min(name * rho_maturity(k[1], l[1]), 1.0)  # MAR21.94

        return rho

    result = sbm_capital(book, CONFIG)
    out: dict[str, float] = {}
    for scenario in SCENARIOS:
        kb, sb = {}, {}
        for bucket, factors in weighted.items():
            total = 0.0
            rho = make_rho(bucket)
            for fk, wk in factors.items():
                for fl, wl in factors.items():
                    total += wk * wl * (1.0 if fk == fl else adjust(rho(fk, fl), scenario))
            kb[bucket], sb[bucket] = math.sqrt(total), sum(factors.values())
        hand = math.sqrt(kb["8"] ** 2 + kb["9"] ** 2 + 2.0 * adjust(0.15, scenario) * sb["8"] * sb["9"])  # MAR21.80: gamma 15%
        m = result.scenario(scenario).get(RiskClass.EQUITY, V)
        assert close(m.capital, hand, rel=1e-10) and close(m.bucket("8").kb, kb["8"], rel=1e-10)
        out[scenario.value] = hand
        out[f"{scenario.value}_k8"] = kb["8"]
        print(f"   {scenario.value:6s}: K(8) {money(kb['8']):>9s}  K(9) {money(kb['9']):>9s}  equity vega {money(hand):>9s}")
    out["ws_alpha_1y"] = weighted["8"][("ALPHA", 1.0)]
    out["ws_alpha_3y"] = weighted["8"][("ALPHA", 3.0)]
    out["ws_beta_1y"] = weighted["8"][("BETA", 1.0)]
    out["rho_alpha_1y_3y"] = rho_maturity(1.0, 3.0)
    out["rho_alpha3_beta1"] = 0.25 * rho_maturity(1.0, 3.0)
    assert result.binding is Scenario.LOW
    print(
        f"   rho(ALPHA 1y, ALPHA 3y) {out['rho_alpha_1y_3y'] * 100:.2f}%,"
        f" rho(ALPHA 3y, BETA 1y) {out['rho_alpha3_beta1'] * 100:.2f}%; binding: low"
    )
    return out


# ---------------------------------------------------------------------------
# 9. An instrument with no implied volatility of its own: a forward-start option
# ---------------------------------------------------------------------------


def forward_start() -> dict[str, float]:
    print("\n9. A forward-start call (strike set at-the-money in 1 year, expiry in 3 years; hypothetical)")
    notional, r, q = 10_000_000.0, 0.03, 0.01
    t1, t2, vol1, vol2 = 1.0, 3.0, 0.24, 0.26

    def forward_vol(v1: float, v2: float) -> float:
        return math.sqrt((v2 * v2 * t2 - v1 * v1 * t1) / (t2 - t1))

    def value(v1: float, v2: float) -> float:
        # Homogeneity of Black-Scholes: the option is worth exp(-q t1) x (a unit at-the-money call of maturity t2 - t1).
        unit = bs_price(1.0, 1.0, t2 - t1, forward_vol(v1, v2), r, q)
        return notional * math.exp(-q * t1) * unit

    vf = forward_vol(vol1, vol2)
    assert close(vf * vf, 0.0726, rel=1e-12)  # forward variance (0.0676 x 3 - 0.0576 x 1) / 2, done by hand
    h = 1e-6
    d1 = (value(vol1 + h, vol2) - value(vol1 - h, vol2)) / (2 * h)
    d2 = (value(vol1, vol2 + h) - value(vol1, vol2 - h)) / (2 * h)
    s1, s2 = d1 * vol1, d2 * vol2
    # Independent route: chain rule through the forward variance,
    # d(vf)/d(v1) = -v1 t1 / (vf (t2 - t1)) and d(vf)/d(v2) = v2 t2 / (vf (t2 - t1)).
    vega_f = notional * math.exp(-q * t1) * bs_vega(1.0, 1.0, t2 - t1, vf, r, q)
    assert close(s1, vega_f * (-vol1 * t1 / (vf * (t2 - t1))) * vol1, rel=1e-7)
    assert close(s2, vega_f * (vol2 * t2 / (vf * (t2 - t1))) * vol2, rel=1e-7)
    # The forward volatility is homogeneous of degree one in (v1, v2), so the two sensitivities sum to vega_f x vf.
    assert close(s1 + s2, vega_f * vf, rel=1e-7)
    rw = 0.55 * math.sqrt(2.0)
    rho = rho_maturity(1.0, 3.0)
    book = [
        Sensitivity("EQD", "FWD-START", RiskClass.EQUITY, V, "8", "XYZ", "1", "", s1),
        Sensitivity("EQD", "FWD-START", RiskClass.EQUITY, V, "8", "XYZ", "3", "", s2),
    ]
    result = sbm_capital(book, CONFIG)
    out = {"vf": vf, "s1": s1, "s2": s2, "sum": s1 + s2}
    for scenario in SCENARIOS:
        hand = rw * math.sqrt(s1 * s1 + s2 * s2 + 2.0 * adjust(rho, scenario) * s1 * s2)
        assert close(result.scenario(scenario).total, hand, rel=1e-10)
        out[scenario.value] = hand
    naive = rw * (s1 + s2)  # the whole vega placed on one vertex
    out["naive"] = naive
    assert close(out["high"], naive, rel=1e-10)  # rho is capped at 100% under high correlations
    print(f"   forward volatility {vf * 100:.3f}%")
    print(f"   s(1y) {money(s1)}, s(3y) {money(s2)}, sum {money(s1 + s2)} = forward vega x forward volatility")
    print(f"   vega capital: medium {money(out['medium'])}, high {money(out['high'])}, low {money(out['low'])}")
    print(f"   the whole vega on one vertex would give {money(naive)}")
    return out


# ---------------------------------------------------------------------------
# Numbers quoted in the note
# ---------------------------------------------------------------------------

QUOTED = {
    "definition": {"vega": 3_867_600, "vega_per_pt": 38_676, "s": 966_900, "s_bump": 966_713, "gap_pct": -0.0194,
                   "ws": 752_072, "shock_pts": 19.45},
    "normal": {"atm_vol_n_bp": 117.79, "otm_vol_n_bp": 145.25, "atm_ratio": 0.96306, "otm_ratio": 0.96311,
               "leading": 0.9625, "one_year": 0.9925},
    "rw_uncapped": {"GIRR": 134.72, "CSR (all three)": 190.53, "Equity large cap and indices": 77.78, "Commodity": 190.53, "FX": 110.00},
    "lh_cap": 33.06,
    "corr_pct": {
        "lowest": 82.70, "girr_lowest": 68.39, "high_girr_min": 85.48, "low_single_min": 65.39, "low_girr_min": 51.29,
        "m_0.5_1": 99.00, "m_0.5_3": 95.12, "m_0.5_5": 91.39, "m_0.5_10": 82.70, "m_1_3": 98.02,
        "m_1_5": 96.08, "m_1_10": 91.39, "m_3_5": 99.34, "m_3_10": 97.69, "m_5_10": 99.00,
    },
    "corr_eig": {"eig_5": -0.018243, "eig_25": -0.087575, "high_girr_eig": -0.181662, "low_girr_eig": -0.171435},
    "witness": {"witness_form": -0.2257, "witness_form_high": 0.0, "witness_form_low": -0.4514, "witness_gross": 8_000_000,
                "witness_medium": 0, "witness_high": 0, "witness_low": 0},
    "smile": {"n_put": 90_897, "s_call": 845_804, "gross": 1_315_763, "parallel": -1_573, "steepen": -137_260},
    "cube": {"medium": 1_888_405, "high": 1_811_077, "low": 1_962_689, "medium_kb_usd": 1_079_849, "high_kb_usd": 800_000,
             "low_kb_usd": 1_300_827, "s_usd": 800_000, "gross_usd": 5_800_000, "usd_1x5": 240_000, "usd_1x10": 2_160_000,
             "usd_3x0.5": 500_000, "usd_3x5": 240_000, "usd_3x10": 160_000, "usd_5x5": -1_500_000, "usd_10x10": -1_000_000},
    "equity": {"medium": 592_279, "high": 564_368, "low": 618_933, "medium_k8": 447_358,
               "ws_alpha_1y": 777_817, "ws_alpha_3y": -466_690, "ws_beta_1y": -388_909},
    "equity_corr_pct": {"rho_alpha_1y_3y": 98.02, "rho_alpha3_beta1": 24.50},
    "fwd": {"s1": -560_221, "s2": 1_972_444, "sum": 1_412_223, "medium": 1_110_438, "high": 1_098_452, "low": 1_122_296},
    "fwd_vol_pct": 26.944,
}  # fmt: skip


def assert_quoted(d, n, rw, c, sm, cube, eq, fwd) -> None:
    q = QUOTED
    for k in ("vega", "vega_per_pt", "s", "s_bump", "ws"):
        assert round(d[k]) == q["definition"][k], (k, d[k])
    assert round(d["gap_pct"], 4) == q["definition"]["gap_pct"] and round(d["shock_pts"], 2) == q["definition"]["shock_pts"]
    for k, v in q["normal"].items():
        assert round(n[k], 2 if k.endswith("bp") else 5) == v, (k, n[k])
    for k, v in q["rw_uncapped"].items():
        assert round(rw[k] * 100, 2) == v, (k, rw[k])
    assert round(rw["lh_cap"], 2) == q["lh_cap"]
    for k, v in q["corr_pct"].items():
        assert round(c[k] * 100, 2) == v, (k, c[k])
    for k, v in q["corr_eig"].items():
        assert round(c[k], 6) == v, (k, c[k])
    for k, v in q["witness"].items():
        assert round(c[k], 4 if "form" in k else 0) == v, (k, c[k])
    for name, got in (("smile", sm), ("cube", cube), ("equity", eq), ("fwd", fwd)):
        for k, v in q[name].items():
            assert round(got[k]) == v, (name, k, got[k])
    for k, v in q["equity_corr_pct"].items():
        assert round(eq[k] * 100, 2) == v, (k, eq[k])
    assert round(fwd["vf"] * 100, 3) == q["fwd_vol_pct"]


def main() -> None:
    d = definition()
    n = normal_vs_lognormal()
    rw = risk_weights()
    c = correlations()
    mapping()
    sm = smile()
    cube = swaption_cube()
    eq = equity_book()
    fwd = forward_start()
    assert_quoted(d, n, rw, c, sm, cube, eq, fwd)
    print("\nAll note 08 numbers verified.")


if __name__ == "__main__":
    main()
