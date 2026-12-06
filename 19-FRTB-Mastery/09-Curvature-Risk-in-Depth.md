---
type: concept
track: [quant-risk, quant-dev]
tier: senior
status: solid
prereqs: [frtb-sensitivities-based-method-vega-and-curvature, frtb-sensitivities-based-method-delta, sensitivity-definitions-and-crif, vega-risk-in-depth]
est_hours: 7
sources: [Basel Framework MAR21 Standardised approach sensitivities-based method (version effective 1 January 2023 and last updated 23 March 2026 as read on bis.org on 4 December 2026), PRA Rulebook Market Risk Advanced Standardised Approach (CRR) Part version effective 1 January 2027 as read on prarulebook.co.uk on 4 December 2026, EBA Report Results from the 2025 market risk benchmarking exercise Part 2 FRTB ASA (EBA/REP/2026/14 June 2026)]
---

# Curvature Risk in Depth

## TL;DR

- Curvature is two full revaluations per risk factor, an upward and a downward shock the size of the delta risk weight, with the linear delta effect removed: $CVR^\pm$ is the loss that delta did not explain (MAR21.5).
- To second order $CVR^\pm \approx -\frac{1}{2}\Gamma x^2 \, RW (RW \mp 0.01)$, so curvature is a gamma charge at a very large shock; at 50% the proxy is wrong by a factor between 0.36 and 3.03 in the examples below.
- A negative $CVR$ is long gamma: it earns no capital relief by itself, and the $\psi$ function removes the cross term between two negative positions so that they cannot create a charge either.
- Within a bucket the worse of the upward and downward scenarios is selected, the selection can differ by correlation scenario, and correlations are the squared delta correlations (MAR21.5(3), MAR21.100, MAR21.101).
- Delta and curvature are added, and each takes its own worst direction: for a delta-hedged option the curvature charge equals the worst revaluation loss, for an unhedged one the sum overstates it.
- The method tests one factor at a time at the two end points: a loss that peaks inside the shock range, cross-gamma and curve-shape gamma are not captured.

## Learning objectives

- Compute $CVR^+$ and $CVR^-$ for options and option books by revaluation and explain their signs.
- Derive the gamma proxy, including the term that comes from the bumped delta, and quantify where it fails.
- Aggregate curvature within and across buckets with $\psi$, the scenario selection and squared correlations, under all three correlation scenarios.
- Explain the FX scalar of 1.5 from the double count it corrects.
- State exactly how delta and curvature overlap, and name the risks curvature misses.

## Core concepts

### Scope and the optional extension (MAR21.2)

Curvature applies to the same instruments as vega: anything with optionality (MAR21.2).
A bank may also compute curvature for instruments without optionality when it manages non-linear risk holistically, provided the choice is applied consistently through time and to every instrument in the sensitivities-based method (MAR21.2(4)).
Linear instruments are not exactly linear in the regulatory risk factors: a bond is convex in yield, so including it adds a negative $CVR$ for a long position and a positive one for a short.

In the UK this needs prior PRA permission, and can only be dropped with permission (Market Risk: Advanced Standardised Approach (CRR) Part, Article 325e(3)).
The EBA's 2025 benchmarking report names "the inclusion of linear instruments in Curvature calculation" as one of the methodological alternatives available to banks after supervisory approval.
It also shows the effect: on a portfolio of two interest rate swaps the delta sensitivities agreed across banks to about 1%, and the remaining dispersion came from curvature components reported by a minority of four banks.

### The risk position (MAR21.5(2))

For each curvature risk factor $k$, summing over instruments $i$:

$$
CVR_k^+ = -\sum_i \left\{ V_i\!\left(x_k^{RW^+}\right) - V_i(x_k) - RW_k^{\text{Curvature}} \times s_{ik} \right\}, \qquad
CVR_k^- = -\sum_i \left\{ V_i\!\left(x_k^{RW^-}\right) - V_i(x_k) + RW_k^{\text{Curvature}} \times s_{ik} \right\}
$$

- A positive $CVR$ is a loss beyond the linear estimate; a negative one is a gain beyond it.
- $s_{ik}$ is the same delta used in the delta charge, with the same volatility assumption, sticky strike or sticky delta, used for the shocked prices (FAQ1 to MAR21.5).
- For FX and equity $s_{ik}$ is the delta sensitivity; for GIRR, CSR and commodity it is the sum of the delta sensitivities to all tenors of the curve (MAR21.5(2)(f)).
- Zero-rate or market-rate sensitivities are used consistently with the pricing models of MAR21.17 (FAQ2 to MAR21.5).
- If a price depends on several risk factors, curvature is determined separately for each (MAR21.5(1)(b)).

