"""Note 02: the boundary and internal risk transfers, priced with the engine.

Every number quoted in 02-Scope-Boundary-and-Internal-Risk-Transfers.md is printed and asserted against an
independent route:
- trading book capital of the reclassified bond (engine SbM and DRC) against hand formulas with parameters
  typed from MAR21 and MAR22; banking book capital from CRE20.42 Table 10 by hand;
- the surcharge and its run-off under the Basel, UK and US 2026 proposal readings (`frtb_engine.rules.boundary`)
  against closed forms;
- a credit internal risk transfer with and without an exactly matching external hedge (RBC25.21 to RBC25.23);
- a GIRR internal risk transfer desk capitalised stand-alone (RBC25.25(3)) against pooled capital;
- net short banking book positions (RBC25.6(2)) by brute force over obligors;
- the ratio-neutral structural FX position (MAR11.3) against a finite-difference derivative of the ratio.

All positions and balance sheets are hypothetical. Reporting currency: USD.

Run: python 19-FRTB-Mastery/code/frtb_02_boundary_irt.py
"""

from __future__ import annotations

import math
import sys
from fractions import Fraction
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from frtb_engine.core import RiskClass, RiskMeasure, Sensitivity  # noqa: E402
from frtb_engine.rules import boundary as B  # noqa: E402
from frtb_engine.sa.capital import SaPortfolio, standardised_capital  # noqa: E402
from frtb_engine.sa.drc import DrcPosition  # noqa: E402
from frtb_engine.sa.sbm import sbm_capital  # noqa: E402

D = RiskMeasure.DELTA
R2 = math.sqrt(2.0)


def close(a: float, b: float, rel: float = 1e-12, abs_tol: float = 1e-6) -> bool:
    return math.isclose(a, b, rel_tol=rel, abs_tol=abs_tol)


def money(x: float) -> str:
    return f"{x:,.0f}"


def sc(rho: float) -> dict[str, float]:
    """MAR21.6 correlation scenarios."""
    return {"medium": rho, "high": min(1.25 * rho, 1.0), "low": max(2.0 * rho - 1.0, 0.75 * rho)}


def two_factor(ws1: float, ws2: float, rho: float) -> float:
    return math.sqrt(max(ws1 * ws1 + ws2 * ws2 + 2.0 * rho * ws1 * ws2, 0.0))


# ---------------------------------------------------------------------------
# 1. Reclassification of a bond out of a closing desk (RBC25.14 to RBC25.16)
# ---------------------------------------------------------------------------


def reclassification() -> dict[str, float]:
    print("[1] Reclassifying a BBB bond from the trading book to the banking book")
    sens = (
        Sensitivity("CLOSING", "BOND-X", RiskClass.GIRR, D, "USD", "USD", "5", "OIS", -125e6),
        Sensitivity("CLOSING", "BOND-X", RiskClass.GIRR, D, "USD", "USD", "10", "OIS", -175e6),
        Sensitivity("CLOSING", "BOND-X", RiskClass.CSR_NS, D, "5", "XCORP", "5", "BOND", -120e6),
        Sensitivity("CLOSING", "BOND-X", RiskClass.CSR_NS, D, "5", "XCORP", "10", "BOND", -180e6),
    )
    drc = (DrcPosition("CLOSING", "BOND-X", "XCORP", "corporates", "BBB", "SENIOR", 50e6, -1e6, 7.0),)
    tb = standardised_capital(SaPortfolio(sens, drc))
    # Hand: GIRR USD 5y and 10y at 1.1% / sqrt(2), rho = exp(-0.03); CSR bucket 5 at 3.0%, same issuer and
    # different tenor rho = 65% (MAR21.54(2)); scenario chosen jointly across the two classes (MAR21.7).
    g = sc(math.exp(-0.03))
    c = sc(0.65)
    rw_g = 0.011 / R2
    totals = {}
    for s in ("medium", "high", "low"):
        totals[s] = two_factor(rw_g * -125e6, rw_g * -175e6, g[s]) + two_factor(0.03 * -120e6, 0.03 * -180e6, c[s])
    sbm_hand = max(totals.values())
    drc_hand = float((Fraction(3, 4) * 50_000_000 - 1_000_000) * Fraction(6, 100))
    tb_hand = sbm_hand + drc_hand
    assert close(tb.sbm.capital, sbm_hand) and close(tb.drc.capital, drc_hand) and close(tb.capital, tb_hand)
    assert max(totals, key=totals.get) == "high" and tb.sbm.binding.value == "high"
    # Banking book: corporate rated BBB, CRE20.42 Table 10 base risk weight 75%, 8% of RWA (RBC20.1),
    # on the carrying value of 49,000,000 (market value at the switch).
    bb_after = float(Fraction(8, 100) * Fraction(75, 100) * 49_000_000)
    surcharge = B.reclassification_surcharge(tb.capital, bb_after)
    assert close(surcharge, tb_hand - bb_after)
    assert money(sbm_hand) == "10,918,905" and drc_hand == 2_190_000 and money(tb_hand) == "13,108,905"
    assert bb_after == 2_940_000 and money(surcharge) == "10,168,905"
    print(f"  trading book: SbM {money(sbm_hand)} (high scenario) + DRC {money(drc_hand)} = {money(tb_hand)}")
    print(f"  banking book: 8% x 75% x 49,000,000 = {money(bb_after)}")
    print(f"  Pillar 1 surcharge at the switch = {money(surcharge)} (RBC25.15)")

    # Run-off of the surcharge as the bond's value falls and it then matures.
    values = [49e6, 45e6, 30e6, 0.0]
    basel = B.surcharge_schedule(surcharge, values, "basel")
    uk = B.surcharge_schedule(surcharge, values, "uk")
    us = B.surcharge_schedule(surcharge, values, "us_2026")
    hand_prop = [surcharge * v / values[0] for v in values]
    assert all(close(a, b) for a, b in zip(us, hand_prop, strict=True)) and us == basel
    assert uk == [surcharge, surcharge, surcharge, 0.0]
    assert money(us[1]) == "9,338,790" and money(us[2]) == "6,225,860"
    print(f"  value path {[money(v) for v in values]}")
    print(f"  US 2026 proposal (proportional to balance sheet value): {[money(x) for x in us]}")
    print(f"  UK Article 104a(4) (held until maturity): {[money(x) for x in uk]}")
    return {"tb": tb_hand, "bb": bb_after, "surcharge": surcharge}


