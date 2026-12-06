"""Note 10: SbM aggregation, correlation scenarios and capital allocation (MAR21.4 to MAR21.7, MAR11.8).

Every number the note quotes is printed here and asserted against a second route: exact fractions for the
scenario transforms, closed forms for two-factor cases, plain loops over tables typed from the bis.org text,
numpy eigenvalues against explicit negative quadratic forms, finite differences of the engine's capital for the
Euler contributions, and with-and-without recomputation for the incremental ones.

All portfolios are hypothetical. Reporting currency: USD.

Run: python 19-FRTB-Mastery/code/frtb_10_aggregation_allocation.py
"""

from __future__ import annotations

import math
import sys
from dataclasses import replace
from fractions import Fraction
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))

from frtb_engine.core import RWA_MULTIPLIER, RiskClass, RiskMeasure, Scenario, Sensitivity  # noqa: E402
from frtb_engine.sa import params as P  # noqa: E402
from frtb_engine.sa.allocation import (  # noqa: E402
    by_trade,
    euler_allocation,
    incremental_allocation,
    pro_rata_allocation,
    standalone_allocation,
    trade_impact,
)
from frtb_engine.sa.sbm import SbmConfig, correlation_matrix, gamma_matrix, sbm_capital, sbm_capital_by_desk  # noqa: E402

D, V, C = RiskMeasure.DELTA, RiskMeasure.VEGA, RiskMeasure.CURVATURE
CONFIG = SbmConfig(reporting_currency="USD")
NO_SQRT2 = SbmConfig(reporting_currency="USD", girr_sqrt2=False, fx_sqrt2=False)
SCENARIOS = (Scenario.MEDIUM, Scenario.HIGH, Scenario.LOW)


def close(a: float, b: float, rel: float = 1e-9, abs_tol: float = 1e-6) -> bool:
    return math.isclose(a, b, rel_tol=rel, abs_tol=abs_tol)


def money(x: float) -> str:
    return f"{x:,.0f}"


def high(rho: float) -> float:
    return min(1.25 * rho, 1.0)


def low(rho: float) -> float:
    return max(2.0 * rho - 1.0, 0.75 * rho)


ADJUST = {Scenario.MEDIUM: lambda r: r, Scenario.HIGH: high, Scenario.LOW: low}


def sens(desk, trade, rc, m, bucket, qualifier, l1="", l2="", amount=0.0, up=0.0, down=0.0) -> Sensitivity:
    return Sensitivity(desk, trade, rc, m, bucket, qualifier, l1, l2, amount, up, down)


# ---------------------------------------------------------------------------
# 1. The three scenarios (MAR21.6)
# ---------------------------------------------------------------------------


def scenario_transforms() -> dict[str, float]:
    print("1. Correlation scenarios: high = min(1.25 rho, 1), low = max(2 rho - 1, 0.75 rho)")
    out: dict[str, float] = {}
    for pct in (99.9, 80.0, 65.0, 50.0, 35.0, 25.0, 15.0, 0.0):
        rho = Fraction(str(pct)) / 100
        hi = min(Fraction(5, 4) * rho, Fraction(1))
        lo = max(2 * rho - 1, Fraction(3, 4) * rho)
        assert close(float(hi), P.scenario_correlation(float(rho), Scenario.HIGH), rel=1e-12, abs_tol=1e-15)
        assert close(float(lo), P.scenario_correlation(float(rho), Scenario.LOW), rel=1e-12, abs_tol=1e-15)
        out[f"high_{pct:g}"], out[f"low_{pct:g}"] = float(hi), float(lo)
        print(f"   rho {pct:5.1f}%  high {float(hi) * 100:7.3f}%  low {float(lo) * 100:7.3f}%")
    # 2 rho - 1 = 0.75 rho at rho = 0.8, which is also where 1.25 rho reaches 1.
    crossover = Fraction(1) / (2 - Fraction(3, 4))
    assert crossover == Fraction(4, 5) and Fraction(5, 4) * crossover == 1
    out["crossover"] = float(crossover)
    # Curvature: the scenario is applied to the squared correlation (MAR21.100, MAR21.101).
    girr_gamma_sq = Fraction(1, 2) ** 2
    out["curv_high"], out["curv_low"] = float(Fraction(5, 4) * girr_gamma_sq), float(Fraction(3, 4) * girr_gamma_sq)
    print(f"   the two branches of the low formula meet at rho = {float(crossover):.0%}, where the high scenario reaches 100%")
    print(f"   GIRR curvature gamma 25%: high {out['curv_high'] * 100:.2f}%, low {out['curv_low'] * 100:.3f}%")
    return out


# ---------------------------------------------------------------------------
# 2. Why the maximum, and where it is taken (MAR21.7)
# ---------------------------------------------------------------------------


def why_max() -> dict[str, float]:
    print("\n2. Which scenario binds: two names in equity bucket 5 (RW 30%, rho 25%)")
    rw, rho = 0.30, 0.25
    out: dict[str, float] = {}
    for label, b_amount in (("directional", 10.0e6), ("hedged", -10.0e6)):
        book = [
            sens("EQ", "A", RiskClass.EQUITY, D, "5", "A", "", "SPOT", 10.0e6),
            sens("EQ", "B", RiskClass.EQUITY, D, "5", "B", "", "SPOT", b_amount),
        ]
        result = sbm_capital(book, CONFIG)
        row = []
        for scenario in SCENARIOS:
            r = ADJUST[scenario](rho)
            hand = rw * math.sqrt(10.0e6**2 + b_amount**2 + 2.0 * r * 10.0e6 * b_amount)
            assert close(result.scenario(scenario).total, hand, rel=1e-12)
            out[f"{label}_{scenario.value}"] = hand
            row.append(f"{scenario.value} {money(hand)}")
        out[f"{label}_binding"] = SCENARIOS.index(result.binding)
        print(f"   {label:11s}: " + ", ".join(row) + f" -> binding {result.binding.value}")
    assert out["directional_binding"] == 1 and out["hedged_binding"] == 2

    print("   Portfolio-level maximum: the hedged equity pair plus a directional precious-metals pair")
    book = [
        sens("EQ", "A", RiskClass.EQUITY, D, "5", "A", "", "SPOT", 10.0e6),
        sens("EQ", "B", RiskClass.EQUITY, D, "5", "B", "", "SPOT", -10.0e6),
        sens("CM", "G", RiskClass.COMMODITY, D, "7", "GOLD", "1", "LDN", 8.0e6),
        sens("CM", "S", RiskClass.COMMODITY, D, "7", "SILVER", "1", "LDN", 8.0e6),
    ]
    result = sbm_capital(book, CONFIG)
    rw_c, rho_c = 0.20, 0.55  # MAR21.82 bucket 7; MAR21.83: two commodities 55%, same tenor and same delivery location
    per_class_max = 0.0
    for rc, fn in (
        (RiskClass.EQUITY, lambda r: rw * 10.0e6 * math.sqrt(2.0 - 2.0 * r)),
        (RiskClass.COMMODITY, lambda r: rw_c * 8.0e6 * math.sqrt(2.0 + 2.0 * r)),
    ):
        base = rho if rc is RiskClass.EQUITY else rho_c
        values = {s: fn(ADJUST[s](base)) for s in SCENARIOS}
        for s in SCENARIOS:
            assert close(result.scenario(s).capital(rc), values[s], rel=1e-12)
            out[f"{rc.value}_{s.value}"] = values[s]
        per_class_max += max(values.values())
    totals = {s: result.scenario(s).total for s in SCENARIOS}
    out["portfolio"], out["per_class_max"] = result.capital, per_class_max
    assert close(result.capital, max(totals.values()), rel=1e-12) and per_class_max > result.capital
    for s in SCENARIOS:
        out[f"total_{s.value}"] = totals[s]
        print(
            f"   {s.value:6s}: equity {money(out[f'EQUITY_{s.value}'])}  commodity {money(out[f'COMMODITY_{s.value}'])}"
            f"  total {money(totals[s])}"
        )
    out["gap"] = per_class_max - result.capital
    print(
        f"   SbM = largest total {money(result.capital)} ({result.binding.value});"
        f" sum of each class's own worst {money(per_class_max)} (excess {money(out['gap'])})"
    )
    return out


