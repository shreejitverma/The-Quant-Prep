"""Numbers for note 29, the FRTB Problem Set.

Thirty-six problems that span section 19, each solved twice: once by `frtb_engine` and once by an
independent route (the MAR formula written out again in plain arithmetic or exact fractions, a brute
force over the raw definition, a second implementation in another engine module, or a closed form).
Every number the note quotes is printed here and asserted.
All portfolios, model outputs and observation dates are hypothetical; parameters used by the
independent routes are typed in from the Basel text with their paragraph cites.

Run: python 19-FRTB-Mastery/code/frtb_29_problem_set.py
"""

from __future__ import annotations

import itertools
import math
import sys
from datetime import date, timedelta
from fractions import Fraction
from pathlib import Path
from statistics import NormalDist

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))

from frtb_engine.core import RiskClass, RiskMeasure, Scenario, Sensitivity  # noqa: E402
from frtb_engine.cva import ba_cva  # noqa: E402
from frtb_engine.ima import backtest as bt  # noqa: E402
from frtb_engine.ima import capital as cap  # noqa: E402
from frtb_engine.ima import drc_ima, es, nmrf, pla, rfet, ssrm_eu, stress  # noqa: E402
from frtb_engine.ima.types import BroadRiskClass, Zone  # noqa: E402
from frtb_engine.rules import boundary, validation  # noqa: E402
from frtb_engine.rules import desk_eligibility as de  # noqa: E402
from frtb_engine.sa import allocation, rrao, ssa  # noqa: E402
from frtb_engine.sa import drc as sa_drc  # noqa: E402
from frtb_engine.sa import params as P  # noqa: E402
from frtb_engine.sa.sbm import SbmConfig, sbm_capital  # noqa: E402

N01 = NormalDist()
CONFIG = SbmConfig(reporting_currency="USD", girr_sqrt2=True, fx_sqrt2=True)
BP = 1e-4
D, V, C = RiskMeasure.DELTA, RiskMeasure.VEGA, RiskMeasure.CURVATURE
SCENARIOS = (Scenario.MEDIUM, Scenario.HIGH, Scenario.LOW)


def check(label: str, engine: float, independent: float, tol: float = 1e-9, fmt: str = ",.4f") -> float:
    """Print one number and assert that the engine and the independent route agree (relative tolerance)."""
    scale = max(1.0, abs(independent))
    assert abs(engine - independent) <= tol * scale, f"{label}: engine {engine!r} != independent {independent!r}"
    print(f"  {label}: {engine:{fmt}}")
    return engine


def header(number: int, title: str) -> None:
    print(f"\nP{number}. {title}")


# ---------------------------------------------------------------------------
# Independent SbM arithmetic: the MAR21.4 to MAR21.6 formulas written as plain loops
# ---------------------------------------------------------------------------


def scen(rho: float, scenario: Scenario) -> float:
    """MAR21.6: high = min(1.25 rho, 1); low = max(2 rho - 1, 0.75 rho)."""
    if scenario is Scenario.HIGH:
        return min(1.25 * rho, 1.0)
    if scenario is Scenario.LOW:
        return max(2.0 * rho - 1.0, 0.75 * rho)
    return rho


def kb_by_hand(ws: list[float], rho) -> float:
    """MAR21.4(4): K_b = sqrt(max(0, sum_k WS_k^2 + sum_{k != l} rho_kl WS_k WS_l)); rho is a function of (k, l)."""
    total = sum(w * w for w in ws)
    for k, l in itertools.permutations(range(len(ws)), 2):  # noqa: E741
        total += rho(k, l) * ws[k] * ws[l]
    return math.sqrt(max(total, 0.0))


def across_by_hand(kb: list[float], sb: list[float], gamma) -> tuple[float, bool]:
    """MAR21.4(5): sqrt(sum K_b^2 + sum_{b != c} gamma_bc S_b S_c), with the S_b clip when the argument is negative."""

    def argument(s: list[float]) -> float:
        total = sum(k * k for k in kb)
        for b, c in itertools.permutations(range(len(kb)), 2):
            total += gamma(b, c) * s[b] * s[c]
        return total

    arg = argument(sb)
    if arg >= 0.0:
        return math.sqrt(arg), False
    clipped = [max(min(s, k), -k) for s, k in zip(sb, kb, strict=True)]
    return math.sqrt(max(argument(clipped), 0.0)), True


def engine_scenarios(book: list[Sensitivity]) -> dict[Scenario, float]:
    result = sbm_capital(book, CONFIG)
    return {s: result.scenario(s).total for s in SCENARIOS}


def girr(desk: str, trade: str, ccy: str, tenor: float, pv01: float) -> Sensitivity:
    return Sensitivity(desk, trade, RiskClass.GIRR, D, ccy, ccy, f"{tenor:g}", "OIS", pv01 / BP)


def equity(desk: str, trade: str, bucket: int, name: str, value: float) -> Sensitivity:
    return Sensitivity(desk, trade, RiskClass.EQUITY, D, str(bucket), name, "", "SPOT", value)


def equity_cvr(trade: str, bucket: int, name: str, up: float, down: float) -> Sensitivity:
    return Sensitivity("EQD", trade, RiskClass.EQUITY, C, str(bucket), name, cvr_up=up, cvr_down=down)


# ---------------------------------------------------------------------------
# Part A: the sensitivities-based method by hand (notes 04 to 10)
# ---------------------------------------------------------------------------

GIRR_RW = {2.0: 0.013, 5.0: 0.011, 10.0: 0.011}  # MAR21.42 Table 1
USD_PV01 = {2.0: 50_000.0, 5.0: -30_000.0}  # hypothetical: pay fixed 2y, receive fixed 5y (MAR21.19 sign: receiver is negative)
EUR_PV01_10Y = 20_000.0


def girr_ws(tenor: float, pv01: float) -> float:
    """Weighted sensitivity of a specified currency: s x RW / sqrt(2), with s = PV01 / 0.0001 (MAR21.19, MAR21.44)."""
    return pv01 / BP * GIRR_RW[tenor] / math.sqrt(2.0)


def girr_rho(t1: float, t2: float) -> float:
    """MAR21.46: max(exp(-0.03 |T1 - T2| / min(T1, T2)), 40%)."""
    return max(math.exp(-0.03 * abs(t1 - t2) / min(t1, t2)), 0.40)


def p01_girr_one_bucket() -> dict[Scenario, float]:
    header(1, "GIRR delta, one currency, a 2y-5y flattener")
    book = [girr("RATES", f"USD-{t:g}Y", "USD", t, pv) for t, pv in USD_PV01.items()]
    ws = [girr_ws(t, pv) for t, pv in USD_PV01.items()]
    rho = girr_rho(2.0, 5.0)
    assert abs(rho - math.exp(-0.045)) < 1e-15
    print(f"  WS(2y) = {ws[0]:,.2f}, WS(5y) = {ws[1]:,.2f}, rho(2y,5y) = {rho:.6f}")
    engine = engine_scenarios(book)
    out = {}
    for s in SCENARIOS:
        r = scen(rho, s)
        out[s] = check(f"K_b {s.value} (rho {r:.6f})", engine[s], kb_by_hand(ws, lambda k, l, r=r: r))  # noqa: E741
    assert max(out, key=out.get) is Scenario.LOW and sbm_capital(book, CONFIG).binding is Scenario.LOW
    unhedged = abs(ws[0])
    print(f"  2y leg alone: {unhedged:,.2f}; the 5y leg leaves {out[Scenario.LOW] / unhedged:.1%} of it")
    assert abs(sbm_capital(book[:1], CONFIG).capital - unhedged) < 1e-6
    return out


def p02_girr_two_buckets() -> tuple[list[Sensitivity], dict[Scenario, float]]:
    header(2, "GIRR delta across two currencies")
    book = [girr("USD-RATES", f"USD-{t:g}Y", "USD", t, pv) for t, pv in USD_PV01.items()]
    book.append(girr("EUR-RATES", "EUR-10Y", "EUR", 10.0, EUR_PV01_10Y))
    ws_usd = [girr_ws(t, pv) for t, pv in USD_PV01.items()]
    ws_eur = girr_ws(10.0, EUR_PV01_10Y)
    engine = engine_scenarios(book)
    out = {}
    for s in SCENARIOS:
        r, g = scen(girr_rho(2.0, 5.0), s), scen(0.50, s)  # MAR21.50: gamma = 50%
        k_usd = kb_by_hand(ws_usd, lambda k, l, r=r: r)  # noqa: E741
        value, alt = across_by_hand([k_usd, abs(ws_eur)], [sum(ws_usd), ws_eur], lambda b, c, g=g: g)
        assert not alt
        out[s] = check(f"GIRR delta {s.value} (gamma {g:.4f})", engine[s], value)
    print(f"  S_USD = {sum(ws_usd):,.2f}, S_EUR = K_EUR = {ws_eur:,.2f}")
    assert max(out, key=out.get) is Scenario.LOW
    spread = max(out.values()) / min(out.values()) - 1.0
    print(f"  spread between the largest and smallest scenario: {spread:.2%}")
    assert spread < 0.006
    return book, out


