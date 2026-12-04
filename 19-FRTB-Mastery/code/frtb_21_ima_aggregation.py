"""Numbers for note 21, IMA Capital Aggregation and the SA Floor.

Builds the capital requirement of a hypothetical five-desk bank end to end with `frtb_engine`:
standardised capital per desk and per desk group from the sample CRIF file, desk eligibility from
simulated P&L, IMCC, SES, the multiplier, C_A, the default risk charge, the amber surcharge,
ACR_total and the output floor.
Every number the note quotes is printed and asserted against an independent route: the formulas
of MAR33 written out again in exact fractions or plain arithmetic, the figures already asserted by
the capstone script, and the worked table of RBC20.13.
The bank, its positions, its model outputs and its P&L are hypothetical.

Run: python 19-FRTB-Mastery/code/frtb_21_ima_aggregation.py
"""

from __future__ import annotations

import math
import sys
from fractions import Fraction
from pathlib import Path
from statistics import NormalDist

sys.path.insert(0, str(Path(__file__).resolve().parent))

from frtb_engine import crif  # noqa: E402
from frtb_engine.ima import backtest as bt  # noqa: E402
from frtb_engine.ima import capital as cap  # noqa: E402
from frtb_engine.ima import nmrf  # noqa: E402
from frtb_engine.ima.drc_ima import drc_capital_requirement  # noqa: E402
from frtb_engine.ima.types import BroadRiskClass, DeskRecord, Zone  # noqa: E402
from frtb_engine.sa.capital import standardised_by_desk, standardised_capital  # noqa: E402
from frtb_engine.sa.sbm import SbmConfig  # noqa: E402

N01 = NormalDist()
CONFIG = SbmConfig(reporting_currency="USD", girr_sqrt2=True, fx_sqrt2=True)
CRIF_PATH = Path(__file__).resolve().parent / "data" / "frtb_sample_crif.csv"
M = 1e6


def close(a: float, b: float, tol: float = 1e-6) -> bool:
    return abs(a - b) <= tol


def money(x: float) -> str:
    return f"{x:,.0f}"


class Lcg:
    """A 64-bit linear congruential generator, so the hypothetical data is identical on every machine."""

    def __init__(self, seed: int) -> None:
        self.state = seed

    def uniform(self) -> float:
        self.state = (6364136223846793005 * self.state + 1442695040888963407) % 2**64
        return ((self.state >> 11) + 0.5) / 2**53

    def normal(self) -> float:
        return N01.inv_cdf(self.uniform())


# ---------------------------------------------------------------------------
# 1. Standardised capital of every desk grouping the aggregation needs
# ---------------------------------------------------------------------------

NOMINATED = ("CREDIT", "EQD", "FXO", "RATES")  # nominated for the model (MAR30.4(2)); COMM is out of scope


