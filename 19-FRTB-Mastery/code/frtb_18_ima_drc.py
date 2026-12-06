"""Numbers for note 18, the IMA Default Risk Charge Model.

Prints and asserts every number the note quotes, using `frtb_engine.ima.drc_ima` and checking
each result against an independent route (Plackett's bivariate normal identity, the exact
binomial-mixture distribution, closed forms, exact fractions, seeded simulation within four
standard errors).
Every obligor, portfolio, return history and transition matrix here is hypothetical.

Run: python 19-FRTB-Mastery/code/frtb_18_ima_drc.py
"""

from __future__ import annotations

import math
import sys
from fractions import Fraction
from pathlib import Path
from statistics import NormalDist

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))

from frtb_engine.ima import drc_ima  # noqa: E402
from frtb_engine.ima.drc_ima import Obligor  # noqa: E402

N01 = NormalDist()


def close(a: float, b: float, tol: float) -> bool:
    return abs(a - b) <= tol


def plackett_joint(pd_a: float, pd_b: float, rho: float, steps: int = 20_000) -> float:
    """P(both default) = PD_a PD_b + integral_0^rho phi2(a, b; r) dr (Plackett's identity), midpoint rule."""
    a, b = N01.inv_cdf(pd_a), N01.inv_cdf(pd_b)
    total = 0.0
    for i in range(steps):
        r = (i + 0.5) * rho / steps
        total += math.exp(-(a * a - 2.0 * r * a * b + b * b) / (2.0 * (1.0 - r * r))) / (2.0 * math.pi * math.sqrt(1.0 - r * r))
    return pd_a * pd_b + total * rho / steps


# ---------------------------------------------------------------------------
# 1. The parameters MAR33 fixes
# ---------------------------------------------------------------------------


def section_1_parameters() -> None:
    print("1. Parameters fixed by MAR33.20 to MAR33.37")
    print(
        f"   confidence {100 * drc_ima.DRC_CONFIDENCE:.1f}%, horizon "
        f"{drc_ima.DRC_HORIZON_YEARS:.0f} year, PD floor {100 * drc_ima.DRC_PD_FLOOR:.2f}%"
    )
    assert (drc_ima.DRC_CONFIDENCE, drc_ima.DRC_HORIZON_YEARS, drc_ima.DRC_PD_FLOOR) == (0.999, 1.0, 0.0003)
    assert (drc_ima.DRC_AVERAGE_WEEKS, drc_ima.DRC_CORRELATION_YEARS, drc_ima.DRC_PD_MIN_HISTORY_YEARS) == (12, 10, 5)
    assert drc_ima.DRC_EQUITY_MIN_HORIZON_DAYS == 60
    print(f"   a 99.9% one-year event is a 1-in-{1 / (1 - drc_ima.DRC_CONFIDENCE):,.0f}-year loss")
    assert round(1 / (1 - drc_ima.DRC_CONFIDENCE)) == 1000
    z = N01.inv_cdf(0.999)
    print(f"   the systematic factor at the 99.9% point: {z:.3f} standard deviations")
    assert f"{z:.3f}" == "3.090"

    # The floor, and what a single name does to a 99.9% quantile.
    sovereign = Obligor("AAA sovereign", 100.0, 0.0001, 0, 0, 0.3, 0.3)
    print(f"   a PD of 0.01% is floored to {100 * sovereign.floored_pd:.2f}%, {sovereign.floored_pd / sovereign.pd:.0f} times as high")
    assert sovereign.floored_pd == 0.0003 and round(sovereign.floored_pd / sovereign.pd) == 3
    # One obligor alone: the 99.9% quantile of its loss is its JTD only if its PD exceeds 0.1%.
    for pd, expected in ((0.0005, 0.0), (0.0015, 100.0)):
        losses = np.where(np.arange(1_000_000) < round(pd * 1_000_000), 100.0, 0.0)  # an exact loss distribution on a grid
        var = float(np.sort(losses)[::-1][int(math.floor(round(1_000_000 * 0.001, 6)))])
        print(f"   one obligor, JTD 100, PD {100 * pd:.2f}%: stand-alone 99.9% loss {var:.0f}")
        assert var == expected
    face, mark, recovery = 100, 40, 30
    print(f"   a bond marked at {mark} with expected recovery {recovery}: jump-to-default loss {mark - recovery}, not {face - recovery}")
    assert (mark - recovery, face - recovery) == (10, 70)
    rising, falling = [100.0] * 11 + [160.0], [160.0] * 11 + [100.0]
    cap_up, cap_down = drc_ima.drc_capital_requirement(rising), drc_ima.drc_capital_requirement(falling)
    print(
        "   capital = max(latest, 12-week average): 100 for 11 weeks then 160 "
        f"gives {cap_up:.0f}; 160 for 11 weeks then 100 gives {cap_down:.0f}"
    )
    assert cap_up == 160.0 and Fraction(11 * 160 + 100, 12) == 155 and cap_down == 155.0


