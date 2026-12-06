"""Note 11: the standardised default risk capital requirement (MAR22) on a worked credit book.

The engine (`frtb_engine.sa.drc`) computes every number; an independent route recomputes each one in exact
fractions, written per obligor from the payoff at default rather than through the engine's functions:
- gross JTD as the loss or gain on default (value now minus value with recovery 1 - LGD), not MAR22.11's formula;
- maturity scaling and seniority offsetting by hand for each obligor;
- the hedge benefit ratio and bucket capital from the MAR22.23 and MAR22.25 formulas written out again.

Every position, price and rating is hypothetical. Amounts are in USD millions unless stated.

Run: python 19-FRTB-Mastery/code/frtb_11_drc.py
"""

from __future__ import annotations

import math
import sys
from fractions import Fraction as F
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from frtb_engine.sa import drc  # noqa: E402
from frtb_engine.sa.drc import DrcPosition, SecDrcPosition  # noqa: E402

M = 1e6
CORP, SOV = "corporates", "sovereigns"


def close(a: float, b: float | F, rel: float = 1e-12, abs_tol: float = 1e-6) -> bool:
    return math.isclose(a, float(b), rel_tol=rel, abs_tol=abs_tol)


def m(x: float | F) -> str:
    return f"{float(x) / M:,.4f}m" if isinstance(x, float) and abs(x) > 1000 else f"{float(x):,.4f}m"


# ---------------------------------------------------------------------------
# Example 1: gross JTD instrument by instrument (MAR22.11 to MAR22.14)
# ---------------------------------------------------------------------------


def gross_jtd_by_instrument() -> dict[str, float]:
    print("[1] Gross JTD by instrument (MAR22.11 to MAR22.14), USD millions")
    out: dict[str, float] = {}
    cases = [
        # (label, engine position, value now, value just after default, direction)
        (
            "long senior bond 20 at 96",
            drc.bond_position("D", "t1", "ACME", CORP, "BBB", "SENIOR", 20 * M, 0.96, 5.0),
            F(20) * F("0.96"),
            F(20) * F("0.25"),
        ),
        (
            "long subordinated bond 5 at 88",
            drc.bond_position("D", "t2", "ACME", CORP, "BBB", "NON_SENIOR", 5 * M, 0.88, 7.0),
            F(5) * F("0.88"),
            F(0),
        ),
        (
            "long covered bond 25 at 101",
            drc.bond_position("D", "t3", "DELTA", CORP, "AA", "COVERED", 25 * M, 1.01, 3.0),
            F(25) * F("1.01"),
            F(25) * F("0.75"),
        ),
        (
            "bought CDS protection 25, MtM +0.3",
            drc.cds_position("D", "t4", "ACME", CORP, "BBB", "SENIOR", 25 * M, 0.3 * M, 5.0, protection_sold=False),
            F("0.3"),
            F(25) * F("0.75"),  # the protection pays LGD x notional at default
        ),
        (
            "sold CDS protection 10, MtM -0.6",
            drc.cds_position("D", "t5", "BETA", CORP, "BB", "SENIOR", 10 * M, -0.6 * M, 0.5, protection_sold=True),
            F("-0.6"),
            -F(10) * F("0.75"),
        ),
        (
            "sold put on bond 8, strike 97, premium 0.15",
            drc.bond_option_position("D", "t6", "GAMMA", CORP, "A", "SENIOR", "PUT", False, 8 * M, 0.97, 0.15 * M, 0.5),
            -F("0.15"),
            -(F(8) * F("0.97") - F(8) * F("0.25")),  # the bank must buy at 97 a bond worth 25
        ),
        (
            "bought call on bond 5, premium 0.2",
            drc.bond_option_position("D", "t7", "GAMMA", CORP, "A", "SENIOR", "CALL", True, 5 * M, 1.00, 0.2 * M, 1.0),
            F("0.2"),
            F(0),
        ),
    ]
    for label, pos, now, after in cases:
        jtd = drc.gross_jtd(pos)
        loss = now - after  # the independent route: value now minus value after default
        expected = max(loss, F(0)) if pos.is_long else min(loss, F(0))
        assert close(jtd / M, expected), (label, jtd, expected)
        out[label] = jtd / M
        print(f"  {label:<45} notional {pos.notional / M:>7.2f}  P&L {pos.pnl / M:>6.2f}  gross JTD {jtd / M:>8.4f}")
    # Spot values quoted in the note.
    assert close(out["long senior bond 20 at 96"], F("14.2"))
    assert close(out["bought CDS protection 25, MtM +0.3"], F("-18.45"))
    assert close(out["sold put on bond 8, strike 97, premium 0.15"], F("5.61"))
    # Equity call by revaluation (FAQ1 to MAR22.5 reading): value 1.0 now, 0 after default.
    call = drc.default_revaluation_position("D", "t8", "EQCO", CORP, "UNRATED", "EQUITY", 1.0 * M, 0.0, 0.25)
    assert close(drc.gross_jtd(call) / M, F(1))
    return out