def section_1_standardised() -> dict[str, float]:
    print("1. Standardised capital (USD), sample five-desk portfolio")
    portfolio = crif.read_crif(CRIF_PATH, CONFIG)
    assert portfolio.desks == ("COMM", "CREDIT", "EQD", "FXO", "RATES")
    by_desk = {d: r.capital for d, r in standardised_by_desk(portfolio, CONFIG).items()}
    sa_all = standardised_capital(portfolio, CONFIG).capital
    for desk, value in by_desk.items():
        print(f"   SA_{desk:<6} {money(value):>12}")
    print(f"   SA all desks {money(sa_all):>12}; sum of the desks {money(sum(by_desk.values())):>12}")
    # Independent route: the capstone script asserts these totals from its own re-aggregation of the CSV.
    assert money(sa_all) == "101,433,603" and money(sum(by_desk.values())) == "102,647,349"
    quoted = {"COMM": "8,232,666", "CREDIT": "27,055,392", "EQD": "25,793,557", "FXO": "15,733,068", "RATES": "25,832,668"}
    assert {d: money(v) for d, v in by_desk.items()} == quoted
    assert money(standardised_capital(portfolio.for_desks(["COMM", "CREDIT", "EQD"]), CONFIG).capital) == "61,363,315"

    def group(*desks: str) -> float:
        return standardised_capital(portfolio.for_desks(desks), CONFIG).capital

    out = {f"SA_{d}": v for d, v in by_desk.items()}
    out["SA_all"] = sa_all
    out["SA_GA"] = group("EQD", "FXO", "RATES")  # green and amber desks this quarter
    out["C_U"] = group("COMM", "CREDIT")  # out of scope plus the red desk
    out["SA_nominated"] = group(*NOMINATED)
    out["C_U_comm_only"] = group("COMM")
    out["SA_rates_out"] = group("COMM", "CREDIT", "EQD", "FXO")
    print(f"   SA_G,A (EQD, FXO, RATES as one portfolio) {money(out['SA_GA'])}; C_U (COMM and CREDIT as one portfolio) {money(out['C_U'])}")
    assert (money(out["SA_GA"]), money(out["C_U"])) == ("66,938,923", "35,288,057")
    lost = out["SA_GA"] + out["C_U"] - sa_all
    print(f"   SA_G,A + C_U exceeds SA all desks by {money(lost)}: netting between the two groups is not recognised")
    assert money(lost) == "793,377" and lost > 0
    standalone_sum = out["SA_EQD"] + out["SA_FXO"] + out["SA_RATES"]
    print(f"   sum of SA_i over EQD, FXO, RATES {money(standalone_sum)} against SA_G,A {money(out['SA_GA'])}")
    assert money(standalone_sum) == "67,359,292"
    return out


# ---------------------------------------------------------------------------
# 2. Desk eligibility this quarter
# ---------------------------------------------------------------------------


def desk_record(name: str, seed: int, vol: float, missing_vol: float, sa_capital: float) -> DeskRecord:
    """500 days of desk P&L: HPL = modelled + unmodelled part, APL = HPL + intraday, RTPL = modelled part."""
    gen = Lcg(seed)
    hpl, apl, rtpl = [], [], []
    for _ in range(500):
        modelled = vol * gen.normal()
        unmodelled = missing_vol * gen.normal()
        intraday = 0.1 * vol * gen.normal()
        rtpl.append(modelled)
        hpl.append(modelled + unmodelled)
        apl.append(modelled + unmodelled + intraday)
    return DeskRecord(name, hpl, apl, rtpl, bt.rolling_historical_var(hpl, 0.99), bt.rolling_historical_var(hpl, 0.975), sa_capital)


def section_2_desks(sa: dict[str, float]) -> tuple[dict[str, Zone], dict[str, DeskRecord]]:
    print("2. Desk-level tests on the four nominated desks (most recent 250 days)")
    specs = {  # name: (seed, daily volatility of the modelled P&L, of the unmodelled P&L), USD thousand
        "RATES": (101, 900.0, 150.0),
        "FXO": (202, 500.0, 120.0),
        "EQD": (303, 800.0, 610.0),
        "CREDIT": (404, 700.0, 900.0),
    }
    records = {name: desk_record(name, seed, vol, miss, sa[f"SA_{name}"]) for name, (seed, vol, miss) in specs.items()}
    quoted = {
        "RATES": ("0.980", "0.032", 4, 6, "green"),
        "FXO": ("0.960", "0.056", 4, 10, "green"),
        "EQD": ("0.782", "0.104", 5, 7, "amber"),
        "CREDIT": ("0.555", "0.132", 1, 6, "red"),
    }
    zones: dict[str, Zone] = {}
    for name, record in records.items():
        status = cap.desk_status(record)
        zones[name] = status.zone
        # Independent route for the zone: the thresholds typed out, on the engine's metrics.
        s, k = status.pla.spearman, status.pla.ks
        oracle = "green" if (s > 0.8 and k < 0.09) else "red" if (s < 0.7 or k > 0.12) else "amber"
        if status.backtest.exceptions_99 > 12 or status.backtest.exceptions_975 > 30:
            oracle = "red"
        assert status.zone.value == oracle
        # ... and for the exception counts: a plain loop over the last 250 days.
        hpl, apl, var99 = record.hpl[-250:], record.apl[-250:], record.var_99[-250:]
        plain = max(sum(1 for p, v in zip(hpl, var99, strict=True) if -p > v), sum(1 for p, v in zip(apl, var99, strict=True) if -p > v))
        assert plain == status.backtest.exceptions_99
        print(
            f"   {name:<7} Spearman {s:.3f}  KS {k:.3f}  exceptions {status.backtest.exceptions_99} at 99%, "
            f"{status.backtest.exceptions_975} at 97.5%  -> {status.zone.value}"
        )
        got = (f"{s:.3f}", f"{k:.3f}", status.backtest.exceptions_99, status.backtest.exceptions_975, status.zone.value)
        assert got == quoted[name], (name, got)
    assert [z.value for z in zones.values()] == ["green", "green", "amber", "red"]
    return zones, records


