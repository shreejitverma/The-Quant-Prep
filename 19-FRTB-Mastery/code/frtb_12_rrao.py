"""Note 12: the residual risk add-on (MAR23) on a classified exotics book, with the EU variant and the decisions it drives.

The engine (`frtb_engine.sa.rrao`) classifies each trade from its recorded traits and computes the add-on.
The independent route is a hand-written classification table taken from the MAR23 text (each row cites its paragraph)
and an exact Fraction sum, so a wrong engine rule or weight fails the script.

Every trade and notional is hypothetical. Amounts are USD.

Run: python 19-FRTB-Mastery/code/frtb_12_rrao.py
"""

from __future__ import annotations

import sys
from fractions import Fraction as F
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from frtb_engine.sa.rrao import EXOTIC, OTHER, RraoPosition, RraoTraits, classify, rrao_capital  # noqa: E402

M = 1_000_000
OPT = {"has_vega_or_curvature": True}

# (trade, traits, notional, listed or clearable, back-to-back, expected Basel class, why)
BOOK = [
    ("longevity swap", RraoTraits(exotic_underlying=True), 40 * M, False, False, EXOTIC, "MAR23.3 footnote 1"),
    ("weather swap (heating degree days)", RraoTraits(exotic_underlying=True), 10 * M, False, False, EXOTIC, "MAR23.3 footnote 1"),
    ("variance swap", RraoTraits(exotic_underlying=True, **OPT, vanilla_replicable=False), 25 * M, False, False, EXOTIC, "FAQ1 to MAR23.3"),
    ("listed variance future", RraoTraits(exotic_underlying=True), 5 * M, True, False, EXOTIC, "MAR23.7: listed exotic stays in"),
    ("down-and-in equity put", RraoTraits(**OPT, vanilla_replicable=False), 200 * M, False, False, OTHER, "MAR23.5(1) gap risk"),
    ("FX digital", RraoTraits(**OPT, vanilla_replicable=False), 50 * M, False, False, OTHER, "MAR23.5(1)"),
    ("Bermudan swaption", RraoTraits(**OPT, vanilla_replicable=False), 500 * M, False, False, OTHER, "MAR23.5(2)"),
    ("CMS spread option", RraoTraits(**OPT, vanilla_replicable=False), 300 * M, False, False, OTHER, "MAR23.4(1): two swap rates"),
    ("worst-of equity basket", RraoTraits(**OPT, vanilla_replicable=False), 80 * M, False, False, OTHER, "MAR23.5(2)"),
    ("callable bond, several call dates", RraoTraits(**OPT, vanilla_replicable=False), 60 * M, False, False, OTHER, "FAQ1 to MAR23.4"),
    ("bespoke CDO tranche", RraoTraits(ctp_non_hedge=True), 100 * M, False, False, OTHER, "MAR23.4(2)"),
    ("barrier sold to a client", RraoTraits(**OPT, vanilla_replicable=False), 150 * M, False, True, OTHER, "MAR23.7: back-to-back"),
    ("matching barrier bought from a dealer", RraoTraits(**OPT, vanilla_replicable=False), 150 * M, False, True, OTHER, "MAR23.7"),
    ("listed Asian option", RraoTraits(**OPT, vanilla_replicable=False), 30 * M, True, False, OTHER, "MAR23.7: listed other excluded"),
    ("European call on an index", RraoTraits(**OPT), 400 * M, False, False, "", "MAR23.6(3)"),
    ("call spread", RraoTraits(**OPT), 120 * M, False, False, "", "MAR23.4(1): two vanillas"),
    ("bond future (cheapest to deliver)", RraoTraits(), 250 * M, True, False, "", "MAR23.6(1)"),
]

RW = {EXOTIC: F(1, 100), OTHER: F(1, 1000)}


def basel_book() -> dict[str, float]:
    print("[1] Classification and add-on under MAR23 (USD)")
    positions = []
    expected = F(0)
    by_kind = {EXOTIC: F(0), OTHER: F(0)}
    for name, traits, notional, listed, b2b, want, why in BOOK:
        got = classify(traits)
        assert got == want, (name, got, want)
        excluded = b2b or (listed and want == OTHER)
        if want:
            positions.append(RraoPosition("EXOTICS", name, want, float(notional), back_to_back=b2b, listed_or_clearable=listed))
            if not excluded:
                expected += RW[want] * notional
                by_kind[want] += RW[want] * notional
        status = "excluded" if (want and excluded) else (want or "none")
        print(f"  {name:<38} {notional / M:>6.0f}m  {status:<9} {why}")
    result = rrao_capital(positions)
    assert result.capital == float(expected)
    print(f"  RRAO = {result.capital:,.0f}: exotic {float(by_kind[EXOTIC]):,.0f} + other {float(by_kind[OTHER]):,.0f}")
    return {"total": result.capital, "exotic": float(by_kind[EXOTIC]), "other": float(by_kind[OTHER])}


