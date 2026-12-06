"""Note 04: regulatory sensitivities (MAR21.8 to MAR21.25) computed two ways, then shipped as a CRIF file.

Every sensitivity is produced by the prescribed bump-and-revalue definition and checked against an
independent route: an analytic Greek, a hand-written adjoint sweep, or a price obtained by numerical
integration of the payoff instead of the closed form. The gap between the bump and the analytic Greek is
itself checked against the second-order term that explains it.

The portfolio, the curve and every market input are hypothetical. Reporting currency: USD.

Run: python 19-FRTB-Mastery/code/frtb_04_sensitivities.py
"""

from __future__ import annotations

import math
import sys
import tempfile
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))

from frtb_engine import crif  # noqa: E402
from frtb_engine.core import RiskClass, RiskMeasure, Scenario, Sensitivity  # noqa: E402
from frtb_engine.sa import params as P  # noqa: E402
from frtb_engine.sa.capital import SaPortfolio  # noqa: E402
from frtb_engine.sa.sbm import SbmConfig, curvature_risk_weight, sbm_capital  # noqa: E402

BP = 0.0001  # MAR21.19, MAR21.20, MAR21.22: 1 basis point in absolute terms
PCT = 0.01  # MAR21.21, MAR21.23, MAR21.24: 1 percentage point in relative terms
D, V, C = RiskMeasure.DELTA, RiskMeasure.VEGA, RiskMeasure.CURVATURE


def close(a: float, b: float, rel: float = 1e-9, abs_tol: float = 1e-6) -> bool:
    return math.isclose(a, b, rel_tol=rel, abs_tol=abs_tol)


def money(x: float) -> str:
    return f"{x:,.0f}"


# ---------------------------------------------------------------------------
# Pricing models (closed form) and their independent counterparts
# ---------------------------------------------------------------------------

GIRR_T = np.array(P.GIRR_TENORS)
ZERO = np.array([0.0430, 0.0425, 0.0410, 0.0390, 0.0385, 0.0390, 0.0405, 0.0415, 0.0420, 0.0420])  # hypothetical USD OIS zero rates
CSR_T = np.array(P.CSR_TENORS)
SPREAD = np.full(5, 0.0120)  # hypothetical flat 120 bp issuer spread
BOND_TIMES = np.array([1.0, 2.0, 3.0, 4.0])
BOND_FLOWS = np.array([4e6, 4e6, 4e6, 104e6])  # 100m face, 4% annual coupon, 4 years


def interp_weights(grid: np.ndarray, t: float) -> np.ndarray:
    """Linear interpolation weights of time t on the tenor grid (flat outside it); footnote 3 to MAR21.8."""
    w = np.zeros(len(grid))
    if t <= grid[0]:
        w[0] = 1.0
    elif t >= grid[-1]:
        w[-1] = 1.0
    else:
        j = int(np.searchsorted(grid, t))
        w[j - 1] = (grid[j] - t) / (grid[j] - grid[j - 1])
        w[j] = 1.0 - w[j - 1]
    return w


W_R = np.array([interp_weights(GIRR_T, t) for t in BOND_TIMES])  # cash flow x GIRR tenor
W_S = np.array([interp_weights(CSR_T, t) for t in BOND_TIMES])  # cash flow x CSR tenor


def bond_value(zero: np.ndarray, spread: np.ndarray) -> float:
    """PV of the bond: each flow discounted at exp(-(r(t) + cs(t)) t), continuous compounding."""
    rate = W_R @ zero + W_S @ spread
    return float(BOND_FLOWS @ np.exp(-rate * BOND_TIMES))


def bond_value_loops(zero: list[float], spread: list[float]) -> float:
    """The same bond priced flow by flow in plain Python: an independent code path for the revaluations."""
    total = 0.0
    for i, t in enumerate(BOND_TIMES):
        r = sum(W_R[i][k] * zero[k] for k in range(len(zero)))
        s = sum(W_S[i][k] * spread[k] for k in range(len(spread)))
        total += BOND_FLOWS[i] * math.exp(-(r + s) * t)
    return total


def bond_adjoint(zero: np.ndarray, spread: np.ndarray) -> tuple[float, np.ndarray, np.ndarray]:
    """Value and all tenor sensitivities in one forward and one backward sweep (hand-written adjoint).

    Forward:  rate_i = sum_k W_R[i,k] zero_k + sum_k W_S[i,k] spread_k;  df_i = exp(-rate_i t_i);  V = sum_i CF_i df_i.
    Backward: V_bar = 1;  df_bar_i = CF_i;  rate_bar_i = -t_i df_i df_bar_i;  zero_bar = W_R' rate_bar;  spread_bar = W_S' rate_bar.
    """
    rate = W_R @ zero + W_S @ spread
    df = np.exp(-rate * BOND_TIMES)
    value = float(BOND_FLOWS @ df)
    rate_bar = -BOND_TIMES * df * BOND_FLOWS
    return value, W_R.T @ rate_bar, W_S.T @ rate_bar


