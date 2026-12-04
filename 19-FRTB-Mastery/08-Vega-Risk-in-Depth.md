---
type: concept
track: [quant-risk, quant-dev]
tier: senior
status: solid
prereqs: [frtb-sensitivities-based-method-vega-and-curvature, frtb-sensitivities-based-method-delta, sensitivity-definitions-and-crif]
est_hours: 6
sources: [Basel Framework MAR21 Standardised approach sensitivities-based method (version effective 1 January 2023 and last updated 23 March 2026 as read on bis.org on 4 December 2026), PRA Rulebook Market Risk Advanced Standardised Approach (CRR) Part version effective 1 January 2027 as read on prarulebook.co.uk on 4 December 2026, EBA Report Results from the 2025 market risk benchmarking exercise Part 2 FRTB ASA (EBA/REP/2026/14 June 2026), EBA Single Rulebook Q&A 2023_6935 (rejected question on vega correlations)]
---

# Vega Risk in Depth

## TL;DR

- The vega sensitivity is vega times implied volatility, $s_k = \frac{\partial V}{\partial \sigma} \sigma$, so the risk weight is a relative shock to volatility (MAR21.25).
- The risk weight is $\min(55\% \times \sqrt{LH/10}, 100\%)$: only the 20-day horizon of large-cap and index equities escapes the cap, at 77.78% (MAR21.92).
- Risk factors are implied volatilities on five option maturities (0.5, 1, 3, 5 and 10 years); GIRR adds five residual maturities of the underlying, so one currency has 25 vega vertices (MAR21.8 to MAR21.14).
- There is no strike dimension: every strike of one maturity nets into one risk factor, so skew and smile positions carry no vega capital of their own.
- Within a bucket the correlation is $e^{-0.01 |T_k - T_l| / \min(T_k, T_l)}$ on option maturity, times the same kernel on underlying maturity for GIRR or times the delta correlation for other classes (MAR21.93, MAR21.94).
- The kernel on the five prescribed maturities is not positive semidefinite: a vega term-structure butterfly can have an open gross position and zero vega capital in all three scenarios.

## Learning objectives

- Derive the regulatory vega sensitivity from a pricing model and state when a normal and a log-normal model give different numbers.
- Reproduce every vega risk weight from the liquidity-horizon formula and explain why the cap removes most of the differentiation.
- Map a swaption cube, a cap, an equity option book and an instrument with no implied volatility of its own to the prescribed vertices.
- Compute within-bucket and across-bucket vega capital under the three correlation scenarios by hand.
- Name what the vega charge does not see: the smile, the underlying-maturity dimension outside GIRR and vol-of-vol.

## Core concepts

### Scope: which instruments carry vega (MAR21.2)

Every instrument with optionality is subject to vega and curvature on top of delta (MAR21.2(1)).
The test is whether cash flows can be written as a linear function of the underlying notional: a coupon bond can, an option cannot (MAR21.2(3)).
An embedded prepayment option counts, and is subject to vega and curvature for GIRR and for CSR (MAR21.2(2)).
Callable bonds, options on sovereign bond futures and bond options need delta, vega and curvature in both GIRR and CSR (FAQ5 to MAR21.8).
Instruments whose value is driven purely by an exotic underlying are outside the sensitivities-based method altogether and go to the residual risk add-on (MAR21.2, MAR23.3).

### The sensitivity (MAR21.25 to MAR21.30)

$$
s_k = \text{vega} \times \text{implied volatility} = \frac{\partial V_i}{\partial \sigma_i} \, \sigma_i
$$

Vega is the change in the market value of the option for a small change in its implied volatility, and both numbers must come from the pricing models of the independent risk control unit (MAR21.25).
Multiplying by $\sigma_i$ turns an absolute sensitivity into a sensitivity to a relative move: the weighted sensitivity $RW \times s_k$ is the first-order P&L of volatility rising by $RW$ percent of itself.
For an option at 25% implied volatility and a 77.78% risk weight the implied shock is 19.45 volatility points.

Rules around the definition:

