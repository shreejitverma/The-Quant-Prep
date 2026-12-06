"""Note 03: trading desks, model approval and desk-level eligibility, run through the engine.

Every number quoted in 03-Trading-Desks-and-Model-Approval.md is printed and asserted against an independent route:
- four hypothetical desks classified by `ima.capital.desk_status` (MAR32.19, MAR32.42) against brute-force
  exception counts, Spearman's rank-difference formula and a brute-force Kolmogorov-Smirnov distance;
- the amber surcharge and ACR_total (engine `amber_surcharge`, `aggregate_capital`, MAR33.43 to MAR33.45)
  against exact fractions, and the 10% IMA share of MAR32.2;
- the quarterly desk path of MAR32.43 and MAR32.44 (`rules.desk_eligibility.state_path`) against a
  transition table typed from the text;
- the probability that desk backtesting fails a correct or a mis-scaled model, exact multinomial sum (engine)
  against a sum conditioned on the 99% count, the binomial tail and a seeded simulation within 4 standard errors.

Desk P&L series are simulated with seed 20261204: Student-t P&L with 5 degrees of freedom and unit variance.

Run: python 19-FRTB-Mastery/code/frtb_03_desks_model_approval.py
"""

from __future__ import annotations

import math
import sys
from fractions import Fraction
from pathlib import Path
from statistics import NormalDist

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))

from frtb_engine.ima.capital import aggregate_capital, amber_surcharge, desk_status, ima_share, meets_min_ima_share  # noqa: E402
from frtb_engine.ima.types import DeskRecord, Zone  # noqa: E402
from frtb_engine.rules import desk_eligibility as DE  # noqa: E402

SEED = 20261204
N_DAYS = 250
NORMAL = NormalDist()
Z99, Z975 = NORMAL.inv_cdf(0.99), NORMAL.inv_cdf(0.975)


def close(a: float, b: float, rel: float = 1e-12, abs_tol: float = 1e-9) -> bool:
    return math.isclose(a, b, rel_tol=rel, abs_tol=abs_tol)


# ---------------------------------------------------------------------------
# 1. Four desks through backtesting and the PLA test
# ---------------------------------------------------------------------------

# name: (model volatility used for VaR, RTPL noise as a share of P&L volatility)
DESK_SPECS = {
    "RATES": (1.05, 0.15),
    "CREDIT": (1.10, 0.70),
    "EMFX": (1.10, 1.00),
    "EXOTICS": (0.60, 0.20),
}


def build_desks() -> list[DeskRecord]:
    rng = np.random.default_rng(SEED)
    desks = []
    for name, (model_sigma, noise) in DESK_SPECS.items():
        hpl = rng.standard_t(5, N_DAYS) / math.sqrt(5.0 / 3.0)
        apl = hpl + rng.normal(0.0, 0.05, N_DAYS)
        rtpl = hpl + rng.normal(0.0, noise, N_DAYS)
        desks.append(DeskRecord(name, hpl, apl, rtpl, np.full(N_DAYS, Z99 * model_sigma), np.full(N_DAYS, Z975 * model_sigma)))
    return desks


def brute_exceptions(pnl: np.ndarray, var: np.ndarray) -> int:
    return sum(1 for p, v in zip(pnl.tolist(), var.tolist(), strict=True) if -p > v)


def rank_difference_spearman(x: np.ndarray, y: np.ndarray) -> float:
    """1 - 6 sum d^2 / (n (n^2 - 1)), valid without ties."""
    xs, ys = x.tolist(), y.tolist()
    assert len(set(xs)) == len(xs) and len(set(ys)) == len(ys)
    rx = {v: i + 1 for i, v in enumerate(sorted(xs))}
    ry = {v: i + 1 for i, v in enumerate(sorted(ys))}
    n = len(xs)
    d2 = sum((rx[a] - ry[b]) ** 2 for a, b in zip(xs, ys, strict=True))
    return 1.0 - 6.0 * d2 / (n * (n * n - 1))


def brute_ks(a: np.ndarray, b: np.ndarray) -> float:
    la, lb = a.tolist(), b.tolist()
    return max(abs(sum(v <= x for v in la) / len(la) - sum(v <= x for v in lb) / len(lb)) for x in la + lb)


