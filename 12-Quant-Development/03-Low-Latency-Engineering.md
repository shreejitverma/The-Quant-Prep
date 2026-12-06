---
type: concept
track: [quant-dev]
tier: core
status: solid
prereqs: [cpp-for-trading-systems]
est_hours: 10
sources: [Hennessy and Patterson - Computer Architecture - A Quantitative Approach 6th ed (Morgan Kaufmann 2017) ch 2 and appendix B, Drepper - What Every Programmer Should Know About Memory (2007), Gregg - Systems Performance 2nd ed (Addison-Wesley 2020) ch 6-7 and 10, Dean and Barroso - The Tail at Scale (CACM 2013), Tene - How NOT to Measure Latency (Strange Loop 2015), HdrHistogram (hdrhistogram.org) recordValueWithExpectedInterval, IEEE 802.3 (preamble and inter-packet gap), Intel 64 and IA-32 Architectures Optimization Reference Manual (spatial prefetcher), Cook - When a Microsecond Is an Eternity (CppCon 2017), Commission Delegated Regulation (EU) 2025/1155 Articles 13 25 and 26 and Annex IV Table 2, IEEE 1588-2019 Precision Time Protocol, DPDK Programmer's Guide (dpdk.org), AMD Solarflare OpenOnload and ef_vi documentation, Linux kernel admin-guide kernel-parameters (isolcpus nohz_full rcu_nocbs), Intel 64 and IA-32 Architectures Software Developer Manual - RDTSC and RDTSCP instruction reference and invariant TSC]
---

# Low-Latency Engineering

## TL;DR

- Tick-to-trade latency is a budget across wire, NIC, kernel or bypass, decode, book, strategy, risk and encode; you can only cut what you measure, stage by stage, as percentiles.
- Memory dominates: a dependent load that hits L1 cost about 1.1 ns on the test machine (one laptop, machine-dependent), one that misses to DRAM about 105 to 115 ns in a quiet session; keep the hot working set small and contiguous.
- Data written by different threads must live on different cache lines; on the test machine two threads incrementing counters 8 bytes apart ran about 3.8 times slower than counters 128 or more bytes apart.
- Predictable branches are nearly free and unpredictable ones cost several nanoseconds each; on the test machine the same loop ran about 9.6 times faster on sorted data.
- Remove the OS from the hot path: isolate and pin cores, busy-poll, kernel bypass (DPDK, OpenOnload, ef_vi), huge pages, locked memory, no interrupts on trading cores.
- Report p50, p99, p99.9 and max from a histogram, timestamp at the wire (hardware or PTP-disciplined clocks), and beware coordinated omission: a closed-loop benchmark understated the p99 of a stalled server by a factor of 28,601 in the hypothetical scenario simulated below.

## Learning objectives

- Explain cache hierarchy, false sharing, branch prediction and NUMA effects.
- Tune the OS: core isolation, pinning, huge pages, interrupts.
- Measure latency correctly: percentiles, coordinated omission, timestamping.
- Build a tick-to-trade latency budget and reason about which stage to attack.
- Describe kernel bypass accurately (DPDK, OpenOnload, ef_vi) and when each is used.

## Core concepts

### Anatomy of tick-to-trade

Tick-to-trade is the time from a market-data packet arriving at the NIC to the resulting order leaving it; a common convention measures from the last bit in to the first bit out, and you should state which convention a quoted figure uses.

```mermaid
flowchart LR
    W[Wire in] --> N[NIC RX and timestamp]
    N --> K[Kernel stack or kernel bypass]
    K --> D[Decode feed message]
    D --> B[Update order book]
    B --> S[Strategy decision]
    S --> R[Pre-trade risk checks]
    R --> E[Encode order]
    E --> T[NIC TX]
    T --> O[Wire out]
```

An illustrative software budget (every input is an assumption chosen to show the method, not a measurement of any firm), from [qd_latency_budget.py](code/python/qd_latency_budget.py):

| Stage | ns | Share |
| :--- | ---: | ---: |
| NIC to user space via kernel bypass | 800 | 40.0% |
| Decode one market-data message | 100 | 5.0% |
| Update order book | 150 | 7.5% |
| Strategy decision | 500 | 25.0% |
| Pre-trade risk checks | 200 | 10.0% |
| Encode order and hand to NIC | 250 | 12.5% |
| Total | 2000 | 100% |

The method matters more than the numbers: instrument every boundary, attack the largest share first, and remember that the wire itself costs time.
Serialization delay is the time between the first and the last bit of a frame passing a point on the wire, $\text{frame bytes} \times 8 / \text{rate}$:

| Frame | 1 GbE | 10 GbE | 25 GbE |
| :--- | ---: | ---: | ---: |
| 64 bytes | 512.00 ns | 51.20 ns | 20.48 ns |
| 1500 bytes | 12,000.00 ns | 1,200.00 ns | 480.00 ns |

On the wire each frame is also preceded by 8 bytes of preamble and start-of-frame delimiter and followed by an inter-frame gap of at least 12 bytes, so a 64-byte frame occupies a slot of $(64 + 20) \times 8 / 10 = 67.2$ ns at 10 GbE.
That slot is not latency for one frame, but it caps the rate at 14,880,952 frames per second (the familiar 14.88 Mpps), and a frame queued behind another waits for it.
A store-and-forward switch adds a full serialization per hop, because it must receive the whole frame before sending it; cut-through switches start forwarding after the header.
Propagation in fibre with a group index of 1.468 (a stated assumption, about the figure fibre makers publish for standard single-mode fibre at 1550 nm) is 4.897 µs per km, against 3.336 µs per km in free space, so a line-of-sight radio path saves 31.9% of the fibre delay over the same distance (more in practice, because fibre routes are longer than the straight line).

### The memory hierarchy

Each level is larger and slower; a miss at one level costs the latency of the next.
The pointer-chasing benchmark in [latency_lab.cpp](code/cpp/latency_lab.cpp) builds a random single cycle (Sattolo's algorithm, verified by the program) through a working set, one node per 128-byte block, so every load depends on the previous one and the prefetcher cannot predict the next address.
Measured on an Apple M3 Pro (6 performance and 6 efficiency cores; performance-core L1D 128 KiB and shared L2 16 MiB, 128-byte cache lines and 16 KiB pages, as reported by `sysctl`), Apple clang 21 at `-O2`, threads not pinned.
Every timing in this note from that program is a single-session observation on that laptop, not a constant: the program asserts only orderings (DRAM slower than L1, shared line slower than separate lines, random branches slower than sorted), and you reproduce the figures with `clang++ -std=c++20 -O2 -pthread latency_lab.cpp -o latency_lab && ./latency_lab` from `code/cpp`.
One run:

| Working set | ns per dependent load | Where it lives |
| ---: | ---: | :--- |
| 16 KiB | 1.11 | L1 |
| 64 KiB | 1.09 | L1 |
| 256 KiB | 4.87 | L2 |
| 1 MiB | 6.61 | L2 |
| 4 MiB | 8.61 | L2 |
| 16 MiB | 25.51 | At L2 capacity: partly L2, partly DRAM |
| 64 MiB | 106.24 | DRAM (and probably TLB misses) |
| 256 MiB | 113.55 | DRAM (and probably TLB misses) |

Across five runs in that session the 16 MiB point ranged from 20.37 to 93.94 ns and the 1 MiB point from 6.11 to 12.74 ns; in a later session with the machine heavily loaded, the 16 MiB point read 84 to 115 ns and the 64 MiB and 256 MiB points 113 to 272 ns, while the L1 points stayed between 1.1 and 1.9 ns.
The likely reason is that the L2 is shared by the six performance cores (`hw.perflevel0.cpusperl2: 6`), so other processes evict your lines: on a shared host your cache is not yours.
For scale, the widely copied "latency numbers every programmer should know" list (Peter Norvig, after Jeff Dean) gives 0.5 ns for an L1 reference, 7 ns for L2 and 100 ns for main memory: order-of-magnitude figures for hardware of around 2010, not measurements of any current machine.
Rules that follow: keep the per-message working set in L1 and L2; prefer arrays and struct-of-arrays to pointer-based structures; preallocate and reuse (a freed, recently used slot is cache-warm); avoid touching cold data on the hot path, including logging buffers.

### TLBs and huge pages

Virtual addresses are translated through page tables, cached in the TLB.
TLB reach is entries times page size: a hypothetical 1536-entry TLB covers 6 MiB with 4 KiB pages, 24 MiB with 16 KiB pages, 3 GiB with 2 MiB pages and 1536 GiB with 1 GiB pages.
Large order books, hash maps and memory pools spread over many 4 KiB pages pay a page walk on top of the cache miss.
On Linux, back hot allocations with explicit huge pages (`hugetlbfs`, `mmap` with `MAP_HUGETLB`) or `madvise(MADV_HUGEPAGE)`; transparent huge pages in `always` mode can cause latency spikes when the kernel compacts memory in the background, so trading hosts usually set them to `madvise` or `never`.
Lock memory with `mlockall(MCL_CURRENT | MCL_FUTURE)` and touch every page at startup so no page fault happens during trading.

### False sharing

Caches keep lines coherent: before a core writes a line it must own it exclusively, invalidating copies elsewhere.
Two threads writing different variables in the same line therefore bounce the line between cores although they share no data.
Measured by [latency_lab.cpp](code/cpp/latency_lab.cpp) (two threads, relaxed `fetch_add` on their own counter, median of 5 repetitions, same machine and run as above, machine-dependent):

| Distance between the counters | ns per increment |
| ---: | ---: |
| 8 bytes | 7.46 |
| 64 bytes | 1.97 |
| 128 bytes | 1.96 |
| 256 bytes | 1.96 |

In five runs of that session the 8-byte case cost 6.62 to 7.50 ns and every larger distance 1.90 to 1.98 ns.
In a later, heavily loaded session the 8-byte case cost 7.8 to 10.6 ns, 64 bytes 2.8 to 3.5 ns and 128 or 256 bytes 2.0 to 2.4 ns: 64 bytes of separation was sometimes enough and sometimes not on a chip whose `sysctl hw.cachelinesize` is 128, so measure rather than assume.
Pad to 128 bytes in portable code: it covers the spatial prefetcher that Intel's optimization manual describes, which completes each fetched 64-byte line with its pair in a 128-byte-aligned chunk, and any platform whose coherence unit is 128 bytes.
Do not use `std::hardware_destructive_interference_size` in a header or a wire format: its value can change with the compiler, its version and tuning flags such as `-mtune`, so it is not ABI-stable (GCC 12 and later warn when a header uses it, `-Winterference-size`).

### Branch prediction

Modern cores predict branch outcomes and speculate; a misprediction flushes the pipeline.
The benchmark sums the bytes that are at least 128 in a 4 MiB array, with an empty `asm volatile` in the taken branch so the compiler must keep a real branch (median of 7 timings, same machine and run as above, machine-dependent):

| Variant | ns per element |
| :--- | ---: |
| Branchy, random data | 2.975 |
| Branchy, sorted data | 0.311 |
| Branchless (mask arithmetic, vectorised by the compiler into NEON code) | 0.058 |

Same instructions, same data values, about 9.6 times slower when the outcome is random (2.857 to 2.975 ns against 0.295 to 0.311 ns across five runs; 3.0 to 3.6 ns against 0.31 to 0.68 ns in a later loaded session).
With random bytes the branch is taken half the time and a predictor can do little better than a coin flip, so about one in two iterations mispredicts: a rough estimate is $(2.975 - 0.311) / 0.5 \approx 5.3$ ns per misprediction on this machine.
Remedies: make the common case straight-line; replace data-dependent branches with arithmetic or conditional selects; batch work by type so branches become predictable; use `[[likely]]` only when a profile shows mispredictions.

### NUMA and PCIe locality

On multi-socket servers each socket has its own memory controllers and PCIe lanes.
A thread on socket 0 reading memory attached to socket 1, or a NIC on socket 1 delivering packets to a thread on socket 0, pays an inter-socket hop on every access.
Pin the trading threads, allocate their memory (`numactl --cpunodebind --membind`, or first-touch from the pinned thread) and place the NIC on the same socket.

### Taking the operating system out of the hot path

| Technique | Mechanism | Purpose |
| :--- | :--- | :--- |
| Core isolation | Boot parameters `isolcpus`, `nohz_full`, `rcu_nocbs` | Keep the scheduler, timer ticks and RCU callbacks off trading cores |
| Pinning | `sched_setaffinity`, `taskset`, `pthread_setaffinity_np` | One trading thread per isolated core; no migrations |
| Interrupt steering | `/proc/irq/*/smp_affinity`, `irqbalance` off | Device interrupts land on housekeeping cores |
| Busy polling | Spin on the NIC ring or on a queue instead of blocking | No wake-up latency; costs a whole core |
| Frequency and idle states | Performance governor, shallow C-states only | Avoid the exit latency of deep sleep states and frequency ramps |
| Memory | Huge pages, `mlockall`, prefault | No TLB storms or page faults during trading |
| Scheduling class | `SCHED_FIFO` for the trading thread | Not preempted by normal (`SCHED_OTHER`) tasks; a busy-looping FIFO thread can starve kernel work on that core, so isolate first |
| Simultaneous multithreading | Hyper-threading off in the BIOS, or the sibling hardware thread left idle | The sibling shares the core's caches and execution resources, so its work becomes your jitter |

### Keeping the hot path warm

A strategy that fires a few times a day finds its code, data and branch history evicted by everything that ran in between: the first real order pays cold instruction-cache, data-cache, TLB and branch-predictor misses exactly when speed matters.
Practitioners keep the path warm (Carl Cook describes the technique in his CppCon 2017 talk) by running the full decision path on every market-data event (or on a timer) in a dry-run mode that builds the order and stops just before the send, and by touching the order, risk and session state they will need.
The warm-up traffic must be indistinguishable to the CPU from the real path, but it must never be able to reach the exchange, so the final send is gated by a flag checked as late as possible.

### Kernel bypass

The kernel network stack costs system calls, copies, interrupts and context switches per packet.
Kernel bypass maps NIC queues into the process so user code reads and writes packets directly.

- DPDK (Data Plane Development Kit, a Linux Foundation project): user-space poll-mode drivers for many NICs; the application owns whole cores that poll RX rings, and implements or links its own protocol processing.
- OpenOnload (Solarflare, now AMD): a user-space TCP/UDP stack that accelerates unmodified BSD-sockets applications, typically launched with the `onload` wrapper; the application keeps using `recv` and `send`.
- ef_vi (Solarflare, now AMD): the low-level layer-2 API under OpenOnload, giving direct access to NIC descriptor rings and raw Ethernet frames; lowest software latency, but the application handles framing, multicast filters and recovery itself.
- AF_XDP: a Linux socket type that delivers frames from an XDP program straight to a user-space ring, staying inside the kernel's driver model.

Beyond software, FPGA NICs run feed parsing and order generation in hardware for the latency-critical subset of decisions.

### Clocks and timestamping

`rdtsc` reads the x86 timestamp counter; on CPUs with an invariant TSC (`constant_tsc` and `nonstop_tsc` flags) it ticks at a fixed rate regardless of frequency scaling and sleep states, but it must be calibrated to nanoseconds, and `rdtsc` is not a serializing instruction: the processor may execute it out of order with the code being timed (`rdtscp`, or `lfence` before `rdtsc`, makes the read wait for the preceding instructions, and an `lfence` after it keeps later instructions from starting early).
On AArch64 the equivalent is the generic timer, `cntvct_el0`, with its frequency in `cntfrq_el0`.
Measured on the test machine (one session, machine-dependent): `steady_clock::now()` cost 14.2 ns per call with libc++ and advanced in steps of 42 ns; the same call through Homebrew GCC 16's libstdc++ cost 13.3 ns but advanced in steps of 1000 ns; the raw counter reported a nominal 1000 MHz, cost 8.9 ns per read, and also advanced in steps of 42 ticks.
The 42 ns step matches the machine's 24 MHz timebase (`sysctl hw.tbfrequency` reports 24000000, and $10^9 / (24 \times 10^6) = 41.67$ ns).
So a single reading on this Mac cannot resolve anything shorter than about 42 ns: time batches, or use a platform with a finer counter.
Always measure your clock before measuring anything with it.

Across machines, clocks are disciplined by PTP (IEEE 1588) from a GPS-referenced grandmaster, with NICs that timestamp packets in hardware (`SO_TIMESTAMPING` on Linux).
Article 13 and Annex IV Table 2 of Commission Delegated Regulation (EU) 2025/1155 require trading-venue members, participants and users engaged in high-frequency algorithmic trading to keep their clocks within 100 microseconds of UTC and use timestamp granularity of 0.1 microsecond or better.
Article 25 repealed Delegated Regulation (EU) 2017/574 from 2 March 2026, when Article 13 began to apply under Article 26.

### Measuring latency correctly

- Report percentiles (p50, p99, p99.9, max), never only the mean: in one run of the jitter test below the mean was 818.0 ns while the max was 7,542 ns.
- Record into a histogram, not a growing vector: the repo's `LatencyHistogram` in [microbenchmark_utils.hpp](code/cpp/microbenchmark_utils.hpp) is log-linear in the style of HdrHistogram, with O(1) allocation-free `record()`; it reports the upper edge of a bucket, so a percentile is never below the true value and overstates it by less than 1/64 relative (7 sub-bucket bits: each power-of-two range split into 64 buckets).
- Measure under load and on production-like hardware: an idle core, a warm cache and a microbenchmark loop flatter everything.
- Tails compound across stages: if each of $k$ independent stages exceeds its own p99 with probability 1%, the path hits at least one stage's p99 with probability $1 - 0.99^k$, which is 4.90% for $k = 5$, 9.56% for $k = 10$ and 63.40% for $k = 100$ (the $k = 100$ case is the 63% example in Dean and Barroso's "The Tail at Scale").
- Keep headroom: in an M/M/1 queue (Poisson arrivals, exponential service, one server) with a hypothetical 300 ns mean service time, mean time in system is 600 ns at 50% utilization, 750 ns at 60%, 3,000 ns at 90% and 30,000 ns at 99%; latency explodes long before throughput saturates.

### Coordinated omission

A closed-loop load generator waits for each response before sending the next request.
When the system stalls, the generator stalls with it, so the requests that would have been sent during the stall, and would have waited, are never measured.
The term is Gil Tene's.
The simulation in [qd_coordinated_omission.py](code/python/qd_coordinated_omission.py) runs a hypothetical server with 50 µs service time and one 2 s freeze at $t = 30$ s, under a generator that intends one request per millisecond for 60 s:

| Measurement | Samples | Mean | p99 | p99.9 | Max | Over 10 ms |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| Closed loop (naive) | 58,000 | 0.0845 ms | 0.0500 ms | 0.0500 ms | 2000.0500 ms | 1 |
| Open loop (from intended send time) | 60,000 | 35.1544 ms | 1430.0500 ms | 1943.0500 ms | 2000.0500 ms | 2,095 |
| Closed loop corrected with the expected interval | 59,999 | 33.4006 ms | 1401.0500 ms | 1941.0500 ms | 2000.0500 ms | 1,991 |

The naive p99 is too low by a factor of 28,601 in this scenario (the factor depends entirely on the stall and the run length chosen).
The script checks every cell against a closed form: the request arriving $k$ ms into the stall waits $2000.05 - 0.95k$ ms, because the backlog drains at one 50 µs service per 1 ms of new arrivals, and the p99 of 60,000 samples is the 601st largest, $k = 600$.
Fix the measurement by issuing load on a schedule and measuring each request from its intended start time.
If you only have closed-loop samples, HdrHistogram's `recordValueWithExpectedInterval` back-fills them: for a recorded value $v$ larger than the expected interval $I$ it also records $v - I$, $v - 2I$ and so on while the result is at least $I$.
Here that adds 1,999 samples and recovers a p99 of 1401.05 ms, 2.0% below the open-loop figure, because the correction assumes the server is back on schedule the moment the stall ends and so misses the backlog drain: it is an approximation, not a substitute for measuring from intended times.
In production, timestamp at the wire on both sides rather than inside the process under test.

## Worked examples

### Serialization versus propagation

"A 64-byte order leaves on 10 GbE and crosses 1000 km of fibre. Which term dominates?"
Serialization: $64 \times 8 / 10 = 51.2$ ns.
Propagation: $1000 \times 4.897\ \mu s = 4.897$ ms, 95,639 times larger (computed from the unrounded propagation delay).
Inside a data centre, with metres of cable, the order flips and serialization plus switch hops dominate, which is why colocation and faster NICs matter there and geography and radio links matter between data centres.

### Reading a cache ladder

"Your book update is several times slower at p50 in production than in the benchmark. Why?"
The benchmark's book fits in L1 and L2 (1.09 to 8.61 ns per dependent load on the test machine); in production the book, the order-id hash map and the strategy state compete with everything else, and a few DRAM misses at roughly 105 to 115 ns each would explain the gap.
Check with hardware counters (`perf stat -e cache-misses`), then shrink and colocate the hot data.

### Diagnosing false sharing

"Two threads each update their own statistics counter in a shared struct, and throughput halves when the second thread starts."
The counters share a cache line, which moves between the cores on every write.
On the test machine (one session), 8 bytes apart cost 7.46 ns per increment and 128 or more bytes apart about 1.96 ns.
Fix with `alignas(128)` per counter or per-thread structs, and keep read-mostly data on separate lines from written data.

### The mean that lied

The jitter test times a fixed 1000-step dependent arithmetic chain 200,000 times on the test machine (same run as above): p50 792 ns, p90 834 ns, p99 1,000 ns, p99.9 1,125 ns, max 7,542 ns, mean 818.0 ns.
The values move in steps of about 42 ns because that is the clock's resolution, so every percentile lands on a multiple of that step while the mean, an average, does not.
The mean says "about 820 ns"; the worst call took 9.5 times the median, and across five runs the max ranged from 7,542 to 12,833 ns while p99.9 stayed at 1,125 ns.
Runs taken while other heavy processes shared the machine recorded p99.9 between 1,208 and 228,875 ns and max between 154,333 ns and 24.5 ms for the same code, with p50 unchanged at 833 or 834 ns: interrupts, preemption and frequency changes on an untuned, shared desktop OS set the tail, not the code.
Those tails are what core isolation, pinning and interrupt steering remove.

### Coordinated omission in one sentence

"Our load test says p99 is 50 µs, but users see second-long stalls."
With a closed-loop tester, a 2 s freeze becomes one slow sample among 58,000; measured from the intended send times, 2,095 of 60,000 requests took over 10 ms and the p99 is 1430.05 ms.

## Pitfalls

- Optimising without a per-stage breakdown: speeding up the strategy by 100 ns is pointless if another stage, such as the kernel network stack, costs microseconds.
- Averaging latencies, or computing percentiles of per-batch means and calling them per-message percentiles.
- Trusting a clock you have not characterised (resolution, cost, monotonicity, cross-core consistency).
- Benchmarking on a laptop or shared VM and quoting the numbers as production numbers.
- Padding to 64 bytes and assuming false sharing is solved on every platform.
- Turning on `SCHED_FIFO` busy loops without isolating the core, and starving kernel threads.
- Leaving transparent huge pages in `always` mode on a trading host.
- Measuring with a closed-loop generator and ignoring the requests a stall prevented you from sending.
- Assuming kernel bypass makes everything fast: one cache-missing hash lookup can cost more than the bypass saved.

## Interview questions

> [!question]- qd-lowlat-tick-to-trade | Define tick-to-trade latency and list its stages.
> Time from the market-data packet arriving at the NIC to the order leaving it: NIC receive, kernel or bypass, decode, book update, strategy, risk checks, encode, NIC transmit. Measure each boundary, ideally with wire timestamps on both ends.

> [!question]- qd-lowlat-serialization | How long does a 64-byte frame take to serialize at 10 GbE?
> 51.2 ns: 64 bytes x 8 bits / 10 Gbit/s. At 1 GbE it is 512 ns, at 25 GbE 20.48 ns. With the 8-byte preamble and the 12-byte inter-frame gap the frame occupies a 67.2 ns slot, which caps 10 GbE at 14.88 million minimum-size frames per second.

> [!question]- qd-lowlat-fibre-vs-radio | Why do HFT firms use microwave links between data centres?
> Light in fibre travels at about c/1.468, 4.897 µs per km, versus 3.337 µs per km in air (refractive index about 1.0003; 3.336 in free space): a 31.9% saving over the same distance, and radio paths are also straighter than fibre routes.

> [!question]- qd-lowlat-cache-numbers | Roughly what does a dependent load cost from L1, L2 and DRAM?
> Order of 1 ns, several ns, and around 100 ns (the Norvig and Dean list says 0.5, 7 and 100 ns for 2010-era hardware). One session on an Apple M3 Pro, machine-dependent: 1.11 ns (16 KiB set), 4.87 to 8.61 ns (256 KiB to 4 MiB), 106 to 114 ns (64 MiB and up). Always measure on your hardware.

> [!question]- qd-lowlat-pointer-chase | How do you measure memory latency rather than bandwidth?
> Pointer chasing: a random single cycle through the working set so each load's address depends on the previous load, defeating prefetchers and out-of-order overlap; divide time by the number of loads.

> [!question]- qd-lowlat-false-sharing | What is false sharing and how do you fix it?
> Two threads write different variables on the same cache line, so the line ping-pongs between cores. One session on an M3 Pro (machine-dependent): 7.46 ns per increment 8 bytes apart vs 1.96 ns 256 bytes apart. Fix with alignment and padding (128 bytes is the safe value) or per-thread data.

> [!question]- qd-lowlat-why-128 | Why pad to 128 bytes rather than 64?
> Intel's spatial (adjacent-line) prefetcher completes each fetched 64-byte line with its pair in a 128-byte-aligned chunk, so 64-byte padding can still interfere, and some cores report 128-byte lines. 128 costs only a few bytes more; on the M3 Pro test machine 64 bytes removed the penalty in one session and only most of it in another, which is why you measure. `hardware_destructive_interference_size` can vary with compiler and flags, so it is not ABI-stable.

> [!question]- qd-lowlat-branch-sorted | Why does summing elements above a threshold run faster on sorted data?
> The branch becomes predictable (long runs of not-taken then taken), so there are almost no mispredictions. One session on an M3 Pro (machine-dependent): 2.975 ns per element random vs 0.311 sorted; a branchless version, which the compiler vectorised, ran at 0.058.

> [!question]- qd-lowlat-huge-pages | Why use huge pages for trading processes?
> TLB reach is entries times page size; 2 MiB pages cover 512 times more memory per entry than 4 KiB pages (a 1536-entry TLB: 6 MiB vs 3 GiB), avoiding page walks on large books and pools. Use explicit huge pages or `madvise`; avoid THP `always`.

> [!question]- qd-lowlat-numa | What is the NUMA rule for a trading thread?
> Thread, its memory and the NIC it reads from must be on the same socket; pin the thread, bind or first-touch its memory locally, and put the NIC in a PCIe slot attached to that socket.

> [!question]- qd-lowlat-isolcpus | Which Linux settings isolate a core for a trading thread?
> Boot with `isolcpus`, `nohz_full` and `rcu_nocbs` for the core, steer IRQs elsewhere via `smp_affinity`, pin the thread with `sched_setaffinity`, set the performance governor and shallow C-states, and lock memory with `mlockall`.

> [!question]- qd-lowlat-kernel-bypass | Compare DPDK, OpenOnload and ef_vi.
> DPDK: user-space poll-mode drivers, the application owns polling cores and protocol processing. OpenOnload: user-space TCP/UDP stack that accelerates unmodified socket applications. ef_vi: Solarflare's raw layer-2 ring API under Onload, lowest latency, all framing and recovery done by the application.

> [!question]- qd-lowlat-busy-poll | What is the trade-off of busy polling?
> No wake-up or interrupt latency, at the cost of a dedicated core at 100% and higher power; it only pays when that core is isolated and the latency matters.

> [!question]- qd-lowlat-rdtsc | What do you need to know before using `rdtsc` for timing?
> Whether the TSC is invariant (constant rate across frequency and sleep states), its frequency for conversion to ns, that `rdtsc` is not serializing (use `rdtscp`, or `lfence` around `rdtsc`), and whether TSCs are synchronized across cores if you compare readings between threads.

> [!question]- qd-lowlat-clock-resolution | Your timer returns nanoseconds. Is its resolution 1 ns?
> Not necessarily. On the test Mac (24 MHz timebase), `steady_clock` advanced in 42 ns steps with libc++ and 1000 ns steps with libstdc++. Measure the modal step between back-to-back reads before trusting single-event timings.

> [!question]- qd-lowlat-mifid-clock | What clock accuracy does the EU require for high-frequency algorithmic trading on a venue?
> Article 13 and Annex IV Table 2 of Delegated Regulation (EU) 2025/1155 set a maximum UTC divergence of 100 microseconds and timestamp granularity of 0.1 microsecond or better for venue members, participants and users engaged in high-frequency algorithmic trading.

> [!question]- qd-lowlat-percentiles | Why report p99.9 and max instead of the mean?
> Trading losses come from the slow events (missed fills, stale quotes), and latency distributions are heavily right-skewed. In one run of the jitter test (machine-dependent) the mean was 818.0 ns while the max was 7,542 ns, and with other load on the machine p99.9 reached 228,875 ns and max 24.5 ms.

> [!question]- qd-lowlat-tail-at-scale | Each of 10 independent stages exceeds its p99 1% of the time. How often does a request hit at least one slow stage?
> $1 - 0.99^{10} = 9.56\%$. With 100 stages it is 63.40%: tails compound, so per-stage tails must be far tighter than the end-to-end target.

> [!question]- qd-lowlat-utilization | Service time is 300 ns. What is mean latency at 60% and 99% utilization in an M/M/1 model?
> $W = S / (1 - \rho)$: $300 / 0.4 = 750$ ns at 60%, $300 / 0.01 = 30{,}000$ ns at 99%. Queueing, not processing, dominates near saturation, so size for bursts with headroom.

> [!question]- qd-lowlat-coordinated-omission | What is coordinated omission?
> A closed-loop tester that waits for responses stops sending during a stall, so the delayed requests are never recorded. In the simulated scenario, a 2 s stall left the naive p99 at 0.05 ms while the p99 measured from intended send times was 1430.05 ms. Measure from intended send times.

> [!question]- qd-lowlat-expected-interval | What does HdrHistogram's `recordValueWithExpectedInterval(v, I)` do, and how good is the correction?
> It records $v$ and, when $v > I$, also $v - I$, $v - 2I$ and so on while the value is at least $I$: the samples a stalled closed-loop tester failed to send. In the simulated 2 s stall with $I = 1$ ms it adds 1,999 samples and gives a p99 of 1401.05 ms against 1430.05 ms measured from intended send times, 2.0% low, because it ignores the backlog that drains after the stall.

> [!question]- qd-lowlat-histogram | How do you record latencies on the hot path without distorting them?
> Into a preallocated log-linear histogram (HdrHistogram style): O(1) `record`, no allocation, bounded relative error, percentiles read off afterwards; or copy raw timestamps to a ring drained by another thread.

> [!question]- qd-lowlat-warm-path | Your strategy trades a few times a day and its first order is always slow. Why, and what do you do?
> Between signals, other work evicts its code, data, TLB entries and branch history, so the first real order runs cold. Run the full decision path continuously in a dry-run mode that builds the order and stops just before the send, touch the state it needs, and gate the final send with a late check so warm-up traffic can never reach the exchange.

> [!question]- qd-lowlat-smt | Why disable hyper-threading (SMT) on trading cores?
> The sibling hardware thread shares the core's caches and execution resources, so whatever runs there evicts your data and competes for execution ports at random times: that is jitter. Turn SMT off or leave the sibling idle on isolated cores.

## In this repo and The-Distinguished-Engineer

- Code: [latency_lab.cpp](code/cpp/latency_lab.cpp) (clock, cache ladder, false sharing, branches, jitter), [microbenchmark_utils.hpp](code/cpp/microbenchmark_utils.hpp) (portable counters, percentiles, `LatencyHistogram`) with [tests/test_microbenchmark_utils.cpp](code/cpp/tests/test_microbenchmark_utils.cpp), [qd_latency_budget.py](code/python/qd_latency_budget.py), [qd_coordinated_omission.py](code/python/qd_coordinated_omission.py).
- Related: [Latency Arbitrage and Speed](../07-Market-Microstructure/10-Latency-Arbitrage-and-Speed.md), [Concurrency, Lock-Free Queues and Memory Pools](04-Concurrency-Lock-Free-and-Memory-Pools.md), [Market Data Feed Handlers and Protocols](08-Market-Data-Feed-Handlers-and-Protocols.md).
- [Low-latency systems vault (home) (The-Distinguished-Engineer)](https://github.com/shreejitverma/The-Distinguished-Engineer/blob/main/14-Low-Latency-Systems/00%20Home.md)
- [Latency numbers every trading engineer knows (The-Distinguished-Engineer)](https://github.com/shreejitverma/The-Distinguished-Engineer/blob/main/14-Low-Latency-Systems/04%20-%20Hardware%20Mechanical%20Sympathy/Latency%20Numbers%20Every%20Trading%20Engineer%20Knows.md)
- [False sharing and cache contention (The-Distinguished-Engineer)](https://github.com/shreejitverma/The-Distinguished-Engineer/blob/main/14-Low-Latency-Systems/04%20-%20Hardware%20Mechanical%20Sympathy/False%20Sharing%20and%20Cache%20Contention.md)
- [Kernel boot parameters for core isolation (The-Distinguished-Engineer)](https://github.com/shreejitverma/The-Distinguished-Engineer/blob/main/14-Low-Latency-Systems/05%20-%20OS%20%26%20Kernel%20Tuning/Kernel%20Boot%20Parameters%20for%20Core%20Isolation.md)
- [Kernel bypass technologies overview (The-Distinguished-Engineer)](https://github.com/shreejitverma/The-Distinguished-Engineer/blob/main/14-Low-Latency-Systems/06%20-%20Networking/Kernel%20Bypass%20Technologies%20Overview.md)
- [Clock sources and hardware timestamping (The-Distinguished-Engineer)](https://github.com/shreejitverma/The-Distinguished-Engineer/blob/main/14-Low-Latency-Systems/07%20-%20Time%20%26%20Measurement/Clock%20Sources%20and%20Hardware%20Timestamping.md)
- [Coordinated omission (The-Distinguished-Engineer)](https://github.com/shreejitverma/The-Distinguished-Engineer/blob/main/14-Low-Latency-Systems/07%20-%20Time%20%26%20Measurement/Coordinated%20Omission%20in%20Low%20Latency%20Systems.md)
- [Performance engineering (The-Distinguished-Engineer)](https://github.com/shreejitverma/The-Distinguished-Engineer/blob/main/12-Performance-Engineering/README.md)

## Further reading

- John Hennessy and David Patterson, *Computer Architecture: A Quantitative Approach*, 6th edition (Morgan Kaufmann, 2017), chapter 2 and appendix B (memory hierarchy).
- Ulrich Drepper, "What Every Programmer Should Know About Memory" (2007).
- Brendan Gregg, *Systems Performance*, 2nd edition (Addison-Wesley, 2020), chapters 6 (CPUs), 7 (memory) and 10 (network).
- Jeffrey Dean and Luiz Andre Barroso, "The Tail at Scale", *Communications of the ACM* 56(2), 2013.
- Gil Tene, "How NOT to Measure Latency" (talk, Strange Loop 2015, and earlier versions elsewhere), and the HdrHistogram library (hdrhistogram.org), whose `recordValueWithExpectedInterval` documents the correction.
- [Commission Delegated Regulation (EU) 2025/1155](https://eur-lex.europa.eu/legal-content/en/ALL/?uri=CELEX%3A32025R1155), Articles 13, 25 and 26 and Annex IV Table 2.
- IEEE 1588-2019, Precision Time Protocol.
- DPDK Programmer's Guide (dpdk.org) and the AMD Solarflare OpenOnload and ef_vi user guides.