- Delta is computed with implied volatility either held constant (sticky strike) or following a sticky delta rule (MAR21.27).
- GIRR and CSR vega may use a normal or a log-normal model, and the choice may differ by currency; equity, commodity and FX vega must use a log-normal model (MAR21.28 and its FAQ1).
- A bank that measures vega differently for internal purposes may transform its numbers into the regulatory definition (MAR21.29).
- Vega ignores the impact of credit valuation adjustments (MAR21.30).

Footnote 9 to MAR21.28 says the sensitivity is the same under either distribution because vega is multiplied by its own volatility.
That is a first-order statement.
The ratio of the two sensitivities is the elasticity of normal volatility to log-normal volatility, which to leading order at the money is $1 - \sigma^2 T / 12$ and depends only weakly on strike.
For a 5-year option at 30% log-normal volatility on a 4% forward the script gets 0.96306 at the money and 0.96311 at a 6% strike against a leading-order value of 0.96250; for a 1-year option the leading order is 0.99250.
The at-the-money number has a closed form, $2 d \varphi(d) / (2 \Phi(d) - 1)$ with $d = \sigma \sqrt{T} / 2$, because the Bachelier price is linear in normal volatility.
A bank that switches a currency from log-normal to normal vega changes long-dated vega capital by a few percent without changing a single position.

### Risk factors by class (MAR21.8 to MAR21.14)

| Risk class | Vega risk factor | Dimensions | Paragraph |
| :--- | :--- | :--- | :--- |
| GIRR | Implied volatility of options on rate-sensitive underlyings per currency | Option maturity and residual maturity of the underlying at expiry: each 0.5, 1, 3, 5 and 10 years | MAR21.8(2) |
| GIRR inflation and cross-currency basis | Implied volatility per currency | Option maturity only | FAQ4 to MAR21.8 |
| CSR (all three) | Implied volatility of options on the issuer or tranche spread | Option maturity | MAR21.9 to MAR21.11 |
| Equity | Implied volatility of options on the spot price | Option maturity | MAR21.12(2) |
| Commodity | Implied volatility of options on the commodity | Option maturity; no split by underlying maturity or delivery location | MAR21.13(2) |
| FX | Implied volatility of options on a currency pair | Option maturity | MAR21.14(2) |

Details that decide the mapping:

- The option maturity maps to one or several vertices; the underlying maturity maps to two or one (MAR21.8(2)).
- A cap is a strip of caplets, each its own option: a 12-month cap starting in a year on a 3-month rate has option maturities of 12, 15, 18 and 21 months and an underlying residual maturity of 3 months (footnote 5 to MAR21.8).
- There is no vega requirement for equity repo rates (MAR21.12).
- FX vega is defined on the pair, so EUR/JPY volatility is one risk factor even though the delta and curvature of the same option split into EUR and JPY against the reporting currency.
- No distinction is made between onshore and offshore variants of a currency, or between deliverable and non-deliverable ones, for FX vega (MAR21.14(4) and its FAQ2).

There is no strike or moneyness dimension anywhere in the list.
All options of one maturity on one underlying contribute to one net number, whatever their strikes.

### Assigning a surface to the vertices

Sensitivities must sit on the prescribed vertices; capital cannot be computed on internal tenors (FAQ2 to MAR21.8).
The assignment is by linear interpolation or the method most consistent with the bank's pricing functions (footnote 3 to MAR21.8, footnote 8 to MAR21.25).

With linear interpolation a 2-year expiry splits 50/50 between the 1-year and 3-year vertices, and a 7-year underlying splits 60/40 between 5 and 10 years.
A swaption cube point is the product of the two: a 2-year into 7-year swaption with $s = 800{,}000$ becomes 240,000 at 1y x 5y, 160,000 at 1y x 10y, 240,000 at 3y x 5y and 160,000 at 3y x 10y.
The text does not say what to do with an expiry below 0.5 years or above 10 years.
Assigning it entirely to the nearest vertex is the usual convention and the one used here; it should be written into the methodology document because it is a choice.

### Risk weights and the liquidity horizon (MAR21.92)

$$
RW_k = \min\left( RW_\sigma \times \frac{\sqrt{LH_{\text{risk class}}}}{\sqrt{10}}, \; 100\% \right), \qquad RW_\sigma = 55\%
$$

