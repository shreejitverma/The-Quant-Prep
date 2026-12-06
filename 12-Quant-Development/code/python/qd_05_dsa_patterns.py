"""Data structures and algorithms patterns for quant interviews, with finance-flavoured examples.

Backs every number in 12-Quant-Development/05-Data-Structures-and-Algorithms-for-Quant-Interviews.md.
Independent routes used here:
- every worked answer is printed and asserted, and every routine is checked against a brute-force oracle
  (exhaustive enumeration of subsets, schedules, permutations, cycles or windows) on the worked input and on
  seeded random inputs;
- complexity claims are checked by counting operations: monotonic-deque pushes and pops, top-k heap
  replacements against the record-value expectation k (H_n - H_k), quickselect partition work against its
  exact expectation from a recursion and against the always-largest-pivot sums (101 + ... + 51 for the
  median, n (n + 1) / 2 - 1 for the smallest element), and Kahn edge visits against E;
- the naive one-pass variance is recomputed in exact integers with pure-integer IEEE 754 binary64
  round-to-nearest-even after every operation (no float arithmetic).
Standard library only, seeded, no timing.

Run: python3 12-Quant-Development/code/python/qd_05_dsa_patterns.py
"""

from __future__ import annotations

import bisect
import heapq
import itertools
import math
import random
import sys
from collections import OrderedDict, defaultdict, deque
from collections.abc import Iterable, Iterator
from fractions import Fraction

from binary64 import round_binary64_integer

# ----------------------------------------------------------------------------- heaps


def top_k(values: Iterable[float], k: int, stats: list[int] | None = None) -> list[float]:
    """k largest values, descending. Min-heap of size k: O(n log k) time, O(k) memory.

    If `stats` is given, stats[0] counts root replacements and stats[1] the largest heap size seen.
    """
    if k < 0:
        raise ValueError("k must be non-negative")
    if k == 0:
        return []
    heap: list[float] = []
    for v in values:
        if len(heap) < k:
            heapq.heappush(heap, v)
        elif v > heap[0]:
            heapq.heapreplace(heap, v)
            if stats is not None:
                stats[0] += 1
        if stats is not None:
            stats[1] = max(stats[1], len(heap))
    return sorted(heap, reverse=True)


def merge_streams(streams: list[list[tuple[int, str]]]) -> list[tuple[int, str]]:
    """Merge k time-sorted feeds into one; ties keep feed order. O(n log k)."""
    heap = [(s[0][0], i, 0) for i, s in enumerate(streams) if s]
    heapq.heapify(heap)
    out = []
    while heap:
        _, i, j = heapq.heappop(heap)
        out.append(streams[i][j])
        if j + 1 < len(streams[i]):
            heapq.heappush(heap, (streams[i][j + 1][0], i, j + 1))
    return out


# ----------------------------------------------------------------------------- order statistics


def quickselect(values: list[float], k: int, rng: random.Random, work: list[int] | None = None) -> float:
    """k-th smallest (0-based). Expected O(n) with a random pivot, O(n^2) worst case.

    If `work` is given, work[0] accumulates the number of elements partitioned (the size of every
    subarray the pivot is compared against), the operation count the complexity claim is about.
    """
    a = list(values)
    lo, hi = 0, len(a) - 1
    while True:
        if lo == hi:
            return a[lo]
        if work is not None:
            work[0] += hi - lo + 1
        pivot = a[rng.randint(lo, hi)]
        lt = [x for x in a[lo : hi + 1] if x < pivot]
        eq = [x for x in a[lo : hi + 1] if x == pivot]
        gt = [x for x in a[lo : hi + 1] if x > pivot]
        a[lo : hi + 1] = lt + eq + gt
        if k < lo + len(lt):
            hi = lo + len(lt) - 1
        elif k < lo + len(lt) + len(eq):
            return pivot
        else:
            lo = lo + len(lt) + len(eq)


def running_median(stream: Iterable[float]) -> list[float]:
    """Median after each arrival. Max-heap of the lower half, min-heap of the upper half: O(log n) per update."""
    low: list[float] = []  # max-heap via negation
    high: list[float] = []
    out = []
    for x in stream:
        if low and x > -low[0]:
            heapq.heappush(high, x)
        else:
            heapq.heappush(low, -x)
        if len(low) > len(high) + 1:
            heapq.heappush(high, -heapq.heappop(low))
        elif len(high) > len(low):
            heapq.heappush(low, -heapq.heappop(high))
        out.append(-low[0] if len(low) > len(high) else (-low[0] + high[0]) / 2)
    return out


# ----------------------------------------------------------------------------- sliding windows


def sliding_max(values: list[float], w: int, ops: list[int] | None = None) -> list[float]:
    """Max of each length-w window. Monotonic deque of indices: O(n) total, each index pushed and popped once.

    If `ops` is given, ops[0] counts pushes and ops[1] counts pops (from either end).
    """
    dq: deque[int] = deque()
    out = []
    for i, v in enumerate(values):
        while dq and values[dq[-1]] <= v:
            dq.pop()
            if ops is not None:
                ops[1] += 1
        dq.append(i)
        if ops is not None:
            ops[0] += 1
        if dq[0] <= i - w:
            dq.popleft()
            if ops is not None:
                ops[1] += 1
        if i >= w - 1:
            out.append(values[dq[0]])
    return out


def sliding_median(values: list[float], w: int) -> list[float]:
    """Median of each window with a sorted window: O(log w) search plus O(w) shift per step (fast in practice)."""
    window = sorted(values[:w])
    out = []
    for i in range(w, len(values) + 1):
        mid = w // 2
        out.append(window[mid] if w % 2 else (window[mid - 1] + window[mid]) / 2)
        if i == len(values):
            break
        window.pop(bisect.bisect_left(window, values[i - w]))
        bisect.insort(window, values[i])
    return out


