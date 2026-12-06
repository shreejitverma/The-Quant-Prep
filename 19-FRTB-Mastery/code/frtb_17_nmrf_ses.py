"""Numbers for note 17, NMRF Stress Scenario Capital.

Prints and asserts every number the note quotes, using `frtb_engine.ima.nmrf` (Basel MAR33.16 and
MAR33.17) and `frtb_engine.ima.ssrm_eu` (the EU's Delegated Regulation (EU) 2024/397), and checking
each result against an independent route (hand formulas written differently, an explicit
correlation matrix, exact fractions, closed forms for the normal distribution).
Every position, return series and NMRF inventory here is hypothetical.

Run: python 19-FRTB-Mastery/code/frtb_17_nmrf_ses.py
"""

from __future__ import annotations

import math
import sys
from fractions import Fraction
from pathlib import Path
from statistics import NormalDist

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))

from frtb_engine.ima import es, nmrf, ssrm_eu  # noqa: E402
from frtb_engine.ima.nmrf import NmrfCharge, NmrfKind  # noqa: E402
from frtb_engine.sa import params as sa_params  # noqa: E402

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


def plain_tail_mean(values: list[float], alpha: float = 0.025) -> float:
    """Mean of the worst alpha share of `values` (smallest first), with a fractional weight on the next one."""
    ordered = sorted(values)
    mass = round(alpha * len(ordered), 9)
    whole = int(mass)
    total = sum(ordered[:whole]) + ((mass - whole) * ordered[whole] if mass > whole else 0.0)
    return total / mass


def third_term_by_matrix(values: list[float], rho: float = 0.6) -> float:
    """sqrt(s' C s) with pairwise correlation rho squared: the MAR33.17 third term written as a quadratic form."""
    s = np.array(values)
    corr = np.full((s.size, s.size), rho * rho)
    np.fill_diagonal(corr, 1.0)
    return math.sqrt(float(s @ corr @ s))


# ---------------------------------------------------------------------------
# 1. The liquidity horizon floor (MAR33.16(1))
# ---------------------------------------------------------------------------


def section_1_horizon() -> None:
    print("1. NMRF liquidity horizon: the greater of the MAR33.12 horizon and 20 days")
    quoted = []
    for lh in es.LIQUIDITY_HORIZONS:
        floored = nmrf.nmrf_liquidity_horizon(lh)
        scale = math.sqrt(floored / 10)
        quoted.append((floored, f"{scale:.3f}"))
        print(f"   horizon {lh:>3} -> {floored:>3} days, square-root scaling from 10 days {scale:.3f}")
        assert floored == max(lh, 20)
    assert quoted == [(20, "1.414"), (20, "1.414"), (40, "2.000"), (60, "2.449"), (120, "3.464")]
    print(f"   a 10-day factor that becomes non-modellable is scaled by {math.sqrt(2):.3f} instead of 1: +{100 * (math.sqrt(2) - 1):.1f}%")
    assert f"{100 * (math.sqrt(2) - 1):.1f}" == "41.4"


# ---------------------------------------------------------------------------
# 2. Direct calibration of one NMRF with a full stress-period history
# ---------------------------------------------------------------------------


def section_2_direct() -> None:
    print("2. Direct calibration: one NMRF with 250 stress-period 10-day returns (hypothetical)")
    rng = Lcg(1701)
    returns = [0.012 * rng.normal() * (2.5 if rng.uniform() < 0.08 else 1.0) for _ in range(250)]  # absolute spread moves
    sensitivity = -40_000.0  # P&L per unit move: a long credit position loses when the spread widens (USD thousand)
    pnl = [sensitivity * r for r in returns]
    lh = 60  # credit spread: corporate (HY)

    ses_basel = nmrf.stress_scenario_capital(pnl, lh)
    es_10d = -plain_tail_mean(pnl)
    assert close(ses_basel, es_10d * math.sqrt(60 / 10), 1e-9)
    print(f"   97.5% ES of the 10-day stress P&L {es_10d:,.1f}; x sqrt(60/10) = {ses_basel:,.1f} (engine nmrf.stress_scenario_capital)")
    assert (f"{es_10d:,.1f}", f"{ses_basel:,.1f}") == ("1,464.5", "3,587.3")

    losses = [-x for x in pnl]
    ucf = ssrm_eu.uncertainty_compensation_factor(250)
    eu_direct = ssrm_eu.direct_method(losses, lh)
    assert close(ucf, 0.95 + 1.0 / math.sqrt(248.5), 1e-15)
    assert close(eu_direct, es_10d * math.sqrt(6.0) * ucf, 1e-9)
    print(f"   EU direct method: the same ES x UCF({250}) = {ucf:.4f} -> {eu_direct:,.1f} (+{100 * (ucf - 1):.2f}%)")
    assert (f"{ucf:.4f}", f"{eu_direct:,.1f}", f"{100 * (ucf - 1):.2f}") == ("1.0134", "3,635.5", "1.34")

    # The fallback of MAR33.16(3): maximum possible loss.
    max_loss = nmrf.stress_scenario_capital(pnl, lh, max_possible_loss=25_000.0)
    print(
        f"   if no scenario is acceptable to the supervisor: maximum possible loss, here {max_loss:,.0f} ({max_loss / ses_basel:.1f} times)"
    )
    assert max_loss == 25_000.0 and f"{max_loss / ses_basel:.1f}" == "7.0"