Rearranging the definition gives an identity that is useful for testing:

$$
\underbrace{-\left( V(x^{RW^+}) - V(x) \right)}_{\text{full revaluation loss, up}} = \underbrace{-RW \times s}_{\text{linear loss}} + CVR^+
$$

### Risk factors and shock sizes (MAR21.8 to MAR21.14, MAR21.97 to MAR21.99)

| Risk class | Curvature risk factor | Shock |
| :--- | :--- | :--- |
| GIRR | One per currency: every risk-free curve and tenor moved together | Parallel shift by the highest delta risk weight, the 1.7% of the 0.25-year tenor (1.2021% for a specified currency in the engine, see below) |
| CSR (all three) | One per issuer or tranche: bond and CDS curves are a single curve | Parallel shift by the bucket's delta risk weight |
| Equity | Each spot price | Relative shift equal to the delta risk weight |
| Commodity | One per commodity: the whole constructed curve | Relative shift of every tenor price by the bucket's delta risk weight |
| FX | Each currency against the reporting currency | Relative shift equal to the delta risk weight |

- There is no curvature requirement for inflation, cross-currency basis or equity repo rates (MAR21.8(5)(b), MAR21.12(3)(b)).
- The delta buckets are reused (MAR21.97).
- For commodities the shock is relative although MAR21.99 calls it a parallel shift: gold at 20% is repriced at 1.2 and 0.8 times each tenor price (FAQ1 to MAR21.99).
- A downward credit spread shock may be floored at a zero spread, with the risk weight in $CVR^-$ capped at the spread level and no cap in $CVR^+$ (FAQ2 to MAR21.99); no floor is allowed for interest rates (FAQ7 to MAR21.8).
- The text does not say whether the GIRR shock for a specified currency is 1.7% or 1.7% divided by $\sqrt 2$; the engine carries the election of MAR21.44 through, 1.2021%, and flags it as a reading.

The shocks are large: 50% for an advanced-economy large-cap financial stock, 70% for a small-cap emerging-market stock, 15% for a large-cap index.
They are the delta risk weights, calibrated as stress moves over the liquidity horizon, and they are the same for a one-week option and a five-year option.

### Why curvature exists: the gamma proxy

Expand the shocked value of a position in a relatively shocked factor $x$:

$$
V(x(1 + RW)) - V(x) = \Delta x \, RW + \tfrac{1}{2} \Gamma x^2 RW^2 + \dots
$$

The regulatory delta is itself a 1% bump, $s = \frac{V(1.01x) - V(x)}{0.01} = \Delta x + \tfrac{1}{2} \Gamma x^2 \times 0.01 + \dots$, so

$$
CVR^+ \approx -\tfrac{1}{2} \Gamma x^2 \, RW (RW - 0.01), \qquad CVR^- \approx -\tfrac{1}{2} \Gamma x^2 \, RW (RW + 0.01)
$$

The formula is exact for a quadratic value function, which the script checks.
Three things follow.

1. Curvature is the second-order term of the same shock that delta charges at first order: short gamma gives a positive $CVR$ on both sides.
2. The $\mp 0.01$ is the part of gamma that the bumped delta already contains, which is why the same delta must be used in both charges.
3. The proxy is only as good as a second-order expansion over a 15% to 70% move.

The regulation uses revaluation rather than gamma because at these shock sizes the expansion fails, and the worked examples measure by how much.

### Aggregation within a bucket (MAR21.5(3))

$$
K_b = \max(K_b^+, K_b^-), \qquad
K_b^\pm = \sqrt{\max\left(0, \; \sum_k \max(CVR_k^\pm, 0)^2 + \sum_k \sum_{l \ne k} \rho_{kl} \, CVR_k^\pm \, CVR_l^\pm \, \psi(CVR_k^\pm, CVR_l^\pm) \right)}
$$

$\psi$ is 0 if both arguments are negative and 1 otherwise.

