"""Note 09: curvature risk in depth (MAR21.2, MAR21.5, MAR21.96 to MAR21.101).

Every curvature number is produced by the prescribed two-sided revaluation and checked by a second route: a
price obtained by numerical integration of the payoff instead of the closed form, the loss identity
"full revaluation loss = delta loss + CVR", the gamma proxy with its explicit error, plain loops typed from the
MAR21.5 formulas, or a closed-form consequence of homogeneity.

All portfolios and market inputs are hypothetical. Reporting currency: USD.

Run: python 19-FRTB-Mastery/code/frtb_09_curvature.py
"""

from __future__ import annotations

import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from frtb_engine.core import RiskClass, RiskMeasure, Scenario, Sensitivity  # noqa: E402
from frtb_engine.sa import params as P  # noqa: E402
from frtb_engine.sa.sbm import SbmConfig, curvature_risk_weight, delta_risk_weight, sbm_capital  # noqa: E402

D, C = RiskMeasure.DELTA, RiskMeasure.CURVATURE
CONFIG = SbmConfig(reporting_currency="USD")
SCENARIOS = (Scenario.MEDIUM, Scenario.HIGH, Scenario.LOW)
PCT = 0.01  # MAR21.21 and MAR21.24: equity and FX delta use a 1% relative bump


def close(a: float, b: float, rel: float = 1e-9, abs_tol: float = 1e-6) -> bool:
    return math.isclose(a, b, rel_tol=rel, abs_tol=abs_tol)


def money(x: float) -> str:
    return f"{x:,.0f}"


def norm_cdf(x: float) -> float:
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def norm_pdf(x: float) -> float:
    return math.exp(-0.5 * x * x) / math.sqrt(2.0 * math.pi)


def adjust(rho: float, scenario: Scenario) -> float:
    """MAR21.6, typed here so the loops do not depend on the engine's scenario function."""
    if scenario is Scenario.HIGH:
        return min(1.25 * rho, 1.0)
    if scenario is Scenario.LOW:
        return max(2.0 * rho - 1.0, 0.75 * rho)
    return rho


def psi(a: float, b: float) -> float:
    return 0.0 if a < 0.0 and b < 0.0 else 1.0


def bs(spot: float, strike: float, t: float, vol: float, r: float, q: float, call: bool = True) -> float:
    d1 = (math.log(spot / strike) + (r - q + 0.5 * vol * vol) * t) / (vol * math.sqrt(t))
    d2 = d1 - vol * math.sqrt(t)
    if call:
        return spot * math.exp(-q * t) * norm_cdf(d1) - strike * math.exp(-r * t) * norm_cdf(d2)
    return strike * math.exp(-r * t) * norm_cdf(-d2) - spot * math.exp(-q * t) * norm_cdf(-d1)


def bs_gamma(spot: float, strike: float, t: float, vol: float, r: float, q: float) -> float:
    d1 = (math.log(spot / strike) + (r - q + 0.5 * vol * vol) * t) / (vol * math.sqrt(t))
    return math.exp(-q * t) * norm_pdf(d1) / (spot * vol * math.sqrt(t))


