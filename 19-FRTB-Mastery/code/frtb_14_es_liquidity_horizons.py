"""Numbers for note 14, IMA Expected Shortfall and Liquidity Horizons.

Prints and asserts every number the note quotes, using `frtb_engine.ima.es` and checking each
result against an independent route (plain-Python recomputation, exact fractions, quadrature, or
a closed form).
The desk, its positions and its P&L history are hypothetical; the P&L is produced by a small
deterministic generator defined here, so the numbers do not depend on any library's random stream.

Run: python 19-FRTB-Mastery/code/frtb_14_es_liquidity_horizons.py
"""

from __future__ import annotations

import math
import sys
from fractions import Fraction
from pathlib import Path
from statistics import NormalDist

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))

from frtb_engine.ima import es  # noqa: E402
from frtb_engine.ima.types import BroadRiskClass, FactorPnL  # noqa: E402

N01 = NormalDist()


def close(a: float, b: float, tol: float) -> bool:
    return abs(a - b) <= tol


class Lcg:
    """A 64-bit linear congruential generator, so the hypothetical data is identical on every machine."""

    def __init__(self, seed: int) -> None:
        self.state = seed

    def uniform(self) -> float:
        self.state = (6364136223846793005 * self.state + 1442695040888963407) % 2**64
        return ((self.state >> 11) + 0.5) / 2**53

    def normal(self) -> float:
        return N01.inv_cdf(self.uniform())


def plain_es(pnl: list[float], alpha: float = 0.975) -> float:
    """Expected shortfall without numpy or the engine: the oracle for the engine's estimator."""
    losses = sorted((-x for x in pnl), reverse=True)
    m = round(len(losses) * (1.0 - alpha), 9)
    whole = int(m)
    tail = sum(losses[:whole]) + ((m - whole) * losses[whole] if m > whole else 0.0)
    return tail / m


# ---------------------------------------------------------------------------
# 1. Why 97.5% ES replaced 99% VaR
# ---------------------------------------------------------------------------


def section_1_var_to_es() -> None:
    print("1. ES at 97.5% against VaR at 99%")
    var99 = es.normal_var(0.99)
    es975 = es.normal_es(0.975)
    print(f"   normal: VaR 99% = {var99:.4f} sigma, ES 97.5% = {es975:.4f} sigma, ratio {es975 / var99:.4f}")
    # Independent route: ES as the average of the quantile function above 97.5% (midpoint rule), not phi(z) / (1 - alpha).
    grid = 200_000
    by_quantiles = sum(N01.inv_cdf(0.975 + (i + 0.5) * 0.025 / grid) for i in range(grid)) / grid
    assert close(es975, by_quantiles, 2e-5)
    assert f"{var99:.4f}" == "2.3263" and f"{es975:.4f}" == "2.3378"
    assert f"{es975 / var99:.4f}" == "1.0049"
    assert f"{100 * (es975 / var99 - 1):.2f}" == "0.49"
    assert f"{N01.inv_cdf(0.975):.2f}" == "1.96"

    matched = es.normal_es_confidence_matching_var(0.99)
    print(f"   normal ES equals the 99% VaR exactly at a confidence level of {100 * matched:.2f}%")
    assert close(N01.pdf(N01.inv_cdf(matched)) / (1.0 - matched), var99, 1e-9)
    assert f"{100 * matched:.2f}" == "97.42"

    print("   Student-t (same formula checked by tail quadrature):")
    quoted = {5.0: ("3.3649", "3.5216", "1.0466"), 3.0: ("4.5407", "5.0396", "1.1099")}
    for nu, (q_var, q_es, q_ratio) in quoted.items():
        t_var = es.student_t_var(0.99, nu)
        t_es = es.student_t_es(0.975, nu)
        # Quadrature of E[X; X > q] / (1 - alpha) after x = q + u / (1 - u).
        q = es.student_t_quantile(0.975, nu)
        nodes, weights = np.polynomial.legendre.leggauss(600)
        u = 0.5 * (nodes + 1.0)
        x = q + u / (1.0 - u)
        dens = np.array([es.student_t_pdf(float(v), nu) for v in x])
        by_quadrature = float(0.5 * (weights * x * dens / (1.0 - u) ** 2).sum()) / 0.025
        assert close(t_es / by_quadrature, 1.0, 1e-5)
        print(f"   t({nu:.0f}): VaR 99% = {t_var:.4f}, ES 97.5% = {t_es:.4f}, ratio {t_es / t_var:.4f}")
        assert (f"{t_var:.4f}", f"{t_es:.4f}", f"{t_es / t_var:.4f}") == (q_var, q_es, q_ratio)
        print(f"          ES exceeds VaR by {100 * (t_es / t_var - 1):.1f}%")
        assert f"{100 * (t_es / t_var - 1):.1f}" == {5.0: "4.7", 3.0: "11.0"}[nu]
    # Closed-form check of the t(3) quantile: F(x) = 1/2 + (atan(x / sqrt 3) + (x / sqrt 3) / (1 + x^2 / 3)) / pi.
    x3 = es.student_t_var(0.99, 3.0)
    cdf3 = 0.5 + (math.atan(x3 / math.sqrt(3.0)) + (x3 / math.sqrt(3.0)) / (1.0 + x3 * x3 / 3.0)) / math.pi
    assert close(cdf3, 0.99, 1e-10)

    # The tail of a 250-scenario historical simulation.
    m975 = Fraction(250) * Fraction(25, 1000)
    m99 = Fraction(250) * Fraction(1, 100)
    print(f"   250 scenarios: ES 97.5% averages the worst {float(m975)} scenarios; VaR 99% is the 3rd worst (250 x 1% = {float(m99)})")
    assert m975 == Fraction(25, 4) and m99 == Fraction(5, 2)
    probe = [float(-i) for i in range(1, 251)]  # losses 1..250
    assert es.value_at_risk(probe, 0.99) == 248.0  # third worst
    assert close(es.expected_shortfall(probe), (250 + 249 + 248 + 247 + 246 + 245 + 0.25 * 244) / 6.25, 1e-12)


