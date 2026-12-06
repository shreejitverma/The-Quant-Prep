"""Note 28 capstone: the standardised approach end to end on a hypothetical five-desk portfolio delivered as a CRIF file.

Reads `data/frtb_sample_crif.csv`, runs the engine in `frtb_engine/`, prints the full drill-down
(scenario -> risk class -> measure -> bucket -> risk factor; DRC by bucket; RRAO by trade; SA total and RWA;
desk-level standalone charges) and asserts every number the note quotes against an independent route:
- an independent re-aggregation of every (risk class, measure, scenario) straight from the CSV rows with
  explicit loops over the raw MAR21.4 and MAR21.5 formulas;
- hand calculations with every parameter typed from the MAR text (GIRR USD bucket, FX delta, equity bucket 8,
  DRC with exact fractions, RRAO);
- accounting identities (scenario total = sum of parts, SA = SbM + DRC + RRAO, RWA = 12.5 x SA).

The portfolio is hypothetical. Reporting currency: USD.

Run: python 19-FRTB-Mastery/code/frtb_28_capstone.py
"""

from __future__ import annotations

import csv
import importlib.util
import math
import sys
from collections import Counter, defaultdict
from fractions import Fraction
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))

from frtb_engine import crif  # noqa: E402
from frtb_engine.core import CapitalResult, RiskClass, RiskMeasure, Scenario, Sensitivity  # noqa: E402
from frtb_engine.sa import params as P  # noqa: E402
from frtb_engine.sa import sbm  # noqa: E402
from frtb_engine.sa.capital import SaPortfolio, standardised_by_desk, standardised_capital  # noqa: E402
from frtb_engine.sa.drc import drc_non_securitisation  # noqa: E402
from frtb_engine.sa.sbm import SbmConfig, sbm_capital  # noqa: E402

CRIF_PATH = Path(__file__).resolve().parent / "data" / "frtb_sample_crif.csv"
CONFIG = SbmConfig(reporting_currency="USD", girr_sqrt2=True, fx_sqrt2=True)
D, V, C = RiskMeasure.DELTA, RiskMeasure.VEGA, RiskMeasure.CURVATURE
R2 = math.sqrt(2.0)
SCENARIOS = (Scenario.MEDIUM, Scenario.HIGH, Scenario.LOW)


def close(a: float, b: float, rel: float = 1e-9, abs_tol: float = 1e-6) -> bool:
    return math.isclose(a, b, rel_tol=rel, abs_tol=abs_tol)


def money(x: float) -> str:
    return f"{x:,.0f}"


# ---------------------------------------------------------------------------
# 1. Load and validate
# ---------------------------------------------------------------------------


def load() -> tuple[SaPortfolio, dict[str, int]]:
    print(f"[1] Load {CRIF_PATH.name}")
    portfolio = crif.read_crif(CRIF_PATH, CONFIG)
    with open(CRIF_PATH, newline="", encoding="utf-8") as handle:
        raw = list(csv.DictReader(handle))
    kinds = Counter(
        r["RiskType"].split("_")[0] if not r["RiskType"].startswith(("DRC", "RRAO")) else r["RiskType"].split("_")[0] for r in raw
    )
    counts = {
        "rows": len(raw),
        "sensitivities": len(portfolio.sensitivities),
        "drc": len(portfolio.drc_non_securitisation) + len(portfolio.drc_securitisation_non_ctp) + len(portfolio.drc_securitisation_ctp),
        "rrao": len(portfolio.rrao),
        "desks": len(portfolio.desks),
        "trades": len({(r["Desk"], r["TradeID"]) for r in raw}),
    }
    assert counts["rows"] == counts["sensitivities"] + counts["drc"] + counts["rrao"]
    assert kinds["DRC"] == counts["drc"] and kinds["RRAO"] == counts["rrao"]
    print(
        f"  {counts['rows']} rows = {counts['sensitivities']} sensitivities + {counts['drc']} default risk + {counts['rrao']} residual risk"
    )
    print(f"  {counts['trades']} trades on {counts['desks']} desks: {', '.join(portfolio.desks)}")
    # Five EUR rows are quoted in EUR with AmountUSD alongside: a USD bank takes AmountUSD (MAR21.15).
    eur_rows = [r for r in raw if r["AmountCurrency"] == "EUR"]
    assert len(eur_rows) == 5 and all(float(r["AmountUSD"]) != float(r["Amount"]) for r in eur_rows)
    # Validation is explicit: corrupt one row three ways and read the error.
    for change, expected in (
        ({"Bucket": "19"}, "unknown bucket"),
        ({"Label1": "7"}, "not a prescribed vertex"),
        ({"Label1": ""}, "missing tenor"),
    ):
        target = "CSR_NONSEC_DELTA" if "Bucket" in change else "GIRR_DELTA"
        bad = [dict(r) for r in raw]
        index = next(i for i, r in enumerate(bad) if r["RiskType"] == target)
        bad[index].update(change)
        try:
            crif.parse_rows(bad, CONFIG)
        except crif.CrifError as exc:
            assert expected in str(exc) and exc.row == index + 2
            print(f"  corrupt {target} row {index + 2} {change}: {exc}")
        else:
            raise AssertionError("the corrupted row must be rejected")
    return portfolio, counts


# ---------------------------------------------------------------------------
# 2. SbM drill-down, with an independent re-aggregation from the CSV
# ---------------------------------------------------------------------------

CLASS_OF = {
    "GIRR": RiskClass.GIRR,
    "CSR_NONSEC": RiskClass.CSR_NS,
    "CSR_SECNONCTP": RiskClass.CSR_SEC_NONCTP,
    "CSR_SECCTP": RiskClass.CSR_SEC_CTP,
    "EQ": RiskClass.EQUITY,
    "COMM": RiskClass.COMMODITY,
    "FX": RiskClass.FX,
}
MEASURE_OF = {"DELTA": D, "VEGA": V, "CURV": C}
ABS_SUM_BUCKETS = {(RiskClass.CSR_NS, "16"), (RiskClass.CSR_SEC_CTP, "16"), (RiskClass.CSR_SEC_NONCTP, "25"), (RiskClass.EQUITY, "11")}


def scenario_adjust(rho: float, scenario: Scenario) -> float:
    """MAR21.6, written out again rather than imported."""
    if scenario is Scenario.HIGH:
        return min(1.25 * rho, 1.0)
    if scenario is Scenario.LOW:
        return max(2.0 * rho - 1.0, 0.75 * rho)
    return rho


