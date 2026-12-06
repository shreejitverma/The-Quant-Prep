"""Note 27: model validation statistics for FRTB internal models and SA sensitivities.

Every number quoted in 27-Model-Validation-and-Supervisory-Review.md is printed and asserted against an
independent route:
- Kupiec's proportion-of-failures test (`rules.validation.kupiec_pof`) against the likelihood ratio written in
  relative-entropy form and a p-value from the normal distribution instead of erfc;
- Christoffersen's independence test against a day-by-day Markov log-likelihood;
- probability-integral-transform p-values with the logistic tails of the ECB guide (footnote 17) against a
  second implementation, and their uniformity against a brute-force Kolmogorov-Smirnov distance;
- ES/VaR ratios: closed forms (engine `ima.es`) and a seeded simulation of the 250-scenario estimator;
- an SA challenger calculation of GIRR delta against the production engine, with a configuration defect;
- shares of the ECB TRIM market risk findings from the counts the report publishes.

Simulations: numpy default_rng with the seeds named below; quoted as "about" with 4-standard-error tolerances.

Run: python 19-FRTB-Mastery/code/frtb_27_model_validation.py
"""

from __future__ import annotations

import math
import sys
from pathlib import Path
from statistics import NormalDist

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))

from frtb_engine.core import RiskClass, RiskMeasure, Sensitivity  # noqa: E402
from frtb_engine.ima import es as E  # noqa: E402
from frtb_engine.ima.backtest import bankwide_zone, binomial_cdf  # noqa: E402
from frtb_engine.rules import validation as V  # noqa: E402
from frtb_engine.sa.sbm import SbmConfig, sbm_capital  # noqa: E402

NORMAL = NormalDist()
SEED_PIT = 27
SEED_RATIO = 76


def close(a: float, b: float, rel: float = 1e-12, abs_tol: float = 1e-12) -> bool:
    return math.isclose(a, b, rel_tol=rel, abs_tol=abs_tol)


# ---------------------------------------------------------------------------
# 1. Kupiec proportion of failures
# ---------------------------------------------------------------------------


def kupiec() -> None:
    print("[1] Kupiec test: 7 exceptions in 250 days at 99%")
    n, x, p = 250, 7, 0.01
    test = V.kupiec_pof(x, n, p)
    q = x / n
    lr = 2.0 * (x * math.log(q / p) + (n - x) * math.log((1 - q) / (1 - p)))  # 2 n KL(q || p)
    pv = 2.0 * (1.0 - NORMAL.cdf(math.sqrt(lr)))  # chi-square(1) tail = two-sided normal tail
    assert close(test.statistic, lr, 1e-12) and close(test.p_value, pv, 1e-9)
    exact = 1.0 - binomial_cdf(x - 1, n, p)
    crit = V.kupiec_critical_count(n, p)
    assert V.kupiec_pof(crit - 1, n, p).p_value >= 0.05 > V.kupiec_pof(crit, n, p).p_value
    zone = bankwide_zone(x)
    assert zone.zone.value == "amber" and zone.multiplier == 1.83  # MAR32.9 Table 1
    assert f"{lr:.4f}" == "5.4970" and f"{pv:.4f}" == "0.0190" and f"{exact:.4f}" == "0.0137" and crit == 7
    assert f"{V.kupiec_pof(0, n, p).statistic:.4f}" == "5.0252"
    assert f"{NORMAL.inv_cdf(0.975) ** 2:.2f}" == "3.84" and V.kupiec_pof(0, n, p).statistic > NORMAL.inv_cdf(0.975) ** 2
    print(f"  LR = {lr:.4f}, asymptotic p = {pv:.4f}, exact P(X >= 7) = {exact:.4f}; rejection starts at {crit} exceptions")
    print(f"  zero exceptions also rejects: LR = {V.kupiec_pof(0, n, p).statistic:.4f} (a model can be too conservative)")
    print(f"  Basel traffic light for 7: {zone.zone.value}, multiplier {zone.multiplier}")


# ---------------------------------------------------------------------------
# 2. Christoffersen independence
# ---------------------------------------------------------------------------

CLUSTER_DAYS = (40, 41, 42, 120, 121, 200, 230)