# ---------------------------------------------------------------------------
# 3. The EU stepwise methods on sparse data
# ---------------------------------------------------------------------------


def section_3_stepwise() -> None:
    print("3. EU stepwise method (Delegated Regulation (EU) 2024/397)")
    quoted = [f"{ssrm_eu.uncertainty_compensation_factor(n):.4f}" for n in (6, 12, 30, 100, 200, 401, 1000)]
    print(f"   UCF = 0.95 + 1/sqrt(N - 1.5) for N = 6, 12, 30, 100, 200, 401, 1000: {quoted}")
    assert quoted == ["1.4214", "1.2586", "1.1373", "1.0508", "1.0210", "1.0000", "0.9816"]
    crossing = Fraction(1, 1) / Fraction(5, 100) ** 2 + Fraction(3, 2)
    print(f"   UCF equals 1 at N = {float(crossing)}")
    uplift_6 = 100 * (ssrm_eu.uncertainty_compensation_factor(6) - 1)
    print(f"   with 12 returns each half has 6: an uplift of {uplift_6:.1f}%")
    assert f"{uplift_6:.1f}" == "42.1"
    assert crossing == Fraction(803, 2)

    # Asymmetrical sigma method in the normal limit: half-normal mean plus three half-normal standard deviations.
    half_mean, half_sd = math.sqrt(2.0 / math.pi), math.sqrt(1.0 - 2.0 / math.pi)
    sigma_limit = half_mean + ssrm_eu.SSRM_C_ES * half_sd
    normal_es = N01.pdf(N01.inv_cdf(0.975)) / 0.025
    print(f"   half-normal mean {half_mean:.4f} and standard deviation {half_sd:.4f}")
    assert (f"{half_mean:.4f}", f"{half_sd:.4f}") == ("0.7979", "0.6028")
    print(f"   normal returns, large sample: sigma-method shock {sigma_limit:.4f} sd against ES 97.5% of {normal_es:.4f} sd")
    print(f"   ratio {sigma_limit / normal_es:.3f} before the UCF, {0.95 * sigma_limit / normal_es:.3f} with the limiting UCF of 0.95")
    assert (f"{sigma_limit:.4f}", f"{normal_es:.4f}", f"{sigma_limit / normal_es:.3f}") == ("2.6063", "2.3378", "1.115")
    assert f"{0.95 * sigma_limit / normal_es:.3f}" == "1.059"
    # Independent check of the half-normal moments by quadrature.
    grid = 400_000
    xs = [(i + 0.5) * 10.0 / grid for i in range(grid)]
    w = [2.0 * N01.pdf(x) * 10.0 / grid for x in xs]
    m1 = sum(wi * x for wi, x in zip(w, xs, strict=True))
    m2 = sum(wi * x * x for wi, x in zip(w, xs, strict=True))
    assert close(m1, half_mean, 1e-8) and close(math.sqrt(m2 - m1 * m1), half_sd, 1e-8)

    # A sparse factor: 30 stress-period returns.
    rng = Lcg(1703)
    returns = [0.02 * rng.normal() for _ in range(30)]
    shocks = ssrm_eu.calibrated_shocks(returns)
    ordered = sorted(returns)
    median = 0.5 * (ordered[14] + ordered[15])
    lower, upper = ordered[:15], ordered[15:]
    assert all(x <= median for x in lower) and all(x > median for x in upper)

    def by_hand(subset: list[float], sign: float) -> float:
        mean = sum(subset) / 15
        sd = math.sqrt(sum((x - mean) ** 2 for x in subset) / 13.5)
        return (sign * mean + 3.0 * sd) * (0.95 + 1.0 / math.sqrt(13.5))

    assert shocks.method == "asymmetrical sigma" and (shocks.n_down, shocks.n_up) == (15, 15)
    assert close(shocks.down, by_hand(lower, -1.0), 1e-12) and close(shocks.up, by_hand(upper, 1.0), 1e-12)
    worst, best = -ordered[0], ordered[-1]
    print(
        f"   30 returns: calibrated shocks down {100 * shocks.down:.2f}%, up "
        f"{100 * shocks.up:.2f}% (largest observed {100 * worst:.2f}%, {100 * best:.2f}%)"
    )
    assert (f"{100 * shocks.down:.2f}", f"{100 * shocks.up:.2f}") == ("5.49", "6.48")
    assert (f"{100 * worst:.2f}", f"{100 * best:.2f}") == ("3.91", "4.67")
    print(f"   UCF for 15 returns in each half: {ssrm_eu.uncertainty_compensation_factor(15):.4f}")
    assert f"{ssrm_eu.uncertainty_compensation_factor(15):.4f}" == "1.2222"

    # A linear position and a short-option-like position on that factor.
    lh = 40

    def linear(shock: float) -> float:
        return 20_000.0 * shock  # loses when the factor rises

    def short_gamma(shock: float) -> float:
        return 5_000.0 * shock + 400_000.0 * shock * shock  # loss convex in the move

    quoted_rows = []
    for name, loss in (("linear", linear), ("short gamma", short_gamma)):
        scenario = ssrm_eu.stepwise_scenario(loss, shocks)
        rss = ssrm_eu.rescaled_stress_scenario(scenario.stress_loss, lh, scenario.kappa)
        grid_losses = {round(s / (shocks.up if s > 0 else shocks.down), 1): v for s, v in scenario.grid}
        assert close(scenario.stress_loss, max(loss(-0.8 * shocks.down), loss(-shocks.down), loss(0.8 * shocks.up), loss(shocks.up)), 1e-9)
        assert len(grid_losses) == 4
        l_in, l_0, l_out = loss(0.8 * shocks.up), loss(shocks.up), loss(1.2 * shocks.up)
        kappa_hand = min(max(0.9, 1.0 + (l_in - 2.0 * l_0 + l_out) / (2.0 * l_0) * 0.04 * 25.0), 5.0)
        assert close(scenario.kappa, kappa_hand, 1e-12) and close(scenario.shock, shocks.up, 1e-15)
        assert close(rss, math.sqrt(4.0) * scenario.stress_loss * kappa_hand, 1e-9)
        quoted_rows.append((f"{scenario.stress_loss:,.1f}", f"{scenario.kappa:.4f}", f"{rss:,.1f}"))
        print(
            f"   {name:<12} worst grid loss {scenario.stress_loss:>8,.1f} at the "
            f"upward shock, kappa {scenario.kappa:.4f}, RSS (LH 40) {rss:>8,.1f}"
        )
    assert quoted_rows == [("1,296.2", "1.0000", "2,592.3"), ("2,004.1", "1.0335", "4,142.5")]

    # Fallback from a standardised risk weight: a 3-year rate in an unspecified currency (LH 20).
    rw = sa_params.GIRR_RW[3.0]
    fallback = ssrm_eu.fallback_shock_from_risk_weight(rw, 20)
    by_fraction = Fraction(12, 1000) * Fraction(115, 100)
    assert close(fallback, float(by_fraction) / math.sqrt(2.0), 1e-15)
    print(f"   fewer than 12 returns, SA risk factor with weight {100 * rw:.1f}%: shock {1e4 * fallback:.1f} bp over 10 days")
    print(f"   after the sqrt(20/10) rescaling the loss corresponds to {1e4 * float(by_fraction):.0f} bp, 1.15 times the risk weight")
    assert f"{100 * rw:.1f}" == "1.2" and f"{1e4 * fallback:.1f}" == "97.6" and by_fraction == Fraction(138, 10000)
    similar = ssrm_eu.fallback_shock_from_similar_factor(shocks.up, 15)
    print(
        f"   fallback from a similar factor (the 30-return one): {100 * similar:.2f}%, "
        f"which is {similar / shocks.up:.3f} times its upward shock"
    )
    assert close(similar / shocks.up, 1.35 / (0.95 + 1.0 / math.sqrt(13.5)), 1e-12)
    assert (f"{100 * similar:.2f}", f"{similar / shocks.up:.3f}") == ("7.16", "1.105")