# ---------------------------------------------------------------------------
# 2. Two types of systematic factor: asset correlation and default correlation
# ---------------------------------------------------------------------------


def section_2_correlation() -> None:
    print("2. Two-factor model: X = b_R Z_region + b_I Z_industry + sqrt(1 - b_R^2 - b_I^2) eps, hypothetical loadings 0.4 and 0.3")
    a = Obligor("A", 1.0, 0.01, 0, 0, 0.4, 0.3)
    same_both = Obligor("B", 1.0, 0.01, 0, 0, 0.4, 0.3)
    same_region = Obligor("C", 1.0, 0.01, 0, 1, 0.4, 0.3)
    same_industry = Obligor("D", 1.0, 0.01, 1, 0, 0.4, 0.3)
    neither = Obligor("E", 1.0, 0.01, 1, 1, 0.4, 0.3)
    rhos = [drc_ima.pairwise_asset_correlation(a, other) for other in (same_both, same_region, same_industry, neither)]
    print(
        f"   asset correlation: same region and industry {rhos[0]:.2f}, same "
        f"region {rhos[1]:.2f}, same industry {rhos[2]:.2f}, neither {rhos[3]:.2f}"
    )
    assert [Fraction(x).limit_denominator(100) for x in rhos] == [Fraction(25, 100), Fraction(16, 100), Fraction(9, 100), 0]
    print(
        f"   systematic share of variance: {a.systematic_r_squared:.2f}; idiosyncratic loading {math.sqrt(1 - a.systematic_r_squared):.3f}"
    )
    assert close(a.systematic_r_squared, 0.25, 1e-12) and f"{math.sqrt(0.75):.3f}" == "0.866"

    print("   default correlation implied by an asset correlation of 0.25:")
    quoted = []
    for pd in (0.0003, 0.001, 0.01, 0.05):
        joint = drc_ima.joint_default_probability(pd, pd, 0.25)
        dc = drc_ima.default_correlation(pd, pd, 0.25)
        oracle = plackett_joint(pd, pd, 0.25)
        assert close(joint / oracle, 1.0, 1e-6)
        quoted.append((f"{100 * dc:.2f}", f"{joint / (pd * pd):.1f}"))
        print(
            f"   PD {100 * pd:5.2f}%: joint default probability {joint:.3e} "
            f"({joint / (pd * pd):.1f} times independence), default correlation {100 * dc:.2f}%"
        )
    assert quoted == [("0.45", "16.1"), ("0.93", "10.3"), ("3.41", "4.4"), ("7.67", "2.5")]


# ---------------------------------------------------------------------------
# 3. Large-pool limit, granularity and the simulation
# ---------------------------------------------------------------------------


