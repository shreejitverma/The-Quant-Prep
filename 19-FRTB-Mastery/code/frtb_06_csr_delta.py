"""Note 06: CSR delta for non-securitisations, securitisations outside the CTP and the CTP (MAR21.51 to MAR21.71).

Every capital number is computed by the engine (`frtb_engine.sa.sbm.sbm_capital`) and again by an oracle
written in this file from the MAR21 text: its own risk weight tables, its own Table 5, explicit loops and no
numpy, or by a closed form for two-factor cases.

Issuers, tranches and sensitivities are hypothetical. Sensitivities are CS01 per basis point, converted to
s_k = CS01 / 0.0001 (MAR21.20). A long bond or sold protection has a negative CS01. Reporting currency: USD.

Run: python 19-FRTB-Mastery/code/frtb_06_csr_delta.py
"""

from __future__ import annotations

import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))

from frtb_engine.core import RiskClass, RiskMeasure, Scenario, Sensitivity  # noqa: E402
from frtb_engine.sa.sbm import SbmConfig, gamma_matrix, sbm_capital  # noqa: E402

BP = 1e-4
SCENARIOS = (Scenario.MEDIUM, Scenario.HIGH, Scenario.LOW)
NS, CTP, SEC = RiskClass.CSR_NS, RiskClass.CSR_SEC_CTP, RiskClass.CSR_SEC_NONCTP

# ---------------------------------------------------------------------------
# Oracle parameters typed from MAR21.53, MAR21.57, MAR21.59 and MAR21.64 to MAR21.68
# ---------------------------------------------------------------------------

TYPED_NS_RW = [None, 0.005, 0.01, 0.05, 0.03, 0.03, 0.02, 0.015, 0.025, 0.02, 0.04, 0.12, 0.07, 0.085, 0.055, 0.05, 0.12, 0.015, 0.05]
TYPED_CTP_RW = [None, 0.04, 0.04, 0.08, 0.05, 0.04, 0.03, 0.02, 0.06, 0.13, 0.13, 0.16, 0.10, 0.12, 0.12, 0.12, 0.13]
TYPED_SEC_SENIOR = [None, 0.009, 0.015, 0.02, 0.02, 0.008, 0.012, 0.012, 0.014]

# Table 5 rows typed again as the full lower-left-inclusive grid (sector groups 1/9 ... 7/15, 8, 16, 17, 18), percent.
SECTORS = ("1/9", "2/10", "3/11", "4/12", "5/13", "6/14", "7/15", "8", "16", "17", "18")
TYPED_TABLE5 = (
    (100, 75, 10, 20, 25, 20, 15, 10, 0, 45, 45),
    (75, 100, 5, 15, 20, 15, 10, 10, 0, 45, 45),
    (10, 5, 100, 5, 15, 20, 5, 20, 0, 45, 45),
    (20, 15, 5, 100, 20, 25, 5, 5, 0, 45, 45),
    (25, 20, 15, 20, 100, 25, 5, 15, 0, 45, 45),
    (20, 15, 20, 25, 25, 100, 5, 20, 0, 45, 45),
    (15, 10, 5, 5, 5, 5, 100, 5, 0, 45, 45),
    (10, 10, 20, 5, 15, 20, 5, 100, 0, 45, 45),
    (0, 0, 0, 0, 0, 0, 0, 0, 100, 0, 0),
    (45, 45, 45, 45, 45, 45, 45, 45, 0, 100, 75),
    (45, 45, 45, 45, 45, 45, 45, 45, 0, 75, 100),
)


def sector_of(bucket: int) -> str:
    if bucket <= 7:
        return f"{bucket}/{bucket + 8}"
    if 9 <= bucket <= 15:
        return f"{bucket - 8}/{bucket}"
    return str(bucket)


def typed_gamma_ns(b: int, c: int) -> float:
    """MAR21.57: gamma = gamma(rating) x gamma(sector)."""
    if b == c:
        return 1.0
    rating = 1.0
    if b <= 15 and c <= 15 and ((b <= 8) != (c <= 8)):
        rating = 0.5
    return rating * TYPED_TABLE5[SECTORS.index(sector_of(b))][SECTORS.index(sector_of(c))] / 100.0