# ---------------------------------------------------------------------------
# 3. IMCC
# ---------------------------------------------------------------------------


def section_3_imcc() -> cap.ImccResult:
    print("3. IMCC on the most recent day (USD million; ES_R,S, ES_F,C, ES_R,C are hypothetical model outputs)")
    portfolio = cap.EsTriple(14.0, 9.0, 8.1)
    by_class = {
        BroadRiskClass.INTEREST_RATE: cap.EsTriple(8.0, 5.0, 4.6),
        BroadRiskClass.FX: cap.EsTriple(6.5, 4.2, 4.0),
        BroadRiskClass.EQUITY: cap.EsTriple(9.0, 6.0, 5.0),
        BroadRiskClass.CREDIT_SPREAD: cap.EsTriple(1.5, 1.0, 1.1),
    }
    result = cap.imcc_from_es(portfolio, by_class)
    # Independent route: exact fractions, with the ratio floored at 1 (MAR33.6).
    f = Fraction
    unconstrained = f(14) * max(f(1), f(90, 81))
    classes = [f(8) * max(f(1), f(50, 46)), f(65, 10) * max(f(1), f(42, 40)), f(9) * max(f(1), f(60, 50)), f(15, 10) * max(f(1), f(10, 11))]
    total = f(1, 2) * unconstrained + f(1, 2) * sum(classes)
    print(f"   IMCC(C) = 14.0 x max(1, 9.0 / 8.1) = {result.unconstrained:.3f}")
    names = ("interest rate", "FX", "equity", "credit spread")
    for name, value, exact in zip(names, result.by_class.values(), classes, strict=True):
        print(f"   IMCC(C_i) {name:<14} {value:.3f}")
        assert close(value, float(exact), 1e-12)
    print(f"   sum of IMCC(C_i) = {result.constrained:.3f}; IMCC = half of each = {result.total:.3f}")
    assert close(result.unconstrained, float(unconstrained), 1e-12) and close(result.total, float(total), 1e-12)
    assert (f"{result.unconstrained:.3f}", f"{result.constrained:.3f}", f"{result.total:.3f}") == ("15.556", "27.821", "21.688")
    assert [f"{float(c):.3f}" for c in classes] == ["8.696", "6.825", "10.800", "1.500"]
    assert classes[3] == f(3, 2)  # the credit spread ratio 1.0 / 1.1 is below 1 and is floored
    assert f"{float(f(10, 11)):.3f}" == "0.909"
    ratios = [f(90, 81), f(50, 46), f(42, 40), f(60, 50)]
    print("   scaling ratios used: " + ", ".join(f"{float(x):.3f}" for x in ratios) + ", 1 (floored)")
    assert [f"{float(x):.3f}" for x in ratios] == ["1.111", "1.087", "1.050", "1.200"]
    ratio = result.undiversified_ratio
    print(f"   undiversified ratio {ratio:.4f}; IMCC = IMCC(C) x (0.5 + 0.5 x ratio) = IMCC(C) x {0.5 + 0.5 * ratio:.4f} (MAR33.15 FAQ1)")
    assert close(cap.imcc_from_weekly_ratio(result.unconstrained, ratio), result.total, 1e-12)
    assert (f"{ratio:.4f}", f"{0.5 + 0.5 * ratio:.4f}") == ("1.7885", "1.3942")
    penalty = result.total / result.unconstrained - 1.0
    print(f"   the rho = 0.5 constraint adds {100 * penalty:.1f}% to the fully diversified IMCC(C)")
    assert f"{100 * penalty:.1f}" == "39.4"
    return result


