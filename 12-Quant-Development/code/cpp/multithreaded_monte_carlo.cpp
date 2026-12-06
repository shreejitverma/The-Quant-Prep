// Multithreaded Monte Carlo pricer for a European call (04-Concurrency-Lock-Free-and-Memory-Pools.md,
// 10-Pricing-Library-Design.md).
//
// Demonstrates:
// 1. A result that does not depend on the thread count or on scheduling. The work is cut into a
//    fixed number of chunks; workers claim chunk indices from one atomic counter, each chunk's sums
//    go into its own slot, and the slots are added in index order after the workers have joined.
//    The program runs the pricing with 1, 3 and hardware_concurrency workers and requires the
//    three results to be bit-identical.
// 2. No shared random generator and no per-thread seeding guesswork. Path i draws its two uniforms
//    from outputs 2i and 2i+1 of one SplitMix64 sequence (Steele, Lea and Flood, "Fast Splittable
//    Pseudorandom Number Generators", OOPSLA 2014), whose k-th output is a bijective mix of
//    seed + (k + 1) * gamma, so it can be evaluated at any index without stepping through the
//    earlier ones. The chunks therefore use disjoint blocks of one sequence and no output is used
//    twice. Disjoint is not a proof of statistical independence; the check against the closed form
//    is the empirical test. (Seeding one std::mt19937_64 per thread with different seeds gives no
//    such guarantee: the standard says nothing about how the streams of two seeds relate.)
// 3. The only shared mutable state is the atomic chunk counter and the slot vector, whose elements
//    are each written by exactly one worker and read only after the join: nothing to lock, and
//    nothing for ThreadSanitizer to report.
// 4. The normals come from Box-Muller on those uniforms, not from std::normal_distribution, whose
//    algorithm differs between libstdc++ and libc++. The estimate still goes through the platform's
//    log, cos and exp, so it is asserted against Black-Scholes within 4 standard errors and not
//    against a literal.
// Build: clang++ -std=c++20 -O2 -pthread multithreaded_monte_carlo.cpp

#include "pricing_library.hpp"

#include <algorithm>
#include <atomic>
#include <chrono>
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <cstdio>
#include <numbers>
#include <thread>
#include <vector>

namespace {

// k-th output (k = 0, 1, ...) of the SplitMix64 sequence started from `seed`.
constexpr std::uint64_t splitmix64_at(std::uint64_t seed, std::uint64_t k) {
    std::uint64_t z = seed + (k + 1) * 0x9e3779b97f4a7c15ULL;
    z = (z ^ (z >> 30)) * 0xbf58476d1ce4e5b9ULL;
    z = (z ^ (z >> 27)) * 0x94d049bb133111ebULL;
    return z ^ (z >> 31);
}
// Reference outputs of the published splitmix64 for seeds 0 and 1234567.
static_assert(splitmix64_at(0, 0) == 0xe220a8397b1dcdafULL && splitmix64_at(0, 1) == 0x6e789e6aa1b965f4ULL);
static_assert(splitmix64_at(1234567, 0) == 6457827717110365317ULL && splitmix64_at(1234567, 2) == 9817491932198370423ULL);

// The uniforms strictly inside (0, 1) come from the pricing library's mapping of 64 raw bits, the
// one its own Monte Carlo engine uses on std::mt19937_64 output; here it is fed SplitMix64 words.
using pricing::uniformFromBits;
static_assert(uniformFromBits(0) > 0.0 && uniformFromBits(~std::uint64_t{0}) < 1.0);

struct Params {
    double S, K, r, v, T;
};

struct Partial {
    double sum = 0.0;     // sum of payoffs
    double sum_sq = 0.0;  // sum of squared payoffs, for the standard error
};

constexpr std::uint64_t kChunks = 64;
constexpr std::uint64_t kPathsPerChunk = 31'250;
constexpr std::uint64_t kTotalPaths = kChunks * kPathsPerChunk;  // 2,000,000

// Paths [chunk * kPathsPerChunk, (chunk + 1) * kPathsPerChunk): a pure function of its arguments.
Partial simulate_chunk(std::uint64_t chunk, std::uint64_t seed, const Params& m) {
    const double drift = (m.r - 0.5 * m.v * m.v) * m.T;
    const double vol_sqrt_t = m.v * std::sqrt(m.T);
    Partial p;
    const std::uint64_t first = chunk * kPathsPerChunk;
    for (std::uint64_t i = first; i < first + kPathsPerChunk; ++i) {
        const double u1 = uniformFromBits(splitmix64_at(seed, 2 * i));
        const double u2 = uniformFromBits(splitmix64_at(seed, 2 * i + 1));
        const double z = std::sqrt(-2.0 * std::log(u1)) * std::cos(2.0 * std::numbers::pi * u2);
        const double payoff = std::max(m.S * std::exp(drift + vol_sqrt_t * z) - m.K, 0.0);
        p.sum += payoff;
        p.sum_sq += payoff * payoff;
    }
    return p;
}

// Runs every chunk on `workers` threads and reduces the chunk sums in index order.
Partial run(unsigned workers, std::uint64_t seed, const Params& m) {
    std::vector<Partial> slots(kChunks);
    std::atomic<std::uint64_t> next{0};
    {
        std::vector<std::jthread> pool;
        pool.reserve(workers);
        for (unsigned w = 0; w < workers; ++w) {
            pool.emplace_back([&slots, &next, seed, &m] {
                // relaxed: the counter only hands out distinct indices; the join below is what
                // makes the slot writes visible to the reducing thread.
                for (std::uint64_t c = next.fetch_add(1, std::memory_order_relaxed); c < kChunks;
                     c = next.fetch_add(1, std::memory_order_relaxed)) {
                    slots[c] = simulate_chunk(c, seed, m);
                }
            });
        }
    }  // every jthread joins here
    Partial all;
    for (const Partial& p : slots) {
        all.sum += p.sum;
        all.sum_sq += p.sum_sq;
    }
    return all;
}

double norm_cdf(double x) { return 0.5 * std::erfc(-x / std::numbers::sqrt2); }

double black_scholes_call(const Params& m) {
    const double d1 = (std::log(m.S / m.K) + (m.r + 0.5 * m.v * m.v) * m.T) / (m.v * std::sqrt(m.T));
    const double d2 = d1 - m.v * std::sqrt(m.T);
    return m.S * norm_cdf(d1) - m.K * std::exp(-m.r * m.T) * norm_cdf(d2);
}

}  // namespace

