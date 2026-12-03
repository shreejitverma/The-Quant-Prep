"""Latency arithmetic for 12-Quant-Development/03-Low-Latency-Engineering.md.

Every number printed here is quoted in the note and asserted below, each by a second route:
1. Ethernet serialization delay (frame bits / line rate) and the wire slot with preamble and
   inter-frame gap: float formula against exact `fractions.Fraction` arithmetic in picoseconds,
   and the slot against the frame rate it implies.
2. Propagation delay in fibre (stated group index 1.468) versus free space and air: delay per km
   against the distance light covers in the quoted time.
3. Tail amplification, P(at least one of k independent stages exceeds its own p99): the
   complement rule against the exact binomial sum over 1..k slow stages.
4. Queueing: M/M/1 mean time in system S / (1 - rho) against the stationary queue-length
   distribution with Little's law, and against a seeded Lindley-recursion simulation.
5. An illustrative tick-to-trade budget built from stated assumptions (hypothetical inputs).
6. TLB reach for a hypothetical TLB size.
Each quoted literal is asserted as a string at the rounding the note uses.

Run: python3 12-Quant-Development/code/python/qd_latency_budget.py
"""

from __future__ import annotations

import math
import random
from fractions import Fraction

C_KM_PER_S = 299_792.458  # speed of light in vacuum, exact by definition of the metre
FIBRE_GROUP_INDEX = 1.468  # stated assumption: about the group index of standard single-mode fibre at 1550 nm
AIR_INDEX = 1.0003  # stated assumption: air near sea level
PREAMBLE_BYTES = 8  # 7 bytes of preamble plus the start-of-frame delimiter
INTERFRAME_GAP_BYTES = 12
SEED = 20261202


def serialization_ns(frame_bytes: int, gbps: float) -> float:
    """Time from the first to the last bit of the frame passing a point on the wire."""
    return frame_bytes * 8 / gbps  # bits / (Gbit/s) = ns


def slot_ns(frame_bytes: int, gbps: float) -> float:
    """Wire time one frame occupies including preamble and the mandatory inter-frame gap."""
    return (frame_bytes + PREAMBLE_BYTES + INTERFRAME_GAP_BYTES) * 8 / gbps


def propagation_us_per_km(index: float) -> float:
    return index / C_KM_PER_S * 1e6


def p_any_stage_over_p99(k: int, q: float = 0.99) -> float:
    return 1.0 - q**k


def mm1_time_in_system_ns(service_ns: float, utilization: float) -> float:
    """Mean time in an M/M/1 system: W = 1 / (mu - lambda) = service / (1 - rho)."""
    return service_ns / (1.0 - utilization)


def mm1_via_little(service_ns: float, utilization: float) -> float:
    """Second route: mean number in system from P(N = n) = (1 - rho) rho^n, then W = L / lambda."""
    mean_in_system = 0.0
    p = 1.0 - utilization
    for n in range(1, 20_000):
        p *= utilization
        mean_in_system += n * p
    return mean_in_system / (utilization / service_ns)


def mm1_simulated(service_ns: float, utilization: float, n: int, rng: random.Random) -> tuple[float, float]:
    """Third route: Lindley recursion; returns the mean time in system and a batch-means standard error."""
    arrival_rate = utilization / service_ns
    wait = 0.0
    batches = 50
    per_batch = n // batches
    means = []
    for _ in range(batches):
        acc = 0.0
        for _ in range(per_batch):
            service = rng.expovariate(1.0 / service_ns)
            acc += wait + service
            wait = max(0.0, wait + service - rng.expovariate(arrival_rate))
        means.append(acc / per_batch)
    mean = sum(means) / batches
    var = sum((m - mean) ** 2 for m in means) / (batches - 1)
    return mean, math.sqrt(var / batches)