def zone_by_hand(rho: float, ks: float) -> Zone:
    if rho > 0.80 and ks < 0.09:
        return Zone.GREEN
    if rho < 0.70 or ks > 0.12:
        return Zone.RED
    return Zone.AMBER


EXPECTED = {
    # name: (99% exceptions, 97.5% exceptions, Spearman, KS, final zone)
    "RATES": (1, 3, "0.981", "0.044", Zone.GREEN),
    "CREDIT": (3, 5, "0.758", "0.084", Zone.AMBER),
    "EMFX": (3, 6, "0.632", "0.164", Zone.RED),
    "EXOTICS": (23, 30, "0.967", "0.044", Zone.RED),
}


def classify() -> dict[str, Zone]:
    print("[1] Desk-level backtesting and PLA on four hypothetical desks")
    zones = {}
    for desk in build_desks():
        status = desk_status(desk)
        e99 = max(brute_exceptions(desk.apl, desk.var_99), brute_exceptions(desk.hpl, desk.var_99))
        e975 = max(brute_exceptions(desk.apl, desk.var_975), brute_exceptions(desk.hpl, desk.var_975))
        rho = rank_difference_spearman(desk.hpl, desk.rtpl)
        ks = brute_ks(desk.hpl, desk.rtpl)
        assert (status.backtest.exceptions_99, status.backtest.exceptions_975) == (e99, e975)
        assert close(status.pla.spearman, rho, 1e-12) and close(status.pla.ks, ks, 1e-12)
        passes = e99 <= 12 and e975 <= 30
        hand_zone = zone_by_hand(rho, ks) if passes else Zone.RED
        assert status.pla.zone is zone_by_hand(rho, ks) and status.zone is hand_zone
        x99, x975, srho, sks, zone = EXPECTED[desk.name]
        assert (e99, e975, f"{rho:.3f}", f"{ks:.3f}", hand_zone) == (x99, x975, srho, sks, zone)
        zones[desk.name] = hand_zone
        print(
            f"  {desk.name:<8} exceptions 99% {e99:>2}, 97.5% {e975:>2}; Spearman {rho:.3f}, KS {ks:.3f}; "
            f"PLA {status.pla.zone.value}, backtest {'pass' if passes else 'FAIL'} -> {hand_zone.value}"
        )
    return zones


# ---------------------------------------------------------------------------
# 2. Capital: amber surcharge and ACR_total
# ---------------------------------------------------------------------------

SA_I = {"RATES": 40.0, "CREDIT": 30.0, "EMFX": 25.0, "EXOTICS": 35.0}  # standalone SA of each desk, millions
SA_GA, SA_ALL, C_U = 60.0, 110.0, 52.0  # SA of green+amber desks together, of all desks, of the SA desks together
C_A, DRC = 28.0, 6.0  # modelled capital and IMA DRC of the green and amber desks