def christoffersen() -> None:
    print("[2] Christoffersen independence test on clustered exceptions")
    hits = np.zeros(250, dtype=int)
    hits[list(CLUSTER_DAYS)] = 1
    counts = V.transition_counts(hits)
    test = V.christoffersen_independence(hits)

    # Day-by-day log-likelihoods: independent Bernoulli against a two-state Markov chain.
    seq = hits.tolist()
    trans = [(a, b) for a, b in zip(seq[:-1], seq[1:], strict=True)]
    pi = sum(b for _, b in trans) / len(trans)
    p01 = sum(1 for a, b in trans if a == 0 and b == 1) / sum(1 for a, _ in trans if a == 0)
    p11 = sum(1 for a, b in trans if a == 1 and b == 1) / sum(1 for a, _ in trans if a == 1)
    ll0 = sum(math.log(pi if b else 1 - pi) for _, b in trans)
    ll1 = sum(math.log((p11 if a else p01) if b else (1 - (p11 if a else p01))) for a, b in trans)
    lr = 2.0 * (ll1 - ll0)
    assert counts == (238, 4, 4, 3) and close(test.statistic, lr, 1e-10)
    pof = V.kupiec_pof(7, 250, 0.01)
    assert f"{p11 / p01:.0f}" == "26"
    spread = np.zeros(250, dtype=int)
    spread[[30, 65, 100, 135, 170, 205, 240]] = 1
    assert V.christoffersen_independence(spread).p_value > 0.05
    cc = V.conditional_coverage(hits, 0.01)
    assert f"{test.statistic:.2f}" == "13.49" and f"{test.p_value:.5f}" == "0.00024"
    assert f"{cc.statistic:.2f}" == "18.98" and f"{cc.p_value:.6f}" == "0.000075"
    assert close(cc.statistic, pof.statistic + test.statistic) and close(cc.p_value, math.exp(-cc.statistic / 2))
    print(f"  (n00, n01, n10, n11) = {counts}; pi_01 = {p01:.4f}, pi_11 = {p11:.4f}")
    print(f"  LR_ind = {test.statistic:.2f}, p = {test.p_value:.5f}; conditional coverage LR = {cc.statistic:.2f}, p = {cc.p_value:.6f}")


# ---------------------------------------------------------------------------
# 3. PIT p-values and their uniformity
# ---------------------------------------------------------------------------


def pit_second_route(x: float, scenarios: np.ndarray) -> float:
    xs = np.sort(scenarios)
    n = xs.size
    pk = np.arange(1, n + 1) / (n + 1)
    if x < xs[0]:
        t = (x / xs[0]) * math.log(pk[0] / (1 - pk[0]))
        return 1.0 / (1.0 + math.exp(-t))
    if x > xs[-1]:
        t = (x / xs[-1]) * math.log(pk[-1] / (1 - pk[-1]))
        return 1.0 / (1.0 + math.exp(-t))
    return float(np.interp(x, xs, pk))


def brute_uniform_ks(u: list[float]) -> float:
    n = len(u)
    pts = sorted(u)
    best = 0.0
    for i, v in enumerate(pts):
        best = max(best, abs((i + 1) / n - v), abs(i / n - v))
    return best


def pit() -> None:
    print(f"[3] PIT p-values over 250 days (seed {SEED_PIT})")
    rng = np.random.default_rng(SEED_PIT)
    realised = rng.standard_normal(250)
    base = rng.standard_normal((250, 250))
    crit = 1.358 / math.sqrt(250)  # asymptotic 5% Kolmogorov critical value
    results = {}
    for label, model_sigma in (("correct", 1.0), ("20% low", 0.8), ("30% low", 0.7)):
        scen = base * model_sigma
        pv = [V.pit_p_value(realised[t], scen[t]) for t in range(250)]
        pv2 = [pit_second_route(realised[t], scen[t]) for t in range(250)]
        assert all(close(a, b, 1e-10, 1e-12) for a, b in zip(pv, pv2, strict=True))
        d = V.uniformity_ks(pv)
        assert close(d, brute_uniform_ks(pv), 1e-12)
        var99 = np.array([E.value_at_risk(scen[t], 0.99) for t in range(250)])
        exc = int((-realised > var99).sum())
        lor = V.loss_overshooting_ratios(realised, var99)
        results[label] = (d, exc, lor)
        print(f"  {label:<11} model sigma {model_sigma}: KS to uniform {d:.4f} (5% critical {crit:.4f}), 99% exceptions {exc}")
    d_ok, exc_ok, _ = results["correct"]
    d_20, exc_20, _ = results["20% low"]
    d_30, exc_30, lor_30 = results["30% low"]
    assert d_ok < d_20 < crit < d_30
    assert f"{crit:.4f}" == "0.0859" and f"{d_ok:.4f}" == "0.0328" and f"{d_20:.4f}" == "0.0735" and f"{d_30:.4f}" == "0.1024"
    assert (exc_ok, exc_20, exc_30) == (1, 11, 18)
    assert f"{lor_30.mean():.3f}" == "0.238" and f"{lor_30.max():.3f}" == "0.730"
    print("  the 20% understatement passes the uniformity test but produces 11 exceptions: the KS test weighs the body")
    print(f"  30% understatement: mean loss overshooting ratio {lor_30.mean():.3f}, largest {lor_30.max():.3f}")
    # Footnote 17's own example: the p-value of the realised P&L equal to the empirical 99% VaR level.
    xs = np.sort(base[0])
    assert close(V.pit_p_value(xs[2], xs), 3 / 251)
    print(f"  a P&L equal to the 3rd worst of 250 scenarios has p = 3/251 = {3 / 251:.4f}")


