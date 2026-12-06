"""Labeling for financial ML: CUSUM events, fixed-horizon versus triple-barrier labels, uniqueness and meta-labeling.

Backs 10-Machine-Learning-for-Finance/06-Labeling-Triple-Barrier-and-Meta-Labeling.md.

1. Symmetric CUSUM event filter on a short return series, by hand.
2. Triple-barrier label probabilities on a +-1 lattice walk by exact dynamic programming, checked against
   gambler's-ruin closed forms (no vertical barrier) and against Monte Carlo.
3. Fixed-horizon labels with a fixed threshold versus volatility-scaled thresholds in two volatility regimes,
   simulated and in closed form; triple-barrier labels with volatility-scaled barriers.
4. Concurrency and average uniqueness of triple-barrier labels.
5. Meta-labeling: a primary side model, a secondary logistic model fitted by Newton's method, the precision/recall
   trade-off across thresholds, F1, and bet sizing from the predicted probability (Lopez de Prado 2018, ch 10).

Independent routes: the CUSUM filter against a direct scan of cumulative sums since each reset, and its event rates
against a second seed; lattice probabilities against gambler's ruin, enumeration of all paths and Monte Carlo (within
four standard errors); simulated label fractions against the Gaussian closed form within four batch-means standard
errors; vectorised triple-barrier labels against a brute-force path scan; uniqueness against a brute-force count; the
meta-labeling study (take rate, precision, recall, per-event Sharpe, sizing) against population values of the fitted
rule computed by grid quadrature over the features, within four standard errors; bet sizes against Simpson quadrature
of the normal density.

Run: python 10-Machine-Learning-for-Finance/code/ml_06_triple_barrier.py
"""

from __future__ import annotations

import math
import os

for _var in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "VECLIB_MAXIMUM_THREADS"):
    os.environ.setdefault(_var, "1")

import numpy as np  # noqa: E402


def check(label: str, value: float, expected: float, tol: float, fmt: str = ".4f") -> float:
    """Print a result and assert it matches the literal the note quotes, to tolerance and to printed rounding."""
    printed = f"{value:{fmt}}"
    print(f"{label} = {printed}")
    quoted = f"{expected:{fmt}}"
    assert abs(value - expected) <= tol + 1e-12, f"{label}: got {value}, expected {expected} +/- {tol}"
    assert printed == quoted, f"{label}: prints {printed}, note quotes {quoted}"
    return value


def check_below(label: str, value: float, bound: float) -> None:
    print(f"{label} = {value:.2e}")
    print(f"{label} bound = {bound:g}")
    assert value < bound, f"{label}: {value} is not below {bound}"


def within_4se(label: str, estimate: float, expected: float, se: float) -> None:
    """Assert a seeded estimate lies within four standard errors of an independently computed value."""
    print(f"{label}: estimate {estimate:.4f}, independent value {expected:.4f}, standard error {se:.4f}")
    assert abs(estimate - expected) <= 4 * se, f"{label}: {estimate} vs {expected} +/- 4 x {se}"


def batch_se(values: np.ndarray, batches: int = 50) -> float:
    means = np.array([b.mean() for b in np.array_split(values.astype(float), batches)])
    return float(means.std(ddof=1) / math.sqrt(batches))


def sharpe_se(x: np.ndarray) -> float:
    """Delta-method standard error of mean / sd for iid observations, using sample skewness and kurtosis."""
    m, sd = x.mean(), x.std()
    sr = m / sd
    z = (x - m) / sd
    skew, kurt = float((z**3).mean()), float((z**4).mean())
    return float(math.sqrt(max(1 - sr * skew + sr * sr * (kurt - 1) / 4, 0.0) / x.size))


def cusum_direct(returns: np.ndarray, threshold: float) -> list[int]:
    """Direct scan: S+_t = C_t - min of C since the last S+ reset (floored at 0), S-_t likewise with the max."""
    c = np.concatenate([[0.0], np.cumsum(returns)])
    lo_pos, hi_neg = 0.0, 0.0  # running min (for S+) and max (for S-) of the cumulative sum since each side's reset
    events = []
    for t in range(1, c.size):
        lo_pos, hi_neg = min(lo_pos, c[t]), max(hi_neg, c[t])
        s_pos, s_neg = c[t] - lo_pos, c[t] - hi_neg
        if s_pos > threshold:
            lo_pos = c[t]
            events.append(t - 1)
        elif s_neg < -threshold:
            hi_neg = c[t]
            events.append(t - 1)
    return events


def norm_cdf(x: float) -> float:
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


# ---------------------------------------------------------------------------
# 1. CUSUM filter
# ---------------------------------------------------------------------------