def section_3_pool() -> None:
    print("3. Homogeneous pool, PD 2%, one region and one industry, loadings 0.3 and 0.4 (asset correlation 0.25)")
    pd, rho = 0.02, 0.25
    limit = drc_ima.vasicek_loss_quantile(pd, rho)
    by_hand = N01.cdf((N01.inv_cdf(pd) + 0.5 * N01.inv_cdf(0.999)) / math.sqrt(0.75))
    assert close(limit, by_hand, 1e-12)
    print(f"   Vasicek 99.9% default rate {100 * limit:.2f}%, {limit / pd:.1f} times the PD")
    assert (f"{100 * limit:.2f}", f"{limit / pd:.1f}") == ("27.85", "13.9")
    cond = drc_ima.conditional_pd(pd, rho, -N01.inv_cdf(0.999))
    assert close(cond, limit, 1e-12)

    quoted = []
    for n in (20, 40, 200, 1000):
        k = drc_ima.homogeneous_pool_loss_quantile(n, pd, rho)
        quoted.append((k, f"{100 * k / n:.1f}", f"{k / n / limit:.2f}"))
        print(
            f"   {n:>4} equal obligors: exact 99.9% default count {k:>3} = "
            f"{100 * k / n:.1f}% of the pool ({k / n / limit:.2f} times the limit)"
        )
    assert quoted == [(7, "35.0", "1.26"), (13, "32.5", "1.17"), (57, "28.5", "1.02"), (280, "28.0", "1.01")]

    # The engine's simulation against the exact count for 40 obligors.
    pool = [Obligor(f"o{i}", 1.0, pd, 0, 0, 0.3, 0.4) for i in range(40)]
    result = drc_ima.drc_model_measure(pool, 400_000, seed=18)
    exact = drc_ima.homogeneous_pool_loss_quantile(40, pd, rho)
    se_el = float(result.losses.std()) / math.sqrt(result.n_simulations)
    assert abs(result.expected_loss - 40 * pd) < 4.0 * se_el
    print(
        f"   simulation, 400,000 paths: 99.9% default count {result.var_999:.0f} "
        f"(exact {exact}), mean loss {result.expected_loss:.3f} (exact {40 * pd:.3f})"
    )
    assert result.var_999 == exact and exact == 13
    tail_share = float((result.losses >= result.var_999).mean())
    print(f"   paths at or beyond the quantile: {int((result.losses >= result.var_999).sum())} of 400,000 ({100 * tail_share:.2f}%)")
    assert 0.001 <= tail_share < 0.004


# ---------------------------------------------------------------------------
# 4. A hypothetical trading book
# ---------------------------------------------------------------------------

RATING_PD = {"AA": 0.0002, "A": 0.0006, "BBB": 0.002, "BB": 0.01, "B": 0.04, "CCC": 0.15}  # hypothetical one-year PDs


def build_book() -> list[Obligor]:
    """60 hypothetical obligors over 3 regions and 4 industries; JTD in USD million, negative for net short."""
    ratings = ("AA", "A", "BBB", "BBB", "BB", "B")
    book = []
    for i in range(60):
        rating = ratings[i % 6] if i % 20 else "CCC"
        notional = 20.0 + 5.0 * (i % 7)
        lgd = 0.75 if i % 5 == 0 else 0.6  # subordinated every fifth name
        sign = -1.0 if i % 4 == 3 else 1.0  # a quarter of the names are net short (bought protection)
        book.append(Obligor(f"{rating}-{i:02d}", sign * notional * lgd, RATING_PD[rating], i % 3, i % 4, 0.35, 0.30))
    return book


def scaled(book: list[Obligor], factor: float) -> list[Obligor]:
    return [Obligor(o.name, o.jtd, o.pd, o.region, o.industry, o.beta_region * factor, o.beta_industry * factor) for o in book]


