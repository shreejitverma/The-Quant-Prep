"""Online learning and linear models at scale: every number in the note, by an independent route.

Backs every number in `10-Machine-Learning-for-Finance/04-Online-Learning-and-Linear-Models-at-Scale.md`.
Independent routes used here:
- scalar RLS run in exact `fractions.Fraction` arithmetic against the batch ridge closed form sum(xy) / (1 + sum(x^2));
- multivariate RLS (Sherman-Morrison recursion) against exponentially weighted ridge solved from scratch by least
  squares on the weighted, prior-augmented design at every step;
- forgetting-factor arithmetic from finite weight sums and a bisection for the half-life, against the closed forms;
- the steady-state Kalman gain by iterating the Riccati recursion, against the root of P^2 - qP - qr = 0, and the
  forgetting factor that minimises the local-level error formula by golden-section search, against 1 - K;
- the LMS mean-square stability bound by bisection on Feuer and Weinstein's closed-form condition, against the spectral
  radius of the second-moment recursion built by exact Gauss-Hermite quadrature of E[(I - eta x x')^2];
- the LMS steady-state excess error: closed form, iterated second-moment recursion and seeded simulation;
- the drifting-beta study: each simulated tracking error against its expectation conditional on the simulated
  regressors (beta drift and noise integrated out exactly through weight recursions), within four standard errors;
- sharded sufficient statistics against a single least-squares solve on the augmented design;
- the hashing collision rate: closed form, a step-by-step probability recursion and seeded simulation.
Every quoted number is printed as ``label = value`` and asserted at the precision the note quotes it.
Run it with `python 10-Machine-Learning-for-Finance/code/ml_04_online_learning.py`.
"""

from __future__ import annotations

import math
import os
from fractions import Fraction

for _var in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "VECLIB_MAXIMUM_THREADS"):
    os.environ.setdefault(_var, "1")

import numpy as np  # noqa: E402


def exact(label: str, value, expected) -> None:
    assert value == expected, f"{label}: computed {value}, quoted {expected}"
    print(f"    {label} = {value}")


def approx(label: str, value: float, expected: float, decimals: int) -> None:
    tol = 0.5 * 10.0**-decimals + 1e-12
    assert abs(value - expected) <= tol, f"{label}: computed {value!r}, quoted {expected}"
    print(f"    {label} = {value:.{decimals}f}")


def agree(label: str, value: float, reference: float, tol: float) -> None:
    assert abs(value - reference) <= tol, f"{label}: {value!r} vs independent {reference!r} (tolerance {tol})"
    print(f"    {label} = {value:.6g} (independent route {reference:.6g})")


def below(label: str, value: float, bound: float) -> None:
    assert value < bound, f"{label}: {value} is not below {bound}"
    print(f"    {label} = {value:.2e} (bound {bound:g})")


def simulated(label: str, estimate: float, expected: float, se: float) -> None:
    assert abs(estimate - expected) <= 4 * se, f"{label}: simulated {estimate!r}, expected {expected} +/- 4 x {se}"
    print(f"    {label} ~ {estimate:.6f} (expected {expected:.6f}, standard error {se:.6f})")


def batch_se(values: np.ndarray, batches: int) -> float:
    """Standard error of the mean of an autocorrelated series by non-overlapping batch means."""
    means = np.array([b.mean() for b in np.array_split(values, batches)])
    return float(means.std(ddof=1) / math.sqrt(batches))


# ------------------------------------------------------------------ RLS


def rls_path(x: np.ndarray, y: np.ndarray, lam: float, delta: float) -> np.ndarray:
    """Recursive least squares with forgetting factor lam and prior P_0 = I / delta; returns w_t for every t."""
    n, p = x.shape
    w = np.zeros(p)
    pm = np.eye(p) / delta
    out = np.empty((n, p))
    for t in range(n):
        px = pm @ x[t]
        k = px / (lam + x[t] @ px)
        w = w + k * (y[t] - x[t] @ w)
        pm = (pm - np.outer(k, px)) / lam
        out[t] = w
    return out