- A negative $CVR$ contributes nothing to the sum of squares, so long gamma on one name creates no charge.
- A negative $CVR$ does offset a positive one through the cross term, scaled by the correlation.
- Two negative $CVR$s would have a positive product, and $\psi$ sets that term to zero: without it two long-gamma names would generate capital.
- If $K_b^+ = K_b^-$ the upward scenario is selected when $\sum_k CVR_k^+ > \sum_k CVR_k^-$, otherwise the downward one (MAR21.5(3)(a)(iii)).
- The selection is made separately in each correlation scenario and need not agree (MAR21.5(3)(a)).
- The other-sector buckets use $K_b = \max\left( \sum_k \max(CVR_k^+, 0), \sum_k \max(CVR_k^-, 0) \right)$ with no offsetting at all (MAR21.56, MAR21.79).

The correlation is the delta correlation squared (MAR21.100).
For jointly normal factors with correlation $\rho$, the correlation between their squares is $\rho^2$, and curvature P&L is quadratic in the factor move.
Where the delta risk factor has more dimensions than the curvature one, only the name dimension is kept: for CSR the tenor and basis correlations drop out and the name correlation alone is squared.
The high and low scenarios are applied to the squared value.

### Aggregation across buckets (MAR21.5(4))

$$
\text{Curvature risk} = \sqrt{\max\left(0, \; \sum_b K_b^2 + \sum_b \sum_{c \ne b} \gamma_{bc} \, S_b \, S_c \, \psi(S_b, S_c) \right)}
$$

$S_b$ is $\sum_k CVR_k^+$ if the upward scenario was selected for the bucket and $\sum_k CVR_k^-$ otherwise, and $\gamma_{bc}$ is the squared delta value (MAR21.101).
There is no alternative specification here: the floor at zero is in the formula.
Unlike delta, the result is not symmetric under a change of sign of the whole book: a short-gamma book is charged and its mirror image is not.

### The FX scalar of 1.5 (MAR21.98)

An option on a pair that does not include the reporting currency has two FX curvature factors, one for each currency against the reporting currency.
Shocking either one moves the cross rate by about the full risk weight, so each revaluation sees the option's whole gamma.
Two equal $CVR$s aggregated at $\gamma = 0.6^2 = 36\%$ give $\sqrt{2 + 2 \times 0.36} = 1.6492$ times one of them.
The rule lets the bank divide both $CVR^+$ and $CVR^-$ by 1.5 for such options, which brings the factor back to about 1.1.

The alternative, subject to supervisory approval, is to apply the scalar to all FX instruments, provided curvature is computed for all currencies including a shock of the reporting currency against all others.
The PRA rule spells that out: the additional set of sensitivities assumes the reporting currency appreciates or depreciates against all other currencies at once, and it is allocated to a single separate bucket (Article 325q(6)).

### How delta and curvature overlap

The risk-class requirement is delta plus vega plus curvature, each from its own formula (MAR21.7(1)).
Delta charges $RW \times |s|$ whatever the sign of the move that hurts.
Curvature takes the larger of $CVR^+$ and $CVR^-$, which need not be on the side where the delta loss occurs.

- For a delta-hedged position the delta charge is zero and each shock loses exactly its $CVR$: the curvature charge equals the worst full-revaluation loss.
- For an unhedged long option the true loss is the linear loss reduced by convexity; the negative $CVR$ is floored, so the charge overstates the worst loss by exactly $-CVR$ of the losing side.
- For an unhedged short option the worst loss is linear loss plus $CVR$ on one side, but the charge takes the larger $CVR$ from the other side: it overstates by $CVR^- - CVR^+$ in the example.

So curvature is exact for books that are run delta-neutral and conservative for directional option books.

### Where the method fails

1. End points only: a loss that peaks inside the shock range is invisible, and with it short butterflies, short digitals near the money and barrier positions.
2. One factor at a time: cross-gamma between two factors is not tested, so spread, basket, best-of and quanto structures are charged on their single-factor convexity only.
3. Parallel shifts only: GIRR, CSR and commodity curvature shift the whole curve, so gamma in curve shape, a straddle on a steepener, is not captured.
4. One shock size for all maturities: the same 50% applies to a one-week and a five-year option.
5. Log-normal models can fail outright: the downward GIRR shock can take a low forward rate negative, and no floor is allowed.

Instruments whose non-linearity the method cannot represent are meant to be picked up by the residual risk add-on (MAR23), which is a notional charge, not a risk measure.

### How banks implement it