def cusum_events(returns: np.ndarray, threshold: float) -> list[int]:
    """Symmetric CUSUM filter (Lopez de Prado 2018, ch 2): an event when either running sum crosses the threshold."""
    s_pos = s_neg = 0.0
    events = []
    for t, r in enumerate(returns):
        s_pos, s_neg = max(0.0, s_pos + r), min(0.0, s_neg + r)
        if s_pos > threshold:
            s_pos = 0.0
            events.append(t)
        elif s_neg < -threshold:
            s_neg = 0.0
            events.append(t)
    return events


def section_cusum() -> None:
    # Backs: Core concepts (events) and Worked example 1; card ml-label-cusum.
    print("\n== 1. CUSUM filter by hand ==")
    r = np.array([0.5, 0.4, 0.3, -0.2, -0.9, -0.4, 0.1])  # percent
    ev = cusum_events(r, 1.0)
    s_pos_path = np.cumsum(r[:3])  # S+ before the first event: 0.5, 0.9, 1.2
    check("CUSUM S+ on day 3 (crosses 1.0)", float(s_pos_path[-1]), 1.2, 1e-12, ".1f")
    s_neg = 0.0
    s_neg_path = []
    for x in r:
        s_neg = min(0.0, s_neg + x)
        s_neg_path.append(s_neg)
        if s_neg < -1.0:
            s_neg = 0.0
    check("CUSUM S- on day 5 (crosses -1.0)", s_neg_path[4], -1.1, 1e-12, ".1f")
    check("CUSUM S- on day 6", s_neg_path[5], -0.4, 1e-12, ".1f")
    check("CUSUM S- on day 7", s_neg_path[6], -0.3, 1e-12, ".1f")
    check("CUSUM events, count", len(ev), 2, 0, ".0f")
    check("CUSUM first event (day, 1-based)", ev[0] + 1, 3, 0, ".0f")
    check("CUSUM second event (day, 1-based)", ev[1] + 1, 5, 0, ".0f")
    assert cusum_direct(r, 1.0) == ev, "direct scan must find the same events"
    rng = np.random.default_rng(1)
    rets = rng.standard_normal(100_000)
    rets2 = np.random.default_rng(101).standard_normal(400_000)
    for h, exp in [(1.0, 41.93), (2.0, 19.75), (4.0, 7.45)]:
        ev_h = cusum_events(rets, h)
        assert cusum_direct(rets, h) == ev_h, "direct scan and recursion disagree"
        rate = 100 * len(ev_h) / rets.size
        check(f"CUSUM events per 100 bars, threshold {h} sd, iid normal returns", rate, exp, 5e-3, ".2f")
        short_hits = np.zeros(rets.size)
        long_hits = np.zeros(rets2.size)
        short_hits[ev_h] = 100.0
        long_events = cusum_events(rets2, h)
        assert cusum_direct(rets2, h) == long_events, "direct scan and recursion disagree on the longer stream"
        long_hits[long_events] = 100.0
        # Batch means estimate sampling variance with serial dependence in both indicator streams.
        se = math.hypot(batch_se(short_hits), batch_se(long_hits))
        long_rate = float(long_hits.mean())
        within_4se(f"CUSUM rate, threshold {h}, vs an independent 400,000-bar run", rate, long_rate, se)
        gap_in_se = abs(rate - long_rate) / se
        print(f"CUSUM threshold {h}: combined SE {se:.3f}, difference {gap_in_se:.2f} SE")
        expected_se, expected_gap = {1.0: ("0.126", "0.75"), 2.0: ("0.090", "2.14"), 4.0: ("0.055", "0.10")}[h]
        assert f"{se:.3f}" == expected_se and f"{gap_in_se:.2f}" == expected_gap


# ---------------------------------------------------------------------------
# 2. Triple barrier on a lattice walk: exact DP
# ---------------------------------------------------------------------------


def lattice_triple_barrier(p_up: float, upper: int, lower: int, horizon: int) -> tuple[float, float, float, float]:
    """+-1 walk from 0 with P(up) = p_up. Barriers at +upper and -lower, vertical barrier after `horizon` steps.

    Returns P(upper first), P(lower first), P(vertical), E[min(T, horizon)].
    """
    width = upper + lower - 1  # interior states -lower+1 .. upper-1
    dist = np.zeros(width)
    dist[lower - 1] = 1.0  # position 0
    p_hi = p_lo = exp_t = 0.0
    for step in range(1, horizon + 1):
        new = np.zeros(width)
        new[1:] += p_up * dist[:-1]
        new[:-1] += (1 - p_up) * dist[1:]
        hit_hi = p_up * dist[-1]
        hit_lo = (1 - p_up) * dist[0]
        p_hi += hit_hi
        p_lo += hit_lo
        exp_t += step * (hit_hi + hit_lo)
        dist = new
    p_v = float(dist.sum())
    return p_hi, p_lo, p_v, exp_t + horizon * p_v