# ---------------------------------------------------------------------------
# 4. ES/VaR ratio and the ECB 0.9 threshold
# ---------------------------------------------------------------------------


def t5_cdf(t: float) -> float:
    """Closed-form Student t CDF for 5 degrees of freedom: 1/2 + (theta + sin cos (1 + 2/3 cos^2)) / pi."""
    th = math.atan(t / math.sqrt(5.0))
    return 0.5 + (th + math.sin(th) * math.cos(th) * (1.0 + 2.0 / 3.0 * math.cos(th) ** 2)) / math.pi


def t5_ratio_by_quadrature() -> float:
    """ES(97.5%) / VaR(99%) for t(5): quantiles by bisection on the closed-form CDF, ES by Simpson quadrature."""

    def quantile(a: float) -> float:
        lo, hi = 0.0, 50.0
        for _ in range(200):
            mid = 0.5 * (lo + hi)
            lo, hi = (mid, hi) if t5_cdf(mid) < a else (lo, mid)
        return 0.5 * (lo + hi)

    c = math.gamma(3.0) / (math.sqrt(5.0 * math.pi) * math.gamma(2.5))

    def x_pdf(x: float) -> float:
        return x * c * (1.0 + x * x / 5.0) ** -3.0

    q975, q99 = quantile(0.975), quantile(0.99)
    # Substitute x = q / u on (0, 1] so the infinite tail becomes a finite interval; integrand x f(x) q / u^2.
    m = 20_000
    h = 1.0 / m
    total = 0.0
    for i in range(m + 1):
        u = max(i * h, 1e-12)
        w = 1 if i in (0, m) else (4 if i % 2 else 2)
        total += w * x_pdf(q975 / u) * q975 / (u * u)
    es = total * h / 3.0 / 0.025
    return es / q99


def es_var_ratio() -> None:
    print(f"[4] ES(97.5%) / VaR(99%) (seed {SEED_RATIO})")
    normal = E.normal_es(0.975) / E.normal_var(0.99)
    z975, z99 = NORMAL.inv_cdf(0.975), NORMAL.inv_cdf(0.99)
    assert close(normal, NORMAL.pdf(z975) / 0.025 / z99, 1e-12)
    t5 = E.student_t_es(0.975, 5) / E.student_t_var(0.99, 5)
    assert close(t5, t5_ratio_by_quadrature(), 1e-8)
    assert f"{normal:.4f}" == "1.0049" and f"{t5:.4f}" == "1.0466"
    rng = np.random.default_rng(SEED_RATIO)
    batches = []
    allr = []
    for _ in range(20):
        r = []
        for _ in range(1000):
            x = rng.standard_t(5, 250)
            ratio = E.expected_shortfall(x, 0.975) / E.value_at_risk(x, 0.99)
            # At n=250, ES integrates six whole order statistics and one quarter of the seventh.
            tail = sorted(-x, reverse=True)[:7]
            assert close(ratio, (4 * sum(tail[:6]) + tail[6]) / (25 * tail[2]), 1e-12)
            r.append(ratio)
        batches.append(float(np.quantile(r, 0.05)))
        allr.extend(r)
    q05 = float(np.quantile(allr, 0.05))
    se = float(np.std(batches, ddof=1)) / math.sqrt(len(batches))
    mean = float(np.mean(allr))
    assert abs(q05 - 0.90) < 4 * se
    assert f"{q05:.3f}" == "0.900" and f"{mean:.3f}" == "1.026"
    assert f"{se:.4f}" == "0.0006"
    print(f"  population: normal {normal:.4f}, Student t(5) {t5:.4f}")
    print(f"  one-day estimate from 250 t(5) scenarios: mean {mean:.3f}, 5% quantile about {q05:.3f} (SE {se:.4f})")


