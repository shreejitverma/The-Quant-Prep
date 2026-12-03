"""Coordinated omission, computed: one server stall seen by three measurement methods.

Used by 12-Quant-Development/03-Low-Latency-Engineering.md.
Hypothetical scenario, no randomness, exact integer microseconds: a single FIFO server takes 50 us
per request and freezes for 2 s starting at t = 30 s; the load generator intends one request every
1 ms for 60 s.

- Closed loop (the naive benchmark): the generator waits for each response before sending the next,
  sending at the next scheduled slot at or after the response; slots missed during the stall are
  silently skipped, and latency is measured from the actual send time.
- Open loop (the reference): every request is issued at its intended time and latency is measured
  from the intended time, so requests queued behind the stall are counted.
- Corrected closed loop: the closed-loop samples post-processed the way HdrHistogram's
  recordValueWithExpectedInterval does it: a recorded value v above the expected interval I also
  records v - I, v - 2I, ... for as long as the back-filled value is at least I.

Independent routes (the simulations are never compared with themselves):
- every simulated statistic is asserted against a closed form derived by hand in `closed_forms`
  (arithmetic series and rank counting, in exact integers and fractions);
- the HdrHistogram-style correction is asserted against that closed form and against the open-loop
  reference, which it approximates but does not equal;
- each literal the note quotes is asserted as a string at the rounding the note uses.

Run: python3 12-Quant-Development/code/python/qd_coordinated_omission.py
"""

from __future__ import annotations

from fractions import Fraction

RUN_US = 60_000_000
INTERVAL_US = 1_000
SERVICE_US = 50
STALL_START_US = 30_000_000
STALL_END_US = 32_000_000
N_SLOTS = RUN_US // INTERVAL_US
SLOW_US = 10_000  # "slow request" threshold quoted in the note: 10 ms


def serve(arrival: int, server_free: int) -> int:
    """Completion time of a request arriving at `arrival` to a FIFO server free from `server_free`."""
    start = max(arrival, server_free)
    if STALL_START_US <= start < STALL_END_US:
        start = STALL_END_US
    return start + SERVICE_US