def typed_adjust(rho: float, scenario: Scenario) -> float:
    if scenario is Scenario.HIGH:
        return min(1.25 * rho, 1.0)
    if scenario is Scenario.LOW:
        return max(2.0 * rho - 1.0, 0.75 * rho)
    return rho


# A factor is (bucket, name, tenor, curve).
Factor = tuple[int, str, float, str]


def typed_rw(rc: RiskClass, f: Factor, covered_aa: frozenset[str]) -> float:
    b = f[0]
    if rc is NS:
        return 0.015 if b == 8 and f[1] in covered_aa else TYPED_NS_RW[b]
    if rc is CTP:
        return TYPED_CTP_RW[b]
    if b == 25:
        return 0.035
    base = TYPED_SEC_SENIOR[(b - 1) % 8 + 1]
    return base * (1.0 if b <= 8 else 1.25 if b <= 16 else 1.75)


def typed_rho(rc: RiskClass, f1: Factor, f2: Factor) -> float:
    if f1 == f2:
        return 1.0
    if rc is SEC:
        return (1.0 if f1[1] == f2[1] else 0.40) * (1.0 if f1[2] == f2[2] else 0.80) * (1.0 if f1[3] == f2[3] else 0.999)
    name = 1.0 if f1[1] == f2[1] else (0.80 if f1[0] in (17, 18) else 0.35)
    tenor = 1.0 if f1[2] == f2[2] else 0.65
    basis = 1.0 if f1[3] == f2[3] else (0.99 if rc is CTP else 0.999)
    return name * tenor * basis


def oracle(rc: RiskClass, book: list[tuple[Factor, float]], covered_aa: frozenset[str] = frozenset()) -> dict:
    other = {NS: 16, CTP: 16, SEC: 25}[rc]
    net: dict[Factor, float] = {}
    for f, cs01 in book:
        net[f] = net.get(f, 0.0) + cs01 / BP
    buckets: dict[int, list[tuple[Factor, float]]] = {}
    for f, s in net.items():
        buckets.setdefault(f[0], []).append((f, typed_rw(rc, f, covered_aa) * s))
    out = {}
    for scenario in SCENARIOS:
        kb, sb = {}, {}
        for b, items in buckets.items():
            if b == other:
                kb[b] = sum(abs(w) for _, w in items)
            else:
                total = 0.0
                for fi, wi in items:
                    for fj, wj in items:
                        total += wi * wj * (1.0 if fi == fj else typed_adjust(typed_rho(rc, fi, fj), scenario))
                kb[b] = math.sqrt(max(total, 0.0))
            sb[b] = sum(w for _, w in items)
        core = [b for b in kb if not (rc is SEC and b == other)]

        def gamma(b: int, c: int, scenario: Scenario = scenario) -> float:
            g = 0.0 if rc is SEC else typed_gamma_ns(b, c)
            return typed_adjust(g, scenario)

        def radicand(s: dict[int, float], core: list[int] = core, kb: dict[int, float] = kb, gamma=gamma) -> float:
            return sum(kb[b] ** 2 for b in core) + sum(gamma(b, c) * s[b] * s[c] for b in core for c in core if b != c)

        arg, used, alternative = radicand(sb), dict(sb), False
        if arg < 0.0:
            used = {b: max(min(sb[b], kb[b]), -kb[b]) for b in kb}
            arg, alternative = radicand(used), True
        capital = math.sqrt(max(arg, 0.0)) + (kb.get(other, 0.0) if rc is SEC else 0.0)
        out[scenario] = {"capital": capital, "kb": kb, "sb": sb, "used": used, "alternative": alternative}
    return out


# ---------------------------------------------------------------------------
# Engine helpers
# ---------------------------------------------------------------------------


def to_sens(rc: RiskClass, book: list[tuple[Factor, float]]) -> list[Sensitivity]:
    return [
        Sensitivity("CREDIT", f"T{i + 1}", rc, RiskMeasure.DELTA, str(b), name, f"{tenor:g}", curve, cs01 / BP)
        for i, ((b, name, tenor, curve), cs01) in enumerate(book)
    ]