def section_4_book() -> None:
    print("4. Hypothetical book of 60 obligors (JTD in USD million)")
    book = build_book()
    longs = [o for o in book if o.jtd > 0]
    shorts = [o for o in book if o.jtd < 0]
    gross_long, gross_short = sum(o.jtd for o in longs), -sum(o.jtd for o in shorts)
    assert len(longs) + len(shorts) == 60
    assert (f"{100 * min(RATING_PD.values()):.2f}", f"{100 * max(RATING_PD.values()):.0f}") == ("0.02", "15")
    print(
        f"   60 obligors, PDs from {100 * min(RATING_PD.values()):.2f}% to {100 * max(RATING_PD.values()):.0f}%; "
        f"{len(longs)} long names with JTD {gross_long:,.2f}; {len(shorts)} short names with JTD {gross_short:,.2f}; "
        f"net {gross_long - gross_short:,.1f}"
    )
    assert (len(longs), len(shorts)) == (45, 15)
    assert (f"{gross_long:,.2f}", f"{gross_short:,.2f}", f"{gross_long - gross_short:,.1f}") == ("975.75", "329.25", "646.5")
    floored = sum(1 for o in book if o.floored_pd > o.pd)
    print(f"   names whose PD is raised by the 0.03% floor: {floored}")
    assert floored == sum(1 for o in book if o.pd < 0.0003) and floored == 9

    n_paths = 400_000
    full = drc_ima.drc_model_measure(book, n_paths, seed=1804)
    el_exact = sum(o.floored_pd * o.jtd for o in book)
    se = float(full.losses.std()) / math.sqrt(n_paths)
    assert abs(full.expected_loss - el_exact) < 4.0 * se
    print(f"   expected loss: simulated {full.expected_loss:.2f}, exact sum of PD x JTD {el_exact:.2f}")
    assert (f"{el_exact:.2f}", f"{full.expected_loss:.2f}") == ("15.93", "15.95")
    batches = [drc_ima.value_at_risk(-full.losses[i : i + 100_000], 0.999) for i in range(0, n_paths, 100_000)]
    spread = max(batches) - min(batches)
    print(
        f"   99.9% VaR (the DRC measure): about {full.var_999:.0f}; four batches "
        f"of 100,000 paths range from {min(batches):.0f} to {max(batches):.0f}"
    )
    assert spread < 0.15 * full.var_999
    assert (f"{min(batches):.0f}", f"{max(batches):.0f}") == ("130", "135")
    assert f"{full.var_999:.0f}" == "134"
    print(f"   that is {100 * full.var_999 / gross_long:.0f}% of gross long JTD and {full.var_999 / el_exact:.0f} times the expected loss")
    assert (f"{100 * full.var_999 / gross_long:.0f}", f"{full.var_999 / el_exact:.0f}") == ("14", "8")

    long_only = drc_ima.drc_model_measure(longs, n_paths, seed=1804)
    print(
        f"   long names only: about {long_only.var_999:.0f}; the shorts reduce "
        f"the measure by about {100 * (1 - full.var_999 / long_only.var_999):.0f}%"
    )
    assert full.var_999 < long_only.var_999
    assert (f"{long_only.var_999:.0f}", f"{100 * (1 - full.var_999 / long_only.var_999):.0f}") == ("140", "4")
    print(f"   shorts are {100 * gross_short / gross_long:.0f}% of long JTD, so the hedge benefit is smaller than the notional offset")
    assert f"{100 * gross_short / gross_long:.0f}" == "34"

    # Concentration: move a tenth of the long JTD into one B-rated name.
    lumpy = list(book)
    lumpy[5] = Obligor(book[5].name, book[5].jtd + 0.1 * gross_long, book[5].pd, book[5].region, book[5].industry, 0.35, 0.30)
    lumpy_var = drc_ima.drc_model_measure(lumpy, n_paths, seed=1804).var_999
    added = 0.1 * gross_long
    print(f"   adding {added:.1f} of JTD to one B-rated name raises the measure to about {lumpy_var:.0f} (+{lumpy_var - full.var_999:.0f})")
    assert lumpy_var > full.var_999 and (f"{added:.1f}", f"{lumpy_var:.0f}", f"{lumpy_var - full.var_999:.0f}") == ("97.6", "221", "87")

    # Correlation sensitivity: a directional book against a balanced long-short book.
    balanced = [Obligor(f"L{i}", 10.0 + i % 5, 0.02, i % 3, i % 4, 0.35, 0.30) for i in range(100)]
    balanced += [Obligor(f"S{i}", -(10.0 + i % 5), 0.02, i % 3, i % 4, 0.35, 0.30) for i in range(100)]
    directional = [o for o in balanced if o.jtd > 0]
    assert sum(o.jtd for o in balanced) == 0.0
    quoted = []
    for factor in (0.5, 1.0, 1.5, 2.0):
        r2 = (0.35 * factor) ** 2 + (0.30 * factor) ** 2
        v_dir = drc_ima.drc_model_measure(scaled(directional, factor), 200_000, seed=1805).var_999
        v_bal = drc_ima.drc_model_measure(scaled(balanced, factor), 200_000, seed=1805).var_999
        quoted.append((f"{r2:.2f}", f"{v_dir:.0f}", f"{v_bal:.0f}", f"{100 * v_bal / v_dir:.0f}"))
        print(
            f"   systematic R-squared {r2:.2f}: 100 longs about {v_dir:.0f}; with "
            f"100 matching shorts about {v_bal:.0f} ({100 * v_bal / v_dir:.0f}%)"
        )
    assert quoted == [("0.05", "102", "82", "80"), ("0.21", "153", "92", "60"), ("0.48", "251", "101", "40"), ("0.85", "394", "92", "23")]
    directional_range = float(quoted[3][1]) / float(quoted[0][1])
    balanced_values = [float(q[2]) for q in quoted]
    print(
        f"   directional measure rises {directional_range:.1f} times; the balanced "
        f"one stays between {min(balanced_values):.0f} and {max(balanced_values):.0f}"
    )
    assert directional_range > 3.0 and max(balanced_values) / min(balanced_values) < 1.4
    assert f"{directional_range:.1f}" == "3.9"
    assert [float(q[3]) for q in quoted] == sorted((float(q[3]) for q in quoted), reverse=True)  # the relative hedge benefit grows
    benefits = [100 - int(q[3]) for q in quoted]
    assert (benefits[0], benefits[-1]) == (20, 77)
    print(f"   recognised hedge benefit grows with correlation from {benefits[0]}% to {benefits[-1]}%")