# ---------------------------------------------------------------------------
# 4. Aggregation (MAR33.17)
# ---------------------------------------------------------------------------


def section_4_aggregation() -> list[NmrfCharge]:
    print("4. Aggregation of a hypothetical NMRF inventory (USD thousand)")
    rng = Lcg(1704)
    charges = [
        NmrfCharge(f"issuer {i} idiosyncratic spread", NmrfKind.IDIOSYNCRATIC_CREDIT, round(40 + 160 * rng.uniform())) for i in range(40)
    ]
    charges += [NmrfCharge(f"stock {i} idiosyncratic", NmrfKind.IDIOSYNCRATIC_EQUITY, round(60 + 240 * rng.uniform())) for i in range(15)]
    charges += [NmrfCharge(f"other factor {i}", NmrfKind.OTHER, round(100 + 900 * rng.uniform())) for i in range(12)]
    result = nmrf.ses_aggregate(charges)
    credit = [c.ses for c in charges if c.kind is NmrfKind.IDIOSYNCRATIC_CREDIT]
    equity = [c.ses for c in charges if c.kind is NmrfKind.IDIOSYNCRATIC_EQUITY]
    other = [c.ses for c in charges if c.kind is NmrfKind.OTHER]
    term_i, term_j, term_k = float(np.linalg.norm(credit)), float(np.linalg.norm(equity)), third_term_by_matrix(other)
    assert close(result.idiosyncratic_credit, term_i, 1e-9) and close(result.idiosyncratic_equity, term_j, 1e-9)
    assert close(result.other, term_k, 1e-9) and close(result.total, term_i + term_j + term_k, 1e-9)
    print(
        f"   I: {len(credit)} idiosyncratic credit factors, sum {sum(credit):,.0f}, "
        f"aggregated {term_i:,.1f} ({100 * term_i / sum(credit):.1f}% of the sum)"
    )
    print(
        f"   J: {len(equity)} idiosyncratic equity factors, sum {sum(equity):,.0f}, "
        f"aggregated {term_j:,.1f} ({100 * term_j / sum(equity):.1f}% of the sum)"
    )
    print(
        f"   K: {len(other)} other factors, sum {sum(other):,.0f}, aggregated {term_k:,.1f} ({100 * term_k / sum(other):.1f}% of the sum)"
    )
    print(f"   SES = {term_i:,.1f} + {term_j:,.1f} + {term_k:,.1f} = {result.total:,.1f}")
    assert (f"{sum(credit):,.0f}", f"{term_i:,.1f}", f"{100 * term_i / sum(credit):.1f}") == ("4,459", "754.3", "16.9")
    assert (f"{sum(equity):,.0f}", f"{term_j:,.1f}", f"{100 * term_j / sum(equity):.1f}") == ("2,598", "728.0", "28.0")
    assert (f"{sum(other):,.0f}", f"{term_k:,.1f}", f"{100 * term_k / sum(other):.1f}") == ("5,366", "3,495.9", "65.1")
    assert f"{result.total:,.1f}" == "4,978.3"
    share_k = 100 * term_k / result.total
    print(f"   the 12 'other' factors are {100 * 12 / len(charges):.0f}% of the count and {share_k:.0f}% of the SES")
    assert (f"{100 * 12 / len(charges):.0f}", f"{share_k:.0f}") == ("18", "70")

    # Without the zero-correlation demonstration every factor goes through the third term.
    everything = [c.ses for c in charges]
    no_demo = nmrf.ses_aggregate_values([], [], everything).total
    assert close(no_demo, third_term_by_matrix(everything), 1e-9)
    print(f"   if the idiosyncratic factors had to go in K: SES {no_demo:,.1f}, {no_demo / result.total:.2f} times")
    assert (f"{no_demo:,.1f}", f"{no_demo / result.total:.2f}") == ("7,623.5", "1.53")
    # And if the three terms diversified against each other instead of adding.
    rss_of_terms = math.sqrt(term_i**2 + term_j**2 + term_k**2)
    print(f"   the three terms add linearly: {result.total:,.1f} against {rss_of_terms:,.1f} if they were combined in quadrature")
    assert f"{rss_of_terms:,.1f}" == "3,649.7"

    # The third term for n equal factors.
    print("   n equal 'other' factors of size 1: aggregate as a share of the simple sum (zero-correlation share in brackets)")
    quoted, quoted_zero = [], []
    for n in (1, 2, 5, 10, 50, 100, 1000):
        agg = nmrf.ses_aggregate_values([], [], [1.0] * n).other
        closed = math.sqrt(Fraction(9, 25) * n * n + Fraction(16, 25) * n)
        assert close(agg, closed, 1e-9)
        zero = nmrf.ses_aggregate_values([1.0] * n, [], []).idiosyncratic_credit
        assert close(zero, math.sqrt(n), 1e-12)  # the zero-correlation term against its closed form
        quoted.append(f"{100 * agg / n:.1f}")
        quoted_zero.append(f"{100 * zero / n:.1f}")
        print(f"   n = {n:>4}: {100 * agg / n:5.1f}%  ({100 * zero / n:5.1f}%)")
    assert quoted == ["100.0", "82.5", "69.9", "65.1", "61.1", "60.5", "60.1"]
    assert quoted_zero == ["100.0", "70.7", "44.7", "31.6", "14.1", "10.0", "3.2"]
    print(f"   limit: rho = {nmrf.SES_RHO}, an implied pairwise correlation of rho squared = {nmrf.SES_RHO**2:.2f}")
    pair = nmrf.ses_aggregate_values([], [], [10.0, 20.0]).other
    print(f"   two 'other' factors of 10 and 20: {pair:.1f} (simple sum 30, zero correlation {math.sqrt(500.0):.1f})")
    assert close(pair, math.sqrt(644.0), 1e-12) and (f"{pair:.1f}", f"{math.sqrt(500.0):.1f}") == ("25.4", "22.4")
    assert Fraction(6, 10) ** 2 == Fraction(36, 100)
    return charges