# ---------------------------------------------------------------------------
# 3. S_b, the alternative specification and its cliff (MAR21.4(5))
# ---------------------------------------------------------------------------


def alternative() -> dict[str, float]:
    print("\n3. Five long IG consumer names (bucket 5) against five short HY consumer names (bucket 13): rho 35%, gamma 50%")
    n, rho, gamma = 5, 0.35, 0.50

    def capital(x: float, s: Scenario) -> tuple[float, float, bool]:
        """Weighted sensitivity +1 per IG name and -x per HY name. Returns (first-pass argument, capital, alternative used)."""
        r, g = ADJUST[s](rho), ADJUST[s](gamma)
        kb2_ig = n * (1.0 + (n - 1) * r)
        kb2_hy = kb2_ig * x * x
        s_ig, s_hy = float(n), -n * x
        first = kb2_ig + kb2_hy + 2.0 * g * s_ig * s_hy
        if first >= 0.0:
            return first, math.sqrt(first), False
        s_ig = max(min(s_ig, math.sqrt(kb2_ig)), -math.sqrt(kb2_ig))
        s_hy = max(min(s_hy, math.sqrt(kb2_hy)), -math.sqrt(kb2_hy))
        return first, math.sqrt(kb2_ig + kb2_hy + 2.0 * g * s_ig * s_hy), True

    def requirement(x: float) -> float:
        return max(capital(x, s)[1] for s in SCENARIOS)

    def engine(x: float):
        book = [sens("CR", f"IG{i}", RiskClass.CSR_NS, D, "5", f"IG{i}", "5", "CDS", 1.0 / P.CSR_NS_RW[5]) for i in range(n)]
        book += [sens("CR", f"HY{i}", RiskClass.CSR_NS, D, "13", f"HY{i}", "5", "CDS", -x / P.CSR_NS_RW[13]) for i in range(n)]
        return sbm_capital(book, CONFIG)

    out: dict[str, float] = {}
    for x in (1.0, 0.9, 0.8, 0.76, 0.74, 0.7, 0.5):
        result = engine(x)
        for s in SCENARIOS:
            first, cap, alt = capital(x, s)
            m = result.scenario(s).get(RiskClass.CSR_NS, D)
            assert close(m.capital, cap, rel=1e-10) and m.alternative_sb == alt and not m.floored
            out[f"first_{s.value}_{x:g}"], out[f"cap_{s.value}_{x:g}"] = first, cap
        out[f"req_{x:g}"] = requirement(x)
        assert close(result.capital, out[f"req_{x:g}"], rel=1e-10)
        print(
            f"   HY weight {x:4.2f}: medium first pass {out[f'first_medium_{x:g}']:7.3f}"
            + "".join(f"  {s.value} {out[f'cap_{s.value}_{x:g}']:6.4f}" for s in SCENARIOS)
            + f"  requirement {out[f'req_{x:g}']:6.4f}"
        )
    # The medium first pass changes sign where 12 + 12 x^2 - 25 x = 0, at x = 3/4 (and 4/3).
    roots = sorted(np.roots([12.0, -25.0, 12.0]).real)
    assert close(roots[0], 0.75, rel=1e-12) and close(roots[1], 4.0 / 3.0, rel=1e-12)
    below, above = capital(0.75 - 1e-9, Scenario.MEDIUM)[1], capital(0.75 + 1e-9, Scenario.MEDIUM)[1]
    out["cliff_below"], out["cliff_above"] = below, above
    assert below < 1e-3 and close(above, math.sqrt(12.0 + 6.75 - 9.0), rel=1e-6)
    # Around x = 3/4 the high scenario is on the alternative branch on both sides, so it binds just below the cliff.
    req_below, req_above = requirement(0.75 - 1e-9), requirement(0.75 + 1e-9)
    out["req_cliff_below"], out["req_cliff_above"] = req_below, req_above
    assert close(req_above, above, rel=1e-12) and close(req_below, capital(0.75 - 1e-9, Scenario.HIGH)[1], rel=1e-12)
    out["req_step_074_076"] = out["req_0.76"] / out["req_0.74"] - 1.0
    kb2_high = Fraction(5) * (1 + 4 * Fraction(35, 100) * Fraction(5, 4))
    terms_high = (kb2_high, kb2_high * Fraction(74, 100) ** 2, 2 * Fraction(5, 8) * 5 * 5 * Fraction(74, 100))
    out["kb2_ig_high"], out["kb2_hy_high_0.74"], out["cross_high_0.74"] = (float(t) for t in terms_high)
    assert close(terms_high[0] + terms_high[1] - terms_high[2], out["first_high_0.74"], rel=1e-12)
    out["k_ig"] = math.sqrt(12.0)
    print(f"   K_b of the IG bucket {out['k_ig']:.4f}; S_b before clipping 5")
    print(f"   at HY weight 0.75 the medium capital jumps from {below:.4f} to {above:.4f}")
    print(f"   the requirement moves from {req_below:.4f} to {req_above:.4f}; from 0.74 to 0.76 it rises {out['req_step_074_076']:.2%}")
    return out


# ---------------------------------------------------------------------------
# 4. The published matrices are not positive semidefinite
# ---------------------------------------------------------------------------

# MAR21.57 Table 5 as served by bis.org on 2026-12-04 (upper triangle, percent); sector groups 1/9 ... 7/15, 8, 16, 17, 18.
TABLE5 = (
    (75, 10, 20, 25, 20, 15, 10, 0, 45, 45),
    (5, 15, 20, 15, 10, 10, 0, 45, 45),
    (5, 15, 20, 5, 20, 0, 45, 45),
    (20, 25, 5, 5, 0, 45, 45),
    (25, 5, 15, 0, 45, 45),
    (5, 20, 0, 45, 45),
    (5, 0, 45, 45),
    (0, 45, 45),
    (0, 0),
    (75,),
)


def csr_gamma(b: int, c: int) -> float:
    """Medium gamma between two different CSR non-securitisation buckets, from the typed table (MAR21.57)."""

    def group(x: int) -> int:
        if x <= 7:
            return x - 1
        if 9 <= x <= 15:
            return x - 9
        return {8: 7, 16: 8, 17: 9, 18: 10}[x]

    gb, gc = sorted((group(b), group(c)))
    sector = 1.0 if gb == gc else TABLE5[gb][gc - gb - 1] / 100.0
    rating = 0.5 if b <= 15 and c <= 15 and (b <= 8) != (c <= 8) else 1.0
    return rating * sector


def min_eig(matrix: np.ndarray) -> float:
    return float(np.linalg.eigvalsh(matrix)[0])


