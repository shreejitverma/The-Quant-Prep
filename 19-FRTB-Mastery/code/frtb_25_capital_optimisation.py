"""Numbers for note 25, Capital Optimisation and Desk Strategy.

Prints and asserts every number the note quotes.
The standardised examples run on `frtb_engine.sa` and are checked against the MAR21 formulas typed
out again for two or three risk factors; the model-side examples run on `frtb_engine.ima` and are
checked against plain arithmetic, closed forms and brute-force counting.
All positions, desks and model outputs are hypothetical.

Run: python 19-FRTB-Mastery/code/frtb_25_capital_optimisation.py
"""

from __future__ import annotations

import math
import sys
from datetime import date, timedelta
from fractions import Fraction
from pathlib import Path
from statistics import NormalDist

sys.path.insert(0, str(Path(__file__).resolve().parent))

from frtb_engine import crif  # noqa: E402
from frtb_engine.core import RiskClass, RiskMeasure, Scenario, Sensitivity  # noqa: E402
from frtb_engine.ima import capital as cap  # noqa: E402
from frtb_engine.ima import es, nmrf, pla, rfet  # noqa: E402
from frtb_engine.sa.capital import standardised_capital  # noqa: E402
from frtb_engine.sa.rrao import EXOTIC, OTHER, RraoPosition, rrao_capital  # noqa: E402
from frtb_engine.sa.sbm import SbmConfig, sbm_capital  # noqa: E402

N01 = NormalDist()
CONFIG = SbmConfig(reporting_currency="USD", girr_sqrt2=True, fx_sqrt2=True)
CRIF_PATH = Path(__file__).resolve().parent / "data" / "frtb_sample_crif.csv"
D, C = RiskMeasure.DELTA, RiskMeasure.CURVATURE
SCENARIOS = (Scenario.MEDIUM, Scenario.HIGH, Scenario.LOW)


def close(a: float, b: float, tol: float = 1e-6) -> bool:
    return abs(a - b) <= tol


def money(x: float) -> str:
    return f"{x:,.0f}"


def high(rho: float) -> float:
    """MAR21.6(2): multiplied by 1.25 and capped at 100%."""
    return min(1.25 * rho, 1.0)


def low(rho: float) -> float:
    """MAR21.6(3): max(2 rho - 100%, 75% x rho)."""
    return max(2.0 * rho - 1.0, 0.75 * rho)


def two_factor(ws1: float, ws2: float, rho: float) -> float:
    """sqrt(WS1^2 + WS2^2 + 2 rho WS1 WS2), floored at zero (MAR21.4(4))."""
    return math.sqrt(max(ws1 * ws1 + ws2 * ws2 + 2.0 * rho * ws1 * ws2, 0.0))


def by_scenario(sens: list[Sensitivity], risk_class: RiskClass, measure: RiskMeasure) -> dict[Scenario, float]:
    result = sbm_capital(sens, CONFIG)
    return {s: result.scenario(s).capital(risk_class, measure) for s in SCENARIOS}


# ---------------------------------------------------------------------------
# 1. Which number the model has to beat
# ---------------------------------------------------------------------------