def bs_by_integration(spot: float, strike: float, t: float, vol: float, r: float, q: float, call: bool = True) -> float:
    """The same price as the discounted expected payoff under the log-normal density.

    Simpson's rule (20000 panels) over the exercise region only, where the integrand is smooth, so the price is
    accurate to about 1e-12 relative and differences of these prices reproduce s and CVR at the quoted rounding.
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


def second_derivative(value, x: float, h: float) -> float:
    """Richardson-extrapolated central second difference: an O(h^4) gamma that does not use the closed-form gamma."""

    def d2(step: float) -> float:
        return (value(x + step) - 2.0 * value(x) + value(x - step)) / (step * step)

    return (4.0 * d2(h / 2.0) - d2(h)) / 3.0


def same_cvr(a: tuple[float, float, float], b: tuple[float, float, float], abs_tol: float) -> bool:
    """(s, CVR+, CVR-) from the closed-form prices against the same triple from the integrated prices."""
    return all(math.isclose(x, y, rel_tol=1e-9, abs_tol=abs_tol) for x, y in zip(a, b, strict=True))


def cvr(value, x: float, rw: float) -> tuple[float, float, float]:
    """Regulatory delta s and (CVR+, CVR-) of MAR21.5(2) for a value function of one relatively shocked factor."""
    base = value(x)
    s = (value(x * (1.0 + PCT)) - base) / PCT
    up = -(value(x * (1.0 + rw)) - base - rw * s)
    down = -(value(x * (1.0 - rw)) - base + rw * s)
    return s, up, down


# ---------------------------------------------------------------------------
# 1. CVR for single options and the gamma proxy
# ---------------------------------------------------------------------------

EQ = {"spot": 100.0, "t": 1.0, "vol": 0.25, "r": 0.03, "q": 0.01}
RW8 = P.EQUITY_RW_SPOT[8]  # 50%: MAR21.77 Table 10, and the curvature shock by MAR21.98


def single_options() -> dict[str, dict[str, float]]:
    print(f"1. One-year options on one bucket 8 name, 100,000 options each; curvature shock {RW8:.0%} (hypothetical)")
    n = 100_000
    cases = (
        ("short ATM call", -1.0, 100.0, True),
        ("long ATM call", 1.0, 100.0, True),
        ("short 70 put", -1.0, 70.0, False),
        ("short ATM straddle", -1.0, 100.0, None),
    )
    out: dict[str, dict[str, float]] = {}
    for name, sign, strike, call in cases:

        def value(spot: float, sign=sign, strike=strike, call=call) -> float:
            if call is None:
                unit = bs(spot, strike, EQ["t"], EQ["vol"], EQ["r"], EQ["q"]) + bs(
                    spot, strike, EQ["t"], EQ["vol"], EQ["r"], EQ["q"], False
                )
            else:
                unit = bs(spot, strike, EQ["t"], EQ["vol"], EQ["r"], EQ["q"], call)
            return sign * n * unit

        s, up, down = cvr(value, EQ["spot"], RW8)

        def value_int(spot: float, sign=sign, strike=strike, call=call) -> float:
            legs = (True, False) if call is None else (call,)
            return sign * n * sum(bs_by_integration(spot, strike, EQ["t"], EQ["vol"], EQ["r"], EQ["q"], c) for c in legs)

        assert same_cvr((s, up, down), cvr(value_int, EQ["spot"], RW8), abs_tol=0.01)
        gamma = sign * n * bs_gamma(EQ["spot"], strike, EQ["t"], EQ["vol"], EQ["r"], EQ["q"]) * (2.0 if call is None else 1.0)
        assert close(gamma, second_derivative(value, EQ["spot"], 0.5), rel=1e-9)
        # Taylor: V(x(1 + RW)) - V = Delta x RW + Gamma x^2 RW^2 / 2 + ..., and the bumped delta is s = Delta x + Gamma x^2 / 200 + ...
        proxy = -0.5 * gamma * EQ["spot"] ** 2 * RW8 * (RW8 - PCT)
        proxy_down = -0.5 * gamma * EQ["spot"] ** 2 * RW8 * (RW8 + PCT)
        # Independent prices for the three revaluations of the single-option cases, and the loss identity against them.
        if call is not None:
            direct = {
                shock: sign * n * bs_by_integration(EQ["spot"] * (1.0 + shock), strike, EQ["t"], EQ["vol"], EQ["r"], EQ["q"], call)
                for shock in (0.0, RW8, -RW8)
            }
            for shock, price in direct.items():
                assert close(price, value(EQ["spot"] * (1.0 + shock)), rel=2e-5, abs_tol=5.0)
            assert close(-(direct[RW8] - direct[0.0]), -RW8 * s + up, rel=2e-5, abs_tol=10.0)
            assert close(-(direct[-RW8] - direct[0.0]), RW8 * s + down, rel=2e-5, abs_tol=10.0)
        book = [Sensitivity("EQD", name, RiskClass.EQUITY, C, "8", "XYZ", cvr_up=up, cvr_down=down)]
        capital = sbm_capital(book, CONFIG).capital
        assert close(capital, max(up, down, 0.0), rel=1e-12)
        out[name] = {"s": s, "up": up, "down": down, "proxy": proxy, "proxy_down": proxy_down, "capital": capital}
        print(
            f"   {name:19s} s {money(s):>12s}  CVR+ {money(up):>11s}  CVR- {money(down):>11s}"
            f"  gamma proxy {money(proxy):>11s} / {money(proxy_down):>11s}  capital {money(capital):>10s}"
        )
    # The proxy is exact for a quadratic payoff; check that on a synthetic quadratic value function.
    s, up, down = cvr(lambda x: 7.0 * x + 3.0 * x * x, 100.0, RW8)
    assert close(up, -0.5 * 6.0 * 100.0**2 * RW8 * (RW8 - PCT), rel=1e-12) and close(
        down, -0.5 * 6.0 * 100.0**2 * RW8 * (RW8 + PCT), rel=1e-12
    )
    short_call, short_put = out["short ATM call"], out["short 70 put"]
    out["ratios"] = {
        "call_up": short_call["up"] / short_call["proxy"],
        "call_down": short_call["down"] / short_call["proxy_down"],
        "put_down": short_put["down"] / short_put["proxy_down"],
        "put_up": short_put["up"] / short_put["proxy"],
    }
    assert out["ratios"]["put_down"] > 3.0 and out["ratios"]["call_up"] < 0.7 and out["ratios"]["put_up"] < 0.5
    print(
        f"   CVR over proxy: short call up {out['ratios']['call_up']:.3f}, down {out['ratios']['call_down']:.3f};"
        f" short 70 put up {out['ratios']['put_up']:.3f}, down {out['ratios']['put_down']:.3f}"
    )
    return out


# ---------------------------------------------------------------------------
# 2. The psi function and negative curvature, by hand
# ---------------------------------------------------------------------------


def loops_kb(values: list[float], rho: float) -> float:
    """K_b+ or K_b- of MAR21.5(3)(b) with one squared correlation for every pair."""
    total = sum(max(x, 0.0) ** 2 for x in values)
    for i, a in enumerate(values):
        for j, b in enumerate(values):
            if i != j:
                total += rho * a * b * psi(a, b)
    return math.sqrt(max(total, 0.0))


def psi_cases() -> dict[str, float]:
    print("\n2. Two names in bucket 8: delta rho 25%, curvature rho 25%^2 = 6.25% (MAR21.100); CVR+ = CVR- for simplicity")
    rho = 0.25**2
    cases = {"(100, 60)": (100.0, 60.0), "(100, -60)": (100.0, -60.0), "(-100, -60)": (-100.0, -60.0), "(20, -200)": (20.0, -200.0)}
    out: dict[str, float] = {}
    for name, (a, b) in cases.items():
        hand = loops_kb([a, b], rho)
        book = [
            Sensitivity("EQD", "A", RiskClass.EQUITY, C, "8", "A", cvr_up=a, cvr_down=a),
            Sensitivity("EQD", "B", RiskClass.EQUITY, C, "8", "B", cvr_up=b, cvr_down=b),
        ]
        engine = sbm_capital(book, CONFIG).scenario(Scenario.MEDIUM).total
        assert close(engine, hand, rel=1e-12)
        out[name] = hand
        print(f"   CVR {name:12s} -> K_b = {hand:8.3f}")
    assert close(out["(100, 60)"], math.sqrt(100.0**2 + 60.0**2 + 2 * rho * 6000.0), rel=1e-12)
    assert close(out["(100, -60)"], math.sqrt(100.0**2 - 2 * rho * 6000.0), rel=1e-12)
    assert out["(-100, -60)"] == 0.0 and out["(20, -200)"] == 0.0  # 400 - 500 < 0: floored
    # Without psi the two long-gamma names would be charged sqrt(2 x 6.25% x 6000).
    out["without_psi"] = math.sqrt(2 * rho * 6000.0)
    # Across buckets: bucket 8 short gamma (S = 100), bucket 5 long gamma (S = -60), gamma = 15%^2 = 2.25%.
    across = [
        Sensitivity("EQD", "A", RiskClass.EQUITY, C, "8", "A", cvr_up=100.0, cvr_down=100.0),
        Sensitivity("EQD", "B", RiskClass.EQUITY, C, "5", "B", cvr_up=-60.0, cvr_down=-60.0),
    ]
    out["across"] = sbm_capital(across, CONFIG).scenario(Scenario.MEDIUM).total
    assert close(out["across"], math.sqrt(100.0**2 + 0.0 + 2 * 0.15**2 * 100.0 * -60.0), rel=1e-12)
    print(f"   without psi, (-100, -60) would be charged {out['without_psi']:.3f}")
    print(f"   across buckets 8 and 5, S = (100, -60), gamma 2.25%: {out['across']:.3f}")
    return out


# ---------------------------------------------------------------------------
# 3. Scenario selection, the tie rule and the scenario dependence of the selection
# ---------------------------------------------------------------------------


def selection() -> dict[str, object]:
    print("\n3. Selecting the upward or the downward scenario (MAR21.5(3)(a))")
    # Two indices in bucket 12 (delta rho 80%, curvature rho 64%). Up: (100, -30). Down: (70, 20).
    up, down = [100.0, -30.0], [70.0, 20.0]
    book = [
        Sensitivity("EQD", "A", RiskClass.EQUITY, C, "12", "IDX-A", cvr_up=up[0], cvr_down=down[0]),
        Sensitivity("EQD", "B", RiskClass.EQUITY, C, "12", "IDX-B", cvr_up=up[1], cvr_down=down[1]),
    ]
    result = sbm_capital(book, CONFIG)
    out: dict[str, object] = {}
    for scenario in SCENARIOS:
        rho = adjust(0.80**2, scenario)
        k_up, k_down = loops_kb(up, rho), loops_kb(down, rho)
        bucket = result.scenario(scenario).get(RiskClass.EQUITY, C).bucket("12")
        assert close(bucket.kb_up, k_up, rel=1e-12) and close(bucket.kb_down, k_down, rel=1e-12)
        assert bucket.selected == ("up" if k_up > k_down else "down")
        assert close(bucket.sb, sum(up) if k_up > k_down else sum(down), rel=1e-12)
        out[scenario.value] = (k_up, k_down, bucket.selected, bucket.sb)
        print(f"   {scenario.value:6s}: rho {rho:.6f}  K+ {k_up:.3f}  K- {k_down:.3f}  selected {bucket.selected:4s}  S_b {bucket.sb:.0f}")
    assert [out[s.value][2] for s in SCENARIOS] == ["down", "down", "up"]  # the selection differs by scenario
    # Tie rule: both sides give K = 0 for a long-gamma bucket; the larger sum of CVR decides, and it is still negative.
    tie = [Sensitivity("EQD", "A", RiskClass.EQUITY, C, "8", "A", cvr_up=-30.0, cvr_down=-80.0)]
    b = sbm_capital(tie, CONFIG).scenario(Scenario.MEDIUM).get(RiskClass.EQUITY, C).bucket("8")
    assert (b.kb_up, b.kb_down, b.selected, b.sb) == (0.0, 0.0, "up", -30.0)
    out["tie"] = (b.selected, b.sb)
    print(f"   tie K+ = K- = 0 with CVR+ = -30, CVR- = -80: selected {b.selected}, S_b = {b.sb:.0f}")
    return out


# ---------------------------------------------------------------------------
# 4. FX curvature and the 1.5 scalar (MAR21.98)
# ---------------------------------------------------------------------------


def gk_call(spot: float, strike: float, t: float, vol: float, r_dom: float, r_for: float) -> float:
    return bs(spot, strike, t, vol, r_dom, r_for, True)


def fx_scalar() -> dict[str, float]:
    print("\n4. FX curvature: a short EUR call on EUR/JPY against the same option on EUR/USD (USD reporting; hypothetical)")
    notional, t, vol = 10_000_000.0, 1.0, 0.10
    e, j = 1.08, 1.0 / 150.0  # USD per EUR, USD per JPY
    r_usd, r_eur, r_jpy = 0.04, 0.025, 0.005
    rw = curvature_risk_weight(RiskClass.FX, "EUR", "EUR", CONFIG)
    assert close(rw, 0.15 / math.sqrt(2.0), rel=1e-12)  # specified pairs with the MAR21.88 election
    assert close(rw, delta_risk_weight(RiskClass.FX, "JPY", ("JPY", "", ""), CONFIG), rel=1e-12)
    strike_eurusd, strike_eurjpy = e, e / j  # both at-the-money spot

    def eurusd(x: float) -> float:
        return -notional * gk_call(x, strike_eurusd, t, vol, r_usd, r_eur)

    def eurjpy(x_e: float, x_j: float) -> float:
        # The option is worth GK(EUR/JPY) in JPY per EUR of notional; converting at USD per JPY gives USD.
        return -notional * x_j * gk_call(x_e / x_j, strike_eurjpy, t, vol, r_jpy, r_eur)

    s_single, up_single, down_single = cvr(eurusd, e, rw)
    s_e, up_e, down_e = cvr(lambda x: eurjpy(x, j), e, rw)
    s_j, up_j, down_j = cvr(lambda x: eurjpy(e, x), j, rw)

    def eurusd_int(x: float) -> float:
        return -notional * bs_by_integration(x, strike_eurusd, t, vol, r_usd, r_eur)

    def eurjpy_int(x_e: float, x_j: float) -> float:
        return -notional * x_j * bs_by_integration(x_e / x_j, strike_eurjpy, t, vol, r_jpy, r_eur)

    assert same_cvr((s_single, up_single, down_single), cvr(eurusd_int, e, rw), abs_tol=0.01)
    assert same_cvr((s_e, up_e, down_e), cvr(lambda x: eurjpy_int(x, j), e, rw), abs_tol=0.01)
    assert same_cvr((s_j, up_j, down_j), cvr(lambda x: eurjpy_int(e, x), j, rw), abs_tol=0.01)
    # Homogeneity: the USD value is homogeneous of degree one in (USD per EUR, USD per JPY), so a joint relative move
    # of both rates is exactly linear and the two analytic deltas sum to the value (Euler).
    assert close(eurjpy(e * 1.1, j * 1.1), 1.1 * eurjpy(e, j), rel=1e-12)
    h = 1e-6
    d_e = (eurjpy(e * (1 + h), j) - eurjpy(e * (1 - h), j)) / (2 * h)
    d_j = (eurjpy(e, j * (1 + h)) - eurjpy(e, j * (1 - h))) / (2 * h)
    assert close(d_e + d_j, eurjpy(e, j), rel=1e-6)
    gamma_sq = P.FX_GAMMA**2

    def aggregate(pairs: list[tuple[float, float]]) -> float:
        """MAR21.5(3) and (4) for single-factor buckets: K_b = max(CVR+, CVR-, 0), S_b from the selected side."""
        kb, sb = [], []
        for up, down in pairs:
            k_up, k_down = max(up, 0.0), max(down, 0.0)
            pick_up = k_up > k_down or (k_up == k_down and up > down)
            kb.append(max(k_up, k_down))
            sb.append(up if pick_up else down)
        arg = sum(k * k for k in kb)
        for a in range(len(pairs)):
            for b in range(len(pairs)):
                if a != b:
                    arg += gamma_sq * sb[a] * sb[b] * psi(sb[a], sb[b])
        return math.sqrt(max(arg, 0.0))

    single = aggregate([(up_single, down_single)])
    cross_raw = aggregate([(up_e, down_e), (up_j, down_j)])
    cross_scaled = aggregate([(up_e / 1.5, down_e / 1.5), (up_j / 1.5, down_j / 1.5)])

    def engine(marker: str) -> float:
        book = [
            Sensitivity("FXO", "EURJPY", RiskClass.FX, C, "EUR", "EUR", "", marker, cvr_up=up_e, cvr_down=down_e),
            Sensitivity("FXO", "EURJPY", RiskClass.FX, C, "JPY", "JPY", "", marker, cvr_up=up_j, cvr_down=down_j),
        ]
        return sbm_capital(book, CONFIG).scenario(Scenario.MEDIUM).total

    assert close(engine(""), cross_raw, rel=1e-12) and close(engine("NO_REPORTING_CCY"), cross_scaled, rel=1e-12)
    assert close(cross_scaled, cross_raw / 1.5, rel=1e-12)
    out = {
        "rw": rw, "single_up": up_single, "single_down": down_single, "e_up": up_e, "e_down": down_e, "j_up": up_j, "j_down": down_j,
        "single": single, "cross_raw": cross_raw, "cross_scaled": cross_scaled,
        "ratio_raw": cross_raw / single, "ratio_scaled": cross_scaled / single, "ideal": math.sqrt(2.0 + 2.0 * gamma_sq),
    }  # fmt: skip
    del s_single, s_e, s_j
    print(f"   curvature shock {rw * 100:.4f}% (15% / sqrt 2)")
    print(f"   EUR/USD option: CVR+ {money(up_single)}, CVR- {money(down_single)} -> curvature {money(single)}")
    print(f"   EUR/JPY option: EUR factor CVR+ {money(up_e)}, CVR- {money(down_e)}; JPY factor CVR+ {money(up_j)}, CVR- {money(down_j)}")
    print(f"   EUR/JPY curvature before the scalar {money(cross_raw)} ({out['ratio_raw']:.3f} x the EUR/USD option)")
    print(f"   EUR/JPY curvature after dividing by 1.5 {money(cross_scaled)} ({out['ratio_scaled']:.3f} x)")
    print(f"   two equal CVRs at gamma 36% aggregate to sqrt(2 + 2 x 0.36) = {out['ideal']:.4f} times one of them")
    return out


# ---------------------------------------------------------------------------
# 5. Delta and curvature together against the true loss
# ---------------------------------------------------------------------------


def overlap(singles: dict[str, dict[str, float]]) -> dict[str, float]:
    print("\n5. Delta plus curvature against the worst full-revaluation loss of the two shocks")
    n = 100_000
    out: dict[str, float] = {}
    for name, sign in (("long ATM call", 1.0), ("short ATM call", -1.0)):

        def value(spot: float, sign=sign) -> float:
            return sign * n * bs(spot, 100.0, EQ["t"], EQ["vol"], EQ["r"], EQ["q"])

        base = value(EQ["spot"])
        worst = max(-(value(EQ["spot"] * (1 + RW8)) - base), -(value(EQ["spot"] * (1 - RW8)) - base))
        row = singles[name]
        delta_charge = RW8 * abs(row["s"])
        charge = delta_charge + row["capital"]
        engine = sbm_capital(
            [
                Sensitivity("EQD", name, RiskClass.EQUITY, D, "8", "XYZ", "", "SPOT", row["s"]),
                Sensitivity("EQD", name, RiskClass.EQUITY, C, "8", "XYZ", cvr_up=row["up"], cvr_down=row["down"]),
            ],
            CONFIG,
        ).capital
        assert close(engine, charge, rel=1e-12)
        out[f"{name} worst"], out[f"{name} delta"], out[f"{name} charge"] = worst, delta_charge, charge
        print(
            f"   {name:15s} delta {money(delta_charge):>10s} + curvature {money(row['capital']):>10s}"
            f" = {money(charge):>10s}; worst loss {money(worst):>10s}"
        )
    # Long call: the charge exceeds the worst loss by exactly the negative CVR- that the floor discards.
    assert close(out["long ATM call charge"] - out["long ATM call worst"], -singles["long ATM call"]["down"], rel=1e-9)
    # Short call: the worst loss is the upward one (delta loss plus CVR+), but the curvature charge takes the larger
    # CVR-, which belongs to the downward shock where the delta effect is a gain.
    row = singles["short ATM call"]
    assert close(out["short ATM call worst"], RW8 * abs(row["s"]) + row["up"], rel=1e-12)
    assert close(out["short ATM call charge"] - out["short ATM call worst"], row["down"] - row["up"], rel=1e-9)
    out["long overstatement"] = out["long ATM call charge"] - out["long ATM call worst"]
    out["short overstatement"] = out["short ATM call charge"] - out["short ATM call worst"]
    # Delta-hedged with stock (linear, so no curvature): the delta charge is zero and each shock loses exactly its CVR.
    hedge = -row["s"]

    def hedged_loss(shock: float) -> float:
        option = -n * (
            bs(EQ["spot"] * (1 + shock), 100.0, EQ["t"], EQ["vol"], EQ["r"], EQ["q"])
            - bs(EQ["spot"], 100.0, EQ["t"], EQ["vol"], EQ["r"], EQ["q"])
        )
        return -(option + hedge * shock)

    out["hedged capital"], out["hedged worst"] = row["capital"], max(hedged_loss(RW8), hedged_loss(-RW8))
    assert close(hedged_loss(RW8), row["up"], rel=1e-9) and close(hedged_loss(-RW8), row["down"], rel=1e-9)
    assert close(out["hedged capital"], out["hedged worst"], rel=1e-9)
    print(f"   long call: the charge overstates the worst loss by {money(out['long overstatement'])} = -CVR-")
    print(f"   short call: the charge overstates the worst loss by {money(out['short overstatement'])} = CVR- minus CVR+")
    print(f"   delta-hedged short call: delta 0, curvature {money(row['capital'])} = worst loss of the hedged position")
    return out


# ---------------------------------------------------------------------------
# 6. A short-gamma equity book
# ---------------------------------------------------------------------------


def short_gamma_book() -> dict[str, float]:
    print("\n6. A delta-hedged equity volatility book (hypothetical): bucket 8 single names and a bucket 12 index")
    # (name, bucket, spot, vol, list of (quantity, strike, is_call)), all one-year options
    positions = (
        ("ALPHA", "8", 100.0, 0.25, [(-50_000, 100.0, True), (-50_000, 100.0, False)]),  # short straddle
        ("BETA", "8", 50.0, 0.30, [(-80_000, 50.0, True), (-80_000, 50.0, False)]),  # short straddle
        ("GAMMA", "8", 200.0, 0.22, [(30_000, 240.0, True), (30_000, 160.0, False)]),  # long strangle
        ("INDEX", "12", 5000.0, 0.16, [(-2_000, 4500.0, False)]),  # short downside puts
    )
    r, q, t = 0.03, 0.01, 1.0
    book: list[Sensitivity] = []
    per_bucket: dict[str, list[tuple[float, float]]] = {"8": [], "12": []}
    out: dict[str, float] = {}
    for name, bucket, spot, vol, legs in positions:
        rw = P.EQUITY_RW_SPOT[int(bucket)]

        def value(x: float, legs=legs, vol=vol) -> float:
            return sum(qty * bs(x, strike, t, vol, r, q, call) for qty, strike, call in legs)

        s, up, down = cvr(value, spot, rw)

        # Independent revaluation of all four points (spot, 1% bump, both shocks) by integrating each leg's payoff.
        def value_int(x: float, legs=legs, vol=vol) -> float:
            return sum(qty * bs_by_integration(x, strike, t, vol, r, q, call) for qty, strike, call in legs)

        assert same_cvr((s, up, down), cvr(value_int, spot, rw), abs_tol=0.01)
        per_bucket[bucket].append((up, down))
        book.append(Sensitivity("EQ-VOL", f"{name}-OPT", RiskClass.EQUITY, D, bucket, name, "", "SPOT", s))
        book.append(Sensitivity("EQ-VOL", f"{name}-HEDGE", RiskClass.EQUITY, D, bucket, name, "", "SPOT", -s))  # stock or futures hedge
        book.append(Sensitivity("EQ-VOL", f"{name}-OPT", RiskClass.EQUITY, C, bucket, name, cvr_up=up, cvr_down=down))
        out[f"{name}_up"], out[f"{name}_down"] = up, down
        print(
            f"   {name:6s} bucket {bucket:>2s} shock {rw:.0%}  option delta s {money(s):>12s}"
            f"  CVR+ {money(up):>11s}  CVR- {money(down):>11s}"
        )
    result = sbm_capital(book, CONFIG)
    for scenario in SCENARIOS:
        rho8, rho12 = adjust(0.25**2, scenario), adjust(0.80**2, scenario)
        gamma = adjust(0.45**2, scenario)  # MAR21.80: 45% between a sector bucket and an index bucket, squared (MAR21.101)
        k, s_b = {}, {}
        for bucket, rho in (("8", rho8), ("12", rho12)):
            ups, downs = [p[0] for p in per_bucket[bucket]], [p[1] for p in per_bucket[bucket]]
            k_up, k_down = loops_kb(ups, rho), loops_kb(downs, rho)
            pick_up = k_up > k_down or (k_up == k_down and sum(ups) > sum(downs))
            k[bucket], s_b[bucket] = max(k_up, k_down), sum(ups) if pick_up else sum(downs)
            out[f"{scenario.value}_side_{bucket}"] = 1.0 if pick_up else -1.0
        hand = math.sqrt(max(k["8"] ** 2 + k["12"] ** 2 + 2.0 * gamma * s_b["8"] * s_b["12"] * psi(s_b["8"], s_b["12"]), 0.0))
        m = result.scenario(scenario).get(RiskClass.EQUITY, C)
        assert (
            close(m.capital, hand, rel=1e-10)
            and close(m.bucket("8").kb, k["8"], rel=1e-10)
            and close(m.bucket("12").kb, k["12"], rel=1e-10)
        )
        assert close(result.scenario(scenario).capital(RiskClass.EQUITY, D), 0.0, abs_tol=1e-6)  # the hedges net the delta to zero
        out[scenario.value], out[f"{scenario.value}_k8"], out[f"{scenario.value}_k12"] = hand, k["8"], k["12"]
        side8 = "up" if out[f"{scenario.value}_side_8"] > 0 else "down"
        side12 = "up" if out[f"{scenario.value}_side_12"] > 0 else "down"
        print(
            f"   {scenario.value:6s}: K(8) {money(k['8']):>10s} ({side8})  K(12) {money(k['12']):>10s} ({side12})"
            f"  curvature {money(hand):>10s}"
        )
    assert result.binding is Scenario.LOW  # the long-gamma name offsets less when correlations are low
    out["sum_positive"] = sum(max(max(u, d), 0.0) for pairs in per_bucket.values() for u, d in pairs)
    print(f"   binding: low; simple sum of the positive worst-side CVRs {money(out['sum_positive'])}")
    return out


# ---------------------------------------------------------------------------
# 7. GIRR curvature of a swaption straddle
# ---------------------------------------------------------------------------


def black_straddle(f: float, k: float, t: float, vol: float) -> float:
    d1 = (math.log(f / k) + 0.5 * vol * vol * t) / (vol * math.sqrt(t))
    d2 = d1 - vol * math.sqrt(t)
    payer = f * norm_cdf(d1) - k * norm_cdf(d2)
    return 2.0 * payer - (f - k)  # receiver = payer - (F - K)


def girr_swaption() -> dict[str, float]:
    print("\n7. GIRR curvature: short 5y into 5y swaption straddle, USD 100m, flat curve (hypothetical)")
    notional, expiry, vol = 100_000_000.0, 5.0, 0.30
    pay_times = (6.0, 7.0, 8.0, 9.0, 10.0)
    rw = curvature_risk_weight(RiskClass.GIRR, "USD", "USD", CONFIG)
    assert close(rw, 0.017 / math.sqrt(2.0), rel=1e-12)  # 1.7% of the 0.25y tenor, with the MAR21.44 election (a reading)

    def forward_and_annuity(r: float) -> tuple[float, float]:
        annuity = sum(math.exp(-r * u) for u in pay_times)
        return (math.exp(-r * expiry) - math.exp(-r * pay_times[-1])) / annuity, annuity

    out: dict[str, float] = {}
    for label, r0 in (("r4", 0.04), ("r1", 0.01)):
        strike, _ = forward_and_annuity(r0)

        def value(r: float, strike=strike) -> float:
            f, annuity = forward_and_annuity(r)
            return -notional * annuity * black_straddle(f, strike, expiry, vol)

        f_down, _ = forward_and_annuity(r0 - rw)
        out[f"{label}_forward"], out[f"{label}_forward_down"] = strike, f_down
        if f_down <= 0.0:
            print(
                f"   flat rate {r0:.0%}: forward {strike * 100:.3f}%, after the downward shock {f_down * 100:.3f}%:"
                " a log-normal model cannot reprice"
            )
            continue
        base = value(r0)
        s = (value(r0 + 1e-4) - base) / 1e-4  # sum of the tenor sensitivities = a 1 bp parallel shift (MAR21.5(2)(f)(ii))
        up = -(value(r0 + rw) - base - rw * s)
        down = -(value(r0 - rw) - base + rw * s)
        # Second route: second-order estimate from a central second difference in the rate.
        h = 1e-4
        convexity = (value(r0 + h) - 2.0 * base + value(r0 - h)) / (h * h)
        proxy_up, proxy_down = -0.5 * convexity * rw * (rw - 1e-4), -0.5 * convexity * rw * (rw + 1e-4)
        # Odd-order terms cancel in the average of the two sides, so the proxy explains the average but not the asymmetry.
        assert abs((up + down) / (proxy_up + proxy_down) - 1.0) < 0.05
        assert up < proxy_up < proxy_down < down
        # Independent price of the straddle: discounted payoff integration with zero rates (a call plus a put on the forward).
        f0, _ = forward_and_annuity(r0)
        integrated = bs_by_integration(f0, strike, expiry, vol, 0.0, 0.0, True) + bs_by_integration(
            f0, strike, expiry, vol, 0.0, 0.0, False
        )
        assert close(integrated, black_straddle(f0, strike, expiry, vol), rel=1e-10)

        def value_int(r: float, strike=strike) -> float:
            f, annuity = forward_and_annuity(r)
            straddle = bs_by_integration(f, strike, expiry, vol, 0.0, 0.0, True) + bs_by_integration(
                f, strike, expiry, vol, 0.0, 0.0, False
            )
            return -notional * annuity * straddle

        base_i = value_int(r0)
        s_i = (value_int(r0 + 1e-4) - base_i) / 1e-4
        up_i, down_i = -(value_int(r0 + rw) - base_i - rw * s_i), -(value_int(r0 - rw) - base_i + rw * s_i)
        convexity_i = (value_int(r0 + h) - 2.0 * base_i + value_int(r0 - h)) / (h * h)
        assert same_cvr((s, up, down), (s_i, up_i, down_i), abs_tol=0.5)
        assert close(proxy_up, -0.5 * convexity_i * rw * (rw - 1e-4), rel=0.0, abs_tol=0.5)
        assert close(proxy_down, -0.5 * convexity_i * rw * (rw + 1e-4), rel=0.0, abs_tol=0.5)
        book = [Sensitivity("RATES-OPT", "STRADDLE", RiskClass.GIRR, C, "USD", "USD", cvr_up=up, cvr_down=down)]
        capital = sbm_capital(book, CONFIG).capital
        assert close(capital, max(up, down), rel=1e-12)
        out.update(
            {f"{label}_s": s, f"{label}_up": up, f"{label}_down": down, f"{label}_proxy_up": proxy_up, f"{label}_proxy_down": proxy_down}
        )
        print(
            f"   flat rate {r0:.0%}: forward {strike * 100:.3f}%, shock {rw * 100:.4f}%,"
            f" forward after the downward shock {f_down * 100:.3f}%"
        )
        print(f"   s {money(s)}  CVR+ {money(up)}  CVR- {money(down)}  (second-order proxies {money(proxy_up)}, {money(proxy_down)})")
        print(f"   GIRR curvature capital {money(capital)}")
    assert out["r1_forward_down"] < 0.0 < out["r4_forward_down"]
    out["rw"] = rw
    return out


# ---------------------------------------------------------------------------
# 8. Where the method fails
# ---------------------------------------------------------------------------


def failures() -> dict[str, float]:
    print(
        "\n8a. A loss inside the shock range: short two one-month index butterflies centred 7% above and below spot (bucket 12, shock 15%)"
    )
    spot, t, vol, r, q, n = 5000.0, 1.0 / 12.0, 0.15, 0.03, 0.01, 10_000
    rw = P.EQUITY_RW_SPOT[12]
    flies = ((5200.0, 5350.0, 5500.0), (4500.0, 4650.0, 4800.0))  # bodies at +7% and -7%

    def butterfly(x: float) -> float:
        long_flies = sum(bs(x, lo, t, vol, r, q) - 2.0 * bs(x, body, t, vol, r, q) + bs(x, hi, t, vol, r, q) for lo, body, hi in flies)
        return -n * long_flies  # the bank is short both butterflies

    s, up, down = cvr(butterfly, spot, rw)
    base = butterfly(spot)
    hedge = -s  # index futures sized to the regulatory delta: linear, so no curvature of their own (MAR21.2)

    def loss(x: float) -> float:
        return -(butterfly(x) - base + hedge * (x / spot - 1.0))

    grid = [spot * (1.0 + rw * (i / 300.0 - 1.0)) for i in range(601)]  # every 0.05% from -15% to +15%
    losses = [loss(x) for x in grid]
    worst = max(losses)
    worst_at = grid[losses.index(worst)] / spot - 1.0
    capital = sbm_capital(
        [
            Sensitivity("EQD", "FLY", RiskClass.EQUITY, D, "12", "INDEX", "", "SPOT", s),
            Sensitivity("EQD", "FUT", RiskClass.EQUITY, D, "12", "INDEX", "", "SPOT", hedge),
            Sensitivity("EQD", "FLY", RiskClass.EQUITY, C, "12", "INDEX", cvr_up=up, cvr_down=down),
        ],
        CONFIG,
    ).capital
    assert up < 0.0 and down < 0.0  # at both shocked levels the short butterflies are worthless: a gain beyond delta
    assert close(loss(spot * (1 + rw)), up, rel=1e-9) and close(loss(spot * (1 - rw)), down, rel=1e-9)  # hedged loss = CVR
    assert capital == 0.0
    assert 100_000.0 < worst < n * 150.0 and 0.05 < abs(worst_at) < 0.09  # bounded by one butterfly's maximum payoff

    def butterfly_int(x: float) -> float:
        return -n * sum(
            bs_by_integration(x, lo, t, vol, r, q) - 2.0 * bs_by_integration(x, body, t, vol, r, q) + bs_by_integration(x, hi, t, vol, r, q)
            for lo, body, hi in flies
        )

    assert same_cvr((s, up, down), cvr(butterfly_int, spot, rw), abs_tol=0.01)
    i_worst = losses.index(worst)
    base_int = butterfly_int(spot)
    for i in (i_worst - 1, i_worst, i_worst + 1):
        loss_int = -(butterfly_int(grid[i]) - base_int + hedge * (grid[i] / spot - 1.0))
        assert close(loss_int, losses[i], rel=1e-9, abs_tol=0.01)
    out = {"fly_s": s, "fly_up": up, "fly_down": down, "fly_capital": capital, "fly_worst": worst, "fly_worst_at": worst_at}
    print(f"   option delta s {money(s)} hedged with futures; CVR+ {money(up)}  CVR- {money(down)}")
    print(f"   delta plus curvature capital {money(capital)}")
    print(f"   worst loss of the hedged position inside the range {money(worst)} at {worst_at:+.2%}")

    print("\n8b. Cross-gamma: short an option to exchange BETA for ALPHA (Margrabe), both in bucket 8")
    s1 = s2 = 100.0
    v1, v2, corr, tm, q1, q2, units = 0.25, 0.30, 0.5, 1.0, 0.01, 0.01, 100_000
    sigma = math.sqrt(v1 * v1 + v2 * v2 - 2.0 * corr * v1 * v2)

    def exchange(a: float, b: float) -> float:
        d1 = (math.log(a / b) + (q2 - q1 + 0.5 * sigma * sigma) * tm) / (sigma * math.sqrt(tm))
        return -units * (a * math.exp(-q1 * tm) * norm_cdf(d1) - b * math.exp(-q2 * tm) * norm_cdf(d1 - sigma * math.sqrt(tm)))

    sa, up_a, down_a = cvr(lambda x: exchange(x, s2), s1, RW8)
    sb, up_b, down_b = cvr(lambda x: exchange(s1, x), s2, RW8)
    base = exchange(s1, s2)
    assert close(exchange(1.5 * s1, 1.5 * s2), 1.5 * base, rel=1e-12)  # homogeneous: a joint move is linear

    def exchange_int(a: float, b: float) -> float:
        # Under BETA as numeraire the exchange option is a call on ALPHA struck at BETA with r = q2 and q = q1.
        return -units * bs_by_integration(a, b, tm, sigma, q2, q1)

    assert close(base, exchange_int(s1, s2), rel=1e-10)
    assert same_cvr((sa, up_a, down_a), cvr(lambda x: exchange_int(x, s2), s1, RW8), abs_tol=0.01)
    assert same_cvr((sb, up_b, down_b), cvr(lambda x: exchange_int(s1, x), s2, RW8), abs_tol=0.01)
    book = [
        Sensitivity("EQD", "XCH", RiskClass.EQUITY, D, "8", "ALPHA", "", "SPOT", sa),
        Sensitivity("EQD", "XCH", RiskClass.EQUITY, D, "8", "BETA", "", "SPOT", sb),
        Sensitivity("EQD", "XCH", RiskClass.EQUITY, C, "8", "ALPHA", cvr_up=up_a, cvr_down=down_a),
        Sensitivity("EQD", "XCH", RiskClass.EQUITY, C, "8", "BETA", cvr_up=up_b, cvr_down=down_b),
    ]
    result = sbm_capital(book, CONFIG)
    medium = result.scenario(Scenario.MEDIUM)
    delta_cap, curv_cap = medium.capital(RiskClass.EQUITY, D), medium.capital(RiskClass.EQUITY, C)
    hand_delta = RW8 * math.sqrt(sa * sa + sb * sb + 2.0 * 0.25 * sa * sb)
    k_up, k_down = loops_kb([up_a, up_b], 0.0625), loops_kb([down_a, down_b], 0.0625)
    assert close(delta_cap, hand_delta, rel=1e-10) and close(curv_cap, max(k_up, k_down), rel=1e-10)
    loss_joint = -(exchange(s1 * (1 + RW8), s2 * (1 + RW8)) - base)
    loss_split = -(exchange(s1 * (1 + RW8), s2 * (1 - RW8)) - base)
    assert close(up_a, up_b, rel=1e-10) and close(down_a, down_b, rel=1e-10)  # put-call parity makes both single-factor CVRs equal
    assert close(loss_joint, -RW8 * base, rel=1e-12)
    assert close(loss_split, -(exchange_int(s1 * (1 + RW8), s2 * (1 - RW8)) - exchange_int(s1, s2)), rel=1e-9, abs_tol=0.01)
    out.update({
        "xch_sa": sa, "xch_sb": sb, "xch_up_a": up_a, "xch_down_a": down_a, "xch_up_b": up_b, "xch_down_b": down_b,
        "xch_delta": delta_cap, "xch_curv": curv_cap, "xch_total": delta_cap + curv_cap,
        "xch_joint": loss_joint, "xch_split": loss_split, "xch_value": base,
    })  # fmt: skip
    print(f"   value {money(base)}; s(ALPHA) {money(sa)}, s(BETA) {money(sb)}")
    print(f"   ALPHA CVR+ {money(up_a)} CVR- {money(down_a)}; BETA CVR+ {money(up_b)} CVR- {money(down_b)}")
    print(f"   medium scenario: delta {money(delta_cap)} + curvature {money(curv_cap)} = {money(delta_cap + curv_cap)}")
    print(f"   loss if both rise 50%: {money(loss_joint)}; loss if ALPHA rises 50% and BETA falls 50%: {money(loss_split)}")
    return out


# ---------------------------------------------------------------------------
# Numbers quoted in the note
# ---------------------------------------------------------------------------

QUOTED: dict[str, dict[str, float]] = {
    "singles": {
        "short ATM call|s": -5_831_183, "short ATM call|up": 1_208_779, "short ATM call|down": 1_841_222,
        "short ATM call|proxy": 1_895_124, "short ATM call|proxy_down": 1_972_476,
        "long ATM call|s": 5_831_183, "long ATM call|up": -1_208_779, "long ATM call|down": -1_841_222, "long ATM call|capital": 0,
        "short 70 put|s": 488_251, "short 70 put|up": 185_886, "short 70 put|down": 1_610_462,
        "short 70 put|proxy": 511_235, "short 70 put|proxy_down": 532_102,
        "short ATM straddle|s": -1_761_869, "short ATM straddle|up": 2_417_558, "short ATM straddle|down": 3_682_444,
        "short ATM straddle|proxy": 3_790_248, "short ATM straddle|proxy_down": 3_944_952,
        "ratios|call_up": 0.6378, "ratios|call_down": 0.9335, "ratios|put_up": 0.3636, "ratios|put_down": 3.0266,
    },
    "psi": {"(100, 60)": 119.7915, "(100, -60)": 96.1769, "(-100, -60)": 0.0, "(20, -200)": 0.0, "without_psi": 27.3861, "across": 98.6408},
    "fx": {
        "single_up": 172_390, "single_down": 255_668, "e_up": 196_532, "e_down": 231_449, "j_up": 170_973, "j_down": 262_117,
        "cross_raw": 407_375, "cross_scaled": 271_583, "ratio_raw": 1.5934, "ratio_scaled": 1.0622, "ideal": 1.6492,
    },
    "overlap": {
        "long ATM call worst": 1_074_370, "long ATM call charge": 2_915_592, "short ATM call worst": 4_124_371,
        "short ATM call charge": 4_756_814, "long overstatement": 1_841_222, "short overstatement": 632_443, "hedged worst": 1_841_222,
    },
    "book": {
        "ALPHA_up": 1_208_779, "ALPHA_down": 1_841_222, "BETA_up": 856_864, "BETA_down": 1_336_907, "GAMMA_up": -1_284_821,
        "GAMMA_down": -1_915_652, "INDEX_up": 124_057, "INDEX_down": 261_403, "medium": 2_219_476, "high": 2_201_399, "low": 2_237_408,
        "medium_k8": 2_173_496, "high_k8": 2_147_267, "low_k8": 2_199_413, "medium_k12": 261_403, "sum_positive": 3_439_532,
    },
    "girr": {"r4_s": -38_165_314, "r4_up": 547_320, "r4_down": 921_671, "r4_proxy_up": 708_074, "r4_proxy_down": 719_953},
    "fail": {
        "fly_s": -806_596, "fly_up": -258_953, "fly_down": -54_221, "fly_capital": 0, "fly_worst": 249_066,
        "xch_sa": -5_568_157, "xch_sb": 4_332_342, "xch_up_a": 1_178_566, "xch_down_a": 1_692_059, "xch_delta": 3_070_504,
        "xch_curv": 2_466_579, "xch_total": 5_537_083, "xch_joint": 548_009, "xch_split": 8_804_503, "xch_value": -1_096_017,
    },
}  # fmt: skip
QUOTED_SELECTION = {
    "medium": (78.486, 84.214, "down", 90),
    "high": (72.111, 86.833, "down", 90),
    "low": (84.380, 81.511, "up", 70),
}
QUOTED_PERCENT = {"r4_forward": 4.081, "r4_forward_down": 2.837, "r1_forward": 1.005, "r1_forward_down": -0.202, "rw": 1.2021}


def assert_quoted(results: dict[str, dict[str, float]], sel: dict[str, object]) -> None:
    for section, expected in QUOTED.items():
        for key, value in expected.items():
            got = results[section][key]
            assert (round(got) if isinstance(value, int) else round(got, 4)) == value, (section, key, got)
    for scen, (exp_up, exp_down, exp_side, exp_sb) in QUOTED_SELECTION.items():
        got_up, got_down, got_side, got_sb = sel[scen]
        assert (round(got_up, 3), round(got_down, 3), got_side, round(got_sb)) == (exp_up, exp_down, exp_side, exp_sb), (scen, sel[scen])
    for key, value in QUOTED_PERCENT.items():
        assert round(results["girr"][key] * 100, 4 if key == "rw" else 3) == value, (key, results["girr"][key])
    assert round(results["fail"]["fly_worst_at"] * 100, 2) == -7.35


def main() -> dict[str, dict[str, float]]:
    singles = single_options()
    results = {
        "singles": {f"{k}|{kk}": vv for k, v in singles.items() for kk, vv in v.items()},
        "psi": psi_cases(),
    }
    sel = selection()
    results["fx"] = fx_scalar()
    results["overlap"] = overlap(singles)
    results["book"] = short_gamma_book()
    results["girr"] = girr_swaption()
    results["fail"] = failures()
    assert_quoted(results, sel)
    print("\nAll note 09 numbers verified.")
    return results


if __name__ == "__main__":
    main()