def reaggregate_from_csv(desks: tuple[str, ...] | None = None) -> dict[tuple[RiskClass, RiskMeasure, Scenario], float]:
    """Net the CSV rows and apply MAR21.4 and MAR21.5 with plain loops. Parameters come from the tables in params.py."""
    net: dict[tuple[RiskClass, RiskMeasure], dict[str, dict[tuple[str, str, str], list[float]]]] = defaultdict(lambda: defaultdict(dict))
    with open(CRIF_PATH, newline="", encoding="utf-8") as handle:
        for r in csv.DictReader(handle):
            if desks is not None and r["Desk"] not in desks:
                continue
            head, _, tail = r["RiskType"].rpartition("_")
            if head not in CLASS_OF:
                continue
            rc, m = CLASS_OF[head], MEASURE_OF[tail]
            if m is C:
                key = (r["Qualifier"], "", "")
                scale = 1.5 if r["Flag"] == "NO_REPORTING_CCY" else 1.0  # MAR21.98
                values = [0.0, float(r["CVRUp"]) / scale, float(r["CVRDown"]) / scale]
            else:
                label2 = r["Label2"] if (m is D or rc is RiskClass.GIRR) else ""
                key = (r["Qualifier"], r["Label1"], label2)
                values = [float(r["AmountUSD"]), 0.0, 0.0]
            cell = net[(rc, m)][r["Bucket"]].setdefault(key, [0.0, 0.0, 0.0])
            for i in range(3):
                cell[i] += values[i]
    out = {}
    for (rc, m), buckets in net.items():
        for scenario in SCENARIOS:
            kb, sb = {}, {}
            for b, factors in buckets.items():
                keys = sorted(factors)
                if m is C:
                    sides, sums = [], []
                    for side in (1, 2):
                        cvr = [factors[k][side] for k in keys]
                        if (rc, b) in ABS_SUM_BUCKETS:
                            sides.append(sum(max(x, 0.0) for x in cvr))
                        else:
                            total = sum(max(x, 0.0) ** 2 for x in cvr)
                            for i, ki in enumerate(keys):
                                for j, kj in enumerate(keys):
                                    if i != j and not (cvr[i] < 0.0 and cvr[j] < 0.0):
                                        total += scenario_adjust(sbm.curvature_correlation(rc, b, ki, kj), scenario) * cvr[i] * cvr[j]
                            sides.append(math.sqrt(max(total, 0.0)))
                        sums.append(sum(cvr))
                    up = sides[0] > sides[1] or (sides[0] == sides[1] and sums[0] > sums[1])
                    kb[b], sb[b] = max(sides), (sums[0] if up else sums[1])
                    continue
                if m is D:
                    ws = [sbm.delta_risk_weight(rc, b, k, CONFIG) * factors[k][0] for k in keys]
                    corr = sbm.delta_correlation
                else:
                    ws = [P.vega_risk_weight(rc, b) * factors[k][0] for k in keys]
                    corr = sbm.vega_correlation
                if (rc, b) in ABS_SUM_BUCKETS:
                    kb[b] = sum(abs(x) for x in ws)
                else:
                    total = 0.0
                    for i, ki in enumerate(keys):
                        for j, kj in enumerate(keys):
                            total += ws[i] * ws[j] * (1.0 if i == j else scenario_adjust(corr(rc, b, ki, kj), scenario))
                    kb[b] = math.sqrt(max(total, 0.0))
                sb[b] = sum(ws)
            outside = [b for b in kb if rc is RiskClass.CSR_SEC_NONCTP and b == "25"]  # MAR21.71
            inside = [b for b in kb if b not in outside]

            def radicand(s: dict[str, float], inside=inside, kb=kb, rc=rc, m=m, scenario=scenario) -> float:
                total = sum(kb[b] ** 2 for b in inside)
                for b in inside:
                    for c in inside:
                        if b == c:
                            continue
                        g = sbm.bucket_gamma(rc, b, c)
                        if m is C:
                            if s[b] < 0.0 and s[c] < 0.0:
                                continue
                            g = g * g
                        total += scenario_adjust(g, scenario) * s[b] * s[c]
                return total

            arg = radicand(sb)
            if arg < 0.0 and m is not C:
                arg = radicand({b: max(min(sb[b], kb[b]), -kb[b]) for b in inside})
            out[(rc, m, scenario)] = math.sqrt(max(arg, 0.0)) + sum(kb[b] for b in outside)
    return out


def sbm_table(result: CapitalResult) -> dict[str, float]:
    print("\n[2] Sensitivities-based method: capital by risk class, measure and correlation scenario (MAR21.6, MAR21.7)")
    oracle = reaggregate_from_csv()
    print(f"  {'risk class':<16}{'measure':<11}{'medium':>14}{'high':>14}{'low':>14}")
    out: dict[str, float] = {}
    medium = result.sbm.scenario(Scenario.MEDIUM)
    assert len(oracle) == 3 * len(medium.measures)
    for m in medium.measures:
        row = []
        for scenario in SCENARIOS:
            engine = result.sbm.scenario(scenario).get(m.risk_class, m.measure)
            assert engine is not None and not engine.floored
            assert close(engine.capital, oracle[(m.risk_class, m.measure, scenario)], rel=1e-10), (m.risk_class, m.measure, scenario)
            out[f"{m.risk_class.value}|{m.measure.value}|{scenario.value}"] = engine.capital
            row.append(engine.capital)
        print(f"  {m.risk_class.value:<16}{m.measure.value:<11}{money(row[0]):>14}{money(row[1]):>14}{money(row[2]):>14}")
    totals = [result.sbm.scenario(s).total for s in SCENARIOS]
    for scenario, total in zip(SCENARIOS, totals, strict=True):
        assert close(total, sum(v for (_, _, sc), v in oracle.items() if sc is scenario), rel=1e-10)
        out[f"total|{scenario.value}"] = total
    print(f"  {'scenario total':<27}{money(totals[0]):>14}{money(totals[1]):>14}{money(totals[2]):>14}")
    print(f"  SbM capital = max = {money(result.sbm.capital)}; binding scenario: {result.sbm.binding.value}")
    assert result.sbm.capital == max(totals) and result.sbm.binding is Scenario.LOW
    out["sbm"] = result.sbm.capital
    # What a per-risk-class maximum would give instead (not the rule): the gap is the cost of ignoring MAR21.7(1).
    per_class_max = sum(max(result.sbm.scenario(s).capital(rc) for s in SCENARIOS) for rc in RiskClass)
    out["per_class_max"] = per_class_max
    out["per_class_gap"] = per_class_max - result.sbm.capital
    # CSR non-CTP delta is the same in every scenario: one risk factor per bucket and gamma = 0 (MAR21.70).
    k1, k16 = 0.009 * 310e6, 0.014 * 1.25 * 85e6  # bucket 1 at 0.9%; bucket 16 at 1.4% x 1.25 (MAR21.64, MAR21.65)
    for scenario in SCENARIOS:
        assert close(result.sbm.scenario(scenario).capital(RiskClass.CSR_SEC_NONCTP), math.sqrt(k1**2 + k16**2), rel=1e-12)
    out["nonctp_k1"], out["nonctp_k16"] = k1, k16
    print(
        f"  sum of each risk class's own worst scenario would be {money(per_class_max)}: "
        f"{money(per_class_max - result.sbm.capital)} more than the rule"
    )
    assert per_class_max > result.sbm.capital
    by_class = {rc: result.sbm.scenario(Scenario.LOW).capital(rc) for rc in RiskClass}
    print("  low scenario by risk class: " + ", ".join(f"{rc.value} {money(v)}" for rc, v in by_class.items()))
    for rc, v in by_class.items():
        out[f"low|{rc.value}"] = v
    assert close(sum(by_class.values()), result.sbm.capital, rel=1e-12)
    return out