# ---------------------------------------------------------------------------
# Example 2: the worked credit book, through to DRC
# ---------------------------------------------------------------------------


def credit_book() -> list[DrcPosition]:
    """Seven obligors on one hypothetical desk."""
    d = "CREDIT"
    return [
        # ACME, BBB: senior and subordinated bonds, cash equity, and a large bought CDS on the senior curve.
        drc.bond_position(d, "acme-sr", "ACME", CORP, "BBB", "SENIOR", 20 * M, 0.96, 5.0),
        drc.bond_position(d, "acme-sub", "ACME", CORP, "BBB", "NON_SENIOR", 5 * M, 0.88, 7.0),
        DrcPosition(d, "acme-eq", "ACME", CORP, "BBB", "EQUITY", 4 * M, 0.0, 2.0),  # cash equity, maturity "more than one year" (MAR22.16)
        drc.cds_position(d, "acme-cds", "ACME", CORP, "BBB", "SENIOR", 25 * M, 0.3 * M, 5.0, protection_sold=False),
        # BETA, BB: sold 6-month protection and a short 2-year bond.
        drc.cds_position(d, "beta-cds", "BETA", CORP, "BB", "SENIOR", 10 * M, -0.6 * M, 0.5, protection_sold=True),
        drc.bond_position(d, "beta-short", "BETA", CORP, "BB", "SENIOR", -3 * M, 0.92, 2.0),
        # GAMMA, A: a sold 6-month put and a bought 1-year call on its bonds.
        drc.bond_option_position(d, "gamma-put", "GAMMA", CORP, "A", "SENIOR", "PUT", False, 8 * M, 0.97, 0.15 * M, 0.5),
        drc.bond_option_position(d, "gamma-call", "GAMMA", CORP, "A", "SENIOR", "CALL", True, 5 * M, 1.00, 0.2 * M, 1.0),
        # DELTA, AA: a covered bond.
        drc.bond_position(d, "delta-cb", "DELTA", CORP, "AA", "COVERED", 25 * M, 1.01, 3.0),
        # EQCO, unrated: a bought equity call and a short stock held at the three-month maturity (MAR22.16).
        drc.default_revaluation_position(d, "eqco-call", "EQCO", CORP, "UNRATED", "EQUITY", 1.0 * M, 0.0, 0.25),
        DrcPosition(d, "eqco-short", "EQCO", CORP, "UNRATED", "EQUITY", -2 * M, 0.0, 0.25),
        # Sovereigns: a long 10-year AA bond and a short 2-month A bill (floored at three months, MAR22.18).
        drc.bond_position(d, "sov1", "SOV1", SOV, "AA", "SENIOR", 30 * M, 0.99, 10.0),
        drc.bond_position(d, "sov2", "SOV2", SOV, "A", "SENIOR", -10 * M, 1.00, 2 / 12),
    ]