def max_drawdown(prices: list[float]) -> float:
    """Largest peak-to-trough fall, one pass with the running peak. O(n)."""
    peak, mdd = -math.inf, 0.0
    for p in prices:
        peak = max(peak, p)
        mdd = max(mdd, peak - p)
    return mdd


# ----------------------------------------------------------------------------- intervals


def merge_intervals(intervals: list[tuple[int, int]]) -> list[tuple[int, int]]:
    """Union of closed intervals. Sort by start, then extend: O(n log n)."""
    out: list[tuple[int, int]] = []
    for s, e in sorted(intervals):
        if out and s <= out[-1][1]:
            out[-1] = (out[-1][0], max(out[-1][1], e))
        else:
            out.append((s, e))
    return out


def max_concurrent(intervals: list[tuple[int, int]]) -> int:
    """Max number of half-open [start, end) intervals alive at once. Sweep line: O(n log n)."""
    events = sorted([(s, 1) for s, _ in intervals] + [(e, -1) for _, e in intervals])  # -1 sorts first at ties
    best = cur = 0
    for _, d in events:
        cur += d
        best = max(best, cur)
    return best


# ----------------------------------------------------------------------------- hashing and design


class LRUCache:
    """Least-recently-used cache. OrderedDict is a hash map plus a doubly linked list: O(1) get and put."""

    def __init__(self, capacity: int) -> None:
        self.capacity = capacity
        self.data: OrderedDict[str, float] = OrderedDict()

    def get(self, key: str) -> float | None:
        if key not in self.data:
            return None
        self.data.move_to_end(key)
        return self.data[key]

    def put(self, key: str, value: float) -> None:
        self.data[key] = value
        self.data.move_to_end(key)
        if len(self.data) > self.capacity:
            self.data.popitem(last=False)


def two_sum(values: list[int], target: int) -> tuple[int, int] | None:
    """Indices of two entries summing to target, one pass with a hash map. O(n)."""
    seen: dict[int, int] = {}
    for i, v in enumerate(values):
        if target - v in seen:
            return seen[target - v], i
        seen[v] = i
    return None


def count_subarrays_with_sum(values: list[int], k: int) -> int:
    """Number of contiguous runs summing to k: prefix sums plus a hash map of prefix counts. O(n)."""
    counts: defaultdict[int, int] = defaultdict(int)
    counts[0] = 1
    total = found = 0
    for v in values:
        total += v
        found += counts[total - k]
        counts[total] += 1
    return found


class Trie:
    """Prefix tree over symbols: insert and prefix lookup in O(length)."""

    def __init__(self) -> None:
        self.root: dict = {}

    def insert(self, word: str) -> None:
        node = self.root
        for ch in word:
            node = node.setdefault(ch, {})
        node["$"] = True

    def with_prefix(self, prefix: str) -> list[str]:
        node = self.root
        for ch in prefix:
            if ch not in node:
                return []
            node = node[ch]
        out: list[str] = []

        def walk(n: dict, acc: str) -> None:
            for ch, child in sorted(n.items()):
                if ch == "$":
                    out.append(acc)
                else:
                    walk(child, acc + ch)

        walk(node, prefix)
        return out


class UnionFind:
    """Disjoint sets with path halving and union by size: near O(1) amortised (inverse Ackermann)."""

    def __init__(self, n: int) -> None:
        self.parent = list(range(n))
        self.size = [1] * n
        self.components = n

    def find(self, x: int) -> int:
        while self.parent[x] != x:
            self.parent[x] = self.parent[self.parent[x]]
            x = self.parent[x]
        return x

    def union(self, a: int, b: int) -> bool:
        ra, rb = self.find(a), self.find(b)
        if ra == rb:
            return False
        if self.size[ra] < self.size[rb]:
            ra, rb = rb, ra
        self.parent[rb] = ra
        self.size[ra] += self.size[rb]
        self.components -= 1
        return True


# ----------------------------------------------------------------------------- graphs


def topo_order(deps: dict[str, list[str]], ops: list[int] | None = None) -> list[str] | None:
    """Kahn's algorithm: an evaluation order for a dependency DAG, or None if there is a cycle.

    The alphabetical min-heap costs O(E + V log V) time.

    If `ops` is given, ops[0] counts edge visits (in-degree decrements).
    """
    nodes = set(deps) | {d for ds in deps.values() for d in ds}
    indeg = {n: 0 for n in nodes}
    users: defaultdict[str, list[str]] = defaultdict(list)
    for n, ds in deps.items():
        for d in ds:
            indeg[n] += 1
            users[d].append(n)
    ready = [n for n in nodes if indeg[n] == 0]
    heapq.heapify(ready)
    order = []
    while ready:
        n = heapq.heappop(ready)
        order.append(n)
        for u in users[n]:
            indeg[u] -= 1
            if ops is not None:
                ops[0] += 1
            if indeg[u] == 0:
                heapq.heappush(ready, u)
    return order if len(order) == len(nodes) else None


def fx_arbitrage_cycle(rates: dict[tuple[str, str], float]) -> list[str] | None:
    """Bellman-Ford on weights -ln(rate): a negative cycle is a loop whose rate product exceeds 1. O(V E)."""
    nodes = sorted({a for a, _ in rates} | {b for _, b in rates})
    dist = dict.fromkeys(nodes, 0.0)  # virtual source at distance 0 to every node
    pred: dict[str, str | None] = dict.fromkeys(nodes)
    last = None
    for _ in range(len(nodes)):
        last = None
        for (a, b), r in rates.items():
            w = -math.log(r)
            if dist[a] + w < dist[b] - 1e-12:
                dist[b] = dist[a] + w
                pred[b] = a
                last = b
    if last is None:
        return None
    for _ in range(len(nodes)):  # step back V times to land inside the cycle
        last = pred[last]
    cycle, cur = [last], pred[last]
    while cur != last:
        cycle.append(cur)
        cur = pred[cur]
    cycle.reverse()
    return cycle