# ---------------------------------------------------------------------------
# 3. Trace one number: GIRR delta, USD bucket, by hand
# ---------------------------------------------------------------------------


def trace_girr(result: CapitalResult) -> dict[str, float]:
    print("\n[3] Trace GIRR delta to its inputs: the USD bucket (MAR21.42 to MAR21.50)")
    medium = result.sbm.scenario(Scenario.MEDIUM).get(RiskClass.GIRR, D)
    assert medium is not None
    usd = medium.bucket("USD")
    print(f"  {'curve':<11}{'tenor':>6}{'s_k':>17}{'RW':>9}{'WS_k':>14}")
    for f in usd.factors:
        print(f"  {f.label2:<11}{f.label1:>6}{money(f.sensitivity):>17}{f.risk_weight:>9.4%}{money(f.weighted):>14}")
    # Hand calculation. Factors in the order the engine sorts them: (tenor, curve); risk weights typed from Table 1 and MAR21.43.
    typed = [  # (kind, tenor, curve, s_k, risk weight before sqrt 2)
        ("infl", None, "INFLATION", 260e6, 0.016),
        ("rate", 0.25, "OIS", 40e6, 0.017),
        ("rate", 1.0, "OIS", -310e6, 0.016),
        ("rate", 10.0, "OIS", -1900e6 - 95e6, 0.011),
        ("rate", 2.0, "IBOR3M", 380e6, 0.013),
        ("rate", 2.0, "OIS", -1450e6, 0.013),
        ("rate", 3.0, "OIS", -45e6, 0.012),  # the CREDIT desk's bonds bring rates risk into the same bucket
        ("rate", 30.0, "OIS", 520e6, 0.011),
        ("rate", 5.0, "IBOR3M", -420e6, 0.011),
        ("rate", 5.0, "OIS", 2600e6 - 210e6, 0.011),
    ]
    ws = np.array([rw / R2 * s for _, _, _, s, rw in typed])  # USD is a specified currency: divide by sqrt(2) (MAR21.44)
    assert len(typed) == len(usd.factors) and np.allclose(sorted(ws), sorted(f.weighted for f in usd.factors), rtol=1e-12)
    n = len(typed)

    def rho_medium(a: tuple, b: tuple) -> float:
        if a[0] == "infl" or b[0] == "infl":
            return 0.40  # MAR21.48
        tenor = 1.0 if a[1] == b[1] else max(math.exp(-0.03 * abs(a[1] - b[1]) / min(a[1], b[1])), 0.40)  # MAR21.46
        return tenor if a[2] == b[2] else tenor * 0.999  # MAR21.45, MAR21.47

    out = {"usd_sb": float(ws.sum())}
    for scenario in SCENARIOS:
        rho = np.eye(n)
        for i in range(n):
            for j in range(n):
                if i != j:
                    rho[i, j] = scenario_adjust(rho_medium(typed[i], typed[j]), scenario)
        kb = math.sqrt(float(ws @ rho @ ws))
        engine_bucket = result.sbm.scenario(scenario).get(RiskClass.GIRR, D).bucket("USD")  # type: ignore[union-attr]
        assert close(engine_bucket.kb, kb, rel=1e-10) and close(engine_bucket.sb, float(ws.sum()), rel=1e-10)
        out[f"usd_kb|{scenario.value}"] = kb
    print(
        f"  S_USD = sum WS = {money(out['usd_sb'])}; K_USD = {money(out['usd_kb|medium'])} "
        f"(medium), {money(out['usd_kb|high'])} (high), {money(out['usd_kb|low'])} (low)"
    )
    gross = float(np.abs(ws).sum())
    out["usd_gross"] = gross
    out["usd_ratio"] = out["usd_kb|medium"] / gross
    print(f"  sum |WS| = {money(gross)}: netting and correlation keep {out['usd_kb|medium'] / gross:.1%} of the gross weighted sensitivity")
    print("  buckets (medium): " + "; ".join(f"{b.bucket} K {money(b.kb)} S {money(b.sb)}" for b in medium.buckets))
    for b in medium.buckets:
        out[f"kb|{b.bucket}"], out[f"sb|{b.bucket}"] = b.kb, b.sb
    # Across buckets with gamma = 50% (MAR21.50), typed out for the three currencies.
    k = [out[f"kb|{c}"] for c in ("BRL", "EUR", "USD")]
    s = [out[f"sb|{c}"] for c in ("BRL", "EUR", "USD")]
    across = math.sqrt(sum(x * x for x in k) + 2.0 * 0.50 * (s[0] * s[1] + s[0] * s[2] + s[1] * s[2]))
    assert close(across, medium.capital, rel=1e-10)
    print(f"  GIRR delta (medium) = sqrt(sum K^2 + sum 50% S_b S_c) = {money(across)}")
    # BRL is neither a specified currency nor the reporting currency: full Table 1 weights.
    brl = {f.label1: f.risk_weight for f in medium.bucket("BRL").factors}
    assert brl == {"3": 0.012, "10": 0.011}
    # The EUR cross-currency basis factor is uncorrelated with every other EUR factor (MAR21.49).
    eur = medium.bucket("EUR")
    xccy = next(f for f in eur.factors if f.label2 == "XCCY")
    rest = [f for f in eur.factors if f.label2 != "XCCY"]
    keys = [(f.qualifier, f.label1, f.label2) for f in rest]
    rho_rest = sbm.correlation_matrix(RiskClass.GIRR, D, "EUR", keys, Scenario.MEDIUM)
    w_rest = np.array([f.weighted for f in rest])
    assert close(eur.kb**2, float(w_rest @ rho_rest @ w_rest) + xccy.weighted**2, rel=1e-10)
    out["eur_xccy_ws"] = xccy.weighted
    print(f"  EUR: K^2 = K(rates)^2 + WS(xccy)^2, WS(xccy) = {money(xccy.weighted)} (zero correlation, MAR21.49)")
    return out