Curvature is the expensive leg: two full revaluations of every instrument with optionality for every curvature risk factor it touches, with no shortcut from adjoint differentiation.
The revaluations come from the same pricing models as the sensitivities (MAR21.17), so the practical work is scenario generation: defining "all curves of the currency shifted in parallel", "bond and CDS curves of the issuer as one curve" and "every tenor price of the commodity scaled" in the pricing library's own market-data objects.
The capital engine then needs only two numbers per instrument and factor, which is why CRIF-style files carry $CVR^+$ and $CVR^-$ as amounts.

The EBA's 2025 exercise found curvature dispersion on the fixed-sensitivity validation portfolios "typically marginal", which is what an aggregation-only test should show.
The differences between banks sit upstream, in whether linear instruments are included and in how the shocked prices are produced.

## Worked examples

All positions and market data are hypothetical, and every number is produced and checked by [code/frtb_09_curvature.py](code/frtb_09_curvature.py).
Revalued prices are confirmed by numerical integration of the payoff, and each $CVR$ by the loss identity above.

### Example 1: single options and the gamma proxy

One-year options on a bucket 8 stock at 100 with 25% volatility, a 3% rate and a 1% dividend yield; 100,000 options each; the shock is 50% (MAR21.77, MAR21.98).

| Position | $s$ | $CVR^+$ | $CVR^-$ | Proxy up / down | Curvature |
| :--- | ---: | ---: | ---: | ---: | ---: |
| Short at-the-money call | -5,831,183 | 1,208,779 | 1,841,222 | 1,895,124 / 1,972,476 | 1,841,222 |
| Long at-the-money call | 5,831,183 | -1,208,779 | -1,841,222 | -1,895,124 / -1,972,476 | 0 |
| Short 70 put | 488,251 | 185,886 | 1,610,462 | 511,235 / 532,102 | 1,610,462 |
| Short at-the-money straddle | -1,761,869 | 2,417,558 | 3,682,444 | 3,790,248 / 3,944,952 | 3,682,444 |

The proxy overstates the short call's upward $CVR$, which is 0.638 of it, because gamma dies away as the call goes deep in the money.
It understates the short out-of-the-money put badly: the downward $CVR$ is 3.027 times the proxy, because a 50% fall takes the put from far out of the money to deep in the money, and its current gamma is small.
On the upside the same put's $CVR$ is 0.364 of the proxy.
A gamma-times-shock-squared approximation is therefore unusable for capital at these shock sizes, in both directions.

### Example 2: $\psi$ and negative curvature

Two names in bucket 8 have a delta correlation of 25%, so a curvature correlation of 6.25%.
Take the same $CVR$ on both sides for simplicity.

| $CVR$ of the two names | $K_b$ | Why |
| :--- | ---: | :--- |
| (100, 60) | 119.791 | $\sqrt{100^2 + 60^2 + 2 \times 0.0625 \times 6000}$ |
| (100, -60) | 96.177 | $\sqrt{100^2 - 2 \times 0.0625 \times 6000}$: the long-gamma name offsets through the cross term only |
| (-100, -60) | 0 | No positive squares, and $\psi = 0$ removes the cross term |
| (20, -200) | 0 | $400 - 500 < 0$, floored |

Without $\psi$ the third book, long gamma in both names, would be charged 27.386.
Across buckets the same logic applies to $S_b$: bucket 8 with $S = 100$ and bucket 5 with $S = -60$ at $\gamma = 15\%^2 = 2.25\%$ give 98.641.

### Example 3: the selected scenario depends on the correlation scenario

Two indices in bucket 12, with curvature correlation $80\%^2 = 64\%$, have $CVR^+ = (100, -30)$ and $CVR^- = (70, 20)$.

| Scenario | $\rho$ | $K^+$ | $K^-$ | Selected | $S_b$ |
| :--- | ---: | ---: | ---: | :--- | ---: |
| Medium | 64% | 78.486 | 84.214 | Down | 90 |
| High | 80% | 72.111 | 86.833 | Down | 90 |
| Low | 48% | 84.380 | 81.511 | Up | 70 |

A higher correlation helps the upward side, where the two positions offset, and hurts the downward side, where they add.
For a single long-gamma name with $CVR^+ = -30$ and $CVR^- = -80$ both sides give zero, the tie rule selects the upward scenario because $-30 > -80$, and $S_b = -30$ is carried to the across-bucket formula.

### Example 4: the FX scalar