# ---------------------------------------------------------------------------
# 5. Calibrating the loadings: why the window must include stress
# ---------------------------------------------------------------------------


def section_5_calibration() -> None:
    print("5. Loadings from hypothetical weekly returns: 10 years, one of them a stress year with doubled systematic volatility")
    b_r, b_i = 0.5, 0.4
    s = b_r**2 + b_i**2
    resid = math.sqrt(1.0 - s)
    stress_mult, stress_share = 2.0, Fraction(1, 10)

    def r_squared(systematic_variance: float) -> float:
        return s * systematic_variance / (s * systematic_variance + (1.0 - s))

    pooled_var = float(1 - stress_share) + float(stress_share) * stress_mult**2
    calm, stressed, pooled = r_squared(1.0), r_squared(stress_mult**2), r_squared(pooled_var)
    print(f"   population R-squared: calm years {calm:.3f}, stress year {stressed:.3f}, all 10 years pooled {pooled:.3f}")
    assert (f"{calm:.3f}", f"{stressed:.3f}", f"{pooled:.3f}") == ("0.410", "0.735", "0.475")

    rng = np.random.default_rng(1806)

    def sample(n_calm: int, n_stress: int) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        mult = np.concatenate([np.ones(n_calm), np.full(n_stress, stress_mult)])
        z_r, z_i, eps = rng.standard_normal((3, n_calm + n_stress))
        z_r, z_i = z_r * mult, z_i * mult
        return b_r * z_r + b_i * z_i + resid * eps, z_r, z_i

    # Large sample: the estimator against the closed forms, within four standard errors.
    n_big = 400_000
    x, z_r, z_i = sample(int(n_big * 0.9), int(n_big * 0.1))
    fit_all = drc_ima.calibrate_factor_loadings(x, z_r, z_i)
    fit_calm = drc_ima.calibrate_factor_loadings(x[: int(n_big * 0.9)], z_r[: int(n_big * 0.9)], z_i[: int(n_big * 0.9)])
    tol = 4.0 * 2.0 * math.sqrt(1.0 / n_big)  # a generous four-standard-error band for an R-squared near 0.45
    assert abs(fit_all.r_squared - pooled) < tol and abs(fit_calm.r_squared - calm) < tol
    # Ten years of weekly data, as a bank would have.
    x, z_r, z_i = sample(468, 52)
    ten_years = drc_ima.calibrate_factor_loadings(x, z_r, z_i)
    calm_only = drc_ima.calibrate_factor_loadings(x[:468], z_r[:468], z_i[:468])
    coef, *_ = np.linalg.lstsq(
        np.column_stack([(z_r - z_r.mean()) / z_r.std(), (z_i - z_i.mean()) / z_i.std()]), (x - x.mean()) / x.std(), rcond=None
    )
    assert close(ten_years.beta_region, float(coef[0]), 1e-10) and close(ten_years.beta_industry, float(coef[1]), 1e-10)
    print(
        f"   520 weekly returns: R-squared about {ten_years.r_squared:.2f} with the stress year, about {calm_only.r_squared:.2f} without it"
    )
    assert (f"{ten_years.r_squared:.2f}", f"{calm_only.r_squared:.2f}") == ("0.50", "0.43")

    # What the difference does to the 99.9% default rate of a large pool with a PD of 1%.
    q_calm, q_pooled = drc_ima.vasicek_loss_quantile(0.01, calm), drc_ima.vasicek_loss_quantile(0.01, pooled)
    print(
        f"   large pool, PD 1%: 99.9% default rate {100 * q_calm:.1f}% at the calm correlation, "
        f"{100 * q_pooled:.1f}% at the pooled one (+{100 * (q_pooled / q_calm - 1):.0f}%)"
    )
    assert (f"{100 * q_calm:.1f}", f"{100 * q_pooled:.1f}", f"{100 * (q_pooled / q_calm - 1):.0f}") == ("32.5", "39.3", "21")

    # Sampling error of a correlation estimated from annual returns over 10 years.
    se_annual = (1.0 - 0.4**2) / math.sqrt(10 - 1)
    se_weekly = (1.0 - 0.4**2) / math.sqrt(520 - 1)
    print(
        f"   standard error of a correlation of 0.4: about {se_annual:.2f} from "
        f"10 annual returns, about {se_weekly:.3f} from 520 weekly returns"
    )
    assert (f"{se_annual:.2f}", f"{se_weekly:.3f}") == ("0.28", "0.037")