def weighted_ridge_lstsq(x: np.ndarray, y: np.ndarray, lam: float, delta: float) -> np.ndarray:
    """argmin sum_s lam^(t-s) (y_s - x_s w)^2 + lam^t delta |w|^2 by least squares on an augmented design."""
    n, p = x.shape
    root_w = lam ** (np.arange(n - 1, -1, -1) / 2.0)
    design = np.vstack([x * root_w[:, None], math.sqrt(delta * lam**n) * np.eye(p)])
    target = np.concatenate([y * root_w, np.zeros(p)])
    return np.linalg.lstsq(design, target, rcond=None)[0]


def rls_examples() -> None:
    print("Example 1: scalar RLS by hand in exact arithmetic (cards ml-online-rls-by-hand, ml-online-rls-equals-ridge)")
    data = [(Fraction(1), Fraction(2)), (Fraction(2), Fraction(3)), (Fraction(1), Fraction(1))]
    w, pm = Fraction(0), Fraction(1)  # delta = 1
    sxy, sxx = Fraction(0), Fraction(0)
    quoted = [
        (Fraction(1, 2), Fraction(1), Fraction(1, 2)),
        (Fraction(1, 3), Fraction(4, 3), Fraction(1, 6)),
        (Fraction(1, 7), Fraction(9, 7), Fraction(1, 7)),
    ]
    for step, ((x, y), (k_q, w_q, p_q)) in enumerate(zip(data, quoted, strict=True), start=1):
        k = pm * x / (1 + x * pm * x)
        w = w + k * (y - x * w)
        pm = pm - k * x * pm
        sxy, sxx = sxy + x * y, sxx + x * x
        exact(f"step {step}: gain k", k, k_q)
        exact(f"step {step}: RLS w", w, w_q)
        exact(f"step {step}: batch ridge sum(xy) / (1 + sum(x^2))", sxy / (1 + sxx), w_q)
        exact(f"step {step}: P", pm, p_q)
        exact(f"step {step}: 1 / (1 + sum(x^2))", 1 / (1 + sxx), p_q)
    approx("w_2 = 4/3", float(Fraction(4, 3)), 1.3333, 4)
    approx("w_3 = 9/7", float(Fraction(9, 7)), 1.2857, 4)

    print("RLS against weighted ridge solved from scratch (8 features, 500 observations, seed 7)")
    rng = np.random.default_rng(7)
    x = rng.standard_normal((500, 8))
    y = x @ rng.standard_normal(8) + rng.standard_normal(500)
    for lam in (1.0, 0.98):
        path = rls_path(x, y, lam, 10.0)
        worst = max(float(np.max(np.abs(path[t] - weighted_ridge_lstsq(x[: t + 1], y[: t + 1], lam, 10.0)))) for t in range(500))
        below(f"max |RLS - weighted ridge| over all 500 steps, lambda {lam}", worst, 1e-10)


# ------------------------------------------------------------------ forgetting factors


def forgetting_examples() -> None:
    print("Forgetting-factor table (card ml-online-forgetting-memory)")
    ages = np.arange(100_000, dtype=float)
    for lam, (mem_q, hl_q, ess_q, age_q) in [(0.99, (100.0, 68.97, 199.0, 99.0)), (0.995, (200.0, 138.28, 399.0, 199.0))]:
        wts = lam**ages
        lo, hi = 0.0, 10_000.0
        for _ in range(200):  # half-life: the age at which the weight falls to one half, by bisection
            mid = 0.5 * (lo + hi)
            lo, hi = (mid, hi) if lam**mid > 0.5 else (lo, mid)
        agree(f"lambda {lam}: memory sum of weights vs 1/(1 - lambda)", float(wts.sum()), 1 / (1 - lam), 1e-6)
        approx(f"lambda {lam}: memory", 1 / (1 - lam), mem_q, 1)
        agree(f"lambda {lam}: half-life ln 0.5 / ln lambda vs bisection", math.log(0.5) / math.log(lam), 0.5 * (lo + hi), 1e-9)
        approx(f"lambda {lam}: half-life", math.log(0.5) / math.log(lam), hl_q, 2)
        ess = float(wts.sum() ** 2 / (wts @ wts))
        agree(f"lambda {lam}: (sum w)^2 / sum w^2 vs (1 + lambda)/(1 - lambda)", ess, (1 + lam) / (1 - lam), 1e-6)
        approx(f"lambda {lam}: effective sample size", ess, ess_q, 1)
        age = float(ages @ wts / wts.sum())
        agree(f"lambda {lam}: mean age vs lambda/(1 - lambda)", age, lam / (1 - lam), 1e-6)
        approx(f"lambda {lam}: mean age", age, age_q, 1)
    window = np.arange(199, dtype=float)
    approx("rolling window of 199: mean age (W - 1)/2", float(window.mean()), 99.0, 1)