def section_1_marginal_sa() -> None:
    print("1. Standalone against marginal standardised capital, sample five-desk bank (USD)")
    portfolio = crif.read_crif(CRIF_PATH, CONFIG)
    sa_all = standardised_capital(portfolio, CONFIG).capital
    assert money(sa_all) == "101,433,603"  # asserted independently by the capstone script
    quoted = {
        "COMM": ("8,232,666", "8,232,666", "100.0"),
        "CREDIT": ("27,055,392", "26,262,015", "97.1"),
        "EQD": ("25,793,557", "25,654,889", "99.5"),
        "FXO": ("15,733,068", "15,312,699", "97.3"),
        "RATES": ("25,832,668", "24,757,590", "95.8"),
    }
    total_marginal = 0.0
    for desk in portfolio.desks:
        standalone = standardised_capital(portfolio.for_desks([desk]), CONFIG).capital
        rest = standardised_capital(portfolio.for_desks([d for d in portfolio.desks if d != desk]), CONFIG).capital
        marginal = sa_all - rest
        total_marginal += marginal
        print(f"   {desk:<7} standalone {money(standalone):>11}  marginal {money(marginal):>11}  ratio {100 * marginal / standalone:.1f}%")
        assert (money(standalone), money(marginal), f"{100 * marginal / standalone:.1f}") == quoted[desk], desk
        # The MAR33.43 sum falls only if the model number is below the marginal figure.
        model = 0.97 * standalone
        acr = cap.aggregate_capital(c_a=model, drc=0.0, surcharge=0.0, c_u=rest, sa_all_desks=sa_all, sa_ga=standalone).acr_total
        assert (acr < sa_all) == (model < marginal)
    print(f"   sum of marginals {money(total_marginal)} against SA all desks {money(sa_all)}")
    assert money(total_marginal) == "100,219,858" and total_marginal < sa_all
    rates_alone = standardised_capital(portfolio.for_desks(["RATES"]), CONFIG).capital
    rates_marginal = sa_all - standardised_capital(portfolio.for_desks(["COMM", "CREDIT", "EQD", "FXO"]), CONFIG).capital
    given_up = 100 * (1 - rates_marginal / rates_alone)
    print(f"   RATES: marginal {rates_marginal / 1e6:.2f}m, {given_up:.1f}% below standalone; CREDIT marginal {26262015 / 1e6:.2f}m")
    assert (f"{rates_marginal / 1e6:.2f}", f"{given_up:.1f}", f"{26262015 / 1e6:.2f}") == ("24.76", "4.2", "26.26")

    print("   desk-level economics (USD million, hypothetical model outputs):")
    cases = {
        "liquid rates desk": (9.0, 0.5, 1.0, 24.757590),
        "credit desk with many NMRFs": (8.0, 9.0, 2.5, 26.262014),
    }
    quoted_cases = {"liquid rates desk": ("15.00", "60.6"), "credit desk with many NMRFs": ("23.50", "89.5")}
    for name, (imcc, ses, drc, marginal_sa) in cases.items():
        model = 1.5 * imcc + ses + drc
        print(f"     {name}: 1.5 x {imcc} + {ses} + {drc} = {model:.2f}, {100 * model / marginal_sa:.1f}% of marginal SA")
        assert (f"{model:.2f}", f"{100 * model / marginal_sa:.1f}") == quoted_cases[name]
    best_saving = 100 - 100 * 23.5 / 26.262014
    assert f"{best_saving:.1f}" == "10.5"
    amber_red = 2.0 * 8.0 + 9.0 + 2.5
    print(f"     the credit desk at a multiplier of 2.0: {amber_red:.2f}, above its marginal SA of 26.26")
    assert f"{amber_red:.2f}" == "27.50" and amber_red > 26.262014


# ---------------------------------------------------------------------------
# 2. Hedging under the sensitivities-based method
# ---------------------------------------------------------------------------