A USD-reporting bank is short a one-year at-the-money EUR call on EUR 10 million, once against USD and once against JPY, at 10% volatility.
The shock is $15\% / \sqrt 2 = 10.6066\%$ because both pairs are specified and the bank takes the election of MAR21.88.

| Option | Factor | $CVR^+$ | $CVR^-$ |
| :--- | :--- | ---: | ---: |
| EUR/USD | EUR | 172,390 | 255,668 |
| EUR/JPY | EUR | 196,532 | 231,449 |
| EUR/JPY | JPY | 170,973 | 262,117 |

The EUR/USD option has a curvature charge of 255,668.
The EUR/JPY option, aggregated across its two buckets at 36%, has 407,375, which is 1.593 times as much for the same gamma.
Dividing its $CVR$s by 1.5 gives 271,583, or 1.062 times.
The USD value of the EUR/JPY option is homogeneous of degree one in the two USD exchange rates, so a joint move of both is exactly linear: all of its convexity is in the relative move, and each single-currency shock sees all of it.

### Example 5: delta plus curvature against the worst loss

| Position | Delta charge | Curvature | Sum | Worst full-revaluation loss |
| :--- | ---: | ---: | ---: | ---: |
| Long at-the-money call | 2,915,592 | 0 | 2,915,592 | 1,074,370 |
| Short at-the-money call | 2,915,592 | 1,841,222 | 4,756,814 | 4,124,371 |
| Short call, delta-hedged with stock | 0 | 1,841,222 | 1,841,222 | 1,841,222 |

The long call's charge exceeds its worst loss by 1,841,222, which is exactly the negative $CVR^-$ that the floor discards.
The short call's worst loss is on the upside, $2{,}915{,}592 + 1{,}208{,}779$, but the curvature charge takes the larger downward $CVR$, so the sum overstates by $1{,}841{,}222 - 1{,}208{,}779 = 632{,}443$.
Once the stock hedge removes the delta, the downward shock really is the worst case and the charge is exact.

### Example 6: a delta-hedged equity volatility book

| Name | Bucket | Position | Shock | $CVR^+$ | $CVR^-$ |
| :--- | :--- | :--- | ---: | ---: | ---: |
| ALPHA | 8 | Short 50,000 straddles | 50% | 1,208,779 | 1,841,222 |
| BETA | 8 | Short 80,000 straddles | 50% | 856,864 | 1,336,907 |
| GAMMA | 8 | Long 30,000 strangles | 50% | -1,284,821 | -1,915,652 |
| INDEX | 12 | Short 2,000 downside puts | 15% | 124,057 | 261,403 |

Each option position is delta-hedged with stock or futures, so the equity delta charge is zero.

| Scenario | $K_8$ | $K_{12}$ | Equity curvature |
| :--- | ---: | ---: | ---: |
| Medium | 2,173,496 | 261,403 | 2,219,476 |
| High | 2,147,267 | 261,403 | 2,201,399 |
| Low | 2,199,413 | 261,403 | 2,237,408 |

The downward scenario is selected in both buckets in every scenario.
The simple sum of the three short-gamma $CVR^-$ values is 3,439,532; the long-gamma GAMMA position and the low squared correlations bring bucket 8 down to 2,173,496.
The low scenario binds, because the only offset in the book is the long-gamma name and it offsets less when correlations are low.
Buckets 8 and 12 are joined at $\gamma = 45\%^2 = 20.25\%$.

### Example 7: GIRR curvature of a swaption straddle

A desk is short a 5-year into 5-year at-the-money swaption straddle on USD 100 million, priced with a Black model at 30% on a flat 4% curve.
The forward swap rate is 4.081% and the shock is 1.2021%, which takes the forward to 2.837% on the downside.

- $s = -38{,}165{,}314$, the sensitivity to a 1 basis point parallel shift divided by 0.0001.
- $CVR^+ = 547{,}320$ and $CVR^- = 921{,}671$, so the GIRR curvature charge is 921,671.
- The second-order proxies are 708,074 and 719,953: they explain the average of the two sides and none of the asymmetry.

On a flat 1% curve the forward is 1.005% and the downward shock takes it to -0.202%.
A log-normal model cannot produce a price there, and the rule allows no floor on rates, so the bank needs a shifted log-normal or normal model for the revaluation even if it quotes log-normal volatilities.

### Example 8: two losses the method does not see