def norm_cdf(x: float) -> float:
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def norm_pdf(x: float) -> float:
    return math.exp(-0.5 * x * x) / math.sqrt(2.0 * math.pi)


def bs_call(spot: float, strike: float, t: float, vol: float, r: float, q: float) -> float:
    """Black-Scholes call with continuous carry: q is the dividend yield, the equity repo rate or the foreign rate."""
    d1 = (math.log(spot / strike) + (r - q + 0.5 * vol * vol) * t) / (vol * math.sqrt(t))
    return spot * math.exp(-q * t) * norm_cdf(d1) - strike * math.exp(-r * t) * norm_cdf(d1 - vol * math.sqrt(t))


def bs_call_greeks(spot: float, strike: float, t: float, vol: float, r: float, q: float) -> dict[str, float]:
    sq = vol * math.sqrt(t)
    d1 = (math.log(spot / strike) + (r - q + 0.5 * vol * vol) * t) / sq
    d2 = d1 - sq
    carry = math.exp(-q * t)
    return {
        "delta": carry * norm_cdf(d1),
        "gamma": carry * norm_pdf(d1) / (spot * sq),
        "vega": spot * carry * norm_pdf(d1) * math.sqrt(t),
        "volga": spot * carry * norm_pdf(d1) * math.sqrt(t) * d1 * d2 / vol,
        "dq": -t * spot * carry * norm_cdf(d1),
        "d2q": t * t * spot * carry * norm_cdf(d1) + t * math.sqrt(t) * spot * carry * norm_pdf(d1) / vol,
    }


def call_by_integration(spot: float, strike: float, t: float, vol: float, r: float, q: float, n: int = 400_001) -> float:
    """The same price without the closed form: discount the payoff integrated against the lognormal density."""
    z = np.linspace(-12.0, 12.0, n)
    terminal = spot * np.exp((r - q - 0.5 * vol * vol) * t + vol * math.sqrt(t) * z)
    integrand = np.maximum(terminal - strike, 0.0) * np.exp(-0.5 * z * z) / math.sqrt(2.0 * math.pi)
    dz = z[1] - z[0]
    return math.exp(-r * t) * float((integrand[:-1] + integrand[1:]).sum() * 0.5 * dz)


# ---------------------------------------------------------------------------
# 1. GIRR delta: PV01 per tenor (MAR21.19)
# ---------------------------------------------------------------------------


def girr_delta() -> dict[str, object]:
    print("[1] GIRR delta (MAR21.19): 100m 4-year 4% annual bond, risk-free curve only (spread handled in [2])")
    base = bond_value(ZERO, SPREAD)
    assert close(base, bond_value_loops(list(ZERO), list(SPREAD)), rel=1e-12)
    bump = np.zeros(10)
    valuations = 1
    for k in range(10):
        shifted = ZERO.copy()
        shifted[k] += BP
        bump[k] = (bond_value(shifted, SPREAD) - base) / BP  # s_k = (V(r_t + 0.0001) - V(r_t)) / 0.0001
        valuations += 1
    analytic = -(W_R * (BOND_FLOWS * BOND_TIMES * np.exp(-(W_R @ ZERO + W_S @ SPREAD) * BOND_TIMES))[:, None]).sum(axis=0)
    value_adj, adjoint, _ = bond_adjoint(ZERO, SPREAD)
    assert close(value_adj, base, rel=1e-14)
    # Independent route 1: the adjoint sweep reproduces the analytic derivative to machine precision.
    assert np.allclose(adjoint, analytic, rtol=1e-12, atol=1e-6)
    # Independent route 2: the bump differs from the derivative by the convexity term 0.5 V'' h, computed separately.
    df = np.exp(-(W_R @ ZERO + W_S @ SPREAD) * BOND_TIMES)
    second = (W_R**2 * (BOND_FLOWS * BOND_TIMES**2 * df)[:, None]).sum(axis=0)
    assert np.allclose(bump - analytic, 0.5 * second * BP, rtol=1e-3, atol=1e-3)
    print(f"  V = {money(base)}; {valuations} valuations for bump-and-revalue, 1 forward + 1 backward sweep for the adjoint")
    print("  tenor   s_k (bump)        s_k (adjoint)     PV01 per bp")
    for k, t in enumerate(GIRR_T):
        if bump[k] != 0.0:
            print(f"  {t:>5g}  {money(bump[k]):>15}  {money(adjoint[k]):>15}  {money(bump[k] * BP):>10}")
    rel_gap = float(np.abs(bump - analytic).max() / np.abs(analytic).max())
    print(f"  largest bump-vs-analytic gap: {rel_gap:.2e} of the largest sensitivity (the convexity term 0.5 V'' x 1bp)")
    parallel = (bond_value(ZERO + BP, SPREAD) - base) / BP
    print(f"  sum of tenor sensitivities {money(bump.sum())} vs one parallel bump {money(parallel)}")
    assert close(bump.sum(), parallel, rel=1e-3)
    # The parallel bump carries the full parallel convexity (cross terms between tenors included), the tenor bumps only the diagonal.
    assert close(parallel - float(analytic.sum()), 0.5 * float(BOND_FLOWS @ (BOND_TIMES**2 * df)) * BP, rel=1e-3)
    assert parallel > bump.sum() > float(analytic.sum())
    assert set(np.nonzero(bump)[0]) == {2, 3, 4, 5}  # 1y, 2y, 3y and 5y: the 4y flow splits evenly between 3y and 5y
    assert rel_gap < 5e-4
    return {"value": base, "bump": bump, "adjoint": adjoint, "parallel": parallel, "valuations": valuations, "rel_gap": rel_gap}