# ---------------------------------------------------------------------------
# 2. Overlapping 10-day windows
# ---------------------------------------------------------------------------


def section_2_overlapping_windows() -> None:
    print("2. Overlapping 10-day windows")
    days_needed = 250 + 10 - 1
    print(f"   250 overlapping 10-day windows need {days_needed} daily observations; 250 daily observations give {250 - 9} windows")
    assert es.overlapping_sums(np.zeros(days_needed), 10).shape[0] == 250
    assert es.overlapping_sums(np.zeros(250), 10).shape[0] == 241

    # Autocorrelation of overlapping sums of i.i.d. daily moves at lag k: (10 - k) / 10.
    rho = [Fraction(10 - k, 10) for k in range(1, 10)]
    # Independent route: count shared days between window [0, 9] and window [k, k + 9].
    shared = [Fraction(len(set(range(10)) & set(range(k, k + 10))), 10) for k in range(1, 10)]
    assert rho == shared
    print(f"   lag-1 autocorrelation of overlapping windows = {float(rho[0])}, lag-5 = {float(rho[4])}, lag-9 = {float(rho[8])}")

    # Variance of a variance estimate from Gaussian data inflates by 1 + 2 sum rho_k^2.
    inflation = 1 + 2 * sum(r * r for r in rho)
    assert inflation == Fraction(67, 10)
    effective = Fraction(250) / inflation
    print(f"   information in 250 overlapping windows = 250 / {float(inflation)} = {float(effective):.1f} independent windows")
    print(f"   against 25 non-overlapping windows: a gain of {float(effective / 25):.2f} times, not 10 times")
    assert f"{float(effective):.1f}" == "37.3" and f"{float(effective / 25):.2f}" == "1.49"
    # Closed form of the same inflation factor for horizon h: (2 h^2 + 1) / (3 h).
    assert Fraction(2 * 10**2 + 1, 3 * 10) == inflation

    # Seeded experiment: sampling error of the 10-day ES estimate from one year of i.i.d. normal days.
    truth = math.sqrt(10.0) * es.normal_es(0.975)
    rng = np.random.default_rng(1414)
    trials = 4000
    overlap = np.empty(trials)
    blocks = np.empty(trials)
    for i in range(trials):
        daily = rng.standard_normal(259)
        overlap[i] = es.expected_shortfall(es.overlapping_sums(daily, 10))
        blocks[i] = es.expected_shortfall(daily[:250].reshape(25, 10).sum(axis=1))
    se_mean_o = float(overlap.std(ddof=1)) / math.sqrt(trials)
    se_mean_b = float(blocks.std(ddof=1)) / math.sqrt(trials)
    print(f"   true 10-day ES of a unit-volatility daily P&L = {truth:.3f}")
    print(f"   overlapping estimate (250 windows): mean about {overlap.mean():.2f}, standard deviation about {overlap.std(ddof=1):.2f}")
    print(f"   non-overlapping estimate (25 windows): mean about {blocks.mean():.2f}, standard deviation about {blocks.std(ddof=1):.2f}")
    assert f"{truth:.3f}" == "7.393"
    # Quoted as "about": each mean is within 4 standard errors of the quoted value.
    assert abs(float(overlap.mean()) - 6.87) < 4.0 * se_mean_o + 0.005
    assert abs(float(blocks.mean()) - 6.23) < 4.0 * se_mean_b + 0.005
    # Standard deviations: the standard error of a standard deviation is roughly sd x sqrt(kurtosis - 1) / (2 sqrt(trials));
    # a band of 8% of the quoted value is more than four of those for these right-skewed estimates.
    assert abs(float(overlap.std(ddof=1)) - 1.31) < 0.08 * 1.31
    assert abs(float(blocks.std(ddof=1)) - 1.61) < 0.08 * 1.61
    print(
        f"   overlapping: bias about {100 * (overlap.mean() / truth - 1):.0f}%, "
        f"standard error about {100 * overlap.std(ddof=1) / truth:.0f}% of the true ES"
    )
    assert abs(100 * (float(overlap.mean()) / truth - 1) + 7.0) < 1.0 and abs(100 * float(overlap.std(ddof=1)) / truth - 18.0) < 1.5
    # Both estimators are biased low on one year of data, the 25-window one far more.
    assert float(overlap.mean()) + 4.0 * se_mean_o < truth
    assert float(blocks.mean()) + 4.0 * se_mean_b < float(overlap.mean()) - 4.0 * se_mean_o
    # Independent check of the 25-window mean: with m = 0.625 the estimator is the worst of 25 windows,
    # whose expectation is the mean of the largest of 25 normals times sqrt(10), by quadrature.
    zs = np.linspace(-10.0, 10.0, 400_001)
    cdf = np.array([N01.cdf(float(z)) for z in zs[::100]])
    zs_c = zs[::100]
    dens_max = 25.0 * cdf**24 * np.exp(-0.5 * zs_c**2) / math.sqrt(2.0 * math.pi)
    expected_max = float((zs_c * dens_max).sum() * (zs_c[1] - zs_c[0])) * math.sqrt(10.0)
    print(f"   expected worst of 25 independent 10-day windows = {expected_max:.2f} (exact, by quadrature)")
    assert abs(float(blocks.mean()) - expected_max) < 4.0 * se_mean_b
    assert f"{expected_max:.2f}" == "6.21"

    # Square-root-of-time scaling against a true 10-day horizon when daily moves are autocorrelated.
    phi = 0.3
    ratio_closed = 1.0 + 2.0 * sum((1.0 - k / 10.0) * phi**k for k in range(1, 10))
    ratio_double_sum = sum(phi ** abs(i - j) for i in range(10) for j in range(10)) / 10.0
    assert close(ratio_closed, ratio_double_sum, 1e-12)
    understatement = 1.0 - 1.0 / math.sqrt(ratio_closed)
    print(f"   AR(1) daily moves with phi = {phi}: 10-day variance = {ratio_closed:.3f} x (10 x daily variance)")
    print(f"   so sqrt(10) scaling of a one-day ES understates the 10-day ES by {100 * understatement:.1f}%")
    assert f"{ratio_closed:.3f}" == "1.735" and f"{100 * understatement:.1f}" == "24.1"