def closed_loop() -> list[int]:
    latencies = []
    server_free = 0
    slot = 0
    while slot < N_SLOTS:
        send = slot * INTERVAL_US
        done = serve(send, server_free)
        server_free = done
        latencies.append(done - send)
        slot = max(slot + 1, -(-done // INTERVAL_US))  # next slot at or after the response
    return latencies


def open_loop() -> list[int]:
    latencies = []
    server_free = 0
    for slot in range(N_SLOTS):
        arrival = slot * INTERVAL_US
        done = serve(arrival, server_free)
        server_free = done
        latencies.append(done - arrival)
    return latencies


def expected_interval_correction(samples: list[int], interval: int) -> list[int]:
    """HdrHistogram recordValueWithExpectedInterval semantics applied to a list of samples."""
    out = []
    for v in samples:
        out.append(v)
        missing = v - interval
        while missing >= interval:
            out.append(missing)
            missing -= interval
    return out


def nearest_rank(q_milli: int, n: int) -> int:
    """1-based nearest rank ceil(q% of n), with q given in thousandths of a percent (exact)."""
    return max(1, -(-q_milli * n // 100_000))


def pct(sample: list[int], q_milli: int) -> int:
    s = sorted(sample)
    return s[nearest_rank(q_milli, len(s)) - 1]


def stats(sample: list[int]) -> dict[str, Fraction]:
    return {
        "n": Fraction(len(sample)),
        "mean": Fraction(sum(sample), len(sample)),
        "p50": Fraction(pct(sample, 50_000)),
        "p99": Fraction(pct(sample, 99_000)),
        "p999": Fraction(pct(sample, 99_900)),
        "max": Fraction(max(sample)),
        "slow": Fraction(sum(1 for x in sample if x > SLOW_US)),
    }


def tail_stats(n_fast: int, peak: int, step: int, n_tail: int) -> dict[str, Fraction]:
    """Statistics of n_fast samples equal to SERVICE_US plus the tail peak - k * step for k < n_tail.

    Derived by hand, without sorting: the tail is an arithmetic series, every tail value exceeds
    the fast value, so the m-th largest sample is peak - (m - 1) * step whenever m <= n_tail.
    """
    assert peak - (n_tail - 1) * step > SERVICE_US
    n = n_fast + n_tail
    tail_sum = n_tail * peak - step * n_tail * (n_tail - 1) // 2

    def quantile(q_milli: int) -> int:
        above = n - nearest_rank(q_milli, n)  # samples strictly above the ranked one
        return peak - above * step if above < n_tail else SERVICE_US

    # Tail samples above the slow threshold: peak - k * step > SLOW_US, k = 0 .. ceil(.) - 1.
    slow = min(n_tail, -(-(peak - SLOW_US) // step))
    return {
        "n": Fraction(n),
        "mean": Fraction(n_fast * SERVICE_US + tail_sum, n),
        "p50": Fraction(quantile(50_000)),
        "p99": Fraction(quantile(99_000)),
        "p999": Fraction(quantile(99_900)),
        "max": Fraction(peak),
        "slow": Fraction(slow),
    }


def closed_forms() -> dict[str, dict[str, Fraction]]:
    stall = STALL_END_US - STALL_START_US
    peak = stall + SERVICE_US  # the request that arrives as the stall starts
    slots_before = STALL_START_US // INTERVAL_US  # slots 0 .. 29,999
    # Closed loop: one request sees the stall; the next send is the first slot at or after its response.
    resume_slot = -(-(STALL_END_US + SERVICE_US) // INTERVAL_US)
    naive = tail_stats(slots_before + (N_SLOTS - resume_slot), peak, 1, 1)
    # Open loop: request k after the stall starts arrives k intervals later and completes k service
    # times after the first, so it waits peak - k * (interval - service) until the backlog is gone.
    drain = INTERVAL_US - SERVICE_US
    backlog = -(-(peak - SERVICE_US) // drain)  # requests with latency above the service time
    reference = tail_stats(N_SLOTS - backlog, peak, drain, backlog)
    # Correction: the peak sample is back-filled with peak - j * interval while that is >= interval.
    filled = (peak - INTERVAL_US) // INTERVAL_US
    corrected = tail_stats(naive["n"].numerator - 1, peak, INTERVAL_US, 1 + filled)
    return {"closed loop": naive, "open loop": reference, "corrected": corrected}


def ms(x: Fraction) -> str:
    return f"{float(x / 1000):.4f}"


def main() -> None:
    simulated = {
        "closed loop": stats(closed_loop()),
        "open loop": stats(open_loop()),
        "corrected": stats(expected_interval_correction(closed_loop(), INTERVAL_US)),
    }
    derived = closed_forms()
    for name, s in simulated.items():
        print(
            f"{name}: samples = {int(s['n'])}, mean_ms = {ms(s['mean'])}, p50_ms = {ms(s['p50'])}, p99_ms = {ms(s['p99'])}, "
            f"p99.9_ms = {ms(s['p999'])}, max_ms = {ms(s['max'])}, over_10ms = {int(s['slow'])}"
        )
        assert s == derived[name], (name, s, derived[name])  # simulation against the hand derivation, exact

    naive, reference, corrected = simulated["closed loop"], simulated["open loop"], simulated["corrected"]

    # Literals quoted in the note, at the note's rounding.
    def row(s: dict[str, Fraction]) -> tuple[int, str, str, str, str, int]:
        return (int(s["n"]), ms(s["mean"]), ms(s["p99"]), ms(s["p999"]), ms(s["max"]), int(s["slow"]))

    assert row(naive) == (58_000, "0.0845", "0.0500", "0.0500", "2000.0500", 1), row(naive)
    assert row(reference) == (60_000, "35.1544", "1430.0500", "1943.0500", "2000.0500", 2_095), row(reference)
    assert row(corrected) == (59_999, "33.4006", "1401.0500", "1941.0500", "2000.0500", 1_991), row(corrected)
    assert ms(naive["p50"]) == ms(reference["p50"]) == ms(corrected["p50"]) == "0.0500"

    understated = reference["p99"] / naive["p99"]
    print(f"open-loop p99 / closed-loop p99 = {float(understated):,.0f}")
    assert understated == 28_601

    # The correction is an approximation: it assumes the server answers on schedule the moment the
    # stall ends, while the real backlog drains at (interval - service) per request.
    gap = 1 - corrected["p99"] / reference["p99"]
    print(f"corrected p99 below open-loop p99 by = {float(gap):.1%}")
    assert corrected["p99"] < reference["p99"] and f"{float(gap):.1%}" == "2.0%"
    assert naive["slow"] < corrected["slow"] < reference["slow"]
    print("all assertions passed")


if __name__ == "__main__":
    main()