# ---------------------------------------------------------------------------
# 4. FX delta and equity bucket 8 by hand
# ---------------------------------------------------------------------------


def trace_fx_equity(result: CapitalResult) -> dict[str, float]:
    print("\n[4] FX delta and equity bucket 8 by hand")
    # Net sensitivities across three desks' trades: EUR 88m + 23m + 17m, JPY -64m - 23m, BRL 19m.
    # EUR, JPY and BRL are all specified pairs against USD (MAR21.88 footnote 22).
    s = {"EUR": 88e6 + 23e6 + 17e6, "JPY": -64e6 - 23e6, "BRL": 19e6}
    ws = {c: 0.15 / R2 * v for c, v in s.items()}
    out = {}
    for scenario in SCENARIOS:
        g = scenario_adjust(0.60, scenario)
        w = list(ws.values())
        fx = math.sqrt(sum(x * x for x in w) + 2.0 * g * (w[0] * w[1] + w[0] * w[2] + w[1] * w[2]))
        assert close(result.sbm.scenario(scenario).get(RiskClass.FX, D).capital, fx, rel=1e-10)  # type: ignore[union-attr]
        out[f"fx|{scenario.value}"] = fx
    out["fx_ws_eur"], out["fx_ws_jpy"], out["fx_ws_brl"] = ws["EUR"], ws["JPY"], ws["BRL"]
    print(f"  FX: WS EUR {money(ws['EUR'])}, JPY {money(ws['JPY'])}, BRL {money(ws['BRL'])} at 15% / sqrt(2) = {0.15 / R2:.4%}")
    print(
        f"  FX delta: {money(out['fx|medium'])} (medium), {money(out['fx|high'])} (high), "
        f"{money(out['fx|low'])} (low): long EUR against short JPY is a hedge, so low binds"
    )
    # Equity bucket 8: TECHA spot nets -62m + 48m = -14m; TECHA repo 55m; TECHB spot 21m. RW 50% spot, 0.50% repo.
    w_a, w_r, w_b = 0.50 * (-62e6 + 48e6), 0.005 * 55e6, 0.50 * 21e6
    rho_ar, rho_ab, rho_rb = 0.999, 0.25, 0.25 * 0.999  # MAR21.78(1), (2)(b), (4)
    kb8 = math.sqrt(w_a**2 + w_r**2 + w_b**2 + 2.0 * (rho_ar * w_a * w_r + rho_ab * w_a * w_b + rho_rb * w_r * w_b))
    engine8 = result.sbm.scenario(Scenario.MEDIUM).get(RiskClass.EQUITY, D).bucket("8")  # type: ignore[union-attr]
    assert close(engine8.kb, kb8, rel=1e-10) and close(engine8.sb, w_a + w_r + w_b, rel=1e-10)
    out["eq8_kb"], out["eq8_sb"] = kb8, w_a + w_r + w_b
    print(
        f"  equity bucket 8: WS TECHA spot {money(w_a)}, TECHA repo {money(w_r)}, "
        f"TECHB spot {money(w_b)}; K_8 = {money(kb8)}, S_8 = {money(w_a + w_r + w_b)}"
    )
    # Equity curvature: TECHB and SPX are long gamma (both CVRs negative); only TECHA contributes.
    curv = result.sbm.scenario(Scenario.MEDIUM).get(RiskClass.EQUITY, C)
    assert curv is not None
    b8, b12 = curv.bucket("8"), curv.bucket("12")
    rho2 = 0.25**2
    up = math.sqrt(4.6e6**2 + 2.0 * rho2 * 4.6e6 * -0.6e6)  # psi = 1: one of the pair is positive
    down = math.sqrt(1.9e6**2 + 2.0 * rho2 * 1.9e6 * -2.3e6)
    assert close(b8.kb_up, up, rel=1e-10) and close(b8.kb_down, down, rel=1e-10) and b8.selected == "up"  # type: ignore[arg-type]
    assert b12.kb == 0.0 and b12.selected == "up" and close(b12.sb, -0.9e6)
    across = math.sqrt(up**2 + 2.0 * 0.45**2 * (4.6e6 - 0.6e6) * -0.9e6)  # gamma(8, 12) = 45%, squared; psi = 1
    assert close(curv.capital, across, rel=1e-10)
    out["eq_curv_kb8"], out["eq_curv"] = up, across
    print(
        f"  equity curvature: K_8+ = {money(up)}, K_8- = {money(down)} -> up "
        f"selected; K_12 = 0 with S_12 = -900,000; charge {money(across)}"
    )
    return out


# ---------------------------------------------------------------------------
# 5. DRC and 6. RRAO
# ---------------------------------------------------------------------------