def oracle_net_by_obligor() -> dict[str, tuple[F, F, F]]:
    """Hand computation per obligor: (net long, net short as a positive amount, risk weight), exact fractions.

    Each gross JTD is the loss on default; then maturity weights; then offsetting with the seniority rule.
    """
    q = F
    out = {}
    # ACME: longs senior 20 x 0.96 - 20 x 0.25 = 14.2; sub 5 x 0.88 = 4.4; equity 4. Short: the CDS pays 18.75 and
    # loses its 0.3 asset: gain 18.45. A senior short offsets the senior long only (MAR22.19(1)).
    senior_long, sub_long, eq_long, senior_short = q("14.2"), q("4.4"), q(4), q("18.45")
    used = min(senior_long, senior_short)
    out["ACME"] = (senior_long - used + sub_long + eq_long, senior_short - used, q("0.06"))
    # BETA: sold CDS (6 months, weight 1/2): pays 7.5 and the -0.6 liability goes: loss 6.9, scaled 3.45.
    # Short bond (2 years): buy back at 0.92 x 3 = 2.76 a bond worth 0.75: gain 2.01. Same seniority: offset.
    beta_long, beta_short = q("6.9") * q(1, 2), q("2.76") - q("0.75")
    used = min(beta_long, beta_short)
    out["BETA"] = (beta_long - used, beta_short - used, q("0.15"))
    # GAMMA: sold put (6 months): must pay 7.76 for a bond worth 2, and the 0.15 liability goes: loss 5.61, scaled 2.805.
    # Bought call (1 year): loses its 0.2 value.
    out["GAMMA"] = (q("5.61") * q(1, 2) + q("0.2"), q(0), q("0.03"))
    # DELTA: covered bond, LGD 25%: 25.25 - 18.75 = 6.5.
    out["DELTA"] = (q("25.25") - q("18.75"), q(0), q("0.02"))
    # EQCO: both legs at three months (weight 1/4): long call loss 1, short stock gain 2 -> net short (2 - 1) / 4.
    out["EQCO"] = (q(0), (q(2) - q(1)) * q(1, 4), q("0.15"))
    # SOV1: 29.7 - 7.5 = 22.2. SOV2: short bill, gain 10 - 2.5 = 7.5, scaled by the three-month floor.
    out["SOV1"] = (q("22.2"), q(0), q("0.02"))
    out["SOV2"] = (q(0), q("7.5") * q(1, 4), q("0.03"))
    return out


def oracle_bucket(nets: list[tuple[F, F, F]]) -> tuple[F, F]:
    long_sum = sum((n for n, _, _ in nets), F(0))
    short_sum = sum((s for _, s, _ in nets), F(0))
    hbr = long_sum / (long_sum + short_sum) if long_sum + short_sum else F(0)
    w_long = sum((n * rw for n, _, rw in nets), F(0))
    w_short = sum((s * rw for _, s, rw in nets), F(0))
    return hbr, max(w_long - hbr * w_short, F(0))


def worked_book() -> dict[str, float]:
    print("\n[2] Worked credit book: net JTD per obligor, HBR and DRC per bucket (USD millions)")
    book = credit_book()
    net = drc.net_jtd_non_securitisation(book)
    oracle = oracle_net_by_obligor()
    engine_net: dict[str, list[float]] = {}
    for p in net:
        engine_net.setdefault(p.key, [0.0, 0.0])
        engine_net[p.key][0 if p.net_jtd > 0 else 1] += abs(p.net_jtd) / M
    for name, (lo, sh, rw) in oracle.items():
        got = engine_net.get(name, [0.0, 0.0])
        assert close(got[0], lo) and close(got[1], sh), (name, got, lo, sh)
        print(f"  {name:<6} RW {float(rw):>5.1%}  net long {float(lo):>8.4f}  net short {float(sh):>8.4f}")
    result = drc.drc_non_securitisation(book)
    out = {}
    for bucket, names in ((CORP, ("ACME", "BETA", "GAMMA", "DELTA", "EQCO")), (SOV, ("SOV1", "SOV2"))):
        hbr, cap = oracle_bucket([oracle[n] for n in names])
        b = result.bucket(bucket)
        assert close(b.hbr, hbr) and close(b.capital / M, cap)
        print(
            f"  bucket {bucket:<11} HBR = {float(hbr):.6f}  WL {b.weighted_long / M:.6f}  WS {b.weighted_short / M:.6f}"
            f"  DRC = {b.capital / M:.6f}"
        )
        out[bucket] = b.capital / M
        out[f"hbr_{bucket}"] = b.hbr
    assert close(result.capital / M, F(out[CORP]) + F(out[SOV]))
    out["total"] = result.capital / M
    print(f"  non-securitisation DRC = {result.capital / M:.6f}m (simple sum over buckets, MAR22.26)")
    # Without the seniority rule the ACME senior CDS would also offset the subordinated bond and the equity.
    acme_lo, acme_sh, _ = oracle["ACME"]
    naive = acme_lo - acme_sh
    print(
        f"  ACME: seniority rule leaves net long {float(acme_lo):.2f} and net short {float(acme_sh):.2f};"
        f" ignoring it nets to {float(naive):.2f}"
    )
    assert acme_lo == F("8.4") and acme_sh == F("4.25") and naive == F("4.15")
    # Spot numbers quoted in the note.
    exact_corp = oracle_bucket([oracle[n] for n in ("ACME", "BETA", "GAMMA", "DELTA", "EQCO")])
    exact_sov = oracle_bucket([oracle[n] for n in ("SOV1", "SOV2")])
    print(f"  exact: HBR corporates = {exact_corp[0]}, DRC corp = {exact_corp[1]}; HBR sov = {exact_sov[0]}, DRC sov = {exact_sov[1]}")
    out["exact_corp"] = exact_corp
    out["exact_sov"] = exact_sov
    # National discretion: a zero risk weight for SOV1 and SOV2 (MAR22.7) removes the sovereign bucket charge.
    zero = [p if p.bucket != SOV else DrcPosition(**{**p.__dict__, "risk_weight": 0.0}) for p in book]
    zr = drc.drc_non_securitisation(zero)
    assert close(zr.bucket(SOV).capital, 0.0)
    return out