def capital(zones: dict[str, Zone]) -> dict[str, float]:
    print("[2] Aggregate capital (MAR33.43 to MAR33.46), hypothetical inputs in millions")
    surcharge = amber_surcharge(SA_I, zones, SA_GA, C_A + DRC)
    acr = aggregate_capital(c_a=C_A, drc=DRC, surcharge=surcharge.amount, c_u=C_U, sa_all_desks=SA_ALL, sa_ga=SA_GA)
    # Exact fractions, written from MAR33.45 and MAR33.43.
    amber = sum(Fraction(SA_I[d]) for d, z in zones.items() if z is Zone.AMBER)
    in_model = sum(Fraction(SA_I[d]) for d, z in zones.items() if z is not Zone.RED)
    k = Fraction(1, 2) * amber / in_model
    ima_ga = Fraction(C_A) + Fraction(DRC)
    s = k * max(Fraction(0), Fraction(SA_GA) - ima_ga)
    total = min(ima_ga + s + Fraction(C_U), Fraction(SA_ALL)) + max(Fraction(0), ima_ga - Fraction(SA_GA))
    assert k == Fraction(3, 14) and s == Fraction(39, 7) and total == Fraction(641, 7)
    assert close(surcharge.k, float(k)) and close(surcharge.amount, float(s)) and close(acr.acr_total, float(total))
    assert close(acr.rwa, 12.5 * float(total))
    share = ima_share(float(ima_ga + s), acr.acr_total)
    assert close(share, float((ima_ga + s) / total)) and meets_min_ima_share(float(ima_ga + s), acr.acr_total)
    assert f"{float(k):.4f}" == "0.2143" and f"{float(s):.4f}" == "5.5714" and f"{float(total):.4f}" == "91.5714"
    assert f"{acr.rwa:.2f}" == "1144.64" and f"{share:.1%}" == "43.2%"
    assert f"{float(ima_ga + s):.4f}" == "39.5714"
    print(f"  k = 0.5 x 30 / (40 + 30) = {float(k):.4f}; surcharge = k x (60 - 34) = {float(s):.4f}")
    print(f"  ACR_total = min(34 + {float(s):.4f} + 52, 110) + max(0, 34 - 60) = {float(total):.4f}; RWA {acr.rwa:.2f}")
    print(f"  IMA share = {float(ima_ga + s):.4f} / {float(total):.4f} = {share:.1%} >= 10% (MAR32.2)")
    return {"k": float(k), "surcharge": float(s), "acr": float(total)}


# ---------------------------------------------------------------------------
# 3. Quarterly desk paths (MAR32.43, MAR32.44)
# ---------------------------------------------------------------------------

G, A, R = Zone.GREEN, Zone.AMBER, Zone.RED
# Transition table typed from the text: (state, PLA zone, backtest pass) -> next state.
TABLE = {}
for st in DE.DeskState:
    for z in (G, A, R):
        TABLE[(st, z, False)] = DE.DeskState.SA
    TABLE[(st, R, True)] = DE.DeskState.SA
TABLE[(DE.DeskState.SA, G, True)] = DE.DeskState.IMA_GREEN
TABLE[(DE.DeskState.SA, A, True)] = DE.DeskState.SA
for st in (DE.DeskState.IMA_GREEN, DE.DeskState.IMA_AMBER):
    TABLE[(st, G, True)] = DE.DeskState.IMA_GREEN
    TABLE[(st, A, True)] = DE.DeskState.IMA_AMBER


def paths() -> None:
    print("[3] Quarterly desk paths")
    q = DE.QuarterOutcome
    scenarios = {
        "EMFX": [q(R, True), q(A, True), q(G, True)],
        "EXOTICS": [q(G, False), q(G, True), q(A, True)],
        "CREDIT": [q(A, True), q(A, True), q(G, True)],
    }
    expected = {
        "EMFX": ["SA (ineligible)", "SA (ineligible)", "IMA green"],
        "EXOTICS": ["SA (ineligible)", "IMA green", "IMA amber"],
        "CREDIT": ["IMA amber", "IMA amber", "IMA green"],
    }
    for name, outcomes in scenarios.items():
        engine = DE.state_path(DE.DeskState.IMA_GREEN, outcomes)
        state, by_table = DE.DeskState.IMA_GREEN, []
        for o in outcomes:
            state = TABLE[(state, o.pla_zone, o.backtest_pass)]
            by_table.append(state)
        assert engine == by_table and [s.value for s in engine] == expected[name]
        labels = [o.pla_zone.value + ("/pass" if o.backtest_pass else "/fail") for o in outcomes]
        print(f"  {name:<8} {labels} -> {[s.value for s in engine]}")


# ---------------------------------------------------------------------------
# 4. How strict is desk-level backtesting?
# ---------------------------------------------------------------------------


def exception_probs(k: float) -> tuple[float, float]:
    """Daily probabilities of a 99% and a 97.5% exception when the true volatility is k times the model's (normal P&L)."""
    return 1.0 - NORMAL.cdf(Z99 / k), 1.0 - NORMAL.cdf(Z975 / k)


def failure_probability(k: float) -> float:
    p99, p975 = exception_probs(k)
    return DE.desk_backtest_failure_probability(N_DAYS, 1.0 - p99, 1.0 - p975)