def p03_equity_delta() -> None:
    header(3, "Equity delta: a pair trade in bucket 8 and a long in bucket 5")
    positions = [(8, "ALPHA", 10e6), (8, "BETA", -8e6), (5, "GAMMA", 5e6)]
    book = [equity("EQD", n, b, n, v) for b, n, v in positions]
    rw = {8: 0.50, 5: 0.30}  # MAR21.77 Table 10
    rho_name = 0.25  # MAR21.78(2): buckets 5 to 8
    gamma = 0.15  # MAR21.80
    ws8 = [10e6 * rw[8], -8e6 * rw[8]]
    ws5 = 5e6 * rw[5]
    engine = engine_scenarios(book)
    out = {}
    for s in SCENARIOS:
        k8 = kb_by_hand(ws8, lambda k, l, s=s: scen(rho_name, s))  # noqa: E741
        value, _ = across_by_hand([k8, ws5], [sum(ws8), ws5], lambda b, c, s=s: scen(gamma, s))
        out[s] = check(f"equity delta {s.value}", engine[s], value, fmt=",.0f")
        if s is Scenario.MEDIUM:
            print(f"  medium K_8 = {k8:,.0f}, K_5 = {ws5:,.0f}, S_8 = {sum(ws8):,.0f}")
    assert max(out, key=out.get) is Scenario.LOW
    gross = sum(abs(v) * rw[b] for b, _, v in positions)
    print(f"  sum of |WS| = {gross:,.0f}; capital is {out[Scenario.LOW] / gross:.1%} of it")


def p04_fx_delta() -> None:
    header(4, "FX delta with a USD reporting currency")
    positions = {"EUR": 20e6, "JPY": -15e6, "PLN": 5e6}
    book = [Sensitivity("FXD", c, RiskClass.FX, D, c, c, "", "", v) for c, v in positions.items()]
    rw = {"EUR": 0.15 / math.sqrt(2.0), "JPY": 0.15 / math.sqrt(2.0), "PLN": 0.15}  # MAR21.87, MAR21.88
    ws = [positions[c] * rw[c] for c in positions]
    engine = engine_scenarios(book)
    out = {}
    for s in SCENARIOS:
        value, _ = across_by_hand([abs(w) for w in ws], ws, lambda b, c, s=s: scen(0.60, s))  # MAR21.89
        out[s] = check(f"FX delta {s.value}", engine[s], value, fmt=",.0f")
    print("  WS: " + ", ".join(f"{c} {w:,.0f}" for c, w in zip(positions, ws, strict=True)))
    assert max(out, key=out.get) is Scenario.LOW
    no_election = sbm_capital(book, SbmConfig(reporting_currency="USD", fx_sqrt2=False)).capital
    by_hand, _ = across_by_hand(
        [abs(v) * 0.15 for v in positions.values()], [v * 0.15 for v in positions.values()], lambda b, c: scen(0.60, Scenario.LOW)
    )
    check("without the sqrt(2) election", no_election, by_hand, fmt=",.0f")


def p05_csr_delta() -> None:
    header(5, "CSR non-securitisation delta: bond against CDS, and a second issuer")
    cs01 = {("ACME", "BOND"): 12_000.0, ("ACME", "CDS"): -10_000.0, ("BOLT", "BOND"): 6_000.0}  # per bp, all 5y, bucket 4
    book = [Sensitivity("CREDIT", f"{n}-{c}", RiskClass.CSR_NS, D, "4", n, "5", c, v / BP) for (n, c), v in cs01.items()]
    rw = 0.03  # MAR21.53 Table 4, bucket 4
    keys = list(cs01)
    ws = [v / BP * rw for v in cs01.values()]

    def rho(k: int, l: int, s: Scenario) -> float:  # noqa: E741
        name = 1.0 if keys[k][0] == keys[l][0] else 0.35  # MAR21.54(1)
        basis = 1.0 if keys[k][1] == keys[l][1] else 0.999  # MAR21.54(3); the tenor term is 1 (same 5y point)
        return scen(name * basis, s)

    engine = engine_scenarios(book)
    out = {s: check(f"CSR delta {s.value}", engine[s], kb_by_hand(ws, lambda k, l, s=s: rho(k, l, s)), fmt=",.0f") for s in SCENARIOS}  # noqa: E741
    assert max(out, key=out.get) is Scenario.HIGH
    print(f"  ACME net WS if bond and CDS netted fully: {abs(sum(ws[:2])):,.0f}")
    acme = kb_by_hand(ws[:2], lambda k, l: 0.999)  # noqa: E741
    check("ACME alone, medium scenario (rho 99.9%)", sbm_capital(book[:2], CONFIG).scenario(Scenario.MEDIUM).total, acme, fmt=",.0f")
    low_acme = kb_by_hand(ws[:2], lambda k, l: scen(0.999, Scenario.LOW))  # noqa: E741
    check("ACME alone, low scenario (rho 99.8%)", sbm_capital(book[:2], CONFIG).scenario(Scenario.LOW).total, low_acme, fmt=",.0f")
    print(f"  the basis correlation charges {low_acme / abs(sum(ws[:2])) - 1.0:.1%} more than full netting")


def p06_vega() -> None:
    header(6, "Vega risk weights and an equity calendar spread")
    horizons = {  # MAR21.92 Table 13
        "GIRR": (RiskClass.GIRR, "", 60),
        "CSR non-sec": (RiskClass.CSR_NS, "", 120),
        "equity large cap": (RiskClass.EQUITY, "8", 20),
        "equity small cap": (RiskClass.EQUITY, "9", 60),
        "commodity": (RiskClass.COMMODITY, "", 120),
        "FX": (RiskClass.FX, "", 40),
    }
    for name, (rc, bucket, lh) in horizons.items():
        check(f"RW vega {name} (LH {lh})", P.vega_risk_weight(rc, bucket), min(0.55 * math.sqrt(lh / 10.0), 1.0), fmt=".4%")
    vega_1y, vega_3y = 400_000.0, -300_000.0  # vega x implied volatility, name XYZ in bucket 8
    book = [
        Sensitivity("EQD", "CAL-1Y", RiskClass.EQUITY, V, "8", "XYZ", "1", "", vega_1y),
        Sensitivity("EQD", "CAL-3Y", RiskClass.EQUITY, V, "8", "XYZ", "3", "", vega_3y),
    ]
    rw = 0.55 * math.sqrt(2.0)
    rho = math.exp(-0.01 * abs(1.0 - 3.0) / 1.0)  # MAR21.93: option maturity term; the delta term is 1 for one name
    ws = [vega_1y * rw, vega_3y * rw]
    engine = engine_scenarios(book)
    out = {s: check(f"equity vega {s.value}", engine[s], kb_by_hand(ws, lambda k, l, s=s: scen(rho, s)), fmt=",.0f") for s in SCENARIOS}  # noqa: E741
    print(f"  rho(1y,3y) = {rho:.6f}; low-scenario rho = {scen(rho, Scenario.LOW):.6f}")
    assert max(out, key=out.get) is Scenario.LOW


def curvature_side(cvr: list[float], rho: float) -> float:
    """MAR21.5(3): sqrt(max(0, sum max(CVR_k, 0)^2 + sum_{k != l} rho CVR_k CVR_l psi)), psi = 0 only if both are negative."""
    total = sum(max(c, 0.0) ** 2 for c in cvr)
    for k, l in itertools.permutations(range(len(cvr)), 2):  # noqa: E741
        psi = 0.0 if (cvr[k] < 0.0 and cvr[l] < 0.0) else 1.0
        total += rho * cvr[k] * cvr[l] * psi
    return math.sqrt(max(total, 0.0))


def p07_curvature_signs() -> None:
    header(7, "Curvature sign traps on one risk factor")
    cases = {
        "long gamma (gain beyond delta both ways)": (-40.0, -90.0),
        "short gamma (loss beyond delta both ways)": (120.0, 30.0),
        "loss beyond delta on the down shock only": (-20.0, 50.0),
        "loss beyond delta on the down shock only, smaller up gain": (-15.0, 70.0),
    }
    for name, (up, down) in cases.items():
        engine = sbm_capital([equity_cvr("T", 8, "XYZ", up, down)], CONFIG).capital
        check(f"{name}: CVR+ {up:+.0f}, CVR- {down:+.0f}", engine, max(max(up, 0.0), max(down, 0.0)), fmt=",.1f")


def p08_curvature_psi() -> None:
    header(8, "Curvature within a bucket: the psi function")
    rho_delta = 0.25  # MAR21.78(2), bucket 8
    cases = {"short A 100, long B 60": (100.0, -60.0), "long A 100, short B 60": (-100.0, 60.0), "long both": (-100.0, -60.0)}
    for name, (a, b) in cases.items():
        book = [equity_cvr("A", 8, "A", a, a), equity_cvr("B", 8, "B", b, b)]
        result = sbm_capital(book, CONFIG)
        for s in SCENARIOS:
            rho = scen(rho_delta**2, s)  # MAR21.100: the delta correlation squared, then the MAR21.6 scenario adjustment
            check(f"{name}, {s.value} (rho {rho:.6f})", result.scenario(s).total, curvature_side([a, b], rho), fmt=",.4f")
    offset_same_name = sbm_capital([equity_cvr("A1", 8, "A", 100.0, 100.0), equity_cvr("A2", 8, "A", -60.0, -60.0)], CONFIG).capital
    check("short 100 and long 60 on the same name", offset_same_name, 40.0, fmt=",.1f")