int main() {
    const Params m{100.0, 100.0, 0.05, 0.2, 1.0};
    const std::uint64_t seed = 20261016;
    const unsigned hw = std::max(1U, std::thread::hardware_concurrency());  // may report 0

    const Partial one = run(1, seed, m);
    const Partial three = run(3, seed, m);
    const auto t0 = std::chrono::steady_clock::now();
    const Partial all = run(hw, seed, m);
    const auto t1 = std::chrono::steady_clock::now();
    const bool same = one.sum == three.sum && one.sum_sq == three.sum_sq && one.sum == all.sum && one.sum_sq == all.sum_sq;

    const double n = static_cast<double>(kTotalPaths);
    const double disc = std::exp(-m.r * m.T);
    const double mean = all.sum / n;
    const double var = (all.sum_sq - n * mean * mean) / (n - 1.0);  // unbiased sample variance
    const double price = disc * mean;
    const double std_err = disc * std::sqrt(var / n);
    const double bs = black_scholes_call(m);
    const double z = (price - bs) / std_err;
    const double secs = std::chrono::duration<double>(t1 - t0).count();

    std::printf("European call S=%.0f K=%.0f r=%.2f vol=%.2f T=%.0f, %llu paths in %llu chunks\n", m.S, m.K, m.r, m.v, m.T,
                static_cast<unsigned long long>(kTotalPaths), static_cast<unsigned long long>(kChunks));
    std::printf("Monte Carlo %.4f (std err %.4f), Black-Scholes %.4f, z = %.2f\n", price, std_err, bs, z);
    std::printf("1, 3 and %u workers bit-identical: %s\n", hw, same ? "yes" : "NO");
    std::printf("%u workers: %.3f s, %.1f M paths/s (machine-dependent)\n", hw, secs, n / secs / 1e6);
    // 10.4506 is the closed form recomputed outside this file (Python, math.erf). The closed-form
    // second moment of the payoff gives a discounted standard deviation of 14.72 per path, so the
    // standard error for 2,000,000 paths is 0.0104; the sample estimate must agree with it.
    const bool ok = same && std::abs(z) < 4.0 && std::abs(bs - 10.4506) < 5e-5 && std::abs(std_err - 0.0104) < 1e-4;
    std::printf("%s\n", ok ? "within 4 standard errors of Black-Scholes" : "MONTE CARLO CHECK FAILED");
    return ok ? 0 : 1;
}