# ---------------------------------------------------------------------------
# 4. SES, the multiplier, C_A and DRC
# ---------------------------------------------------------------------------


def section_4_modelled_capital(imcc_today: float, records: dict[str, DeskRecord]) -> tuple[float, float, float]:
    print("4. C_A and DRC (USD million)")
    # SES on the most recent day from three groups of NMRF charges (MAR33.17).
    equity_idio = [0.6, 0.5, 0.4, 0.4, 0.3]
    other = [1.2, 0.9, 0.7, 0.5]
    charges = [nmrf.NmrfCharge(f"EQ{i}", nmrf.NmrfKind.IDIOSYNCRATIC_EQUITY, v) for i, v in enumerate(equity_idio)]
    charges += [nmrf.NmrfCharge(f"K{i}", nmrf.NmrfKind.OTHER, v) for i, v in enumerate(other)]
    ses = nmrf.ses_aggregate(charges)
    term_j = math.sqrt(sum(v * v for v in equity_idio))
    term_k = math.sqrt(0.36 * sum(other) ** 2 + 0.64 * sum(v * v for v in other))
    print(f"   SES = {ses.idiosyncratic_equity:.3f} (idiosyncratic equity) + {ses.other:.3f} (other, rho 0.6) = {ses.total:.3f}")
    assert close(ses.idiosyncratic_equity, term_j, 1e-12) and close(ses.other, term_k, 1e-12)
    assert (f"{ses.idiosyncratic_equity:.3f}", f"{ses.other:.3f}", f"{ses.total:.3f}") == ("1.010", "2.415", "3.425")
    ses_today = ses.total
    assert close(sum(other), 3.3, 1e-12) and close(sum(v * v for v in other), 2.99, 1e-12)

    # Bank-wide backtesting over the green and amber desks (MAR32.5): 99% VaR against APL and HPL.
    in_model = ("RATES", "FXO", "EQD")
    hpl = [sum(float(records[d].hpl[t]) for d in in_model) for t in range(500)]
    apl = [sum(float(records[d].apl[t]) for d in in_model) for t in range(500)]
    var99 = bt.rolling_historical_var(hpl, 0.99)
    exceptions = bt.backtest_exceptions(apl[-250:], hpl[-250:], var99[-250:])
    plain = []
    for series in (apl, hpl):
        count = 0
        for t in range(250, 500):
            losses = sorted((-x for x in hpl[t - 250 : t]), reverse=True)
            count += -series[t] > losses[2]  # third worst of 250
        plain.append(count)
    assert exceptions == max(plain)
    zone = bt.bankwide_zone(exceptions)
    m_c = bt.multiplication_factor(exceptions)
    print(f"   bank-wide exceptions: APL {plain[0]}, HPL {plain[1]} -> {exceptions}: {zone.zone.value} zone, m_c = {m_c:.2f}")
    assert (plain, exceptions, zone.zone.value, f"{m_c:.2f}") == ([3, 2], 3, "green", "1.50")
    desk_sum = sum(cap.desk_status(records[d]).backtest.exceptions_99 for d in in_model)
    print(f"   (the three desks' own 99% exception counts add to {desk_sum}; the bank-wide count is not their sum)")
    assert desk_sum == 13

    # Sixty days of IMCC and SES ending today: a deterministic path that rises into the quarter end.
    imcc_series = [imcc_today * (0.86 + 0.14 * (t / 59.0) ** 2) for t in range(60)]
    ses_series = [ses_today * (0.95 + 0.05 * t / 59.0) for t in range(60)]
    assert close(imcc_series[-1], imcc_today, 1e-12) and close(ses_series[-1], ses_today, 1e-12)
    modelled = cap.modelled_capital(imcc_series, ses_series, m_c)
    imcc_avg = math.fsum(imcc_series) / 60.0
    ses_avg = math.fsum(ses_series) / 60.0
    averaged = m_c * imcc_avg + ses_avg
    latest = imcc_today + ses_today
    print(f"   IMCC_avg {imcc_avg:.3f}, SES_avg {ses_avg:.3f}: {m_c:.2f} x {imcc_avg:.3f} + {ses_avg:.3f} = {averaged:.3f}")
    print(f"   most recent: {imcc_today:.3f} + {ses_today:.3f} = {latest:.3f}; C_A = max = {modelled.value:.3f}")
    assert (
        close(modelled.averaged, averaged, 1e-9)
        and close(modelled.most_recent, latest, 1e-12)
        and close(modelled.value, max(averaged, latest), 1e-9)
    )
    assert (f"{imcc_avg:.3f}", f"{ses_avg:.3f}", f"{averaged:.3f}", f"{latest:.3f}") == ("19.672", "3.340", "32.848", "25.113")
    # Closed form of the average of 0.86 + 0.14 (t/59)^2 over t = 0..59: 0.86 + 0.14 x (59 x 119) / (6 x 59^2).
    assert close(imcc_avg / imcc_today, 0.86 + 0.14 * (59 * 60 * 119 / 6) / (60 * 59**2), 1e-12)
    for m, text in ((1.5, "32.848"), (1.7, "36.783"), (2.0, "42.685")):
        value = cap.modelled_capital(imcc_series, ses_series, m).value
        print(f"     C_A at m_c = {m}: {value:.3f}")
        assert f"{value:.3f}" == text and close(value, m * imcc_avg + ses_avg, 1e-9)
    spike = (m_c * imcc_avg + ses_avg - ses_today) / imcc_avg
    print(f"   the most recent day binds only if IMCC_t-1 exceeds {spike:.2f} x IMCC_avg")
    assert f"{spike:.2f}" == "1.50"
    red_zone_extra = 0.5 * imcc_avg
    print(f"   moving from 1.5 to 2.0 adds 0.5 x IMCC_avg = {red_zone_extra:.3f}")
    assert f"{red_zone_extra:.3f}" == "9.836"

    # Default risk: twelve weekly model measures (MAR33.22).
    weekly = [3.10, 3.05, 3.20, 3.15, 3.30, 3.25, 3.40, 3.35, 3.20, 3.10, 3.00, 2.95]
    drc = drc_capital_requirement(weekly)
    avg = sum(Fraction(str(w)) for w in weekly) / 12
    print(f"   DRC: latest {weekly[-1]:.2f}, 12-week average {float(avg):.4f} -> {drc:.4f}")
    assert close(drc, max(weekly[-1], float(avg)), 1e-12) and f"{drc:.4f}" == "3.1708"
    return modelled.value, drc, m_c