| Risk class | $LH$ in days | Uncapped | Applied |
| :--- | ---: | ---: | ---: |
| GIRR | 60 | 134.72% | 100% |
| CSR non-securitisations, CTP and non-CTP | 120 | 190.53% | 100% |
| Equity, large cap and indices | 20 | 77.78% | 77.78% |
| Equity, small cap and other sector | 60 | 134.72% | 100% |
| Commodity | 120 | 190.53% | 100% |
| FX | 40 | 110.00% | 100% |

The 55% is a 10-day relative volatility shock, scaled by the square root of time to the liquidity horizon of the class.
The cap binds for any horizon above 33.06 days, because $0.55^2 \times LH / 10 = 1$ there.
The result is that five of the six rows share one weight and the liquidity horizons, which look like the heart of the calibration, differentiate only large-cap equity.
The 20-day horizon applies to buckets 1 to 8 and to the index buckets 12 and 13; the 60-day horizon to buckets 9, 10 and 11 (FAQ1 to MAR21.92).

A 100% weight on a long vega position means the capital equals the full value of $s_k$: the charge assumes implied volatility can go to zero.
On a short position it assumes volatility can double.

### Correlations (MAR21.93 to MAR21.95)

For GIRR, with $T$ the option maturity and $T^U$ the residual maturity of the underlying:

$$
\rho_{kl} = \min\left( \rho_{kl}^{(\text{option maturity})} \times \rho_{kl}^{(\text{underlying maturity})}, \, 1 \right), \qquad
\rho^{(\cdot)}_{kl} = e^{-\alpha \frac{|T_k - T_l|}{\min(T_k, T_l)}}, \quad \alpha = 1\%
$$

For every other class the second factor is replaced by the delta correlation between the underlyings (MAR21.94).
Only dimensions that exist for both delta and vega count: name for CSR non-securitisation and CTP, tranche for non-CTP, commodity for commodities; tenor and basis are ignored (FAQ1 to MAR21.94).
Across buckets, vega uses the delta $\gamma_{bc}$ of the class, for example 50% across GIRR currencies (MAR21.95).

The option-maturity matrix on the five vertices:

| | 0.5y | 1y | 3y | 5y | 10y |
| :--- | ---: | ---: | ---: | ---: | ---: |
| 0.5y | 100.00% | 99.00% | 95.12% | 91.39% | 82.70% |
| 1y | 99.00% | 100.00% | 98.02% | 96.08% | 91.39% |
| 3y | 95.12% | 98.02% | 100.00% | 99.34% | 97.69% |
| 5y | 91.39% | 96.08% | 99.34% | 100.00% | 99.00% |
| 10y | 82.70% | 91.39% | 97.69% | 99.00% | 100.00% |

Three consequences follow from the numbers.

1. Every entry is above 80%, so in the high-correlation scenario every entry becomes 100%: the vega ladder of a single name, pair or commodity nets completely, and a calendar spread in volatility costs nothing in that scenario.
2. The lowest GIRR product is $82.70\%^2 = 68.39\%$, which becomes 85.48% under high correlations; under low correlations the lowest single-name entry is 65.39% and the lowest GIRR entry 51.29%.
3. The matrix is not positive semidefinite: its smallest eigenvalue is -0.018243, and the 25 x 25 GIRR matrix has -0.087575 in the medium scenario, -0.181662 in the high one and -0.171435 in the low one.

The kernel depends on the ratio of maturities, which is what breaks validity: 0.5y and 10y are far apart in ratio terms yet each is close to the middle vertices.
A witness in small integers is a weighted vega of (-2, +1, +2, +1, -2) million on the five maturities of one FX pair.
Its quadratic form is -0.2257 in the medium scenario, 0 in the high one (the net is zero and all correlations are 100%) and -0.4514 in the low one.
The bucket capital is floored at zero as MAR21.4(4) requires, so a position with 8,000,000 of gross weighted vega has no vega capital in any scenario.
The engine tests pin this witness and the matching GIRR one.

### Indices and multi-underlying options (MAR21.38)

Index and basket options are usually priced off the implied volatility of the option itself, so no look-through is needed for vega, whatever was chosen for delta and curvature.
The vega goes to a sector bucket if more than 75% of the index by weight maps to that single bucket, and otherwise may go to an index bucket: 12 or 13 for equity, 17 or 18 for CSR.
The consequence for a dispersion book is that index vega and single-name vega sit in different buckets and offset only through $\gamma$: 45% between an equity sector bucket and an index bucket (MAR21.80).