def section_2_hedging() -> None:
    print("2. What a hedge is worth under SbM (weighted sensitivity of the position = 100)")
    rw_usd = 0.011 / math.sqrt(2.0)  # MAR21.42 Table 1 at 5 and 10 years, with the MAR21.44 election
    s = 100.0 / rw_usd

    def girr(trade: str, ccy: str, tenor: str, curve: str, amount: float) -> Sensitivity:
        return Sensitivity("HEDGE", trade, RiskClass.GIRR, D, ccy, ccy, tenor, curve, amount)

    position = [girr("P", "USD", "10", "OIS", s)]
    base = by_scenario(position, RiskClass.GIRR, D)
    assert all(close(v, 100.0, 1e-9) for v in base.values())

    rho_tenor = max(math.exp(-0.03 * abs(10.0 - 5.0) / min(10.0, 5.0)), 0.40)  # MAR21.46 footnote
    hedges = {
        "same tenor, same curve": ([girr("H", "USD", "10", "OIS", -s)], None),
        "same tenor, other curve (99.9%)": ([girr("H", "USD", "10", "SOFR3M", -s)], 0.999),
        "5-year hedge, same curve": ([girr("H", "USD", "5", "OIS", -s)], rho_tenor),
        "5-year hedge, other curve": ([girr("H", "USD", "5", "SOFR3M", -s)], rho_tenor * 0.999),
    }
    quoted = {
        "same tenor, same curve": ("0.0", "0.0", "0.0"),
        "same tenor, other curve (99.9%)": ("4.5", "0.0", "6.3"),
        "5-year hedge, same curve": ("24.3", "0.0", "34.4"),
        "5-year hedge, other curve": ("24.7", "0.0", "34.9"),
    }
    print("   hedge                               medium   high   low    (residual, % of the unhedged requirement)")
    for name, (hedge, rho) in hedges.items():
        got = by_scenario(position + hedge, RiskClass.GIRR, D)
        if rho is None:
            oracle = {sc: 0.0 for sc in SCENARIOS}
        else:
            oracle = {
                Scenario.MEDIUM: two_factor(100, -100, rho),
                Scenario.HIGH: two_factor(100, -100, high(rho)),
                Scenario.LOW: two_factor(100, -100, low(rho)),
            }
        for sc in SCENARIOS:
            assert close(got[sc], oracle[sc], 1e-6), (name, sc, got[sc], oracle[sc])
        print(f"   {name:<34}  {got[Scenario.MEDIUM]:5.1f}   {got[Scenario.HIGH]:5.1f}  {got[Scenario.LOW]:5.1f}")
        assert tuple(f"{got[sc]:.1f}" for sc in SCENARIOS) == quoted[name], name
    print(f"   5y-10y correlation exp(-3% x 5 / 5) = {rho_tenor:.4f}; low-scenario value {low(rho_tenor):.4f}")
    assert (f"{rho_tenor:.4f}", f"{low(rho_tenor):.4f}") == ("0.9704", "0.9409")
    assert f"{100 * low(0.999):.2f}" == "99.80" and close(2 * (1 - low(0.999)), 2 * 0.002, 1e-12)
    assert f"{100 * low(0.5):.1f}" == "37.5"

    # A proxy hedge in another currency: another bucket, gamma = 50% (MAR21.50).
    rw_eur = rw_usd
    cross = position + [girr("H", "EUR", "10", "ESTR", -100.0 / rw_eur)]
    got = by_scenario(cross, RiskClass.GIRR, D)
    oracle = {
        Scenario.MEDIUM: two_factor(100, -100, 0.5),
        Scenario.HIGH: two_factor(100, -100, high(0.5)),
        Scenario.LOW: two_factor(100, -100, low(0.5)),
    }
    for sc in SCENARIOS:
        assert close(got[sc], oracle[sc], 1e-6)
    print(
        f"   EUR 10-year hedge of the USD position: medium {got[Scenario.MEDIUM]:.1f}, high "
        f"{got[Scenario.HIGH]:.1f}, low {got[Scenario.LOW]:.1f}"
    )
    assert tuple(f"{got[sc]:.1f}" for sc in SCENARIOS) == ("100.0", "86.6", "111.8")
    assert low(0.5) == 0.375 and high(0.5) == 0.625

    # Equity: a single name hedged with an index, equal and opposite market value.
    def eq(trade: str, bucket: str, name: str, amount: float) -> Sensitivity:
        return Sensitivity("HEDGE", trade, RiskClass.EQUITY, D, bucket, name, "", "SPOT", amount)

    name_only = by_scenario([eq("P", "8", "BIGCAP", 100.0)], RiskClass.EQUITY, D)
    hedged = by_scenario([eq("P", "8", "BIGCAP", 100.0), eq("H", "12", "INDEX", -100.0)], RiskClass.EQUITY, D)
    oracle = {sc: two_factor(50.0, -15.0, g) for sc, g in ((Scenario.MEDIUM, 0.45), (Scenario.HIGH, high(0.45)), (Scenario.LOW, low(0.45)))}
    for sc in SCENARIOS:
        assert close(hedged[sc], oracle[sc], 1e-9) and close(name_only[sc], 50.0, 1e-9)
    worst = max(hedged.values())
    print("   equity: long 100 of a bucket 8 name (RW 50%) = 50.0; short 100 of a bucket 12 index (RW 15%) against it:")
    print(
        f"     medium {hedged[Scenario.MEDIUM]:.1f}, high {hedged[Scenario.HIGH]:.1f}, low "
        f"{hedged[Scenario.LOW]:.1f}: a {100 * (1 - worst / 50.0):.1f}% reduction"
    )
    assert tuple(f"{hedged[sc]:.1f}" for sc in SCENARIOS) == ("45.3", "43.4", "47.1") and f"{100 * (1 - worst / 50.0):.1f}" == "5.8"
    # Hedge ratio that minimises the low-scenario requirement: WS_h = -gamma x WS_p.
    best_ws = low(0.45) * 50.0
    best = two_factor(50.0, -best_ws, low(0.45))
    best_engine = max(by_scenario([eq("P", "8", "BIGCAP", 100.0), eq("H", "12", "INDEX", -best_ws / 0.15)], RiskClass.EQUITY, D).values())
    print(f"     capital-minimising index short: {best_ws / 0.15:.1f} of market value, requirement {best_engine:.1f}")
    assert close(best, 50.0 * math.sqrt(1 - low(0.45) ** 2), 1e-9) and (f"{best_ws / 0.15:.1f}", f"{best_engine:.1f}") == ("112.5", "47.1")
    brute = min(max(two_factor(50.0, -0.15 * h, g) for g in (0.45, high(0.45), low(0.45))) for h in [i / 10.0 for i in range(0, 4001)])
    best_overall = max(by_scenario([eq("P", "8", "BIGCAP", 100.0), eq("H", "12", "INDEX", -150.0)], RiskClass.EQUITY, D).values())
    print(f"     smallest worst-scenario requirement over all hedge sizes: {brute:.1f} (at a short of 150.0: {best_overall:.1f})")
    assert f"{brute:.1f}" == "47.1" and f"{best_overall:.1f}" == "47.4" and close(brute, best, 1e-9)