# ---------------------------------------------------------------------------
# 3. The hypothetical desk
# ---------------------------------------------------------------------------

# name, MAR33.12 category, daily P&L volatility (USD thousand), loading on the common market factor
DESK = (
    ("USD swap curve", "interest rate: specified currencies", 300.0, -0.35),
    ("EUR/USD spot", "fx rate: specified currency pairs", 150.0, 0.20),
    ("US small-cap equity", "equity price (small cap)", 200.0, 0.60),
    ("IG corporate spreads", "credit spread: corporate (IG)", 250.0, 0.70),
    ("HY corporate spreads", "credit spread: corporate (HY)", 350.0, 0.75),
    ("Structured credit basis", "credit spread: other types", 120.0, 0.40),
)
N_DAYS = 259


def desk_daily_pnl() -> np.ndarray:
    """Hypothetical daily P&L by risk factor, USD thousand: a fat-tailed common factor plus specific noise."""
    gen = Lcg(20260114)
    out = np.empty((N_DAYS, len(DESK)))
    for t in range(N_DAYS):
        scale = 3.0 if gen.uniform() < 0.08 else 1.0  # an occasional high-volatility day
        market = scale * gen.normal()
        for i, (_, _, vol, beta) in enumerate(DESK):
            out[t, i] = vol * (beta * market + math.sqrt(1.0 - beta * beta) * scale * gen.normal())
    return out