A desk is short two one-month index butterflies, 10,000 each, centred 7% above and 7% below a spot of 5,000, and hedges the option delta of -806,596 with futures.
At both shocked levels the butterflies are worthless, a gain beyond delta: $CVR^+ = -258{,}953$ and $CVR^- = -54{,}221$.
Delta is hedged and both $CVR$s are negative, so delta plus curvature capital is zero.
Scanning the range in steps of 0.05% finds a worst loss of 249,066 at -7.35%.

A desk is short 100,000 Margrabe options to exchange BETA for ALPHA, both at 100 in bucket 8, worth -1,096,017.
Each name alone gives $CVR^+ = 1{,}178{,}566$ and $CVR^- = 1{,}692{,}059$, and in the medium scenario the charge is 3,070,504 of delta plus 2,466,579 of curvature, 5,537,083 in total.
If both stocks rise 50% the loss is 548,009, exactly 50% of the value, because the payoff is homogeneous.
If ALPHA rises 50% while BETA falls 50% the loss is 8,804,503: the method never moves two factors against each other, and the 25% delta correlation assumes they mostly move together.

## Pitfalls

- Using a delta in the curvature formula that differs from the one in the delta charge, or a different volatility assumption for the shocked prices: first-order risk leaks into curvature.
- Approximating $CVR$ with gamma: at regulatory shock sizes the error is a factor of three in either direction.
- Netting a negative $CVR$ against vega or delta capital: a negative curvature position offsets only other curvature, and only through correlation.
- Forgetting $\psi$ in a hand calculation and charging a long-gamma book.
- Selecting the upward or downward scenario once and reusing it for all three correlation scenarios.
- Applying the scenario multipliers to the delta correlation and squaring afterwards; the rule squares first.
- Dividing every FX $CVR$ by 1.5: without supervisory approval the scalar is only for options that do not reference the reporting currency.
- Flooring interest rates at zero in the downward shock; the floor exists only for credit spreads, and then the risk weight in $CVR^-$ must be capped.
- Reading a zero curvature charge as no convexity risk: interior losses, cross-gamma and curve-shape gamma are not tested.
- Shifting only the curve an instrument is booked on: GIRR curvature shifts every curve of the currency together, and CSR curvature treats an issuer's bond and CDS curves as one.

## Interview questions

> [!question]- frtb-curv-definition | Write the curvature risk position and say what its sign means.
> $CVR_k^+ = -\sum_i \{ V_i(x_k^{RW^+}) - V_i(x_k) - RW_k s_{ik} \}$ and $CVR_k^- = -\sum_i \{ V_i(x_k^{RW^-}) - V_i(x_k) + RW_k s_{ik} \}$ (MAR21.5(2)).
> A positive value is a loss beyond the linear delta estimate, so short gamma; a negative value is a gain beyond it, so long gamma.
> The full revaluation loss of each shock is the linear loss plus the $CVR$ of that side.

> [!question]- frtb-curv-gamma-proxy | Derive the second-order approximation of $CVR^+$ and $CVR^-$ for a relatively shocked factor.
> $CVR^+ \approx -\frac{1}{2}\Gamma x^2 RW (RW - 0.01)$ and $CVR^- \approx -\frac{1}{2}\Gamma x^2 RW (RW + 0.01)$.
> The $RW^2$ term is the gamma P&L of the shock, and the $\mp 0.01$ term is the gamma already inside the 1% bumped delta.
> It is exact for a quadratic payoff and poor at regulatory shock sizes.

> [!question]- frtb-curv-proxy-error | How wrong is the gamma proxy for a short out-of-the-money put under a 50% equity shock?
> In the example the downward $CVR$ of a short 70 put is 1,610,462 against a proxy of 532,102, a factor of 3.027.
> The current gamma of an out-of-the-money put is small, but a 50% fall takes it deep in the money.
> The upward $CVR$ of the same put is 0.364 of its proxy, so the error runs both ways.

> [!question]- frtb-curv-psi | What does the $\psi$ function do?
> It sets the cross term to zero when both arguments are negative and leaves it otherwise (MAR21.5(3)(b), (4)(b)).
> Two long-gamma positions have a positive product, which would create capital from positions that only gain from large moves.
> With $CVR = (-100, -60)$ at a 6.25% correlation the bucket charge is 0; without $\psi$ it would be 27.386.