# ---------------------------------------------------------------------------
# 6. Recovery that depends on the cycle (MAR33.31), and the 60-day equity horizon
# ---------------------------------------------------------------------------


def section_6_lgd_and_equity() -> None:
    print("6. Systematic recovery and the equity horizon")
    pd, rho = 0.02, 0.25
    z_star = -N01.inv_cdf(0.999)

    def lgd(z: float) -> float:
        return min(1.0, max(0.0, 0.6 - 0.1 * z))  # hypothetical: 60% on average, 10 points worse per standard deviation

    constant = drc_ima.vasicek_loss_quantile(pd, rho) * 0.6
    dependent = drc_ima.conditional_pd(pd, rho, z_star) * lgd(z_star)
    print(f"   large pool, PD 2%: 99.9% loss rate {100 * constant:.2f}% with a constant 60% LGD")
    print(
        f"   LGD at the 99.9% state of the cycle: {100 * lgd(z_star):.1f}%; "
        f"loss rate {100 * dependent:.2f}%, {dependent / constant:.2f} times"
    )
    assert (f"{100 * constant:.2f}", f"{100 * lgd(z_star):.1f}", f"{100 * dependent:.2f}", f"{dependent / constant:.2f}") == (
        "16.71",
        "90.9",
        "25.32",
        "1.52",
    )
    # Simulation check: 2,000 obligors, defaults binomial given the factor.
    rng = np.random.default_rng(1807)
    n_paths, n_names = 400_000, 2000
    z = rng.standard_normal(n_paths)
    p = np.array([N01.cdf((N01.inv_cdf(pd) - 0.5 * v) / math.sqrt(0.75)) for v in z])
    rate = rng.binomial(n_names, p) / n_names * np.clip(0.6 - 0.1 * z, 0.0, 1.0)
    simulated = float(np.sort(rate)[::-1][int(n_paths * 0.001)])
    print(f"   simulated with 2,000 names: about {100 * simulated:.1f}%")
    assert abs(simulated / dependent - 1.0) < 0.06
    assert f"{100 * simulated:.1f}" == "25.0"

    # A 60-day PD for a separately calculated equity sub-portfolio (MAR33.20 FAQ1), by geometric scaling.
    quoted = []
    for pd_1y in (0.0003, 0.02, 0.15):
        pd_60 = drc_ima.scale_pd(pd_1y, 60 / 250)
        assert close(1.0 - (1.0 - pd_60) ** (250 / 60), pd_1y, 1e-12)
        quoted.append(f"{100 * pd_60:.3f}")
        print(f"   one-year PD {100 * pd_1y:.2f}% -> 60-day PD {100 * pd_60:.3f}% ({pd_60 / pd_1y:.3f} of it; 60/250 = {60 / 250:.2f})")
    assert quoted == ["0.007", "0.484", "3.825"]
    assert f"{drc_ima.scale_pd(0.02, 60 / 250) / 0.02:.2f}" == "0.24"  # the PD falls to 0.24 of its value
    q_1y = drc_ima.vasicek_loss_quantile(0.02, rho)
    q_60 = drc_ima.vasicek_loss_quantile(drc_ima.scale_pd(0.02, 60 / 250), rho)
    print(
        f"   large equity pool, PD 2%: 99.9% default rate {100 * q_1y:.1f}% "
        f"over a year, {100 * q_60:.1f}% over 60 days ({q_60 / q_1y:.2f} times)"
    )
    assert (f"{100 * q_60:.1f}", f"{q_60 / q_1y:.2f}") == ("11.4", "0.41")