def drc_and_rrao(result: CapitalResult) -> dict[str, float]:
    print("\n[5] Default risk capital requirement (MAR22)")
    ns = result.drc.non_securitisation
    corp = ns.bucket("corporates")
    print(f"  {'obligor':<12}{'net JTD':>14}{'RW':>8}{'RW x JTD':>13}")
    for p in corp.positions:
        print(f"  {p.key:<12}{money(p.net_jtd):>14}{p.risk_weight:>8.1%}{money(p.risk_weight * p.net_jtd):>13}")
    f = Fraction
    m = 1_000_000
    # Hand calculation in exact fractions of a million. JTD = LGD x notional + P&L, scaled for maturity under one year.
    banka = f(3, 4) * 40 + f(-12, 10) + (f(3, 4) * -35 + f(4, 10))  # senior long and short, same seniority: offset
    bankb = f(3, 4) * 12
    miner = f(3, 4) * 18 - f(1, 2)
    hybank = f(3, 4) * -14 + f(9, 10)
    hyretail = f(1) * 9 - f(7, 10)  # non-senior: LGD 100%
    techa = f(48) * f(1, 4) - f(31)  # cash equity at the three-month election (MAR22.16) against a one-year short
    retail, emsmall = f(17), f(6)
    longs = {
        "BANKA": (banka, f(3, 100)),
        "BANKB": (bankb, f(6, 100)),
        "MINERCO": (miner, f(6, 100)),
        "HYRETAIL": (hyretail, f(15, 100)),
        "RETAILCO": (retail, f(6, 100)),
        "EMSMALLCO": (emsmall, f(15, 100)),
    }
    shorts = {"HYBANK": (hybank, f(30, 100)), "TECHA": (techa, f(2, 100))}
    assert all(v > 0 for v, _ in longs.values()) and all(v < 0 for v, _ in shorts.values())
    net_long, net_short = sum(v for v, _ in longs.values()), -sum(v for v, _ in shorts.values())
    hbr = net_long / (net_long + net_short)
    w_long, w_short = sum(v * rw for v, rw in longs.values()), -sum(v * rw for v, rw in shorts.values())
    corp_drc = w_long - hbr * w_short
    assert {p.key: round(p.net_jtd) for p in corp.positions} == {k: round(float(v) * m) for k, (v, _) in {**longs, **shorts}.items()}
    assert close(corp.hbr, float(hbr), rel=1e-12) and close(corp.capital, float(corp_drc) * m, rel=1e-12)
    print(
        f"  corporates: net long {money(corp.net_long)}, net short {money(corp.net_short)}, "
        f"HBR = {net_long} / {net_long + net_short} = {float(hbr):.5f}"
    )
    print(f"  corporates DRC = {float(w_long):.4f}m - {float(hbr):.5f} x {float(w_short):.2f}m = {money(corp.capital)}")
    sov = ns.bucket("sovereigns")
    brgov = f(3, 4) * 22 - f(6, 10)
    usgov = f(3, 4) * 150 + 2
    assert close(sov.capital, float(brgov * f(15, 100)) * m, rel=1e-12) and close(sov.net_long, float(brgov + usgov) * m, rel=1e-12)
    print(
        f"  sovereigns: USGOV JTD {money(float(usgov) * m)} at 0% (MAR22.7 discretion), "
        f"BRGOV JTD {money(float(brgov) * m)} at 15% -> {money(sov.capital)}"
    )
    sec = result.drc.securitisation_non_ctp
    clo = (f(21) - f(6) * f(1, 2)) * f(11, 100)
    rmbs = f(64) * f(16, 1000)
    assert close(sec.capital, float(clo + rmbs) * m, rel=1e-12)
    print(
        f"  securitisation non-CTP: CLO (21 - 6 x 0.5) x 11% = {money(float(clo) * m)}; "
        f"RMBS 64 x 1.6% = {money(float(rmbs) * m)}; total {money(sec.capital)}"
    )
    ctp = result.drc.securitisation_ctp
    hbr_ctp = f(26, 26 + 40 + 15)
    cdx = f(26) * f(9, 100) - hbr_ctp * f(40) * f(6, 100)
    itraxx = -hbr_ctp * f(15) * f(6, 100)
    ctp_total = max(max(cdx, 0) + f(1, 2) * min(cdx, 0) + max(itraxx, 0) + f(1, 2) * min(itraxx, 0), 0)
    assert close(ctp.bucket("CDX.NA.IG").capital, float(cdx) * m, rel=1e-12) and close(
        ctp.bucket("ITRAXX.EUR").capital, float(itraxx) * m, rel=1e-12
    )
    assert close(ctp.capital, float(ctp_total) * m, rel=1e-12)
    assert close(ctp.bucket("CDX.NA.IG").weighted_long, 2_340_000.0) and close(ctp.bucket("CDX.NA.IG").weighted_short, 2_400_000.0)
    print(
        f"  CTP: HBR_ctp = 26 / 81 = {float(hbr_ctp):.5f}; DRC_CDX = {money(float(cdx) * m)}, "
        f"DRC_ITRAXX = {money(float(itraxx) * m)}; total = {money(ctp.capital)}"
    )
    assert close(result.drc.capital, ns.capital + sec.capital + ctp.capital, rel=1e-12)
    print(
        f"  DRC = {money(ns.capital)} + {money(sec.capital)} + {money(ctp.capital)} "
        f"= {money(result.drc.capital)} (no diversification, MAR22.4)"
    )

    print("\n[6] Residual risk add-on (MAR23)")
    for line in result.rrao.lines:
        note = f"excluded: {line.excluded}" if line.excluded else f"{line.risk_weight:.1%} -> {money(line.add_on)}"
        print(f"  {line.desk:<6}{line.trade_id:<19}{line.kind:<7}{money(line.gross_notional):>13}  {note}")
    rrao = f(1, 1000) * (120 + 75) + f(1, 100) * (30 + 25)
    assert close(result.rrao.capital, float(rrao) * m, rel=1e-12)
    assert sum(1 for line in result.rrao.lines if line.excluded) == 2
    print(f"  RRAO = 0.1% x 195m + 1.0% x 55m = {money(result.rrao.capital)}")
    return {
        "corp_long": corp.net_long,
        "corp_short": corp.net_short,
        "corp_hbr": corp.hbr,
        "corp_drc": corp.capital,
        "corp_w_long": float(w_long) * m,
        "corp_w_short": float(w_short) * m,
        "techa_net": float(techa) * m,
        "banka_net": float(banka) * m,
        "sov_drc": sov.capital,
        "ns_drc": ns.capital,
        "sec_drc": sec.capital,
        "ctp_drc": ctp.capital,
        "ctp_hbr": float(hbr_ctp),
        "ctp_cdx": float(cdx) * m,
        "ctp_itraxx": float(itraxx) * m,
        "drc": result.drc.capital,
        "rrao": result.rrao.capital,
    }


# ---------------------------------------------------------------------------
# 7. Total, RWA and desks; 8. what-ifs; 9. the IMA hook
# ---------------------------------------------------------------------------