def main() -> None:
    print("1. serialization delay and wire slot (ns)")
    ser = {}
    for frame in (64, 1500):
        for gbps in (1, 10, 25):
            ser[(frame, gbps)] = serialization_ns(frame, gbps)
            exact_ps = Fraction(frame * 8 * 1000, gbps)  # bits x 1000 ps per bit at 1 Gbit/s, divided by the rate
            assert exact_ps.denominator == 1 and round(ser[(frame, gbps)] * 1000) == exact_ps
            print(f"   serialization_ns[{frame} bytes, {gbps} GbE] = {ser[(frame, gbps)]:.2f}")
    quoted = {(64, 1): "512.00", (64, 10): "51.20", (64, 25): "20.48", (1500, 1): "12000.00", (1500, 10): "1200.00", (1500, 25): "480.00"}
    assert {key: f"{value:.2f}" for key, value in ser.items()} == quoted
    slot = slot_ns(64, 10)
    frames_per_s = 10e9 / ((64 + 20) * 8)  # second route: line rate over bits per slot
    print(f"   slot_ns[64 bytes, 10 GbE] = {slot:.1f}")
    print(f"   max_frames_per_s[64 bytes, 10 GbE] = {frames_per_s:,.0f}")
    assert f"{slot:.1f}" == "67.2" and math.isclose(1e9 / slot, frames_per_s)
    assert f"{frames_per_s:,.0f}" == "14,880,952" and f"{frames_per_s / 1e6:.2f}" == "14.88"

    print("2. propagation delay")
    fibre = propagation_us_per_km(FIBRE_GROUP_INDEX)
    vacuum = propagation_us_per_km(1.0)
    air = propagation_us_per_km(AIR_INDEX)
    print(f"   fibre_us_per_km = {fibre:.3f}")
    print(f"   free_space_us_per_km = {vacuum:.3f}")
    print(f"   air_us_per_km = {air:.3f}")
    assert (f"{fibre:.3f}", f"{vacuum:.3f}", f"{air:.3f}") == ("4.897", "3.336", "3.337")
    # Second route: the distance light covers in the quoted time must be 1 km to the quoted precision.
    assert abs(4.897e-6 * C_KM_PER_S / FIBRE_GROUP_INDEX - 1) < 1e-4 and abs(3.336e-6 * C_KM_PER_S - 1) < 2e-4
    fibre_1000_ms = 1000 * fibre / 1000
    print(f"   fibre_1000_km_ms = {fibre_1000_ms:.3f}")
    assert f"{fibre_1000_ms:.3f}" == "4.897"
    saving = 1 - vacuum / fibre
    air_saving = 1 - air / fibre
    print(f"   free_space_saving = {saving:.1%}")
    print(f"   air_saving = {air_saving:.1%}")
    assert f"{saving:.1%}" == "31.9%" and f"{air_saving:.1%}" == "31.9%"
    assert math.isclose(saving, 1 - 1 / FIBRE_GROUP_INDEX)  # the speed of light cancels
    ratio = fibre_1000_ms * 1e6 / ser[(64, 10)]
    print(f"   fibre_1000_km_over_serialization_64B_10GbE = {ratio:,.0f}")
    assert f"{ratio:,.0f}" == "95,639"
    assert round(Fraction(1000) * Fraction("1.468") / Fraction("299792.458") * 10**9 / Fraction("51.2")) == 95_639

    print("3. tail amplification: P(at least one of k independent stages exceeds its own p99)")
    tails = {k: p_any_stage_over_p99(k) for k in (1, 5, 10, 100)}
    slow = Fraction(1, 100)
    for k, p in tails.items():
        binomial = sum(math.comb(k, j) * slow**j * (1 - slow) ** (k - j) for j in range(1, k + 1))  # exact, term by term
        print(f"   p_any_slow[k = {k}] = {p:.2%}")
        assert math.isclose(p, float(binomial), rel_tol=1e-12)
    assert [f"{tails[k]:.2%}" for k in (1, 5, 10, 100)] == ["1.00%", "4.90%", "9.56%", "63.40%"]

    print("4. M/M/1 mean time in system, service 300 ns")
    mm1 = {rho: mm1_time_in_system_ns(300.0, rho) for rho in (0.5, 0.6, 0.9, 0.99)}
    for rho, w in mm1.items():
        print(f"   time_in_system_ns[rho = {rho}] = {w:,.0f}")
        assert math.isclose(w, mm1_via_little(300.0, rho), rel_tol=1e-9)
    assert [f"{w:,.0f}" for w in mm1.values()] == ["600", "750", "3,000", "30,000"]
    rng = random.Random(SEED)
    for rho, n in ((0.5, 400_000), (0.6, 400_000)):
        sim, se = mm1_simulated(300.0, rho, n, rng)
        print(f"   simulated_time_in_system_ns[rho = {rho}] = {sim:.1f} (standard error {se:.1f}, seed {SEED})")
        assert abs(sim - mm1[rho]) < 4 * se and se < 0.02 * mm1[rho]

    print("5. illustrative software tick-to-trade budget (hypothetical inputs, not measurements)")
    budget_ns = {
        "NIC to user space via kernel bypass": 800,
        "decode one market-data message": 100,
        "update order book": 150,
        "strategy decision": 500,
        "pre-trade risk checks": 200,
        "encode order and hand to NIC": 250,
    }
    total = sum(budget_ns.values())
    for stage, ns in budget_ns.items():
        print(f"   share[{stage}] = {ns / total:.1%} ({ns} ns)")
    print(f"   total_ns = {total}")
    assert total == 2000
    assert [f"{ns / total:.1%}" for ns in budget_ns.values()] == ["40.0%", "5.0%", "7.5%", "25.0%", "10.0%", "12.5%"]
    assert sum(Fraction(ns, total) for ns in budget_ns.values()) == 1

    print("6. TLB reach of a hypothetical 1536-entry TLB = entries x page size")
    entries = 1536
    reach = {name: entries * size for name, size in (("4 KiB", 4 << 10), ("16 KiB", 16 << 10), ("2 MiB", 2 << 20), ("1 GiB", 1 << 30))}
    for name, r in reach.items():
        print(f"   reach_MiB[{name} pages] = {r / (1 << 20):,.0f}")
    assert reach["4 KiB"] == 6 << 20 and reach["16 KiB"] == 24 << 20
    assert reach["2 MiB"] == 3 << 30 and reach["1 GiB"] == 1536 << 30
    print(f"   reach_ratio_2MiB_over_4KiB = {reach['2 MiB'] // reach['4 KiB']}")
    assert reach["2 MiB"] // reach["4 KiB"] == (2 << 20) // (4 << 10) == 512
    print("all assertions passed")


if __name__ == "__main__":
    main()