def p09_non_psd() -> None:
    header(9, "The published GIRR Table 2 is not positive semidefinite")
    published = np.array(P.GIRR_TABLE2_PUBLISHED) / 100.0
    formula = np.array([[P.girr_tenor_correlation(a, b) for b in P.GIRR_TENORS] for a in P.GIRR_TENORS])
    assert np.abs(published - formula).max() <= 0.0005 + 1e-12  # Table 2 is the formula rounded to 0.1%
    values, vectors = np.linalg.eigh(published)
    witness = vectors[:, 0]
    quadratic = 0.0  # independent route: the quadratic form as a double loop over the published entries
    for i, row in enumerate(P.GIRR_TABLE2_PUBLISHED):
        for j, entry in enumerate(row):
            quadratic += witness[i] * (entry / 100.0) * witness[j]
    check("smallest eigenvalue of Table 2 as published", float(values[0]), quadratic, tol=1e-9, fmt=".6f")
    assert quadratic < 0.0
    formula_min = float(np.linalg.eigvalsh(formula)[0])
    print(f"  smallest eigenvalue of the unrounded formula matrix: {formula_min:.6f}")
    assert formula_min < 0.0  # rounding is not the cause
    unfloored = np.array([[math.exp(-0.03 * abs(a - b) / min(a, b)) for b in P.GIRR_TENORS] for a in P.GIRR_TENORS])
    print(f"  smallest eigenvalue without the 40% floor: {float(np.linalg.eigvalsh(unfloored)[0]):.6f}")
    # Consequence: a book of ten non-zero weighted sensitivities whose K_b is zero under the medium scenario.
    w = np.linalg.eigh(formula)[1][:, 0]
    pv01 = [float(w[i]) * 1e4 / (P.GIRR_RW[t] / math.sqrt(2.0)) for i, t in enumerate(P.GIRR_TENORS)]  # WS_k = 1e8 x w_k
    book = [girr("RATES", f"T{t:g}", "USD", t, pv) for t, pv in zip(P.GIRR_TENORS, pv01, strict=True)]
    medium = sbm_capital(book, CONFIG).scenario(Scenario.MEDIUM).total
    check("K_b (medium) of the witness book", medium, 0.0, fmt=",.2f")
    gross = sum(abs(float(x)) * 1e8 for x in w)
    print(f"  that book carries {gross:,.0f} of gross weighted sensitivity")
    assert gross > 1e8


def p10_alternative_specification() -> None:
    header(10, "Negative square-root argument: the S_b clip")
    n = 20
    rw = {9: 0.70, 10: 0.50}  # MAR21.77: small cap emerging and small cap advanced
    rho = {9: 0.075, 10: 0.125}  # MAR21.78(2)
    unit = {9: 1e6 / rw[9], 10: -1e6 / rw[10]}  # market value per name so that every |WS| is 1,000,000
    book = [equity("EQD", f"EM{i}", 9, f"EM{i}", unit[9]) for i in range(n)]
    book += [equity("EQD", f"AD{i}", 10, f"AD{i}", unit[10]) for i in range(n)]
    result = sbm_capital(book, CONFIG)
    for s in SCENARIOS:
        g = scen(0.15, s)  # MAR21.80(1)
        kb = [1e6 * math.sqrt(n + n * (n - 1) * scen(rho[b], s)) for b in (9, 10)]  # closed form for n equal weights
        sb = [n * 1e6, -n * 1e6]
        raw = kb[0] ** 2 + kb[1] ** 2 + 2.0 * g * sb[0] * sb[1]
        value, alt = across_by_hand(kb, sb, lambda b, c, g=g: g)
        measure = result.scenario(s).get(RiskClass.EQUITY, D)
        assert measure is not None and measure.alternative_sb is alt
        check(f"{s.value}: raw argument {raw / 1e12:+.2f}e12, clip used {alt}; capital", measure.capital, value, fmt=",.0f")
    assert result.scenario(Scenario.MEDIUM).get(RiskClass.EQUITY, D).alternative_sb
    assert result.binding is Scenario.HIGH

    # The jump at the switching point. In units of 1e12 the raw argument for n names a side is
    # 2n + n(n - 1)(rho_9 + rho_10) - 2 gamma n^2, in exact fractions per scenario:
    # medium 1.8n - 0.1n^2 (zero at n = 18), high 1.75n - 0.125n^2 (zero at n = 14), low 1.85n - 0.075n^2.
    exact_rho = {9: Fraction(3, 40), 10: Fraction(1, 8)}

    def exact_scen(r: Fraction, s: Scenario) -> Fraction:
        if s is Scenario.HIGH:
            return min(Fraction(5, 4) * r, Fraction(1))
        if s is Scenario.LOW:
            return max(2 * r - 1, Fraction(3, 4) * r)
        return r

    def requirement_by_hand(m: int) -> tuple[float, Scenario]:
        """The largest of the three scenarios (MAR21.6), the clip decided on the exact argument (MAR21.4(5)(b))."""
        by_scenario = {}
        for s in SCENARIOS:
            r9, r10, g = exact_scen(exact_rho[9], s), exact_scen(exact_rho[10], s), exact_scen(Fraction(3, 20), s)
            k2 = [m + m * (m - 1) * r9, m + m * (m - 1) * r10]
            raw = k2[0] + k2[1] - 2 * g * m * m
            if raw >= 0:
                by_scenario[s] = 1e6 * math.sqrt(raw)
            else:  # S_b clipped to +K_9 and -K_10
                by_scenario[s] = 1e6 * math.sqrt(float(k2[0] + k2[1]) - 2.0 * float(g) * math.sqrt(float(k2[0] * k2[1])))
        binding = max(by_scenario, key=by_scenario.get)
        return by_scenario[binding], binding

    assert Fraction(18, 10) * 18 - Fraction(1, 10) * 18**2 == 0
    assert Fraction(7, 4) * 14 - Fraction(1, 8) * 14**2 == 0
    by_size: dict[int, float] = {}
    for m in (14, 15):
        small = [equity("EQD", f"EM{i}", 9, f"EM{i}", unit[9]) for i in range(m)] + [
            equity("EQD", f"AD{i}", 10, f"AD{i}", unit[10]) for i in range(m)
        ]
        engine = sbm_capital(small, CONFIG)
        value, binding = requirement_by_hand(m)
        assert engine.binding is binding
        by_size[m] = check(f"capital with {m} names a side ({binding.value} scenario binds)", engine.capital, value, fmt=",.0f")
    assert requirement_by_hand(14)[1] is Scenario.LOW and requirement_by_hand(15)[1] is Scenario.HIGH
    jump = by_size[15] / by_size[14]
    print(f"  capital with 15 names a side is {jump:.2f} times capital with 14")
    assert abs(jump - 2.45) < 0.005


def p11_allocation(book: list[Sensitivity], totals: dict[Scenario, float]) -> None:
    header(11, "Allocating the P2 requirement to its two desks")
    euler = allocation.euler_allocation(book, config=CONFIG)
    assert euler.scenario is Scenario.LOW
    r, g = scen(girr_rho(2.0, 5.0), Scenario.LOW), scen(0.50, Scenario.LOW)
    ws_usd = [girr_ws(t, pv) for t, pv in USD_PV01.items()]
    ws_eur = girr_ws(10.0, EUR_PV01_10Y)
    k_usd = kb_by_hand(ws_usd, lambda k, l: r)  # noqa: E741
    total = totals[Scenario.LOW]
    by_hand = {  # x dC/dx for a one-bucket desk: (K_b^2 + gamma S_b S_c) / C
        "USD-RATES": (k_usd**2 + g * sum(ws_usd) * ws_eur) / total,
        "EUR-RATES": (ws_eur**2 + g * sum(ws_usd) * ws_eur) / total,
    }
    for desk, value in by_hand.items():
        check(f"Euler {desk}", euler[desk], value, tol=1e-8, fmt=",.2f")
    check("Euler contributions add up to", euler.allocated, total, tol=1e-9, fmt=",.2f")
    standalone = allocation.standalone_allocation(book, config=CONFIG)
    usd_alone = kb_by_hand(ws_usd, lambda k, l: scen(girr_rho(2.0, 5.0), Scenario.LOW))  # noqa: E741
    check("standalone USD-RATES (binds in low)", standalone["USD-RATES"], usd_alone, fmt=",.2f")
    check("standalone EUR-RATES", standalone["EUR-RATES"], abs(ws_eur), fmt=",.2f")
    check("diversification benefit (standalone sum minus total)", -standalone.unallocated, usd_alone + abs(ws_eur) - total, fmt=",.2f")
    incremental = allocation.incremental_allocation(book, config=CONFIG)
    check("incremental USD-RATES", incremental["USD-RATES"], total - abs(ws_eur), fmt=",.2f")
    check("incremental EUR-RATES", incremental["EUR-RATES"], total - usd_alone, fmt=",.2f")
    check("unallocated by the incremental method", incremental.unallocated, total - (2 * total - abs(ws_eur) - usd_alone), fmt=",.2f")


# ---------------------------------------------------------------------------
# Part B: DRC, RRAO and the simplified approach (notes 11 to 13)
# ---------------------------------------------------------------------------

CORP = "corporates"