> [!question]- frtb-curv-negative | Does long gamma reduce curvature capital?
> Only against short gamma elsewhere, and only through the cross term scaled by the squared correlation.
> A negative $CVR$ adds nothing to the sum of squares, so alone it gives zero.
> With $CVR = (100, -60)$ at 6.25% the charge falls from 100 to 96.177; with $(20, -200)$ the argument is negative and the charge is floored at zero.

> [!question]- frtb-curv-squared-correlation | Why are curvature correlations the squares of the delta correlations?
> Curvature P&L is quadratic in the factor move, and for jointly normal factors with correlation $\rho$ the correlation of their squares is $\rho^2$.
> MAR21.100 and MAR21.101 prescribe the square, keep only the name dimension where delta has more dimensions, and apply the high and low scenarios to the squared value.
> GIRR buckets therefore aggregate at 25% and FX buckets at 36%.

> [!question]- frtb-curv-selection | How is the upward or downward scenario selected for a bucket, and is it the same in all correlation scenarios?
> $K_b = \max(K_b^+, K_b^-)$, with a tie broken towards the upward scenario if $\sum CVR^+ > \sum CVR^-$ (MAR21.5(3)(a)).
> The selection is made in each correlation scenario separately.
> With $CVR^+ = (100, -30)$ and $CVR^- = (70, 20)$ in bucket 12 the downward side is selected in the medium and high scenarios and the upward side in the low one.

> [!question]- frtb-curv-sb | What is $S_b$ in the across-bucket curvature formula?
> The sum of $CVR_k^+$ over the bucket if the upward scenario was selected, and the sum of $CVR_k^-$ otherwise (MAR21.5(4)(a)).
> It is signed, so a long-gamma bucket has a negative $S_b$ that offsets short-gamma buckets through $\gamma_{bc}$, and $\psi(S_b, S_c)$ removes the term when both are negative.
> There is no alternative specification: the formula itself is floored at zero.

> [!question]- frtb-curv-shock-sizes | What is the curvature shock for each risk class?
> FX and equity: a relative shift equal to the delta risk weight (MAR21.98).
> GIRR, CSR and commodity: a parallel shift of all tenors by the highest delta risk weight of the bucket, which is relative for commodities (MAR21.99 and its FAQ1).
> For GIRR that is the 1.7% of the 0.25-year tenor applied to every curve of the currency, or 1.2021% after the $\sqrt 2$ election for a specified currency, the engine's reading of a point the text leaves open.

> [!question]- frtb-curv-fx-scalar | Why may FX curvature be divided by 1.5, and when?
> An option on a pair without the reporting currency has two curvature factors, and each single-currency shock sees the whole gamma.
> Two equal $CVR$s aggregated at 36% give 1.6492 times one of them; dividing by 1.5 brings that to about 1.1.
> The scalar applies to such options; applying it to all FX instruments needs supervisory approval and curvature computed for all currencies including a shock of the reporting currency (MAR21.98).

> [!question]- frtb-curv-fx-example | In the EUR/JPY example, how does the curvature charge compare with the same option on EUR/USD?
> 407,375 before the scalar against 255,668, a factor of 1.593.
> After dividing the $CVR$s by 1.5 it is 271,583, a factor of 1.062.
> The USD value is homogeneous of degree one in the two USD rates, so all convexity is in the relative move.

> [!question]- frtb-curv-delta-overlap | A desk is long an unhedged at-the-money call. Is delta plus curvature capital equal to its worst loss under the shocks?
> No, it is higher.
> The delta charge is $RW \times s = 2{,}915{,}592$ and curvature is zero, but the worst revaluation loss is 1,074,370.
> The difference, 1,841,222, is the negative $CVR^-$: convexity that helps the holder and that the floor at zero discards.

> [!question]- frtb-curv-hedged-exact | For which books is the curvature charge exactly the worst revaluation loss?
> For a single delta-hedged risk factor.
> The hedge removes the linear term, so each shock loses exactly its $CVR$ and the charge is the larger of the two.
> In the example the hedged short call loses 1,841,222 on the downside, which is the charge.

> [!question]- frtb-curv-short-call-overstatement | Why does delta plus curvature overstate the worst loss of an unhedged short call?
> The worst loss is on the upside: linear loss 2,915,592 plus $CVR^+$ of 1,208,779.
> The curvature charge takes the larger $CVR^-$ of 1,841,222, which belongs to the downside where the delta effect is a gain.
> The sum, 4,756,814, exceeds the worst loss of 4,124,371 by $CVR^- - CVR^+ = 632{,}443$.