### Instruments without an implied volatility of their own (MAR21.26, MAR21.29)

| Case | Treatment | Paragraph |
| :--- | :--- | :--- |
| Option with no maturity | Longest prescribed maturity, and the residual risk add-on | MAR21.26(1) |
| Cancellable swap viewed as a swaption | Longest prescribed option maturity, with the underlying residual maturity derived accordingly, and the residual risk add-on | FAQ1 to MAR21.26 |
| Option with no strike or barrier, or several | Mapped to the strikes and maturity used internally to price it, and the residual risk add-on | MAR21.26(2) |
| CTP tranche with no implied volatility | No vega requirement; delta and curvature still apply | MAR21.26(3) |
| Vega measured on model parameters or other internal definitions | Transform to the regulatory definition | MAR21.29 |

The last row is where the work is.
A model calibrated to market volatilities has parameters $\theta(\sigma_1, \dots, \sigma_n)$, and the regulatory vega to market quote $j$ is the chain rule $\frac{\partial V}{\partial \sigma_j} = \sum_m \frac{\partial V}{\partial \theta_m} \frac{\partial \theta_m}{\partial \sigma_j}$, then multiplied by $\sigma_j$.
In practice it is obtained either by bumping each calibration instrument and recalibrating, or by multiplying model-parameter sensitivities by the inverse Jacobian of the calibration.
The forward-start option in the worked examples is the smallest case: it has no quoted volatility, and its vega lands on two vertices with opposite signs.

### How banks implement it

The standardised approach reuses the bank's own pricing models (MAR21.17), so vega is produced by the front-office or risk pricing library and only aggregated by the capital engine.
The steps are the same everywhere because the rule dictates them: generate vega on the internal volatility grid, convert it to vega times volatility, interpolate to the regulatory vertices, net by risk factor, then weight and aggregate.
The conversion step is where definitions drift: an internal vega per volatility point must be multiplied by the volatility in points, and a vega to a normal volatility in basis points by the volatility in basis points.

UK firms see the definition written as a difference quotient.
Article 325s(1) of the PRA's Market Risk: Advanced Standardised Approach (CRR) Part sets $s_k = \frac{V_i(0.01 + vol_k, x, y) - V_i(vol_k, x, y)}{0.01} \times vol_k$, a one-point forward bump, where the Basel text says only "a small amount of change".
For the at-the-money call in example 1 the two differ by -0.0194%.
The same Part requires PRA permission to compute vega as a linear transformation of an internally used definition (Article 325t(6)), where MAR21.29 simply allows the transformation.
Each of those PRA rules carries a note that it corresponds to the CRR article of the same number as it applied before revocation, so the EU text has the same structure; the EU wording was not re-read for this note.

### What supervisors have found

The EBA's 2025 benchmarking exercise, published in June 2026, is the fourth year of data collection on the standardised approach.
It reports an average interquartile dispersion of sensitivities-based capital of 8% in 2025, against 11% in 2024, 13% in 2023 and 16% in 2022.
Vega and curvature add to dispersion in portfolios with options, but their impact is "generally smaller and relevant only in portfolios designed to test these risk types".
On the validation portfolios, which hold fixed sensitivities and should give identical capital at every bank, only 10 institutions, 25% of the sample, submitted results; the vega component showed dispersion in two GIRR portfolios, numbers 40 and 41.
A bank that cannot reproduce the validation portfolios has an aggregation error, since no pricing is involved.

A question to the EBA on which delta correlation to use when the vega and delta dimensions do not line up (Q&A 2023_6935) was rejected as insufficiently clear, so the Basel FAQ1 to MAR21.94 remains the reference reading.

## Worked examples

All positions and market data are hypothetical, and every number is produced and checked by [code/frtb_08_vega.py](code/frtb_08_vega.py).

### Example 1: from a pricing model to a weighted sensitivity

A desk is long 100,000 one-year at-the-money calls on a bucket 8 stock at 100, with 25% implied volatility, a 3% rate and a 1% dividend yield.