def p12_drc_netting_hbr() -> None:
    header(12, "Standardised DRC: maturity scaling, netting and the hedge benefit ratio")
    positions = [
        sa_drc.DrcPosition("CREDIT", "A-BOND", "A", CORP, "BBB", "SENIOR", 10e6, -0.4e6, 5.0),
        sa_drc.DrcPosition("CREDIT", "A-CDS", "A", CORP, "BBB", "SENIOR", -6e6, 0.0, 0.5),
        sa_drc.DrcPosition("CREDIT", "B-CDS", "B", CORP, "BB", "SENIOR", -4e6, 0.0, 1.0),
    ]
    result = sa_drc.drc_non_securitisation(positions).bucket(CORP)
    long_a = max(0.75 * 10e6 - 0.4e6, 0.0)  # MAR22.11, LGD 75% (MAR22.12)
    short_a = 0.75 * 6e6 * 0.5  # MAR22.15: six months of the one-year horizon
    net_a = long_a - short_a
    short_b = 0.75 * 4e6
    hbr = net_a / (net_a + short_b)  # MAR22.23
    capital = max(0.06 * net_a - hbr * 0.15 * short_b, 0.0)  # MAR22.24 Table 2, MAR22.25
    check("net long JTD of A", result.net_long, net_a, fmt=",.0f")
    check("net short JTD of B", result.net_short, short_b, fmt=",.0f")
    check("HBR", result.hbr, hbr, fmt=".6f")
    check("DRC", result.capital, capital, fmt=",.2f")
    no_hedge = sa_drc.drc_non_securitisation(positions[:2]).capital
    check("DRC without the short in B", no_hedge, 0.06 * net_a, fmt=",.0f")
    print(f"  the short in B removes {1.0 - capital / (0.06 * net_a):.1%} of the charge")
    floor = sa_drc.DrcPosition("CREDIT", "A-CDS", "A", CORP, "BBB", "SENIOR", -6e6, 0.0, 1 / 12)
    floored = sa_drc.drc_non_securitisation([positions[0], floor]).bucket(CORP).net_long
    check("one-month hedge: weight floored at 3 months, net long of A", floored, long_a - 0.75 * 6e6 * 0.25, fmt=",.0f")


def p13_drc_seniority() -> None:
    header(13, "Standardised DRC: seniority decides whether a short offsets")

    def pair(long_seniority: str, short_seniority: str) -> float:
        book = [
            sa_drc.DrcPosition("CREDIT", "L", "A", CORP, "BB", long_seniority, 10e6, 0.0, 1.0),
            sa_drc.DrcPosition("CREDIT", "S", "A", CORP, "BB", short_seniority, -10e6, 0.0, 1.0),
        ]
        return sa_drc.drc_non_securitisation(book).capital

    lgd = {"SENIOR": 0.75, "EQUITY": 1.00}
    # Long senior bond, short equity: the short is junior to the long, so it offsets (MAR22.19).
    net_long = max(lgd["SENIOR"] * 10e6 - lgd["EQUITY"] * 10e6, 0.0)
    net_short = max(lgd["EQUITY"] * 10e6 - lgd["SENIOR"] * 10e6, 0.0)
    hbr = net_long / (net_long + net_short)
    check("long senior bond, short equity", pair("SENIOR", "EQUITY"), max(0.15 * net_long - hbr * 0.15 * net_short, 0.0), fmt=",.0f")
    # Long equity, short senior bond: no offset; both legs stay, HBR = 10 / 17.5.
    long_jtd, short_jtd = 10e6, 7.5e6
    hbr = long_jtd / (long_jtd + short_jtd)
    check("long equity, short senior bond", pair("EQUITY", "SENIOR"), 0.15 * long_jtd - hbr * 0.15 * short_jtd, fmt=",.0f")
    print(f"  HBR in the second case: {hbr:.6f}")


def p14_drc_not_subadditive() -> None:
    header(14, "Standardised DRC is not sub-additive across desks")
    desk_1 = [
        sa_drc.DrcPosition("D1", "L", "A", CORP, "CCC", "EQUITY", 10e6, 0.0, 1.0),
        sa_drc.DrcPosition("D1", "S", "B", CORP, "CCC", "EQUITY", -10e6, 0.0, 1.0),
    ]
    desk_2 = [sa_drc.DrcPosition("D2", "S", "C", CORP, "AAA", "EQUITY", -90e6, 0.0, 1.0)]
    d1 = check("desk 1 alone", sa_drc.drc_non_securitisation(desk_1).capital, 0.5 * 10e6 - Fraction(1, 2) * 0.5 * 10e6, fmt=",.0f")
    d2 = check("desk 2 alone", sa_drc.drc_non_securitisation(desk_2).capital, 0.0, fmt=",.0f")
    hbr = Fraction(10, 110)
    together = float(Fraction(5_000_000) - hbr * (Fraction(5_000_000) + Fraction(450_000)))  # RW 50% and 0.5%
    both = check("both desks together", sa_drc.drc_non_securitisation(desk_1 + desk_2).capital, together, fmt=",.2f")
    assert both > d1 + d2
    print(f"  HBR falls from 0.5 to {float(hbr):.6f}; the whole exceeds the sum of the parts by {both - d1 - d2:,.2f}")


def p15_rrao() -> None:
    header(15, "RRAO: classify, then charge gross notional")
    trades = {  # name: (traits, gross notional, back to back, listed or clearable)
        "variance swap": (rrao.RraoTraits(exotic_underlying=True), 50e6, False, False),
        "Bermudan swaption": (rrao.RraoTraits(has_vega_or_curvature=True, vanilla_replicable=False), 200e6, False, False),
        "barrier option, back to back": (rrao.RraoTraits(has_vega_or_curvature=True, vanilla_replicable=False), 100e6, True, False),
        "listed Asian option": (rrao.RraoTraits(has_vega_or_curvature=True, vanilla_replicable=False), 80e6, False, True),
        "listed weather future": (rrao.RraoTraits(exotic_underlying=True), 20e6, False, True),
        "European swaption": (rrao.RraoTraits(has_vega_or_curvature=True, vanilla_replicable=True), 300e6, False, False),
    }
    expected_class = {"variance swap": "EXOTIC", "Bermudan swaption": "OTHER", "barrier option, back to back": "OTHER",
                      "listed Asian option": "OTHER", "listed weather future": "EXOTIC", "European swaption": ""}  # fmt: skip
    by_hand = {"variance swap": 0.01 * 50e6, "Bermudan swaption": 0.001 * 200e6, "barrier option, back to back": 0.0,
               "listed Asian option": 0.0, "listed weather future": 0.01 * 20e6, "European swaption": 0.0}  # fmt: skip
    positions = []
    for name, (traits, notional, b2b, listed) in trades.items():
        kind = rrao.classify(traits)
        assert kind == expected_class[name], name
        if kind:
            positions.append(rrao.RraoPosition("EXO", name, kind, notional, b2b, listed))
    result = rrao.rrao_capital(positions)
    for line in result.lines:
        check(f"{line.trade_id} ({line.kind}{', excluded' if line.excluded else ''})", line.add_on, by_hand[line.trade_id], fmt=",.0f")
    check("RRAO total", result.capital, sum(by_hand.values()), fmt=",.0f")
    hedged = [rrao.RraoPosition("EXO", "VS-LONG", "EXOTIC", 50e6), rrao.RraoPosition("EXO", "VS-SHORT", "EXOTIC", 49e6)]
    check("variance swap hedged with a 49m near-match", rrao.rrao_capital(hedged).capital, 0.01 * (50e6 + 49e6), fmt=",.0f")
    with_hedge = rrao.rrao_capital(positions + [rrao.RraoPosition("EXO", "VS-HEDGE", "EXOTIC", 49e6)]).capital
    check("RRAO total with the near-match hedge (MAR23.7 FAQ1)", with_hedge, sum(by_hand.values()) + 0.01 * 49e6, fmt=",.0f")


def p16_ssa() -> None:
    header(16, "Simplified standardised approach on a small book")
    eq = check("equity (one market: long 10m, short 4m)", ssa.equity_capital({"US": [10e6, -4e6]}), 0.08 * 14e6 + 0.08 * 6e6, fmt=",.0f")
    fx = check(
        "FX (long EUR 8m, short JPY 5m, gold 1m)",
        ssa.fx_capital({"EUR": 8e6, "JPY": -5e6}, gold=1e6),
        0.08 * (max(8e6, 5e6) + 1e6),
        fmt=",.0f",
    )
    cm = check(
        "commodity (long 6m, short 2m of one commodity)", ssa.commodity_capital({"WTI": (6e6, 2e6)}), 0.15 * 4e6 + 0.03 * 8e6, fmt=",.0f"
    )
    result = ssa.simplified_capital(equity=eq, commodity=cm, fx=fx)
    by_hand = 3.50 * eq + 1.90 * cm + 1.20 * fx  # MAR40.2
    check("SSA total after the scaling factors", result.capital, by_hand, fmt=",.0f")
    print(f"  unscaled sum {eq + fx + cm:,.0f}; the scalars multiply it by {by_hand / (eq + fx + cm):.3f}")


# ---------------------------------------------------------------------------
# Part C: the internal models approach (notes 14 to 21)
# ---------------------------------------------------------------------------