def section_3_desk() -> tuple[FactorPnL, np.ndarray]:
    print("3. Hypothetical macro and credit desk: liquidity horizons (MAR33.12)")
    factors = tuple(es.make_risk_factor(name, category) for name, category, _, _ in DESK)
    quoted_lh = [10, 10, 20, 40, 60, 120]
    for f, lh in zip(factors, quoted_lh, strict=True):
        print(f"   {f.name:<24} {f.category:<38} {f.liquidity_horizon:>4} days")
        assert f.liquidity_horizon == lh
    assert [f.risk_class for f in factors].count(BroadRiskClass.CREDIT_SPREAD) == 3

    by_horizon = {lh: sum(1 for v in es.LH_BY_CATEGORY.values() if v == lh) for lh in es.LIQUIDITY_HORIZONS}
    print(f"   MAR33.12 Table 2 has {len(es.LH_BY_CATEGORY)} categories; count by horizon: {by_horizon}")
    assert by_horizon == {10: 3, 20: 7, 40: 4, 60: 8, 120: 4} and sum(by_horizon.values()) == 26

    print(
        "   FAQ4: interest rate volatility on a 30-day option -> "
        f"{es.liquidity_horizon('interest rate: volatility', maturity_days=30)} days"
    )
    assert es.liquidity_horizon("interest rate: volatility", maturity_days=30) == 40
    assert es.liquidity_horizon("interest rate: volatility", maturity_days=40) == 40 == min(es.LIQUIDITY_HORIZONS[2:])
    avg = Fraction(8, 10) * 10 + Fraction(2, 10) * 20
    print(
        f"   FAQ5: index 80% large cap (10) and 20% small cap (20): average {float(avg)} days -> "
        f"{es.index_liquidity_horizon([0.8, 0.2], [10, 20])} days"
    )
    assert avg == 12 and es.index_liquidity_horizon([0.8, 0.2], [10, 20]) == 20

    distinct = {rc: len({lh for c, lh in es.LH_BY_CATEGORY.items() if es.broad_risk_class(c) is rc}) for rc in BroadRiskClass}
    runs = 3 * (len(es.LIQUIDITY_HORIZONS) + sum(distinct.values()))
    print(f"   distinct horizons per risk class: { {rc.value: n for rc, n in distinct.items()} }")
    print(f"   ES runs per day = 3 x (5 + {sum(distinct.values())}) = {runs} (the 'up to 63' of MAR33.15 FAQ1)")
    assert list(distinct.values()) == [3, 4, 3, 3, 3] and sum(distinct.values()) == 16 and runs == 63

    daily = desk_daily_pnl()
    ten_day = es.overlapping_sums(daily, 10)
    assert ten_day.shape == (250, 6)
    # Brute-force check of one window.
    assert close(float(ten_day[100, 3]), sum(float(daily[100 + k, 3]) for k in range(10)), 1e-9)
    return FactorPnL(factors, ten_day), daily