def bfs_hops(edges: list[tuple[str, str]], src: str, dst: str) -> int:
    """Fewest edges from src to dst in an undirected graph (-1 if unreachable). O(V + E)."""
    adj: defaultdict[str, list[str]] = defaultdict(list)
    for a, b in edges:
        adj[a].append(b)
        adj[b].append(a)
    dist = {src: 0}
    q = deque([src])
    while q:
        n = q.popleft()
        if n == dst:
            return dist[n]
        for m in adj[n]:
            if m not in dist:
                dist[m] = dist[n] + 1
                q.append(m)
    return -1


# ----------------------------------------------------------------------------- dynamic programming


def best_single_trade(prices: list[float]) -> float:
    """Max profit from one buy then one sell: track the running minimum. O(n)."""
    lo, best = math.inf, 0.0
    for p in prices:
        lo = min(lo, p)
        best = max(best, p - lo)
    return best


def best_unlimited_trades(prices: list[float], fee: float = 0.0) -> float:
    """Max profit with any number of round trips, paying `fee` per round trip. State DP: O(n)."""
    flat, long = 0.0, -math.inf
    for p in prices:
        flat, long = max(flat, long + p - fee), max(long, flat - p)
    return flat


def best_k_trades(prices: list[float], k: int) -> float:
    """Max profit with at most k round trips. O(n k)."""
    buy = [-math.inf] * (k + 1)
    sell = [0.0] * (k + 1)
    for p in prices:
        for j in range(1, k + 1):
            buy[j] = max(buy[j], sell[j - 1] - p)
            sell[j] = max(sell[j], buy[j] + p)
    return sell[k]


def kadane(pnl: list[float]) -> tuple[float, int, int]:
    """Best contiguous run of P&L (sum, start, end inclusive). O(n)."""
    best, best_s, best_e = -math.inf, 0, 0
    cur, s = 0.0, 0
    for i, x in enumerate(pnl):
        if cur <= 0:
            cur, s = x, i
        else:
            cur += x
        if cur > best:
            best, best_s, best_e = cur, s, i
    return best, best_s, best_e


def knapsack(capacity: int, items: list[tuple[int, int]]) -> int:
    """0/1 knapsack: max value with total cost <= capacity. O(n C) pseudo-polynomial."""
    dp = [0] * (capacity + 1)
    for cost, value in items:
        for c in range(capacity, cost - 1, -1):
            dp[c] = max(dp[c], dp[c - cost] + value)
    return dp[capacity]


def min_lots(amount: int, lots: list[int]) -> int:
    """Fewest lots summing exactly to amount (-1 if impossible). O(amount * len(lots))."""
    dp = [0] + [math.inf] * amount
    for a in range(1, amount + 1):
        for lot in lots:
            if lot <= a and dp[a - lot] + 1 < dp[a]:
                dp[a] = dp[a - lot] + 1
    return -1 if dp[amount] == math.inf else int(dp[amount])


def greedy_lots(amount: int, lots: list[int]) -> int:
    """Largest lot first: optimal for some lot systems, not for all."""
    used = 0
    for lot in sorted(lots, reverse=True):
        used += amount // lot
        amount %= lot
    return used if amount == 0 else -1


def ways_to_make(amount: int, lots: list[int]) -> int:
    """Number of multisets of lots summing to amount (order does not matter). O(amount * len(lots))."""
    dp = [1] + [0] * amount
    for lot in lots:
        for a in range(lot, amount + 1):
            dp[a] += dp[a - lot]
    return dp[amount]


def lis_length(values: list[float]) -> int:
    """Longest strictly increasing subsequence via patience sorting tails: O(n log n)."""
    tails: list[float] = []
    for v in values:
        i = bisect.bisect_left(tails, v)
        if i == len(tails):
            tails.append(v)
        else:
            tails[i] = v
    return len(tails)


def min_largest_slice(sizes: list[int], slices: int) -> int:
    """Split a parent order (contiguous clips) into at most `slices` child orders minimising the largest.
    Binary search on the answer with a greedy feasibility check: O(n log(sum))."""

    def feasible(cap: int) -> bool:
        used, cur = 1, 0
        for s in sizes:
            if cur + s > cap:
                used, cur = used + 1, s
            else:
                cur += s
        return used <= slices

    lo, hi = max(sizes), sum(sizes)
    while lo < hi:
        mid = (lo + hi) // 2
        if feasible(mid):
            hi = mid
        else:
            lo = mid + 1
    return lo


# ----------------------------------------------------------------------------- streaming statistics


def welford(stream: Iterable[float]) -> tuple[int, float, float]:
    """Count, mean and sum of squared deviations in one numerically stable pass."""
    n, mean, m2 = 0, 0.0, 0.0
    for x in stream:
        n += 1
        d = x - mean
        mean += d / n
        m2 += d * (x - mean)
    return n, mean, m2


def _windows(values: list[float], w: int) -> Iterator[list[float]]:
    for i in range(len(values) - w + 1):
        yield values[i : i + w]


def _median(xs: list[float]) -> float:
    s = sorted(xs)
    m = len(s) // 2
    return s[m] if len(s) % 2 else (s[m - 1] + s[m]) / 2