def totals_and_desks(portfolio: SaPortfolio, result: CapitalResult, charges: dict[str, float]) -> dict[str, float]:
    print("\n[7] Standardised approach total (MAR20.4) and desks as standalone portfolios (MAR21.7(2)(b))")
    assert close(result.capital, result.sbm.capital + result.drc.capital + result.rrao.capital, rel=1e-12)
    assert close(result.rwa, 12.5 * result.capital, rel=1e-12)
    print(
        f"  SA = SbM {money(result.sbm.capital)} + DRC {money(result.drc.capital)} "
        f"+ RRAO {money(result.rrao.capital)} = {money(result.capital)}"
    )
    print(f"  RWA = 12.5 x SA = {money(result.rwa)} (MAR20.1)")
    desks = standardised_by_desk(portfolio, CONFIG)
    out = {"sa": result.capital, "rwa": result.rwa}
    print(f"  {'desk':<8}{'SbM':>13}{'binding':>9}{'DRC':>12}{'RRAO':>10}{'SA':>13}")
    # Separate corporate hedge benefits for the two desks from the standalone net JTDs (MAR22.23 to MAR22.25).
    credit_long = 2.95 + 9.0 + 13.0 + 8.3
    credit_hbr = credit_long / (credit_long + 9.6)
    eqd_hbr = 23.0 / (23.0 + 19.0)
    drc_by_desk = {
        "CREDIT": (2.95 * 0.03 + (9 + 13) * 0.06 + 8.3 * 0.15 - credit_hbr * 2.88) * 1e6 + charges["sec_drc"] + charges["ctp_drc"],
        "EQD": (1.92 - eqd_hbr * 0.38) * 1e6,
        "RATES": charges["sov_drc"],
    }
    rrao_by_desk = {"EQD": (120e6 + 75e6) / 1000 + 30e6 / 100, "RATES": 25e6 / 100}
    for desk, r in desks.items():
        reference = reaggregate_from_csv((desk,))
        scenario_totals = {sc: sum(v for (_, _, scenario), v in reference.items() if scenario == sc) for sc in SCENARIOS}
        binding = max(scenario_totals, key=scenario_totals.__getitem__)
        assert r.sbm.binding is binding and close(r.sbm.capital, scenario_totals[binding])
        assert close(r.drc.capital, drc_by_desk.get(desk, 0.0))
        assert close(r.rrao.capital, rrao_by_desk.get(desk, 0.0))
        assert close(r.capital, scenario_totals[binding] + drc_by_desk.get(desk, 0.0) + rrao_by_desk.get(desk, 0.0))
        print(
            f"  {desk:<8}{money(r.sbm.capital):>13}{r.sbm.binding.value:>9}"
            f"{money(r.drc.capital):>12}{money(r.rrao.capital):>10}{money(r.capital):>13}"
        )
        out[f"desk|{desk}"] = r.capital
        out[f"desk_sbm|{desk}"] = r.sbm.capital
    standalone = sum(r.capital for r in desks.values())
    out["standalone"] = standalone
    out["diversification"] = standalone - result.capital
    print(
        f"  sum of standalone desks {money(standalone)}; bank {money(result.capital)}; difference "
        f"{money(standalone - result.capital)} ({1.0 - result.capital / standalone:.1%})"
    )
    # RRAO has no netting, so it is exactly additive across desks.
    assert close(sum(r.rrao.capital for r in desks.values()), result.rrao.capital, rel=1e-12)
    # DRC is not additive, and here not even sub-additive: corporates is one bucket with one HBR for the bank.
    out["desk_drc_sum"] = sum(r.drc.capital for r in desks.values())
    print(
        f"  DRC: desks sum to {money(out['desk_drc_sum'])} against "
        f"{money(result.drc.capital)} for the bank (one corporates bucket, one HBR)"
    )
    sbm_sum = sum(r.sbm.capital for r in desks.values())
    out["desk_sbm_sum"] = sbm_sum
    out["desk_sbm_excess"] = sbm_sum - result.sbm.capital
    out["desk_drc_shortfall"] = result.drc.capital - out["desk_drc_sum"]
    out["hbr_credit"] = desks["CREDIT"].drc.non_securitisation.bucket("corporates").hbr
    out["hbr_eqd"] = desks["EQD"].drc.non_securitisation.bucket("corporates").hbr
    bank_hbr = result.drc.non_securitisation.bucket("corporates").hbr
    assert close(out["hbr_credit"], credit_hbr) and close(out["hbr_eqd"], eqd_hbr)
    assert out["hbr_eqd"] < bank_hbr < out["hbr_credit"]
    # The whole DRC gap is the change in hedge benefit on the two short names: HYBANK (CREDIT) loses, TECHA (EQD) gains.
    gap = (out["hbr_credit"] - bank_hbr) * 0.30 * 9.6e6 - (bank_hbr - out["hbr_eqd"]) * 0.02 * 19e6
    assert close(gap, out["desk_drc_shortfall"], rel=1e-9)
    print(f"    corporates HBR: CREDIT desk {out['hbr_credit']:.5f}, EQD desk {out['hbr_eqd']:.5f}, bank {bank_hbr:.5f}")
    assert close(out["desk_sbm_excess"] - out["desk_drc_shortfall"], out["diversification"], rel=1e-9)
    print(f"  SbM: desks sum to {money(sbm_sum)} against {money(result.sbm.capital)} for the bank (GIRR and FX net across desks)")
    assert sbm_sum > result.sbm.capital and out["desk_drc_sum"] < result.drc.capital  # SbM diversifies here; DRC does the opposite
    return out