# ---------------------------------------------------------------------------
# 5. The surcharge and ACR_total
# ---------------------------------------------------------------------------


def acr_by_hand(ima_ga: float, surcharge: float, c_u: float, sa_all: float, sa_ga: float) -> float:
    """MAR33.43 typed out again."""
    first = ima_ga + surcharge + c_u
    if first > sa_all:
        first = sa_all
    second = ima_ga - sa_ga
    return first + (second if second > 0.0 else 0.0)


def section_5_aggregate(sa: dict[str, float], zones: dict[str, Zone], c_a_m: float, drc_m: float) -> cap.AggregateCapital:
    print("5. Surcharge and ACR_total (USD)")
    c_a, drc = c_a_m * M, drc_m * M
    ima_ga = c_a + drc
    sa_by_desk = {d: sa[f"SA_{d}"] for d in NOMINATED}
    surcharge = cap.amber_surcharge(sa_by_desk, zones, sa["SA_GA"], ima_ga)
    k_hand = 0.5 * sa["SA_EQD"] / (sa["SA_EQD"] + sa["SA_FXO"] + sa["SA_RATES"])
    print(f"   IMA_G,A = C_A + DRC = {money(c_a)} + {money(drc)} = {money(ima_ga)}")
    print(f"   k = 0.5 x {money(sa['SA_EQD'])} / {money(sa['SA_EQD'] + sa['SA_FXO'] + sa['SA_RATES'])} = {surcharge.k:.4f}")
    print(f"   surcharge = {surcharge.k:.4f} x ({money(sa['SA_GA'])} - {money(ima_ga)}) = {money(surcharge.amount)}")
    assert close(surcharge.k, k_hand, 1e-12) and close(surcharge.amount, k_hand * (sa["SA_GA"] - ima_ga), 1e-6)
    assert (money(ima_ga), f"{surcharge.k:.4f}", money(surcharge.amount)) == ("36,019,205", "0.1915", "5,919,966")
    result = cap.aggregate_capital(
        c_a=c_a, drc=drc, surcharge=surcharge.amount, c_u=sa["C_U"], sa_all_desks=sa["SA_all"], sa_ga=sa["SA_GA"]
    )
    sa_all, sa_ga = sa["SA_all"], sa["SA_GA"]
    hand = acr_by_hand(ima_ga, surcharge.amount, sa["C_U"], sa_all, sa_ga)
    print(f"   min({money(result.uncapped)} ; {money(sa_all)}) + max(0 ; {money(ima_ga)} - {money(sa_ga)}) = {money(result.acr_total)}")
    assert close(result.acr_total, hand, 1e-6) and not result.cap_binds and result.add_back == 0.0
    assert (money(result.uncapped), money(result.acr_total), money(result.rwa)) == ("77,227,229", "77,227,229", "965,340,363")
    print(f"   RWA = 12.5 x ACR_total = {money(result.rwa)}")
    saving = sa["SA_all"] - result.acr_total
    print(f"   against all desks on the standardised approach: {money(saving)} lower, {100 * saving / sa['SA_all']:.1f}%")
    assert (money(saving), f"{100 * saving / sa['SA_all']:.1f}") == ("24,206,374", "23.9")
    share = cap.ima_share(ima_ga + surcharge.amount, result.acr_total)
    print(f"   share of the requirement from model-eligible desks: {100 * share:.1f}% (MAR32.2 needs at least 10%)")
    assert cap.meets_min_ima_share(ima_ga + surcharge.amount, result.acr_total) and f"{100 * share:.1f}" == "54.3"
    parts = {"C_A": c_a, "DRC": drc, "surcharge": surcharge.amount, "C_U": sa["C_U"]}
    assert close(sum(parts.values()), result.acr_total, 1e-6)
    print("   composition: " + ", ".join(f"{name} {100 * v / result.acr_total:.1f}%" for name, v in parts.items()))
    assert [f"{100 * v / result.acr_total:.1f}" for v in parts.values()] == ["42.5", "4.1", "7.7", "45.7"]
    outside_model = (parts["surcharge"] + parts["C_U"]) / result.acr_total
    print(f"   C_U and the surcharge together: {100 * outside_model:.1f}%")
    assert f"{100 * outside_model:.1f}" == "53.4"
    return result