def tail_average(quantile, alpha: float, steps: int = 200_000) -> float:
    """ES as the average of the loss quantile over confidence levels above alpha (midpoint rule)."""
    width = (1.0 - alpha) / steps
    return sum(quantile(alpha + (i + 0.5) * width) for i in range(steps)) / steps


def p17_es_versus_var() -> None:
    header(17, "97.5% ES against 99% VaR")
    es_n = check("normal ES 97.5%", es.normal_es(0.975), tail_average(N01.inv_cdf, 0.975), tol=1e-5, fmt=".4f")
    var_n = check("normal VaR 99%", es.normal_var(0.99), N01.inv_cdf(0.99), fmt=".4f")
    print(f"  ratio ES/VaR for a normal: {es_n / var_n:.4f}")
    nu = 3.0

    # Closed form for Student-t with 3 degrees of freedom: quantile of F(x) = 1/2 + (atan(u) + u / (1 + u^2)) / pi, u = x / sqrt(3).
    def t3_cdf(x: float) -> float:
        u = x / math.sqrt(3.0)
        return 0.5 + (math.atan(u) + u / (1.0 + u * u)) / math.pi

    def t3_quantile(p: float) -> float:
        lo, hi = 0.0, 1e4
        for _ in range(200):
            mid = 0.5 * (lo + hi)
            lo, hi = (mid, hi) if t3_cdf(mid) < p else (lo, mid)
        return 0.5 * (lo + hi)

    var_t = check("Student-t(3) VaR 99%", es.student_t_var(0.99, nu), t3_quantile(0.99), tol=1e-6, fmt=".4f")
    q = t3_quantile(0.975)
    density = 2.0 / (math.pi * math.sqrt(3.0) * (1.0 + q * q / 3.0) ** 2)
    es_closed = density * (nu + q * q) / ((nu - 1.0) * 0.025)  # ES of a Student-t: f(q) (nu + q^2) / ((nu - 1)(1 - alpha))
    es_t = check("Student-t(3) ES 97.5%", es.student_t_es(0.975, nu), es_closed, tol=1e-6, fmt=".4f")
    print(f"  ratio ES/VaR for Student-t(3): {es_t / var_t:.4f}")
    assert es_t / var_t > es_n / var_n


def p18_lh_cascade() -> None:
    header(18, "The liquidity-horizon cascade")
    levels = [10.0, 7.0, 5.0, 3.0, 1.0]  # ES_T(P, j): 10-day ES with only factors of horizon >= LH_j shocked
    result = es.cascade(levels)
    horizons = [10, 20, 40, 60, 120]  # MAR33.4
    by_hand = math.sqrt(levels[0] ** 2 + sum(levels[j] ** 2 * Fraction(horizons[j] - horizons[j - 1], 10) for j in range(1, 5)))
    check("liquidity-adjusted ES", result.total, by_hand, fmt=".4f")
    assert abs(by_hand - math.sqrt(223.0)) < 1e-12
    print(f"  uplift over the 10-day ES: {by_hand / levels[0]:.4f}; all factors at 120 days would give {math.sqrt(12.0):.4f}")
    check("every factor at 120 days", es.cascade([10.0] * 5).total, 10.0 * math.sqrt(12.0), fmt=".4f")
    cases = {  # (category, instrument maturity in days) -> horizon, reasoned from MAR33.12 Table 2 and FAQ4
        ("interest rate: specified currencies", None): 10,
        ("interest rate: volatility", None): 60,
        ("interest rate: volatility", 30.0): 40,
        ("credit spread: corporate (HY)", None): 60,
        ("equity price (small cap): volatility", 15.0): 20,
        ("fx: volatility", 5.0): 10,
    }
    for (category, maturity), expected in cases.items():
        got = es.liquidity_horizon(category, maturity)
        table = es.LH_BY_CATEGORY[category]
        capped = table if maturity is None else min(table, next(h for h in horizons if h >= maturity))
        assert got == capped == expected, (category, maturity, got, capped, expected)
        print(f"  LH of {category}" + (f" on a {maturity:g}-day instrument" if maturity else "") + f": {got}")


def p19_stress_calibration() -> None:
    header(19, "Stress-calibrated ES and the 75% test")
    check("ES with ratio 12/10", stress.stress_calibrated_es(30.0, 12.0, 10.0), 30.0 * 12.0 / 10.0, fmt=".2f")
    check("ES with ratio 12/13 floored at 1", stress.stress_calibrated_es(30.0, 12.0, 13.0), 30.0, fmt=".2f")
    reduced = [9.0, 9.0, 9.0, 9.0, 9.0, 9.0, 3.0, 3.0, 3.0, 3.0, 3.0, 3.0]
    full = [10.0, 10.0, 10.0, 10.0, 10.0, 10.0, 6.0, 6.0, 6.0, 6.0, 6.0, 6.0]
    average_of_ratios = float(sum(Fraction(int(r), int(f)) for r, f in zip(reduced, full, strict=True)) / 12)
    check("coverage, average of 12 weekly ratios", stress.reduced_set_coverage(reduced, full), average_of_ratios, fmt=".4f")
    ratio_of_averages = sum(reduced) / sum(full)
    print(f"  ratio of the averages instead: {ratio_of_averages:.4f}")
    assert not stress.reduced_set_passes(reduced, full) and average_of_ratios < 0.75 <= ratio_of_averages


def p20_imcc() -> float:
    header(20, "IMCC from the ES triples")
    portfolio = cap.EsTriple(30.0, 12.0, 10.0)
    classes = {
        BroadRiskClass.INTEREST_RATE: cap.EsTriple(16.0, 6.0, 5.0),
        BroadRiskClass.CREDIT_SPREAD: cap.EsTriple(12.0, 5.0, 4.0),
        BroadRiskClass.EQUITY: cap.EsTriple(12.0, 4.0, 5.0),
        BroadRiskClass.FX: cap.EsTriple(8.0, 3.0, 3.0),
        BroadRiskClass.COMMODITY: cap.EsTriple(4.0, 2.5, 2.0),
    }
    result = cap.imcc_from_es(portfolio, classes)
    unconstrained = Fraction(30) * Fraction(12, 10)
    constrained = Fraction(16) * Fraction(6, 5) + Fraction(12) * Fraction(5, 4) + Fraction(12) + Fraction(8) + Fraction(4) * Fraction(5, 4)
    check("IMCC(C)", result.unconstrained, float(unconstrained), fmt=".2f")
    check("sum of IMCC(C_i)", result.constrained, float(constrained), fmt=".2f")
    total = check("IMCC", result.total, float((unconstrained + constrained) / 2), fmt=".2f")
    print(f"  IMCC / IMCC(C) = {total / float(unconstrained):.4f}: half of the cross-class diversification is disallowed")
    return total


def class_names() -> None:
    """Guard: the enum names used above exist (fails loudly if the engine renames a broad risk class)."""
    assert {c.name for c in BroadRiskClass} >= {"INTEREST_RATE", "CREDIT_SPREAD", "EQUITY", "FX", "COMMODITY"}


def rfet_brute(days: list[date], assessment: date, minimum: int = 24) -> tuple[bool, bool, int]:
    """MAR31.13 from the definition: distinct days in the last 365, every 90-day window inside it counted one by one."""
    first = assessment - timedelta(days=364)
    kept = {d.toordinal() for d in days if first <= d <= assessment}
    worst = min(sum(1 for o in kept if start <= o < start + 90) for start in range(first.toordinal(), assessment.toordinal() - 89 + 1))
    return (len(kept) >= minimum and worst >= 4), len(kept) >= 100, worst


def p21_rfet() -> None:
    header(21, "RFET counting edge cases")
    assessment = date(2026, 12, 31)
    first = assessment - timedelta(days=364)
    every_15 = [first + timedelta(days=7 + 15 * i) for i in range(24)]
    gap = [first + timedelta(days=i) for i in range(0, 135, 9)] + [first + timedelta(days=i) for i in range(218, 353, 9)]
    hole = (gap[15] - gap[14]).days - 1
    assert hole == 91, hole  # days 127 to 217 carry no observation
    cluster_100 = [first + timedelta(days=i) for i in range(100)]
    cluster_99 = cluster_100[:99]
    duplicates = [first + timedelta(days=7 + 15 * i) for i in range(23)] + [first + timedelta(days=7)] * 2
    spaced_16 = [first + timedelta(days=17 + 22 * i) for i in range(16)]
    cases = {
        "24 observations, one every 15 days": (every_15, 24, True),
        "30 observations with a 91-day hole": (gap, 24, False),
        "100 observations on consecutive days, then nothing": (cluster_100, 24, True),
        "99 observations on consecutive days": (cluster_99, 24, False),
        "25 observations on 23 distinct days": (duplicates, 24, False),
        "16 observations every 22 days, Basel count of 24": (spaced_16, 24, False),
        "16 observations every 22 days, PRA CP9/26 count of 16": (spaced_16, 16, True),
    }
    for name, (days, minimum, expected) in cases.items():
        result = rfet.rfet(days, assessment, min_obs_per_year=minimum)
        pass_24, pass_100, worst = rfet_brute(days, assessment, minimum)
        assert result.passes_24_rule is pass_24 and result.passes_100_rule is pass_100 and result.min_obs_in_90_days == worst, name
        assert result.modellable is expected, name
        print(
            f"  {name}: days {result.observation_days}, fewest in 90 days {worst}, "
            f"count rule {pass_24}, 100 rule {pass_100}, modellable {result.modellable}"
        )
    assert len(gap) == 30