# ---------------------------------------------------------------------------
# Example 3: maturity scaling and the cash-equity hedge (MAR22.15 to MAR22.18 and the FAQ)
# ---------------------------------------------------------------------------


def maturity_examples() -> None:
    print("\n[3] Maturity scaling")
    for t, w in ((1 / 12, F(1, 4)), (0.25, F(1, 4)), (0.5, F(1, 2)), (0.75, F(3, 4)), (1.0, F(1)), (7.0, F(1))):
        assert close(drc.maturity_weight(t), w)
    print("  weights: 1 month -> 0.25 (floor), 6 months -> 0.5, 9 months -> 0.75, 1 year or more -> 1")
    # FAQ1 to MAR22.15: a 1-month index future short EUR 10m against cash equity long EUR 10m: both at 3 months -> 0.
    hedged = [
        DrcPosition("D", "eq", "IDX", CORP, "A", "EQUITY", 10 * M, 0.0, 0.25),
        DrcPosition("D", "fut", "IDX", CORP, "A", "EQUITY", -10 * M, 0.0, 1 / 12),
    ]
    assert drc.net_jtd_non_securitisation(hedged) == []
    # If the bank had put the cash equity at "more than one year", the 1-month future hedges only a quarter.
    broken = [DrcPosition("D", "eq", "IDX", CORP, "A", "EQUITY", 10 * M, 0.0, 2.0), hedged[1]]
    net = drc.net_jtd_non_securitisation(broken)
    assert len(net) == 1 and close(net[0].net_jtd / M, F(10) - F(10, 4))
    print("  cash equity at 3 months vs 1-month future: net 0; cash equity at > 1 year: net long 7.5 (a broken hedge)")


# ---------------------------------------------------------------------------
# Example 4: securitisations, non-CTP and CTP
# ---------------------------------------------------------------------------


def securitisations() -> dict[str, float]:
    print("\n[4] Securitisations (MAR22.27 to MAR22.45)")
    bucket = "residential MBS / Europe"
    # Pool P1: long mezzanine 10 and short 4 of the same tranche (offset); short 3 of the senior tranche (no offset, MAR22.29).
    # Risk weights are inputs from the banking-book securitisation framework with a one-year maturity (MAR22.34).
    book = [
        SecDrcPosition("D", "m-long", bucket, "P1 mezz", 10 * M, 0.40),
        SecDrcPosition("D", "m-short", bucket, "P1 mezz", -4 * M, 0.40),
        SecDrcPosition("D", "s-short", bucket, "P1 senior", -3 * M, 0.15),
        SecDrcPosition("D", "other-pool", bucket, "P2 mezz", -2 * M, 0.40),
    ]
    r = drc.drc_securitisation_non_ctp(book)
    long_, short_ = F(6), F(3) + F(2)
    hbr = long_ / (long_ + short_)
    expected = max(F("0.40") * 6 - hbr * (F("0.15") * 3 + F("0.40") * 2), F(0))
    assert close(r.capital / M, expected) and close(r.buckets[0].hbr, hbr)
    print(f"  non-CTP bucket {bucket}: HBR = {hbr} = {float(hbr):.6f}, DRC = {float(expected):.6f}m")
    # CTP: the MAR22.45 example, +100 and -100 -> max(100 + 0.5 x (-100), 0) = 50.
    ctp_example = [
        SecDrcPosition("D", "cdx", "CDX NA IG", "cdx", 100.0, 1.0),
        SecDrcPosition("D", "sov", "Major Sovereign", "sov", -100.0, 1.0),
    ]
    # With these inputs HBR_ctp = 1/2, so DRC_CDX = 100 and DRC_SOV = -1/2 x 100 = -50; total = max(100 - 25, 0) = 75.
    r_ctp = drc.drc_securitisation_ctp(ctp_example)
    assert close(r_ctp.capital, F(75))
    # Keep the gross long and short JTD equal so the HBR is exactly one half.
    # These positions produce the paragraph's specified +100 and -100 bucket charges.
    published = drc.drc_securitisation_ctp(
        [
            SecDrcPosition("D", "cdx", "CDX NA IG", "cdx", 200.0, 0.50),
            SecDrcPosition("D", "sov", "Major Sovereign", "sov", -200.0, 1.0),
        ]
    )
    assert published.bucket("CDX NA IG").capital == 100.0
    assert published.bucket("Major Sovereign").capital == -100.0
    agg = published.capital
    assert agg == max(F(100) + F(1, 2) * F(-100), F(0)) == 50
    print(f"  CTP aggregation (MAR22.45 example): buckets +100 and -100 -> {agg:.0f}; as positions with RW 100%: {r_ctp.capital:.0f}")
    return {"nonctp": float(expected), "hbr_nonctp": float(hbr), "ctp_positions": r_ctp.capital}