def what_ifs(portfolio: SaPortfolio, result: CapitalResult) -> dict[str, float]:
    print("\n[8] What-ifs")
    no_election = standardised_capital(portfolio, SbmConfig(girr_sqrt2=False, fx_sqrt2=False))
    out = {"no_election": no_election.capital, "no_election_sbm": no_election.sbm.capital}
    girr_with = result.sbm.scenario(Scenario.LOW).capital(RiskClass.GIRR, D)
    girr_without = no_election.sbm.scenario(Scenario.LOW).capital(RiskClass.GIRR, D)
    fx_with = result.sbm.scenario(Scenario.LOW).capital(RiskClass.FX, D)
    fx_without = no_election.sbm.scenario(Scenario.LOW).capital(RiskClass.FX, D)
    print(
        f"  without the sqrt(2) elections (MAR21.44, MAR21.88): SA "
        f"{money(no_election.capital)}, up {money(no_election.capital - result.capital)}"
    )
    print(
        f"    FX delta {money(fx_with)} -> {money(fx_without)} (x {fx_without / fx_with:.4f}); GIRR "
        f"delta {money(girr_with)} -> {money(girr_without)} (x {girr_without / girr_with:.4f})"
    )
    assert close(fx_without / fx_with, R2, rel=1e-12)  # every FX pair in the book is specified: exactly sqrt(2)
    assert 1.0 < girr_without / girr_with < R2  # BRL was never divided, so GIRR rises by less than sqrt(2)
    out["girr_ratio"] = girr_without / girr_with
    out["no_election_delta"] = no_election.capital - result.capital
    out["fx_without"], out["girr_without"] = fx_without, girr_without
    # Cash equity at more than one year instead of three months (MAR22.16): TECHA flips from net short 19m to net long 17m.
    one_year = [
        p
        if p.trade_id != "TECHA-STOCK"
        else type(p)(p.desk, p.trade_id, p.obligor, p.bucket, p.rating, p.seniority, p.notional, p.pnl, 1.0)
        for p in portfolio.drc_non_securitisation
    ]
    corp_1y = drc_non_securitisation(one_year).bucket("corporates")
    techa_1y = next(p.net_jtd for p in corp_1y.positions if p.key == "TECHA")
    assert close(techa_1y, 48e6 - 31e6)
    # By hand: net long 73.25m, net short 9.6m; weighted long 4.5735m + 2% x 17m, weighted short 2.88m.
    assert close(corp_1y.capital, (4.5735e6 + 0.02 * 17e6) - 73.25 / 82.85 * 2.88e6, rel=1e-12)
    out["techa_net_1y"], out["corp_drc_1y"] = techa_1y, corp_1y.capital
    print(f"  TECHA stock at a one-year maturity: net JTD {money(techa_1y)}, corporates DRC {money(corp_1y.capital)}")
    # The alternative specification of MAR21.4(5)(b): ten short IG banks against ten long HY banks.
    extra = []
    for i in range(10):
        extra.append(Sensitivity("WHATIF", f"IG{i}", RiskClass.CSR_NS, D, "3", f"IGBANK{i}", "5", "CDS", -24e6))
        extra.append(Sensitivity("WHATIF", f"HY{i}", RiskClass.CSR_NS, D, "11", f"HYBANK{i}", "5", "CDS", 10e6))
    alt = sbm_capital(extra, CONFIG)
    low = alt.scenario(Scenario.LOW).get(RiskClass.CSR_NS, D)
    assert low is not None and low.alternative_sb and not low.floored
    r = scenario_adjust(0.35, Scenario.LOW)
    k3 = 0.05 * 24e6 * math.sqrt(10 + 90 * r)
    k11 = 0.12 * 10e6 * math.sqrt(10 + 90 * r)
    g = scenario_adjust(0.50, Scenario.LOW)
    raw = k3**2 + k11**2 + 2.0 * g * (10 * 0.05 * -24e6) * (10 * 0.12 * 10e6)
    assert raw < 0.0 and close(low.capital, math.sqrt(k3**2 + k11**2 - 2.0 * g * k3 * k11), rel=1e-10)
    out["alt_capital"], out["alt_k3"], out["alt_k11"] = low.capital, k3, k11
    print(
        f"  alternative specification: K_3 = {money(k3)}, K_11 = {money(k11)}, "
        f"unclipped S_3 = -12,000,000 and S_11 = 12,000,000 give a negative"
    )
    print(f"    radicand; with S_b clipped to +/-K_b the low-scenario charge is {money(low.capital)}")
    # A GIRR bucket whose K_b is floored at zero: the +/-1 weighted-sensitivity vector that breaks Table 2.
    signs = [-1, 0, 1, 1, 0, -1, -1, -1, 1, 1]
    floor = [
        Sensitivity("WHATIF", f"N{t:g}", RiskClass.GIRR, D, "NOK", "NOK", f"{t:g}", "OIS", sg * 1e6 / P.GIRR_RW[t])
        for sg, t in zip(signs, P.GIRR_TENORS, strict=True)
        if sg
    ]
    floored = sbm_capital(floor, SbmConfig(girr_sqrt2=False))
    kb = floored.scenario(Scenario.MEDIUM).get(RiskClass.GIRR, D).bucket("NOK").kb  # type: ignore[union-attr]
    quad = float(np.array(signs) @ (np.array(P.GIRR_TABLE2_PUBLISHED) / 100.0) @ np.array(signs))
    assert kb == 0.0 and close(quad, -1.044, abs_tol=1e-9)
    out["floor_quad"] = quad
    print(
        f"  eight NOK tenor positions of 1m weighted sensitivity each, signed "
        f"(-,+,+,-,-,-,+,+): Table 2 quadratic form = {quad:.3f}, K_b floored at 0"
    )
    return out


def ima_hook(portfolio: SaPortfolio, result: CapitalResult) -> dict[str, float]:
    print("\n[9] Where the internal models approach plugs in")
    in_model = ("RATES", "FXO")  # hypothetical: desks with model approval; the rest stay on the standardised approach
    out_of_model = tuple(d for d in portfolio.desks if d not in in_model)
    sa_out = standardised_capital(portfolio.for_desks(out_of_model), CONFIG)
    sa_in = standardised_capital(portfolio.for_desks(in_model), CONFIG)
    print(f"  hypothetical model scope: {', '.join(in_model)}; standardised desks: {', '.join(out_of_model)}")
    print(f"  SA of the out-of-model desks as one portfolio: {money(sa_out.capital)} (the standardised term of the IMA aggregate)")
    print(
        f"  SA of the in-model desks: {money(sa_in.capital)}; SA of all desks: "
        f"{money(result.capital)} (computed and reported regardless, MAR20.2)"
    )
    split_cost = sa_out.capital + sa_in.capital - result.capital
    print(f"  two SA portfolios instead of one cost {money(split_cost)} more: the GIRR and FX netting between the two groups is lost")
    spec = importlib.util.find_spec("frtb_engine.ima")
    print(f"  frtb_engine.ima present in this checkout: {spec is not None}")
    return {"sa_out": sa_out.capital, "sa_in": sa_in.capital, "split_cost": split_cost}