def close(a: float, b: float, rel: float = 1e-10, abs_tol: float = 1e-6) -> bool:
    return math.isclose(a, b, rel_tol=rel, abs_tol=abs_tol)


def run(rc: RiskClass, book: list[tuple[Factor, float]], covered_aa: frozenset[str] = frozenset()) -> dict:
    config = SbmConfig(reporting_currency="USD", covered_bonds_aa=covered_aa)
    res = sbm_capital(to_sens(rc, book), config)
    ref = oracle(rc, book, covered_aa)
    for s in SCENARIOS:
        m = res.scenario(s).get(rc, RiskMeasure.DELTA)
        assert close(m.capital, ref[s]["capital"]), (rc, s, m.capital, ref[s]["capital"])
        assert m.alternative_sb == ref[s]["alternative"]
        for bucket in m.buckets:
            assert close(bucket.kb, ref[s]["kb"][int(bucket.bucket)])
            assert close(bucket.sb, ref[s]["used"][int(bucket.bucket)])
    medium = res.scenario(Scenario.MEDIUM).get(rc, RiskMeasure.DELTA)
    return {
        "res": res,
        "scen": {s.value: res.scenario(s).get(rc, RiskMeasure.DELTA).capital for s in SCENARIOS},
        "kb": {int(b.bucket): b.kb for b in medium.buckets},
        "sb": {int(b.bucket): b.sb for b in medium.buckets},
        "capital": res.capital,
        "binding": res.binding.value,
        "alternative": {s.value: res.scenario(s).get(rc, RiskMeasure.DELTA).alternative_sb for s in SCENARIOS},
    }


# ---------------------------------------------------------------------------
# The hypothetical credit desk
# ---------------------------------------------------------------------------

NS_BOOK: list[tuple[Factor, float]] = [
    ((3, "BANK-A", 5.0, "BOND"), -40_000.0),  # long senior bond
    ((3, "BANK-A", 5.0, "CDS"), 38_000.0),  # bought protection: the basis package
    ((3, "BANK-A", 3.0, "BOND"), -10_000.0),
    ((3, "BANK-B", 5.0, "BOND"), -25_000.0),
    ((6, "TELCO-C", 10.0, "BOND"), -30_000.0),
    ((11, "HYFIN-D", 5.0, "CDS"), -8_000.0),  # sold protection on a high-yield financial
    ((1, "SOV-E", 10.0, "BOND"), -50_000.0),
    ((8, "CB-F", 3.0, "BOND"), -20_000.0),  # covered bond rated AA
    ((17, "IG-INDEX", 5.0, "CDS"), 45_000.0),  # bought protection on an IG index (no look-through)
    ((16, "OTHER-G", 3.0, "BOND"), -5_000.0),
    ((16, "OTHER-H", 5.0, "CDS"), 3_000.0),
]
COVERED_AA = frozenset({"CB-F"})

SEC_BOOK: list[tuple[Factor, float]] = [
    ((1, "RMBS-PRIME-A1", 5.0, "BOND"), -15_000.0),
    ((9, "RMBS-PRIME-B", 5.0, "BOND"), -6_000.0),
    ((8, "CLO-AAA-1", 5.0, "BOND"), -12_000.0),
    ((8, "CLO-AAA-2", 3.0, "BOND"), 5_000.0),
    ((24, "CLO-BB-3", 5.0, "BOND"), -2_000.0),
    ((25, "OTHER-SEC", 3.0, "BOND"), -1_000.0),
]

CTP_BOOK: list[tuple[Factor, float]] = [
    ((4, "NAME-1", 5.0, "CDS"), 10_000.0),
    ((4, "NAME-1", 5.0, "BOND"), -10_000.0),
    ((4, "NAME-2", 5.0, "CDS"), -6_000.0),
    ((13, "NAME-3", 5.0, "CDS"), -4_000.0),
]