# ---------------------------------------------------------------------------
# 5. An SA challenger calculation
# ---------------------------------------------------------------------------


def sa_challenger() -> None:
    print("[5] Independent recomputation of GIRR delta (MAR21.42 to MAR21.46)")
    ladder = {2.0: 150e6, 5.0: -220e6, 10.0: 90e6}
    sens = tuple(
        Sensitivity("RATES", f"T{t}", RiskClass.GIRR, RiskMeasure.DELTA, "USD", "USD", f"{t:g}", "OIS", s) for t, s in ladder.items()
    )
    rw = {2.0: 0.013, 5.0: 0.011, 10.0: 0.011}  # MAR21.42 Table 1

    def challenger(sqrt2: bool) -> float:
        ws = {t: rw[t] / (math.sqrt(2.0) if sqrt2 else 1.0) * s for t, s in ladder.items()}
        out = []
        for scen in ("medium", "high", "low"):
            total = 0.0
            for tk, wk in ws.items():
                for tl, wl in ws.items():
                    rho = 1.0 if tk == tl else max(math.exp(-0.03 * abs(tk - tl) / min(tk, tl)), 0.40)
                    if tk != tl:
                        rho = {"medium": rho, "high": min(1.25 * rho, 1.0), "low": max(2 * rho - 1, 0.75 * rho)}[scen]
                    total += rho * wk * wl
            out.append(math.sqrt(max(total, 0.0)))
        return max(out)

    production = sbm_capital(sens, SbmConfig(girr_sqrt2=True)).capital
    defect = sbm_capital(sens, SbmConfig(girr_sqrt2=False)).capital
    assert close(production, challenger(True), 1e-12) and close(defect, challenger(False), 1e-12)
    assert close(defect / production, math.sqrt(2.0), 1e-12)
    assert f"{defect / production - 1.0:.0%}" == "41%"
    assert f"{production:,.0f}" == "505,479" and f"{defect:,.0f}" == "714,855"
    print(f"  production (sqrt 2 elected) {production:,.0f} = challenger; a run without the election gives {defect:,.0f}")


# ---------------------------------------------------------------------------
# 6. ECB TRIM market risk findings (report of April 2021, Figure 9 and section 4.4.2)
# ---------------------------------------------------------------------------

TRIM_TOPICS = {
    "VaR/sVaR methodology": 240,
    "regulatory back-testing": 159,
    "scope of IMA": 152,
    "IRC methodology": 120,
    "validation and internal back-testing": 91,
    "risks not in the model engines": 73,
    "governance": 41,
    "other": 22,
    "internal audit": 17,
}


def trim() -> None:
    print("[6] TRIM market risk findings")
    total = sum(TRIM_TOPICS.values())
    assert total == 915 and sum((26, 48, 23, 3)) == 100
    shares = {k: v / total for k, v in TRIM_TOPICS.items()}
    assert f"{shares['VaR/sVaR methodology']:.1%}" == "26.2%" and f"{shares['regulatory back-testing']:.1%}" == "17.4%"
    assert f"{shares['scope of IMA']:.1%}" == "16.6%" and f"{shares['validation and internal back-testing']:.1%}" == "9.9%"
    assert f"{total / 31:.1f}" == "29.5"
    for k, v in TRIM_TOPICS.items():
        print(f"  {k:<38} {v:>4}  {shares[k]:.1%}")
    print(f"  total {total} over 31 investigations = {total / 31:.1f} per investigation")


def main() -> None:
    kupiec()
    christoffersen()
    pit()
    es_var_ratio()
    sa_challenger()
    trim()
    print("All note 27 numbers verified.")


if __name__ == "__main__":
    main()