# ---------------------------------------------------------------------------
# 7. Constant position against the IRC's constant level of risk
# ---------------------------------------------------------------------------


def section_7_irc() -> None:
    print("7. Constant position (DRC) against constant level of risk (IRC), hypothetical quarterly transition matrix")
    # States: IG, HY, default. Hypothetical quarterly probabilities.
    matrix = [
        [Fraction(9700, 10000), Fraction(295, 10000), Fraction(5, 10000)],
        [Fraction(200, 10000), Fraction(9600, 10000), Fraction(200, 10000)],
        [Fraction(0), Fraction(0), Fraction(1)],
    ]
    assert all(sum(row) == 1 for row in matrix)

    def step(state: list[Fraction]) -> list[Fraction]:
        return [sum(state[i] * matrix[i][j] for i in range(3)) for j in range(3)]

    quoted = []
    for start, name in ((0, "IG"), (1, "HY")):
        state = [Fraction(int(i == start)) for i in range(3)]
        for _ in range(4):
            state = step(state)
        hold = state[2]  # constant position: the name is held for the year and migrates
        roll = 1 - (1 - matrix[start][2]) ** 4  # constant level of risk: replaced by a fresh name of the same rating each quarter
        quoted.append((f"{100 * float(hold):.3f}", f"{100 * float(roll):.3f}", f"{float(hold / roll):.2f}"))
        print(
            f"   {name}: one-year default probability held {100 * float(hold):.3f}%, "
            f"rolled quarterly {100 * float(roll):.3f}% (ratio {float(hold / roll):.2f})"
        )
    assert quoted == [("0.529", "0.200", "2.65"), ("7.543", "7.763", "0.97")]
    # Independent route for the IG held number: enumerate the paths through HY by hand.
    p_ii, p_ih, p_id, p_hi, p_hh, p_hd = matrix[0][0], matrix[0][1], matrix[0][2], matrix[1][0], matrix[1][1], matrix[1][2]
    alive = {(0,): Fraction(1)}
    default = Fraction(0)
    for _ in range(4):
        nxt: dict[tuple[int], Fraction] = {(0,): Fraction(0), (1,): Fraction(0)}
        for (st,), prob in alive.items():
            to_i, to_h, to_d = (p_ii, p_ih, p_id) if st == 0 else (p_hi, p_hh, p_hd)
            nxt[(0,)] += prob * to_i
            nxt[(1,)] += prob * to_h
            default += prob * to_d
        alive = nxt
    assert f"{100 * float(default):.3f}" == quoted[0][0]