def main() -> None:
    rng = random.Random(7)

    trades = [120, 5, 300, 42, 300, 7, 999, 18]
    print("top 3 trade sizes:", top_k(trades, 3))
    assert top_k(trades, 3) == [999, 300, 300]

    feeds = [[(1, "NYSE"), (4, "NYSE"), (9, "NYSE")], [(2, "ARCA"), (4, "ARCA")], [(3, "BATS"), (10, "BATS")]]
    merged = merge_streams(feeds)
    print("merged feed:", merged)
    assert [t for t, _ in merged] == [1, 2, 3, 4, 4, 9, 10] and merged[3] == (4, "NYSE")

    lat = [12, 7, 3, 25, 8, 19, 5, 11, 4]
    med = quickselect(lat, len(lat) // 2, rng)
    print("median latency by quickselect:", med)
    assert med == 8

    rm = running_median([5, 15, 1, 3])
    print("running median of 5, 15, 1, 3:", rm)
    assert rm == [5, 10, 5, 4]

    px = [1, 3, -1, -3, 5, 3, 6, 7]
    sm = sliding_max(px, 3)
    smed = sliding_median(px, 3)
    print("sliding max w=3:", sm, " sliding median w=3:", smed)
    assert sm == [3, 3, 5, 5, 6, 7]
    assert smed == [1, -1, -1, 3, 5, 6]

    curve = [100, 104, 101, 108, 97, 99, 110, 103]
    mdd = max_drawdown(curve)
    print("max drawdown:", mdd)
    assert mdd == 11

    sessions = [(570, 600), (585, 660), (780, 840), (840, 900)]  # minutes after midnight
    print("merged sessions:", merge_intervals(sessions))
    assert merge_intervals(sessions) == [(570, 660), (780, 900)]
    lifetimes = [(0, 10), (2, 5), (4, 12), (5, 8), (11, 13)]
    mc = max_concurrent(lifetimes)
    live_at_4 = sum(1 for s, e in lifetimes if s <= 4 < e)
    print("max concurrent live orders:", mc, " live at time 4:", live_at_4)
    assert mc == 3 and live_at_4 == 3

    cache = LRUCache(2)
    cache.put("AAPL", 1.0)
    cache.put("MSFT", 2.0)
    assert cache.get("AAPL") == 1.0
    cache.put("NVDA", 3.0)  # evicts MSFT, the least recently used
    print("LRU after touching AAPL and adding NVDA:", list(cache.data))
    assert cache.get("MSFT") is None and list(cache.data) == ["AAPL", "NVDA"]

    notionals = [250, 700, 125, 875, 400]
    ts = two_sum(notionals, 1000)
    print("two notionals summing to 1000 at indices:", ts)
    assert ts == (2, 3)
    cs = count_subarrays_with_sum([1, 1, 1], 2)
    print("contiguous runs of [1, 1, 1] summing to 2:", cs)
    assert cs == 2

    trie = Trie()
    for s in ["AAPL", "AAL", "AMZN", "AMD", "MSFT", "MS"]:
        trie.insert(s)
    print("prefix AA:", trie.with_prefix("AA"), " prefix MS:", trie.with_prefix("MS"))
    assert trie.with_prefix("AA") == ["AAL", "AAPL"] and trie.with_prefix("MS") == ["MS", "MSFT"] and trie.with_prefix("Z") == []

    corr_pairs = [(0, 1), (1, 2), (3, 4)]  # pairs of assets with |correlation| above a threshold, 6 assets
    uf = UnionFind(6)
    for a, b in corr_pairs:
        uf.union(a, b)
    print("correlation clusters:", uf.components)
    clusters = sorted(sorted(i for i in range(6) if uf.find(i) == r) for r in {uf.find(i) for i in range(6)})
    print("clusters:", clusters)
    assert uf.components == 3 and clusters == [[0, 1, 2], [3, 4], [5]]

    deps = {
        "swap_pricer": ["ois_curve", "projection_curve"],
        "projection_curve": ["ois_curve"],
        "ois_curve": ["fixings"],
        "vol_surface": ["fixings"],
    }
    order = topo_order(deps)
    print("evaluation order:", order)
    assert order == ["fixings", "ois_curve", "projection_curve", "swap_pricer", "vol_surface"]
    assert topo_order({"a": ["b"], "b": ["a"]}) is None

    rates = {("USD", "EUR"): 0.9, ("EUR", "GBP"): 0.8, ("GBP", "USD"): 1.4, ("EUR", "USD"): 1.1}
    cyc = fx_arbitrage_cycle(rates)
    assert cyc is not None
    product = math.prod(rates[(cyc[i], cyc[(i + 1) % len(cyc)])] for i in range(len(cyc)))
    two_leg = rates[("USD", "EUR")] * rates[("EUR", "USD")]
    print("FX arbitrage cycle:", cyc, f"rate product {product:.3f}, two-leg USD-EUR-USD product {two_leg:.2f}")
    assert cyc == ["EUR", "GBP", "USD"] and f"{product:.3f}" == "1.008"
    assert f"{two_leg:.2f}" == "0.99" and two_leg < 1  # the EUR to USD back-quote alone is not an arbitrage
    assert fx_arbitrage_cycle({("USD", "EUR"): 0.9, ("EUR", "USD"): 1 / 0.9 - 1e-6}) is None

    hops = bfs_hops([("USD", "EUR"), ("EUR", "JPY"), ("USD", "CAD"), ("JPY", "KRW")], "CAD", "KRW")
    print("fewest conversions CAD to KRW:", hops)
    assert hops == 4

    p = [7, 1, 5, 3, 6, 4]
    one, unl, fee = best_single_trade(p), best_unlimited_trades(p), best_unlimited_trades(p, fee=2)
    k2 = best_k_trades([3, 3, 5, 0, 0, 3, 1, 4], 2)
    print(f"stock: one trade {one}, unlimited {unl}, unlimited with fee 2: {fee}, at most 2 trades {k2}")
    assert (one, unl, fee, k2) == (5, 7, 3, 6)

    pnl = [-2, 1, -3, 4, -1, 2, 1, -5, 4]
    kd = kadane(pnl)
    print("best P&L run (sum, start, end):", kd)
    assert kd == (6, 3, 6)

    ks = knapsack(10, [(5, 10), (4, 40), (6, 30), (3, 50)])
    print("knapsack capital 10:", ks)
    assert ks == 90

    ml, ways = min_lots(63, [1, 5, 10, 25]), ways_to_make(100, [1, 5, 10, 25])
    print(f"fewest lots for 63: {ml}; ways to make 100: {ways}")
    assert ml == 6 and ways == 242
    assert min_lots(7, [2, 4]) == -1
    greedy, optimal = greedy_lots(6, [1, 3, 4]), min_lots(6, [1, 3, 4])
    print(f"lots 1, 3, 4 for 6: greedy uses {greedy}, optimal uses {optimal}")
    assert greedy == 3 and optimal == 2 and greedy_lots(63, [1, 5, 10, 25]) == ml

    li = lis_length([10, 9, 2, 5, 3, 7, 101, 18])
    print("LIS length:", li)
    assert li == 4

    sl = min_largest_slice([7, 2, 5, 10, 8], 2)
    print("smallest possible largest child order (2 slices):", sl)
    assert sl == 18

    n, mean, m2 = welford([2, 4, 4, 4, 5, 5, 7, 9])
    print(f"Welford: n {n}, mean {mean}, population var {m2 / n}, sample var {m2 / (n - 1):.6f}")
    assert n == 8 and mean == 5 and m2 / n == 4 and f"{m2 / (n - 1):.6f}" == "4.571429"
    big = [1e9 + x for x in (4.0, 7.0, 13.0, 16.0)]
    s1 = s2 = 0.0
    for x in big:  # plain left-to-right float sums, as a C++ loop would do
        s1 += x
        s2 += x * x
    naive_numerator = s2 - s1 * s1 / 4
    naive_var = naive_numerator / 4
    # Exactly rounded sums (math.fsum; Python 3.12+ built-in sum is also compensated) still lose every digit.
    naive_exact_sums = (math.fsum(x * x for x in big) - math.fsum(big) ** 2 / 4) / 4
    _, _, m2b = welford(big)
    print(f"variance of 1e9 + (4, 7, 13, 16): naive one-pass {naive_var}, with exactly rounded sums {naive_exact_sums}, Welford {m2b / 4}")
    assert m2b / 4 == 22.5 and naive_var == -128.0 and naive_exact_sums == 0.0  # catastrophic cancellation
    # The problem set's sample variance -170.67 divides the same -512 numerator by n - 1 = 3.
    print(f"naive numerator {naive_numerator}, over n - 1: {naive_numerator / 3:.2f}")
    assert naive_numerator == -512.0 and f"{naive_numerator / 3:.2f}" == "-170.67"
    print(f"ulp near 1e18: {math.ulp(1e18):.0f}, ulp near 4e18: {math.ulp(4e18):.0f}")
    assert math.ulp(1e18) == 128 and math.ulp(4e18) == 512

    # Brute-force cross-checks on seeded random inputs.
    for _ in range(200):
        arr = [rng.randint(-50, 50) for _ in range(rng.randint(1, 40))]
        w = rng.randint(1, len(arr))
        assert sliding_max(arr, w) == [max(x) for x in _windows(arr, w)]
        assert sliding_median(arr, w) == [_median(x) for x in _windows(arr, w)]
        assert running_median(arr) == [_median(arr[: i + 1]) for i in range(len(arr))]
        k = rng.randrange(len(arr))
        assert quickselect(arr, k, rng) == sorted(arr)[k]
        assert kadane(arr)[0] == max(sum(arr[i : j + 1]) for i in range(len(arr)) for j in range(i, len(arr)))
        prices = [abs(x) + 1 for x in arr]
        assert best_single_trade(prices) == max([0] + [prices[j] - prices[i] for i in range(len(prices)) for j in range(i, len(prices))])
        assert best_k_trades(prices, len(prices)) == best_unlimited_trades(prices)
        ivs = [(s, s + rng.randint(1, 10)) for s in (rng.randint(0, 30) for _ in range(rng.randint(1, 10)))]
        assert max_concurrent(ivs) == max(sum(1 for s, e in ivs if s <= t < e) for t in range(0, 45))
        sizes = [rng.randint(1, 20) for _ in range(rng.randint(1, 8))]
        m = rng.randint(1, len(sizes))
        assert min_largest_slice(sizes, m) == _brute_split(sizes, m)
    for amount in range(0, 60):
        assert min_lots(amount, [1, 5, 10, 25]) == _brute_min_lots(amount, [1, 5, 10, 25])
    naive_variance_by_integers()
    operation_counts(rng)
    brute_force_worked_examples()
    random_brute_checks(rng)
    print("all assertions passed")


# ----------------------------------------------------------------------------- independent checks


def naive_variance_by_integers() -> None:
    print("Naive one-pass variance redone in exact integers, rounding to the nearest double after every operation")
    xs = [10**9 + d for d in (4, 7, 13, 16)]
    s1 = s2 = 0
    for v in xs:
        s1 = round_binary64_integer(s1 + v)
        s2 = round_binary64_integer(s2 + round_binary64_integer(v * v))
    numerator = round_binary64_integer(s2 - round_binary64_integer(s1 * s1) // 4)  # s1^2 is divisible by 4 here, so // is exact
    exact_numerator = sum(v * v for v in xs) - sum(xs) ** 2 // 4
    print(f"    numerator {numerator} (exact {exact_numerator}); population variance {numerator / 4}, exact {exact_numerator / 4}")
    assert numerator == -512 and numerator / 4 == -128.0 and exact_numerator == 90 and exact_numerator / 4 == 22.5
    # Exactly rounded sums: round the exact sum of the rounded squares, and the exact sum, once each.
    s2_exact = round_binary64_integer(sum(round_binary64_integer(v * v) for v in xs))
    s1_exact = round_binary64_integer(sum(xs))
    print(f"    with exactly rounded sums the numerator is {s2_exact - round_binary64_integer(s1_exact * s1_exact) // 4}")
    assert s2_exact - round_binary64_integer(s1_exact * s1_exact) // 4 == 0
    big = [1e9 + x for x in (4.0, 7.0, 13.0, 16.0)]
    builtin = (sum(x * x for x in big) - sum(big) ** 2 / 4) / 4
    print(f"    the same formula with the built-in sum() of Python {sys.version_info.major}.{sys.version_info.minor}: {builtin}")
    if sys.version_info >= (3, 12):  # compensated (Neumaier) sum() since 3.12
        assert builtin == 0.0


def operation_counts(rng: random.Random) -> None:
    print("Complexity by operation counts")
    # Monotonic deque: n pushes and at most n pops in total, whatever the window, including the worst case
    # where one new value clears the whole 5,000-element deque.
    for arr, w in ((list(range(4999, 0, -1)) + [10**6], 5000), ([rng.randint(0, 99) for _ in range(5000)], 64)):
        ops = [0, 0]
        sliding_max(arr, w, ops)
        assert ops[0] == len(arr) == 5000 and ops[1] <= len(arr)
    print(f"    sliding max on 5,000 values, window 64: {ops[0]} pushes, {ops[1]} pops (each at most n)")
    # Top-k of a random permutation: the root is replaced only when a value beats the current k-th largest,
    # which for the i-th arrival happens with probability k / i, so E[replacements] = k (H_n - H_k).
    n, k, trials = 4096, 16, 200
    expect = k * sum(1.0 / i for i in range(k + 1, n + 1))
    var = sum((k / i) * (1 - k / i) for i in range(k + 1, n + 1))
    counts = []
    for _ in range(trials):
        perm = list(range(n))
        rng.shuffle(perm)
        stats = [0, 0]
        assert top_k(perm, k, stats) == list(range(n - 1, n - 1 - k, -1))
        assert stats[1] == k
        counts.append(stats[0])
    mean = sum(counts) / trials
    se = math.sqrt(var / trials)
    print(f"    top-{k} of {n:,} random values: {mean:.1f} heap replacements on average (theory {expect:.1f}), heap never above {k}")
    assert abs(mean - expect) < 4 * se
    assert f"{expect:.1f}" == "88.2" and f"{mean:.1f}" == "88.2"  # note 05, complexity by counting operations
    stats = [0, 0]
    top_k(list(range(n)), k, stats)  # increasing input: every arrival after the first k replaces the root
    assert stats[0] == n - k
    # Quickselect: elements partitioned in total. Exact expectation for distinct values by the recursion
    # V(m, j) = m + (1/m) [sum_{r > j} V(r, j) + sum_{r < j} V(m - r - 1, j - r - 1)], V(1, 0) = 0.
    m_max = 101
    v = [[0.0] * (m_max + 1) for _ in range(m_max + 1)]
    for m in range(2, m_max + 1):
        for j in range(m):
            tot = sum(v[r][j] for r in range(j + 1, m)) + sum(v[m - r - 1][j - r - 1] for r in range(j))
            v[m][j] = m + tot / m
    exact_median = v[m_max][m_max // 2]
    works = []
    for _ in range(2000):
        vals = list(range(m_max))
        rng.shuffle(vals)
        w = [0]
        assert quickselect(vals, m_max // 2, rng, w) == m_max // 2
        works.append(w[0])
    mean_w = sum(works) / len(works)
    sd_w = math.sqrt(sum((x - mean_w) ** 2 for x in works) / (len(works) - 1))
    print(f"    quickselect median of {m_max} distinct values: about {mean_w:.1f} elements partitioned", end="")
    print(f" (exact expectation {exact_median:.1f}, {exact_median / m_max:.2f} n)")
    assert abs(mean_w - exact_median) < 4 * sd_w / math.sqrt(len(works))
    assert f"{mean_w:.1f}" == "314.5"
    assert f"{exact_median:.1f}" == "318.0" and f"{exact_median / m_max:.2f}" == "3.15"

    class AlwaysLast:  # an adversarial pivot rule: always the last element of the subarray
        @staticmethod
        def randint(lo: int, hi: int) -> int:
            return hi

    w = [0]
    assert quickselect(list(range(m_max)), m_max // 2, AlwaysLast(), w) == m_max // 2  # sorted input, median
    print(f"    median, largest element as pivot every time: {w[0]} elements partitioned = 101 + 100 + ... + 51")
    assert w[0] == sum(range(m_max // 2 + 1, m_max + 1)) == (51 + 101) * 51 // 2 == 3876
    w = [0]
    assert quickselect(list(range(m_max)), 0, AlwaysLast(), w) == 0  # sorted input, smallest wanted
    print(f"    k = 0, largest element as pivot every time: {w[0]} elements partitioned = n (n + 1) / 2 - 1")
    assert w[0] == m_max * (m_max + 1) // 2 - 1 == 5150
    # Kahn's algorithm visits every edge exactly once.
    deps = {f"n{i}": [f"n{j}" for j in range(i) if rng.random() < 0.1] for i in range(200)}
    ops = [0]
    assert topo_order(deps, ops) is not None
    edges = sum(len(d) for d in deps.values())
    print(f"    Kahn on 200 nodes and {edges} edges: {ops[0]} edge visits")
    assert ops[0] == edges == 2016


def brute_force_worked_examples() -> None:
    print("Worked examples against brute-force oracles")
    trades = [120, 5, 300, 42, 300, 7, 999, 18]
    assert top_k(trades, 3) == sorted(trades, reverse=True)[:3]
    feeds = [[(1, "NYSE"), (4, "NYSE"), (9, "NYSE")], [(2, "ARCA"), (4, "ARCA")], [(3, "BATS"), (10, "BATS")]]
    flat = sorted(((t, i, j, e) for i, f in enumerate(feeds) for j, (t, e) in enumerate(f)))
    assert merge_streams(feeds) == [(t, e) for t, _, _, e in flat]
    lat = [12, 7, 3, 25, 8, 19, 5, 11, 4]
    assert sorted(lat)[4] == 8
    curve = [100, 104, 101, 108, 97, 99, 110, 103]
    assert max(curve[i] - curve[j] for i in range(len(curve)) for j in range(i, len(curve))) == 11
    # Closed intervals on an integer grid: merged pieces are the maximal runs of covered minutes.
    sessions = [(570, 600), (585, 660), (780, 840), (840, 900)]
    covered = sorted({m for s, e in sessions for m in range(s, e + 1)})
    runs, start = [], covered[0]
    for a, b in zip(covered, covered[1:] + [None], strict=True):
        if b != a + 1:
            runs.append((start, a))
            start = b
    assert runs == merge_intervals(sessions)
    notionals = [250, 700, 125, 875, 400]
    pairs = [(i, j) for j in range(len(notionals)) for i in range(j) if notionals[i] + notionals[j] == 1000]
    assert pairs[0] == two_sum(notionals, 1000) == (2, 3)
    assert sum(1 for i in range(3) for j in range(i, 3) if sum([1, 1, 1][i : j + 1]) == 2) == 2
    # Union-find against connected components found by depth-first search.
    adj = defaultdict(set)
    for a, b in [(0, 1), (1, 2), (3, 4)]:
        adj[a].add(b)
        adj[b].add(a)
    seen, comps = set(), []
    for s0 in range(6):
        if s0 in seen:
            continue
        stack, comp = [s0], []
        seen.add(s0)
        while stack:
            x = stack.pop()
            comp.append(x)
            for y in adj[x] - seen:
                seen.add(y)
                stack.append(y)
        comps.append(sorted(comp))
    assert sorted(comps) == [[0, 1, 2], [3, 4], [5]]
    # Kahn with alphabetical ties is the lexicographically smallest valid order: check every permutation.
    deps = {
        "swap_pricer": ["ois_curve", "projection_curve"],
        "projection_curve": ["ois_curve"],
        "ois_curve": ["fixings"],
        "vol_surface": ["fixings"],
    }
    nodes = sorted(set(deps) | {d for ds in deps.values() for d in ds})
    valid = [p for p in itertools.permutations(nodes) if all(p.index(d) < p.index(n) for n, ds in deps.items() for d in ds)]
    assert topo_order(deps) == list(min(valid))
    # FX: enumerate every simple cycle and its rate product.
    rates = {("USD", "EUR"): 0.9, ("EUR", "GBP"): 0.8, ("GBP", "USD"): 1.4, ("EUR", "USD"): 1.1}
    ccys = sorted({a for a, _ in rates} | {b for _, b in rates})
    profitable = []
    for r in range(2, len(ccys) + 1):
        for cyc in itertools.permutations(ccys, r):
            if cyc[0] != min(cyc):
                continue  # one rotation per cycle
            legs = [(cyc[i], cyc[(i + 1) % r]) for i in range(r)]
            if all(leg in rates for leg in legs):
                prod = Fraction(1)
                for leg in legs:
                    prod *= Fraction(str(rates[leg]))
                profitable.append((cyc, prod))
    print(f"    every FX cycle and its exact rate product: {[(list(c), str(p)) for c, p in profitable]}")
    assert [(list(c), p) for c, p in profitable if p > 1] == [(["EUR", "GBP", "USD"], Fraction(126, 125))]
    assert Fraction(126, 125) == Fraction("1.008")
    assert [p for c, p in profitable if len(c) == 2] == [Fraction(99, 100)]
    # BFS against Floyd-Warshall hop counts.
    edges = [("USD", "EUR"), ("EUR", "JPY"), ("USD", "CAD"), ("JPY", "KRW")]
    names = sorted({x for e in edges for x in e})
    d = {(a, b): 0 if a == b else math.inf for a in names for b in names}
    for a, b in edges:
        d[(a, b)] = d[(b, a)] = 1
    for m in names:
        for a in names:
            for b in names:
                d[(a, b)] = min(d[(a, b)], d[(a, m)] + d[(m, b)])
    assert d[("CAD", "KRW")] == bfs_hops(edges, "CAD", "KRW") == 4
    # Trading DPs against exhaustive schedules.
    p = [7, 1, 5, 3, 6, 4]
    assert _brute_trades(p, None, 0) == 7 and _brute_trades(p, None, 2) == 3 and _brute_trades(p, 1, 0) == 5
    assert _brute_trades([3, 3, 5, 0, 0, 3, 1, 4], 2, 0) == 6
    pnl = [-2, 1, -3, 4, -1, 2, 1, -5, 4]
    best = max((sum(pnl[i : j + 1]), i, j) for i in range(len(pnl)) for j in range(i, len(pnl)))
    assert best == (6, 3, 6)
    items = [(5, 10), (4, 40), (6, 30), (3, 50)]
    subsets = [c for r in range(len(items) + 1) for c in itertools.combinations(items, r) if sum(x for x, _ in c) <= 10]
    best_subset = max(subsets, key=lambda c: sum(y for _, y in c))
    assert sum(y for _, y in best_subset) == 90 and sorted(best_subset) == [(3, 50), (4, 40)]
    ways = sum(1 for q in range(5) for dm in range(11) for nk in range(21) if 25 * q + 10 * dm + 5 * nk <= 100)
    assert ways == 242  # pennies make up the rest, so each (quarters, dimes, nickels) choice is one way
    assert all(2 * a + 4 * b != 7 for a in range(4) for b in range(2))  # 7 is odd: no way with lots 2 and 4
    assert _brute_min_lots(63, [1, 5, 10, 25]) == 6
    seq = [10, 9, 2, 5, 3, 7, 101, 18]
    longest = max(r for r in range(1, 9) for c in itertools.combinations(seq, r) if all(a < b for a, b in itertools.pairwise(c)))
    assert longest == 4
    assert _brute_split([7, 2, 5, 10, 8], 2) == 18
    # Welford worked example in exact rationals.
    w_xs = [2, 4, 4, 4, 5, 5, 7, 9]
    w_mean = Fraction(sum(w_xs), len(w_xs))
    w_m2 = sum((x - w_mean) ** 2 for x in w_xs)
    assert w_mean == 5 and w_m2 / len(w_xs) == 4 and f"{float(w_m2 / (len(w_xs) - 1)):.6f}" == "4.571429"
    print("    top-k, feed merge, quickselect, drawdown, intervals, two-sum, prefix sums, union-find, Kahn order,")
    print("    FX cycles, BFS, trading DPs, Kadane, knapsack, lot DPs, LIS and order slicing all match")


def _brute_trades(prices: list[float], max_trades: int | None, fee: float) -> float:
    """Best P&L over every buy/hold/sell schedule (one unit, at most `max_trades` round trips)."""
    best = -math.inf
    n = len(prices)
    for actions in itertools.product((0, 1), repeat=n):  # 1 = long during day i (bought at or before i's price)
        pnl, trades, pos = 0.0, 0, 0
        for i in range(n):
            if actions[i] and not pos:
                pnl -= prices[i]
                pos = 1
            elif not actions[i] and pos:
                pnl += prices[i] - fee
                pos, trades = 0, trades + 1
        if pos:
            continue  # must end flat
        if max_trades is None or trades <= max_trades:
            best = max(best, pnl)
    return best


def random_brute_checks(rng: random.Random) -> None:
    for _ in range(150):
        n = rng.randint(1, 9)
        prices = [rng.randint(1, 20) for _ in range(n)]
        fee = rng.randint(0, 3)
        assert best_unlimited_trades(prices, fee) == _brute_trades(prices, None, fee)
        kk = rng.randint(1, 3)
        assert best_k_trades(prices, kk) == _brute_trades(prices, kk, 0)
        items = [(rng.randint(1, 8), rng.randint(0, 50)) for _ in range(rng.randint(0, 7))]
        cap = rng.randint(0, 20)
        choices = (c for r in range(len(items) + 1) for c in itertools.combinations(items, r))
        brute = max(sum(v for _, v in c) for c in choices if sum(x for x, _ in c) <= cap)
        assert knapsack(cap, items) == brute
        seq = [rng.randint(0, 9) for _ in range(rng.randint(1, 9))]
        lis = max(r for r in range(1, len(seq) + 1) for c in itertools.combinations(seq, r) if all(a < b for a, b in itertools.pairwise(c)))
        assert lis_length(seq) == lis
        arr = [rng.randint(-3, 3) for _ in range(rng.randint(1, 12))]
        target = rng.randint(-3, 3)
        runs = (arr[i : j + 1] for i in range(len(arr)) for j in range(i, len(arr)))
        assert count_subarrays_with_sum(arr, target) == sum(1 for run in runs if sum(run) == target)
    # Greedy is optimal for the 1, 5, 10, 25 lot system on every amount up to 500, not just 63.
    assert all(greedy_lots(a, [1, 5, 10, 25]) == min_lots(a, [1, 5, 10, 25]) for a in range(501))
    # LRU against a list kept in recency order.
    cache, ref = LRUCache(3), []
    for _ in range(2000):
        key = "k" + str(rng.randint(0, 5))
        if rng.random() < 0.5:
            got = cache.get(key)
            if key in ref:
                ref.remove(key)
                ref.append(key)
                assert got is not None
            else:
                assert got is None
        else:
            cache.put(key, 1.0)
            if key in ref:
                ref.remove(key)
            ref.append(key)
            if len(ref) > 3:
                ref.pop(0)
        assert list(cache.data) == ref
    print("    random trading schedules, knapsacks, LIS, prefix-sum counts, greedy lots and LRU match brute force")


def _brute_split(sizes: list[int], m: int) -> int:
    best = math.inf
    n = len(sizes)
    for mask in range(1 << (n - 1)):  # each bit: cut after position i
        if bin(mask).count("1") + 1 > m:
            continue
        cur, worst = 0, 0
        for i, s in enumerate(sizes):
            cur += s
            if i == n - 1 or mask >> i & 1:
                worst, cur = max(worst, cur), 0
        best = min(best, worst)
    return int(best)


def _brute_min_lots(amount: int, lots: list[int]) -> int:
    best = math.inf
    for q in range(amount // 25 + 1):
        for d in range((amount - 25 * q) // 10 + 1):
            for n in range((amount - 25 * q - 10 * d) // 5 + 1):
                p = amount - 25 * q - 10 * d - 5 * n
                best = min(best, q + d + n + p)
    return int(best)


if __name__ == "__main__":
    main()