# ---------------------------------------------------------------------------
# 2. CSR delta: CS01 per tenor (MAR21.20)
# ---------------------------------------------------------------------------


def csr_delta(girr: dict[str, object]) -> dict[str, object]:
    print("\n[2] CSR delta (MAR21.20): the same bond, issuer spread curve on the CSR tenors")
    base = bond_value(ZERO, SPREAD)
    bump = np.zeros(5)
    for k in range(5):
        shifted = SPREAD.copy()
        shifted[k] += BP
        bump[k] = (bond_value_loops(list(ZERO), list(shifted)) - base) / BP
    _, _, adjoint = bond_adjoint(ZERO, SPREAD)
    assert np.allclose(bump, adjoint, rtol=1e-3, atol=1.0)
    for k, t in enumerate(CSR_T):
        print(f"  {t:>5g}y  s_k = {money(bump[k]):>15}  CS01 per bp = {money(bump[k] * BP):>9}")
    # A fixed-rate bond discounts at r + cs, so a parallel move in either curve is the same move: total CS01 = total PV01.
    girr_total = float(np.sum(girr["adjoint"]))  # type: ignore[arg-type]
    print(f"  total CS01 sensitivity {money(adjoint.sum())} = total PV01 sensitivity {money(girr_total)}")
    assert close(float(adjoint.sum()), girr_total, rel=1e-12)
    # The bumped ladders do not share that total: each carries the diagonal convexity of its own tenor mapping.
    girr_bump_total = float(np.sum(girr["bump"]))  # type: ignore[arg-type]
    assert bump.sum() > girr_total and girr_bump_total > girr_total and abs(bump.sum() - girr_bump_total) > 1.0
    assert bump[0] == 0.0 and bump[4] == 0.0  # no flow maps to 0.5y or 10y
    return {"bump": bump, "adjoint": adjoint}


# ---------------------------------------------------------------------------
# 3. Equity: delta, repo delta, vega and curvature of a short call (MAR21.21, MAR21.22, MAR21.25, MAR21.5)
# ---------------------------------------------------------------------------

EQ = {"spot": 100.0, "strike": 100.0, "t": 1.0, "vol": 0.30, "r": 0.04, "q": 0.005}  # q is the equity repo rate
EQ_QTY = -100_000.0  # short 100,000 one-year at-the-money calls on TECHA (bucket 8)