# ---------------------------------------------------------------------------
# 5. Why NMRF capital dominates
# ---------------------------------------------------------------------------


def section_5_why_large() -> None:
    print("5. The same risk inside the ES model and as NMRFs (Gaussian, hypothetical)")
    n, unit = 50, 1.0  # fifty uncorrelated factors, each with a stand-alone stressed ES of 1 at its liquidity horizon
    in_model = math.sqrt(n) * unit
    as_other = nmrf.ses_aggregate_values([], [], [unit] * n).other
    as_idio = nmrf.ses_aggregate_values([unit] * n, [], []).idiosyncratic_credit
    assert close(as_idio, in_model, 1e-12) and close(as_other, third_term_by_matrix([unit] * n), 1e-9)
    print(f"   50 uncorrelated factors, stand-alone ES 1 each: diversified ES {in_model:.2f}; with the 1.5 multiplier {1.5 * in_model:.2f}")
    print(
        f"   as 50 'other' NMRFs: {as_other:.2f}, which is {as_other / in_model:.2f} "
        f"times the ES and {as_other / (1.5 * in_model):.2f} times ES x 1.5"
    )
    assert (f"{in_model:.2f}", f"{1.5 * in_model:.2f}", f"{as_other:.2f}") == ("7.07", "10.61", "30.53")
    assert (f"{as_other / in_model:.2f}", f"{as_other / (1.5 * in_model):.2f}") == ("4.32", "2.88")

    # A hedged pair split by modellability.
    rho_xy, k = 0.95, es.normal_es(0.975)
    exposure = 100.0
    es_leg = k * exposure  # each leg alone, unit volatility
    es_net = k * exposure * math.sqrt(2.0 * (1.0 - rho_xy))
    split = es_leg + es_leg  # the modellable leg in the ES model, the non-modellable leg in SES, each unhedged
    basis_vol = math.sqrt(1.0 + 1.0 - 2.0 * rho_xy)
    decomposed = k * exposure * basis_vol  # footnote 3 of MAR31.13: X = Y + basis, the basis is the NMRF
    assert close(decomposed, es_net, 1e-12)
    # Independent route: variance of the net position from the covariance matrix.
    cov = np.array([[1.0, rho_xy], [rho_xy, 1.0]])
    pos = np.array([exposure, -exposure])
    assert close(es_net, k * math.sqrt(float(pos @ cov @ pos)), 1e-9)
    print(f"   long 100 of a non-modellable factor against short 100 of a modellable one, correlation {rho_xy}:")
    print(
        f"   true net ES {es_net:.1f}; split treatment {split:.1f} "
        f"({split / es_net:.1f} times); with the basis as the NMRF {decomposed:.1f}"
    )
    assert (f"{es_net:.1f}", f"{split:.1f}", f"{split / es_net:.1f}", f"{decomposed:.1f}") == ("73.9", "467.6", "6.3", "73.9")
    assert f"{basis_vol:.3f}" == "0.316"
    print(f"   each leg alone has an ES of {es_leg:.1f}")
    assert f"{es_leg:.1f}" == "233.8"

    # Bucket-level stress scenario for three curve points in one non-modellable bucket.
    deltas, shock = (100.0, -80.0, 30.0), 0.5
    per_factor = [abs(d) * shock for d in deltas]
    separate = nmrf.ses_aggregate_values([], [], per_factor).other
    bucket = abs(sum(deltas)) * shock
    assert close(separate, math.sqrt((0.6 * 105.0) ** 2 + 0.64 * (2500.0 + 1600.0 + 225.0)), 1e-12)
    print(f"   three points in one bucket, sensitivities {deltas}, shock {shock}: per-factor SES {per_factor}")
    print(f"   aggregated separately {separate:.1f}; one bucket-level parallel scenario {bucket:.1f} ({100 * bucket / separate:.0f}%)")
    assert (f"{separate:.1f}", f"{bucket:.1f}", f"{100 * bucket / separate:.0f}") == ("82.1", "25.0", "30")