def gamblers_ruin_up(p_up: float, upper: int, lower: int) -> float:
    if p_up == 0.5:
        return lower / (upper + lower)
    r = (1 - p_up) / p_up
    return (1 - r**lower) / (1 - r ** (upper + lower))


def section_lattice() -> None:
    # Backs: Worked examples 2 and 5; cards ml-label-gamblers-ruin, ml-label-drifted-ruin, ml-label-hit-rate-trap, ml-label-vertical-share.
    print("\n== 2. Triple barrier on a lattice walk ==")
    for p_up, tag, exp_closed in [(0.5, "0.50", 0.5), (0.55, "0.55", 0.6461)]:
        hi, lo, v, et = lattice_triple_barrier(p_up, 3, 3, 4000)
        check(f"gambler's ruin P(upper first), p {tag}, barriers +-3", gamblers_ruin_up(p_up, 3, 3), exp_closed, 5e-5)
        check_below(f"DP with horizon 4000 vs gambler's ruin, p {tag}", abs(hi - gamblers_ruin_up(p_up, 3, 3)), 1e-12)
    _, _, _, et = lattice_triple_barrier(0.5, 3, 3, 4000)
    check("expected hitting time, symmetric walk, barriers +-3 (theory a*b = 9)", et, 9.00, 1e-9, ".2f")
    check("gambler's ruin P(upper first), p 0.5, barriers +2 and -4", gamblers_ruin_up(0.5, 2, 4), 0.6667, 5e-5)
    hi24, lo24, _, _ = lattice_triple_barrier(0.5, 2, 4, 4000)
    check("P(lower first), barriers +2 and -4, from DP", lo24, 0.3333, 5e-5)
    check("expected payoff +2 / -4 barriers, no edge (from DP)", 2 * hi24 - 4 * lo24, 0.0, 1e-9, ".4f")
    for p_up, tag, exp in [(0.5, "0.50", (0.3418, 0.3418, 0.3164, 6.785)), (0.55, "0.55", (0.4497, 0.2463, 0.3039, 6.710))]:
        hi, lo, v, et = lattice_triple_barrier(p_up, 3, 3, 10)
        check(f"triple barrier +-3, horizon 10, p {tag}: P(upper)", hi, exp[0], 5e-5)
        check(f"triple barrier +-3, horizon 10, p {tag}: P(lower)", lo, exp[1], 5e-5)
        check(f"triple barrier +-3, horizon 10, p {tag}: P(vertical)", v, exp[2], 5e-5)
        check(f"triple barrier +-3, horizon 10, p {tag}: E[holding period]", et, exp[3], 5e-4, ".3f")
    # Independent check of the horizon-10 table: enumerate all 2^10 step sequences and walk each path.
    for p_up, tag in [(0.5, "0.50"), (0.55, "0.55")]:
        hi, lo, v, et = lattice_triple_barrier(p_up, 3, 3, 10)
        e_hi = e_lo = e_v = e_t = 0.0
        for code in range(2**10):
            steps_seq = [1 if (code >> k) & 1 else -1 for k in range(10)]
            n_up = sum(1 for s in steps_seq if s == 1)
            prob = p_up**n_up * (1 - p_up) ** (10 - n_up)
            pos, end, where = 0, 10, "v"
            for k, s in enumerate(steps_seq, 1):
                pos += s
                if abs(pos) >= 3:
                    end, where = k, "hi" if pos > 0 else "lo"
                    break
            e_hi += prob * (where == "hi")
            e_lo += prob * (where == "lo")
            e_v += prob * (where == "v")
            e_t += prob * end
        err = max(abs(hi - e_hi), abs(lo - e_lo), abs(v - e_v), abs(et - e_t))
        check_below(f"DP vs enumeration of 1,024 paths, p {tag}, max abs difference", err, 1e-12)
    # Monte Carlo check of the drifted case.
    rng = np.random.default_rng(2)
    steps = np.where(rng.random((200_000, 10)) < 0.55, 1, -1)
    paths = np.cumsum(steps, axis=1)
    first_hi = np.where((paths >= 3).any(axis=1), (paths >= 3).argmax(axis=1), 99)
    first_lo = np.where((paths <= -3).any(axis=1), (paths <= -3).argmax(axis=1), 99)
    mc = float((first_hi < first_lo).mean())
    check("Monte Carlo P(upper), p 0.55, 200k paths", mc, 0.449, 5e-4, ".3f")
    exact_hi = lattice_triple_barrier(0.55, 3, 3, 10)[0]
    within_4se("Monte Carlo P(upper) vs exact DP", mc, exact_hi, math.sqrt(exact_hi * (1 - exact_hi) / 200_000))
    # Brownian motion with drift: the scale-function formula against a fine +-dx lattice with matching drift.
    mu, sig, a_b, b_b = 0.3, 1.0, 1.0, 2.0
    bm = (1 - math.exp(2 * mu * b_b / sig**2)) / (math.exp(-2 * mu * a_b / sig**2) - math.exp(2 * mu * b_b / sig**2))
    dx = 0.001
    lat = gamblers_ruin_up(0.5 * (1 + mu * dx / sig**2), round(a_b / dx), round(b_b / dx))
    check_below("Brownian P(+a first) formula vs fine lattice (mu 0.3, a 1, b 2), |difference|", abs(bm - lat), 1e-5)


