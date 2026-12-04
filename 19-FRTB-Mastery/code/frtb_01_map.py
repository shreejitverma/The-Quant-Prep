"""Note 01: how capital flows from MAR to RWA, checked on a small hypothetical bank.

Every number quoted in 01-FRTB-Map-and-How-to-Read-MAR.md is printed and asserted here against a route
that does not call the engine function that produced it:
- the SA total of a four-line portfolio (engine `standardised_capital`) against a hand calculation with every
  parameter typed from MAR21, MAR22 and MAR23, exact fractions where the inputs allow;
- RWA = 12.5 x capital (MAR20.1, MAR33.46, MAR40.1, MAR50) against the 8% minimum of RBC20.1;
- the output floor of RBC20.4 on hypothetical bank-wide RWA, against a direct marginal calculation;
- the revision timeline in calendar days, against a leap-year count.

The portfolio and the bank are hypothetical. Reporting currency: USD.

Run: python 19-FRTB-Mastery/code/frtb_01_map.py
"""

from __future__ import annotations

import math
import sys
from calendar import isleap
from datetime import date
from fractions import Fraction
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from frtb_engine.core import RWA_MULTIPLIER, RiskClass, RiskMeasure, Scenario, Sensitivity  # noqa: E402
from frtb_engine.sa.capital import SaPortfolio, standardised_capital  # noqa: E402
from frtb_engine.sa.drc import DrcPosition  # noqa: E402
from frtb_engine.sa.rrao import EXOTIC, OTHER, RraoPosition  # noqa: E402


def close(a: float, b: float, rel: float = 1e-12, abs_tol: float = 1e-6) -> bool:
    return math.isclose(a, b, rel_tol=rel, abs_tol=abs_tol)


def money(x: float) -> str:
    return f"{x:,.0f}"


# ---------------------------------------------------------------------------
# 1. A four-line SA portfolio, engine against hand calculation
# ---------------------------------------------------------------------------


def portfolio() -> SaPortfolio:
    d = RiskMeasure.DELTA
    sens = (
        Sensitivity("RATES", "SWP-5Y", RiskClass.GIRR, d, "USD", "USD", "5", "OIS", 200e6),
        Sensitivity("RATES", "SWP-10Y", RiskClass.GIRR, d, "USD", "USD", "10", "OIS", -150e6),
        Sensitivity("CREDIT", "ACME-BOND", RiskClass.CSR_NS, d, "4", "ACME", "5", "BOND", -5e6),
    )
    drc = (DrcPosition("CREDIT", "ACME-BOND", "ACME", "corporates", "BBB", "SENIOR", 10e6, -0.2e6, 5.0),)
    rrao = (
        RraoPosition("EXOTICS", "WEATHER-SWAP", EXOTIC, 20e6),
        RraoPosition("EXOTICS", "CMS-SPREAD-OPT", OTHER, 50e6),
    )
    return SaPortfolio(sens, drc, (), (), rrao)


def hand_sa() -> dict[str, float]:
    """MAR21, MAR22 and MAR23 by hand, parameters typed from the text."""
    # GIRR (MAR21.42 Table 1, MAR21.44 sqrt(2) for USD, MAR21.46 tenor correlation, MAR21.6 scenarios).
    rw = 0.011 / math.sqrt(2.0)  # 5y and 10y are both 1.1%
    ws5, ws10 = rw * 200e6, rw * -150e6
    rho = max(math.exp(-0.03 * abs(10 - 5) / min(10, 5)), 0.40)
    rhos = {"medium": rho, "high": min(1.25 * rho, 1.0), "low": max(2.0 * rho - 1.0, 0.75 * rho)}
    girr = {s: math.sqrt(max(ws5**2 + ws10**2 + 2.0 * r * ws5 * ws10, 0.0)) for s, r in rhos.items()}
    # CSR non-securitisation bucket 4 (MAR21.53 Table 4: 3.0%); one risk factor, so K_b = |WS| in every scenario.
    csr = abs(0.030 * -5e6)
    scen = {s: girr[s] + csr for s in rhos}
    # DRC (MAR22.11 LGD 75% senior, MAR22.24 BBB 6%, maturity 5y capped at one year, one long only so HBR = 1).
    jtd = Fraction(3, 4) * 10_000_000 + Fraction(-200_000)
    drc = jtd * Fraction(6, 100)
    # RRAO (MAR23.8): 1.0% of exotic notional, 0.1% of other residual risk notional.
    rrao = Fraction(1, 100) * 20_000_000 + Fraction(1, 1000) * 50_000_000
    sbm = max(scen.values())
    return {
        "rho": rho,
        "girr_medium": girr["medium"],
        "girr_high": girr["high"],
        "girr_low": girr["low"],
        "csr": csr,
        "medium": scen["medium"],
        "high": scen["high"],
        "low": scen["low"],
        "sbm": sbm,
        "jtd": float(jtd),
        "drc": float(drc),
        "rrao": float(rrao),
        "sa": sbm + float(drc + rrao),
    }