def eu_variant(basel_total: float) -> dict[str, float]:
    """The same book under the EU text: CRR Article 325u(4) and Delegated Regulation (EU) 2026/1221 Article 495p.

    Differences applied (each a reading of the EU text, not of MAR23):
    - 325u(4)(a) and (b): listed or clearable instruments are exempt whatever the risk, so the listed variance future goes;
    - 495p (until 31 December 2029): a multiplier of 0 on future realised volatility, on options exercisable on a finite set
      of dates and on same-currency CMS spread options, when nothing else attracts the add-on.
    """
    print("\n[2] The same book under the EU text (CRR 325u(4) and Delegated Regulation 2026/1221 Article 495p)")
    relief_495p = {"variance swap", "Bermudan swaption", "CMS spread option"}
    total = F(0)
    for name, _, notional, listed, b2b, want, _ in BOOK:
        if not want or b2b or listed or name in relief_495p:
            continue
        total += RW[want] * notional
    removed = F(int(basel_total)) - total
    print(f"  EU RRAO = {float(total):,.0f}; removed versus Basel: {float(removed):,.0f}")
    # Independent route: Basel total minus the four items the EU text removes.
    assert removed == RW[EXOTIC] * 5 * M + RW[EXOTIC] * 25 * M + RW[OTHER] * 500 * M + RW[OTHER] * 300 * M
    return {"eu": float(total), "removed": float(removed)}


def decisions() -> dict[str, float]:
    print("\n[3] Decisions the RRAO drives")
    out = {}
    # (a) Hedging an exotic with another exotic that is not an exact match doubles the gross notional.
    barrier = RraoPosition("D", "client barrier", OTHER, 150 * M)
    hedge = RraoPosition("D", "dealer barrier, different strike", OTHER, 150 * M)
    unhedged, hedged = rrao_capital([barrier]).capital, rrao_capital([barrier, hedge]).capital
    assert unhedged == 150_000 and hedged == 300_000
    matched = rrao_capital(
        [
            RraoPosition("D", "client barrier", OTHER, 150 * M, back_to_back=True),
            RraoPosition("D", "exact dealer barrier", OTHER, 150 * M, back_to_back=True),
        ]
    ).capital
    assert matched == 0
    print(f"  unhedged barrier {unhedged:,.0f}; plus a near-matching dealer barrier {hedged:,.0f}; an exact back-to-back: {matched:.0f}")
    out["hedge_doubles"] = hedged
    # (b) A digital replaced with a tight call spread: the spread is two vanillas (MAR23.4(1)), no RRAO.
    digital = rrao_capital([RraoPosition("D", "digital", OTHER, 50 * M)]).capital
    assert digital == 50_000 and classify(RraoTraits(**OPT)) == ""
    print(f"  digital 50m: {digital:,.0f}; a replacement vanilla call spread: 0")
    out["digital"] = digital
    # (c) Variance swap notional convention: vega notional 1m at a 20 vol strike.
    vega_notional, strike = F(1 * M), F(20)
    variance_notional = vega_notional / (2 * strike)  # per variance point
    conventions = {"vega notional": vega_notional, "variance notional x strike^2": variance_notional * strike**2}
    for k, v in conventions.items():
        print(f"  variance swap, 'gross notional' = {k}: {float(v):,.0f} -> RRAO {float(v * RW[EXOTIC]):,.0f}")
    assert variance_notional == 25_000
    assert conventions["variance notional x strike^2"] == 10 * conventions["vega notional"]
    out["var_vega"] = float(vega_notional * RW[EXOTIC])
    out["var_varnot"] = float(variance_notional * strike**2 * RW[EXOTIC])
    # (d) Break-even: an exotic trade earning a margin m bp of notional per year pays for RRAO capital at a cost of capital c.
    # Capital 0.1% of notional at c = 10% costs 1 bp a year; at 1.0% (exotic underlying) 10 bp.
    c = F(1, 10)
    assert RW[OTHER] * c * 10_000 == 1 and RW[EXOTIC] * c * 10_000 == 10
    print("  capital cost at a 10% hurdle: 1.0 bp of notional a year for other residual risk, 10 bp for an exotic underlying")
    return out


def main() -> None:
    basel = basel_book()
    eu = eu_variant(basel["total"])
    dec = decisions()
    # Numbers quoted in the note.
    assert basel == {"total": 2_090_000.0, "exotic": 800_000.0, "other": 1_290_000.0}
    assert eu == {"eu": 990_000.0, "removed": 1_100_000.0}
    assert dec["var_vega"] == 10_000 and dec["var_varnot"] == 100_000
    print("\nAll note 12 numbers verified.")


if __name__ == "__main__":
    main()