def equity() -> dict[str, float]:
    print("\n[3] Equity (bucket 8, large cap advanced economy): short 100,000 1y ATM calls, S 100, vol 30%, r 4%, repo 0.5%")
    args = (EQ["strike"], EQ["t"], EQ["vol"], EQ["r"], EQ["q"])
    s0 = EQ["spot"]
    price = bs_call(s0, *args)
    assert close(price, call_by_integration(s0, *args), rel=1e-7)
    g = bs_call_greeks(s0, *args)
    value = EQ_QTY * price
    # Delta: 1% relative bump of the spot, divided by 0.01 (MAR21.21).
    delta = EQ_QTY * (bs_call(1.01 * s0, *args) - price) / PCT
    delta_analytic = EQ_QTY * g["delta"] * s0
    assert close(delta - delta_analytic, EQ_QTY * 0.5 * g["gamma"] * s0 * s0 * PCT, rel=2e-2)  # gap = 0.5 Gamma S^2 x 1%
    # Repo delta: 1 bp absolute parallel shift of the repo curve, divided by 0.0001 (MAR21.22).
    repo = EQ_QTY * (bs_call(s0, EQ["strike"], EQ["t"], EQ["vol"], EQ["r"], EQ["q"] + BP) - price) / BP
    repo_analytic = EQ_QTY * g["dq"]
    assert close(repo - repo_analytic, EQ_QTY * 0.5 * g["d2q"] * BP, rel=2e-2)
    # Vega: vega x implied volatility (MAR21.25); vega by a 1 vol point bump, and analytically.
    vega_bump = EQ_QTY * (bs_call(s0, EQ["strike"], EQ["t"], EQ["vol"] + 0.01, EQ["r"], EQ["q"]) - price) / 0.01
    vega_sens = vega_bump * EQ["vol"]
    vega_analytic = EQ_QTY * g["vega"] * EQ["vol"]
    # Gap = 0.5 volga x 1 vol point; at the money volga is close to zero, so the residual is third order: allow 1e-4 of vega.
    assert abs(vega_bump - EQ_QTY * g["vega"] - EQ_QTY * 0.5 * g["volga"] * 0.01) < 1e-4 * abs(EQ_QTY * g["vega"])
    # Curvature: shock the spot by the delta risk weight of the bucket, remove the delta term (MAR21.5(2), MAR21.98).
    rw = curvature_risk_weight(RiskClass.EQUITY, "8")
    up = EQ_QTY * call_by_integration(s0 * (1.0 + rw), *args)  # shocked prices from the integration pricer
    down = EQ_QTY * call_by_integration(s0 * (1.0 - rw), *args)
    cvr_up = -(up - value - rw * delta)
    cvr_down = -(down - value + rw * delta)
    cvr_up_cf = -(EQ_QTY * bs_call(s0 * (1.0 + rw), *args) - value - rw * delta)  # closed form route
    cvr_down_cf = -(EQ_QTY * bs_call(s0 * (1.0 - rw), *args) - value + rw * delta)
    assert close(cvr_up, cvr_up_cf, rel=1e-5, abs_tol=1.0) and close(cvr_down, cvr_down_cf, rel=1e-5, abs_tol=1.0)
    gamma_approx = -EQ_QTY * 0.5 * g["gamma"] * (rw * s0) ** 2
    # Independent route to the gamma in that estimate: a central second difference of the price, h = 0.01.
    gamma_fd = (bs_call(s0 + 0.01, *args) - 2.0 * price + bs_call(s0 - 0.01, *args)) / 0.01**2
    assert close(gamma_fd, g["gamma"], rel=1e-6) and round(-EQ_QTY * 0.5 * gamma_fd * (rw * s0) ** 2) == round(gamma_approx)
    print(f"  price {price:.4f}; position value {money(value)}")
    print(f"  delta   s = {money(delta)} (bump)   {money(delta_analytic)} (Delta x S x quantity); gap {delta / delta_analytic - 1.0:+.3%}")
    print(f"  repo    s = {money(repo)} (bump)   {money(repo_analytic)} (analytic)")
    print(f"  vega    s = vega x sigma = {money(vega_sens)} (1 vol point bump)   {money(vega_analytic)} (analytic)")
    print(
        f"  curvature RW = {rw:.0%}: CVR+ = {money(cvr_up)}, CVR- = {money(cvr_down)}; "
        f"second-order estimate 0.5 Gamma (RW S)^2 = {money(gamma_approx)}"
    )
    assert cvr_up > 0.0 and cvr_down > 0.0  # short gamma loses beyond delta in both directions
    assert cvr_up < gamma_approx < 1.6 * cvr_up  # a 50% shock is far outside the range where a gamma approximation holds
    return {
        "price": price, "value": value, "delta": delta, "delta_analytic": delta_analytic, "repo": repo, "repo_analytic": repo_analytic,
        "vega": vega_sens, "vega_analytic": vega_analytic, "cvr_up": cvr_up, "cvr_down": cvr_down, "gamma_approx": gamma_approx,
        "loss_up": -(up - value), "gain_down": down - value, "delta_term": rw * abs(delta),
    }  # fmt: skip


# ---------------------------------------------------------------------------
# 4. FX delta, including a pair that does not involve the reporting currency (MAR21.14, MAR21.24)
# ---------------------------------------------------------------------------

FX_EURUSD, FX_JPYUSD = 1.08, 1.0 / 150.0  # USD per EUR, USD per JPY
R_USD, R_EUR, R_JPY = 0.042, 0.025, 0.004