# ---------------------------------------------------------------------------
# 3. Curvature
# ---------------------------------------------------------------------------


def section_3_curvature() -> None:
    print("3. Curvature: what offsets and what does not (equity bucket 8, name correlation 25% squared)")

    def cvr(trade: str, name: str, up: float, down: float, bucket: str = "8") -> Sensitivity:
        return Sensitivity("VOL", trade, RiskClass.EQUITY, C, bucket, name, "", "", 0.0, up, down)

    rho2 = 0.25**2
    short_gamma = [cvr("S", "AAA", 8.0, 10.0)]
    cases = {
        "short options on AAA alone": short_gamma,
        "plus long options on AAA (CVR -6, -7)": short_gamma + [cvr("L", "AAA", -6.0, -7.0)],
        "plus long options on BBB (CVR -6, -7)": short_gamma + [cvr("L", "BBB", -6.0, -7.0)],
        "long options on AAA and BBB only": [cvr("L1", "AAA", -6.0, -7.0), cvr("L2", "BBB", -4.0, -5.0)],
        "short options on AAA and BBB": short_gamma + [cvr("S2", "BBB", 8.0, 10.0)],
    }
    oracles = {
        "short options on AAA alone": 10.0,
        "plus long options on AAA (CVR -6, -7)": 3.0,  # same risk factor: CVRs net before the floor
        "plus long options on BBB (CVR -6, -7)": math.sqrt(10.0**2 + 2 * rho2 * 10.0 * (-7.0)),
        "long options on AAA and BBB only": 0.0,  # negative CVRs are floored and psi removes their cross term
        "short options on AAA and BBB": math.sqrt(2 * 10.0**2 + 2 * rho2 * 100.0),
    }
    quoted = {
        "short options on AAA alone": "10.00",
        "plus long options on AAA (CVR -6, -7)": "3.00",
        "plus long options on BBB (CVR -6, -7)": "9.55",
        "long options on AAA and BBB only": "0.00",
        "short options on AAA and BBB": "14.58",
    }
    for name, sens in cases.items():
        got = by_scenario(sens, RiskClass.EQUITY, C)[Scenario.MEDIUM]
        print(f"   {name:<40} {got:.2f}")
        assert close(got, oracles[name], 1e-9) and f"{got:.2f}" == quoted[name], (name, got)
    offset_same = 1 - 3.0 / 10.0
    offset_other = 1 - oracles["plus long options on BBB (CVR -6, -7)"] / 10.0
    print(
        f"   the same long gamma removes {100 * offset_same:.0f}% on the same name and "
        f"{100 * offset_other:.1f}% on another name of the bucket"
    )
    assert f"{100 * offset_same:.0f}" == "70" and f"{100 * offset_other:.1f}" == "4.5"
    assert rho2 == 0.0625
    print(f"   two equal short positions with zero correlation would give {math.sqrt(200.0):.2f}")
    assert f"{math.sqrt(200.0):.2f}" == "14.14"