# ------------------------------------------------------------------ drift-noise trade-off and Kalman


def local_level_mse(lam: float, q: float, r: float) -> float:
    return r * (1 - lam) / (1 + lam) + q * lam**2 / (1 - lam**2)


def kalman_examples(q: float, r: float) -> tuple[float, float]:
    print("Drift-noise trade-off and the steady-state Kalman filter (card ml-online-optimal-lambda)")
    prior = (q + math.sqrt(q * q + 4 * q * r)) / 2  # root of P^2 - qP - qr = 0
    pp = 1.0
    for _ in range(100_000):  # Riccati recursion: prior variance = posterior variance + q
        pp = pp * r / (pp + r) + q
    agree("steady-state prior variance: quadratic root vs Riccati iteration", prior, pp, 1e-15)
    gain = prior / (prior + r)
    approx("steady-state Kalman gain K", gain, 0.00995, 5)
    approx("1 - K", 1 - gain, 0.990, 3)
    approx("sqrt(q / r)", math.sqrt(q / r), 0.01, 2)
    # Golden-section search for the forgetting factor that minimises the local-level error formula.
    a, b = 0.9, 0.99999
    g = (math.sqrt(5) - 1) / 2
    for _ in range(200):
        c, d = b - g * (b - a), a + g * (b - a)
        a, b = (a, d) if local_level_mse(c, q, r) < local_level_mse(d, q, r) else (c, b)
    lam_star = 0.5 * (a + b)
    agree("forgetting factor minimising the error formula vs 1 - K", lam_star, 1 - gain, 1e-7)
    post = prior * r / (prior + r)
    agree("minimum of the error formula vs Kalman posterior variance", local_level_mse(1 - gain, q, r), post, 1e-15)
    # The formula's two terms from finite weight sums: noise r sum((1-lam) lam^j)^2, lag q sum_{i>=1} lam^(2i).
    j = np.arange(200_000, dtype=float)
    for lam, quoted in [(0.95, 26.57), (0.98, 12.53), (0.99, 9.95), (0.995, 12.43), (0.999, 50.43)]:
        sums = r * float(np.sum(((1 - lam) * lam**j) ** 2)) + q * float(np.sum(lam ** (2 * (j + 1))))
        agree(f"lambda {lam}: error formula vs weight sums", local_level_mse(lam, q, r), sums, 1e-12)
        approx(f"lambda {lam}: local-level formula x 1e3", 1e3 * local_level_mse(lam, q, r), quoted, 2)
    approx("Kalman posterior variance x 1e3", 1e3 * post, 9.95, 2)
    return gain, post