# ---------------------------------------------------------------------------
# 6. What moves the number
# ---------------------------------------------------------------------------


def section_6_what_ifs(sa: dict[str, float], base: cap.AggregateCapital) -> None:
    print("6. What-ifs on the same bank (USD)")
    ima_ga = base.ima_ga
    # (a) EQD back in the green zone: the surcharge disappears.
    green = cap.aggregate_capital(c_a=base.c_a, drc=base.drc, surcharge=0.0, c_u=sa["C_U"], sa_all_desks=sa["SA_all"], sa_ga=sa["SA_GA"])
    print(f"   (a) EQD green: {money(green.acr_total)}, {money(base.acr_total - green.acr_total)} lower")
    assert money(green.acr_total) == "71,307,263" and close(base.acr_total - green.acr_total, base.surcharge, 1e-6)

    # (b) The aggregation without C_U standing alone: marginal standardised capital of the non-modelled desks.
    marginal = cap.marginal_sa_aggregate(ima_ga, sa["SA_all"], sa["SA_GA"])
    marginal_cu = sa["SA_all"] - sa["SA_GA"]
    print(f"   (b) IMA_G,A + (SA all desks - SA_G,A) = {money(marginal)}: C_U of {money(sa['C_U'])} becomes {money(marginal_cu)}")
    assert close(marginal, ima_ga + marginal_cu, 1e-6) and (money(marginal), money(marginal_cu)) == ("70,513,885", "34,494,680")
    assert close(green.acr_total - marginal, sa["SA_GA"] + sa["C_U"] - sa["SA_all"], 1e-6)

    # (c) Only RATES on the model, with a poor model: the cap, then the add-back.
    sa_rates, c_u_rates = sa["SA_RATES"], sa["SA_rates_out"]
    print(f"   (c) RATES alone in the model: SA_G,A = {money(sa_rates)}, C_U = {money(c_u_rates)}, sum {money(sa_rates + c_u_rates)}")
    assert money(c_u_rates) == "76,676,014" and money(sa_rates + c_u_rates - sa["SA_all"]) == "1,075,078"
    quoted = {20.0: ("96,676,014", False, "0"), 25.5: ("101,433,603", True, "0"), 28.0: ("103,600,936", True, "2,167,332")}
    for ima_m, (acr_text, binds, add_back) in quoted.items():
        r = cap.aggregate_capital(c_a=ima_m * M, drc=0.0, surcharge=0.0, c_u=c_u_rates, sa_all_desks=sa["SA_all"], sa_ga=sa_rates)
        assert close(r.acr_total, acr_by_hand(ima_m * M, 0.0, c_u_rates, sa["SA_all"], sa_rates), 1e-6)
        print(f"       IMA_G,A {ima_m:>4.1f}m: ACR_total {money(r.acr_total)}, cap binds {r.cap_binds}, add-back {money(r.add_back)}")
        assert (money(r.acr_total), r.cap_binds, money(r.add_back)) == (acr_text, binds, add_back)
    breakeven = sa["SA_all"] - c_u_rates
    print(f"       capital falls only if IMA_G,A < SA all desks - C_U = {money(breakeven)}, not SA_RATES = {money(sa_rates)}")
    assert money(breakeven) == "24,757,590"
    simple_sum = 25.5 * M + c_u_rates
    print(
        f"       at 25.5m the simple sum is {simple_sum / M:.2f}m against {sa['SA_all'] / M:.2f}m; C_U "
        f"{c_u_rates / M:.2f}m; break-even {breakeven / M:.2f}m"
    )
    assert (f"{simple_sum / M:.2f}", f"{sa['SA_all'] / M:.2f}", f"{c_u_rates / M:.2f}", f"{breakeven / M:.2f}", f"{sa_rates / M:.2f}") == (
        "102.18",
        "101.43",
        "76.68",
        "24.76",
        "25.83",
    )

    # (d) CREDIT repaired and green again: every nominated desk in the model. Hypothetical re-run of the model.
    c_a_all, drc_all = 44.9 * M, 5.6 * M
    all_in = cap.aggregate_capital(
        c_a=c_a_all, drc=drc_all, surcharge=0.0, c_u=sa["C_U_comm_only"], sa_all_desks=sa["SA_all"], sa_ga=sa["SA_nominated"]
    )
    print(f"   (d) all four nominated desks green (IMA_G,A 50.5m): {money(all_in.acr_total)}")
    assert money(all_in.acr_total) == "58,732,666" and close(all_in.acr_total, 50.5 * M + sa["SA_COMM"], 1e-6)