# ---------------------------------------------------------------------------
# 4. The residual risk add-on
# ---------------------------------------------------------------------------


def section_4_rrao() -> None:
    print("4. RRAO on gross notional (MAR23.8), USD")
    book = [
        RraoPosition("EXO", "LONGEVITY", EXOTIC, 500e6),
        RraoPosition("EXO", "BARRIER", OTHER, 2_000e6),
        RraoPosition("EXO", "BARRIER-HEDGE", OTHER, 2_000e6),
        RraoPosition("EXO", "LISTED-DIGITAL", OTHER, 300e6, listed_or_clearable=True),
        RraoPosition("EXO", "CLIENT-TRS", OTHER, 400e6, back_to_back=True),
        RraoPosition("EXO", "STREET-TRS", OTHER, 400e6, back_to_back=True),
    ]
    result = rrao_capital(book)
    by_hand = Fraction(1, 100) * 500_000_000 + Fraction(1, 1000) * (2_000_000_000 + 2_000_000_000)
    print(f"   1.0% x 500m + 0.1% x (2,000m + 2,000m) = {money(result.capital)}; listed and back-to-back lines carry nothing")
    assert result.capital == float(by_hand) == 9_000_000.0
    assert sum(1 for line in result.lines if line.excluded) == 3
    assert [money(line.add_on) for line in result.lines] == ["5,000,000", "2,000,000", "2,000,000", "0", "0", "0"]
    # The barrier and its non-identical hedge both pay: there is no netting.
    barrier_pair = rrao_capital(book[1:3]).capital
    print(
        f"   a barrier option and its non-matching hedge: {money(barrier_pair)}, twice the unhedged "
        f"{money(rrao_capital(book[1:2]).capital)}"
    )
    assert barrier_pair == 4_000_000.0 and rrao_capital(book[1:2]).capital == 2_000_000.0
    print(f"   as RWA: {money(12.5 * result.capital)}; per 1bn of exotic-underlying notional: {money(12.5 * 0.01 * 1e9)}")
    assert 12.5 * result.capital == 112_500_000.0 and 12.5 * 0.01 * 1e9 == 125_000_000.0


# ---------------------------------------------------------------------------
# 5. Non-modellable risk factors
# ---------------------------------------------------------------------------


def brute_rfet(days: list[date], assessment: date) -> tuple[int, int]:
    """(observations in the 365 days to the assessment date, fewest in any 90-day window), by direct counting."""
    start = assessment - timedelta(days=364)
    inside = sorted({d for d in days if start <= d <= assessment})
    fewest = len(inside)
    first = start
    while first + timedelta(days=89) <= assessment:
        last = first + timedelta(days=89)
        fewest = min(fewest, sum(1 for d in inside if first <= d <= last))
        first += timedelta(days=1)
    return len(inside), fewest