def failure_probability_conditional(k: float) -> float:
    """Independent route to the same probability: condition on the 99% count instead of summing the multinomial.

    Given A = a exceptions at 99%, each of the other n - a days is a 97.5%-only exception with probability
    q = (p975 - p99) / (1 - p99), so P(pass) = sum_{a <= 12} P(Bin(n, p99) = a) P(Bin(n - a, q) <= 30 - a).
    The exception rates use the complementary error function rather than NormalDist.cdf.
    """
    p99 = 0.5 * math.erfc(Z99 / (k * math.sqrt(2.0)))
    p975 = 0.5 * math.erfc(Z975 / (k * math.sqrt(2.0)))
    q = (p975 - p99) / (1.0 - p99)

    def binom_pmf(i: int, n: int, p: float) -> float:
        return math.comb(n, i) * p**i * (1.0 - p) ** (n - i)

    pass_prob = 0.0
    for a in range(DE.DESK_LIMIT_99 + 1):
        tail_ok = sum(binom_pmf(b, N_DAYS - a, q) for b in range(DE.DESK_LIMIT_975 - a + 1))
        pass_prob += binom_pmf(a, N_DAYS, p99) * tail_ok
    return 1.0 - pass_prob


def strictness() -> dict[str, float]:
    print("[4] Probability that a desk fails MAR32.19 over 250 days")
    p0 = failure_probability(1.0)
    b99 = DE.binomial_tail(12, N_DAYS, 0.01)
    b975 = DE.binomial_tail(30, N_DAYS, 0.025)
    assert b99 <= p0 <= b99 + b975 + 1e-15
    assert f"{p0:.3e}" == "1.936e-06" and f"{b975:.1e}" == "3.9e-13"
    assert f"{failure_probability_conditional(1.0):.3e}" == "1.936e-06"
    print(f"  correct model: {p0:.3e} (binomial 99% tail {b99:.3e}; the 97.5% tail adds at most {b975:.1e})")
    p125, p15 = failure_probability(1.25), failure_probability(1.5)
    assert close(p125, failure_probability_conditional(1.25), rel=1e-9) and close(p15, failure_probability_conditional(1.5), rel=1e-9)
    assert f"{p125:.2%}" == "5.36%" and f"{p15:.1%}" == "75.0%"
    assert f"{1.0 - p125:.1%}" == "94.6%"
    # Seeded simulation of the k = 1.5 case.
    rng = np.random.default_rng(SEED)
    sims = 20_000
    p99, p975 = exception_probs(1.5)
    u = rng.random((sims, N_DAYS))
    a = (u < p99).sum(axis=1)
    b = (u < p975).sum(axis=1)
    fail = ((a > 12) | (b > 30)).mean()
    se = math.sqrt(p15 * (1.0 - p15) / sims)
    assert abs(fail - p15) < 4.0 * se
    assert f"{fail:.3f}" == "0.745" and f"{se:.4f}" == "0.0031"
    assert round(1.0 - 1.0 / 1.25, 2) == 0.20
    print(f"  true volatility 25% above the model's: {p125:.2%}; 50% above: {p15:.1%} (simulation {fail:.3f}, SE {se:.4f})")
    lo, hi = 1.0, 3.0
    for _ in range(80):
        mid = 0.5 * (lo + hi)
        lo, hi = (mid, hi) if failure_probability(mid) < 0.5 else (lo, mid)
    assert f"{lo:.4f}" == "1.4193" and round(1.0 - 1.0 / lo, 2) == 0.30
    # Independent route: the conditional sum brackets 50% between the neighbours of the quoted 1.4193.
    assert failure_probability_conditional(1.41925) < 0.5 < failure_probability_conditional(1.41935)
    p99_half, _ = exception_probs(lo)
    assert f"{p99_half:.4f}" == "0.0506" and f"{0.5 * math.erfc(Z99 / (lo * math.sqrt(2.0))):.4f}" == "0.0506"
    print(f"  50% failure needs true volatility {lo:.4f} times the model's (daily 99% exception rate {p99_half:.4f})")
    return {"p0": p0, "k50": lo}


def main() -> None:
    zones = classify()
    capital(zones)
    paths()
    strictness()
    print("All note 03 numbers verified.")


if __name__ == "__main__":
    main()