# ---------------------------------------------------------------------------
# 7. The output floor
# ---------------------------------------------------------------------------


def section_7_output_floor(sa: dict[str, float], base: cap.AggregateCapital) -> None:
    print("7. Output floor (RBC20.4, RBC20.11), RWA in USD million; credit and operational RWA are hypothetical")
    # The framework's own illustration first.
    assert cap.floored_rwa(62 + 2 + 12, 124 + 4 + 12) == 101.5
    print("   RBC20.13 illustration: pre-floor 76, standardised 140, floored RWA 101.5")
    market_ima = base.rwa / M
    market_sa = 12.5 * sa["SA_all"] / M
    print(f"   market risk RWA: {market_ima:,.1f} with the model, {market_sa:,.1f} all-standardised")
    assert (f"{market_ima:,.1f}", f"{market_sa:,.1f}") == ("965.3", "1,267.9")
    op = 900.0
    quoted = {
        "trading bank": (2500.0, 3100.0, "4,365.3", "3,819.2", "4,365.3", False),
        "IRB-heavy bank": (4000.0, 6200.0, "5,865.3", "6,066.7", "6,066.7", True),
    }
    for name, (credit_irb, credit_sa, pre_text, floor_text, final_text, binds) in quoted.items():
        pre_floor = credit_irb + market_ima + op
        standardised = credit_sa + market_sa + op
        final = cap.floored_rwa(pre_floor, standardised)
        floor_level = float(Fraction(725, 1000) * Fraction(standardised))
        print(f"   {name}: pre-floor {pre_floor:,.1f}, 72.5% of standardised {floor_level:,.1f} -> {final:,.1f}")
        assert close(final, max(pre_floor, floor_level), 1e-9)
        assert (f"{pre_floor:,.1f}", f"{floor_level:,.1f}", f"{final:,.1f}", final > pre_floor) == (pre_text, floor_text, final_text, binds)
    shortfall = cap.floored_rwa(4000.0 + market_ima + op, 6200.0 + market_sa + op) - (4000.0 + market_ima + op)
    print(f"   IRB-heavy bank: the floor adds {shortfall:,.1f}; a further fall in model market RWA changes nothing")
    assert f"{shortfall:,.1f}" == "201.4" and close(shortfall, 0.725 * (6200.0 + market_sa + op) - (4000.0 + market_ima + op), 1e-9)
    lower_model = cap.floored_rwa(4000.0 + (market_ima - 100.0) + op, 6200.0 + market_sa + op)
    assert close(lower_model, cap.floored_rwa(4000.0 + market_ima + op, 6200.0 + market_sa + op), 1e-9)
    # While the floor binds, 1 of standardised market risk RWA costs 0.725 of RWA whatever the model says.
    bump = cap.floored_rwa(4000.0 + market_ima + op, 6200.0 + market_sa + 100.0 + op) - cap.floored_rwa(
        4000.0 + market_ima + op, 6200.0 + market_sa + op
    )
    print(f"   and 100 more standardised market RWA adds {bump:.1f}")
    assert close(bump, 72.5, 1e-9)
    # The largest saving a model can deliver inside market risk alone: 27.5% of the standardised number.
    assert Fraction(1) - Fraction(725, 1000) == Fraction(275, 1000)
    model_saving = 1.0 - market_ima / market_sa
    print(f"   this bank's model saves {100 * model_saving:.1f}% of standardised market RWA")
    assert f"{100 * model_saving:.1f}" == "23.9"


def main() -> None:
    sa = section_1_standardised()
    zones, records = section_2_desks(sa)
    imcc = section_3_imcc()
    c_a, drc, _ = section_4_modelled_capital(imcc.total, records)
    base = section_5_aggregate(sa, zones, c_a, drc)
    section_6_what_ifs(sa, base)
    section_7_output_floor(sa, base)
    print("All note 21 numbers verified.")


if __name__ == "__main__":
    main()