def fx() -> dict[str, float]:
    print("\n[4] FX delta (MAR21.24), USD reporting")
    t = 0.5

    def eurusd_forward(x_eur: float) -> float:  # long EUR 10m against USD at 1.10 in six months
        return 10e6 * (x_eur * math.exp(-R_EUR * t) - 1.10 * math.exp(-R_USD * t))

    s_eur = (eurusd_forward(1.01 * FX_EURUSD) - eurusd_forward(FX_EURUSD)) / PCT
    assert close(s_eur, 10e6 * FX_EURUSD * math.exp(-R_EUR * t), rel=1e-9)  # linear: the bump is exact

    def eurjpy_forward(x_eur: float, x_jpy: float) -> float:  # long EUR 10m against JPY at 160 in six months, valued in USD
        return 10e6 * (x_eur * math.exp(-R_EUR * t) - 160.0 * x_jpy * math.exp(-R_JPY * t))

    base = eurjpy_forward(FX_EURUSD, FX_JPYUSD)
    c_eur = (eurjpy_forward(1.01 * FX_EURUSD, FX_JPYUSD) - base) / PCT
    c_jpy = (eurjpy_forward(FX_EURUSD, 1.01 * FX_JPYUSD) - base) / PCT
    assert close(c_eur, 10e6 * FX_EURUSD * math.exp(-R_EUR * t), rel=1e-9)
    assert close(c_jpy, -10e6 * 160.0 * FX_JPYUSD * math.exp(-R_JPY * t), rel=1e-9)
    print(f"  EUR/USD forward: one risk factor, s(EUR) = {money(s_eur)}")
    print(f"  EUR/JPY forward: two risk factors against USD, s(EUR) = {money(c_eur)}, s(JPY) = {money(c_jpy)}; value {money(base)}")
    return {"s_eur": s_eur, "cross_eur": c_eur, "cross_jpy": c_jpy, "cross_value": base}


# ---------------------------------------------------------------------------
# 5. Commodity delta and the zero curvature of a linear instrument (MAR21.23, MAR21.2(4))
# ---------------------------------------------------------------------------


def commodity() -> dict[str, float]:
    print("\n[5] Commodity delta (MAR21.23): long 100,000 bbl WTI one-year forward at 72, forward price 75")
    df = math.exp(-0.0410 * 1.0)

    def value(forward: float) -> float:
        return 100_000.0 * (forward - 72.0) * df

    s = (value(1.01 * 75.0) - value(75.0)) / PCT
    assert close(s, 100_000.0 * 75.0 * df, rel=1e-9)
    rw = curvature_risk_weight(RiskClass.COMMODITY, "2")
    cvr_up = -(value(75.0 * (1.0 + rw)) - value(75.0) - rw * s)
    cvr_down = -(value(75.0 * (1.0 - rw)) - value(75.0) + rw * s)
    print(f"  s = {money(s)}; curvature at RW {rw:.0%}: CVR+ = {cvr_up:.6f}, CVR- = {cvr_down:.6f} (a linear payoff has none)")
    assert abs(cvr_up) < 1e-6 and abs(cvr_down) < 1e-6
    return {"s": s, "cvr_up": cvr_up, "cvr_down": cvr_down}


# ---------------------------------------------------------------------------
# 6. GIRR curvature of the bond: parallel shift by the largest tenor risk weight (MAR21.5, MAR21.99)
# ---------------------------------------------------------------------------


def girr_curvature(girr: dict[str, object], config: SbmConfig) -> dict[str, float]:
    print("\n[6] GIRR curvature (MAR21.99): every tenor shifted by the 0.25y risk weight")
    rw = curvature_risk_weight(RiskClass.GIRR, "USD", config=config)
    assert close(rw, 0.017 / math.sqrt(2.0), rel=1e-15)
    base = float(girr["value"])  # type: ignore[arg-type]
    delta_sum = float(np.sum(girr["bump"]))  # type: ignore[arg-type]  # sum over all tenors of the curve, MAR21.5(2)(f)(ii)
    up = bond_value_loops(list(ZERO + rw), list(SPREAD))
    down = bond_value_loops(list(ZERO - rw), list(SPREAD))
    cvr_up = -(up - base - rw * delta_sum)
    cvr_down = -(down - base + rw * delta_sum)
    df = np.exp(-(W_R @ ZERO + W_S @ SPREAD) * BOND_TIMES)
    convexity = float(BOND_FLOWS @ (BOND_TIMES**2 * df))  # V'' for a parallel shift
    # Independent route: V'' by a central second difference of the loop pricer under a 1 bp parallel shift.
    convexity_fd = (bond_value_loops(list(ZERO + BP), list(SPREAD)) - 2.0 * base + bond_value_loops(list(ZERO - BP), list(SPREAD))) / BP**2
    assert close(convexity_fd, convexity, rel=1e-6) and round(-0.5 * convexity_fd * rw * rw) == round(-0.5 * convexity * rw * rw)
    print(
        f"  RW = 1.7% / sqrt(2) = {rw:.5%}; CVR+ = {money(cvr_up)}, CVR- = "
        f"{money(cvr_down)}; -0.5 V'' RW^2 = {money(-0.5 * convexity * rw * rw)}"
    )
    assert cvr_up < 0.0 and cvr_down < 0.0  # a long bond is long convexity: both shocks beat the delta estimate
    assert close(cvr_up, -0.5 * convexity * rw * rw, rel=3e-2) and close(cvr_down, -0.5 * convexity * rw * rw, rel=3e-2)
    return {"rw": rw, "cvr_up": cvr_up, "cvr_down": cvr_down, "taylor": -0.5 * convexity * rw * rw}


