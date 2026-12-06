// Unit tests for the miniature pricing library (12-Quant-Development/code/cpp/pricing_library.hpp),
// used by 12-Quant-Development/10-Pricing-Library-Design.md.
//
// Every price and Greek is asserted against a route that shares no code with the engine under test:
//   closed form   vs Simpson quadrature of the discounted payoff, put-call parity, literals
//                 recomputed in Python with math.erf
//   Greeks        vs central finite differences through the observer graph, and parity identities
//   CRR tree      vs the binomial sum (weights from lgamma), the closed form at O(1/N), and the
//                 error ratio between N and 2N
//   Monte Carlo   vs the closed form within 4 standard errors, and its error estimate vs the
//                 spread of the estimates over 20 seeds
//   AAD           vs finite differences and the closed-form Greeks
//   calibration   vs repricing at the solved vol
// Also: lazy caching and invalidation, engine swaps, observer lifetime, limits (short expiry, low
// vol, deep in and out of the money, negative rates) and loud failure on bad inputs.
// Framework-free; exits non-zero on failure.

#include "pricing_library.hpp"

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <iostream>
#include <limits>
#include <memory>
#include <numbers>
#include <random>
#include <stdexcept>

namespace {

int g_failures = 0;
int g_total = 0;

#define EXPECT(cond)                                                                 \
    do {                                                                             \
        ++g_total;                                                                   \
        if (!(cond)) {                                                               \
            ++g_failures;                                                            \
            std::cerr << "  FAIL: " << __FILE__ << ":" << __LINE__ << " -> " #cond << std::endl; \
        }                                                                            \
    } while (0)

#define RUN_TEST(fn)                                                   \
    do {                                                               \
        std::cout << "[RUN ] " #fn << std::endl;                       \
        const int before = g_failures;                                 \
        fn();                                                          \
        std::cout << (g_failures == before ? "[ OK ] " : "[FAIL] ") << #fn << std::endl; \
    } while (0)

bool near(double a, double b, double tol) { return std::fabs(a - b) <= tol; }

using namespace pricing;

// A complete market: S = 100, r = 5%, q = 2%, sigma = 25% unless a test changes it.
struct Market {
    SimpleQuote spot{100.0};
    SimpleQuote rate{0.05};
    SimpleQuote dividend{0.02};
    SimpleQuote vol{0.25};
    FlatYieldCurve riskFree{rate};
    FlatYieldCurve dividendCurve{dividend};
    FlatVolSurface surface{vol};
    BlackScholesProcess process{spot, riskFree, dividendCurve, surface};
    std::shared_ptr<AnalyticEuropeanEngine> analytic = std::make_shared<AnalyticEuropeanEngine>(process);
};

template <typename Fn>
bool throws_domain_error(Fn&& fn) {
    try {
        fn();
    } catch (const std::domain_error&) {
        return true;
    }
    return false;
}

// Independent route 1: composite Simpson on df * E[payoff(F exp(-v^2 T / 2 + v sqrt(T) z))] over
// z in [-12, 12]. No normal CDF, no d1 or d2. The payoff kink limits Simpson to O(h^2), about 1e-8
// at this step, and the tails beyond 12 standard deviations are below 1e-30.
double quadraturePrice(OptionType type, double s, double k, double r, double q, double sigma, double t) {
    const int n = 480000;  // even
    const double lo = -12.0;
    const double h = 24.0 / n;
    const double drift = (r - q - 0.5 * sigma * sigma) * t;
    const double diffusion = sigma * std::sqrt(t);
    const auto f = [&](double z) {
        const double st = s * std::exp(drift + diffusion * z);
        const double payoff = type == OptionType::Call ? std::max(st - k, 0.0) : std::max(k - st, 0.0);
        return payoff * std::exp(-0.5 * z * z);
    };
    double sum = f(lo) + f(lo + 24.0);
    for (int i = 1; i < n; ++i) sum += (i % 2 == 1 ? 4.0 : 2.0) * f(lo + i * h);
    return std::exp(-r * t) * sum * h / 3.0 / std::sqrt(2.0 * std::numbers::pi);
}

// Independent route 2: the European CRR price as a binomial sum, with the weights from lgamma
// instead of a backward induction.
double crrBinomialSum(OptionType type, double s, double k, double r, double q, double sigma, double t, int n) {
    const double dt = t / n;
    const double u = std::exp(sigma * std::sqrt(dt));
    const double p = (std::exp((r - q) * dt) - 1.0 / u) / (u - 1.0 / u);
    double sum = 0.0;
    for (int j = 0; j <= n; ++j) {
        const double logWeight =
            std::lgamma(n + 1.0) - std::lgamma(j + 1.0) - std::lgamma(n - j + 1.0) + j * std::log(p) + (n - j) * std::log1p(-p);
        const double st = s * std::exp((2.0 * j - n) * sigma * std::sqrt(dt));
        sum += std::exp(logWeight) * (type == OptionType::Call ? std::max(st - k, 0.0) : std::max(k - st, 0.0));
    }
    return std::exp(-r * t) * sum;
}

struct Case {
    double s, k, r, q, sigma, t;
};

// At the money, in and out of the money, with dividends, a negative rate, short and long expiries.
const Case kCases[] = {{100.0, 100.0, 0.05, 0.0, 0.20, 1.0},  {100.0, 95.0, 0.05, 0.02, 0.25, 1.5}, {100.0, 130.0, 0.03, 0.01, 0.35, 0.25},
                       {100.0, 60.0, 0.01, 0.04, 0.15, 3.0},  {100.0, 105.0, -0.01, 0.0, 0.10, 2.0}, {42.0, 40.0, 0.10, 0.0, 0.20, 0.5}};

void test_closed_form_matches_quadrature_and_parity() {
    for (const Case& c : kCases) {
        SimpleQuote spot(c.s), rate(c.r), dividend(c.q), vol(c.sigma);
        FlatYieldCurve rf(rate), dc(dividend);
        FlatVolSurface surface(vol);
        BlackScholesProcess process(spot, rf, dc, surface);
        auto engine = std::make_shared<AnalyticEuropeanEngine>(process);
        EuropeanOption call(OptionType::Call, c.k, c.t);
        EuropeanOption put(OptionType::Put, c.k, c.t);
        call.setPricingEngine(engine);
        put.setPricingEngine(engine);
        EXPECT(near(call.NPV(), quadraturePrice(OptionType::Call, c.s, c.k, c.r, c.q, c.sigma, c.t), 1e-6));
        EXPECT(near(put.NPV(), quadraturePrice(OptionType::Put, c.s, c.k, c.r, c.q, c.sigma, c.t), 1e-6));
        const double dfQ = std::exp(-c.q * c.t);
        const double dfR = std::exp(-c.r * c.t);
        EXPECT(near(call.NPV() - put.NPV(), c.s * dfQ - c.k * dfR, 1e-12));
        // Differentiating parity: delta_c - delta_p = e^{-qT}, equal gamma and vega, rho_c - rho_p = K T e^{-rT}.
        const OptionResults rc = call.results();
        const OptionResults rp = put.results();
        EXPECT(near(rc.delta - rp.delta, dfQ, 1e-12));
        EXPECT(near(rc.gamma, rp.gamma, 1e-14) && near(rc.vega, rp.vega, 1e-12));
        EXPECT(near(rc.rho - rp.rho, c.k * c.t * dfR, 1e-10));
        // Model-free bounds.
        EXPECT(rc.value >= std::max(c.s * dfQ - c.k * dfR, 0.0) && rc.value <= c.s * dfQ);
        EXPECT(rp.value >= std::max(c.k * dfR - c.s * dfQ, 0.0) && rp.value <= c.k * dfR);
    }
}

// Every analytic Greek of calls and puts against a central difference of repriced values.
void test_analytic_greeks_match_central_differences() {
    for (const Case& c : kCases) {
        SimpleQuote spot(c.s), rate(c.r), dividend(c.q), vol(c.sigma);
        FlatYieldCurve rf(rate), dc(dividend);
        FlatVolSurface surface(vol);
        BlackScholesProcess process(spot, rf, dc, surface);
        auto engine = std::make_shared<AnalyticEuropeanEngine>(process);
        for (OptionType type : {OptionType::Call, OptionType::Put}) {
            EuropeanOption option(type, c.k, c.t);
            option.setPricingEngine(engine);
            const OptionResults r = option.results();
            EXPECT(near(bumpGreek(option, spot, 1e-4 * c.s, Difference::Central), r.delta, 1e-7));
            EXPECT(near(bumpGreek(option, vol, 1e-4, Difference::Central), r.vega, 1e-4));
            EXPECT(near(bumpGreek(option, rate, 1e-5, Difference::Central), r.rho, 1e-5));
            // Gamma from a second difference with a 0.1% bump: the truncation term (h^2 / 12 times the
            // fourth derivative) and the round-off term (4 eps V / h^2) are both far below the tolerance.
            const double h = 1e-3 * c.s;
            const double mid = option.NPV();
            spot.setValue(c.s + h);
            const double up = option.NPV();
            spot.setValue(c.s - h);
            const double down = option.NPV();
            spot.setValue(c.s);
            EXPECT(near((up - 2.0 * mid + down) / (h * h), r.gamma, 2e-6));
            // AAD against finite differences, including the dividend sensitivity the engine does not report.
            const AadGreeks g = aadGreeks(type, c.s, c.k, c.r, c.q, c.sigma, c.t);
            EXPECT(near(g.value, quadraturePrice(type, c.s, c.k, c.r, c.q, c.sigma, c.t), 1e-6));
            EXPECT(near(g.delta, bumpGreek(option, spot, 1e-4 * c.s, Difference::Central), 1e-7));
            EXPECT(near(g.vega, bumpGreek(option, vol, 1e-4, Difference::Central), 1e-4));
            EXPECT(near(g.rho, bumpGreek(option, rate, 1e-5, Difference::Central), 1e-5));
            EXPECT(near(g.dividendRho, bumpGreek(option, dividend, 1e-5, Difference::Central), 1e-5));
        }
    }
}

// The numbers the note quotes for S = K = 100, r = 5%, q = 0, sigma = 20%, T = 1. The literals were
// recomputed in Python (math.erf for the normal CDF, bisection for the implied vol, a binomial sum
// for the tree), not copied from this library's output, and are checked at the rounding the note prints.
void test_note_literals() {
    SimpleQuote spot(100.0), rate(0.05), dividend(0.0), vol(0.20);
    FlatYieldCurve rf(rate), dc(dividend);
    FlatVolSurface surface(vol);
    BlackScholesProcess process(spot, rf, dc, surface);
    auto engine = std::make_shared<AnalyticEuropeanEngine>(process);
    EuropeanOption call(OptionType::Call, 100.0, 1.0);
    EuropeanOption put(OptionType::Put, 100.0, 1.0);
    call.setPricingEngine(engine);
    put.setPricingEngine(engine);
    const OptionResults r = call.results();
    EXPECT(near(r.value, 10.4506, 5e-5) && near(put.NPV(), 5.5735, 5e-5));
    EXPECT(near(r.delta, 0.6368, 5e-5) && near(r.gamma, 0.01876, 5e-6) && near(r.vega, 37.524, 5e-4) && near(r.rho, 53.232, 5e-4));
    EXPECT(near(r.delta, 0.6368306512, 5e-11) && near(r.vega, 37.524035, 5e-7) && near(r.rho, 53.232482, 5e-7));
    EXPECT(near(aadGreeks(OptionType::Call, 100.0, 100.0, 0.05, 0.0, 0.20, 1.0).dividendRho, -63.683065, 5e-7));
    spot.setValue(101.0);
    EXPECT(near(call.NPV(), 11.0967, 5e-5));
    spot.setValue(100.0);
    const CalibrationResult cal = calibrateVolatility(call, vol, 12.0);
    EXPECT(near(cal.vol, 0.241117, 5e-7));
    EXPECT(near(quadraturePrice(OptionType::Call, 100.0, 100.0, 0.05, 0.0, cal.vol, 1.0), 12.0, 1e-6));
    vol.setValue(0.20);
    // The CRR table: rollback against the binomial sum, and against the Python-computed literals.
    const int steps[] = {50, 51, 100, 101, 500, 1000};
    const double table[] = {10.4107, 10.4850, 10.4306, 10.4680, 10.4466, 10.4486};
    for (int i = 0; i < 6; ++i) {
        call.setPricingEngine(std::make_shared<BinomialCrrEngine>(process, steps[i]));
        EXPECT(near(call.NPV(), crrBinomialSum(OptionType::Call, 100.0, 100.0, 0.05, 0.0, 0.20, 1.0, steps[i]), 1e-9));
        EXPECT(near(call.NPV(), table[i], 5e-5));
    }
}

// O(1/N): the tree error is bounded by C / N in every case, and at the money doubling N halves it
// while its sign alternates with the parity of N.
void test_crr_converges_at_first_order() {
    for (const Case& c : kCases) {
        SimpleQuote spot(c.s), rate(c.r), dividend(c.q), vol(c.sigma);
        FlatYieldCurve rf(rate), dc(dividend);
        FlatVolSurface surface(vol);
        BlackScholesProcess process(spot, rf, dc, surface);
        for (OptionType type : {OptionType::Call, OptionType::Put}) {
            EuropeanOption option(type, c.k, c.t);
            option.setPricingEngine(std::make_shared<AnalyticEuropeanEngine>(process));
            const double exact = option.NPV();
            for (int n : {200, 201, 800}) {
                option.setPricingEngine(std::make_shared<BinomialCrrEngine>(process, n));
                EXPECT(near(option.NPV(), crrBinomialSum(type, c.s, c.k, c.r, c.q, c.sigma, c.t, n), 1e-9));
                EXPECT(std::fabs(option.NPV() - exact) < 0.1 * c.k / n);  // C = 0.1 x strike covers every case here
            }
        }
    }
    Market m;
    m.dividend.setValue(0.0);
    m.vol.setValue(0.20);
    EuropeanOption call(OptionType::Call, 100.0, 1.0);
    call.setPricingEngine(m.analytic);
    const double exact = call.NPV();
    double err[4] = {};
    const int steps[4] = {500, 1000, 501, 1001};
    for (int i = 0; i < 4; ++i) {
        call.setPricingEngine(std::make_shared<BinomialCrrEngine>(m.process, steps[i]));
        err[i] = call.NPV() - exact;
    }
    EXPECT(err[0] < 0.0 && err[1] < 0.0 && err[2] > 0.0 && err[3] > 0.0);
    EXPECT(err[0] / err[1] > 1.95 && err[0] / err[1] < 2.05);
    EXPECT(err[2] / err[3] > 1.95 && err[2] / err[3] < 2.05);
}

// 20 seeds: every estimate within 4 standard errors of the closed form, and the reported standard
// error consistent with the observed spread of the 20 estimates (whose own relative error is about
// 1 / sqrt(2 x 19) = 16%, so a factor of 2 either way is a safe band).
void test_monte_carlo_error_estimate_is_honest() {
    Market m;
    for (OptionType type : {OptionType::Call, OptionType::Put}) {
        EuropeanOption option(type, 105.0, 1.0);
        option.setPricingEngine(m.analytic);
        const double exact = option.NPV();
        double sum = 0.0, sumSq = 0.0, meanErr = 0.0;
        const int seeds = 20;
        for (int seed = 1; seed <= seeds; ++seed) {
            option.setPricingEngine(std::make_shared<MonteCarloEuropeanEngine>(m.process, 20000, static_cast<std::uint64_t>(seed)));
            const OptionResults r = option.results();
            EXPECT(std::fabs(r.value - exact) < 4.0 * r.errorEstimate);
            sum += r.value;
            sumSq += r.value * r.value;
            meanErr += r.errorEstimate / seeds;
        }
        const double mean = sum / seeds;
        const double spread = std::sqrt((sumSq - seeds * mean * mean) / (seeds - 1));
        EXPECT(spread > 0.5 * meanErr && spread < 2.0 * meanErr);
        EXPECT(std::fabs(mean - exact) < 4.0 * meanErr / std::sqrt(static_cast<double>(seeds)));
    }
}

// Limits the closed form must reach without NaN: no time value as T or sigma go to zero, and the
// deep in and out of the money ends.
void test_limits_and_extremes() {
    Market m;  // S = 100, r = 5%, q = 2%, sigma = 25%
    const auto price = [&](OptionType type, double k, double t) {
        EuropeanOption o(type, k, t);
        o.setPricingEngine(m.analytic);
        return o.results();
    };
    // T -> 0: intrinsic value, delta 1 in the money and 0 out of it.
    EXPECT(near(price(OptionType::Call, 90.0, 1e-9).value, 10.0, 1e-6) && near(price(OptionType::Call, 90.0, 1e-9).delta, 1.0, 1e-9));
    EXPECT(price(OptionType::Call, 110.0, 1e-9).value == 0.0 && price(OptionType::Call, 110.0, 1e-9).delta == 0.0);
    EXPECT(near(price(OptionType::Put, 110.0, 1e-9).value, 10.0, 1e-6));
    // sigma -> 0: the discounted intrinsic value against the forward.
    m.vol.setValue(1e-9);
    const double fwdIntrinsic = 100.0 * std::exp(-0.02 * 2.0) - 90.0 * std::exp(-0.05 * 2.0);
    EXPECT(near(price(OptionType::Call, 90.0, 2.0).value, fwdIntrinsic, 1e-9));
    EXPECT(price(OptionType::Put, 90.0, 2.0).value == 0.0);
    m.vol.setValue(0.25);
    // Deep out of the money: tiny, non-negative, finite. Deep in the money: the forward value.
    const OptionResults otm = price(OptionType::Call, 1e6, 1.0);
    EXPECT(otm.value >= 0.0 && otm.value < 1e-100 && std::isfinite(otm.delta) && std::isfinite(otm.gamma) && std::isfinite(otm.vega));
    const OptionResults itm = price(OptionType::Call, 1e-6, 1.0);
    EXPECT(near(itm.value, 100.0 * std::exp(-0.02) - 1e-6 * std::exp(-0.05), 1e-12) && near(itm.delta, std::exp(-0.02), 1e-12));
    // Zero, negative or infinite expiry and strike are rejected at construction.
    for (double bad : {0.0, -1.0, std::numeric_limits<double>::infinity()}) {
        bool threwExpiry = false, threwStrike = false;
        try {
            EuropeanOption o(OptionType::Call, 100.0, bad);
        } catch (const std::invalid_argument&) {
            threwExpiry = true;
        }
        try {
            EuropeanOption o(OptionType::Call, bad, 1.0);
        } catch (const std::invalid_argument&) {
            threwStrike = true;
        }
        EXPECT(threwExpiry && threwStrike);
    }
    EuropeanOption call(OptionType::Call, 100.0, 1.0);
    call.setPricingEngine(m.analytic);
    m.vol.setValue(0.0);
    EXPECT(throws_domain_error([&] { (void)call.NPV(); }));
    m.vol.setValue(0.25);
    m.spot.setValue(0.0);
    EXPECT(throws_domain_error([&] { (void)call.NPV(); }));
    m.spot.setValue(100.0);
    // An overflowing price is rejected by the instrument instead of being cached as inf.
    m.rate.setValue(-800.0);
    EuropeanOption put(OptionType::Put, 100.0, 1.0);
    put.setPricingEngine(m.analytic);
    EXPECT(throws_domain_error([&] { (void)put.NPV(); }));
    EXPECT(!put.isCalculated());
    m.rate.setValue(0.05);
    // A zero or non-finite bump would return 0/0; a NaN calibration target has no implied vol.
    for (double h : {0.0, std::numeric_limits<double>::quiet_NaN(), std::numeric_limits<double>::infinity()}) {
        bool threw = false;
        try {
            (void)bumpGreek(call, m.spot, h, Difference::Central);
        } catch (const std::invalid_argument&) {
            threw = true;
        }
        EXPECT(threw && m.spot.value() == 100.0);
    }
    // A finite bump that rounds away is no better: 100 + 1e-15 == 100 (the spacing of doubles at
    // 100 is 2^-46, about 1.4e-14), so both prices would be equal and the "delta" exactly zero.
    EXPECT(100.0 + 1e-15 == 100.0 && 100.0 - 1e-15 == 100.0 && 100.0 + 0x1.0p-46 != 100.0);
    for (const Difference scheme : {Difference::Forward, Difference::Central}) {
        bool threw = false;
        try {
            (void)bumpGreek(call, m.spot, 1e-15, scheme);
        } catch (const std::invalid_argument&) {
            threw = true;
        }
        EXPECT(threw && m.spot.value() == 100.0);
        // The smallest bump that does move the quote is priced, and the quote is restored.
        EXPECT(std::isfinite(bumpGreek(call, m.spot, 0x1.0p-46, scheme)) && m.spot.value() == 100.0);
    }
    // The same 1e-15 moves a quote of 0.05, so it is the quote's magnitude that decides.
    EXPECT(std::isfinite(bumpGreek(call, m.rate, 1e-15, Difference::Central)) && m.rate.value() == 0.05);
    EXPECT(throws_domain_error([&] { (void)calibrateVolatility(call, m.vol, std::numeric_limits<double>::quiet_NaN()); }));
    EXPECT(m.vol.value() == 0.25);
}

// The uniform map is strictly inside (0, 1) at both ends of the 64-bit range, so log(u) is finite.
void test_uniform_is_strictly_inside_unit_interval() {
    EXPECT(uniformFromBits(0) > 0.0 && uniformFromBits(~std::uint64_t{0}) < 1.0);
    EXPECT(uniformFromBits(std::uint64_t{1} << 63) == 0.5 + 0x1.0p-53);
    // The 53-bit variant this replaced: (2^53 - 1) + 0.5 is not representable and rounds to 2^53, giving exactly 1.
    EXPECT((static_cast<double>(~std::uint64_t{0} >> 11) + 0.5) * 0x1.0p-53 == 1.0);
    // The standard pins the engine: the 10000th output of a default-constructed std::mt19937_64
    // is 9981545732273789042 ([rand.predef]).
    std::mt19937_64 rng;
    for (int i = 0; i < 9999; ++i) (void)rng();
    EXPECT(rng() == 9981545732273789042ULL);
}

void test_known_answer_textbook_call() {
    // The S = 42, K = 40, r = 10%, sigma = 20%, T = 0.5 example used in Hull's Black-Scholes
    // chapter (call 4.76, put 0.81), recomputed in Python with math.erf: 4.7594 and 0.8086.
    SimpleQuote spot(42.0), rate(0.10), dividend(0.0), vol(0.20);
    FlatYieldCurve rf(rate), dc(dividend);
    FlatVolSurface surface(vol);
    BlackScholesProcess process(spot, rf, dc, surface);
    auto engine = std::make_shared<AnalyticEuropeanEngine>(process);
    EuropeanOption call(OptionType::Call, 40.0, 0.5);
    EuropeanOption put(OptionType::Put, 40.0, 0.5);
    call.setPricingEngine(engine);
    put.setPricingEngine(engine);
    EXPECT(near(call.NPV(), 4.7594, 5e-5));
    EXPECT(near(put.NPV(), 0.8086, 5e-5));
}

void test_put_call_parity_with_dividends() {
    Market m;
    EuropeanOption call(OptionType::Call, 95.0, 1.5);
    EuropeanOption put(OptionType::Put, 95.0, 1.5);
    call.setPricingEngine(m.analytic);
    put.setPricingEngine(m.analytic);
    const double rhs = 100.0 * std::exp(-0.02 * 1.5) - 95.0 * std::exp(-0.05 * 1.5);
    EXPECT(near(call.NPV() - put.NPV(), rhs, 1e-12));
    EXPECT(near(m.process.forward(1.5), 100.0 * std::exp(0.03 * 1.5), 1e-12));
}

void test_aad_matches_analytic_greeks() {
    Market m;
    EuropeanOption put(OptionType::Put, 110.0, 0.75);
    put.setPricingEngine(m.analytic);
    const OptionResults r = put.results();
    const AadGreeks g = aadGreeks(OptionType::Put, 100.0, 110.0, 0.05, 0.02, 0.25, 0.75);
    EXPECT(near(g.value, r.value, 1e-12));
    EXPECT(near(g.delta, r.delta, 1e-12));
    EXPECT(near(g.vega, r.vega, 1e-10));
    EXPECT(near(g.rho, r.rho, 1e-10));
    // dV/dq of a put is +S T e^{-qT} N(-d1) = -S T delta.
    EXPECT(near(g.dividendRho, -100.0 * 0.75 * r.delta, 1e-10));
}

void test_central_fd_matches_analytic_and_restores_quotes() {
    Market m;
    EuropeanOption call(OptionType::Call, 105.0, 2.0);
    call.setPricingEngine(m.analytic);
    const OptionResults r = call.results();
    EXPECT(near(bumpGreek(call, m.spot, 1e-3, Difference::Central), r.delta, 1e-8));
    EXPECT(near(bumpGreek(call, m.vol, 1e-4, Difference::Central), r.vega, 1e-5));
    EXPECT(near(bumpGreek(call, m.rate, 1e-5, Difference::Central), r.rho, 1e-5));
    // Forward difference is biased by about gamma * h / 2.
    const double fwd = bumpGreek(call, m.spot, 0.5, Difference::Forward);
    EXPECT(near(fwd - r.delta, 0.5 * r.gamma * 0.5, 0.05 * 0.5 * r.gamma * 0.5));
    EXPECT(m.spot.value() == 100.0 && m.vol.value() == 0.25 && m.rate.value() == 0.05);
    EXPECT(near(call.NPV(), r.value, 0.0));
}

void test_lazy_cache_and_invalidation() {
    Market m;
    EuropeanOption call(OptionType::Call, 100.0, 1.0);
    EXPECT(call.recalculations() == 0);
    call.setPricingEngine(m.analytic);
    EXPECT(!call.isCalculated());  // setting an engine does not price
    (void)call.NPV();
    (void)call.NPV();
    EXPECT(call.recalculations() == 1);
    m.vol.setValue(0.30);  // quote -> surface -> process -> engine -> option
    EXPECT(!call.isCalculated());
    (void)call.NPV();
    EXPECT(call.recalculations() == 2);
    m.vol.setValue(0.30);  // unchanged value: no notification
    EXPECT(call.isCalculated());
    m.dividend.setValue(0.0);  // any upstream node invalidates
    EXPECT(!call.isCalculated());
}

void test_engine_swap_reprices_and_converges() {
    Market m;
    EuropeanOption put(OptionType::Put, 100.0, 1.0);
    put.setPricingEngine(m.analytic);
    const double exact = put.NPV();
    const double exactDelta = put.results().delta;
    auto crr = std::make_shared<BinomialCrrEngine>(m.process, 2000);
    put.setPricingEngine(crr);
    EXPECT(!put.isCalculated());
    EXPECT(near(put.NPV(), exact, 2e-3));
    EXPECT(near(put.results().delta, exactDelta, 2e-3));
    auto mc = std::make_shared<MonteCarloEuropeanEngine>(m.process, 20000, 7);
    put.setPricingEngine(mc);
    const OptionResults r = put.results();
    EXPECT(std::fabs(r.value - exact) < 4.0 * r.errorEstimate);
    // Same seed, same number: the Monte Carlo engine is reproducible.
    MonteCarloEuropeanEngine mc2(m.process, 20000, 7);
    EXPECT(mc2.calculate(put.arguments()).value == r.value);
}

void test_old_engine_no_longer_invalidates() {
    Market m;
    SimpleQuote otherSpot(50.0);
    FlatYieldCurve rf(m.rate), dc(m.dividend);
    FlatVolSurface surface(m.vol);
    BlackScholesProcess otherProcess(otherSpot, rf, dc, surface);
    auto other = std::make_shared<AnalyticEuropeanEngine>(otherProcess);
    EuropeanOption call(OptionType::Call, 100.0, 1.0);
    call.setPricingEngine(other);
    call.setPricingEngine(m.analytic);
    (void)call.NPV();
    otherSpot.setValue(60.0);  // the detached engine must not reach the option
    EXPECT(call.isCalculated());
    EXPECT(other->observerCount() == 0);
}

void test_observer_lifetime_either_order() {
    auto quote = std::make_unique<SimpleQuote>(0.01);
    {
        FlatYieldCurve curve(*quote);
        EXPECT(quote->observerCount() == 1);
    }
    EXPECT(quote->observerCount() == 0);  // observer destroyed first: unregistered
    auto shortLived = std::make_unique<SimpleQuote>(1.0);
    struct Counter final : Observer {
        int n = 0;
        void update() override { ++n; }
    } counter;
    counter.registerWith(*shortLived);
    shortLived->setValue(2.0);
    EXPECT(counter.n == 1);
    shortLived.reset();  // observable destroyed first: the observer must not dangle
    counter.registerWith(*quote);
    quote->setValue(0.02);
    EXPECT(counter.n == 2);
}

void test_missing_engine_throws_and_stays_dirty() {
    EuropeanOption call(OptionType::Call, 100.0, 1.0);
    bool threw = false;
    try {
        (void)call.NPV();
    } catch (const std::logic_error&) {
        threw = true;
    }
    EXPECT(threw);
    EXPECT(!call.isCalculated());  // a failed calculation must not leave a stale "calculated" flag
}

// A vol of 1e-300 passes the sigma > 0 check but rounds u and d to exactly 1; with r == q the CRR
// probability is 0/0 = NaN, which must not slip through as a price.
void test_crr_rejects_degenerate_tree() {
    Market m;
    m.vol.setValue(1e-300);
    m.dividend.setValue(0.05);  // r == q
    EuropeanOption call(OptionType::Call, 100.0, 1.0);
    call.setPricingEngine(std::make_shared<BinomialCrrEngine>(m.process, 100));
    bool threw = false;
    try {
        (void)call.NPV();
    } catch (const std::domain_error&) {
        threw = true;
    }
    EXPECT(threw);
    EXPECT(!call.isCalculated());
}

// NaN fails every comparison, so a "<= 0" guard lets it through and the engine prices NaN silently.
void test_engines_reject_nan_inputs() {
    const double nan = std::numeric_limits<double>::quiet_NaN();
    Market m;
    EuropeanOption call(OptionType::Call, 100.0, 1.0);
    const std::shared_ptr<PricingEngine> engines[] = {m.analytic, std::make_shared<BinomialCrrEngine>(m.process, 50),
                                                      std::make_shared<MonteCarloEuropeanEngine>(m.process, 100, 7)};
    for (const auto& e : engines) {
        call.setPricingEngine(e);
        m.spot.setValue(nan);
        EXPECT(throws_domain_error([&] { (void)call.NPV(); }));
        m.spot.setValue(100.0);
        m.vol.setValue(nan);
        EXPECT(throws_domain_error([&] { (void)call.NPV(); }));
        m.vol.setValue(-0.1);
        EXPECT(throws_domain_error([&] { (void)call.NPV(); }));
        m.vol.setValue(0.25);
        m.rate.setValue(nan);
        EXPECT(throws_domain_error([&] { (void)call.NPV(); }));
        m.rate.setValue(0.05);
        EXPECT(std::isfinite(call.NPV()));
    }
    bool threw = false;
    try {
        EuropeanOption bad(OptionType::Call, 100.0, nan);
    } catch (const std::invalid_argument&) {
        threw = true;
    }
    EXPECT(threw);
}

// With vol 1e-300 every path ends at the forward, so each sample is the same number and the sample
// variance is zero up to rounding, which can land just below zero: the error estimate must stay a
// small non-negative number, and the price is the discounted intrinsic value against the forward.
void test_mc_error_estimate_is_finite_for_constant_payoff() {
    Market m;
    m.vol.setValue(1e-300);
    EuropeanOption call(OptionType::Call, 50.0, 1.0);
    call.setPricingEngine(std::make_shared<MonteCarloEuropeanEngine>(m.process, 1000, 3));
    const double forwardValue = std::exp(-0.05) * (100.0 * std::exp(0.05 - 0.02) - 50.0);
    EXPECT(near(call.NPV(), forwardValue, 1e-9));
    const double err = call.results().errorEstimate;
    EXPECT(err >= 0.0 && err < 1e-6);
}

// A central vol bump of 0.3 from 0.25 drives the down leg negative, which the engine rejects: the
// shared quote must come back to 0.25 for every other instrument.
void test_failed_bump_and_calibration_restore_the_quote() {
    Market m;
    EuropeanOption call(OptionType::Call, 100.0, 1.0);
    call.setPricingEngine(m.analytic);
    EXPECT(throws_domain_error([&] { (void)bumpGreek(call, m.vol, 0.3, Difference::Central); }));
    EXPECT(m.vol.value() == 0.25);
    EuropeanOption other(OptionType::Put, 90.0, 0.5);
    other.setPricingEngine(m.analytic);
    EXPECT(std::isfinite(other.NPV()));
    EXPECT(throws_domain_error([&] { (void)calibrateVolatility(call, m.vol, 1e6, 1e-12, 5); }));  // above S e^{-qT}
    EXPECT(m.vol.value() == 0.25);
    // A reachable target with one iteration and a tolerance one Newton step cannot meet.
    m.vol.setValue(0.4);
    const double target = call.NPV();
    m.vol.setValue(0.25);
    bool threw = false;
    try {
        (void)calibrateVolatility(call, m.vol, target, 1e-12, 1);
    } catch (const std::runtime_error&) {
        threw = true;
    }
    EXPECT(threw && m.vol.value() == 0.25);
}

// The price bounds of a call: S e^{-qT} - K e^{-rT} (vol to zero, when positive) below and S e^{-qT}
// (vol to infinity) above. Targets outside them have no implied vol and must be reported as such.
void test_calibration_rejects_targets_outside_no_arbitrage_bounds() {
    Market m;
    EuropeanOption call(OptionType::Call, 50.0, 1.0);
    call.setPricingEngine(m.analytic);
    const double lower = 100.0 * std::exp(-0.02) - 50.0 * std::exp(-0.05);
    const double upper = 100.0 * std::exp(-0.02);
    EXPECT(throws_domain_error([&] { (void)calibrateVolatility(call, m.vol, lower - 1.0); }));
    EXPECT(throws_domain_error([&] { (void)calibrateVolatility(call, m.vol, upper + 1e-9); }));
    EXPECT(m.vol.value() == 0.25);
}

// Deep out of the money the starting vega underflows, so a pure Newton solve stalls; the bracketed
// fallback still recovers the vol that produced the target.
void test_calibration_recovers_deep_otm_vol() {
    Market m;
    EuropeanOption call(OptionType::Call, 200.0, 0.1);
    call.setPricingEngine(m.analytic);
    EXPECT(call.results().vega < 1e-12);
    m.vol.setValue(0.9);
    const double target = call.NPV();
    m.vol.setValue(0.25);
    const CalibrationResult c = calibrateVolatility(call, m.vol, target);
    EXPECT(near(c.vol, 0.9, 1e-8) && near(call.NPV(), target, 1e-12));
}

void test_calibration_recovers_vol() {
    Market m;
    EuropeanOption call(OptionType::Call, 120.0, 0.5);
    call.setPricingEngine(m.analytic);
    m.vol.setValue(0.33);
    const double target = call.NPV();
    m.vol.setValue(0.20);
    const CalibrationResult c = calibrateVolatility(call, m.vol, target);
    EXPECT(near(c.vol, 0.33, 1e-10));
    EXPECT(c.iterations < 10);
}

}  // namespace