def ns_book() -> dict:
    out = run(NS, NS_BOOK, COVERED_AA)
    no_election = run(NS, NS_BOOK)
    out["no_election"] = no_election["capital"]
    medium = out["res"].scenario(Scenario.MEDIUM).get(NS, RiskMeasure.DELTA)
    ws = {(f.qualifier, f.label1, f.label2): f.weighted for f in medium.bucket("3").factors}
    out["ws_bank_a"] = (ws[("BANK-A", "5", "BOND")], ws[("BANK-A", "5", "CDS")])
    assert close(out["ws_bank_a"][0], 0.05 * -40_000.0 / BP) and close(out["ws_bank_a"][1], 0.05 * 38_000.0 / BP)
    assert close(out["kb"][16], 0.12 * (5_000.0 + 3_000.0) / BP)  # MAR21.56: sum of absolute weighted sensitivities
    # Closed form for the cross-bucket step, written with the gamma matrix typed here.
    ref = oracle(NS, NS_BOOK, COVERED_AA)[Scenario.MEDIUM]
    bs = sorted(ref["kb"])
    arg = sum(ref["kb"][b] ** 2 for b in bs) + sum(typed_gamma_ns(b, c) * ref["sb"][b] * ref["sb"][c] for b in bs for c in bs if b != c)
    assert close(math.sqrt(arg), out["scen"]["medium"])
    return out


def sec_book() -> dict:
    out = run(SEC, SEC_BOOK)
    # gamma = 0 across buckets 1 to 24 and bucket 25 is added outside the root: sqrt(sum K_b^2) + K_25.
    core = [k for b, k in out["kb"].items() if b != 25]
    assert close(out["scen"]["medium"], math.sqrt(sum(k * k for k in core)) + out["kb"][25])
    return out


def ctp_book() -> dict:
    return run(CTP, CTP_BOOK)


# ---------------------------------------------------------------------------
# Closed forms and parameter checks
# ---------------------------------------------------------------------------


def basis_packages() -> dict:
    """Equal and opposite bond and CDS CS01 on one name and tenor: K_b = |WS| sqrt(2 (1 - rho_basis))."""
    out = {}
    for rc, bucket, rw, rho in ((NS, 4, 0.03, 0.999), (CTP, 4, 0.05, 0.99)):
        book = [((bucket, "NAME-X", 5.0, "BOND"), -10_000.0), ((bucket, "NAME-X", 5.0, "CDS"), 10_000.0)]
        got = run(rc, book)
        ws = rw * 10_000.0 / BP
        for s in SCENARIOS:
            assert close(got["scen"][s.value], ws * math.sqrt(2.0 * (1.0 - typed_adjust(rho, s))), abs_tol=1e-4)
        out[rc.value] = {"ws": ws, **got["scen"]}
    return out


def footnote18() -> float:
    """MAR21.54 footnote 18: a five-year Apple bond against a ten-year Google CDS."""
    rho = 0.35 * 0.65 * 0.999
    got = run(NS, [((6, "APPLE", 5.0, "BOND"), 1.0), ((6, "GOOGLE", 10.0, "CDS"), 1.0)])
    w = 0.02 * 1.0 / BP
    assert close(got["scen"]["medium"], math.sqrt(2.0 * w * w * (1.0 + rho)))
    return rho


def gamma_examples() -> dict:
    pairs = {
        "3-11": (3, 11), "3-6": (3, 6), "3-14": (3, 14), "1-9": (1, 9), "8-1": (8, 1),
        "8-9": (8, 9), "16-3": (16, 3), "17-18": (17, 18), "3-17": (3, 17), "11-18": (11, 18),
    }  # fmt: skip
    out = {}
    for k, (b, c) in pairs.items():
        g = gamma_matrix(NS, RiskMeasure.DELTA, [str(b), str(c)], Scenario.MEDIUM)[0, 1]
        assert close(g, typed_gamma_ns(b, c))
        out[k] = float(g)
    return out


def gamma_psd() -> dict:
    buckets = list(range(1, 19))
    out = {}
    for s in SCENARIOS:
        typed = np.array([[1.0 if b == c else typed_adjust(typed_gamma_ns(b, c), s) for c in buckets] for b in buckets])
        engine = gamma_matrix(NS, RiskMeasure.DELTA, [str(b) for b in buckets], s) + np.eye(18)
        assert np.allclose(typed, engine, atol=1e-15)
        out[s.value] = float(np.linalg.eigvalsh(typed).min())
    return out