# ---------------------------------------------------------------------------
# 6. Sourced figures and jurisdictional parameters
# ---------------------------------------------------------------------------


def section_6_sources() -> None:
    print("6. Sourced figures")
    modellable, nmrf_share, drc = Fraction("40.9"), Fraction("21.3"), Fraction("37.9")
    print(
        f"   BCBS March 2025 monitoring report, Group 1 banks: NMRF {float(nmrf_share)}% "
        f"of IMA capital, modellable {float(modellable)}%, DRC {float(drc)}%"
    )
    print(f"   NMRF / modellable = {float(nmrf_share / modellable):.2f}")
    assert f"{float(nmrf_share / modellable):.2f}" == "0.52"
    # US proposal (91 FR 14952): the type B parameter 0.36 and the alternatives the agencies ask about.
    for squared, rho in (
        (Fraction(36, 100), Fraction(6, 10)),
        (Fraction(16, 100), Fraction(4, 10)),
        (Fraction(625, 10000), Fraction(25, 100)),
    ):
        assert rho * rho == squared
        print(f"   US proposal parameter {float(squared)} is {float(rho)} squared")
    assert Fraction(36, 100) == Fraction(nmrf.SES_RHO).limit_denominator(100) ** 2
    print(
        f"   EU regulatory extreme scenario: a 99.95% loss over 10 days is {N01.inv_cdf(0.9995):.2f} "
        f"sd for a normal factor, against {N01.pdf(N01.inv_cdf(0.975)) / 0.025:.2f} sd for the ES"
    )
    assert f"{N01.inv_cdf(0.9995):.2f}" == "3.29"
    constants = (ssrm_eu.SSRM_C_ES, ssrm_eu.SSRM_KAPPA_MIN, ssrm_eu.SSRM_KAPPA_MAX, ssrm_eu.SSRM_DEFAULT_TAIL_PARAMETER, ssrm_eu.SSRM_RHO)
    print(f"   EU constants: C_ES, kappa floor, kappa cap, default tail parameter, rho = {constants}")
    assert constants == (3.0, 0.9, 5.0, 1.04, 0.6)
    assert (ssrm_eu.SSRM_MIN_OBS_HISTORICAL, ssrm_eu.SSRM_MIN_OBS_SIGMA) == (200, 12)


def main() -> None:
    section_1_horizon()
    section_2_direct()
    section_3_stepwise()
    section_4_aggregation()
    section_5_why_large()
    section_6_sources()
    print("All note 17 numbers asserted.")


if __name__ == "__main__":
    main()