# ---------------------------------------------------------------------------
# 7. Ship it as CRIF and compute SbM capital
# ---------------------------------------------------------------------------


def crif_and_capital(girr, csr, eq, fxs, cty, curv, config: SbmConfig) -> dict[str, float]:
    print("\n[7] The sensitivities as a CRIF-style file, read back and capitalised")
    sens: list[Sensitivity] = []
    for k, t in enumerate(GIRR_T):
        if girr["bump"][k] != 0.0:
            sens.append(Sensitivity("CREDIT", "BOND-XYZ", RiskClass.GIRR, D, "USD", "USD", f"{t:g}", "OIS", float(girr["bump"][k])))
    for k, t in enumerate(CSR_T):
        if csr["bump"][k] != 0.0:
            sens.append(Sensitivity("CREDIT", "BOND-XYZ", RiskClass.CSR_NS, D, "4", "XYZ CORP", f"{t:g}", "BOND", float(csr["bump"][k])))
    sens.append(Sensitivity("CREDIT", "BOND-XYZ", RiskClass.GIRR, C, "USD", "USD", "", "", 0.0, curv["cvr_up"], curv["cvr_down"]))
    sens += [
        Sensitivity("EQD", "TECHA-CALL", RiskClass.EQUITY, D, "8", "TECHA", "", "SPOT", eq["delta"]),
        Sensitivity("EQD", "TECHA-CALL", RiskClass.EQUITY, D, "8", "TECHA", "", "REPO", eq["repo"]),
        Sensitivity("EQD", "TECHA-CALL", RiskClass.EQUITY, V, "8", "TECHA", "1", "", eq["vega"]),
        Sensitivity("EQD", "TECHA-CALL", RiskClass.EQUITY, C, "8", "TECHA", "", "", 0.0, eq["cvr_up"], eq["cvr_down"]),
        Sensitivity("FX", "EURUSD-FWD", RiskClass.FX, D, "EUR", "EUR", "", "", fxs["s_eur"]),
        Sensitivity("FX", "EURJPY-FWD", RiskClass.FX, D, "EUR", "EUR", "", "", fxs["cross_eur"]),
        Sensitivity("FX", "EURJPY-FWD", RiskClass.FX, D, "JPY", "JPY", "", "", fxs["cross_jpy"]),
        Sensitivity("COMM", "WTI-FWD", RiskClass.COMMODITY, D, "2", "WTI", "1", "CUSHING", cty["s"]),
    ]
    portfolio = SaPortfolio(sensitivities=tuple(sens))
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "note04_crif.csv"
        crif.write_crif(path, portfolio)
        lines = path.read_text(encoding="utf-8").splitlines()
        back = crif.read_crif(path, config)
    assert back == portfolio  # lossless round trip
    print(f"  {len(lines) - 1} rows; columns: {lines[0]}")
    for line in (lines[1], lines[8], lines[11]):
        print(f"  {line}")
    result = sbm_capital(back.sensitivities, config)
    medium = result.scenario(Scenario.MEDIUM)
    out: dict[str, float] = {"rows": float(len(lines) - 1)}
    for m in medium.measures:
        out[f"{m.risk_class.value}_{m.measure.value}"] = m.capital
        print(f"  medium  {m.risk_class.value:<10} {m.measure.value:<9} {money(m.capital):>12}")
    for s in result.scenarios:
        out[s.scenario.value] = s.total
        print(f"  scenario {s.scenario.value:<6} total {money(s.total)}")
    print(f"  SbM capital = {money(result.capital)} ({result.binding.value} correlations bind)")
    out["sbm"] = result.capital

    # Independent checks of the single-factor and two-factor pieces, with every parameter typed from MAR21.
    r2 = math.sqrt(2.0)
    assert close(out["COMMODITY_DELTA"], 0.35 * cty["s"], rel=1e-12)  # one factor: K = |RW x s|, bucket 2 at 35%
    assert close(out["EQUITY_VEGA"], 0.55 * r2 * abs(eq["vega"]), rel=1e-12)  # RW = min(55% sqrt(20/10), 1)
    assert close(out["EQUITY_CURVATURE"], max(eq["cvr_up"], eq["cvr_down"], 0.0), rel=1e-12)
    assert out["GIRR_CURVATURE"] == 0.0  # both CVRs negative
    ws_spot, ws_repo = 0.50 * eq["delta"], 0.005 * eq["repo"]  # bucket 8: 50% spot, 0.50% repo; rho = 99.9% for the same issuer
    assert close(out["EQUITY_DELTA"], math.sqrt(ws_spot**2 + ws_repo**2 + 2.0 * 0.999 * ws_spot * ws_repo), rel=1e-12)
    ws_eur = 0.15 / r2 * (fxs["s_eur"] + fxs["cross_eur"])  # netted across the two trades (MAR21.4(2))
    ws_jpy = 0.15 / r2 * fxs["cross_jpy"]
    assert close(out["FX_DELTA"], math.sqrt(ws_eur**2 + ws_jpy**2 + 2.0 * 0.60 * ws_eur * ws_jpy), rel=1e-12)
    rw_girr = np.array([0.016, 0.013, 0.012, 0.011]) / r2  # 1y, 2y, 3y, 5y for a specified currency
    tenors = np.array([1.0, 2.0, 3.0, 5.0])
    ws = rw_girr * np.array(girr["bump"])[[2, 3, 4, 5]]
    rho = np.maximum(np.exp(-0.03 * np.abs(tenors[:, None] - tenors[None, :]) / np.minimum(tenors[:, None], tenors[None, :])), 0.40)
    assert close(out["GIRR_DELTA"], math.sqrt(float(ws @ rho @ ws)), rel=1e-12)
    ws_c = 0.03 * np.array(csr["bump"])[[1, 2, 3]]  # bucket 4 at 3%; tenors 1y, 3y, 5y of one name and one curve: rho = 65%
    rho_c = np.full((3, 3), 0.65) + 0.35 * np.eye(3)
    assert close(out["CSR_NS_DELTA"], math.sqrt(float(ws_c @ rho_c @ ws_c)), rel=1e-12)
    assert close(out["medium"], sum(m.capital for m in medium.measures), rel=1e-12)
    # Independent route to all three scenario totals (MAR21.6, MAR21.7): rebuild every line by hand with the
    # scenario-adjusted correlations. Single-factor lines (commodity delta, equity vega and curvature) and the zero
    # GIRR curvature do not depend on the scenario.

    def adjusted(r: float, scenario: str) -> float:
        return {"medium": r, "high": min(1.25 * r, 1.0), "low": max(2.0 * r - 1.0, 0.75 * r)}[scenario]

    def adjusted_matrix(m: np.ndarray, scenario: str) -> np.ndarray:
        out_m = np.vectorize(lambda r: adjusted(float(r), scenario))(m)
        np.fill_diagonal(out_m, 1.0)
        return out_m

    fixed = 0.35 * cty["s"] + 0.55 * r2 * abs(eq["vega"]) + max(eq["cvr_up"], eq["cvr_down"], 0.0)
    by_hand = {}
    for sc in ("medium", "high", "low"):
        girr_k = math.sqrt(float(ws @ adjusted_matrix(rho, sc) @ ws))
        csr_k = math.sqrt(float(ws_c @ adjusted_matrix(rho_c, sc) @ ws_c))
        eq_k = math.sqrt(ws_spot**2 + ws_repo**2 + 2.0 * adjusted(0.999, sc) * ws_spot * ws_repo)
        fx_arg = ws_eur**2 + ws_jpy**2 + 2.0 * adjusted(0.60, sc) * ws_eur * ws_jpy  # K_b = |WS_b|, S_b = WS_b per currency
        assert fx_arg > 0.0  # no MAR21.4(5)(b) alternative specification needed
        by_hand[sc] = girr_k + csr_k + eq_k + math.sqrt(fx_arg) + fixed
        assert close(out[sc], by_hand[sc], rel=1e-12), (sc, out[sc], by_hand[sc])
    assert close(out["sbm"], max(by_hand.values()), rel=1e-12) and max(by_hand, key=by_hand.get) == "high"
    out["ws_girr_3y"], out["ws_eq_spot"], out["ws_eq_repo"] = float(ws[2]), ws_spot, ws_repo
    out["ws_fx_eur"], out["ws_fx_jpy"] = ws_eur, ws_jpy
    print(f"  WS: GIRR 3y {money(ws[2])}; equity spot {money(ws_spot)}, repo {money(ws_repo)}; FX EUR {money(ws_eur)}, JPY {money(ws_jpy)}")
    return out