# Every value the script prints, as a literal: a change in the engine, the parameters or the CSV fails here.
QUOTED: dict[str, float] = {
    "count|rows": 96,
    "count|sensitivities": 72,
    "count|drc": 18,
    "count|rrao": 6,
    "count|desks": 5,
    "count|trades": 49,
    "GIRR|DELTA|medium": 12_450_138,
    "GIRR|DELTA|high": 12_551_494,
    "GIRR|DELTA|low": 12_347_950,
    "GIRR|VEGA|medium": 5_307_369,
    "GIRR|VEGA|high": 3_358_571,
    "GIRR|VEGA|low": 6_712_401,
    "GIRR|CURVATURE|medium": 5_722_325,
    "GIRR|CURVATURE|high": 5_677_037,
    "GIRR|CURVATURE|low": 5_767_257,
    "CSR_NS|DELTA|medium": 10_193_946,
    "CSR_NS|DELTA|high": 9_123_933,
    "CSR_NS|DELTA|low": 11_161_852,
    "CSR_NS|VEGA|medium": 1_900_000,
    "CSR_NS|VEGA|high": 1_900_000,
    "CSR_NS|VEGA|low": 1_900_000,
    "CSR_NS|CURVATURE|medium": 350_000,
    "CSR_NS|CURVATURE|high": 350_000,
    "CSR_NS|CURVATURE|low": 350_000,
    "CSR_SEC_NONCTP|DELTA|medium": 3_161_765,
    "CSR_SEC_NONCTP|DELTA|high": 3_161_765,
    "CSR_SEC_NONCTP|DELTA|low": 3_161_765,
    "CSR_SEC_CTP|DELTA|medium": 3_000_000,
    "CSR_SEC_CTP|DELTA|high": 3_069_507,
    "CSR_SEC_CTP|DELTA|low": 2_928_844,
    "EQUITY|DELTA|medium": 12_115_105,
    "EQUITY|DELTA|high": 11_277_456,
    "EQUITY|DELTA|low": 12_898_471,
    "EQUITY|VEGA|medium": 4_174_287,
    "EQUITY|VEGA|high": 3_896_771,
    "EQUITY|VEGA|low": 4_434_469,
    "EQUITY|CURVATURE|medium": 4_399_659,
    "EQUITY|CURVATURE|high": 4_348_132,
    "EQUITY|CURVATURE|low": 4_450_590,
    "COMMODITY|DELTA|medium": 5_329_516,
    "COMMODITY|DELTA|high": 4_773_625,
    "COMMODITY|DELTA|low": 5_832_666,
    "COMMODITY|VEGA|medium": 1_300_000,
    "COMMODITY|VEGA|high": 1_300_000,
    "COMMODITY|VEGA|low": 1_300_000,
    "COMMODITY|CURVATURE|medium": 1_100_000,
    "COMMODITY|CURVATURE|high": 1_100_000,
    "COMMODITY|CURVATURE|low": 1_100_000,
    "FX|DELTA|medium": 11_563_434,
    "FX|DELTA|high": 9_937_712,
    "FX|DELTA|low": 12_987_220,
    "FX|VEGA|medium": 2_098_943,
    "FX|VEGA|high": 2_158_703,
    "FX|VEGA|low": 2_037_430,
    "FX|CURVATURE|medium": 2_131_666,
    "FX|CURVATURE|high": 2_171_405,
    "FX|CURVATURE|low": 2_091_172,
    "total|medium": 86_298_153,
    "total|high": 80_156_112,
    "total|low": 91_462_085,
    "sbm": 91_462_085,
    "per_class_max": 91_602_749,
    "per_class_gap": 140_664,
    "nonctp_k1": 2_790_000,
    "nonctp_k16": 1_487_500,
    "low|GIRR": 24_827_608,
    "low|CSR_NS": 13_411_852,
    "low|CSR_SEC_NONCTP": 3_161_765,
    "low|CSR_SEC_CTP": 2_928_844,
    "low|EQUITY": 21_783_530,
    "low|COMMODITY": 8_232_666,
    "low|FX": 17_115_821,
    "usd_sb": -6_452_349,
    "usd_kb|medium": 9_384_917,
    "usd_kb|high": 9_662_784,
    "usd_kb|low": 9_098_568,
    "usd_gross": 65_552_334,
    "usd_ratio": 0.14317,
    "kb|BRL": 4_186_243,
    "sb|BRL": -3_450_000,
    "kb|EUR": 6_055_310,
    "sb|EUR": 961_665,
    "kb|USD": 9_384_917,
    "sb|USD": -6_452_349,
    "eur_xccy_ws": -3_846_661,
    "fx|medium": 11_563_434,
    "fx|high": 9_937_712,
    "fx|low": 12_987_220,
    "fx_ws_eur": 13_576_450,
    "fx_ws_jpy": -9_227_743,
    "fx_ws_brl": 2_015_254,
    "eq8_kb": 10_962_289,
    "eq8_sb": 3_775_000,
    "eq_curv_kb8": 4_562_346,
    "eq_curv": 4_399_659,
    "corp_long": 56_250_000,
    "corp_short": 28_600_000,
    "corp_hbr": 0.66293,
    "corp_drc": 2_412_333,
    "corp_w_long": 4_573_500,
    "corp_w_short": 3_260_000,
    "techa_net": -19_000_000,
    "banka_net": 2_950_000,
    "sov_drc": 2_385_000,
    "ns_drc": 4_797_333,
    "sec_drc": 3_004_000,
    "ctp_drc": 1_425_185,
    "ctp_hbr": 0.32099,
    "ctp_cdx": 1_569_630,
    "ctp_itraxx": -288_889,
    "drc": 9_226_518,
    "rrao": 745_000,
    "sa": 101_433_603,
    "rwa": 1_267_920_044,
    "desk|COMM": 8_232_666,
    "desk_sbm|COMM": 8_232_666,
    "desk|CREDIT": 27_055_392,
    "desk_sbm|CREDIT": 22_207_479,
    "desk|EQD": 25_793_557,
    "desk_sbm|EQD": 23_586_652,
    "desk|FXO": 15_733_068,
    "desk_sbm|FXO": 15_733_068,
    "desk|RATES": 25_832_668,
    "desk_sbm|RATES": 23_197_668,
    "standalone": 102_647_349,
    "diversification": 1_213_745,
    "desk_drc_sum": 8_944_817,
    "desk_sbm_sum": 92_957_531,
    "desk_sbm_excess": 1_495_446,
    "desk_drc_shortfall": 281_701,
    "hbr_credit": 0.77596,
    "hbr_eqd": 0.54762,
    "no_election": 111_002_204,
    "no_election_sbm": 101_030_686,
    "girr_ratio": 1.33926,
    "no_election_delta": 9_568_601,
    "fx_without": 18_366_702,
    "girr_without": 16_537_069,
    "techa_net_1y": 17_000_000,
    "corp_drc_1y": 2_367_212,
    "alt_capital": 7_779_781,
    "alt_k3": 6_958_448,
    "alt_k11": 6_958_448,
    "floor_quad": -1.044,
    "sa_out": 61_363_315,
    "sa_in": 41_565_735,
    "split_cost": 1_495_446,
}


def assert_quoted(values: dict[str, float]) -> None:
    for key, literal in QUOTED.items():
        got = values[key]
        if isinstance(literal, float) and abs(literal) < 10.0:
            assert round(got, 5) == literal, (key, got, literal)
        else:
            assert round(got) == literal, (key, got, literal)


def main() -> dict[str, float]:
    portfolio, counts = load()
    result = standardised_capital(portfolio, CONFIG)
    values: dict[str, float] = {f"count|{k}": float(v) for k, v in counts.items()}
    values.update(sbm_table(result))
    values.update(trace_girr(result))
    values.update(trace_fx_equity(result))
    values.update(drc_and_rrao(result))
    values.update(totals_and_desks(portfolio, result, values))
    values.update(what_ifs(portfolio, result))
    values.update(ima_hook(portfolio, result))
    assert_quoted(values)
    print("\nAll capstone numbers verified.")
    return values


if __name__ == "__main__":
    main()