1. Black-Scholes vega is 3,867,600 per 1.00 of volatility, that is 38,676 per volatility point.
2. $s_k = 3{,}867{,}600 \times 0.25 = 966{,}900$.
3. The one-point bump of the PRA formula gives 966,713, which is 0.0194% lower.
4. Bucket 8 is large cap, so $RW = 55\% \times \sqrt 2 \approx 77.78\%$ and $WS_k = 752{,}072$.

The bump is checked two ways: a central difference reproduces the analytic vega, and the forward difference equals the average of the analytic vega over the bump interval.

### Example 2: a swaption and cap book

| Currency | Position | Expiry x tenor | $s$ |
| :--- | :--- | :--- | ---: |
| USD | Long payer | 1y x 10y | 2,000,000 |
| USD | Short straddle | 5y x 5y | -1,500,000 |
| USD | Long receiver | 2y x 7y | 800,000 |
| USD | Short payer | 10y x 10y | -1,000,000 |
| USD | Long caplet strip on a 3-month rate | 3y x 0.25y | 500,000 |
| EUR | Long payer | 5y x 10y | 1,200,000 |

After mapping, USD has seven vertices: 240,000 at 1x5, 2,160,000 at 1x10, 500,000 at 3x0.5, 240,000 at 3x5, 160,000 at 3x10, -1,500,000 at 5x5 and -1,000,000 at 10x10.
The caplet strip's 3-month underlying goes to the 0.5-year vertex.
The GIRR vega risk weight is 100%, so weighted and unweighted sensitivities coincide.
The net is $S_{USD} = 800{,}000$ on a gross of 5,800,000.

| Scenario | $K_{USD}$ | $K_{EUR}$ | GIRR vega |
| :--- | ---: | ---: | ---: |
| Medium | 1,079,849 | 1,200,000 | 1,888,405 |
| High | 800,000 | 1,200,000 | 1,811,077 |
| Low | 1,300,827 | 1,200,000 | 1,962,689 |

Under high correlations every pair of the seven USD vertices is at 100%, so $K_{USD}$ collapses to the net of 800,000.
The book is long short-dated and short long-dated volatility, so lower correlation means more capital and the low scenario binds.
Across the two currencies $\gamma = 50\%$: in the medium scenario $\sqrt{1{,}079{,}849^2 + 1{,}200{,}000^2 + 2 \times 0.5 \times 800{,}000 \times 1{,}200{,}000} = 1{,}888{,}405$.

### Example 3: equity vega across a large-cap and a small-cap bucket

| Bucket | Name | Maturity | $s$ | $RW$ | $WS$ |
| :--- | :--- | ---: | ---: | ---: | ---: |
| 8 | ALPHA | 1y | 1,000,000 | 77.78% | 777,817 |
| 8 | ALPHA | 3y | -600,000 | 77.78% | -466,690 |
| 8 | BETA | 1y | -500,000 | 77.78% | -388,909 |
| 9 | GAMMA | 0.5y | 400,000 | 100% | 400,000 |

Within bucket 8 the two ALPHA maturities correlate at $e^{-0.01 \times 2 / 1} = 98.02\%$.
ALPHA 3y against BETA 1y takes the delta correlation of 25% times 98.02%, which is 24.50%.
$K_8$ is 447,358 in the medium scenario, and with $\gamma = 15\%$ between buckets 8 and 9 the equity vega charge is 592,279 in the medium scenario, 564,368 in the high one and 618,933 in the low one.

### Example 4: the smile is invisible

A desk buys 100,000 one-year 110 calls at 22% volatility and sells 90,897 one-year 90 puts at 28% volatility on the same stock.
The put count is chosen so that the two regulatory sensitivities cancel: $s = +845{,}804$ and $-845{,}804$.
Both sit on the same risk factor, the 1-year implied volatility of that name, so the net is zero and the vega capital is zero.
Had the two strikes been separate risk factors the weighted gross would have been 1,315,763.

The position is a pure skew trade.
A 25% relative rise in both volatilities moves it by -1,573, as the zero net vega predicts.
A 2-point steepening of the skew, puts up and calls down, costs 137,260.
The delta and curvature charges will see the options, but nothing in the sensitivities-based method charges the skew exposure itself.

### Example 5: a forward-start option