# ---------------------------------------------------------------------------
# Example 5: DRC is not sub-additive across desks
# ---------------------------------------------------------------------------


def non_subadditivity() -> dict[str, float]:
    print("\n[5] DRC across desks (USD millions)")
    # Desk A: long 100 of X and short 100 of Y, both CCC (50%). Desk B: short 1,000 of W, AAA (0.5%), a macro hedge.
    a = [DrcPosition("A", "x", "X", CORP, "CCC", "SENIOR", 100 / 0.75), DrcPosition("A", "y", "Y", CORP, "CCC", "SENIOR", -100 / 0.75)]
    b = [DrcPosition("B", "w", "W", CORP, "AAA", "SENIOR", -1000 / 0.75)]
    da, db, dab = (drc.drc_non_securitisation(x).capital for x in (a, b, a + b))
    # Oracle: A alone: HBR 1/2 -> 50 - 25 = 25. B alone: no long -> 0. Together: HBR = 100 / 1,200 -> 50 - (50 + 5) / 12.
    assert close(da, F(25)) and close(db, F(0)) and close(dab, F(50) - F(55, 12))
    print(f"  desk A = {da:.4f}, desk B = {db:.4f}, sum = {da + db:.4f}; both desks together = {dab:.4f} (= 50 - 55/12)")
    # The other direction: desk C long 1,000 of an AAA name, alone 5; with desk A the HBR rises and the bank needs less.
    c = [DrcPosition("C", "v", "V", CORP, "AAA", "SENIOR", 1000 / 0.75)]
    dc, dac = drc.drc_non_securitisation(c).capital, drc.drc_non_securitisation(a + c).capital
    assert close(dc, F(5)) and close(dac, F(55) - F(1100, 1200) * 50)
    print(f"  desk C = {dc:.4f}; A + C together = {dac:.4f} < {da + dc:.4f}")
    return {"a": da, "b": db, "ab": dab, "c": dc, "ac": dac}


def main() -> None:
    gross_jtd_by_instrument()
    book = worked_book()
    maturity_examples()
    sec = securitisations()
    desks = non_subadditivity()
    # Numbers quoted in the note.
    assert book["exact_corp"] == (F(3869, 4769), F(67037857, 95380000)) and book["exact_sov"] == (F(296, 321), F(20979, 53500))
    assert close(book[CORP], book["exact_corp"][1]) and close(book[SOV], book["exact_sov"][1])
    assert round(book[CORP], 6) == 0.70285 and round(book[SOV], 6) == 0.392131
    assert round(book["total"], 6) == 1.094981 and round(book[f"hbr_{CORP}"], 6) == 0.811281 and round(book[f"hbr_{SOV}"], 6) == 0.922118
    assert round(sec["nonctp"], 6) == 1.718182 and round(desks["ab"], 4) == 45.4167 and round(desks["ac"], 4) == 9.1667
    print("\nAll note 11 numbers verified.")


if __name__ == "__main__":
    main()