int main() {
    RUN_TEST(test_known_answer_textbook_call);
    RUN_TEST(test_closed_form_matches_quadrature_and_parity);
    RUN_TEST(test_analytic_greeks_match_central_differences);
    RUN_TEST(test_note_literals);
    RUN_TEST(test_crr_converges_at_first_order);
    RUN_TEST(test_monte_carlo_error_estimate_is_honest);
    RUN_TEST(test_limits_and_extremes);
    RUN_TEST(test_uniform_is_strictly_inside_unit_interval);
    RUN_TEST(test_put_call_parity_with_dividends);
    RUN_TEST(test_aad_matches_analytic_greeks);
    RUN_TEST(test_central_fd_matches_analytic_and_restores_quotes);
    RUN_TEST(test_lazy_cache_and_invalidation);
    RUN_TEST(test_engine_swap_reprices_and_converges);
    RUN_TEST(test_old_engine_no_longer_invalidates);
    RUN_TEST(test_observer_lifetime_either_order);
    RUN_TEST(test_missing_engine_throws_and_stays_dirty);
    RUN_TEST(test_crr_rejects_degenerate_tree);
    RUN_TEST(test_engines_reject_nan_inputs);
    RUN_TEST(test_mc_error_estimate_is_finite_for_constant_payoff);
    RUN_TEST(test_failed_bump_and_calibration_restore_the_quote);
    RUN_TEST(test_calibration_recovers_vol);
    RUN_TEST(test_calibration_rejects_targets_outside_no_arbitrage_bounds);
    RUN_TEST(test_calibration_recovers_deep_otm_vol);
    std::cout << "\n" << (g_total - g_failures) << "/" << g_total << " assertions passed" << std::endl;
    return g_failures == 0 ? 0 : 1;
}