def section_5_nmrf() -> None:
    print("5. NMRF capital: aggregation and eligibility")
    twenty = [1.0] * 20
    all_other = nmrf.ses_aggregate_values([], [], twenty).total
    oracle = math.sqrt((0.6 * 20) ** 2 + (1 - 0.36) * 20)
    print(f"   20 NMRFs of 1.0 each in the rho = 0.6 term: {all_other:.2f} (simple sum 20, zero correlation {math.sqrt(20):.2f})")
    assert close(all_other, oracle, 1e-12) and f"{all_other:.2f}" == "12.52" and f"{math.sqrt(20):.2f}" == "4.47"
    half = nmrf.ses_aggregate_values([], [], [1.0] * 10).total
    print(f"   10 of them made modellable: {half:.2f}, a fall of {100 * (1 - half / all_other):.1f}% for half the factors")
    assert close(half, math.sqrt(36 + 6.4), 1e-12) and (f"{half:.2f}", f"{100 * (1 - half / all_other):.1f}") == ("6.51", "48.0")
    idio = nmrf.ses_aggregate_values([1.0] * 10, [], [1.0] * 10)
    print(f"   10 shown to be idiosyncratic credit instead: {idio.idiosyncratic_credit:.2f} + {idio.other:.2f} = {idio.total:.2f}")
    assert close(idio.total, math.sqrt(10) + math.sqrt(42.4), 1e-12) and f"{idio.total:.2f}" == "9.67"
    limit = 0.6  # for many equal factors the rho term tends to rho x the simple sum
    big = nmrf.ses_aggregate_values([], [], [1.0] * 2000).total / 2000
    print(f"   per factor, the rho term tends to {limit} of the standalone charge (2,000 factors: {big:.4f})")
    assert close(big, math.sqrt(0.36 + 0.64 / 2000), 1e-12) and f"{big:.4f}" == "0.6003"

    # One large NMRF dominates: SES is driven by concentration as much as by count.
    skewed = nmrf.ses_aggregate_values([], [], [11.0] + [1.0] * 9).total
    print(f"   same simple sum of 20 as one charge of 11 and nine of 1: {skewed:.2f}")
    assert close(skewed, math.sqrt(144 + 0.64 * (121 + 9)), 1e-12) and f"{skewed:.2f}" == "15.07"

    # Eligibility: one observation every 16 days fails on count; a second source fills the gap.
    assessment = date(2026, 9, 30)
    own = [assessment - timedelta(days=16 * i) for i in range(23)]
    result = rfet.rfet(own, assessment)
    count, fewest = brute_rfet(own, assessment)
    print(
        f"   own trades every 16 days: {result.observation_days} observations, fewest in 90 days "
        f"{result.min_obs_in_90_days}: modellable {result.modellable}"
    )
    assert (result.observation_days, result.min_obs_in_90_days) == (count, fewest) == (23, 5) and not result.modellable
    pooled = own + [assessment - timedelta(days=40 + 100 * i) for i in range(3)]  # day 240 coincides with an own trade
    result2 = rfet.rfet(pooled, assessment)
    count2, fewest2 = brute_rfet(pooled, assessment)
    print(
        f"   with three vendor-pooled prices: {result2.observation_days} observations, fewest in 90 days "
        f"{result2.min_obs_in_90_days}: modellable {result2.modellable}"
    )
    assert (result2.observation_days, result2.min_obs_in_90_days) == (count2, fewest2) == (25, 5) and result2.modellable
    # Clustered prices fail the 90-day condition whatever the count.
    clustered = [assessment - timedelta(days=i) for i in range(30)] + [assessment - timedelta(days=200 + i) for i in range(10)]
    result3 = rfet.rfet(clustered, assessment)
    count3, fewest3 = brute_rfet(clustered, assessment)
    print(f"   40 observations in two clusters: fewest in 90 days {result3.min_obs_in_90_days}: modellable {result3.modellable}")
    assert (result3.observation_days, result3.min_obs_in_90_days) == (count3, fewest3) == (40, 0) and not result3.modellable

    # Liquidity horizon of the stress scenario: at least 20 days (MAR33.16).
    assert nmrf.nmrf_liquidity_horizon(10) == 20 and nmrf.nmrf_liquidity_horizon(60) == 60
    # EU Article 495j relief: horizon = 250 / number of verifiable prices, rounded up to a regulatory horizon.
    relief = {n: es.next_liquidity_horizon(250.0 / n) for n in (5, 12)}
    print(f"   Article 495j: 5 prices -> 250 / 5 = {250 / 5:.0f} -> {relief[5]} days; 12 prices -> {250 / 12:.1f} -> {relief[12]} days")
    assert relief == {5: 60, 12: 40} and f"{250 / 12:.1f}" == "20.8"
    assert [h for h in (10, 20, 40, 60, 120) if h >= 250 / 5][0] == 60 and [h for h in (10, 20, 40, 60, 120) if h >= 250 / 12][0] == 40
    print(f"   a 10-day factor that turns non-modellable is stressed over 20 days: sqrt(2) = {math.sqrt(2):.3f} on horizon alone")


# ---------------------------------------------------------------------------
# 6. Desk structure and the PLA test
# ---------------------------------------------------------------------------