def alternative_spec() -> dict:
    """Four long IG financial names hedged with four short HY financial names, equal weighted sensitivities."""
    w = 1_000_000.0
    book = [((3, f"IGF-{i}", 5.0, "BOND"), -w / 0.05 * BP) for i in range(4)]
    book += [((11, f"HYF-{i}", 5.0, "CDS"), w / 0.12 * BP) for i in range(4)]
    got = run(NS, book)
    kb = {s: w * math.sqrt(4.0 + 12.0 * typed_adjust(0.35, s)) for s in SCENARIOS}
    raw = {s: 2.0 * kb[s] ** 2 - 2.0 * typed_adjust(0.5, s) * (4.0 * w) ** 2 for s in SCENARIOS}
    for s in SCENARIOS:
        if raw[s] >= 0.0:
            assert close(got["scen"][s.value], math.sqrt(raw[s])) and not got["alternative"][s.value]
        else:
            clipped = 2.0 * kb[s] ** 2 - 2.0 * typed_adjust(0.5, s) * kb[s] ** 2
            assert close(got["scen"][s.value], math.sqrt(clipped)) and got["alternative"][s.value]
    return {"w": w, "kb_medium": kb[Scenario.MEDIUM], "kb_high": kb[Scenario.HIGH], "raw": {s.value: raw[s] for s in SCENARIOS}, **got}


def sec_weights() -> dict:
    return {
        "b9": typed_rw(SEC, (9, "", 0.0, ""), frozenset()),
        "b17": typed_rw(SEC, (17, "", 0.0, ""), frozenset()),
        "b24": typed_rw(SEC, (24, "", 0.0, ""), frozenset()),
        "b16": typed_rw(SEC, (16, "", 0.0, ""), frozenset()),
    }


def same_issuer_two_tranches() -> float:
    """FAQ1 to MAR21.68: two tranches of one issuer, same tenor and curve, still correlate at 40%."""
    got = run(SEC, [((1, "DEAL-X-A", 5.0, "BOND"), -10_000.0), ((1, "DEAL-X-B", 5.0, "BOND"), 10_000.0)])
    w = 0.009 * 10_000.0 / BP
    assert close(got["scen"]["medium"], w * math.sqrt(2.0 * (1.0 - 0.40)))
    return got["scen"]["medium"]


QUOTED: dict[str, object] = {
    "ns_kb": {1: 2500000, 3: 15066096, 6: 6000000, 8: 3000000, 11: 9600000, 16: 9600000, 17: 6750000},
    "ns_sb": {1: -2500000, 3: -18500000, 6: -6000000, 8: -3000000, 11: -9600000, 16: -2400000, 17: 6750000},
    "ns_scen": {"medium": 23566496, "high": 24029754, "low": 23093948},
    "ns_capital": 24029754,
    "ns_binding": "high",
    "ns_no_election": 24673702,
    "ws_bank_a": [-20000000, 19000000],
    "sec_kb": {1: 1350000, 8: 1599925, 9: 675000, 24: 490000, 25: 350000},
    "sec_scen": {"medium": 2603438, "high": 2561295, "low": 2644808},
    "sec_binding": "low",
    "ctp_kb": {4: 3065126, 13: 4800000},
    "ctp_sb": {4: -3000000, 13: -4800000},
    "ctp_scen": {"medium": 5942643, "high": 5958922, "low": 5926318},
    "ctp_binding": "high",
    "basis_ns": {"ws": 3000000, "medium": 134164, "high": 0, "low": 189737},
    "basis_ctp": {"ws": 5000000, "medium": 707107, "high": 0, "low": 1000000},
    "fn18_rho": 0.2272725,
    "gamma": {
        "3-11": 0.5,
        "3-6": 0.2,
        "3-14": 0.1,
        "1-9": 0.5,
        "8-1": 0.1,
        "8-9": 0.05,
        "16-3": 0.0,
        "17-18": 0.75,
        "3-17": 0.45,
        "11-18": 0.45,
    },
    "gamma_min_eig": {"medium": -0.22029, "high": -0.525362, "low": 0.084783},
    "alt_kb": [2863564, 3041381],
    "alt_raw": {"medium": 400000000000, "high": -1500000000000, "low": 2300000000000},
    "alt_scen": {"medium": 632456, "high": 2633913, "low": 1516575},
    "alt_flags": {"medium": False, "high": True, "low": False},
    "alt_binding": "high",
    "sec_rw_pct": {"b9": 1.125, "b17": 1.575, "b24": 2.45, "b16": 1.75},
    "two_tranches": 985901,
    "basis_pct_of_leg": [4.47, 14.1],
    "basis_ctp_over_ns": 5.27,
    "alt_high_over_medium": 4.2,
    "ctp_gamma_4_13": 0.1,
}