A forward-start call on 10,000,000 of notional sets its strike at the money in one year and expires in three.
Its value depends on the forward volatility $\sigma_f = \sqrt{(\sigma_2^2 T_2 - \sigma_1^2 T_1) / (T_2 - T_1)}$, which is 26.944% with a 1-year volatility of 24% and a 3-year volatility of 26%.

1. The chain rule gives $s(1y) = -560{,}221$ and $s(3y) = +1{,}972{,}444$: the option is short 1-year and long 3-year volatility.
2. The two sum to 1,412,223, which is the forward vega times the forward volatility, because $\sigma_f$ is homogeneous of degree one in the two market volatilities.
3. With $RW = 77.78\%$ and $\rho = 98.02\%$ the vega capital is 1,110,438 in the medium scenario, 1,098,452 in the high one and 1,122,296 in the low one.
4. Placing the whole vega on one vertex gives 1,098,452, the high-scenario number, because that scenario sets the correlation to 100%.

Reporting this trade as one vega number at 3 years understates capital only slightly here, but it misstates the risk: the trade loses when the 1-year volatility rises.

## Pitfalls

- Reporting raw vega, per point or per 1.00, instead of vega times volatility: the numbers differ by a factor of the volatility level.
- Treating footnote 9 as exact and switching between normal and log-normal vega without measuring the effect on long-dated options.
- Sending an option's vega to one vertex when its expiry lies between two, or putting a cap on the cap's final maturity instead of on each caplet's expiry.
- Using the underlying swap's original tenor instead of its residual maturity at option expiry for GIRR.
- Assuming the 100% weight is conservative everywhere: it is capped, so a 120-day class gets the same weight as a 40-day one.
- Believing a zero vega charge means no volatility risk: strike-level, underlying-maturity (outside GIRR) and vol-of-vol exposures are not risk factors.
- Spelling one FX pair two ways, or treating an offshore currency code as a separate pair: both are one risk factor, and the engine in this section rejects or merges them rather than aggregate at 60%.
- Assuming the prescribed correlation matrix is valid: a zero $K_b$ on an open ladder is a property of the rule, not necessarily a bug, and should be reported.
- Forgetting the residual risk add-on for options with no maturity, no strike or several strikes, which MAR21.26 imposes on top of the vega mapping.
- Omitting vega for inflation and cross-currency basis options, which FAQ4 to MAR21.8 includes along the option-maturity dimension only; the engine in this section does not implement that case and rejects such rows explicitly.

## Interview questions

> [!question]- frtb-vega-definition | State the regulatory vega sensitivity and explain what the risk weight means for it.
> $s_k$ is vega times implied volatility (MAR21.25), so it is the P&L of a 100% relative rise in volatility to first order.
> The weighted sensitivity $RW \times s_k$ is the P&L of volatility rising by $RW$ of itself: at 25% volatility and a 77.78% weight the shock is 19.45 points.
> Both vega and the volatility must come from the pricing models used by the independent risk control unit.

> [!question]- frtb-vega-rw-formula | Derive the vega risk weights of the six rows of Table 13.
> $RW = \min(55\% \times \sqrt{LH/10}, 100\%)$ (footnote 24 to MAR21.92).
> The uncapped values are 77.78% at 20 days, 110.00% at 40 days, 134.72% at 60 days and 190.53% at 120 days.
> Only large-cap and index equities at 20 days stay below the cap; GIRR, CSR, small-cap equity, commodity and FX all get 100%.

> [!question]- frtb-vega-cap-horizon | At what liquidity horizon does the 100% cap start to bind, and what does that imply?
> At 33.06 days, where $0.55^2 \times LH / 10 = 1$.
> Every class with a 40, 60 or 120-day horizon therefore gets the same weight, so the horizons differentiate only large-cap equity.
> The cap also means a long vega position is charged its entire $s_k$, as if volatility could go to zero.

> [!question]- frtb-vega-girr-dimensions | How many GIRR vega risk factors does one currency have, and how is a 2y into 7y swaption mapped?
> 25: five option maturities times five residual maturities of the underlying, each on 0.5, 1, 3, 5 and 10 years (MAR21.8(2)).
> With linear interpolation the expiry splits 50/50 between 1y and 3y and the tenor 60/40 between 5y and 10y.
> A sensitivity of 800,000 becomes 240,000, 160,000, 240,000 and 160,000 at 1x5, 1x10, 3x5 and 3x10.