def section_6_desk_structure() -> None:
    print("6. Desk structure")
    # Two desks from note 19: A models 900 and omits 120; B models 600 and omits 470 (daily volatilities, independent).
    rho_a = 900.0 / math.hypot(900.0, 120.0)
    rho_b = 600.0 / math.hypot(600.0, 470.0)
    rho_merged = math.hypot(900.0, 600.0) / math.sqrt(900.0**2 + 600.0**2 + 120.0**2 + 470.0**2)
    spearman = {name: pla.spearman_from_pearson(r) for name, r in (("A", rho_a), ("B", rho_b), ("A+B", rho_merged))}
    print(f"   population Spearman: desk A {spearman['A']:.3f}, desk B {spearman['B']:.3f}, one merged desk {spearman['A+B']:.3f}")
    assert tuple(f"{v:.3f}" for v in spearman.values()) == ("0.990", "0.773", "0.905")
    missing_share = (120.0**2 + 470.0**2) / (900.0**2 + 600.0**2 + 120.0**2 + 470.0**2)
    print(f"   the merged desk still omits {100 * missing_share:.1f}% of its P&L variance; desk B alone omits {100 * (1 - rho_b**2):.1f}%")
    assert (f"{100 * missing_share:.1f}", f"{100 * (1 - rho_b**2):.1f}") == ("16.7", "38.0")
    assert close(1.0 - rho_merged**2, missing_share, 1e-12)

    # The surcharge weight k uses standalone SA_i, so where an amber book sits changes k.
    sa_small_amber = {"A": 40.0, "B": 25.0, "FX": 15.0, "EQ": 20.0}
    zones = {"A": cap.Zone.GREEN, "B": cap.Zone.AMBER, "FX": cap.Zone.GREEN, "EQ": cap.Zone.GREEN}
    k_split = cap.amber_surcharge(sa_small_amber, zones, 80.0, 50.0).k
    merged = {"AB": 62.0, "FX": 15.0, "EQ": 20.0}  # A and B as one desk: standalone SA 62 after netting
    k_merged_amber = cap.amber_surcharge(merged, {"AB": cap.Zone.AMBER, "FX": cap.Zone.GREEN, "EQ": cap.Zone.GREEN}, 80.0, 50.0).k
    print(f"   k with B a separate amber desk: {k_split:.3f}; with A and B merged and the merged desk amber: {k_merged_amber:.3f}")
    assert Fraction(k_split).limit_denominator(1000) == Fraction(1, 8) and close(k_merged_amber, 0.5 * 62 / 97, 1e-12)
    assert f"{k_merged_amber:.3f}" == "0.320"

    # A GIRR internal risk transfer desk is capitalised on its own (RBC25.25(3)).
    rw = 0.011 / math.sqrt(2.0)
    s = 100.0 / rw

    def girr(desk: str, trade: str, amount: float) -> Sensitivity:
        return Sensitivity(desk, trade, RiskClass.GIRR, D, "USD", "USD", "10", "OIS", amount)

    rates = [girr("RATES", "CLIENT", 0.6 * s)]
    irt_leg = [girr("IRT", "IRT-LEG", -s)]
    external = [girr("IRT", "EXTERNAL", 0.8 * s)]
    one_book = sbm_capital(rates + irt_leg + external, CONFIG).capital
    irt_alone = sbm_capital(irt_leg + external, CONFIG).capital
    rates_alone = sbm_capital(rates, CONFIG).capital
    print(
        f"   IRT desk alone {irt_alone:.1f} + rates desk {rates_alone:.1f} = {irt_alone + rates_alone:.1f}; as "
        f"one netting set {one_book:.1f}"
    )
    assert close(irt_alone, 20.0, 1e-9) and close(rates_alone, 60.0, 1e-9) and close(one_book, 40.0, 1e-9)
    assert close(irt_alone + rates_alone - one_book, 40.0, 1e-9)  # the netting lost by ring-fencing the IRT desk


def main() -> None:
    section_1_marginal_sa()
    section_2_hedging()
    section_3_curvature()
    section_4_rrao()
    section_5_nmrf()
    section_6_desk_structure()
    print("All note 25 numbers verified.")


if __name__ == "__main__":
    main()