# ---------------------------------------------------------------------------
# 4. The cascade (MAR33.4)
# ---------------------------------------------------------------------------


def section_4_cascade(fp: FactorPnL, daily: np.ndarray) -> None:
    print("4. Liquidity-horizon cascade on the desk (USD thousand)")
    result = es.liquidity_adjusted_es(fp)
    horizons = [f.liquidity_horizon for f in fp.factors]
    rows = [[float(v) for v in row] for row in fp.pnl]
    multipliers = [1, 1, 2, 2, 6]  # (LH_j - LH_{j-1}) / 10 with LH_0 = 0
    assert [Fraction(b - a, 10) for a, b in zip((0, 10, 20, 40, 60), es.LIQUIDITY_HORIZONS, strict=True)] == multipliers

    # Independent recomputation: plain-Python ES per nested subset, then the formula with literal multipliers.
    oracle_levels = []
    for lh in es.LIQUIDITY_HORIZONS:
        oracle_levels.append(plain_es([sum(v for v, h in zip(row, horizons, strict=True) if h >= lh) for row in rows]))
    oracle_total = math.sqrt(sum(m * level * level for m, level in zip(multipliers, oracle_levels, strict=True)))
    quoted_levels = ("4,985.0", "5,873.1", "4,752.3", "3,545.7", "1,066.2")
    quoted_scaled = ("4,985.0", "5,873.1", "6,720.8", "5,014.4", "2,611.8")
    for j, lh in enumerate(es.LIQUIDITY_HORIZONS):
        n_factors = sum(1 for h in horizons if h >= lh)
        print(
            f"   j={j + 1} LH>={lh:>3}: {n_factors} factors, ES_T(P,j) = {result.levels[j]:>8,.1f}, "
            f"x sqrt({multipliers[j]}) = {result.scaled[j]:>8,.1f}"
        )
        assert close(result.levels[j], oracle_levels[j], 1e-8)
        assert f"{result.levels[j]:,.1f}" == quoted_levels[j] and f"{result.scaled[j]:,.1f}" == quoted_scaled[j]
    assert close(result.total, oracle_total, 1e-8)
    base = result.levels[0]
    print(f"   10-day ES of the whole desk ES_T(P) = {base:,.1f}")
    print(f"   liquidity-adjusted ES = {result.total:,.1f}, {result.total / base:.3f} times the 10-day ES")
    effective_days = 10.0 * (result.total / base) ** 2
    print(f"   effective horizon = 10 x {result.total / base:.3f}^2 = {effective_days:.1f} days")
    assert f"{result.total:,.1f}" == "11,682.4" and f"{result.total / base:.3f}" == "2.344"
    assert f"{effective_days:.1f}" == "54.9"
    # Levels are not monotone: taking out the rates and FX hedges (level 2) raises the ES above level 1.
    assert result.levels[1] > result.levels[0]
    print(f"   level 2 exceeds level 1 by {100 * (result.levels[1] / base - 1):.1f}%: the 10-day factors hedge the rest of the book")
    assert f"{100 * (result.levels[1] / base - 1):.1f}" == "17.8"

    # Share of the squared total by level.
    shares = [s * s / result.total**2 for s in result.scaled]
    print("   share of ES^2 by level: " + ", ".join(f"j={j + 1} {100 * s:.1f}%" for j, s in enumerate(shares)))
    assert close(sum(shares), 1.0, 1e-12)
    assert [f"{100 * s:.1f}" for s in shares] == ["18.2", "25.3", "33.1", "18.4", "5.0"]

    # Two wrong shortcuts.
    all_at_120 = base * math.sqrt(12.0)
    print(
        f"   shortcut A, whole desk at the longest horizon: {base:,.1f} x sqrt(12) = {all_at_120:,.1f} "
        f"({all_at_120 / result.total:.2f} times the cascade)"
    )
    standalone = [plain_es([row[i] for row in rows]) for i in range(len(horizons))]
    undiversified = math.sqrt(sum((s * math.sqrt(h / 10.0)) ** 2 for s, h in zip(standalone, horizons, strict=True)))
    print(
        f"   shortcut B, standalone factor ES x sqrt(LH/10), zero correlation: {undiversified:,.1f} "
        f"({undiversified / result.total:.2f} times the cascade)"
    )
    assert f"{all_at_120:,.1f}" == "17,268.6" and f"{all_at_120 / result.total:.2f}" == "1.48"
    assert f"{undiversified:,.1f}" == "9,752.4" and f"{undiversified / result.total:.2f}" == "0.83"

    # Derivation check on the desk's own sample covariance: for a Gaussian linear book the cascade
    # equals the ES of a P&L built from twelve independent 10-day blocks in which factor i moves while 10 b <= LH_i.
    cov = np.cov(fp.pnl, rowvar=False)
    h = np.array(horizons)
    unit = N01.pdf(N01.inv_cdf(0.975)) / 0.025
    gauss_levels = [unit * math.sqrt(float(cov[np.ix_(h >= lh, h >= lh)].sum())) for lh in es.LIQUIDITY_HORIZONS]
    block_var = sum(float(cov[np.ix_(h >= 10 * b, h >= 10 * b)].sum()) for b in range(1, 13))
    gauss_cascade = es.cascade(gauss_levels).total
    assert close(gauss_cascade, unit * math.sqrt(block_var), 1e-8)
    print(f"   Gaussian cascade from the sample covariance = {gauss_cascade:,.1f} = ES of the twelve-block construction (identity)")
    print(f"   historical cascade / Gaussian cascade = {result.total / gauss_cascade:.3f}")
    assert f"{gauss_cascade:,.1f}" == "12,469.3" and f"{result.total / gauss_cascade:.3f}" == "0.937"

    # Tail clustering: the 97.5% tail of 250 overlapping windows is 6.25 windows.
    total = fp.total()
    worst = sorted(np.argsort(total)[:7].tolist())
    clusters = 1 + sum(1 for a, b in zip(worst, worst[1:], strict=False) if b - a >= 10)
    print(f"   the 7 worst windows start on days {worst}: {clusters} separate episode(s) of non-overlapping days")
    assert worst == [12, 40, 41, 42, 81, 82, 225] and clusters == 4
    # Independent count: greedily pick windows that share no day with the previous pick.
    picked = [worst[0]]
    for w in worst[1:]:
        if w - picked[-1] >= 10:
            picked.append(w)
    assert len(picked) == 4