> [!question]- frtb-curv-interior-loss | Construct a position with zero delta and curvature capital and a real loss inside the shock range.
> Short butterflies struck inside the range, delta-hedged.
> In the example, short index butterflies centred 7% either side of spot have $CVR^+ = -258{,}953$ and $CVR^- = -54{,}221$, so zero capital, and a worst loss of 249,066 at -7.35%.
> Curvature revalues only at the two end points.

> [!question]- frtb-curv-cross-gamma | What does curvature miss on a spread or exchange option?
> Cross-gamma: each factor is shocked alone (MAR21.5(1)(b)).
> A short exchange option in the example is charged 5,537,083 of delta plus curvature, loses only 548,009 if both names rise 50%, and loses 8,804,503 if one rises and the other falls by 50%.
> The divergence scenario is never revalued.

> [!question]- frtb-curv-girr-negative-rates | What goes wrong in GIRR curvature when rates are low?
> The downward shock is an absolute shift with no floor (FAQ7 to MAR21.8).
> On a flat 1% curve a 1.2021% shift takes a 1.005% forward swap rate to -0.202%, where a log-normal model has no price.
> The revaluation needs a shifted log-normal or normal model.

> [!question]- frtb-curv-linear-instruments | May a bank include bonds and swaps in curvature?
> Yes, if it does so consistently through time and for every instrument in the sensitivities-based method (MAR21.2(4)).
> In the UK it needs PRA permission (Article 325e(3) of the ASA Part).
> The EBA's 2025 exercise found that on a two-swap portfolio the dispersion came from curvature reported by four banks.

> [!question]- frtb-curv-other-bucket | How is curvature aggregated in an other-sector bucket?
> $K_b = \max\left( \sum_k \max(CVR_k^+, 0), \sum_k \max(CVR_k^-, 0) \right)$ (MAR21.56, MAR21.79).
> Positive values add with no diversification and negative values are ignored, so there is no offset inside the bucket at all.

> [!question]- frtb-curv-cost | Why is curvature the expensive part of the standardised approach to compute?
> It needs two full revaluations of every instrument with optionality for every curvature risk factor it depends on.
> Adjoint differentiation gives all first-order sensitivities cheaply but does not help with a finite shock.
> The capital engine itself only needs $CVR^+$ and $CVR^-$ per instrument and factor.

## Further reading

- Basel Committee on Banking Supervision, Basel Framework, MAR21, paragraphs 21.2, 21.5, 21.8 to 21.14 and 21.96 to 21.101, [bis.org](https://www.bis.org/committees/bcbs/basel-framework/standard/mar/21/inforce/2023-01-01/published/2026-03-23).
- Prudential Regulation Authority, [Market Risk: Advanced Standardised Approach (CRR) Part](https://www.prarulebook.co.uk/pra-rules/market-risk-advanced-standardised-approach-crr/01-01-2027), Articles 325e, 325g and 325q, version effective 1 January 2027.
- European Banking Authority, [Results from the 2025 market risk benchmarking exercise, Part 2: FRTB ASA](https://eba.europa.eu/sites/default/files/2026-06/15f27c99-5c42-429b-bbac-d64cce671672/EBA%20Report%20results%20from%20the%202025%20Market%20Risk%20Benchmarking%20Exercise%20-%20ASA.pdf), EBA/REP/2026/14, June 2026.

## In this repo and The-Distinguished-Engineer

- [FRTB: Sensitivities-Based Method - Vega and Curvature](../17-Regulatory-Capital-Basel-and-FRTB/08-FRTB-Sensitivities-Based-Method-Vega-and-Curvature.md) - the overview layer.
- [Sensitivity Definitions and CRIF](04-Sensitivity-Definitions-and-CRIF.md) - the delta that curvature subtracts.
- [Vega Risk in Depth](08-Vega-Risk-in-Depth.md) and [SBM Aggregation, Correlation Scenarios and Allocation](10-SBM-Aggregation-Correlation-Scenarios-and-Allocation.md).
- [The Greeks](../05-Derivatives-and-Volatility/05-The-Greeks.md) - gamma and higher-order Greeks.
- [code/frtb_09_curvature.py](code/frtb_09_curvature.py) - every number in this note.
- [code/frtb_engine/sa/sbm.py](code/frtb_engine/sa/sbm.py) - the curvature aggregation.