def p22_ses() -> float:
    header(22, "NMRF stress scenario capital: aggregation and the horizon floor")
    credit, eq, other = [3.0, 4.0], [5.0, 12.0], [2.0, 3.0, 6.0]
    result = nmrf.ses_aggregate_values(credit, eq, other)
    pairwise = sum(a * b * (1.0 if i == j else 0.36) for i, a in enumerate(other) for j, b in enumerate(other))  # rho^2 = 0.36
    check("idiosyncratic credit term", result.idiosyncratic_credit, 5.0, fmt=".4f")
    check("idiosyncratic equity term", result.idiosyncratic_equity, 13.0, fmt=".4f")
    check("other term", result.other, math.sqrt(pairwise), fmt=".4f")
    everything = credit + eq + other
    total = check("SES", result.total, 18.0 + math.sqrt(pairwise), fmt=".4f")
    print(
        f"  simple sum of the seven charges: {sum(everything):.1f}; zero-correlation sum: {math.sqrt(sum(x * x for x in everything)):.4f}"
    )
    pnl = np.array([-4.0, -3.0, -2.0, -1.0] + [0.5] * 36)  # 40 scenarios: m = 1, so ES is the single worst loss
    charge = nmrf.stress_scenario_capital(pnl, 10)
    check("10-day ES 4.0 on a 10-day factor, scaled to the 20-day floor", charge, 4.0 * math.sqrt(20 / 10), fmt=".4f")
    check("the same factor at a 60-day horizon", nmrf.stress_scenario_capital(pnl, 60), 4.0 * math.sqrt(6.0), fmt=".4f")
    return total


def p23_ima_drc() -> None:
    header(23, "IMA DRC: the Vasicek benchmark, the PD floor and the 12-week average")
    pd, rho = 0.01, 0.20
    q = drc_ima.vasicek_loss_quantile(pd, rho)
    # Independent route: the default-rate CDF of the large pool, P(L <= q) = Phi((sqrt(1 - rho) Phi^-1(q) - Phi^-1(PD)) / sqrt(rho)).
    lo, hi = 1e-9, 1.0 - 1e-9
    for _ in range(200):
        mid = 0.5 * (lo + hi)
        cdf = N01.cdf((math.sqrt(1.0 - rho) * N01.inv_cdf(mid) - N01.inv_cdf(pd)) / math.sqrt(rho))
        lo, hi = (mid, hi) if cdf < 0.999 else (lo, mid)
    check("99.9% default rate, PD 1%, asset correlation 20%", q, 0.5 * (lo + hi), tol=1e-9, fmt=".4%")
    print(f"  that is {q / pd:.2f} times the PD; with LGD 75% the loss rate is {0.75 * q:.4%}")
    assert drc_ima.DRC_PD_FLOOR == 0.0003  # MAR33.24(2)

    def vasicek(p: float) -> float:
        return N01.cdf((N01.inv_cdf(p) + math.sqrt(rho) * N01.inv_cdf(0.999)) / math.sqrt(1.0 - rho))

    q_floor = check(
        "99.9% default rate at the 0.03% PD floor",
        drc_ima.vasicek_loss_quantile(max(0.0001, drc_ima.DRC_PD_FLOOR), rho),
        vasicek(0.0003),
        fmt=".4%",
    )
    q_raw = check("99.9% default rate at an unfloored PD of 0.01%", drc_ima.vasicek_loss_quantile(0.0001, rho), vasicek(0.0001), fmt=".4%")
    print(f"  the floor multiplies the tail default rate by {q_floor / q_raw:.2f}")
    weekly = [40.0] * 11 + [52.0]
    check(
        "DRC requirement, latest week 52 after eleven at 40",
        drc_ima.drc_capital_requirement(weekly),
        max(52.0, float(Fraction(11 * 40 + 52, 12))),
        fmt=".2f",
    )
    weekly_down = [52.0] * 11 + [40.0]
    check(
        "DRC requirement, latest week 40 after eleven at 52",
        drc_ima.drc_capital_requirement(weekly_down),
        float(Fraction(11 * 52 + 40, 12)),
        fmt=".2f",
    )


def p24_default_correlation() -> None:
    header(24, "Default correlation implied by an asset correlation")
    pd, rho = 0.01, 0.20
    joint = drc_ima.joint_default_probability(pd, pd, rho)
    # Independent route (Plackett): J(rho) = PD^2 + integral_0^rho phi2(c, c; r) dr, phi2 the bivariate normal density at (c, c).
    c = N01.inv_cdf(pd)
    steps = 20_000
    integral = 0.0
    for i in range(steps):
        r = (i + 0.5) * rho / steps
        integral += math.exp(-c * c / (1.0 + r)) / (2.0 * math.pi * math.sqrt(1.0 - r * r)) * rho / steps
    check("joint default probability", joint, pd * pd + integral, tol=1e-7, fmt=".6%")
    corr = (pd * pd + integral - pd * pd) / (pd * (1.0 - pd))
    check("default correlation", drc_ima.default_correlation(pd, pd, rho), corr, tol=1e-5, fmt=".4%")
    print(f"  joint default is {joint / (pd * pd):.2f} times the independent value")


def p25_pla_zones() -> None:
    header(25, "PLA zones at the thresholds and the KS grid")
    cases = {
        (0.85, 0.088): Zone.GREEN,
        (0.85, 0.092): Zone.AMBER,
        (0.80, 0.050): Zone.AMBER,
        (0.79, 0.050): Zone.AMBER,
        (0.70, 0.050): Zone.AMBER,
        (0.69, 0.050): Zone.RED,
        (0.90, 0.120): Zone.AMBER,
        (0.90, 0.124): Zone.RED,
    }
    for (spearman, ks), expected in cases.items():
        got = pla.pla_zone(spearman, ks)
        if spearman > 0.80 and ks < 0.09:  # MAR32.42 written out again
            by_hand = Zone.GREEN
        elif spearman < 0.70 or ks > 0.12:
            by_hand = Zone.RED
        else:
            by_hand = Zone.AMBER
        assert got is by_hand is expected, (spearman, ks)
        print(f"  Spearman {spearman:.2f}, KS {ks:.3f}: {got.value}")
    green_max, red_min = pla.ks_zone_counts(250)
    counts = range(0, 251)
    by_hand_green = max(k for k in counts if Fraction(k, 250) < Fraction(9, 100))
    by_hand_red = min(k for k in counts if Fraction(k, 250) > Fraction(12, 100))
    assert (green_max, red_min) == (by_hand_green, by_hand_red) == (22, 31)
    print(f"  KS grid on 250 days: green up to {green_max} steps ({green_max / 250:.3f}), red from {red_min} steps ({red_min / 250:.3f})")
    assert Fraction(9, 100) * 250 != int(Fraction(9, 100) * 250) and Fraction(12, 100) * 250 == 30
    # Validate the exact p-value routine by enumerating every interleaving of two samples of size 6, then quote n = 250.
    n = 6
    for count in range(1, n + 1):
        hits = 0
        for first in itertools.combinations(range(2 * n), n):
            members, diff, worst = set(first), 0, 0
            for position in range(2 * n):
                diff += 1 if position in members else -1
                worst = max(worst, abs(diff))
            hits += worst >= count
        assert abs(pla.ks_exact_p_value(count, n) - hits / math.comb(2 * n, n)) < 1e-12
    for count in (23, 30, 31):
        print(f"  exact P(KS >= {count}/250) for independent samples: {pla.ks_exact_p_value(count):.4f}")
    asym_009, asym_012 = pla.ks_asymptotic_p_value(0.09), pla.ks_asymptotic_p_value(0.12)
    print(f"  asymptotic p-values at 0.09 and 0.12: {asym_009:.4f} and {asym_012:.4f} (MAR32.42 prints 0.264 and 0.055)")
    assert abs(asym_009 - 0.264) < 0.001 and abs(asym_012 - 0.055) < 0.001


def p26_pla_by_hand() -> None:
    header(26, "PLA metrics by hand on five days")
    hpl = [1.0, -2.0, 3.0, 0.5, -1.0]
    rtpl = [0.8, -1.5, 2.0, 1.0, -2.5]

    def rank(series: list[float]) -> list[int]:
        return [sorted(series).index(x) + 1 for x in series]

    d2 = sum((a - b) ** 2 for a, b in zip(rank(hpl), rank(rtpl), strict=True))
    spearman = 1 - Fraction(6 * d2, 5 * (25 - 1))  # no ties
    check("Spearman", pla.spearman_correlation(hpl, rtpl), float(spearman), fmt=".4f")
    points = sorted(hpl + rtpl)
    ks = max(abs(Fraction(sum(h <= x for h in hpl), 5) - Fraction(sum(r <= x for r in rtpl), 5)) for x in points)
    check("KS", pla.ks_statistic(hpl, rtpl), float(ks), fmt=".4f")
    print(f"  ranks HPL {rank(hpl)}, RTPL {rank(rtpl)}, sum of squared rank differences {d2}")