# ---------------------------------------------------------------------------
# Numbers quoted in the note
# ---------------------------------------------------------------------------


def assert_quoted(girr, csr, eq, fxs, cty, curv, cap) -> None:
    q = lambda x, digits=0: round(float(x), digits)  # noqa: E731
    assert q(girr["value"]) == QUOTED["bond_value"]
    assert [q(x) for x in np.array(girr["bump"])[[2, 3, 4, 5]]] == QUOTED["girr_sk"]
    assert [q(x * BP) for x in np.array(girr["bump"])[[2, 3, 4, 5]]] == QUOTED["girr_pv01"]
    assert q(np.sum(girr["bump"])) == QUOTED["girr_sum"] and q(girr["parallel"]) == QUOTED["girr_parallel"]
    assert girr["valuations"] == QUOTED["valuations"]
    assert [q(x) for x in np.array(csr["bump"])[[1, 2, 3]]] == QUOTED["csr_sk"]
    assert q(eq["price"], 4) == QUOTED["eq_price"] and q(eq["value"]) == QUOTED["eq_value"]
    assert (q(eq["delta"]), q(eq["delta_analytic"])) == QUOTED["eq_delta"]
    assert (q(eq["repo"]), q(eq["repo_analytic"])) == QUOTED["eq_repo"]
    assert (q(eq["vega"]), q(eq["vega_analytic"])) == QUOTED["eq_vega"]
    assert (q(eq["cvr_up"]), q(eq["cvr_down"]), q(eq["gamma_approx"])) == QUOTED["eq_curv"]
    assert (q(fxs["s_eur"]), q(fxs["cross_eur"]), q(fxs["cross_jpy"])) == QUOTED["fx"]
    assert q(cty["s"]) == QUOTED["cty"]
    assert (q(curv["cvr_up"]), q(curv["cvr_down"])) == QUOTED["girr_curv"]
    assert q(np.sum(girr["adjoint"])) == QUOTED["analytic_total"]
    assert q(girr["rel_gap"] * 1e4, 2) == QUOTED["girr_gap_per_10k"]
    assert q((eq["delta"] / eq["delta_analytic"] - 1.0) * 100.0, 3) == QUOTED["eq_delta_gap_pct"]
    assert (q(eq["loss_up"]), q(eq["gain_down"]), q(eq["delta_term"])) == QUOTED["eq_shock_pnl"]
    assert q(eq["delta_term"] - eq["gain_down"]) == QUOTED["eq_curv"][1] and q(eq["loss_up"] - eq["delta_term"]) == QUOTED["eq_curv"][0]
    assert (q(curv["rw"] * 100.0, 5), q(curv["taylor"])) == QUOTED["girr_curv_rw_taylor"]
    for key, value in QUOTED["capital"].items():
        assert q(cap[key]) == value, (key, cap[key], value)