def report() -> dict[str, object]:
    ns = ns_book()
    sec = sec_book()
    ctp = ctp_book()
    basis = basis_packages()
    g = gamma_examples()
    psd = gamma_psd()
    alt = alternative_spec()
    sw = sec_weights()
    r0 = lambda x: round(float(x))  # noqa: E731
    return {
        "ns_kb": {k: r0(v) for k, v in sorted(ns["kb"].items())},
        "ns_sb": {k: r0(v) for k, v in sorted(ns["sb"].items())},
        "ns_scen": {k: r0(v) for k, v in ns["scen"].items()},
        "ns_capital": r0(ns["capital"]),
        "ns_binding": ns["binding"],
        "ns_no_election": r0(ns["no_election"]),
        "ws_bank_a": [r0(x) for x in ns["ws_bank_a"]],
        "sec_kb": {k: r0(v) for k, v in sorted(sec["kb"].items())},
        "sec_scen": {k: r0(v) for k, v in sec["scen"].items()},
        "sec_binding": sec["binding"],
        "ctp_kb": {k: r0(v) for k, v in sorted(ctp["kb"].items())},
        "ctp_sb": {k: r0(v) for k, v in sorted(ctp["sb"].items())},
        "ctp_scen": {k: r0(v) for k, v in ctp["scen"].items()},
        "ctp_binding": ctp["binding"],
        "basis_ns": {k: r0(v) for k, v in basis["CSR_NS"].items()},
        "basis_ctp": {k: r0(v) for k, v in basis["CSR_SEC_CTP"].items()},
        "fn18_rho": round(footnote18(), 7),
        "gamma": {k: round(v, 4) for k, v in g.items()},
        "gamma_min_eig": {k: round(v, 6) for k, v in psd.items()},
        "alt_kb": [r0(alt["kb_medium"]), r0(alt["kb_high"])],
        "alt_raw": {k: r0(v) for k, v in alt["raw"].items()},
        "alt_scen": {k: r0(v) for k, v in alt["scen"].items()},
        "alt_flags": alt["alternative"],
        "alt_binding": alt["binding"],
        "sec_rw_pct": {k: round(v * 100, 4) for k, v in sw.items()},
        "two_tranches": r0(same_issuer_two_tranches()),
        "basis_pct_of_leg": [
            round(basis["CSR_NS"]["medium"] / basis["CSR_NS"]["ws"] * 100, 2),
            round(basis["CSR_SEC_CTP"]["medium"] / basis["CSR_SEC_CTP"]["ws"] * 100, 1),
        ],
        "basis_ctp_over_ns": round(basis["CSR_SEC_CTP"]["medium"] / basis["CSR_NS"]["medium"], 2),
        "alt_high_over_medium": round(alt["scen"]["high"] / alt["scen"]["medium"], 1),
        "ctp_gamma_4_13": float(gamma_matrix(CTP, RiskMeasure.DELTA, ["4", "13"], Scenario.MEDIUM)[0, 1]),
    }


def main() -> None:
    got = report()
    for key, value in got.items():
        print(f"{key}: {value}")
    if QUOTED:
        for key, value in QUOTED.items():
            assert got[key] == value, (key, got[key], value)
        assert set(QUOTED) == set(got)
        print("\nAll note 06 numbers verified.")


if __name__ == "__main__":
    main()