# ---------------------------------------------------------------------------
# 2. Credit internal risk transfer (RBC25.21 to RBC25.23)
# ---------------------------------------------------------------------------


def credit_irt() -> dict[str, float]:
    print("[2] Hedging a 40,000,000 banking book loan through an internal CDS")
    loan = 40e6
    loan_rw, dealer_rw = Fraction(75, 100), Fraction(30, 100)  # CRE20.42 corporate BBB; CRE20.18 bank rated A
    # Trading book legs: the IRT (trading book sells protection: long credit) and the external CDS (buys protection).
    cs01_per_unit = 4.5  # hypothetical spread duration: s = notional x 4.5 for a 1.0 change in spread
    irt_leg = Sensitivity("CREDIT", "IRT-ACME", RiskClass.CSR_NS, D, "4", "ACME", "5", "CDS", -loan * cs01_per_unit)

    def ext_leg(notional: float) -> Sensitivity:
        return Sensitivity("CREDIT", "EXT-ACME", RiskClass.CSR_NS, D, "4", "ACME", "5", "CDS", notional * cs01_per_unit)

    def jtd(trade: str, notional: float) -> DrcPosition:
        return DrcPosition("CREDIT", trade, "ACME", "corporates", "BBB", "SENIOR", notional, 0.0, 5.0)

    # (a) Exactly matched: RBC25.22.
    treat_a = B.credit_irt_treatment(loan, [25e6, 15e6])
    assert treat_a.recognised and treat_a.banking_book_hedged and treat_a.trading_book_irt_leg_included
    tb_a = standardised_capital(SaPortfolio((irt_leg, ext_leg(40e6)), (jtd("IRT-ACME", loan), jtd("EXT-ACME", -loan))))
    bb_a = float(Fraction(8, 100) * dealer_rw * 40_000_000)
    assert tb_a.capital == 0.0 and bb_a == 960_000
    # (b) External hedge of 30,000,000 only: RBC25.23.
    treat_b = B.credit_irt_treatment(loan, [30e6])
    assert not treat_b.recognised and not treat_b.banking_book_hedged and treat_b.external_hedge_included
    tb_b = standardised_capital(SaPortfolio((ext_leg(30e6),), (jtd("EXT-ACME", -30e6),)))
    bb_b = float(Fraction(8, 100) * loan_rw * 40_000_000)
    csr_hand = 0.03 * 30e6 * cs01_per_unit  # one risk factor: K_b = |WS| (MAR21.4)
    assert ext_leg(30e6).amount == 135_000_000
    assert close(tb_b.sbm.capital, csr_hand) and tb_b.drc.capital == 0.0  # a net short only: max(0, 0 - HBR x 0) (MAR22.25)
    assert bb_b == 2_400_000 and money(csr_hand) == "4,050,000" and money(bb_b + csr_hand) == "6,450,000"
    print(f"  matched (25m + 15m external = 40m IRT): banking book 8% x 30% x 40m = {money(bb_a)}, trading book {money(tb_a.capital)}")
    print(f"  unmatched (30m external): banking book 8% x 75% x 40m = {money(bb_b)}, trading book CSR {money(csr_hand)}, DRC 0")
    print(f"  totals: matched {money(bb_a)} against unmatched {money(bb_b + csr_hand)}")
    return {"matched": bb_a, "unmatched": bb_b + csr_hand}


