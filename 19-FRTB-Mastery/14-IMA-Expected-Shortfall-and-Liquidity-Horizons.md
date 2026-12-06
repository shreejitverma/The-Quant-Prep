---
type: concept
track: [quant-risk, quant-dev]
tier: senior
status: solid
prereqs: [frtb-internal-model-approach-es, frtb-backtesting-and-pla-testing, var-and-expected-shortfall]
est_hours: 7
sources: [Basel Framework MAR33 Internal models approach capital requirements calculation (version effective 1 January 2023 last updated 5 June 2020) https://www.bis.org/committees/bcbs/basel-framework/standard/mar/33/inforce/2023-01-01/published/2020-06-05, Basel Framework MAR32 Internal models approach backtesting and P&L attribution test requirements (version effective 1 January 2023) https://www.bis.org/committees/bcbs/basel-framework/standard/mar/32/inforce/2023-01-01/published/2020-03-27, Basel Framework MAR31 Internal models approach model requirements (version effective 1 January 2023) https://www.bis.org/committees/bcbs/basel-framework/standard/mar/31/inforce/2023-01-01/published/2020-06-05, BCBS d352 Minimum capital requirements for market risk (January 2016), BCBS d457 Minimum capital requirements for market risk (January 2019), EBA Report Results from the 2025 Market Risk Benchmarking Exercise Part 1 IMA EBA/REP/2026/11 (June 2026), Hull and White (1998) Incorporating volatility updating into the historical simulation method for value-at-risk. Journal of Risk 1(1), Barone-Adesi Giannopoulos and Vosper (1999) VaR without correlations for portfolios of derivative securities. Journal of Futures Markets 19(5) 583-602, Acerbi and Tasche (2002) Expected Shortfall a natural coherent alternative to Value at Risk. Economic Notes 31(2) 379-388, McNeil Frey and Embrechts (2015) Quantitative Risk Management revised edition Princeton University Press]
---

# IMA: Expected Shortfall and Liquidity Horizons

This note takes the expected shortfall of the internal models approach apart at the level a methodology, validation or risk-technology team works at.
The overview is [FRTB: Internal Model Approach - Expected Shortfall](../17-Regulatory-Capital-Basel-and-FRTB/10-FRTB-Internal-Model-Approach-ES.md); read it first.
Every number below is printed and asserted by [frtb_14_es_liquidity_horizons.py](code/frtb_14_es_liquidity_horizons.py), which runs on the `frtb_engine.ima.es` module.
The desk, its positions and its P&L history are hypothetical.

## TL;DR

- Capital is a 97.5% one-tailed expected shortfall (MAR33.3); for a normal P&L it is $2.3378\sigma$ against $2.3263\sigma$ for the 99% VaR it replaced, a difference of 0.49%, the difference depends on the loss distribution.
- The base horizon is 10 days, computed from 10-day moves "without scaling from a shorter horizon" (MAR33.4), usually on overlapping windows; 250 overlapping windows carry the information of about 37 independent ones, not 250.
- Each risk factor category has a liquidity horizon of 10, 20, 40, 60 or 120 days (MAR33.12 Table 2), a floor that a desk may raise and that is capped at the instrument's maturity.
- The cascade $ES = \sqrt{\sum_j \left(ES_T(P,j)\sqrt{(LH_j - LH_{j-1})/T}\right)^2}$ needs five nested partial ES runs, with multipliers 1, 1, 2, 2 and 6 on the squared levels.
- On the hypothetical desk the 10-day ES of 4,985.0 becomes a liquidity-adjusted ES of 11,682.4, a factor of 2.344, equivalent to holding the whole book for 54.9 days.
- No model type is prescribed (MAR33.9); in the EBA's 2025 benchmarking of 43 EU banks, historical simulation was the most common approach at 67%.

## Learning objectives

- Compute the normal and Student-t relation between 97.5% ES and 99% VaR and say what it implies for capital.
- Build 10-day overlapping scenario P&L and quantify the loss of effective sample size it brings.
- Assign liquidity horizons from MAR33.12 Table 2, including the desk floor, the maturity cap and the index rule.
- Derive the cascade formula, state the assumptions that make it exact, and compute it from factor-level P&L vectors.
- Compare historical, filtered historical and Monte Carlo implementations and name the supervisory limits on each.
- Recognise the implementation errors that change the number: wrong nesting, square-root-of-time scaling, tail estimator choice, horizon misassignment.

## Core concepts

### What changed from the 10-day VaR, in the Committee's words

The January 2016 standard (BCBS d352) lists among its key features "a shift from Value-at-Risk (VaR) to an Expected Shortfall (ES) measure of risk under stress", because ES "will help to ensure a more prudent capture of 'tail risk' and capital adequacy during periods of significant financial market stress".
It also lists the "incorporation of the risk of market illiquidity": varying liquidity horizons "replace the static 10-day horizon assumed for all traded instruments under VaR in the current framework".
So the IMA risk measure changed in three ways at once: the statistic (a tail average instead of a quantile), the horizon (five horizons by risk factor instead of one), and the calibration (always to a stress period, covered in the stress-calibration note of this section).
This note covers the first two.

### The level: 97.5% ES against 99% VaR

MAR33.3 fixes "a 97.5th percentile, one-tailed confidence level".
For a zero-mean normal P&L with volatility $\sigma$ and loss $L$:

$$\text{VaR}_{\alpha} = \sigma z_{\alpha}, \qquad ES_{\alpha} = E[L \mid L > \text{VaR}_{\alpha}] = \sigma\,\frac{\varphi(z_{\alpha})}{1-\alpha}.$$

The second formula follows from $\int_{z}^{\infty} x\varphi(x)\,dx = \varphi(z)$.
The script evaluates both and checks the ES against the average of the quantile function above 97.5%.

| Distribution | VaR 99% | ES 97.5% | ES / VaR |
| :--- | ---: | ---: | ---: |
| Normal | 2.3263 | 2.3378 | 1.0049 |
| Student-t, 5 degrees of freedom | 3.3649 | 3.5216 | 1.0466 |
| Student-t, 3 degrees of freedom | 4.5407 | 5.0396 | 1.1099 |

The Student-t rows use $ES_{\alpha} = \frac{f_{\nu}(q)}{1-\alpha}\cdot\frac{\nu + q^2}{\nu - 1}$ with $q$ the $\alpha$-quantile, checked against tail quadrature.
The values are in units of the distribution's scale parameter; the ratio does not depend on the scale.

Read the table as a statement about calibration.
The 97.5% level was chosen so that a normal book is indifferent: the normal ES equals the 99% VaR exactly at a confidence level of 97.42%, and at 97.5% it is 0.49% higher.
The capital effect of the new statistic therefore comes only from the shape of the tail: 4.7% more for a t(5) book and 11.0% more for a t(3) book.
The larger capital effects of FRTB come from the liquidity horizons and the stress calibration, not from swapping VaR for ES.

Two further consequences matter in practice.
First, ES is subadditive and VaR is not, so desk-level ES numbers can be compared with the bank-wide number without the anomaly of a merged book showing more risk than its parts.
Second, a 250-scenario historical simulation has $250 \times 2.5\% = 6.25$ scenarios in the ES tail, while the 99% VaR is the third worst scenario ($250 \times 1\% = 2.5$).
The ES uses more observations than the VaR did, but it is still an average of about six numbers.
Desk-level regulatory backtesting uses one-day VaR at 97.5% and 99% (MAR32.18), which is why every IMA engine still produces VaR; see [Backtesting and PLA](../17-Regulatory-Capital-Basel-and-FRTB/12-FRTB-Backtesting-and-PLA-Testing.md).

### The 10-day base horizon and overlapping windows

MAR33.4 defines the base horizon $T$ as 10 days and requires that the base-horizon ES "must be calculated for changes in the risk factors ... over the time interval T without scaling from a shorter horizon".
It also allows that "the time series of changes in risk factors over the base time interval T may be determined by overlapping observations".

A one-year window of daily data holds only 25 disjoint 10-day periods, which cannot support a 97.5% tail estimate.
Overlapping windows are the standard answer: day $t$'s scenario is the move from $t$ to $t+10$.
250 such windows need 259 daily observations, and 250 daily observations give only 241 windows.

Overlapping buys less than it appears to.
Two windows that start $k$ days apart share $10-k$ days, so for independent daily moves their correlation is $(10-k)/10$: 0.9 at lag 1, 0.5 at lag 5, 0.1 at lag 9.
For Gaussian data the variance of a variance estimate from $n$ correlated observations is inflated by $1 + 2\sum_k \rho_k^2$, which here is

$$1 + 2\sum_{k=1}^{9}\left(\frac{10-k}{10}\right)^2 = \frac{2h^2+1}{3h}\bigg|_{h=10} = 6.7.$$

So 250 overlapping windows carry the information of $250 / 6.7 = 37.3$ independent ones.
That is 1.49 times the 25 disjoint windows, not 10 times.

The script measures the effect on the ES estimate itself with a seeded experiment: 4,000 one-year histories of independent unit-volatility normal days, for which the true 10-day ES is $\sqrt{10}\times 2.3378 = 7.393$.

| Estimator on one year of data | Mean | Standard deviation |
| :--- | ---: | ---: |
| 250 overlapping windows | about 6.87 | about 1.31 |
| 25 non-overlapping windows | about 6.23 | about 1.61 |

The overlapping estimate is biased low by about 7% and has a standard error of about 18% of the true value.
The 25-window estimate is simply the worst window (its tail mass is $25 \times 2.5\% = 0.625$ of one observation), whose exact expectation is 6.21.
A one-year 10-day ES is a noisy number even when the model is exactly right, and the noise is not reduced by the liquidity-horizon scaling that follows.

Overlap also clusters the tail.
One bad day sits in ten consecutive windows, so the worst scenarios are often the same event seen ten times.
On the hypothetical desk the seven worst windows start on days 12, 40, 41, 42, 81, 82 and 225: four separate episodes, not seven.

The ban on scaling from one day matters whenever daily moves are autocorrelated.
If daily moves follow an AR(1) process with coefficient 0.3, the variance of a 10-day sum is 1.735 times ten daily variances, so $\sqrt{10}$ times a one-day ES understates the true 10-day ES by 24.1%.
With negative autocorrelation the shortcut overstates instead.

### Liquidity horizons by risk factor category (MAR33.12)

The bank maps every risk factor to one category of MAR33.12 Table 2; the mapping must be set out in writing, validated by risk management, made available to supervisors and subject to internal audit.
The table has 26 categories: 3 at 10 days, 7 at 20, 4 at 40, 8 at 60 and 4 at 120.

| Horizon | Categories (MAR33.12 Table 2) |
| ---: | :--- |
| 10 | Interest rate: specified currencies (EUR, USD, GBP, AUD, JPY, SEK, CAD and the bank's domestic currency); Equity price (large cap); FX rate: specified currency pairs. |
| 20 | Interest rate: unspecified currencies; Credit spread: sovereign (IG); Equity price (small cap); Equity price (large cap): volatility; FX rate: currency pairs; Energy and carbon emissions trading price; Precious metals and non-ferrous metals price. |
| 40 | Credit spread: sovereign (HY); Credit spread: corporate (IG); FX: volatility; FX: other types. |
| 60 | Interest rate: volatility; Interest rate: other types; Credit spread: corporate (HY); Equity price (small cap): volatility; Equity: other types; Other commodities price; Energy and carbon emissions trading price: volatility; Precious metals and non-ferrous metals price: volatility. |
| 120 | Credit spread: volatility; Credit spread: other types; Other commodities price: volatility; Commodity: other types. |

The specified FX pairs are the 23 listed in the footnote to the table (19 against USD, plus EUR/JPY, EUR/GBP, EUR/CHF and JPY/AUD), and first-order crosses of them get the same 10 days.

The rules around the table decide many borderline cases.

- The table is a floor: "on a desk-by-desk basis, n can be increased", but only to 20, 40, 60 or 120 days, with a documented rationale and supervisory approval (MAR33.12).
- Horizons are "capped at the maturity of the related instrument"; FAQ4 makes the cap precise: use the next longer regulatory length compared with the maturity when that maturity is below the assigned horizon, so interest rate volatility (60 days) on an instrument maturing in 30 days gets 40 days.
  The engine reads this as the shortest regulatory length at or above the maturity: a 40-day instrument gets 40 days, since the cap is the maturity itself and the rounding only applies between lengths, as FAQ5 rounds an index average up to a length equal to or longer than it.
- Equity repo and dividend factors: 20 days for large cap, 60 days for all others (FAQ1).
- Mono-currency and cross-currency basis: 10 days for specified currencies and 20 for unspecified, as for the rates themselves (FAQ2).
- Inflation: consistent with the interest rate horizon of the currency (FAQ3).
- Multi-sector credit and equity indices: the weighted average of the constituents' horizons, rounded up to the shortest regulatory length at least as long as the average (FAQ5); an index that is 80% large cap and 20% small cap averages 12 days and gets 20.

Because the horizons differ by category inside a risk class, a single desk usually spans several of them.
Counting the distinct horizons per class in the table gives 3 for interest rate, 4 for credit spread, 3 for equity, 3 for FX and 3 for commodity, 16 in total.
With 5 for the whole portfolio and three scenario sets (full current, reduced current, reduced stressed), that is $3 \times (5 + 16) = 63$ ES runs a day, the "up to 63 daily ES calculations" of MAR33.15 FAQ1.

### The cascade (MAR33.4)

MAR33.4 does not ask for an ES at each factor's own horizon.
It asks for five 10-day ES numbers on nested subsets of the risk factors and combines them:

$$ES = \sqrt{\left(ES_T(P)\right)^2 + \sum_{j\ge 2}\left(ES_T(P,j)\sqrt{\frac{LH_j - LH_{j-1}}{T}}\right)^2}$$

- $T = 10$ days, and $LH_j$ runs over 10, 20, 40, 60, 120 for $j = 1,\dots,5$ (MAR33.4 Table 1).
- $ES_T(P)$ is the 10-day ES with every risk factor shocked.
- $ES_T(P,j)$ is the 10-day ES with only the subset $Q(p_i, j)$ shocked, "with all other risk factors held constant".
- $Q(p_i, j)$ is the set of risk factors whose horizon is at least $LH_j$, so $Q(j) \subset Q(j-1)$: level 4 shocks the 60-day and 120-day factors, level 5 only the 120-day ones.

The multipliers on the squared levels are $(LH_j - LH_{j-1})/T$ = 1, 1, 2, 2, 6, which sum to 12, the longest horizon over the base horizon.

**Where the formula comes from.**
Suppose the bank can hedge or close a risk factor only at its liquidity horizon.
Cut the 120 days into twelve 10-day blocks.
In block $b$ the book is still exposed to exactly the factors with $LH_i \ge 10b$: all of them in block 1, those of 20 days or more in block 2, those of 40 days or more in blocks 3 and 4, those of 60 days or more in blocks 5 and 6, and the 120-day factors in blocks 7 to 12.
The number of blocks with the level-$j$ exposure is $(LH_j - LH_{j-1})/T$.
If the blocks are independent, the variances add:

$$\text{Var}(\text{total}) = \sum_{j=1}^{5}\frac{LH_j - LH_{j-1}}{T}\,\text{Var}_T(P,j).$$

If the P&L is jointly Gaussian, ES is a fixed multiple of the standard deviation, and multiplying through gives exactly the MAR33.4 formula.
The script verifies the identity on the desk's own sample covariance: the Gaussian cascade equals the ES of the twelve-block construction.

Three assumptions are therefore built into the regulatory formula:

1. independent increments across 10-day blocks, so no trending or mean reversion beyond 10 days;
2. square-root-of-time scaling from 10 days to each interval, which the standard forbids below 10 days but imposes above;
3. root-sum-of-squares aggregation across blocks, exact for Gaussian P&L and a convention otherwise.

Two special cases are worth knowing.
A book with one horizon $LH$ has equal levels up to that horizon and zeros beyond, so the cascade gives $ES_T \sqrt{LH/10}$.
A book of uncorrelated factors has $\text{Var}_T(P,j) = \sum_{LH_i \ge LH_j}\sigma_i^2$, and the cascade scales each factor's variance by its own $LH_i/10$.
With correlation neither shortcut holds, which is why the nested runs are needed.

The levels are not monotone.
A subset can have a larger ES than the full book when the short-horizon factors hedge the long-horizon ones, because the cascade assumes the hedge is unwound at day 10 while the hedged position stays.
The hypothetical desk shows this.

### Historical, filtered historical and Monte Carlo

MAR33.9: "No particular type of ES model is prescribed", and supervisors "may permit banks to use models based on either historical simulation, Monte Carlo simulation, or other appropriate analytical methods", provided the model captures all material risks as confirmed by the PLA test and backtesting.
MAR33.1 FAQ1 adds that full revaluation is not required: sensitivities-based valuation may be used where the supervisor agrees it is adequate for the instruments covered.

| Approach | How scenarios are built | Strengths | Weaknesses under FRTB |
| :--- | :--- | :--- | :--- |
| Historical simulation | Apply each historical 10-day move of the calibration year to today's risk factors | No distributional assumption; joint moves preserved; the same machinery replays the stress period; P&L vectors are additive across desks | Six tail scenarios; slow to react to volatility changes; ghost effects when a large move leaves the window |
| Filtered historical simulation | Rescale each historical move by current volatility over volatility at the time, then proceed as above | Reacts to the current volatility regime; keeps empirical shapes and co-movement | Needs supervisory dialogue; the filter is a model with its own parameters; sits awkwardly with a stress-period calibration |
| Monte Carlo | Simulate from a fitted joint distribution (Gaussian, t, or with stochastic volatility) | Any number of scenarios, so little tail sampling noise; smooth sensitivities | Model risk in the distribution and correlations; calibrating thousands of factors over a stress year; costlier to explain in PLA |

What banks do, from a dated source.
The EBA's report on its 2025 market risk benchmarking exercise (EBA/REP/2026/11, June 2026) covers 43 banks from 13 EU countries with approved internal models and states that "the most common methodological approach used by banks to model MR is HS (67%)".
Its VaR dispersion analysis compares 29 historical simulation banks with 9 Monte Carlo banks and counts only two parametric ones.
That exercise still collects Basel 2.5 VaR and stressed VaR, because the EU had not yet applied the FRTB internal model for own funds requirements; the report also says most banks then under the internal models approach were expected to move their own funds calculation to the standardised approach.
So the installed base that FRTB ES engines grow out of is predominantly historical simulation, and the number of banks running the new internal model is expected to be smaller than under Basel 2.5.

Two supervisory limits shape the choice.
Volatility scaling "that results in a shorter observation period being used is not allowed", and a bank may scale up the volatility of all observations of a risk factor to reflect a recent stress period "only after ex ante notification of such a scaling to the supervisor" (MAR32.18 FAQ1).
And the ES must be calibrated to a 12-month stress period through the reduced-set ratio (MAR33.5 to MAR33.7), whatever the model type, so the engine has to produce three scenario sets, not one.

### How it is implemented

The `frtb_engine.ima` package follows the structure most production engines use: revalue once, store P&L vectors by risk factor group, and re-aggregate.

- `types.FactorPnL` holds a scenario-by-factor P&L matrix and its `RiskFactor` records; `RiskFactor.liquidity_horizon` is the horizon after the floor, the desk choice and the maturity cap.
- `es.make_risk_factor`, `es.liquidity_horizon` and `es.index_liquidity_horizon` encode MAR33.12 Table 2 and its FAQs.
- `es.overlapping_sums` builds 10-day windows from daily data, and `es.expected_shortfall` is the tail-weighted estimator: the six worst scenarios plus a quarter of the seventh, over 6.25.
- `es.partial_es_levels` sums the factor columns of each nested subset and takes the tail average; `es.cascade` applies MAR33.4; `es.liquidity_adjusted_es` does both and keeps the drill-down.
- `es.cascade_from_level_pnl` takes five full-revaluation vectors instead, for non-linear books where factor P&L is not additive.
- `es.filtered_historical_returns` is the Hull and White volatility-updating filter.

The additive design is exact for sensitivity-based P&L.
For full revaluation the subset P&L must come from repricing with the other factors held constant, which multiplies the pricing cost by the number of distinct levels unless cross-effects are shown to be immaterial.

## Worked examples

### Example 1: mapping a desk to liquidity horizons

A hypothetical macro and credit desk has six risk factor groups.

| Risk factor group | MAR33.12 category | Horizon (days) |
| :--- | :--- | ---: |
| USD swap curve | Interest rate: specified currencies | 10 |
| EUR/USD spot | FX rate: specified currency pairs | 10 |
| US small-cap equity | Equity price (small cap) | 20 |
| IG corporate spreads | Credit spread: corporate (IG) | 40 |
| HY corporate spreads | Credit spread: corporate (HY) | 60 |
| Structured credit basis | Credit spread: other types | 120 |

The rates position is a hedge: its P&L loads negatively on the common market factor that drives the equity and credit positions.
The script generates 259 days of hypothetical daily P&L per group (in USD thousand) with an occasional high-volatility day, and sums them into 250 overlapping 10-day windows.

### Example 2: the cascade, level by level

| $j$ | Subset shocked | Factors | $ES_T(P,j)$ | Multiplier | Scaled |
| ---: | :--- | ---: | ---: | ---: | ---: |
| 1 | $LH \ge 10$ | 6 | 4,985.0 | $\sqrt{1}$ | 4,985.0 |
| 2 | $LH \ge 20$ | 4 | 5,873.1 | $\sqrt{1}$ | 5,873.1 |
| 3 | $LH \ge 40$ | 3 | 4,752.3 | $\sqrt{2}$ | 6,720.8 |
| 4 | $LH \ge 60$ | 2 | 3,545.7 | $\sqrt{2}$ | 5,014.4 |
| 5 | $LH \ge 120$ | 1 | 1,066.2 | $\sqrt{6}$ | 2,611.8 |

$$ES = \sqrt{4{,}985.0^2 + 5{,}873.1^2 + 6{,}720.8^2 + 5{,}014.4^2 + 2{,}611.8^2} = 11{,}682.4.$$

The liquidity-adjusted ES is 2.344 times the 10-day ES of 4,985.0.
An effective horizon follows from $10 \times 2.344^2 = 54.9$ days: the cascade charges this desk as if the whole book were held for about 55 days.

Level 2 exceeds level 1 by 17.8%.
Removing the rates and FX groups removes the hedge, and the formula counts the unhedged remainder for days 10 to 20.
A desk that hedges 60-day credit risk with 10-day rates or equity index positions is treated as losing the hedge after 10 days.

By share of the squared total, level 3 contributes most (33.1%), then level 2 (25.3%), level 4 (18.4%), level 1 (18.2%) and level 5 (5.0%).
The 40-day and longer credit positions drive the number, not the 120-day basis.

### Example 3: two shortcuts that give the wrong answer

Shortcut A scales the whole desk to the longest horizon: $4{,}985.0 \times \sqrt{12} = 17{,}268.6$, which is 1.48 times the cascade.
It is the right answer only for a book made entirely of 120-day factors.

Shortcut B scales each group's standalone 10-day ES by $\sqrt{LH_i/10}$ and adds them in quadrature: 9,752.4, which is 0.83 times the cascade.
It assumes zero correlation between groups and so misses the positive co-movement of the credit and equity positions.

A third check uses the desk's sample covariance and a Gaussian assumption.
The Gaussian cascade is 12,469.3, and it equals the ES of the twelve-block construction to rounding, which confirms the derivation.
The historical cascade is 0.937 times the Gaussian one on this sample.

### Example 4: historical, Gaussian and filtered on the same desk

For the 10-day ES of the whole desk:

| Model | 10-day ES |
| :--- | ---: |
| Historical simulation, 250 overlapping windows | 4,985.0 |
| Gaussian fitted to the same 10-day history (closed form; a seeded simulation agrees) | 6,301.8 |

The historical number is 0.791 times the Gaussian one, although the daily data is fat-tailed by construction.
Two effects explain it.
The generator's daily excess kurtosis is 5.25, but a sum of ten independent days has one tenth of it, 0.53, so the 10-day distribution is close to normal.
And a one-year overlapping ES has a standard error of about 18% of its level (Example 5), so a gap of this size between two estimators is within sampling noise.
The lesson for model validation: a difference between historical and parametric ES on one year of data is weak evidence about the tail.

Now double the volatility of the last 60 days, a regime change that most of the one-year window has not seen.

| Model | 10-day ES |
| :--- | ---: |
| Historical simulation | 6,113.5 |
| Filtered historical simulation, decay 0.94 | 9,540.0 |
| Historical simulation if the whole year were at the new volatility | 9,970.0 |

The filtered number is 1.56 times the unfiltered one and close to the full-regime value, because every historical move is rescaled to the current volatility.
The unfiltered number moves slowly because only the windows that touch the last 60 days have changed.
This responsiveness is the case for filtering, and the reason supervisors want to be told before a bank relies on it.

### Example 5: how noisy a one-year 10-day ES is

For independent unit-volatility normal days the true 10-day ES is 7.393.
Across 4,000 seeded one-year histories the overlapping estimator averages about 6.87 with a standard deviation of about 1.31, and the non-overlapping one averages about 6.23 with a standard deviation of about 1.61.
So the estimate a bank reports on a given day can sit 18% away from the truth through sampling error alone, before any model error.
This is one reason the capital formula averages over 60 days and applies a multiplier of at least 1.5 (MAR33.41, MAR33.42).

## Pitfalls

- Scaling a one-day ES by $\sqrt{10}$: MAR33.4 requires the 10-day ES to come from 10-day moves; with daily autocorrelation of 0.3 the shortcut understates by 24.1%.
- Treating the levels as disjoint buckets: $Q(j)$ is nested, so a 120-day factor appears in all five partial ES runs, and a 60-day factor in the first four.
- Scaling each factor by its own $\sqrt{LH/10}$ and adding: that is the cascade only for uncorrelated factors.
- Splitting a factor from its basis or hedge across levels by accident: a curve and the spread quoted over it must be mapped consistently, or the partial ES holds one constant while moving the other.
- Assuming hedges survive: a 10-day hedge of a 60-day exposure is recognised for the first block only, so the partial ES can exceed the full ES.
- Forgetting the maturity cap and the desk floor: the horizon in the engine is not always the table value, and the cap uses the next longer regulatory length compared with the maturity, not the maturity itself.
- Reading 250 overlapping windows as 250 observations: the information content is about 37 independent windows, and the worst scenarios are usually one event repeated.
- Leaving the tail estimator unspecified: with 250 scenarios the tail is 6.25 observations, and averaging the worst 6 or the worst 7 instead of the weighted 6.25 changes the number.
- Summing factor P&L columns for a non-linear book: additivity holds for sensitivity-based P&L only; options need subset repricing or a justified approximation.
- Applying volatility filtering silently: MAR32.18 FAQ1 requires ex ante notification and forbids scaling that shortens the effective observation period.
- Believing ES replaced VaR everywhere: backtesting, and so the multiplier, still run on one-day VaR at 97.5% and 99%.

## Interview questions

> [!question]- frtb-es-975-normal-equivalence | For a normal P&L, how does the 97.5% expected shortfall compare with the 99% VaR, and what does that tell you about the calibration?
> ES at 97.5% is $2.3378\sigma$ and VaR at 99% is $2.3263\sigma$, so ES is 0.49% higher.
> The formula is $ES_{\alpha} = \sigma\varphi(z_{\alpha})/(1-\alpha)$ with $z_{0.975} = 1.96$.
> The level was chosen so that a normal book sees almost no change; the two are exactly equal at a confidence level of 97.42%.

> [!question]- frtb-es-fat-tail-ratio | How much higher is 97.5% ES than 99% VaR for a Student-t P&L with 3 and with 5 degrees of freedom?
> About 11.0% higher for t(3) (ratio 1.1099) and 4.7% higher for t(5) (ratio 1.0466), against 0.49% for a normal.
> Use $ES_{\alpha} = \frac{f_{\nu}(q)}{1-\alpha}\cdot\frac{\nu+q^2}{\nu-1}$ with $q$ the 97.5% quantile.
> The change of measure raises capital only in proportion to how fat the tail is.

> [!question]- frtb-es-tail-count-250 | A historical simulation has 250 scenarios. How many of them determine the 97.5% ES, and which scenario is the 99% VaR?
> $250 \times 2.5\% = 6.25$ scenarios determine the ES: the six worst plus a quarter weight on the seventh, divided by 6.25.
> The 99% VaR is the third worst scenario, since $250 \times 1\% = 2.5$.
> The discrete estimator is not prescribed by Basel, so the bank must document which one it uses.

> [!question]- frtb-es-overlap-days-needed | How many daily observations do you need for 250 overlapping 10-day scenarios, and how many scenarios do 250 daily observations give?
> 259 daily observations give 250 windows, and 250 daily observations give 241.
> A window of length $h$ on $n$ days yields $n - h + 1$ overlapping sums.

> [!question]- frtb-es-overlap-effective-sample | Why are 250 overlapping 10-day windows not worth 250 independent observations, and how many are they worth?
> About 37 independent windows.
> Windows $k$ days apart share $10-k$ days, so their correlation is $(10-k)/10$ for independent daily moves.
> For a Gaussian variance estimate the inflation factor is $1 + 2\sum_{k=1}^{9}((10-k)/10)^2 = 6.7$, and $250/6.7 = 37.3$.
> That is 1.49 times the 25 disjoint windows available in the same year.

> [!question]- frtb-es-sqrt-time-ban | Can a bank compute the 10-day ES as the one-day ES times the square root of 10?
> No.
> MAR33.4 requires the base-horizon ES to be calculated for 10-day changes in the risk factors "without scaling from a shorter horizon".
> With an AR(1) daily autocorrelation of 0.3 the 10-day variance is 1.735 times ten daily variances, so the shortcut would understate the ES by 24.1%.

> [!question]- frtb-lh-five-horizons | What are the five liquidity horizons, and how many of the MAR33.12 categories sit at each?
> 10, 20, 40, 60 and 120 days.
> Of the 26 categories in Table 2, 3 are at 10 days, 7 at 20, 4 at 40, 8 at 60 and 4 at 120.
> The 10-day ones are interest rates in specified currencies, large-cap equity prices and specified FX pairs.

> [!question]- frtb-lh-credit-ladder | Give the liquidity horizons for sovereign IG, sovereign HY, corporate IG, corporate HY, and credit spread volatility.
> 20, 40, 40, 60 and 120 days respectively.
> "Credit spread: other types" is also 120 days, which is where structured credit and other non-standard spread factors usually land.

> [!question]- frtb-lh-maturity-cap | An interest rate option matures in 30 days. Interest rate volatility has a 60-day horizon. Which horizon applies to this instrument's volatility risk?
> 40 days.
> MAR33.12 caps the horizon at the instrument's maturity, and FAQ4 says to use the next longer regulatory length compared with the maturity.
> The lengths are 10, 20, 40, 60, 120, and the first one at or above 30 is 40.
> A maturity that equals a length, such as 40 days, is read as that length: the cap is the maturity itself.

> [!question]- frtb-lh-index-rule | An equity index is 80% large cap and 20% small cap by weight. What is its liquidity horizon?
> 20 days.
> MAR33.12 FAQ5: take the weighted average of the constituents' horizons, $0.8 \times 10 + 0.2 \times 20 = 12$ days, then the shortest regulatory horizon that is at least that long.

> [!question]- frtb-lh-desk-floor | Can a desk use a horizon different from the one in the MAR33.12 table?
> Only a longer one.
> The table value is a floor; a desk may raise it to 20, 40, 60 or 120 days with a documented rationale and supervisory approval.
> It can be shorter only through the maturity cap for short-dated instruments.

> [!question]- frtb-cascade-formula | Write the liquidity-horizon cascade and define each term.
> $ES = \sqrt{(ES_T(P))^2 + \sum_{j\ge2}\left(ES_T(P,j)\sqrt{(LH_j - LH_{j-1})/T}\right)^2}$ with $T = 10$ days.
> $ES_T(P)$ is the 10-day ES with all risk factors shocked.
> $ES_T(P,j)$ is the 10-day ES with only the factors of horizon at least $LH_j$ shocked and the rest held constant.
> $LH_j$ takes the values 10, 20, 40, 60, 120.

> [!question]- frtb-cascade-multipliers | What multiplies each squared partial ES in the cascade, and what do the multipliers sum to?
> 1, 1, 2, 2 and 6, which are $(LH_j - LH_{j-1})/10$ for the horizons 10, 20, 40, 60, 120 with $LH_0 = 0$.
> They sum to 12, the longest horizon divided by the base horizon.
> So a book made only of 120-day factors gets its 10-day ES times $\sqrt{12}$.

> [!question]- frtb-cascade-derivation | Under what assumptions is the cascade formula exact?
> Cut 120 days into twelve 10-day blocks and let each factor move only until its own horizon.
> The formula is exact if the block P&Ls are independent, each block's exposure has the 10-day distribution of the corresponding nested subset, and the P&L is jointly Gaussian so that ES is proportional to standard deviation and variances add.
> It therefore embeds square-root-of-time scaling above 10 days even though the standard forbids it below 10 days.

> [!question]- frtb-cascade-nested-subsets | A desk has one 10-day factor, one 60-day factor and one 120-day factor. Which factors are shocked in each of the five partial ES runs?
> Level 1: all three.
> Levels 2, 3 and 4 (horizon at least 20, 40 and 60): the 60-day and 120-day factors.
> Level 5: the 120-day factor only.
> The subsets are nested, so only three distinct ES runs are needed for this desk.

> [!question]- frtb-cascade-hedge-nonmonotone | Can a partial ES in the cascade be larger than the full 10-day ES?
> Yes.
> If the short-horizon factors hedge the long-horizon ones, removing them from the shocked set raises the ES.
> On the hypothetical desk the level-2 ES is 5,873.1 against a full ES of 4,985.0, 17.8% higher, because the 10-day rates hedge is treated as gone after the first 10 days.

> [!question]- frtb-cascade-desk-number | A desk's five partial ES values are 4,985.0, 5,873.1, 4,752.3, 3,545.7 and 1,066.2. What is the liquidity-adjusted ES and the effective horizon?
> 11,682.4, which is 2.344 times the 10-day ES.
> Compute $\sqrt{4985.0^2 + 5873.1^2 + 2\times4752.3^2 + 2\times3545.7^2 + 6\times1066.2^2}$.
> The effective horizon is $10 \times 2.344^2 = 54.9$ days.

> [!question]- frtb-es-63-runs | Where does the figure of up to 63 daily ES calculations come from?
> From $3 \times (5 + 16)$.
> The whole portfolio spans 5 horizons, and the five risk classes span 3, 4, 3, 3 and 3 distinct horizons (interest rate, credit spread, equity, FX, commodity), 16 in total.
> Each of those 21 partial ES runs is needed for three scenario sets: full current, reduced current and reduced stressed.

> [!question]- frtb-es-model-types | Does Basel prescribe historical simulation for the ES model, and what do banks use?
> No model type is prescribed (MAR33.9): historical simulation, Monte Carlo or other appropriate analytical methods are all allowed.
> In the EBA's 2025 benchmarking exercise of 43 EU banks, historical simulation was the most common approach at 67%.
> Its VaR dispersion sample compared 29 historical simulation banks with 9 Monte Carlo banks.

> [!question]- frtb-es-fhs-limits | What is filtered historical simulation, and what does the Basel text say about volatility scaling?
> It rescales each historical move by the ratio of current volatility to the volatility at the time, so the scenario set reflects today's regime.
> MAR32.18 FAQ1 says scaling that results in a shorter observation period being used is not allowed, and that scaling up to reflect a recent stress period needs ex ante notification to the supervisor.
> In the note's regime-change example the filtered ES is 1.56 times the unfiltered one.

> [!question]- frtb-es-sampling-error | How precise is a 10-day 97.5% ES estimated from one year of overlapping windows, for a model that is exactly right?
> Its standard error is about 18% of the true value, and it is biased low by about 7%, for independent normal daily P&L.
> The tail holds 6.25 heavily overlapping windows; on the note's hypothetical desk the seven worst windows came from four distinct episodes.
> This is why differences between ES models on one year of data are weak evidence, and one reason capital uses a 60-day average and a multiplier.

## Further reading

- Basel Committee on Banking Supervision, Basel Framework, chapter MAR33 (version effective 1 January 2023, last updated 5 June 2020), paragraphs MAR33.1 to MAR33.12 and their FAQs, https://www.bis.org/committees/bcbs/basel-framework/standard/mar/33/inforce/2023-01-01/published/2020-06-05.
- Basel Framework, chapter MAR32, paragraph MAR32.18 and its FAQ on volatility scaling, https://www.bis.org/committees/bcbs/basel-framework/standard/mar/32/inforce/2023-01-01/published/2020-03-27.
- Basel Committee on Banking Supervision, *Minimum capital requirements for market risk*, BCBS d352, January 2016 (executive summary), and the revised standard BCBS d457, January 2019.
- European Banking Authority, *Results from the 2025 market risk benchmarking exercise, Part 1: IMA*, EBA/REP/2026/11, June 2026.
- Hull and White, "Incorporating volatility updating into the historical simulation method for value-at-risk", *Journal of Risk* 1(1), 1998.
- Barone-Adesi, Giannopoulos and Vosper, "VaR without correlations for portfolios of derivative securities", *Journal of Futures Markets* 19(5), 1999.
- Acerbi and Tasche, "Expected Shortfall: a natural coherent alternative to Value at Risk", *Economic Notes* 31(2), 2002.
- McNeil, Frey and Embrechts, *Quantitative Risk Management*, revised edition, Princeton University Press, 2015.

## In this repo and The-Distinguished-Engineer

- [FRTB: Internal Model Approach - Expected Shortfall](../17-Regulatory-Capital-Basel-and-FRTB/10-FRTB-Internal-Model-Approach-ES.md) is the overview this note deepens.
- [FRTB: Non-Modellable Risk Factors](../17-Regulatory-Capital-Basel-and-FRTB/11-FRTB-Non-Modellable-Risk-Factors.md) and [FRTB: Backtesting and PLA Testing](../17-Regulatory-Capital-Basel-and-FRTB/12-FRTB-Backtesting-and-PLA-Testing.md) cover what decides whether a risk factor and a desk are in the ES model at all.
- [VaR and Expected Shortfall](../11-Risk-and-Trading/03-VaR-and-Expected-Shortfall.md) for the risk-measure foundations.
- [frtb_14_es_liquidity_horizons.py](code/frtb_14_es_liquidity_horizons.py) prints and asserts every number in this note.
- [frtb_engine/ima/es.py](code/frtb_engine/ima/es.py) is the engine module, tested by [test_ima_es.py](code/frtb_engine/tests/test_ima_es.py).