def matrices() -> dict[str, float]:
    print("\n4. Smallest eigenvalue of the prescribed matrices (unit diagonal), by scenario")
    out: dict[str, float] = {}
    girr_keys = [("USD", f"{t:g}", "OIS") for t in P.GIRR_TENORS]
    vega_keys = [("EURUSD", f"{t:g}", "") for t in P.VEGA_OPTION_MATURITIES]
    girr_vega_keys = [("USD", f"{o:g}", f"{u:g}") for o in P.VEGA_OPTION_MATURITIES for u in P.GIRR_VEGA_UNDERLYING_MATURITIES]
    csr = [str(b) for b in range(1, 19)]
    eq = [str(b) for b in range(1, 14)]
    cty = [str(b) for b in range(1, 12)]
    rows = (
        ("GIRR delta rho, 10 tenors", lambda s: correlation_matrix(RiskClass.GIRR, D, "USD", girr_keys, s)),
        ("vega option-maturity rho, 5 vertices", lambda s: correlation_matrix(RiskClass.FX, V, "EURUSD", vega_keys, s)),
        ("GIRR vega rho, 25 vertices", lambda s: correlation_matrix(RiskClass.GIRR, V, "USD", girr_vega_keys, s)),
        ("CSR non-sec gamma, 18 buckets", lambda s: gamma_matrix(RiskClass.CSR_NS, D, csr, s) + np.eye(18)),
        ("CSR non-sec curvature gamma", lambda s: gamma_matrix(RiskClass.CSR_NS, C, csr, s) + np.eye(18)),
        ("equity gamma, 13 buckets", lambda s: gamma_matrix(RiskClass.EQUITY, D, eq, s) + np.eye(13)),
        ("equity curvature gamma", lambda s: gamma_matrix(RiskClass.EQUITY, C, eq, s) + np.eye(13)),
        ("commodity gamma, 11 buckets", lambda s: gamma_matrix(RiskClass.COMMODITY, D, cty, s) + np.eye(11)),
    )
    for name, fn in rows:
        values = [min_eig(fn(s)) for s in SCENARIOS]
        for s, v in zip(SCENARIOS, values, strict=True):
            out[f"{name}|{s.value}"] = v
        print(f"   {name:38s} medium {values[0]:+.4f}  high {values[1]:+.4f}  low {values[2]:+.4f}")
    # Also check the published 0.1%-rounded MAR21.46 Table 2 directly.
    t2 = np.array(P.GIRR_TABLE2_PUBLISHED) / 100.0
    t2_vals = [
        min_eig(np.array([[1.0 if i == j else ADJUST[s](float(t2[i, j])) for j in range(10)] for i in range(10)])) for s in SCENARIOS
    ]
    for s, v in zip(SCENARIOS, t2_vals, strict=True):
        out[f"GIRR Table 2 published|{s.value}"] = v
    print(f"   {'GIRR Table 2 published (0.1% rounded)':38s} medium {t2_vals[0]:+.4f}  high {t2_vals[1]:+.4f}  low {t2_vals[2]:+.4f}")
    # Independent confirmation of each negative entry used in the note: an explicit vector with a negative quadratic form,
    # evaluated with loops over formulas and tables typed in this file.
    tenors = P.GIRR_TENORS

    def girr_rho(a: float, b: float) -> float:
        return 1.0 if a == b else max(math.exp(-0.03 * abs(a - b) / min(a, b)), 0.40)

    v_girr = (-1.0, 0.0, 1.0, 1.0, 0.0, -1.0, -1.0, -1.0, 1.0, 1.0)
    form_girr = sum(v_girr[i] * v_girr[j] * girr_rho(tenors[i], tenors[j]) for i in range(10) for j in range(10))
    assert form_girr < 0.0 and out["GIRR delta rho, 10 tenors|medium"] < 0.0
    grid = P.VEGA_OPTION_MATURITIES
    v_vega = (-2.0, 1.0, 2.0, 1.0, -2.0)
    form_vega = sum(
        v_vega[i] * v_vega[j] * (1.0 if i == j else math.exp(-0.01 * abs(grid[i] - grid[j]) / min(grid[i], grid[j])))
        for i in range(5)
        for j in range(5)
    )
    assert form_vega < 0.0 and out["vega option-maturity rho, 5 vertices|medium"] < 0.0
    out["form_girr"], out["form_vega"] = form_girr, form_vega
    # A matrix with a negative eigenvalue lambda admits a unit vector with quadratic form lambda: Rayleigh quotient bound.
    assert form_girr / sum(x * x for x in v_girr) >= out["GIRR delta rho, 10 tenors|medium"] - 1e-12
    assert form_vega / sum(x * x for x in v_vega) >= out["vega option-maturity rho, 5 vertices|medium"] - 1e-12
    assert out["commodity gamma, 11 buckets|high"] > 0.0 and out["CSR non-sec gamma, 18 buckets|low"] > 0.0
    # Every matrix again from formulas and tables typed in this file (MAR21.46 footnote 13, MAR21.93, MAR21.57 Table 5,
    # MAR21.80, MAR21.85, squared for curvature by MAR21.101), and each smallest eigenvalue taken from the typed matrix.

    def eq_gamma(b: int, c: int) -> float:
        if 11 in (b, c):
            return 0.0
        if {b, c} == {12, 13}:
            return 0.75
        return 0.15 if b <= 10 and c <= 10 else 0.45

    def typed(n: int, corr, scenario: Scenario) -> np.ndarray:
        return np.array([[1.0 if i == j else ADJUST[scenario](corr(i, j)) for j in range(n)] for i in range(n)])

    def vega_rho(i: int, j: int) -> float:
        return math.exp(-0.01 * abs(grid[i] - grid[j]) / min(grid[i], grid[j]))

    typed_rows = {
        "GIRR delta rho, 10 tenors": (10, lambda i, j: girr_rho(tenors[i], tenors[j])),
        "vega option-maturity rho, 5 vertices": (5, vega_rho),
        "GIRR vega rho, 25 vertices": (25, lambda i, j: vega_rho(i // 5, j // 5) * vega_rho(i % 5, j % 5)),
        "CSR non-sec gamma, 18 buckets": (18, lambda i, j: csr_gamma(i + 1, j + 1)),
        "CSR non-sec curvature gamma": (18, lambda i, j: csr_gamma(i + 1, j + 1) ** 2),
        "equity gamma, 13 buckets": (13, lambda i, j: eq_gamma(i + 1, j + 1)),
        "equity curvature gamma": (13, lambda i, j: eq_gamma(i + 1, j + 1) ** 2),
        "commodity gamma, 11 buckets": (11, lambda i, j: 0.0 if 10 in (i, j) else 0.20),
    }
    for name, (n, corr) in typed_rows.items():
        for s in SCENARIOS:
            assert close(min_eig(typed(n, corr, s)), out[f"{name}|{s.value}"], rel=1e-10, abs_tol=1e-12), (name, s)
    for s in SCENARIOS:  # commodity: one block of ten equal correlations, smallest eigenvalue 1 - gamma
        assert close(out[f"commodity gamma, 11 buckets|{s.value}"], 1.0 - ADJUST[s](0.20), rel=1e-12)
    # The engine's copy of the published Table 2 is the footnote 13 formula rounded to 0.1%.
    assert all(P.GIRR_TABLE2_PUBLISHED[i][j] == round(100.0 * girr_rho(tenors[i], tenors[j]), 1) for i in range(10) for j in range(10))
    print(f"   witnesses: GIRR tenor form {form_girr:.4f}, vega maturity form {form_vega:.4f}")
    return out


def index_hedge_witness() -> dict[str, float]:
    print("\n5. Single names hedged with indices: +1 weighted sensitivity in each CSR bucket 1 to 15, -4 in buckets 17 and 18")
    ws = {b: 1.0 for b in range(1, 16)} | {17: -4.0, 18: -4.0}
    buckets = sorted(ws)

    def argument(adjust, weights: dict[int, float]) -> float:
        total = sum(w * w for w in weights.values())
        for b in weights:
            for c in weights:
                if b != c:
                    total += adjust(csr_gamma(b, c)) * weights[b] * weights[c]
        return total

    def book(weights: dict[int, float]) -> list[Sensitivity]:
        return [sens("CR", f"N{b}", RiskClass.CSR_NS, D, str(b), f"N{b}", "5", "CDS", w / P.CSR_NS_RW[b]) for b, w in weights.items()]

    result = sbm_capital(book(ws), CONFIG)
    out: dict[str, float] = {}
    for scenario in SCENARIOS:
        arg = argument(ADJUST[scenario], ws)
        m = result.scenario(scenario).get(RiskClass.CSR_NS, D)
        assert close(m.capital, math.sqrt(max(arg, 0.0)), rel=1e-10)
        assert m.floored == (arg < 0.0) and m.alternative_sb == (arg < 0.0)
        out[f"arg_{scenario.value}"], out[f"cap_{scenario.value}"] = arg, m.capital
        note = "negative: alternative S_b changes nothing (one name per bucket), floored at zero" if arg < 0 else ""
        print(f"   {scenario.value:6s}: argument {arg:9.4f}  capital {m.capital:7.4f}  {note}")
    singles = {b: w for b, w in ws.items() if b <= 15}
    indices = {b: w for b, w in ws.items() if b > 15}
    out["singles"], out["indices"] = sbm_capital(book(singles), CONFIG).capital, sbm_capital(book(indices), CONFIG).capital
    assert close(out["singles"], math.sqrt(argument(high, singles)), rel=1e-10)  # a long-only book binds under high correlations
    assert close(out["indices"], math.sqrt(argument(high, indices)), rel=1e-10)
    out["capital"], out["gross"] = result.capital, sum(abs(w) for w in ws.values())
    assert result.binding is Scenario.LOW and len(buckets) == 17
    print(
        f"   SbM {result.capital:.4f} (low); the 15 single names alone {out['singles']:.4f};"
        f" the two index shorts alone {out['indices']:.4f}"
    )
    return out


def superadditive_witness() -> dict[str, float]:
    print("\n6. A desk split that lowers capital inside one GIRR bucket (no sqrt 2 election, weighted sensitivities)")
    tenors = P.GIRR_TENORS
    v = (0.0, -1.0, 1.0, -1.0, 1.0, 0.0, 1.0, -1.0, -1.0, 1.0)  # desk A: negative quadratic form in all three scenarios
    u = (0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0)  # the whole bank: one unit at 15y
    w = tuple(a - b for a, b in zip(u, v, strict=True))  # desk B

    def rho(a: float, b: float) -> float:
        return 1.0 if a == b else max(math.exp(-0.03 * abs(a - b) / min(a, b)), 0.40)

    def k(x: tuple[float, ...], adjust) -> float:
        form = sum(x[i] * x[j] * (1.0 if i == j else adjust(rho(tenors[i], tenors[j]))) for i in range(10) for j in range(10))
        return math.sqrt(max(form, 0.0))

    book = []
    for t, a, b in zip(tenors, v, w, strict=True):
        if a:
            book.append(sens("A", f"A-{t:g}", RiskClass.GIRR, D, "USD", "USD", f"{t:g}", "OIS", a / P.GIRR_RW[t]))
        if b:
            book.append(sens("B", f"B-{t:g}", RiskClass.GIRR, D, "USD", "USD", f"{t:g}", "OIS", b / P.GIRR_RW[t]))
    desks = sbm_capital_by_desk(book, NO_SQRT2)
    whole = sbm_capital(book, NO_SQRT2)
    out: dict[str, float] = {}
    for scenario in SCENARIOS:
        ka, kb, ku = k(v, ADJUST[scenario]), k(w, ADJUST[scenario]), k(u, ADJUST[scenario])
        assert close(desks["A"].scenario(scenario).total, ka, rel=1e-9)
        assert close(desks["B"].scenario(scenario).total, kb, rel=1e-9)
        assert close(whole.scenario(scenario).total, ku, rel=1e-9)
        out[f"A_{scenario.value}"], out[f"B_{scenario.value}"], out[f"whole_{scenario.value}"] = ka, kb, ku
        print(f"   {scenario.value:6s}: desk A {ka:.4f}  desk B {kb:.4f}  whole {ku:.4f}")
    out["A"], out["B"], out["whole"] = desks["A"].capital, desks["B"].capital, whole.capital
    assert out["A"] == 0.0 and out["whole"] > out["A"] + out["B"] + 0.3
    # A second book: open positions at six tenors with no GIRR delta capital in any scenario.
    z = (0.0, -1.0, 1.0, 0.0, 1.0, -1.0, 0.0, -1.0, 0.0, 1.0)
    zero_book = [
        sens("Z", f"Z-{t:g}", RiskClass.GIRR, D, "USD", "USD", f"{t:g}", "OIS", a / P.GIRR_RW[t])
        for t, a in zip(tenors, z, strict=True)
        if a
    ]
    zero = sbm_capital(zero_book, NO_SQRT2)
    for scenario in SCENARIOS:
        form = sum(z[i] * z[j] * (1.0 if i == j else ADJUST[scenario](rho(tenors[i], tenors[j]))) for i in range(10) for j in range(10))
        assert form < 0.0 and zero.scenario(scenario).total == 0.0
        out[f"zero_form_{scenario.value}"] = form
    out["zero_capital"], out["zero_gross"] = zero.capital, sum(abs(a) for a in z)
    print(
        "   (0, -1, +1, 0, +1, -1, 0, -1, 0, +1) on the ten tenors: quadratic forms "
        + ", ".join(f"{s.value} {out[f'zero_form_{s.value}']:.4f}" for s in SCENARIOS)
        + f" -> GIRR delta capital {zero.capital:.1f} on gross {out['zero_gross']:.0f}"
    )
    print(f"   capital requirements: desk A {out['A']:.4f} + desk B {out['B']:.4f} = {out['A'] + out['B']:.4f} < whole {out['whole']:.4f}")
    return out


# ---------------------------------------------------------------------------
# 7. Allocation on a four-desk portfolio
# ---------------------------------------------------------------------------


def portfolio() -> list[Sensitivity]:
    """Hypothetical four-desk trading book. Amounts are regulatory sensitivities in USD."""
    b = [
        # RATES: receiver in USD, steepener in EUR, long swaption vega, short gamma
        sens("RATES", "USD-SWAP-10Y", RiskClass.GIRR, D, "USD", "USD", "10", "OIS", 900.0e6),
        sens("RATES", "USD-SWAP-2Y", RiskClass.GIRR, D, "USD", "USD", "2", "OIS", -400.0e6),
        sens("RATES", "USD-BASIS-5Y", RiskClass.GIRR, D, "USD", "USD", "5", "TERM3M", 150.0e6),
        sens("RATES", "EUR-SWAP-5Y", RiskClass.GIRR, D, "EUR", "EUR", "5", "OIS", -500.0e6),
        sens("RATES", "EUR-SWAP-30Y", RiskClass.GIRR, D, "EUR", "EUR", "30", "OIS", 350.0e6),
        sens("RATES", "USD-SWPN-5Y10Y", RiskClass.GIRR, V, "USD", "USD", "5", "10", 4.0e6),
        sens("RATES", "USD-SWPN-1Y5Y", RiskClass.GIRR, V, "USD", "USD", "1", "5", -2.5e6),
        sens("RATES", "USD-SWPN-1Y5Y", RiskClass.GIRR, C, "USD", "USD", up=0.9e6, down=1.6e6),
        # EQD: long single names, long volatility in one, short gamma in another
        sens("EQD", "ALPHA-STOCK", RiskClass.EQUITY, D, "8", "ALPHA", "", "SPOT", 12.0e6),
        sens("EQD", "BETA-STOCK", RiskClass.EQUITY, D, "8", "BETA", "", "SPOT", 9.0e6),
        sens("EQD", "DELTA-STOCK", RiskClass.EQUITY, D, "6", "DELTA", "", "SPOT", -7.0e6),
        sens("EQD", "ALPHA-OPT", RiskClass.EQUITY, V, "8", "ALPHA", "1", "", 1.8e6),
        sens("EQD", "BETA-OPT", RiskClass.EQUITY, V, "8", "BETA", "3", "", -1.2e6),
        sens("EQD", "BETA-OPT", RiskClass.EQUITY, C, "8", "BETA", up=0.7e6, down=1.1e6),
        sens("EQD", "ALPHA-OPT", RiskClass.EQUITY, C, "8", "ALPHA", up=-0.5e6, down=-0.8e6),
        # MACRO: FX and commodities
        sens("MACRO", "EURUSD-FWD", RiskClass.FX, D, "EUR", "EUR", amount=40.0e6),
        sens("MACRO", "USDJPY-FWD", RiskClass.FX, D, "JPY", "JPY", amount=-25.0e6),
        sens("MACRO", "USDBRL-NDF", RiskClass.FX, D, "BRL", "BRL", amount=10.0e6),
        sens("MACRO", "WTI-FUT", RiskClass.COMMODITY, D, "2", "WTI", "0.25", "CUSHING", 6.0e6),
        sens("MACRO", "BRENT-FUT", RiskClass.COMMODITY, D, "2", "BRENT", "0.25", "SULLOM", -5.0e6),
        sens("MACRO", "EURUSD-OPT", RiskClass.FX, V, "EURUSD", "EURUSD", "1", "", 1.5e6),
        # HEDGE: a macro hedging book that offsets part of RATES and EQD
        sens("HEDGE", "USD-FUT-10Y", RiskClass.GIRR, D, "USD", "USD", "10", "OIS", -350.0e6),
        sens("HEDGE", "INDEX-FUT", RiskClass.EQUITY, D, "12", "SPX", "", "SPOT", -15.0e6),
    ]
    return b


# ---------------------------------------------------------------------------
# An independent SbM for the four-desk book: parameters typed from the bis.org text, explicit loops
# ---------------------------------------------------------------------------

R2 = math.sqrt(2.0)
T_GIRR_RW = {2.0: 0.013, 5.0: 0.011, 10.0: 0.011, 30.0: 0.011}  # MAR21.42 Table 1, divided by sqrt 2 for USD and EUR (MAR21.44)
T_EQ_RW = {"6": 0.35, "8": 0.50, "12": 0.15}  # MAR21.77 Table 10
T_EQ_RHO = {"6": 0.25, "8": 0.25, "12": 0.80}  # MAR21.78(2): buckets 5 to 8 25%, indices 80%
T_FX_RW = 0.15 / R2  # MAR21.87, MAR21.88: USD/EUR, USD/JPY and USD/BRL are specified pairs


def t_maturity(a: float, b: float) -> float:
    return math.exp(-0.01 * abs(a - b) / min(a, b))  # MAR21.93, alpha = 1%


def t_rho(rc: RiskClass, m: RiskMeasure, bucket: str, k: tuple, l: tuple) -> float:  # noqa: E741
    """Medium within-bucket correlation for the risk factors this book uses, typed from MAR21.45, .46, .78, .83, .93, .94."""
    if rc is RiskClass.GIRR and m is D:
        tenor = max(math.exp(-0.03 * abs(k[0] - l[0]) / min(k[0], l[0])), 0.40) if k[0] != l[0] else 1.0
        return tenor * (1.0 if k[1] == l[1] else 0.999)
    if rc is RiskClass.GIRR and m is V:
        return min(t_maturity(k[0], l[0]) * t_maturity(k[1], l[1]), 1.0)
    if rc is RiskClass.EQUITY and m is D:
        return T_EQ_RHO[bucket]
    if rc is RiskClass.EQUITY and m is V:
        return min((1.0 if k[0] == l[0] else T_EQ_RHO[bucket]) * t_maturity(k[1], l[1]), 1.0)
    if rc is RiskClass.EQUITY and m is C:
        return T_EQ_RHO[bucket] ** 2  # MAR21.100
    if rc is RiskClass.COMMODITY and m is D:
        assert bucket == "2" and k[1] == l[1]  # WTI and Brent, same tenor, different delivery locations
        return 0.95 * (1.0 if k[2] == l[2] else 0.999)  # MAR21.83 Table 12 bucket 2
    raise KeyError((rc, m, bucket))


def t_gamma(rc: RiskClass, m: RiskMeasure, b: str, c: str) -> float:
    """Medium across-bucket gamma, typed from MAR21.50, MAR21.80 and MAR21.89, squared for curvature (MAR21.101)."""
    g = {RiskClass.GIRR: 0.50, RiskClass.FX: 0.60}.get(rc)
    if rc is RiskClass.EQUITY:
        g = 0.45 if "12" in (b, c) else 0.15
    if g is None:
        raise KeyError((rc, m, b, c))
    return g * g if m is C else g


def t_weight(s: Sensitivity) -> tuple[str, tuple, float]:
    """(bucket, risk factor, weighted sensitivity) of one record; curvature records return the record itself."""
    rc, m = s.risk_class, s.measure
    if rc is RiskClass.GIRR and m is D:
        return s.bucket, (float(s.label1), s.label2), T_GIRR_RW[float(s.label1)] / R2 * s.amount
    if rc is RiskClass.GIRR and m is V:
        return s.bucket, (float(s.label1), float(s.label2)), 1.0 * s.amount  # MAR21.92: GIRR 100%
    if rc is RiskClass.EQUITY and m is D:
        return s.bucket, (s.qualifier,), T_EQ_RW[s.bucket] * s.amount
    if rc is RiskClass.EQUITY and m is V:
        return s.bucket, (s.qualifier, float(s.label1)), 0.55 * R2 * s.amount  # MAR21.92: 20-day horizon
    if rc is RiskClass.FX and m is D:
        return s.bucket, (s.qualifier,), T_FX_RW * s.amount
    if rc is RiskClass.FX and m is V:
        return s.bucket, (float(s.label1),), 1.0 * s.amount
    if rc is RiskClass.COMMODITY and m is D:
        return s.bucket, (s.qualifier, float(s.label1), s.label2), 0.35 * s.amount  # MAR21.82 Table 11 bucket 2
    raise KeyError((rc, m))


def typed_totals(book: list[Sensitivity]) -> dict[Scenario, float]:
    """Scenario totals of MAR21.4 to MAR21.7 with explicit loops; shares no code with the engine."""
    groups: dict[tuple, dict[str, dict[tuple, list[float]]]] = {}
    for s in book:
        if s.measure is C:
            cell = groups.setdefault((s.risk_class, C), {}).setdefault(s.bucket, {}).setdefault((s.qualifier,), [0.0, 0.0])
            cell[0] += s.cvr_up
            cell[1] += s.cvr_down
            continue
        bucket, key, ws = t_weight(s)
        cell = groups.setdefault((s.risk_class, s.measure), {}).setdefault(bucket, {}).setdefault(key, [0.0])
        cell[0] += ws
    out = {}
    for scenario in SCENARIOS:
        adj, total = ADJUST[scenario], 0.0
        for (rc, m), buckets in groups.items():
            kb, sb = {}, {}
            for b, factors in buckets.items():
                keys = list(factors)
                if m is C:
                    sides = []
                    for side in (0, 1):
                        x = [factors[k][side] for k in keys]
                        q = sum(max(v, 0.0) ** 2 for v in x)
                        q += sum(
                            adj(t_rho(rc, m, b, keys[i], keys[j])) * x[i] * x[j] * (0.0 if x[i] < 0.0 and x[j] < 0.0 else 1.0)
                            for i in range(len(x))
                            for j in range(len(x))
                            if i != j
                        )
                        sides.append((math.sqrt(max(q, 0.0)), sum(x)))
                    (k_up, s_up), (k_down, s_down) = sides
                    pick_up = k_up > k_down or (k_up == k_down and s_up > s_down)  # MAR21.5(3)(a)
                    kb[b], sb[b] = max(k_up, k_down), s_up if pick_up else s_down
                else:
                    w = [factors[k][0] for k in keys]
                    q = sum(
                        w[i] * w[j] * (1.0 if i == j else adj(t_rho(rc, m, b, keys[i], keys[j])))
                        for i in range(len(w))
                        for j in range(len(w))
                    )
                    kb[b], sb[b] = math.sqrt(max(q, 0.0)), sum(w)
            names = list(buckets)
            arg = sum(kb[b] ** 2 for b in names)
            for b in names:
                for c in names:
                    if b != c:
                        psi_bc = 0.0 if m is C and sb[b] < 0.0 and sb[c] < 0.0 else 1.0
                        arg += adj(t_gamma(rc, m, b, c)) * sb[b] * sb[c] * psi_bc
            assert arg >= 0.0  # no alternative specification is needed in this book
            total += math.sqrt(arg)
        out[scenario] = total
    return out


def typed_capital(book: list[Sensitivity]) -> tuple[float, Scenario]:
    totals = typed_totals(book)
    best = max(SCENARIOS, key=lambda s: totals[s])
    return totals[best], best


def scale(s: Sensitivity, t: float) -> Sensitivity:
    return replace(s, amount=s.amount * t, cvr_up=s.cvr_up * t, cvr_down=s.cvr_down * t)


def scenario_total(book: list[Sensitivity], scenario: Scenario) -> float:
    """The independent typed total, so finite differences of it check the engine's gradients and capital together."""
    return typed_totals(book)[scenario]


def finite_difference(book: list[Sensitivity], pick, scenario: Scenario, h: float = 1e-6) -> float:
    up = scenario_total([scale(s, 1.0 + h) if pick(s) else s for s in book], scenario)
    down = scenario_total([scale(s, 1.0 - h) if pick(s) else s for s in book], scenario)
    return (up - down) / (2.0 * h)


def allocation() -> dict[str, float]:
    print("\n7. Allocation of SbM capital on a four-desk book (hypothetical)")
    book = portfolio()
    result = sbm_capital(book, CONFIG)
    desks = sbm_capital_by_desk(book, CONFIG)
    out: dict[str, float] = {"total": result.capital}
    typed = typed_totals(book)
    for s in SCENARIOS:
        out[f"total_{s.value}"] = result.scenario(s).total
        assert close(result.scenario(s).total, typed[s], rel=1e-12)
    print(
        "   scenario totals: "
        + ", ".join(f"{s.value} {money(out[f'total_{s.value}'])}" for s in SCENARIOS)
        + f" -> binding {result.binding.value}"
    )
    assert RWA_MULTIPLIER == 12.5  # MAR20.1
    alone, pro = standalone_allocation(book, config=CONFIG), pro_rata_allocation(book, config=CONFIG)
    inc, euler = incremental_allocation(book, config=CONFIG), euler_allocation(book, config=CONFIG)
    assert euler.scenario is result.binding
    print(f"   {'desk':6s} {'standalone':>12s} {'binding':>8s} {'pro rata':>12s} {'incremental':>12s} {'Euler':>12s} {'Euler RWA':>14s}")
    for desk in ("RATES", "EQD", "MACRO", "HEDGE"):
        members = [s for s in book if s.desk == desk]
        rest = [s for s in book if s.desk != desk]
        # Independent routes: the typed calculation for standalone (with the desk's own binding scenario), pro rata
        # and incremental, and a finite difference of the typed scenario total for Euler.
        alone_typed, desk_binding = typed_capital(members)
        assert close(alone[desk], alone_typed, rel=1e-12) and desks[desk].binding is desk_binding
        assert close(inc[desk], typed_capital(book)[0] - typed_capital(rest)[0], rel=1e-10, abs_tol=1e-6)
        typed_sum = sum(typed_capital([s for s in book if s.desk == d])[0] for d in ("RATES", "EQD", "MACRO", "HEDGE"))
        assert close(pro[desk], typed_capital(book)[0] * alone_typed / typed_sum, rel=1e-12)
        fd = finite_difference(book, lambda s, desk=desk: s.desk == desk, result.binding)
        assert close(euler[desk], fd, rel=1e-6, abs_tol=1.0)
        out[f"alone_{desk}"], out[f"pro_{desk}"], out[f"inc_{desk}"], out[f"euler_{desk}"] = alone[desk], pro[desk], inc[desk], euler[desk]
        out[f"rwa_{desk}"] = RWA_MULTIPLIER * euler[desk]
        print(
            f"   {desk:6s} {money(alone[desk]):>12s} {desks[desk].binding.value:>8s} {money(pro[desk]):>12s} {money(inc[desk]):>12s}"
            f" {money(euler[desk]):>12s} {money(RWA_MULTIPLIER * euler[desk]):>14s}"
        )
    out["sum_alone"], out["sum_pro"], out["sum_inc"], out["sum_euler"] = alone.allocated, pro.allocated, inc.allocated, euler.allocated
    out["sum_rwa"] = RWA_MULTIPLIER * euler.allocated
    assert close(euler.allocated, result.capital, rel=1e-10) and close(pro.allocated, result.capital, rel=1e-10)
    assert alone.allocated > result.capital > inc.allocated
    assert euler["HEDGE"] < 0.0 < alone["HEDGE"] and inc["HEDGE"] < 0.0
    assert (
        close(alone["MACRO"], inc["MACRO"], rel=1e-9) and close(alone["MACRO"], euler["MACRO"], rel=1e-9) and pro["MACRO"] < alone["MACRO"]
    )
    print(
        f"   {'sum':6s} {money(alone.allocated):>12s} {'':>8s} {money(pro.allocated):>12s} {money(inc.allocated):>12s}"
        f" {money(euler.allocated):>12s} {money(RWA_MULTIPLIER * euler.allocated):>14s}"
    )
    out["diversification"] = 1.0 - result.capital / alone.allocated
    print(f"   diversification benefit against the standalone sum: {out['diversification']:.1%}")

    print("   Euler contributions under each scenario")
    for s in SCENARIOS:
        e = euler_allocation(book, scenario=s, config=CONFIG)
        assert close(e.allocated, result.scenario(s).total, rel=1e-10)
        for desk, value in e.contributions:
            assert close(value, finite_difference(book, lambda x, desk=desk: x.desk == desk, s), rel=1e-6, abs_tol=1.0)
            out[f"euler_{s.value}_{desk}"] = value
        print(f"   {s.value:6s}: " + ", ".join(f"{d} {money(v)}" for d, v in e.contributions))

    print("   Trade level (binding scenario): largest and most negative contributions")
    trades = euler_allocation(book, key=by_trade, config=CONFIG)
    assert close(trades.allocated, result.capital, rel=1e-10)
    ranked = sorted(trades.contributions, key=lambda kv: kv[1])
    for name, value in ranked[:3] + ranked[-3:]:
        fd = finite_difference(book, lambda s, name=name: s.trade_id == name, result.binding)
        assert close(value, fd, rel=1e-5, abs_tol=1.0)
        out[f"trade_{name}"] = value
        print(f"      {name:16s} {money(value):>12s}")
    return out


def scenario_flip() -> dict[str, float]:
    print("\n8. The kink: desk LONG holds 10m of A and of B (equity bucket 5); desk SHORT holds -15m x t of C (bucket 6)")
    # Weighted sensitivities in USD millions: A and B 3.0 each (RW 30%), C -5.25 t (RW 35%); rho 25%, gamma 15%.

    def book(t: float) -> list[Sensitivity]:
        return [
            sens("LONG", "A", RiskClass.EQUITY, D, "5", "A", "", "SPOT", 10.0e6),
            sens("LONG", "B", RiskClass.EQUITY, D, "5", "B", "", "SPOT", 10.0e6),
            sens("SHORT", "C", RiskClass.EQUITY, D, "6", "C", "", "SPOT", -15.0e6 * t),
        ]

    def by_hand(t: float, scenario: Scenario) -> tuple[float, float, float]:
        """(capital, Euler of LONG, Euler of SHORT) in USD from the two-bucket closed form."""
        rho, gamma = ADJUST[scenario](0.25), ADJUST[scenario](0.15)
        k_long_sq, s_long, s_short = 9.0 * (2.0 + 2.0 * rho), 6.0, -5.25 * t
        capital = math.sqrt(k_long_sq + s_short**2 + 2.0 * gamma * s_long * s_short)
        return (
            capital * 1e6,
            (k_long_sq + gamma * s_long * s_short) / capital * 1e6,
            (s_short**2 + gamma * s_long * s_short) / capital * 1e6,
        )

    # High and low totals are equal where 18 x 0.125 = 2 x 0.075 x 6 x 5.25 t, at t = 10/21.
    t_star = float(Fraction(10, 21))
    assert close(by_hand(t_star, Scenario.HIGH)[0], by_hand(t_star, Scenario.LOW)[0], rel=1e-12)
    assert close(by_hand(t_star, Scenario.HIGH)[0], math.sqrt(24.25) * 1e6, rel=1e-12)
    out: dict[str, float] = {"t_star": t_star, "total": by_hand(t_star, Scenario.HIGH)[0]}
    for label, t in (("before", t_star - 1e-7), ("after", t_star + 1e-7)):
        euler = euler_allocation(book(t), config=CONFIG)
        capital, e_long, e_short = by_hand(t, euler.scenario)
        assert (
            close(euler.total, capital, rel=1e-10) and close(euler["LONG"], e_long, rel=1e-9) and close(euler["SHORT"], e_short, rel=1e-9)
        )
        assert euler.scenario is (Scenario.HIGH if label == "before" else Scenario.LOW)
        out[f"{label}_LONG"], out[f"{label}_SHORT"] = euler["LONG"], euler["SHORT"]
        print(
            f"   t just {label} 10/21: binding {euler.scenario.value:4s}  capital {money(capital)}"
            f"  Euler: LONG {money(e_long)}  SHORT {money(e_short)}"
        )
    out["jump"] = out["before_LONG"] - out["after_LONG"]
    assert close(out["jump"], 1.125 / math.sqrt(24.25) * 1e6, rel=1e-5)
    assert close(out["before_LONG"] + out["before_SHORT"], out["after_LONG"] + out["after_SHORT"], rel=1e-6)  # the total is continuous
    out["jump_pct"] = out["jump"] / out["total"]
    print(f"   the allocation moves {money(out['jump'])} from LONG to SHORT at the tie: {out['jump_pct']:.2%} of capital")
    return out


def pre_trade() -> dict[str, float]:
    print("\n9. Pre-trade check: marginal estimate against exact incremental capital")
    book = portfolio()
    out: dict[str, float] = {}
    candidates = {
        "small USD 10y payer": [sens("RATES", "NEW", RiskClass.GIRR, D, "USD", "USD", "10", "OIS", -20.0e6)],
        "large USD 10y payer": [sens("RATES", "NEW", RiskClass.GIRR, D, "USD", "USD", "10", "OIS", -600.0e6)],
        "new name in bucket 8": [sens("EQD", "NEW", RiskClass.EQUITY, D, "8", "OMEGA", "", "SPOT", 5.0e6)],
    }
    base = sbm_capital(book, CONFIG).capital
    for name, trade in candidates.items():
        impact = trade_impact(book, trade, CONFIG)
        assert close(impact.incremental, sbm_capital(book + trade, CONFIG).capital - base, rel=1e-12)
        assert close(impact.incremental, typed_capital(book + trade)[0] - typed_capital(book)[0], rel=1e-9, abs_tol=1e-6)
        fd = (
            scenario_total(book + [scale(s, 1e-6) for s in trade], impact.scenario_before)
            - scenario_total(book + [scale(s, -1e-6) for s in trade], impact.scenario_before)
        ) / 2e-6
        assert close(impact.marginal, fd, rel=1e-5, abs_tol=1.0)
        out[f"{name}|marginal"], out[f"{name}|incremental"] = impact.marginal, impact.incremental
        flip = "" if impact.scenario_after is impact.scenario_before else f" (binding moves to {impact.scenario_after.value})"
        print(f"   {name:22s} marginal {money(impact.marginal):>11s}  incremental {money(impact.incremental):>11s}{flip}")
    assert out["large USD 10y payer|incremental"] > out["large USD 10y payer|marginal"]  # convexity: a hedge runs out
    return out


def onshore_offshore() -> dict[str, float]:
    print("\n10. Onshore and offshore: one FX risk factor (MAR21.14(4)), two GIRR curves (MAR21.8(1)(c)), optional basis sum (MAR21.45)")
    out: dict[str, float] = {}
    # FX delta: long 10m of offshore renminbi exposure against short 10m onshore. CNY/USD is a specified pair: RW 15% / sqrt 2.
    rw = 0.15 / math.sqrt(2.0)
    fx = [sens("FX", "CNH", RiskClass.FX, D, "CNH", "CNH", amount=10.0e6), sens("FX", "CNY", RiskClass.FX, D, "CNY", "CNY", amount=-10.0e6)]
    out["fx_net"] = sbm_capital(fx, CONFIG).capital
    separate = SbmConfig(reporting_currency="USD", fx_currency_variants=())  # the two codes as unrelated currencies
    out["fx_separate"] = sbm_capital(fx, separate).capital
    # Treated as an unrelated code, CNH is not a specified pair and keeps the full 15%.
    a, b = 0.15 * 10.0e6, rw * 10.0e6
    hand = {s: math.sqrt(a * a + b * b - 2.0 * ADJUST[s](0.60) * a * b) for s in SCENARIOS}
    assert out["fx_net"] == 0.0 and close(out["fx_separate"], max(hand.values()), rel=1e-12)
    out["fx_one_leg"] = sbm_capital(fx[:1], CONFIG).capital
    assert close(out["fx_one_leg"], rw * 10.0e6, rel=1e-12)
    print(f"   CNH +10m against CNY -10m: one risk factor -> {money(out['fx_net'])};")
    print(f"   as two unrelated buckets at gamma 60% -> {money(out['fx_separate'])}; one leg alone {money(out['fx_one_leg'])}")
    # GIRR: onshore and offshore yield curves are two curves of one bucket at 99.9%.
    girr = [
        sens("IR", "ON", RiskClass.GIRR, D, "INR", "INR", "5", "OIS-ONSHORE", 100.0e6),
        sens("IR", "OFF", RiskClass.GIRR, D, "INR", "INR", "5", "OIS-OFFSHORE", -100.0e6),
    ]
    out["girr_curves"] = sbm_capital(girr, CONFIG).capital
    assert close(out["girr_curves"], 0.011 * 100.0e6 * math.sqrt(2.0 - 2.0 * low(0.999)), rel=1e-9)  # low scenario binds: rho 99.8%
    print(f"   INR 5y onshore +100m against offshore -100m, two curves at 99.9%: {money(out['girr_curves'])}")
    # Cross-currency basis: 0% between two basis curves by default (MAR21.49), or one summed factor (MAR21.45).
    summed = SbmConfig(reporting_currency="USD", girr_xccy_simple_sum=True)
    for label, offshore in (("same", 100.0e6), ("opposite", -100.0e6)):
        basis = [
            sens("IR", "ON", RiskClass.GIRR, D, "INR", "INR", "", "XCCY:ONSHORE", 100.0e6),
            sens("IR", "OFF", RiskClass.GIRR, D, "INR", "INR", "", "XCCY:OFFSHORE", offshore),
        ]
        out[f"xccy_default_{label}"] = sbm_capital(basis, CONFIG).capital
        out[f"xccy_sum_{label}"] = sbm_capital(basis, summed).capital
        assert close(out[f"xccy_default_{label}"], 0.016 * 100.0e6 * math.sqrt(2.0), rel=1e-12)
        assert close(out[f"xccy_sum_{label}"], 0.016 * abs(100.0e6 + offshore), rel=1e-12)
        print(
            f"   INR basis onshore +100m, offshore {offshore / 1e6:+.0f}m: default {money(out[f'xccy_default_{label}'])},"
            f" simple sum {money(out[f'xccy_sum_{label}'])}"
        )
    return out


QUOTED: dict[str, dict[str, float]] = {
    "offshore": {"fx_net": 0, "fx_separate": 1_393_954, "fx_one_leg": 1_060_660, "girr_curves": 69_570, "xccy_default_same": 2_262_742,
                 "xccy_sum_same": 3_200_000, "xccy_default_opposite": 2_262_742, "xccy_sum_opposite": 0},
    "scenarios": {"high_99.9": 1.0, "low_99.9": 0.998, "high_80": 1.0, "low_80": 0.6, "high_50": 0.625, "low_50": 0.375,
                  "high_15": 0.1875, "low_15": 0.1125, "crossover": 0.8, "curv_high": 0.3125, "curv_low": 0.1875},
    "max": {"directional_medium": 4_743_416, "directional_high": 4_860_556, "directional_low": 4_623_311, "hedged_medium": 3_674_235,
            "hedged_high": 3_517_812, "hedged_low": 3_824_265, "COMMODITY_medium": 2_817_091, "COMMODITY_high": 2_939_388,
            "COMMODITY_low": 2_689_238, "total_medium": 6_491_325, "total_high": 6_457_200, "total_low": 6_513_502,
            "portfolio": 6_513_502, "per_class_max": 6_763_652, "gap": 250_150},
    "alt": {"first_medium_1": -1.0, "cap_medium_1": 3.4641, "cap_high_1": 3.2113, "cap_low_1": 1.3229, "req_1": 3.4641,
            "cap_medium_0.9": 3.3045, "req_0.9": 3.3045,
            "first_medium_0.8": -0.32, "cap_medium_0.8": 3.1749, "cap_high_0.8": 2.9665, "cap_low_0.8": 1.3454, "req_0.8": 3.1749,
            "first_medium_0.76": -0.0688, "cap_medium_0.76": 3.1323, "cap_high_0.76": 2.9376, "cap_low_0.76": 1.3858,
            "req_0.76": 3.1323,
            "first_medium_0.74": 0.0712, "cap_medium_0.74": 0.2668, "first_high_0.74": -1.8455, "cap_high_0.74": 2.9259,
            "cap_low_0.74": 1.4099, "req_0.74": 2.9259,
            "first_medium_0.7": 0.38, "cap_medium_0.7": 0.6164, "cap_high_0.7": 2.908, "cap_low_0.7": 1.4654, "req_0.7": 2.908,
            "first_medium_0.5": 2.5, "cap_medium_0.5": 1.5811, "cap_high_0.5": 1.25, "cap_low_0.5": 1.854, "req_0.5": 1.854,
            "k_ig": 3.4641, "cliff_above": 3.1225, "req_cliff_below": 2.9315, "req_cliff_above": 3.1225,
            "req_step_074_076": 0.0705, "kb2_ig_high": 13.75, "kb2_hy_high_0.74": 7.5295, "cross_high_0.74": 23.125},
    "eig": {"GIRR delta rho, 10 tenors|medium": -0.165, "GIRR delta rho, 10 tenors|high": -0.3611, "GIRR delta rho, 10 tenors|low": -0.0376,
            "GIRR Table 2 published|medium": -0.1651, "GIRR Table 2 published|high": -0.3609, "GIRR Table 2 published|low": -0.0369,
            "vega option-maturity rho, 5 vertices|medium": -0.0182, "vega option-maturity rho, 5 vertices|high": 0.0,
            "vega option-maturity rho, 5 vertices|low": -0.0398,
            "GIRR vega rho, 25 vertices|medium": -0.0876, "GIRR vega rho, 25 vertices|high": -0.1817,
            "GIRR vega rho, 25 vertices|low": -0.1714,
            "CSR non-sec gamma, 18 buckets|medium": -0.2203, "CSR non-sec gamma, 18 buckets|high": -0.5254,
            "CSR non-sec gamma, 18 buckets|low": 0.0848,
            "CSR non-sec curvature gamma|medium": 0.3274, "CSR non-sec curvature gamma|high": 0.1592,
            "CSR non-sec curvature gamma|low": 0.4955,
            "equity gamma, 13 buckets|medium": 0.0153, "equity gamma, 13 buckets|high": -0.2309, "equity gamma, 13 buckets|low": 0.2615,
            "equity curvature gamma|medium": 0.4375, "equity curvature gamma|high": 0.2969, "equity curvature gamma|low": 0.5781,
            "commodity gamma, 11 buckets|medium": 0.8, "commodity gamma, 11 buckets|high": 0.75, "commodity gamma, 11 buckets|low": 0.85,
            "form_girr": -1.0433, "form_vega": -0.2257},
    "index": {"arg_medium": -5.85, "arg_high": -19.0625, "arg_low": 7.3625, "capital": 2.7134, "singles": 7.3442,
      "indices": 7.874, "gross": 23.0},
    "super": {"B_medium": 0.5341, "B_high": 0.3347, "B_low": 0.6771, "A": 0.0, "B": 0.6771, "whole": 1.0,
              "zero_form_medium": -0.4504, "zero_form_high": -0.731, "zero_form_low": -0.1698, "zero_capital": 0.0},
    "alloc": {"total": 24_590_762, "total_medium": 22_499_805, "total_high": 19_588_760,
              "alone_RATES": 9_558_006, "pro_RATES": 7_356_601, "inc_RATES": 4_941_631, "euler_RATES": 9_081_725, "rwa_RATES": 113_521_566,
              "alone_EQD": 10_796_189, "pro_EQD": 8_309_606, "inc_EQD": 8_053_975, "euler_EQD": 10_440_243, "rwa_EQD": 130_503_038,
              "alone_MACRO": 6_622_795, "pro_MACRO": 5_097_430, "inc_MACRO": 6_622_795, "euler_MACRO": 6_622_795, "rwa_MACRO": 82_784_936,
              "alone_HEDGE": 4_972_361, "pro_HEDGE": 3_827_125, "inc_HEDGE": -2_345_423,
              "euler_HEDGE": -1_554_002, "rwa_HEDGE": -19_425_019,
              "sum_alone": 31_949_351, "sum_inc": 17_272_978, "sum_rwa": 307_384_521, "diversification": 0.2303,
              "euler_medium_RATES": 7_816_759, "euler_high_RATES": 6_528_148, "euler_high_HEDGE": -2_743_256,
                "euler_medium_HEDGE": -1_828_620,
              "trade_USD-FUT-10Y": -1_417_733, "trade_BRENT-FUT": -254_967, "trade_USD-SWAP-2Y": -236_155,
              "trade_EURUSD-FWD": 3_571_623, "trade_USD-SWAP-10Y": 3_645_600, "trade_ALPHA-STOCK": 4_521_119},
    "flip": {"t_star": 0.4762, "total": 4_924_429, "before_LONG": 4_226_379, "before_SHORT": 698_050, "after_LONG": 3_997_925,
             "after_SHORT": 926_504, "jump": 228_453, "jump_pct": 0.0464},
    "trade": {"small USD 10y payer|marginal": -81_013, "small USD 10y payer|incremental": -78_772,
              "large USD 10y payer|marginal": -2_430_400, "large USD 10y payer|incremental": 273_048,
              "new name in bucket 8|marginal": 302_819, "new name in bucket 8|incremental": 678_352},
}  # fmt: skip


def assert_quoted(results: dict[str, dict[str, float]]) -> None:
    for section, expected in QUOTED.items():
        for key, value in expected.items():
            got = results[section][key]
            assert (round(got) if isinstance(value, int) else round(got, 4)) == value, (section, key, got)


def main() -> dict[str, dict[str, float]]:
    results = {
        "scenarios": scenario_transforms(),
        "max": why_max(),
        "alt": alternative(),
        "eig": matrices(),
        "index": index_hedge_witness(),
        "super": superadditive_witness(),
        "alloc": allocation(),
        "flip": scenario_flip(),
        "trade": pre_trade(),
        "offshore": onshore_offshore(),
    }
    assert_quoted(results)
    print("\nAll note 10 numbers verified.")
    return results


if __name__ == "__main__":
    main()