def tracking_study(q: float, r: float) -> None:
    print("Example 2: tracking a random-walk beta (seed 2024; cards ml-online-expanding-ols-drift, ml-online-window-vs-ew)")
    rng = np.random.default_rng(2024)
    n, burn = 60_000, 2_000
    beta = 1.0 + np.cumsum(math.sqrt(q) * rng.standard_normal(n))
    x = rng.standard_normal(n)
    eps = math.sqrt(r) * rng.standard_normal(n)
    y = beta * x + eps
    xl, yl = x.tolist(), y.tolist()

    def mse(est: np.ndarray) -> tuple[float, np.ndarray]:
        err2 = (est[burn:] - beta[burn:]) ** 2
        return float(err2.mean()), err2

    # Kalman filter with the true q and r; its posterior variance is E[error^2 | x] for this model.
    b, pv = 1.0, 0.0  # The model starts at the known beta of 1 before the first innovation.
    kal, kal_var = np.empty(n), np.empty(n)
    for t in range(n):
        pv += q
        k = pv * xl[t] / (xl[t] * pv * xl[t] + r)
        b += k * (yl[t] - xl[t] * b)
        pv -= k * xl[t] * pv
        kal[t], kal_var[t] = b, pv

    def ew_path(xs: list[float], ys: list[float], lam: float) -> tuple[np.ndarray, np.ndarray]:
        """Scalar unregularised EW least squares and its conditional error variance given the regressors.

        With weights w_j = lam^j x_{t-j}^2 / D_t, the error is -sum_i u_{t-i+1} S_i + sum_j lam^j x_{t-j} eps_{t-j} / D_t,
        S_i = sum_{j>=i} w_j. Writing T_i = D_t S_i, A_t = sum_{i>=1} T_i^2 obeys A_{t+1} = lam^2 (D_t^2 + A_t) and
        B_t = sum_j lam^(2j) x_{t-j}^2 obeys B_{t+1} = lam^2 B_t + x_{t+1}^2, so E[error^2 | x] = (q A_t + r B_t) / D_t^2.
        """
        num, den, a_sum, b_sum = 0.0, 0.0, 0.0, 0.0
        est, var = np.empty(n), np.empty(n)
        lam2 = lam * lam
        for t in range(n):
            a_sum = lam2 * (den * den + a_sum)
            num = lam * num + xs[t] * ys[t]
            den = lam * den + xs[t] * xs[t]
            b_sum = lam2 * b_sum + xs[t] * xs[t]
            est[t] = num / den
            var[t] = (q * a_sum + r * b_sum) / (den * den)
        return est, var

    def rolling(window: int) -> tuple[np.ndarray, np.ndarray]:
        cxy = np.concatenate([[0.0], np.cumsum(x * y)])
        cxx = np.concatenate([[0.0], np.cumsum(x * x)])
        idx = np.arange(1, n + 1)
        lo = np.maximum(0, idx - window)
        den = cxx[idx] - cxx[lo]
        est = (cxy[idx] - cxy[lo]) / den
        # Conditional variance: T_i = sum_{i <= j < W} x_{t-j}^2, A_t = sum_{i=1}^{W-1} T_i^2, B_t = D_t (unit weights).
        var = np.full(n, np.nan)
        x2 = x * x
        win = np.lib.stride_tricks.sliding_window_view(x2, window)  # row s holds x2[s .. s + W - 1], newest last
        for start in range(0, win.shape[0], 5000):
            block = win[start : start + 5000]
            tails = np.cumsum(block, axis=1)[:, :-1]  # T_i for i = 1..W-1: the oldest W - i squared regressors
            t_end = np.arange(start, start + block.shape[0]) + window - 1
            var[t_end] = (q * (tails**2).sum(axis=1) + r * block.sum(axis=1)) / block.sum(axis=1) ** 2
        return est, var

    def report(label: str, est: np.ndarray, var: np.ndarray, quoted: tuple[float, float]) -> tuple[float, float]:
        m, err2 = mse(est)
        expected = float(var[burn:].mean())
        se = batch_se(err2 - var[burn:], 29)
        approx(f"{label}: simulated MSE x 1e3", 1e3 * m, quoted[0], 2)
        approx(f"{label}: E[MSE | simulated regressors] x 1e3", 1e3 * expected, quoted[1], 2)
        simulated(f"{label}: simulated MSE x 1e3 vs E[MSE | x] x 1e3", 1e3 * m, 1e3 * expected, 1e3 * se)
        return m, expected

    sim, expd = {}, {}
    sim["kalman"], expd["kalman"] = report("Kalman filter, true q", kal, kal_var, (10.46, 10.00))
    grid = [(0.95, (27.74, 26.96)), (0.98, (13.00, 12.61)), (0.99, (10.49, 10.01)), (0.995, (13.20, 12.49)), (0.999, (49.31, 50.32))]
    for lam, quoted in grid:
        sim[lam], expd[lam] = report(f"RLS lambda {lam}", *ew_path(xl, yl, lam), quoted)
    for window, quoted in [(100, (13.91, 13.47)), (200, (12.47, 11.67)), (400, (17.17, 15.81))]:
        sim[window], expd[window] = report(f"rolling window {window}", *rolling(window), quoted)

    # Expanding OLS: the error is a persistent random-walk average, so one path is a single draw; report the path value
    # and its expectation conditional on the regressors (same weight recursions with lam = 1).
    est1, var1 = ew_path(xl, yl, 1.0)
    m1, _ = mse(est1)
    approx("expanding OLS: MSE x 1e3 on this path", 1e3 * m1, 421.07, 2)
    tail_var = var1[burn:]
    expected1 = float(tail_var.mean())
    # For s <= t, Cov(error_s, error_t | x) = Var(error_s | x) D_s / D_t, with D_t = sum_{i<=t} x_i^2.
    # For centred Gaussian errors, Cov(error_s^2, error_t^2 | x) is twice the squared error covariance.
    den2 = (np.cumsum(x**2)[burn:]) ** 2
    future_inverse_den2 = np.cumsum((1 / den2)[::-1])[::-1]
    se1 = math.sqrt(2 * float(tail_var**2 @ (2 * den2 * future_inverse_den2 - 1))) / tail_var.size
    simulated("expanding OLS: simulated MSE x 1e3 vs E[MSE | x] x 1e3", 1e3 * m1, 1e3 * expected1, 1e3 * se1)
    # Gaussian x gives D_j / D_t ~ Beta(j/2, (t-j)/2), so E[(D_j/D_t)^2] = j(j+2)/(t(t+2)).
    # Sum over j = 1 .. t-1 and add r E[1/D_t] = r/(t-2).
    t_idx = np.arange(burn + 1, n + 1, dtype=float)
    closed = float(np.mean(q * (t_idx - 1) * (2 * t_idx + 5) / (6 * (t_idx + 2)) + r / (t_idx - 2)))
    # For a random design, check the per-time marginal expectation and the conditional error using explicit weights.
    den = np.cumsum(x**2)
    drift = np.cumsum(np.r_[0.0, den[:-1] ** 2])
    agree(
        "expanding OLS: conditional MSE vs direct prefix weights", expected1, float(((q * drift + r * den) / den**2)[burn:].mean()), 1e-12
    )
    approx("expanding OLS: Gaussian-design unconditional MSE x 1e3", 1e3 * closed, 1033, 0)
    approx("expanding OLS: E[MSE | x] x 1e3", 1e3 * expected1, 1024, 0)
    approx("expanding OLS / RLS lambda 0.99, this path", m1 / sim[0.99], 40.1, 1)
    approx("expanding OLS / RLS lambda 0.99, expected given x", expected1 / expd[0.99], 102, 0)

    lams = [lam for lam, _ in grid]
    exact("best forgetting factor on the grid, simulated", min(lams, key=sim.get), 0.99)
    exact("best forgetting factor on the grid, expected given x", min(lams, key=expd.get), 0.99)
    approx("RLS 0.99 excess over the Kalman filter, simulated (%)", 100 * (sim[0.99] / sim["kalman"] - 1), 0.3, 1)
    approx("RLS 0.99 excess over the Kalman filter, expected (%)", 100 * (expd[0.99] / expd["kalman"] - 1), 0.1, 1)
    approx(
        "random-regressor effect at lambda 0.99: E[MSE | x] / formula - 1 (%)", 100 * (expd[0.99] / local_level_mse(0.99, q, r) - 1), 0.6, 1
    )
    gaps = [abs(sim[lam] / local_level_mse(lam, q, r) - 1) for lam in lams]
    approx("largest |simulated / formula - 1| over the grid (%)", 100 * max(gaps), 6.2, 1)
    assert expd[200] > expd[0.99], "the 200-observation window must be worse than lambda 0.99 in expectation"
    # Control: one change, a constant regressor x = 1 (the local-level model of the formula), same beta and noise draws.
    est_c, var_c = ew_path([1.0] * n, (beta + eps).tolist(), 0.99)
    m_c, err2_c = mse(est_c)
    agree("control: E[MSE] with x = 1 vs local-level formula", float(var_c[burn:].mean()), local_level_mse(0.99, q, r), 1e-9)
    approx("control, constant regressor, RLS 0.99: MSE x 1e3", 1e3 * m_c, 9.99, 2)
    simulated(
        "control MSE x 1e3 vs local-level formula x 1e3",
        1e3 * m_c,
        1e3 * local_level_mse(0.99, q, r),
        1e3 * batch_se(err2_c - var_c[burn:], 29),
    )