# ---------------------------------------------------------------------------
# 8. Sourced figures
# ---------------------------------------------------------------------------


def section_8_sources() -> None:
    print("8. Sourced figures")
    # ECB TRIM project report (April 2021), IRC models.
    models, weekly, constant_position = 19, 14, 13
    print(
        f"   TRIM: {models} IRC models at 17 institutions; {weekly} calculated weekly; "
        f"{constant_position} constant position, {models - constant_position} constant level of risk"
    )
    assert models - constant_position == 6
    print(
        f"   TRIM: 11 of 19 models ({100 * Fraction(11, 19):.0f}%) assumed PDs below one basis "
        f"point for some obligors; the FRTB floor is {1e4 * drc_ima.DRC_PD_FLOOR:.0f} basis points"
    )
    assert round(100 * Fraction(11, 19)) == 58 and round(1e4 * drc_ima.DRC_PD_FLOOR) == 3
    print(f"   TRIM: 14 of 17 institutions ({100 * Fraction(14, 17):.0f}%) used a Gaussian copula")
    assert round(100 * Fraction(14, 17)) == 82
    # EBA/REP/2026/11 (June 2026), IRC qualitative questionnaire.
    market, irb, other = 12, 3, 12
    print(f"   EBA 2025: LGD source of {market + irb + other} banks: market convention {market}, IRB {irb}, other {other}")
    assert market + irb + other == 27
    pd_sources = (64, 21, 14)
    print(
        f"   EBA 2025: PD source: rating agencies {pd_sources[0]}%, IRB {pd_sources[1]}%, "
        f"other {pd_sources[2]}% (sum {sum(pd_sources)}% through rounding)"
    )
    assert sum(pd_sources) == 99
    # BCBS Basel III Monitoring Report, March 2025.
    modellable, nmrf, drc = Fraction("40.9"), Fraction("21.3"), Fraction("37.9")
    print(
        f"   BCBS March 2025: DRC is {float(drc)}% of IMA capital for Group 1 banks, "
        f"{float(drc / (modellable + nmrf)):.2f} times the ES and NMRF capital combined"
    )
    assert f"{float(drc / (modellable + nmrf)):.2f}" == "0.61"
    # Delegated Regulation (EU) 2023/1578, Article 3(3): fallback LGD values; Article 325bp(5)(a) CRR: PD floors.
    fallback_lgd = {
        "subordinated": Fraction(75, 100),
        "senior unsecured": Fraction(45, 100),
        "covered bond": Fraction(1125, 10000),
        "other": Fraction(25, 100),
    }
    print(f"   EU fallback LGDs: { {k: float(v) for k, v in fallback_lgd.items()} }; covered bond is a quarter of senior unsecured")
    assert fallback_lgd["covered bond"] == fallback_lgd["senior unsecured"] / 4
    print("   EU PD floor for 0% risk-weight exposures: 0.01%, a third of the general 0.03% floor")
    assert Fraction(1, 10000) / Fraction(3, 10000) == Fraction(1, 3)


def main() -> None:
    section_1_parameters()
    section_2_correlation()
    section_3_pool()
    section_4_book()
    section_5_calibration()
    section_6_lgd_and_equity()
    section_7_irc()
    section_8_sources()
    print("All note 18 numbers asserted.")


if __name__ == "__main__":
    main()