def p27_backtesting() -> None:
    header(27, "Backtesting: zones, multipliers and their probabilities")
    table = {0: 1.50, 4: 1.50, 5: 1.70, 6: 1.76, 7: 1.83, 8: 1.88, 9: 1.92, 10: 2.00, 14: 2.00}  # MAR32.9 Table 1
    for k, m in table.items():
        assert abs(bt.multiplication_factor(k) - m) < 1e-12
    print("  multipliers: " + ", ".join(f"{k} -> {bt.multiplication_factor(k):.2f}" for k in (4, 5, 7, 9, 10)))
    p = Fraction(1, 100)

    def tail(k: int) -> Fraction:
        return sum(math.comb(250, j) * p**j * (1 - p) ** (250 - j) for j in range(k, 251))

    check("P(5 or more exceptions | accurate model)", bt.type_1_error(5), float(tail(5)), fmt=".4%")
    check("P(10 or more exceptions | accurate model)", bt.type_1_error(10), float(tail(10)), fmt=".6%")
    plus = {5: "1.70", 6: "1.76", 7: "1.83", 8: "1.88", 9: "1.92"}
    expected = sum(Fraction(plus.get(k, "1.50")) * (tail(k) - tail(k + 1)) for k in range(0, 10)) + 2 * tail(10)
    check("expected multiplier of an accurate model", bt.expected_multiplier(), float(expected), fmt=".4f")
    q = Fraction(2, 100)  # a model whose 99% VaR is really a 98% VaR
    miss = sum(math.comb(250, j) * q**j * (1 - q) ** (250 - j) for j in range(0, 5))
    check("P(green | true coverage 98%)", bt.type_2_error(5, 0.98), float(miss), fmt=".4%")
    assert not bt.nmrf_exception_can_be_disregarded(1.5, 0.8) and bt.nmrf_exception_can_be_disregarded(1.5, 1.6)
    # Desk level (MAR32.19): fail with more than 12 at 99% or more than 30 at 97.5%; exact multinomial against the engine.
    fail = 0.0
    a_p, b_p, c_p = 0.01, 0.015, 0.975
    for a in range(0, 251):
        for b in range(0, 251 - a):
            if a > 12 or a + b > 30:
                log_p = math.lgamma(251) - math.lgamma(a + 1) - math.lgamma(b + 1) - math.lgamma(251 - a - b)
                fail += math.exp(log_p + a * math.log(a_p) + b * math.log(b_p) + (250 - a - b) * math.log(c_p))
    check("P(an accurate desk model fails MAR32.19)", de.desk_backtest_failure_probability(), fail, tol=1e-12, fmt=".3e")


def p28_kupiec() -> None:
    header(28, "Kupiec test on nine exceptions in 250 days")
    x, n, p = 9, 250, 0.01
    rate = x / n
    lr = -2.0 * ((n - x) * math.log((1 - p) / (1 - rate)) + x * math.log(p / rate))
    p_value = math.erfc(math.sqrt(lr / 2.0))  # chi-square(1) survival function
    lr_bt, p_bt = bt.kupiec_pof(x, n, 0.99)
    test = validation.kupiec_pof(x, n, p)
    check("LR statistic (ima.backtest)", lr_bt, lr, fmt=".4f")
    check("LR statistic (rules.validation)", test.statistic, lr, fmt=".4f")
    check("p-value", p_bt, p_value, tol=1e-9, fmt=".5f")
    assert abs(test.p_value - p_value) < 1e-9
    print(f"  Basel zone for 9 exceptions: {bt.bankwide_zone(9).zone.value}, multiplier {bt.multiplication_factor(9):.2f}")


def p29_modelled_capital(imcc_today: float, ses_today: float) -> None:
    header(29, "C_A: the latest day against the 60-day average")
    imcc_series = [40.0] * 59 + [imcc_today]
    ses_series = [20.0] * 59 + [ses_today]
    result = cap.modelled_capital(imcc_series, ses_series, 1.5)
    imcc_avg = (Fraction(59 * 40) + Fraction(imcc_today)) / 60
    ses_avg = (Fraction(59 * 20) + Fraction(ses_today)) / 60
    print(f"  IMCC_avg = {float(imcc_avg):.4f}, SES_avg = {float(ses_avg):.4f}")
    check("IMCC(t-1) + SES(t-1)", result.most_recent, imcc_today + ses_today, fmt=".4f")
    check("1.5 x IMCC_avg + SES_avg", result.averaged, float(Fraction(3, 2) * imcc_avg + ses_avg), fmt=".4f")
    check("C_A", result.value, max(imcc_today + ses_today, float(Fraction(3, 2) * imcc_avg + ses_avg)), fmt=".4f")
    amber = cap.modelled_capital(imcc_series, ses_series, bt.multiplication_factor(7))
    check("C_A with seven bank-wide exceptions (m_c 1.83)", amber.value, float(Fraction(183, 100) * imcc_avg + ses_avg), fmt=".4f")
    spike = cap.modelled_capital([40.0] * 59 + [70.0], [20.0] * 59 + [30.0], 1.5)
    check("C_A after a jump to IMCC 70 and SES 30", spike.value, 100.0, fmt=".4f")
    assert spike.most_recent > spike.averaged


def p30_aggregate() -> float:
    header(30, "ACR_total, the amber surcharge and the add-back")
    sa_by_desk = {"RATES": 40.0, "FX": 30.0, "CREDIT": 30.0}
    zones = {"RATES": Zone.GREEN, "FX": Zone.GREEN, "CREDIT": Zone.AMBER}
    surcharge = cap.amber_surcharge(sa_by_desk, zones, sa_ga=85.0, ima_ga=60.0)
    k = Fraction(1, 2) * Fraction(30, 100)
    check("k", surcharge.k, float(k), fmt=".4f")
    check("surcharge", surcharge.amount, float(k * (85 - 60)), fmt=".4f")
    base = cap.aggregate_capital(c_a=45.0, drc=15.0, surcharge=surcharge.amount, c_u=25.0, sa_all_desks=105.0, sa_ga=85.0)
    check("ACR_total", base.acr_total, min(60.0 + 3.75 + 25.0, 105.0) + max(0.0, 60.0 - 85.0), fmt=".4f")
    capped = cap.aggregate_capital(c_a=45.0, drc=15.0, surcharge=surcharge.amount, c_u=25.0, sa_all_desks=80.0, sa_ga=85.0)
    check("ACR_total if SA for all desks were 80", capped.acr_total, 80.0, fmt=".4f")
    assert capped.cap_binds and not base.cap_binds
    expensive = cap.aggregate_capital(c_a=80.0, drc=15.0, surcharge=0.0, c_u=25.0, sa_all_desks=105.0, sa_ga=85.0)
    check("ACR_total when the model costs 95 against SA_G,A of 85", expensive.acr_total, min(95.0 + 25.0, 105.0) + (95.0 - 85.0), fmt=".4f")
    assert expensive.acr_total > expensive.sa_all_desks
    check("IMA share of the base case", cap.ima_share(60.0 + surcharge.amount, base.acr_total), 63.75 / 88.75, fmt=".4%")
    variant = cap.marginal_sa_aggregate(60.0, 105.0, 85.0)
    check("US 2026 proposal and PRA CP9/26 form: IMA_G,A + (SA_all - SA_G,A)", variant, 60.0 + 105.0 - 85.0, fmt=".4f")
    print(f"  Basel adds C_U = 25 instead: {60.0 + 25.0:.2f} before the surcharge, {60.0 + 25.0 - variant:.2f} more")
    return base.acr_total


def p31_output_floor(acr: float) -> None:
    header(31, "The output floor with market risk inside it")
    sa_all = 105.0
    other_nominated, other_standardised = 9_000.0, 13_500.0  # credit, CVA and operational RWA
    nominated = other_nominated + 12.5 * acr  # acr is the engine's P30 answer
    standardised = other_standardised + 12.5 * sa_all
    floored = cap.floored_rwa(nominated, standardised)
    # Independent route: exact fractions from the hand-computed P30 answer, 60 + 0.15 x 25 + 25 = 355/4.
    hand_acr = Fraction(60) + Fraction(3, 20) * 25 + Fraction(25)
    hand_floor = Fraction(29, 40) * (Fraction(13_500) + Fraction(25, 2) * 105)  # RBC20.4(2)
    check("nominated RWA", nominated, float(Fraction(9_000) + Fraction(25, 2) * hand_acr), fmt=",.3f")
    check("72.5% of all-standardised RWA", 0.725 * standardised, float(hand_floor), fmt=",.3f")
    check("RWA after the floor", floored, float(max(Fraction(9_000) + Fraction(25, 2) * hand_acr, hand_floor)), fmt=",.3f")
    check("model saving of market RWA before the floor", 12.5 * (sa_all - acr), float(Fraction(25, 2) * (105 - hand_acr)), fmt=",.3f")
    check("floor above nominated RWA", floored - nominated, float(hand_floor - Fraction(9_000) - Fraction(25, 2) * hand_acr), fmt=",.3f")
    assert floored > nominated  # the floor binds, so the marginal value of the model is zero
    all_sa = cap.floored_rwa(other_nominated + 12.5 * sa_all, standardised)
    check("RWA if every desk moved to the standardised approach", all_sa, floored, fmt=",.3f")