# ------------------------------------------------------------------ LMS


def ms_matrix(eta: float, variances: np.ndarray) -> np.ndarray:
    """E[(I - eta x x')_ij^2] for independent Gaussian x by 3-point Gauss-Hermite quadrature (exact to degree 5)."""
    nodes, weights = np.polynomial.hermite_e.hermegauss(3)
    weights = weights / weights.sum()
    p = variances.size
    grids = np.meshgrid(*([nodes] * p), indexing="ij")
    pts = np.stack([g.ravel() for g in grids], axis=1) * np.sqrt(variances)
    prob = np.prod(np.stack(np.meshgrid(*([weights] * p), indexing="ij"), axis=0).reshape(p, -1), axis=0)
    m = np.eye(p)[None] - eta * pts[:, :, None] * pts[:, None, :]
    return np.einsum("n,nij->ij", prob, m**2)


def fw_stable(eta: float, eig: np.ndarray) -> bool:
    """Feuer and Weinstein's condition for a bounded weight-error variance with independent Gaussian inputs."""
    return bool(np.all(eta * eig < 1) and np.sum(eta * eig / (2 - 2 * eta * eig)) < 1)


def bisect(stable, hi: float) -> float:
    lo = 0.0
    for _ in range(200):
        mid = 0.5 * (lo + hi)
        lo, hi = (mid, hi) if stable(mid) else (lo, mid)
    return lo