# ---------------------------------------------------------------------------
# 5. Historical, filtered historical and Monte Carlo
# ---------------------------------------------------------------------------


def section_5_model_types(fp: FactorPnL, daily: np.ndarray) -> None:
    print("5. Model types on the same desk (10-day ES of the whole desk, USD thousand)")
    hs = es.expected_shortfall(fp.total())

    # Parametric / Monte Carlo with a Gaussian fitted to the 10-day history: closed form for a linear book.
    sigma = float(np.std(fp.total(), ddof=1))
    gaussian = es.normal_es(0.975, sigma)
    # Independent route: a seeded Monte Carlo from the fitted covariance.
    cov = np.cov(fp.pnl, rowvar=False)
    rng = np.random.default_rng(1405)
    draws = rng.multivariate_normal(np.zeros(6), cov, size=400_000).sum(axis=1)
    mc = es.expected_shortfall(draws)
    mc_se = float(np.std([es.expected_shortfall(part) for part in np.array_split(draws, 50)], ddof=1)) / math.sqrt(50)
    assert abs(mc - gaussian) < 4.0 * mc_se
    print(f"   historical simulation        {hs:>9,.1f}")
    print(f"   Gaussian Monte Carlo         {gaussian:>9,.1f} (closed form; seeded simulation about {mc:,.0f})")
    assert f"{hs:,.1f}" == "4,985.0" and f"{gaussian:,.1f}" == "6,301.8"
    print(f"   historical / Gaussian = {hs / gaussian:.3f}: on this one-year sample the historical tail is the thinner one")
    assert f"{hs / gaussian:.3f}" == "0.791"

    # Why the daily fat tail does not show at 10 days: excess kurtosis of a sum of n i.i.d. terms is 1/n of the daily one.
    # Daily P&L = S x normal with S = 3 on 8% of days and 1 otherwise: kurtosis = 3 E[S^4] / E[S^2]^2.
    p_hi = Fraction(8, 100)
    e_s2 = (1 - p_hi) * 1 + p_hi * 9
    e_s4 = (1 - p_hi) * 1 + p_hi * 81
    daily_excess = 3 * e_s4 / e_s2**2 - 3
    ten_day_excess = daily_excess / 10
    print(f"   generator's daily excess kurtosis = {float(daily_excess):.2f}; at 10 days = {float(ten_day_excess):.2f}")
    assert f"{float(daily_excess):.2f}" == "5.25" and f"{float(ten_day_excess):.2f}" == "0.53"
    # Independent route for the same moments: enumerate the two-point distribution of S directly.
    m2 = 0.92 * 1.0**2 + 0.08 * 3.0**2
    m4 = 0.92 * 1.0**4 + 0.08 * 3.0**4
    assert close(3.0 * m4 / m2**2 - 3.0, float(daily_excess), 1e-12)

    # Filtered historical simulation on a regime change: scale the last 60 days of the history up by 2.
    stressed = daily.copy()
    stressed[-60:] *= 2.0
    hs_regime = es.expected_shortfall(es.overlapping_sums(stressed, 10).sum(axis=1))
    filtered = es.filtered_historical_returns(stressed, decay=0.94)
    fhs_regime = es.expected_shortfall(es.overlapping_sums(filtered, 10).sum(axis=1))
    # Independent recomputation of the filter for one factor in plain Python.
    col = [float(x) for x in stressed[:, 4]]
    var = [sum(x * x for x in col) / len(col)]
    for t in range(1, len(col)):
        var.append(0.94 * var[-1] + 0.06 * col[t - 1] ** 2)
    var_now = 0.94 * var[-1] + 0.06 * col[-1] ** 2
    assert close(float(filtered[17, 4]), col[17] * math.sqrt(var_now / var[17]), 1e-9)
    print("   after doubling the volatility of the last 60 days (a regime change):")
    print(f"   historical simulation        {hs_regime:>9,.1f}")
    print(f"   filtered historical (0.94)   {fhs_regime:>9,.1f}  ({fhs_regime / hs_regime:.2f} times the unfiltered number)")
    assert f"{hs_regime:,.1f}" == "6,113.5" and f"{fhs_regime:,.1f}" == "9,540.0" and f"{fhs_regime / hs_regime:.2f}" == "1.56"
    # What a year entirely at the new volatility would show: exactly twice the original ES.
    full_regime = es.expected_shortfall(es.overlapping_sums(2.0 * daily, 10).sum(axis=1))
    assert close(full_regime, 2.0 * hs, 1e-8)
    print(f"   a full year at the new volatility would give {full_regime:,.1f}")
    assert f"{full_regime:,.1f}" == "9,970.0"


# ---------------------------------------------------------------------------
# 6. Sourced industry figures
# ---------------------------------------------------------------------------


def section_6_industry() -> None:
    print("6. EBA 2025 market risk benchmarking exercise, IMA part (EBA/REP/2026/11, June 2026)")
    banks, hs_banks, mc_banks, parametric_banks, hs_share_quoted = 43, 29, 9, 2, 67
    sample = hs_banks + mc_banks + parametric_banks
    print(f"   {banks} banks in the exercise; the report gives historical simulation a {hs_share_quoted}% share (quoted, not derived)")
    print(
        f"   VaR dispersion sample: {hs_banks} historical simulation, {mc_banks} Monte Carlo and {parametric_banks} parametric"
        f" = {sample} banks, a different base from the {banks}"
    )
    assert sample == 40 and sample < banks and hs_banks > mc_banks + parametric_banks


def main() -> None:
    section_1_var_to_es()
    section_2_overlapping_windows()
    fp, daily = section_3_desk()
    section_4_cascade(fp, daily)
    section_5_model_types(fp, daily)
    section_6_industry()
    print("All note 14 numbers asserted.")


if __name__ == "__main__":
    main()