> [!question]- frtb-vega-cap-mapping | How is a cap's vega assigned to the GIRR vertices?
> Caplet by caplet: each caplet is an option with its own expiry, and the underlying is the forward rate with its own residual maturity.
> A 12-month cap starting in one year on a 3-month rate has option maturities of 12, 15, 18 and 21 months and an underlying maturity of 3 months (footnote 5 to MAR21.8).
> The 3-month underlying goes to the 0.5-year vertex.

> [!question]- frtb-vega-correlation-kernel | Compute the vega correlation between a 1-year and a 3-year option on the same equity, and between a 3-year option on one name and a 1-year option on another name in bucket 8.
> Same name: $e^{-0.01 \times |1 - 3| / 1} = 98.02\%$.
> Different names: the delta correlation of 25% times 98.02%, which is 24.50% (MAR21.94).
> The product is capped at 1.

> [!question]- frtb-vega-high-scenario-ladder | What happens to a single name's vega term structure in the high-correlation scenario?
> It nets completely.
> The lowest option-maturity correlation on the five vertices is 82.70%, between 0.5 and 10 years, and 1.25 times anything above 80% is capped at 100%.
> A calendar spread in one name's volatility therefore has zero vega capital in that scenario, and its capital comes from the medium or low scenario.

> [!question]- frtb-vega-not-psd | Is the prescribed vega correlation matrix positive semidefinite?
> No.
> On the five option maturities its smallest eigenvalue is -0.018243, and the 25 x 25 GIRR matrix has -0.087575.
> A weighted vega of (-2, +1, +2, +1, -2) on the five maturities has a quadratic form of -0.2257, so $K_b$ is floored at zero and the position carries no vega capital in any scenario.

> [!question]- frtb-vega-smile | A desk holds a risk reversal sized to zero net vega times volatility. What is its vega capital, and what risk is missed?
> Zero: both strikes map to the same risk factor, the implied volatility of that maturity, and net.
> In the example the weighted gross would have been 1,315,763.
> A 2-point steepening of the skew costs 137,260 while a 25% relative parallel move costs 1,573, so the position is a skew trade that the vega charge cannot see.

> [!question]- frtb-vega-normal-lognormal | Footnote 9 says vega times volatility is the same under normal and log-normal models. Is it?
> Only to first order.
> The ratio of the log-normal to the normal sensitivity is the elasticity of normal to log-normal volatility, about $1 - \sigma^2 T / 12$.
> For a 5-year option at 30% it is 0.96306 at the money, so the choice of model moves long-dated GIRR vega by almost 4%.

> [!question]- frtb-vega-which-models | Which distribution assumptions are allowed for vega in each risk class?
> GIRR and CSR may use either a normal or a log-normal model, and the choice may differ by currency (MAR21.28 and its FAQ1).
> Equity, commodity and FX must use a log-normal model.
> Sensitivities must exclude the effect of CVA (MAR21.30).

> [!question]- frtb-vega-no-maturity | How is a cancellable swap treated for vega?
> An option with no specified maturity goes to the longest prescribed maturity, 10 years, and is also assigned to the residual risk add-on (MAR21.26(1)).
> If the bank views the cancellation right as a swaption it uses the longest option maturity and derives the underlying's residual maturity accordingly (FAQ1 to MAR21.26).

> [!question]- frtb-vega-forward-start | A forward-start option has no quoted implied volatility. How do you produce its regulatory vega?
> By the chain rule through whatever market volatilities determine its price (MAR21.29).
> With a forward volatility built from the 1-year and 3-year volatilities, the example gives $s(1y) = -560{,}221$ and $s(3y) = +1{,}972{,}444$.
> They sum to forward vega times forward volatility, 1,412,223, because the forward volatility is homogeneous of degree one in the two inputs.

> [!question]- frtb-vega-index-bucket | Where does the vega of an equity index option go?
> No look-through is required for vega (MAR21.38).
> If more than 75% of the index by weight maps to one sector bucket it goes there; otherwise it may go to index bucket 12 or 13.
> Index vega then offsets single-name vega only through the 45% $\gamma$ between a sector bucket and an index bucket.