def p32_desk_strategy() -> None:
    header(32, "Should the credit desk stay in the model?")
    sa_all, sa_without_credit, sa_credit_alone = 105.0, 80.0, 30.0
    marginal = sa_all - sa_without_credit
    print(f"  standalone SA of the desk {sa_credit_alone:.2f}; marginal SA in the whole book {marginal:.2f}")
    # In the model: modelled desks RATES, FX, CREDIT (IMA 60); one other desk outside with C_U 25.
    stay = cap.aggregate_capital(c_a=45.0, drc=15.0, surcharge=0.0, c_u=25.0, sa_all_desks=sa_all, sa_ga=85.0)
    # Out of the model: IMA for RATES and FX falls to 38; C_U is the SA of CREDIT and the other desk together (52).
    leave = cap.aggregate_capital(c_a=30.0, drc=8.0, surcharge=0.0, c_u=52.0, sa_all_desks=sa_all, sa_ga=62.0)
    check("ACR_total with the desk in the model", stay.acr_total, min(60.0 + 25.0, 105.0), fmt=".2f")
    check("ACR_total with the desk on the standardised approach", leave.acr_total, min(38.0 + 52.0, 105.0), fmt=".2f")
    model_cost = 60.0 - 38.0
    sa_cost = 52.0 - 25.0
    print(f"  the desk adds {model_cost:.2f} in the model and {sa_cost:.2f} to C_U outside it: model worth {sa_cost - model_cost:.2f}")
    assert abs((leave.acr_total - stay.acr_total) - (sa_cost - model_cost)) < 1e-12
    with_surcharge = cap.amber_surcharge(
        {"RATES": 40.0, "FX": 30.0, "CREDIT": 30.0}, {"RATES": Zone.GREEN, "FX": Zone.GREEN, "CREDIT": Zone.AMBER}, 85.0, 60.0
    )
    check("value of the model once the desk is amber", sa_cost - model_cost - with_surcharge.amount, 5.0 - 3.75, fmt=".2f")


def p33_desk_states() -> None:
    header(33, "A desk's path through the PLA and backtesting rules")
    quarters = [(Zone.AMBER, True), (Zone.GREEN, True), (Zone.RED, True), (Zone.AMBER, True), (Zone.GREEN, False), (Zone.GREEN, True)]
    path = de.state_path(de.DeskState.IMA_GREEN, [de.QuarterOutcome(z, ok) for z, ok in quarters])
    names = {de.DeskState.IMA_GREEN: Zone.GREEN, de.DeskState.IMA_AMBER: Zone.AMBER, de.DeskState.SA: Zone.RED}
    zone = Zone.GREEN
    second = []  # a second implementation of the same rules, in frtb_engine.ima.capital
    for z, ok in quarters:
        zone = cap.next_desk_zone(zone, z, ok)
        second.append(zone)
    states = path[-len(quarters) :]
    assert [names[s] for s in states] == second
    expected = ["IMA amber", "IMA green", "SA (ineligible)", "SA (ineligible)", "SA (ineligible)", "IMA green"]
    assert [s.value for s in states] == expected
    for (z, ok), s in zip(quarters, states, strict=True):
        print(f"  PLA {z.value}, backtest {'pass' if ok else 'fail'} -> {s.value}")


# ---------------------------------------------------------------------------
# Part D: boundary, CVA and jurisdictions (notes 02, 22, 23)
# ---------------------------------------------------------------------------


def p34_boundary() -> None:
    header(34, "Reclassification surcharge and its run-off in three rulebooks")
    surcharge = check(
        "surcharge for a switch that cuts capital from 12 to 9", boundary.reclassification_surcharge(12.0, 9.0), 3.0, fmt=".2f"
    )
    check("no surcharge when capital rises from 9 to 12", boundary.reclassification_surcharge(9.0, 12.0), 0.0, fmt=".2f")
    outstanding = [100.0, 60.0, 20.0, 0.0]
    by_hand = {"basel": [3.0, 1.8, 0.6, 0.0], "uk": [3.0, 3.0, 3.0, 0.0], "us_2026": [3.0, 1.8, 0.6, 0.0]}
    for convention, expected in by_hand.items():
        schedule = boundary.surcharge_schedule(surcharge, outstanding, convention)
        assert all(abs(a - b) < 1e-12 for a, b in zip(schedule, expected, strict=True)), convention
        print(f"  {convention}: " + ", ".join(f"{x:.1f}" for x in schedule))
    irt_ok = boundary.credit_irt_treatment(100.0, [60.0, 40.0])
    irt_bad = boundary.credit_irt_treatment(100.0, [60.0, 39.0])
    assert irt_ok.recognised and irt_ok.banking_book_hedged and not irt_bad.recognised and irt_bad.external_hedge_included
    assert not irt_bad.banking_book_hedged and not irt_bad.trading_book_irt_leg_included
    print("  credit IRT of 100 hedged externally with 60 + 40: recognised; with 60 + 39: not recognised, external hedge still capitalised")
    position = boundary.structural_fx_neutral_position(0.125, 800.0)
    check("structural FX position that immunises a 12.5% ratio with 800 of foreign RWA", position, 100.0, fmt=".2f")
    for move in (0.8, 1.25):  # the ratio is unchanged for any exchange rate when capital has the RWA's currency mix
        ratio = (0.125 * 1_200.0 + position * move) / (1_200.0 + 800.0 * move)
        assert abs(ratio - 0.125) < 1e-15


def p35_eu_ssrm() -> None:
    header(35, "EU stress scenario risk measure: the uncertainty uplift and the fallback")
    for n in (12, 200, 401, 402):
        check(f"uncertainty compensation factor, N = {n}", ssrm_eu.uncertainty_compensation_factor(n), 0.95 + (n - 1.5) ** -0.5, fmt=".6f")
    assert ssrm_eu.uncertainty_compensation_factor(401) > 1.0 > ssrm_eu.uncertainty_compensation_factor(402)
    shock = ssrm_eu.fallback_shock_from_risk_weight(0.30, 20)
    check("fallback shock from a 30% risk weight at a 20-day horizon", shock, 0.30 * 1.15 / math.sqrt(2.0), fmt=".4%")
    similar = ssrm_eu.fallback_shock_from_similar_factor(0.10, 50)
    check("fallback shock from a similar factor (10% shock, 50 returns)", similar, 0.10 * 1.35 / (0.95 + 1.0 / math.sqrt(48.5)), fmt=".4%")


def p36_ba_cva() -> None:
    header(36, "Reduced BA-CVA for two counterparties")
    counterparties = [ba_cva.Counterparty("BANK", "FINANCIALS", "IG"), ba_cva.Counterparty("TECH", "TECHNOLOGY", "HY_NR")]
    netting_sets = [ba_cva.NettingSet("BANK", 40e6, 5.0), ba_cva.NettingSet("TECH", 10e6, 2.0)]
    result = ba_cva.ba_cva(counterparties, netting_sets)

    def scva(rw: float, ead: float, m: float) -> float:
        df = (1.0 - math.exp(-0.05 * m)) / (0.05 * m)  # MAR50.15 footnote 3
        return rw / 1.4 * m * ead * df  # MAR50.15

    s = [scva(0.05, 40e6, 5.0), scva(0.055, 10e6, 2.0)]  # MAR50.16 Table 1
    k = 0.65 * math.sqrt((0.5 * sum(s)) ** 2 + (1.0 - 0.25) * sum(x * x for x in s))  # MAR50.14
    for name, value in zip(("BANK", "TECH"), s, strict=True):
        cp = next(c for c in counterparties if c.name == name)
        check(f"SCVA {name}", ba_cva.stand_alone_cva(cp, [n for n in netting_sets if n.counterparty == name]), value, fmt=",.0f")
    check("reduced BA-CVA capital (0.65 x K_reduced)", result.capital_reduced, k, fmt=",.0f")
    check("K_reduced before the 0.65 scalar", result.k_reduced, k / 0.65, fmt=",.0f")
    print(f"  simple sum of SCVA x 0.65: {0.65 * sum(s):,.0f}; diversification saves {1 - k / (0.65 * sum(s)):.1%}")


def main() -> None:
    class_names()
    p01_girr_one_bucket()
    book, totals = p02_girr_two_buckets()
    p03_equity_delta()
    p04_fx_delta()
    p05_csr_delta()
    p06_vega()
    p07_curvature_signs()
    p08_curvature_psi()
    p09_non_psd()
    p10_alternative_specification()
    p11_allocation(book, totals)
    p12_drc_netting_hbr()
    p13_drc_seniority()
    p14_drc_not_subadditive()
    p15_rrao()
    p16_ssa()
    p17_es_versus_var()
    p18_lh_cascade()
    p19_stress_calibration()
    imcc_total = p20_imcc()
    p21_rfet()
    ses_total = p22_ses()
    p23_ima_drc()
    p24_default_correlation()
    p25_pla_zones()
    p26_pla_by_hand()
    p27_backtesting()
    p28_kupiec()
    p29_modelled_capital(imcc_total, round(ses_total, 4))
    acr_total = p30_aggregate()
    p31_output_floor(acr_total)
    p32_desk_strategy()
    p33_desk_states()
    p34_boundary()
    p35_eu_ssrm()
    p36_ba_cva()
    print("\nAll 36 problems agree with their independent routes.")


if __name__ == "__main__":
    main()