def sa_example() -> dict[str, float]:
    print("[1] SA capital of a four-line hypothetical portfolio (MAR20.4)")
    result = standardised_capital(portfolio())
    hand = hand_sa()
    by = {s.scenario: s.total for s in result.sbm.scenarios}
    assert close(by[Scenario.MEDIUM], hand["medium"], 1e-12)
    assert close(by[Scenario.HIGH], hand["high"], 1e-12)
    assert close(by[Scenario.LOW], hand["low"], 1e-12)
    assert result.sbm.binding is Scenario.LOW
    assert close(result.sbm.capital, hand["sbm"]) and close(result.drc.capital, hand["drc"]) and close(result.rrao.capital, hand["rrao"])
    assert close(result.capital, hand["sa"])
    assert close(result.rwa, 12.5 * hand["sa"])
    # Quoted values.
    assert round(hand["rho"], 6) == 0.970446
    assert money(hand["girr_medium"]) == "508,461" and money(hand["girr_high"]) == "388,909" and money(hand["girr_low"]) == "604,827"
    assert money(hand["csr"]) == "150,000"
    assert money(hand["medium"]) == "658,461" and money(hand["high"]) == "538,909" and money(hand["low"]) == "754,827"
    assert hand["jtd"] == 7_300_000 and hand["drc"] == 438_000 and hand["rrao"] == 250_000
    assert money(hand["sa"]) == "1,442,827" and money(12.5 * hand["sa"]) == "18,035,335"
    print(f"  GIRR rho(5y, 10y) = exp(-0.03) = {hand['rho']:.6f}")
    for s in ("medium", "high", "low"):
        print(f"  {s:>6}: GIRR {money(hand['girr_' + s])} + CSR {money(hand['csr'])} = {money(hand[s])}")
    print(f"  SbM = {money(hand['sbm'])} (low correlation binds: the two swaps offset)")
    print(f"  DRC = 6% x (75% x 10,000,000 - 200,000) = 6% x {money(hand['jtd'])} = {money(hand['drc'])}")
    print(f"  RRAO = 1% x 20,000,000 + 0.1% x 50,000,000 = {money(hand['rrao'])}")
    print(f"  SA = {money(hand['sa'])}; RWA = 12.5 x SA = {money(result.rwa)}")
    cet1 = float(Fraction(45, 1000) * Fraction(result.rwa))
    assert money(cet1) == "811,590" and close(Fraction(8, 100) * Fraction(result.rwa), Fraction(result.capital), 1e-12)
    print(f"  4.5% CET1 on that RWA = {money(cet1)}; 8% total capital = SA = {money(result.capital)}")
    return {"sa": result.capital, "rwa": result.rwa}


# ---------------------------------------------------------------------------
# 2. 12.5 and the 8% minimum
# ---------------------------------------------------------------------------


def multiplier_identity() -> None:
    print("[2] RWA multiplier")
    assert Fraction(RWA_MULTIPLIER).limit_denominator() == Fraction(25, 2)
    assert Fraction(25, 2) * Fraction(8, 100) == 1
    print("  12.5 x 8% = 1: an RWA of 12.5 x K needs total capital of exactly K at the 8% minimum (RBC20.1)")


# ---------------------------------------------------------------------------
# 3. Where market RWA meets the output floor (RBC20.4)
# ---------------------------------------------------------------------------


def output_floor(market_rwa: float) -> dict[str, float]:
    print("[3] Output floor on a hypothetical bank (RBC20.4)")
    credit_nominated, credit_sa, op = 900e6, 1_450e6, 120e6
    nominated = credit_nominated + market_rwa + op
    base = credit_sa + market_rwa + op  # an SA-only market risk bank: the SA RWA is in both sums
    floor = 0.725 * base
    total = max(nominated, floor)
    assert floor > nominated
    # Marginal effect of one more unit of market RWA, by finite difference on the max formula itself.
    bump = 1e6
    total_up = max(credit_nominated + market_rwa + bump + op, 0.725 * (credit_sa + market_rwa + bump + op))
    marginal = (total_up - total) / bump
    assert close(marginal, 0.725, 1e-9)
    assert money(nominated) == "1,038,035,335" and money(floor) == "1,151,325,618" and money(total - nominated) == "113,290,283"
    print(f"  nominated RWA {money(nominated)}; floor 72.5% x {money(base)} = {money(floor)} binds")
    print(f"  the floor adds {money(total - nominated)}; each extra unit of market RWA adds {marginal:.3f}")
    return {"nominated": nominated, "floor": floor}


# ---------------------------------------------------------------------------
# 4. Revision timeline
# ---------------------------------------------------------------------------


def days_between(a: date, b: date) -> int:
    """Independent day count for two January dates with the same day of month.

    The year from (y, Jan, d) to (y + 1, Jan, d) contains 29 February of year y exactly when y is a leap year.
    """
    if not (a.month == b.month == 1 and a.day == b.day):
        raise ValueError("this counter handles same-day January dates only")
    return sum(365 + isleap(y) for y in range(a.year, b.year))


def timeline() -> None:
    print("[4] Revision timeline")
    d352 = date(2016, 1, 14)
    d457 = date(2019, 1, 14)
    go_live = [date(2019, 1, 1), date(2022, 1, 1), date(2023, 1, 1)]
    assert (d457 - d352).days == days_between(d352, d457) == 1096
    assert (go_live[2] - go_live[0]).days == days_between(go_live[0], go_live[2]) == 1461
    print(f"  d352 ({d352}) to d457 ({d457}): {(d457 - d352).days} days")
    print(f"  Basel go-live moved {go_live[0]} -> {go_live[1]} -> {go_live[2]}: {(go_live[2] - go_live[0]).days} days")


def main() -> dict[str, float]:
    sa = sa_example()
    multiplier_identity()
    floor = output_floor(sa["rwa"])
    timeline()
    print("All note 01 numbers verified.")
    return {**sa, **floor}


if __name__ == "__main__":
    main()