> [!question]- frtb-vega-fx-pair | A USD-reporting bank holds a EUR/JPY option. What are its FX vega and FX delta risk factors?
> Vega: one factor, the implied volatility of the EUR/JPY pair at the option's maturity (MAR21.14(2)).
> Delta and curvature: two factors, EUR and JPY each against USD.
> Onshore, offshore and non-deliverable variants of a currency are the same factor (MAR21.14(4) and its FAQ2).

> [!question]- frtb-vega-across-buckets | Which correlation aggregates vega across buckets?
> The delta $\gamma_{bc}$ of the risk class (MAR21.95): 50% across GIRR currencies, 60% across FX buckets, 15% between two of equity buckets 1 to 10.
> In the swaption example $\sqrt{1{,}079{,}849^2 + 1{,}200{,}000^2 + 2 \times 0.5 \times 800{,}000 \times 1{,}200{,}000} = 1{,}888{,}405$.

> [!question]- frtb-vega-uk-bump | How does the UK rule define the vega sensitivity, and how far is it from the analytic number?
> As a one-point forward difference times the volatility: $\frac{V(0.01 + vol) - V(vol)}{0.01} \times vol$ (PRA Market Risk: Advanced Standardised Approach (CRR) Part, Article 325s(1)).
> For the at-the-money call of the example it gives 966,713 against 966,900 analytically, a gap of 0.0194%.
> Using a transformation of an internal vega definition needs PRA permission (Article 325t(6)).

> [!question]- frtb-vega-supervisory-findings | What has EU benchmarking shown about vega in the standardised approach?
> Dispersion of sensitivities-based capital across banks averaged 8% in the 2025 exercise, down from 16% in 2022.
> Vega and curvature matter for dispersion only in portfolios built to test them.
> On the fixed-sensitivity validation portfolios only 10 institutions submitted, and vega showed dispersion in two GIRR portfolios, which can only come from aggregation differences.

## Further reading

- Basel Committee on Banking Supervision, Basel Framework, MAR21, paragraphs 21.2, 21.8 to 21.14, 21.25 to 21.30, 21.38 and 21.90 to 21.95, [bis.org](https://www.bis.org/committees/bcbs/basel-framework/standard/mar/21/inforce/2023-01-01/published/2026-03-23).
- Prudential Regulation Authority, [Market Risk: Advanced Standardised Approach (CRR) Part](https://www.prarulebook.co.uk/pra-rules/market-risk-advanced-standardised-approach-crr/01-01-2027), Articles 325s and 325t, version effective 1 January 2027.
- European Banking Authority, [Results from the 2025 market risk benchmarking exercise, Part 2: FRTB ASA](https://eba.europa.eu/sites/default/files/2026-06/15f27c99-5c42-429b-bbac-d64cce671672/EBA%20Report%20results%20from%20the%202025%20Market%20Risk%20Benchmarking%20Exercise%20-%20ASA.pdf), EBA/REP/2026/14, June 2026.
- European Banking Authority, [Single Rulebook Q&A 2023_6935](https://www.eba.europa.eu/single-rule-book-qa/qna/view/publicId/2023_6935), rejected.

## In this repo and The-Distinguished-Engineer

- [FRTB: Sensitivities-Based Method - Vega and Curvature](../17-Regulatory-Capital-Basel-and-FRTB/08-FRTB-Sensitivities-Based-Method-Vega-and-Curvature.md) - the overview layer.
- [Sensitivity Definitions and CRIF](04-Sensitivity-Definitions-and-CRIF.md) - how the sensitivities are produced and exchanged.
- [Curvature Risk in Depth](09-Curvature-Risk-in-Depth.md) and [SBM Aggregation, Correlation Scenarios and Allocation](10-SBM-Aggregation-Correlation-Scenarios-and-Allocation.md) - the other two legs.
- [The Greeks](../05-Derivatives-and-Volatility/05-The-Greeks.md) - vega and its relatives.
- [code/frtb_08_vega.py](code/frtb_08_vega.py) - every number in this note.
- [code/frtb_engine/sa/sbm.py](code/frtb_engine/sa/sbm.py) and [code/frtb_engine/tests/test_sa_aggregation.py](code/frtb_engine/tests/test_sa_aggregation.py) - the aggregation and the matrix witnesses.