# ---------------------------------------------------------------------------
# 3. Fixed-horizon versus volatility-scaled labels
# ---------------------------------------------------------------------------


def section_fixed_vs_scaled() -> None:
    # Backs: TL;DR, Core concepts and Worked example 3; cards ml-label-fixed-horizon-flaws, ml-label-dynamic-threshold, ml-label-uniqueness.
    print("\n== 3. Fixed-horizon labels across volatility regimes ==")
    h, tau = 5, 0.01
    for vol, tag, exp in [(0.005, "low vol 0.5%", 0.371), (0.02, "high vol 2%", 0.823)]:
        sd_h = vol * math.sqrt(h)
        check(f"closed form P(|5-day return| > 1%), {tag}", 2 * (1 - norm_cdf(tau / sd_h)), exp, 5e-4, ".3f")
    check("closed form P(|5-day return| > 1 sd)", 2 * (1 - norm_cdf(1.0)), 0.317, 5e-4, ".3f")

    rng = np.random.default_rng(3)
    n = 200_000
    regime = (np.arange(n) // 2_000) % 2  # alternate 2,000-day blocks of low and high volatility
    vol = np.where(regime == 0, 0.005, 0.02)
    r = vol * rng.standard_normal(n)
    fwd = np.convolve(r, np.ones(h), "valid")[1:]  # r_{t+1} + ... + r_{t+h}
    t_idx = np.arange(fwd.size)
    # EWMA volatility known at t (uses returns up to and including t), span 100 as a typical choice.
    alpha = 2 / (100 + 1)
    ew = np.empty(n)
    var = vol[0] ** 2
    for t in range(n):
        var = (1 - alpha) * var + alpha * r[t] ** 2
        ew[t] = math.sqrt(var)
    for reg, tag, exp_fixed, exp_scaled, exp_ctrl in [(0, "low vol", 0.372, 0.297, 0.318), (1, "high vol", 0.819, 0.325, 0.314)]:
        mask = regime[t_idx] == reg
        check(
            f"simulated fraction labelled +-1, fixed 1% threshold, {tag}", float((np.abs(fwd[mask]) > tau).mean()), exp_fixed, 5e-4, ".3f"
        )
        scaled = np.abs(fwd[mask]) > ew[t_idx][mask] * math.sqrt(h)
        check(f"simulated fraction labelled +-1, 1 sd EWMA-scaled threshold, {tag}", float(scaled.mean()), exp_scaled, 5e-4, ".3f")
        # Control: the same rule with the true (known) volatility instead of the lagging EWMA estimate.
        oracle = np.abs(fwd[mask]) > vol[t_idx][mask] * math.sqrt(h)
        check(f"simulated fraction labelled +-1, 1 sd true-vol threshold (control), {tag}", float(oracle.mean()), exp_ctrl, 5e-4, ".3f")
        fixed = np.abs(fwd[mask]) > tau
        within_4se(
            f"fixed 1% threshold, {tag}, vs closed form",
            float(fixed.mean()),
            2 * (1 - norm_cdf(tau / ([0.005, 0.02][reg] * math.sqrt(h)))),
            batch_se(fixed),
        )
        within_4se(f"true-vol threshold, {tag}, vs 2(1 - Phi(1))", float(oracle.mean()), 2 * (1 - norm_cdf(1.0)), batch_se(oracle))
    # Second control: keep the EWMA estimate but drop the first 300 days of each block, where the estimate still lags
    # the regime switch. If the lag is the cause, both regimes return to the theoretical 0.317.
    settled = (t_idx % 2_000) >= 300
    for reg, tag, exp_settled in [(0, "low vol", 0.318), (1, "high vol", 0.317)]:
        mask = (regime[t_idx] == reg) & settled
        scaled = np.abs(fwd[mask]) > ew[t_idx][mask] * math.sqrt(h)
        check(
            f"simulated fraction labelled +-1, EWMA-scaled, excluding 300 days after each switch, {tag}",
            float(scaled.mean()),
            exp_settled,
            5e-4,
            ".3f",
        )
        within_4se(f"EWMA-scaled, settled days, {tag}, vs 2(1 - Phi(1))", float(scaled.mean()), 2 * (1 - norm_cdf(1.0)), batch_se(scaled))

    # Triple barrier with EWMA-scaled horizontal barriers at +-1 sd*sqrt(h) and a 5-day vertical barrier.
    m = n - h - 1
    path = np.cumsum(np.lib.stride_tricks.sliding_window_view(r[1:], h)[:m], axis=1)
    width = (ew[:m] * math.sqrt(h))[:, None]
    up = path >= width
    dn = path <= -width
    first_up = np.where(up.any(axis=1), up.argmax(axis=1), h)
    first_dn = np.where(dn.any(axis=1), dn.argmax(axis=1), h)
    label = np.where(first_up < first_dn, 1, np.where(first_dn < first_up, -1, 0))
    # A final-day horizontal touch and expiry share a holding period but have different labels.
    hold = np.where(label != 0, np.minimum(first_up, first_dn) + 1, h)
    seen = set()
    for i in range(m):
        cum, lab = 0.0, 0
        for step in range(h):
            cum += r[i + 1 + step]
            if cum >= width[i, 0]:
                lab = 1
                break
            if cum <= -width[i, 0]:
                lab = -1
                break
        expected = (lab, step + 1)
        assert (label[i], hold[i]) == expected, f"first-touch side or day differs at event {i}"
        seen.add(expected)
    assert {(1, h), (-1, h), (0, h)} <= seen
    print("triple-barrier labels and holding periods: brute-force scan agrees on every event")
    # Path dependence: a terminal sign label reverses these touches, while a thresholded terminal label may be zero.
    touched = label != 0
    check(
        "triple-barrier touches whose 5-day return has the opposite sign (%)",
        100 * float((np.sign(path[touched, -1]) != label[touched]).mean()),
        3.2,
        0.05,
        ".1f",
    )
    check("triple barrier share of events ending at the vertical barrier", float((~touched).mean()), 0.570, 5e-4, ".3f")
    for reg, tag, exp in [(0, "low vol", 0.411), (1, "high vol", 0.448)]:
        mask = regime[:m] == reg
        check(f"triple barrier fraction touching a horizontal barrier, {tag}", float((label[mask] != 0).mean()), exp, 5e-4, ".3f")
    check("triple barrier mean holding period (days), all events", float(hold.mean()), 4.27, 5e-3, ".2f")
    uniqueness_report(hold)


# ---------------------------------------------------------------------------
# 4. Uniqueness
# ---------------------------------------------------------------------------


def average_uniqueness(hold: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Label i (one per bar) spans bars i+1 .. i+hold_i; returns per-label uniqueness and per-bar concurrency."""
    n = hold.size
    start = np.arange(n) + 1
    end = start + hold - 1
    conc = np.zeros(n + int(hold.max()) + 2)
    np.add.at(conc, start, 1)
    np.add.at(conc, end + 1, -1)
    conc = np.cumsum(conc)
    inv = np.concatenate([[0.0], np.cumsum(np.where(conc > 0, 1.0 / np.maximum(conc, 1), 0.0))])
    return (inv[end + 1] - inv[start]) / hold, conc


def uniqueness_report(hold: np.ndarray) -> None:
    # Backs: Worked example 3 (uniqueness) and Core concepts (sample weights); card ml-label-uniqueness.
    print("\n== 4. Concurrency and uniqueness of triple-barrier labels ==")
    n = hold.size
    uniq, conc = average_uniqueness(hold)
    # Independent brute force on the first 5,000 labels: count overlapping labels bar by bar.
    k = 5_000
    brute_conc = np.zeros(k + 20)
    for i in range(n):
        if i + 1 > k + 10:
            break
        brute_conc[i + 1 : i + 1 + hold[i]] += 1
    brute = np.array([np.mean(1.0 / brute_conc[i + 1 : i + 1 + hold[i]]) for i in range(k)])
    check_below(
        "prefix-sum vs brute-force uniqueness, first 5,000 labels, max abs difference", float(np.abs(brute - uniq[:k]).max()), 1e-12
    )
    check("average uniqueness, daily triple-barrier events (5-day vertical barrier)", float(uniq.mean()), 0.238, 5e-4, ".3f")
    check("average concurrency", float(conc[1 : n + 1].mean()), 4.27, 5e-3, ".2f")
    # Fixed 5-day labels through the same routine: concurrency is 5 away from the sample edges, so uniqueness is 1/5.
    fixed_uniq, _ = average_uniqueness(np.full(n, 5))
    check("average uniqueness of fixed 5-day labels, one per bar", float(fixed_uniq.mean()), 0.200, 5e-4, ".3f")


# ---------------------------------------------------------------------------
# 5. Meta-labeling
# ---------------------------------------------------------------------------


def logistic_newton(x: np.ndarray, y: np.ndarray, iters: int = 25) -> np.ndarray:
    beta = np.zeros(x.shape[1])
    for _ in range(iters):
        p = 1 / (1 + np.exp(-x @ beta))
        grad = x.T @ (y - p)
        hess = (x * (p * (1 - p))[:, None]).T @ x
        beta += np.linalg.solve(hess, grad)
    return beta


def bet_size(p: np.ndarray | float) -> np.ndarray:
    """Lopez de Prado (2018) ch 10, two classes: z = (p - 1/2)/sqrt(p(1-p)), size = 2 Phi(z) - 1."""
    p = np.asarray(p, dtype=float)
    z = (p - 0.5) / np.sqrt(p * (1 - p))
    return np.vectorize(lambda v: 2 * norm_cdf(v) - 1)(z)


def bet_size_simpson(p: float) -> float:
    """Same size by Simpson's rule on the standard normal density: 2 Phi(z) - 1 = 2 * integral_0^z phi."""
    z = (p - 0.5) / math.sqrt(p * (1 - p))
    k = 2000
    xs = np.linspace(0.0, z, k + 1)
    f = np.exp(-0.5 * xs**2) / math.sqrt(2 * math.pi)
    return float(2 * (z / k) / 3 * (f[0] + f[-1] + 4 * f[1:-1:2].sum() + 2 * f[2:-1:2].sum()))


def section_meta() -> None:
    # Backs: Worked example 4 and bet sizing; cards ml-label-precision-recall, ml-label-f1-objective,
    # ml-label-f1-calc, ml-label-bet-size, ml-label-size-vs-filter.
    print("\n== 5. Meta-labeling ==")
    check("F1 for precision 0.6, recall 0.5", 2 * 0.6 * 0.5 / (0.6 + 0.5), 0.5455, 5e-5)
    check("bet size z statistic at p 0.6", (0.6 - 0.5) / math.sqrt(0.6 * 0.4), 0.2041, 5e-5)
    for p, exp in [(0.55, 0.0801), (0.6, 0.1617), (0.7, 0.3375)]:
        check(f"bet size at p {p}", float(bet_size(p)), exp, 5e-5)
        check_below(f"bet size at p {p}: |erf route - Simpson quadrature|", abs(float(bet_size(p)) - bet_size_simpson(p)), 1e-10)

    rng = np.random.default_rng(4)
    n = 40_000
    z = rng.standard_normal(n)  # informative conditioning feature (e.g. a volatility or trend regime)
    w = rng.standard_normal(n)  # irrelevant feature
    p_correct = 1 / (1 + np.exp(-(0.1 + 1.0 * z)))
    correct = rng.random(n) < p_correct  # primary side right means the profit-taking barrier is hit first
    pnl = np.where(correct, 1.0, -1.0)  # symmetric barriers: +1 or -1 per unit bet
    tr, te = slice(0, n // 2), slice(n // 2, n)
    x = np.column_stack([np.ones(n), z, w])
    beta = logistic_newton(x[tr], correct[tr].astype(float))
    check("meta model coefficient on z (true 1.0)", float(beta[1]), 1.021, 5e-4, ".3f")
    check("meta model coefficient on the noise feature (true 0)", float(beta[2]), 0.037, 5e-4, ".3f")
    pt = 1 / (1 + np.exp(-x[tr] @ beta))
    cov_beta = np.linalg.inv((x[tr] * (pt * (1 - pt))[:, None]).T @ x[tr])
    within_4se("meta coefficient on z vs true 1.0", float(beta[1]), 1.0, math.sqrt(cov_beta[1, 1]))
    within_4se("meta coefficient on noise vs true 0", float(beta[2]), 0.0, math.sqrt(cov_beta[2, 2]))
    check("coefficient on z: distance from 1 in standard errors", (beta[1] - 1) / math.sqrt(cov_beta[1, 1]), 1.1, 0.05, ".1f")
    check("noise coefficient: distance from 0 in standard errors", beta[2] / math.sqrt(cov_beta[2, 2]), 2.3, 0.05, ".1f")
    check("standard error of the coefficient on z", math.sqrt(cov_beta[1, 1]), 0.019, 5e-4, ".3f")
    check("standard error of the noise coefficient", math.sqrt(cov_beta[2, 2]), 0.016, 5e-4, ".3f")
    # Population values of the fitted rule by grid quadrature over (z, w) ~ independent N(0, 1): the test sample must
    # agree within four standard errors. pnl is +1 with probability p = sigmoid(0.1 + z), else -1.
    g = np.linspace(-8, 8, 1601)
    gz, gw = np.meshgrid(g, g, indexing="ij")
    dens = np.exp(-0.5 * (gz**2 + gw**2)) / (2 * math.pi) * (g[1] - g[0]) ** 2
    p_true_g = 1 / (1 + np.exp(-(0.1 + gz)))
    prob_g = 1 / (1 + np.exp(-(beta[0] + beta[1] * gz + beta[2] * gw)))
    e_p = float((dens * p_true_g).sum())

    def pop_sharpe(size: np.ndarray) -> float:
        mean = float((dens * size * (2 * p_true_g - 1)).sum())
        return mean / math.sqrt(float((dens * size**2).sum()) - mean**2)

    prob = 1 / (1 + np.exp(-x[te] @ beta))
    y = correct[te]
    pnl_te = pnl[te]
    check("primary model precision (take every bet), test", float(y.mean()), 0.521, 5e-4, ".3f")
    check("primary model mean PnL per bet, test", float(pnl_te.mean()), 0.043, 5e-4, ".3f")
    check("primary model per-event Sharpe (mean/sd), test", float(pnl_te.mean() / pnl_te.std()), 0.043, 5e-4, ".3f")
    expected = {
        0.5: (0.547, 0.679, 0.712, 0.695, 0.358, 0.275),
        0.6: (0.387, 0.735, 0.545, 0.626, 0.470, 0.306),
        0.7: (0.237, 0.787, 0.357, 0.491, 0.573, 0.290),
    }
    for thr, (e_take, e_prec, e_rec, e_f1, e_pnl, e_sr) in expected.items():
        tag = f"{thr}"
        take = prob > thr
        tp = int((take & y).sum())
        precision = tp / int(take.sum())
        recall = tp / int(y.sum())
        f1 = 2 * precision * recall / (precision + recall)
        strat = np.where(take, pnl_te, 0.0)
        check(f"meta threshold {tag}: fraction of bets taken", float(take.mean()), e_take, 5e-4, ".3f")
        check(f"meta threshold {tag}: precision", precision, e_prec, 5e-4, ".3f")
        check(f"meta threshold {tag}: recall", recall, e_rec, 5e-4, ".3f")
        check(f"meta threshold {tag}: F1", f1, e_f1, 5e-4, ".3f")
        check(f"meta threshold {tag}: mean PnL per bet taken", float(pnl_te[take].mean()), e_pnl, 5e-4, ".3f")
        check(f"meta threshold {tag}: per-event Sharpe", float(strat.mean() / strat.std()), e_sr, 5e-4, ".3f")
        take_g = (prob_g > thr).astype(float)
        t_pop = float((dens * take_g).sum())
        prec_pop = float((dens * take_g * p_true_g).sum()) / t_pop
        rec_pop = float((dens * take_g * p_true_g).sum()) / e_p
        nte = y.size
        within_4se(f"threshold {tag}: take rate vs population", float(take.mean()), t_pop, math.sqrt(t_pop * (1 - t_pop) / nte))
        within_4se(f"threshold {tag}: precision vs population", precision, prec_pop, math.sqrt(prec_pop * (1 - prec_pop) / (nte * t_pop)))
        within_4se(f"threshold {tag}: recall vs population", recall, rec_pop, math.sqrt(rec_pop * (1 - rec_pop) / (nte * e_p)))
        within_4se(
            f"threshold {tag}: per-event Sharpe vs population", float(strat.mean() / strat.std()), pop_sharpe(take_g), sharpe_se(strat)
        )
    # Note, Example 4: P&L per bet = 2 * precision - 1 with unit barriers. Precision is counted from labels and P&L is
    # averaged from the payoff array, two separate computations; the unrounded precisions are quoted because the
    # rounded ones (0.521, 0.787) would give 0.042 and 0.574.
    for tag, mask, e_prec in [("primary", np.ones_like(y), 0.52145), ("meta threshold 0.7", prob > 0.7, 0.78653)]:
        prec_u = float(y[mask].mean())
        check(f"{tag}: unrounded precision", prec_u, e_prec, 5e-6, ".5f")
        check_below(f"{tag}: |PnL per bet - (2 precision - 1)|", abs(float(pnl_te[mask].mean()) - (2 * prec_u - 1)), 1e-12)
    sr_primary = float(pnl_te.mean() / pnl_te.std())
    take5 = np.where(prob > 0.5, pnl_te, 0.0)
    check("per-event Sharpe ratio, meta threshold 0.5 over primary", float(take5.mean() / take5.std()) / sr_primary, 6.4, 0.05, ".1f")
    check("primary model F1 (recall 1)", 2 * float(y.mean()) / (float(y.mean()) + 1), 0.685, 5e-4, ".3f")
    size = np.where(prob > 0.5, bet_size(prob), 0.0)
    sized = size * pnl_te
    check("sized by 2 Phi(z) - 1: mean size when betting", float(size[prob > 0.5].mean()), 0.332, 5e-4, ".3f")
    check("sized by 2 Phi(z) - 1: per-event Sharpe", float(sized.mean() / sized.std()), 0.329, 5e-4, ".3f")
    zg = (prob_g - 0.5) / np.sqrt(prob_g * (1 - prob_g))
    size_g = np.where(prob_g > 0.5, np.vectorize(math.erf)(zg / math.sqrt(2)), 0.0)  # 2 Phi(z) - 1 = erf(z / sqrt 2)
    within_4se("sized Sharpe vs population", float(sized.mean() / sized.std()), pop_sharpe(size_g), sharpe_se(sized))
    check("population per-event Sharpe of the fitted sizing rule", pop_sharpe(size_g), 0.332, 5e-4, ".3f")
    # Oracle filter: bet only when the true probability exceeds 0.5 (knows p, but still a 0/1 rule).
    oracle = np.where(p_correct[te] > 0.5, pnl_te, 0.0)
    check("oracle filter (true p > 0.5): per-event Sharpe", float(oracle.mean() / oracle.std()), 0.278, 5e-4, ".3f")
    within_4se(
        "oracle filter Sharpe vs population",
        float(oracle.mean() / oracle.std()),
        pop_sharpe((p_true_g > 0.5).astype(float)),
        sharpe_se(oracle),
    )
    # Exploratory scan on the same test events, not an out-of-sample estimate for a selected threshold.
    grid = np.round(np.arange(0.30, 0.90, 0.005), 3)

    def filt_sharpe(score: np.ndarray, thr: float) -> float:
        s = np.where(score > thr, pnl_te, 0.0)
        return float(s.mean() / s.std())

    meta_scan = [filt_sharpe(prob, t) for t in grid]
    oracle_scan = [filt_sharpe(p_correct[te], t) for t in grid]
    check("best meta threshold on the grid", float(grid[int(np.argmax(meta_scan))]), 0.635, 1e-9, ".3f")
    check("best meta-filter per-event Sharpe on the grid", max(meta_scan), 0.308, 5e-4, ".3f")
    check("best oracle-filter per-event Sharpe on the grid", max(oracle_scan), 0.308, 5e-4, ".3f")
    # Reference: with +-1 payoffs, mean/sd of s*pnl is maximised by s proportional to E[pnl | p] = 2p - 1
    # (Cauchy-Schwarz); restricted to p > 0.5 and using the true p it gives the ceiling for long-only sizing.
    ideal = np.clip(2 * p_correct[te] - 1, 0.0, None) * pnl_te
    check("oracle sizing 2p - 1 (true p, p > 0.5): per-event Sharpe", float(ideal.mean() / ideal.std()), 0.331, 5e-4, ".3f")
    # Closed form of that ceiling: with s = max(2p - 1, 0), E[s pnl] = E[s^2], so Sharpe = sqrt(E[s^2] / (1 - E[s^2])).
    z1 = np.linspace(-10, 10, 200_001)
    s_plus = np.clip(2 / (1 + np.exp(-(0.1 + z1))) - 1, 0.0, None)
    e_s2 = float(np.sum(s_plus**2 * np.exp(-0.5 * z1**2)) * (z1[1] - z1[0]) / math.sqrt(2 * math.pi))
    ceiling = math.sqrt(e_s2 / (1 - e_s2))
    within_4se("oracle sizing Sharpe vs closed-form ceiling", float(ideal.mean() / ideal.std()), ceiling, sharpe_se(ideal))
    check("population ceiling for long-only sizing", ceiling, 0.333, 5e-4, ".3f")


if __name__ == "__main__":
    section_cusum()
    section_lattice()
    section_fixed_vs_scaled()
    section_meta()
    print("\nall checks passed")