def lms_examples() -> None:
    print("Example 3: LMS on an ill-conditioned design (card ml-online-conditioning, ml-online-lms-stability)")
    eig = np.array([1.0, 100.0])
    approx("mean-stability bound 2 / lambda_max", 2 / eig.max(), 0.0200, 4)
    bound_fw = bisect(lambda e: fw_stable(e, eig), 1 / eig.max())
    radius = lambda e: float(np.max(np.abs(np.linalg.eigvals(ms_matrix(e, eig)))))  # noqa: E731
    bound_radius = bisect(lambda e: radius(e) < 1, 1 / eig.max())
    agree("mean-square bound: closed-form condition vs second-moment spectral radius", bound_fw, bound_radius, 1e-12)
    approx("mean-square bound, variances 1 and 100", bound_fw, 0.00666, 5)
    approx("conservative bound 2 / (3 tr R)", 2 / (3 * eig.sum()), 0.0066, 4)
    assert radius(2 / (3 * eig.sum())) < 1 < radius(0.01)
    scalar_eig = np.array([1.0])
    endpoint = Fraction(2, 3)
    multiplier = 1 - 2 * endpoint + 3 * endpoint**2
    exact("one-feature LMS: second-moment multiplier at eta = 2/3", multiplier, 1)
    agree(
        "one-feature LMS: endpoint multiplier vs Gaussian quadrature",
        float(multiplier),
        float(ms_matrix(float(endpoint), scalar_eig)[0, 0]),
        1e-12,
    )
    approx("second-moment growth factor at eta 0.01", radius(0.01), 2.00, 2)
    for eta, variances, contr_q, steps_q in [(0.005, (1.0, 100.0), (0.995, 0.5), 1379), (0.25, (1.0, 1.0), (0.75, 0.75), 25)]:
        contr = 1 - eta * np.array(variances)
        for c, cq in zip(contr, contr_q, strict=True):
            approx(f"eta {eta}: mode contraction 1 - eta lambda_i", float(c), cq, 3)
        err, count = np.ones(2), 0
        while np.max(np.abs(err)) > 1e-3:  # iterate the mean error from (1, 1)
            err, count = contr * err, count + 1
        exact(f"eta {eta}: steps to cut the slow-mode mean error 1000-fold (iterated)", count, steps_q)
        exact(f"eta {eta}: ceil(ln 1e-3 / ln max contraction)", math.ceil(math.log(1e-3) / math.log(float(np.max(np.abs(contr))))), steps_q)
    approx("ln(1e-3) / ln(0.995)", math.log(1e-3) / math.log(0.995), 1378.1, 1)
    agree("standardised mean-square bound vs 2/(p + 2)", bisect(lambda e: fw_stable(e, np.ones(2)), 1.0), 0.5, 1e-12)
    approx("standardised mean-square bound 2/(p + 2), p = 2", 2 / 4, 0.50, 2)

    print("Example 4: the cost of a constant step (card ml-online-misadjustment; seed 11)")
    p, eta, sigma2 = 5, 0.01, 1.0
    s = p * eta / (2 - 2 * eta)
    closed = sigma2 * s / (1 - s)
    # Iterate the second-moment recursion c' = M c + eta^2 sigma^2 lambda (white unit inputs), M from quadrature.
    m = ms_matrix(eta, np.ones(p))
    c = np.zeros(p)
    for _ in range(20_000):
        c = m @ c + eta**2 * sigma2 * np.ones(p)
    agree("excess MSE: closed form sigma^2 S/(1 - S) vs iterated recursion", closed, float(c.sum()), 1e-12)
    approx("excess MSE, exact for Gaussian inputs", closed, 0.0259, 4)
    approx("excess MSE, small-step eta sigma^2 tr(R) / 2", eta * sigma2 * p / 2, 0.025, 3)
    rng = np.random.default_rng(11)
    n = 400_000
    w_true = rng.standard_normal(p)
    x = rng.standard_normal((n, p))
    noise = math.sqrt(sigma2) * rng.standard_normal(n)
    w = np.zeros(p)
    dev = np.empty(n)
    for t in range(n):
        e = (w_true - w) @ x[t] + noise[t]
        w = w + eta * e * x[t]
        dev[t] = (w - w_true) @ (w - w_true)  # excess MSE (w - w*)' R (w - w*), R = I
    tail = dev[n // 4 :]
    approx("excess MSE, simulated", float(tail.mean()), 0.0259, 4)
    simulated("excess MSE, simulated vs closed form", float(tail.mean()), closed, batch_se(tail, 50))


# ------------------------------------------------------------------ scale


def scale_examples() -> None:
    print("Example 6: sharded sufficient statistics (card ml-online-sufficient-stats; seed 3)")
    rng = np.random.default_rng(3)
    n, p, delta = 40_000, 20, 5.0
    x = rng.standard_normal((n, p))
    y = x @ rng.standard_normal(p) + rng.standard_normal(n)
    xtx, xty = np.zeros((p, p)), np.zeros(p)
    for rows in np.array_split(np.arange(n), 4):
        xtx += x[rows].T @ x[rows]
        xty += x[rows].T @ y[rows]
    sharded = np.linalg.solve(xtx + delta * np.eye(p), xty)
    single = weighted_ridge_lstsq(x, y, 1.0, delta)
    below("max |sharded - single least-squares fit|", float(np.max(np.abs(sharded - single))), 1e-10)

    print("Example 5: hashing collisions (card ml-online-hashing; seed 5)")
    m, n = 2**20, 100_000
    closed = -math.expm1((n - 1) * math.log1p(-1 / m))
    alone = 1.0
    for _ in range(n - 1):  # each other feature misses the bucket with probability 1 - 1/m
        alone -= alone / m
    agree("P(shares its bucket): closed form vs step-by-step recursion", closed, 1 - alone, 1e-12)
    approx("P(a feature shares its bucket)", closed, 0.0910, 4)
    rng = np.random.default_rng(5)
    buckets = rng.integers(0, m, size=n)
    counts = np.bincount(buckets, minlength=m)
    frac = float((counts[buckets] > 1).mean())
    approx("simulated fraction of features in shared buckets", frac, 0.0905, 4)
    # Exact standard error: the shared fraction is 1 - S/n with S the number of singleton buckets, whose variance follows
    # from P(a bucket is a singleton) and P(two given buckets are both singletons).
    p1 = n / m * (1 - 1 / m) ** (n - 1)
    p2 = n * (n - 1) / m**2 * (1 - 2 / m) ** (n - 2)
    var_s = m * p1 - (m * p1) ** 2 + m * (m - 1) * p2
    agree("E[shared fraction] from singleton buckets vs closed form", 1 - m * p1 / n, closed, 1e-12)
    simulated("simulated fraction vs closed form", frac, closed, math.sqrt(var_s) / n)


def main() -> None:
    q, r = 1e-4, 1.0
    rls_examples()
    forgetting_examples()
    kalman_examples(q, r)
    tracking_study(q, r)
    lms_examples()
    scale_examples()
    print("all checks passed")


if __name__ == "__main__":
    main()