# Literals exactly as the note quotes them (rounded to the unit unless stated).
QUOTED: dict[str, object] = {
    "bond_value": 95_736_247,
    "girr_sk": [-3_793_330, -7_223_514, -180_080_365, -169_768_897],  # 1y, 2y, 3y, 5y
    "girr_pv01": [-379, -722, -18_008, -16_977],
    "girr_sum": -360_866_106,
    "girr_parallel": -360_832_155,
    "valuations": 11,
    "csr_sk": [-7_405_268, -183_692_302, -169_768_897],  # 1y, 3y, 5y
    "eq_price": 13.4499,
    "eq_value": -1_344_985,
    "eq_delta": (-6_084_632, -6_021_190),
    "eq_repo": (6_020_250, 6_021_190),
    "eq_vega": (-1_149_076, -1_149_260),
    "eq_curv": (1_042_232, 1_707_554, 1_596_194),
    "fx": (10_665_840, 10_665_840, -10_645_355),
    "cty": 7_198_718,
    "girr_curv": (-99_662, -103_756),
    "analytic_total": -360_902_519,  # sum of the adjoint PV01 sensitivities = sum of the CS01 sensitivities
    "girr_gap_per_10k": 1.03,
    "eq_delta_gap_pct": 1.054,
    "eq_shock_pnl": (4_084_548, 1_334_763, 3_042_316),  # loss on +50%, gain on -50%, |RW x s|
    "girr_curv_rw_taylor": (1.20208, -101_690),
    "capital": {
        "rows": 16,
        "GIRR_DELTA": 2_938_973,
        "GIRR_CURVATURE": 0,
        "CSR_NS_DELTA": 9_793_183,
        "EQUITY_DELTA": 3_012_245,
        "EQUITY_VEGA": 893_772,
        "EQUITY_CURVATURE": 1_707_554,
        "COMMODITY_DELTA": 2_519_551,
        "FX_DELTA": 1_824_410,
        "medium": 22_689_689,
        "high": 22_977_188,
        "low": 22_351_366,
        "sbm": 22_977_188,
        "ws_girr_3y": -1_528_033,
        "ws_eq_spot": -3_042_316,
        "ws_eq_repo": 30_101,
        "ws_fx_eur": 2_262_566,
        "ws_fx_jpy": -1_129_110,
    },
}


def main() -> None:
    config = SbmConfig(reporting_currency="USD")  # both sqrt(2) elections on (MAR21.44, MAR21.88)
    girr = girr_delta()
    csr = csr_delta(girr)
    eq = equity()
    fxs = fx()
    cty = commodity()
    curv = girr_curvature(girr, config)
    cap = crif_and_capital(girr, csr, eq, fxs, cty, curv, config)
    assert_quoted(girr, csr, eq, fxs, cty, curv, cap)
    print("\nAll note 04 numbers verified.")


if __name__ == "__main__":
    main()