# ---------------------------------------------------------------------------
# 3. GIRR internal risk transfer desk: stand-alone (RBC25.25(3))
# ---------------------------------------------------------------------------


def girr_irt_desk() -> dict[str, float]:
    print("[3] GIRR IRT desk stand-alone against pooled with the rates desk")
    irt_desk = (
        Sensitivity("IRT", "IRT-SWAP", RiskClass.GIRR, D, "USD", "USD", "10", "OIS", -300e6),
        Sensitivity("IRT", "EXT-SWAP", RiskClass.GIRR, D, "USD", "USD", "10", "OIS", 240e6),
    )
    rates_desk = (Sensitivity("RATES", "BOOK", RiskClass.GIRR, D, "USD", "USD", "10", "OIS", 80e6),)
    standalone = sbm_capital(irt_desk).capital + sbm_capital(rates_desk).capital
    pooled = sbm_capital(irt_desk + rates_desk).capital
    rw = 0.011 / R2
    assert close(standalone, rw * (60e6 + 80e6)) and close(pooled, rw * 20e6)
    assert f"{rw:.4%}" == "0.7778%"
    assert money(standalone) == "1,088,944" and money(pooled) == "155,563"
    print(f"  IRT desk nets to -60m at 10y, rates desk +80m: stand-alone {money(standalone)}, pooled {money(pooled)}")
    return {"standalone": standalone, "pooled": pooled}


# ---------------------------------------------------------------------------
# 4. Net short credit positions in the banking book (RBC25.6(2))
# ---------------------------------------------------------------------------


def net_short() -> dict[str, float]:
    print("[4] Net short credit positions created by banking book CDS")
    exposures = {"ACME": 40e6, "BETA": 25e6}
    protection = {"ACME": 50e6, "BETA": 20e6, "GAMMA": 10e6}
    shorts = B.net_short_positions(exposures, protection)
    brute = {}
    for name in sorted(set(exposures) | set(protection)):
        diff = protection.get(name, 0.0) - exposures.get(name, 0.0)
        if diff > 0:
            brute[name] = diff
    assert shorts == brute == {"ACME": 10e6, "GAMMA": 10e6}
    print(f"  over-hedge to capitalise in the trading book: {{{', '.join(f'{k}: {money(v)}' for k, v in shorts.items())}}}")
    return shorts


# ---------------------------------------------------------------------------
# 5. Structural FX (MAR11.3)
# ---------------------------------------------------------------------------


def structural_fx() -> dict[str, float]:
    print("[5] Ratio-neutral structural EUR position of a USD-reporting bank")
    ratio, s0 = 0.135, 1.08
    rwa_usd, rwa_eur = 60e9, 20e9  # RWA in USD and in EUR units
    p_eur = B.structural_fx_neutral_position(ratio, rwa_eur)
    capital = ratio * (rwa_usd + rwa_eur * s0)
    c_usd = capital - p_eur * s0

    def cet1_ratio(s: float, position: float, c_dom: float) -> float:
        return (c_dom + position * s) / (rwa_usd + rwa_eur * s)

    h = 1e-6
    slope_neutral = (cet1_ratio(s0 + h, p_eur, c_usd) - cet1_ratio(s0 - h, p_eur, c_usd)) / (2 * h)
    slope_none = (cet1_ratio(s0 + h, 0.0, capital) - cet1_ratio(s0 - h, 0.0, capital)) / (2 * h)
    assert abs(slope_neutral) < 1e-9 and slope_none < -0.01
    after_none = cet1_ratio(1.1 * s0, 0.0, capital)
    after_neutral = cet1_ratio(1.1 * s0, p_eur, c_usd)
    assert close(p_eur, 2.7e9, 1e-12)
    assert f"{after_none:.4%}" == "13.1519%" and f"{after_neutral:.4%}" == "13.5000%"
    print(f"  neutral EUR position = 13.5% x EUR 20bn = EUR {p_eur / 1e9:.1f}bn")
    print(f"  EUR up 10%: ratio {after_none:.4%} with no EUR capital, {after_neutral:.4%} with the neutral position")
    return {"position": p_eur}


def main() -> None:
    reclassification()
    credit_irt()
    girr_irt_desk()
    net_short()
    structural_fx()
    print("All note 02 numbers verified.")


if __name__ == "__main__":
    main()
