---
type: concept
track: [quant-risk, quant-dev]
tier: senior
status: solid
prereqs: [frtb-backtesting-and-pla-testing, frtb-internal-model-approach-es, frtb-non-modellable-risk-factors, ima-expected-shortfall-and-liquidity-horizons]
est_hours: 7
sources: [Basel Framework MAR32 Internal models approach backtesting and P&L attribution test requirements (version effective 1 January 2023) https://www.bis.org/committees/bcbs/basel-framework/standard/mar/32/inforce/2023-01-01/published/2020-03-27, Basel Framework MAR33 Internal models approach capital requirements calculation (version effective 1 January 2023) https://www.bis.org/committees/bcbs/basel-framework/standard/mar/33/inforce/2023-01-01/published/2020-06-05, Basel Framework MAR99 Guidance on use of the internal models approach https://www.bis.org/committees/bcbs/basel-framework/standard/mar/99/inforce/2023-01-01/published/2020-03-27, EBA final draft RTS on backtesting and P&L attribution requirements EBA/RTS/2020/02 (27 March 2020) adopted as Commission Delegated Regulation (EU) 2022/2059, EBA final report on draft RTS amending the FRTB delegated regulations EBA/RTS/2024/18 (13 August 2024), Commission Delegated Regulation (EU) 2026/1221 Article 495i (Commission document C(2026) 3647 final of 4 June 2026), PRA CP9/26 Basel 3.1 adjustments to the internal model approach for market risk (19 June 2026), US agencies proposed rule Federal Register 27 March 2026 document 2026-05959 proposed section 213, ECB Targeted Review of Internal Models project report (April 2021), Kendall and Gibbons (1990) Rank Correlation Methods fifth edition, Fieller Hartley and Pearson (1957) Tests for rank correlation coefficients I. Biometrika 44, Smirnov (1948) Table for estimating the goodness of fit of empirical distributions. Annals of Mathematical Statistics 19(2)]
---

# The PLA Test in Practice

The P&L attribution (PLA) test decides, desk by desk, whether the risk model is close enough to the front-office books to be used for capital.
The overview is [FRTB: Backtesting and P&L Attribution Testing](../17-Regulatory-Capital-Basel-and-FRTB/12-FRTB-Backtesting-and-PLA-Testing.md); this note is about what the test measures, how it behaves statistically on 250 days, and why desks fail it.
Every number is printed and asserted by [frtb_19_pla_test.py](code/frtb_19_pla_test.py), which runs on `frtb_engine.ima.pla` and `frtb_engine.ima.capital`.
The desks and their P&L are hypothetical.

## TL;DR

- The test compares two daily series per desk over 250 days: the hypothetical P&L (HPL) from front-office pricing on static positions and the risk-theoretical P&L (RTPL) from the risk model's risk factors and pricers (MAR32.20 to MAR32.25, MAR32.35).
- Two metrics: Spearman correlation of the two series and the Kolmogorov-Smirnov (KS) distance between their distributions; green needs Spearman above 0.80 and KS below 0.09, red is Spearman below 0.70 or KS above 0.12 (MAR32.42).
- On 250 days the KS metric moves in steps of 0.004, so the zones are green up to 22 steps, amber from 23 to 30 and red from 31; the value 0.09 cannot occur and 0.12 is amber.
- For jointly normal P&L the Spearman thresholds are Pearson 0.8135 and 0.7167: the model may miss 33.8% of HPL variance before amber and 48.6% before red.
- The KS metric is nearly blind to a missing independent risk factor and sensitive to a constant daily offset: 0.226 standard deviations a day is enough for amber, 0.302 for red.
- An amber desk stays in the model and pays a surcharge of $k \times \max(0, SA_{G,A} - IMA_{G,A})$ with $k = 0.5 \times \sum_{\text{amber}} SA_i / \sum_{\text{green, amber}} SA_i$ (MAR33.45); a red desk goes to the standardised approach and returns only with green metrics (MAR32.43).

## Learning objectives

- Define HPL, RTPL and APL precisely, including which valuation adjustments and time effects belong in each.
- State which input data alignments MAR32.30 to MAR32.33 allow and which they forbid.
- Compute both metrics by hand and say what each one detects.
- Translate the thresholds into statements about missing variance, volatility ratio and daily offset, and quantify the sampling noise of the metrics on 250 days.
- Diagnose a failing desk as a risk factor coverage, pricing model, time effect or data alignment problem.
- Compute the amber surcharge and trace a desk's status through successive quarters.

## Core concepts

### What is being compared

The test "compares daily risk-theoretical P&L (RTPL) with the daily HPL for each trading desk" in order to "measure the materiality of simplifications in a banks' internal models ... driven by missing risk factors and differences in the way positions are valued compared with their front office systems" (MAR32.20).
It is run standalone for each desk in scope of the model (MAR32.21).

| Series | Positions | Market data and pricing | Paragraph |
| :--- | :--- | :--- | :--- |
| APL | Actual, including intraday trading and new deals | Front-office models as used for the reported daily P&L | MAR32.25, MAR32.29 |
| HPL | End of previous day, held static | Same front-office models and market data as the reported daily P&L | MAR32.25, MAR32.29 |
| RTPL | End of previous day, held static | Valuation engine of the desk's risk management model, on the risk factors of that model | MAR32.22 |

The RTPL uses every risk factor of the expected shortfall model and every risk factor that is capitalised as non-modellable (MAR32.22(1)).
It "must not take into account any risk factors that the bank does not include in its trading desk's risk management model" (MAR32.22(2)).
So a non-modellable risk factor helps the PLA test while costing stress-scenario capital: moving a factor from "not in the model" to "non-modellable" is one of the standard repairs.
A risk factor capitalised by neither route must be excluded from the RTPL (MAR33.13 FAQ1).

The HPL used here "should be identical to the HPL used for backtesting purposes" (MAR32.24).
Its composition is fixed by MAR32.26 to MAR32.28.

- Fees and commissions are excluded from APL and HPL.
- Valuation adjustments with their own capital treatment (credit valuation adjustment and its eligible hedges) and those deducted from CET1 (the debit valuation adjustment component) are excluded.
- Other market-risk valuation adjustments go into the APL whatever their update frequency, and into the HPL only if updated daily, unless the supervisor agrees to exclude them; smoothing of adjustments that are not calculated daily is not allowed.
- "P&L due to the passage of time should be included in the APL and should be treated consistently in both HPL and RTPL" (MAR32.27); the footnote names theta and carry or cost of funding.
- Adjustments that cannot be computed per desk may be left out of desk-level HPL and APL, with support to the supervisor's satisfaction, but belong in bank-wide backtesting (MAR32.28).

The last-but-one rule matters more than it looks.
A constant daily amount present in one series and absent from the other leaves the rank correlation untouched and moves the KS metric, as Example 3 shows.

### What may be aligned and what may not

Two systems compute two P&Ls from two sets of market data, so some of the difference between HPL and RTPL is not model error.
MAR32.30 to MAR32.33 draw the line.

- A bank may align RTPL input data with HPL input data "for the sole purpose of the PLA assessment", if the alignment is documented, validated and justified to the supervisor (MAR32.30).
- The allowed cases are differences from "different providers of market data sources or time fixing of market data sources, or transformations of market data into input data suitable for the risk factors of the underlying pricing models" (MAR32.31).
- The alignment is either a direct replacement (par rate from provider b instead of provider a) or a derivation of the RTPL risk factor from the HPL input (a zero rate computed from provider b's par rate) (MAR32.31).
- Snapshot times may be aligned: the RTPL of a desk may use the snapshot time of its HPL (MAR32.31 FAQ1).
- Where the two engines transform market data differently into valuation parameters, each must keep its own method: alignment is allowed "pre-transformation but not post-transformation" (MAR32.32).
- The bank must compare the RTPL with and without alignment when designing or changing the process and on request (MAR32.30(4)).
- "Banks are not permitted to align HPL input data for risk factors with input data used in RTPL", and adjustments "to address residual operational noise are not permitted" (MAR32.33).

The direction is one-way on purpose.
The HPL is the reference because it is the P&L the bank reports; the risk model is the object under test.

### The Spearman correlation metric (MAR32.36 to MAR32.38)

Rank each series over the 250 days, the lowest value receiving rank 1, and compute the Pearson correlation of the two rank series:

$$r_S = \frac{\text{cov}(R_{HPL}, R_{RTPL})}{\sigma_{R_{HPL}}\,\sigma_{R_{RTPL}}}.$$

Without ties this equals $1 - 6\sum d_i^2 / (n(n^2-1))$, with $d_i$ the rank difference on day $i$.
The Basel text does not say how to rank tied values; average ranks are the standard convention and the one the engine uses.

Rank correlation is invariant to any increasing transformation of either series.
It therefore ignores a scale error (RTPL equal to half of HPL every day gives $r_S = 1$) and a constant offset.
What it measures is whether good and bad days line up.
It is also unit-free in a way that hurts well-hedged desks: it is computed on the net P&L of the desk, so hedging the modelled risk shrinks the signal while leaving the unmodelled residual, as Example 2 shows.

For jointly normal HPL and RTPL with Pearson correlation $\rho$, the population Spearman correlation is

$$\rho_S = \frac{6}{\pi}\arcsin\frac{\rho}{2}.$$

Inverting it turns the thresholds into Pearson correlations: 0.80 corresponds to $\rho = 0.8135$ and 0.70 to $\rho = 0.7167$.
If the HPL is the RTPL plus an independent unmodelled component, $\rho^2$ is the share of HPL variance the model explains.

| Boundary | Spearman | Pearson | Unexplained share of HPL variance | Volatility of the unmodelled P&L over volatility of the RTPL |
| :--- | ---: | ---: | ---: | ---: |
| Green to amber | 0.80 | 0.8135 | 33.8% | 0.715 |
| Amber to red | 0.70 | 0.7167 | 48.6% | 0.973 |

Read the last column as the practical statement: a desk turns red on the correlation metric when the P&L its model does not see is about as volatile as the P&L it does see.

### The Kolmogorov-Smirnov metric (MAR32.39 to MAR32.41)

Build the empirical cumulative distribution function of each series: at any value $x$ it is "the product of 0.004 and the number of ... observations that are less than or equal to" $x$.
The metric is "the largest absolute difference observed between these two empirical cumulative distribution functions at any P&L value".

The KS metric ignores the pairing of days entirely.
Shuffling the RTPL series in time leaves it unchanged.
It compares the shape, location and scale of the two unconditional distributions, which is the property that matters for a risk measure built from the RTPL distribution.

Because each function moves in steps of $1/250 = 0.004$, the metric is always a whole number of steps.

- 0.09 is 22.5 steps, so no desk can have a KS of exactly 0.09: "below 0.09" means at most 22 steps (0.088).
- 0.12 is exactly 30 steps, and red requires a value "above 0.12", so 30 steps is amber and 31 steps (0.124) is red.
- The amber band of the KS metric is the eight values from 23 to 30 steps.

An implementation that subtracts two floating-point cumulative fractions gets this boundary wrong: $33/250 - 3/250$ evaluates to 0.12000000000000001 and classifies an amber desk as red.
The engine takes the difference on integer counts and divides once ([pla.py](code/frtb_engine/ima/pla.py), with a regression test in [test_ima_pla_exact.py](code/frtb_engine/tests/test_ima_pla_exact.py)).

MAR32.42 prints a p-value next to each KS threshold: 0.264 for 0.09 and 0.055 for 0.12.
They are two-sample KS p-values for independent samples of 250.
The asymptotic formula gives 0.2634 at 0.09 and 0.0546 at 0.12.
The exact probabilities, from counting lattice paths, are 0.2409 for a distance of at least 23 steps, 0.0546 for at least 30 and 0.0427 for at least 31.
So the printed 0.055 is the exact probability of reaching 0.12, and the printed 0.264 is an asymptotic value at a point the statistic cannot take.

These p-values do not describe the test's false alarm rate.
HPL and RTPL of the same desk are strongly dependent, and dependence shrinks the KS distance between two samples from the same distribution.
In a seeded simulation of two normal series with identical distributions, the KS metric misses the green zone about 24% of the time at zero correlation (the exact value is 24.1%), about 13% at a correlation of 0.5 and about 0.5% at 0.9.

For normal P&L two closed forms calibrate the metric.

- A pure scale error, RTPL volatility equal to HPL volatility divided by $c$: the population distance is $\Phi(x^*) - \Phi(x^*/c)$ at $x^* = c\sqrt{2\ln c/(c^2-1)}$, and reaches 0.09 at $c = 1.457$ and 0.12 at $c = 1.659$.
- A pure location error, a constant daily offset of $\delta$ standard deviations: the distance is $2\Phi(\delta/2) - 1$, and reaches 0.09 at $\delta = 0.226$ and 0.12 at $\delta = 0.302$.

The two metrics are complementary.
A desk at the amber boundary of the correlation metric because of an independent missing factor has a population KS of only 0.050, so Spearman binds first for missing risk factors.
A desk with a volatility ratio of 1.4 and perfectly aligned ranks passes both metrics in population.
A daily offset of a third of a standard deviation fails KS with a Spearman of exactly 1.

### Statistical power on 250 days

The thresholds apply to sample statistics, and a desk near a boundary changes zone through sampling noise alone.
The script simulates 2,000 windows of 250 days for HPL equal to RTPL plus independent normal noise.

| Pearson correlation | Population Spearman | Green | Amber | Red |
| ---: | ---: | ---: | ---: | ---: |
| 0.95 | 0.945 | about 100% | about 0% | about 0% |
| 0.90 | 0.891 | about 97% | about 3% | about 0% |
| 0.85 | 0.838 | about 77% | about 22% | about 1% |
| 0.8135 | 0.800 | about 29% | about 68% | about 3% |
| 0.78 | 0.765 | about 3% | about 88% | about 9% |
| 0.7167 | 0.700 | about 0% | about 31% | about 69% |
| 0.65 | 0.632 | about 0% | about 1% | about 99% |

The sample Spearman has a standard deviation of about 0.025 near the amber boundary, in line with the large-sample approximation $(1-\rho_S^2)\sqrt{1.06/(n-3)} = 0.024$ that follows from the Fieller, Hartley and Pearson variance of the transformed coefficient.
A desk therefore needs a population Spearman of about 0.84, a Pearson correlation of about 0.85, for a 95% chance of clearing 0.80 on one window.
The rows at the two boundaries are not split evenly: a desk exactly at the population amber boundary is green only about 29% of the time, and one exactly at the red boundary is red about 69% of the time, because the KS metric adds failures of its own when the two volatilities differ.
A model that explains 72% of HPL variance (Pearson 0.85) is still amber or red in roughly one window in four.

### Zones, consequences and path dependence

| Zone | Condition (MAR32.42) | Consequence |
| :--- | :--- | :--- |
| Green | Spearman above 0.80 and KS below 0.09 | None |
| Amber | Neither green nor red | Stays on the model; capital surcharge (MAR32.44, MAR33.45) |
| Red | Spearman below 0.70 or KS above 0.12 | Standardised approach for the whole desk (MAR32.43) |

The inequalities are strict, so a Spearman of exactly 0.80 or 0.70 is amber.

A red desk is out "until the trading desk produces outcomes in the PLA test green zone" and "has satisfied the backtesting exceptions requirements over the past 12 months" (MAR32.43(2)).
Amber metrics do not bring a desk back.
An amber desk "cannot return to the PLA test green zone until" it produces green outcomes and has met its backtesting requirements over the prior 12 months (MAR32.44(1)).
Since a desk that fails desk-level backtesting leaves the model anyway (MAR32.19), that second condition adds nothing for an amber desk; the path dependence that matters is the one for red desks.
`capital.next_desk_zone` encodes the rule, and Example 5 runs it over eight quarters.

The test is run quarterly to update the desk classification (MAR30.4, MAR33.44), on the most recent 250 days each time, so consecutive tests share three quarters of their data.
In exceptional, systemic circumstances a supervisor may let desks stay on the model despite poor results (MAR32.45).

### The amber surcharge (MAR33.45)

$$\text{surcharge} = k \times \max\left(0,\; SA_{G,A} - IMA_{G,A}\right), \qquad k = 0.5 \times \frac{\sum_{i \in A} SA_i}{\sum_{i \in G,A} SA_i}.$$

- $SA_{G,A}$ is the standardised requirement of all green and amber desks taken together as one portfolio, and $IMA_{G,A} = C_A + DRC$ the model requirement for the same desks.
- $SA_i$ is the standardised requirement of desk $i$ on its own; $A$ indexes the amber desks and $G,A$ the green and amber desks.
- $k$ runs from 0 with no amber desk to 0.5 when every in-model desk is amber.

The surcharge hands back a fraction $k$ of the capital benefit of the model.
It is a bank-level number: it depends on the benefit across all in-model desks, not on the amber desk's own benefit.
The numerator and denominator of $k$ use standalone desk figures, while the amount it multiplies uses the diversified figure for the group.
MAR32.44(2) points to MAR33.43 for the surcharge; the formula itself is in MAR33.45.

### Why desks fail: a diagnostic order

The causes fall into four groups, and each leaves a different signature in the two metrics.

| Cause | Typical signature | Repair |
| :--- | :--- | :--- |
| Risk factor missing from the model (a basis, a second-order factor, a proxy that drops the name-specific part) | Spearman falls; KS moves little | Add the factor, as modellable or non-modellable |
| Pricing simplification in the risk engine (sensitivities instead of full revaluation, a simpler model) | Both move; worst on large-move days | Full revaluation, better approximations, or model alignment |
| Time effects and valuation adjustments treated differently | KS rises; Spearman unaffected | Treat theta, carry and daily adjustments consistently (MAR32.27) |
| Market data source or snapshot time differs | Spearman falls sharply | Align RTPL inputs to HPL inputs (MAR32.31) |

A fifth cause is structural: a desk whose modelled risk is tightly hedged has little modelled P&L left to correlate with.

Supervisory evidence on the P&L side is available from the ECB's Targeted Review of Internal Models, which covered the 31 significant institutions with market risk models.
On hypothetical P&L it found "insufficient alignment of pricing functions, market data and parametrisation between the economic P&L and the hypothetical P&L", and on actual P&L, missing or incorrect exclusion of fees, commissions and net interest income, undocumented or incorrect fair value adjustments and "inconsistent treatment of passage of time (theta) effect".
Those findings concern the Basel 2.5 backtesting P&L, but the HPL they describe is the same series the PLA test uses as its reference.

### How it is implemented

A production PLA process is a daily reconciliation, not a quarterly calculation.

- Each day the bank stores HPL from the front-office or product-control valuation run and RTPL from the risk engine, per desk, on the same end-of-previous-day positions.
- The difference is decomposed, usually by risk factor and by trade, into data differences (source, snapshot time), coverage differences (risk factors absent from the risk engine) and valuation differences (pricer or approximation).
- The two metrics are monitored on a rolling 250-day window so that a deterioration is visible before the quarterly test date.
- Alignment rules are configured per risk factor with a documented justification, and the unaligned RTPL is kept for the comparison MAR32.30(4) requires.

In the engine, `pla.spearman_correlation` and `pla.ks_statistic` implement the two metrics, `pla.pla_zone` the zones, `pla.pla_test` the 250-day test, and `capital.amber_surcharge` the surcharge.
`pla.ks_zone_counts` and `pla.ks_exact_p_value` give the count boundaries and the exact null distribution, and `pla.spearman_from_pearson`, `pla.ks_normal_scale` and `pla.ks_normal_shift` the closed forms used above.

### Jurisdictional differences

The Basel design is being softened or delayed in every major jurisdiction, with sources dated 2026.

- European Union: the EBA's technical standards (final draft EBA/RTS/2020/02, adopted as Delegated Regulation (EU) 2022/2059) use the Basel thresholds and four zones: green, yellow, orange and red, where orange is a desk that is neither green nor red and was on the standardised approach in the previous quarter.
  Delegated Regulation (EU) 2026/1221 inserts Article 495i into the CRR: until 31 December 2029 institutions may use the internal model for desks that do not meet the PLA requirement, the Commission's stated reason being that failures "may not necessarily be linked to model deficiencies".
- United Kingdom: PRA rules in PS1/26 included a one-year monitoring period, and CP9/26 of 19 June 2026 proposes to extend it to three years from the 1 January 2028 start of the model approach, with both metrics still reported and no automatic move to the standardised approach.
  The PRA notes "concerns raised by some firms about the performance of the Spearman correlation test in particular".
- United States: the proposal published on 27 March 2026 uses the KS metric alone (proposed section 213(c)(2)); the agencies' impact analysis lists removal of the Spearman correlation test among the proposal's changes.
  It also gives a three-year transition with no automatic consequences, applies the add-on formula to the non-default model requirement, and readmits a red desk on green or amber results.
  Its zone thresholds are set in a table published as an image, so they are not quoted here.

A group with entities in all three places can therefore face one binding test, two monitoring regimes and two different metric sets for the same desk.

## Worked examples

### Example 1: the two metrics by hand

Take five days of HPL (10, -5, 3, 8, -1) and RTPL (9, -4, 5, 4, -6).
The ranks are (5, 1, 3, 4, 2) and (5, 2, 4, 3, 1), so the rank differences are (0, -1, -1, 1, 1) and $\sum d^2 = 4$.

$$r_S = 1 - \frac{6 \times 4}{5 \times 24} = 0.8.$$

For the KS metric each cumulative function moves in steps of $1/5$.
At $x = -6$ the HPL function is 0 (no HPL value is at or below -6) and the RTPL function is 0.2, a gap of 0.2; it is the largest over all ten pooled values.
On 250 days the same construction gives steps of 0.004.
The script asserts both numbers.

### Example 2: five desks, one defect each

Each desk has 250 days of hypothetical P&L in USD thousand, generated deterministically.

| Desk | Defect | Spearman | KS | Zone |
| :--- | :--- | ---: | ---: | :--- |
| A, rates flow | Model omits a small basis: daily volatility 120 against 900 modelled | 0.991 | 0.032 | green |
| B, credit | Bond-CDS basis is not a risk factor: 470 against 600 modelled | 0.744 | 0.080 | amber |
| C, hedged exotics | Modelled factor hedged down to 150; unmodelled residual of 260 | 0.564 | 0.180 | red |
| D, short-gamma options | Theta of 140 a day in the HPL, absent from the RTPL | 1.000 | 0.188 | red |
| E, Asia desk | HPL at the Tokyo close, risk snapshot at the London close | 0.519 | 0.048 | red |

Desk B misses 38.0% of its HPL variance, which gives a population Pearson correlation of 0.787 and Spearman of 0.773; the sample shows 0.744.
It sits between the two thresholds of 33.8% and 48.6%.

Desk C shows the hedging effect.
Its population Pearson correlation is $150/\sqrt{150^2+260^2} = 0.500$.
The same book before hedging, with 1,000 of modelled volatility and the same residual, would have 0.968 and pass easily.
The hedge removed the modelled P&L and left the unmodelled part.
Its RTPL is also half as volatile as its HPL, a ratio of 2.00, for a population KS of 0.161, so it fails both metrics.

Desk D is a pure offset.
HPL minus RTPL is 140 every day, so the ranks are identical and Spearman is exactly 1.
The offset is 0.34 standard deviations of the RTPL (414), beyond the 0.302 that makes the population KS exceed 0.12.

Desk E shares one of its two trading sessions between the two series.
HPL on day $t$ is the European move of day $t-1$ plus the Asian move of day $t$; RTPL is the Asian and European moves of day $t$.
With equal session volatilities the population Pearson correlation is 0.5 and Spearman 0.483, while the two distributions are identical, so KS stays green at 0.048.

### Example 3: the same desks after the permitted fix

| Desk and fix | Basis in MAR | Spearman | KS | Zone |
| :--- | :--- | ---: | ---: | :--- |
| D, theta included in the RTPL | MAR32.27: time effects treated consistently | 1.000 | 0.000 | green |
| E, RTPL snapshot aligned to the HPL snapshot | MAR32.31 FAQ1 | 0.996 | 0.024 | green |
| B, basis added as a non-modellable risk factor | MAR32.22(1): non-modellable factors are in the RTPL | 0.992 | 0.032 | green |

Desks D and E were never model problems.
Desk B's fix has a price: the basis now carries stress-scenario capital under MAR33.16.
Desk C has no data fix.
Its residual is real unmodelled risk, so the options are a model change, a different desk boundary, or the standardised approach.
What is not available for any desk is aligning the HPL to the RTPL or netting off "operational noise" (MAR32.33).

### Example 4: the surcharge

A hypothetical bank has four in-model desks and one red desk, in USD million.

| Desk | Zone | $SA_i$ |
| :--- | :--- | ---: |
| Rates | green | 40 |
| Credit | amber | 25 |
| FX | green | 15 |
| Equity | green | 20 |
| Exotics | red | 30 |

The red desk is outside the sums.
$k = 0.5 \times 25/100 = 0.125$.
With $SA_{G,A} = 80$ for the four desks as one portfolio and $IMA_{G,A} = 50$, the surcharge is $0.125 \times (80 - 50) = 3.75$.
That is 7.5% on top of the model's own number, and it returns 12.5% of the model benefit.

If the rates desk turns amber as well, $k = 0.5 \times 65/100 = 0.325$ and the surcharge is 9.75.
If all four are amber, $k = 0.5$ and the surcharge is 15.00.
If the model number were above 80 there would be no benefit and no surcharge.

Amber against red for the credit desk, with hypothetical re-run figures for the red case (three desks left in the model with $IMA_{G,A} = 41$, and the credit desk joining the exotics desk in a standardised portfolio of 48 instead of 30):

- all green: $50 + 30 = 80.00$;
- credit amber: $50 + 3.75 + 30 = 83.75$;
- credit red: $41 + 48 = 89.00$.

Amber costs 3.75 and red 9.00 here; the surcharge is designed to soften that step, not remove it.

### Example 5: a desk through eight quarters

Desk B is tested each quarter on the latest 250 days.
The unmodelled basis has a daily volatility of 250 for the first five quarters of data, then 620 for four quarters, after which the basis is added to the risk model.

| Quarter | Spearman | KS | Metrics | Desk status |
| ---: | ---: | ---: | :--- | :--- |
| 1 | 0.926 | 0.048 | green | green |
| 2 | 0.872 | 0.060 | green | green |
| 3 | 0.806 | 0.080 | green | green |
| 4 | 0.743 | 0.104 | amber | amber |
| 5 | 0.688 | 0.108 | red | red |
| 6 | 0.759 | 0.084 | amber | red |
| 7 | 0.839 | 0.064 | green | green |
| 8 | 0.926 | 0.044 | green | green |

Two features are worth saying aloud.
The deterioration is gradual because each test replaces only a quarter of the window: the basis volatility jumped before quarter 2 and the desk turned amber at quarter 4.
And quarter 6 shows the path dependence: the metrics are back in the amber range, but a desk that is out needs green metrics to return, so it stays on the standardised approach for another quarter.
The model fix was made after quarter 5 and took two quarters to restore the desk.

## Pitfalls

- Treating the metrics as tests of the same thing: Spearman tests whether days line up, KS whether the distributions match, and each is blind to what the other sees.
- Reading the printed p-values as false alarm rates: they assume independent samples, and HPL and RTPL are highly dependent.
- Classifying a KS of exactly 0.12 as red, or computing the metric by subtracting floating-point fractions: 30 steps of 0.004 is amber.
- Expecting a hedged desk to pass because its risk is small: the test is on net P&L, and hedging the modelled factor lowers the correlation.
- Leaving theta or carry in one series only: a daily offset of 0.3 standard deviations fails KS with a perfect rank correlation.
- Aligning in the wrong direction: RTPL inputs may be aligned to HPL inputs, never the reverse, and only before each engine's own data transformation.
- Excluding non-modellable risk factors from the RTPL: they belong in it, while factors capitalised by neither ES nor stress scenario must be left out.
- Assuming an amber outcome readmits a red desk: readmission needs green metrics and a passed backtest over the past 12 months.
- Computing $k$ from diversified figures, or including red desks in its denominator: $k$ uses standalone $SA_i$ of green and amber desks only.
- Monitoring only at quarter end: three quarters of each window are already fixed, so a desk's next result is largely known a quarter ahead.
- Applying one jurisdiction's test to a global desk: in 2026 the EU and UK versions are monitoring-only for a period and the US proposal drops the Spearman metric.

## Interview questions

> [!question]- frtb-pla-hpl-rtpl-definitions | Define HPL and RTPL. What differs between them?
> Both revalue the end-of-previous-day positions with today's market data, so neither includes intraday trading or new deals.
> HPL uses the front-office pricing models, market data and systems that produce the reported daily P&L (MAR32.25, MAR32.29).
> RTPL is produced by the valuation engine of the desk's risk management model, using only the risk factors in that model (MAR32.22).
> Differences therefore come from missing risk factors, pricing simplifications and market data.

> [!question]- frtb-pla-nmrf-in-rtpl | Are non-modellable risk factors included in the RTPL?
> Yes.
> MAR32.22(1) says the desk's risk management model must include the risk factors of the ES model and those deemed non-modellable, which are capitalised by stress scenarios instead.
> A risk factor capitalised by neither ES nor a stress scenario must be excluded from the RTPL (MAR33.13 FAQ1).
> So adding a missing factor as an NMRF repairs the PLA test at the cost of SES capital.

> [!question]- frtb-pla-alignment-rules | Which input data alignments between HPL and RTPL are allowed?
> RTPL inputs may be aligned to HPL inputs where they differ because of the market data provider, the fixing or snapshot time, or the transformation of market data into risk factor inputs (MAR32.31 and its FAQ).
> The alignment must be documented, validated, justified to the supervisor and its effect assessed by comparing aligned and unaligned RTPL (MAR32.30).
> HPL inputs may not be aligned to RTPL inputs, alignment after each engine's own transformation is not allowed, and no adjustment for residual operational noise is permitted (MAR32.32, MAR32.33).

> [!question]- frtb-pla-ks-step-counts | On 250 observations, which KS values are green, amber and red?
> Green up to 22 steps of 0.004 (0.088), amber from 23 to 30 steps, red from 31 steps (0.124).
> The threshold 0.09 is 22.5 steps and cannot occur; 0.12 is exactly 30 steps and red needs a value above 0.12, so 30 steps is amber.
> Compute the metric on integer counts: a difference of floating-point fractions such as $33/250 - 3/250$ comes out just above 0.12.

> [!question]- frtb-pla-ks-printed-p-values | MAR32.42 prints p-values of 0.264 and 0.055 beside the KS thresholds. What are they, and are they the test's false alarm rates?
> They are two-sample KS p-values for independent samples of 250: asymptotically 0.2634 at 0.09 and 0.0546 at 0.12.
> Exactly, the probability of a distance of at least 23 steps is 0.2409 and of at least 30 steps is 0.0546.
> They are not false alarm rates, because HPL and RTPL are highly dependent: for two identically distributed normal series the KS metric misses green about 24% of the time at zero correlation and about 0.5% at a correlation of 0.9.

> [!question]- frtb-pla-spearman-to-pearson | For jointly normal P&L, what Pearson correlations correspond to the Spearman thresholds of 0.80 and 0.70?
> 0.8135 and 0.7167.
> The population relation is $\rho_S = (6/\pi)\arcsin(\rho/2)$, so $\rho = 2\sin(\pi\rho_S/6)$.

> [!question]- frtb-pla-missing-variance | How much of a desk's HPL variance can the risk model fail to explain before the desk turns amber, and before it turns red?
> 33.8% before amber and 48.6% before red, for jointly normal P&L with an independent unmodelled component.
> These are $1 - 0.8135^2$ and $1 - 0.7167^2$.
> At the red boundary the unmodelled P&L has 0.973 times the volatility of the modelled P&L.

> [!question]- frtb-pla-ks-blind-to-missing-factor | A desk's RTPL omits an independent risk factor and sits exactly at the Spearman amber boundary. What is its population KS?
> About 0.050, well inside the green range.
> The HPL volatility is $1/0.8135 = 1.229$ times the RTPL volatility, and the KS distance between two normal distributions with that volatility ratio is 0.050.
> For missing risk factors the correlation metric binds first.

> [!question]- frtb-pla-ks-scale-threshold | By what factor can RTPL and HPL volatility differ before the population KS reaches 0.09 and 0.12, for normal P&L with equal means?
> 1.457 for 0.09 and 1.659 for 0.12.
> The distance between $N(0,1)$ and $N(0,c^2)$ is $\Phi(x^*) - \Phi(x^*/c)$ with $x^* = c\sqrt{2\ln c/(c^2-1)}$.
> So the KS metric tolerates a large pure volatility error if the two series are otherwise aligned.

> [!question]- frtb-pla-ks-offset-threshold | What constant daily difference between HPL and RTPL makes the population KS reach the amber and red thresholds?
> 0.226 standard deviations for 0.09 and 0.302 for 0.12.
> The distance between two unit-variance normals whose means differ by $\delta$ is $2\Phi(\delta/2) - 1$.
> This is why inconsistent treatment of theta or carry fails the KS metric while the Spearman metric stays at 1.

> [!question]- frtb-pla-sampling-noise | How noisy is the Spearman metric on 250 days near the 0.80 threshold, and what does that imply?
> Its standard deviation is about 0.025.
> A desk needs a population Spearman of about 0.84, a Pearson correlation of about 0.85, for a 95% chance of clearing 0.80 on one window.
> A desk exactly at the population boundary is green only about 29% of the time, because the KS metric adds failures when the two volatilities differ.

> [!question]- frtb-pla-hedged-desk | Why can a well-hedged desk fail the PLA test when the same book unhedged would pass?
> The test is on the desk's net P&L.
> Hedging removes most of the modelled P&L and leaves the unmodelled residual, so the correlation falls.
> In the note's example a book with modelled volatility 1,000 and unmodelled residual 260 has a Pearson correlation of 0.968; hedged down to 150 it has 0.500 and is red.

> [!question]- frtb-pla-snapshot-mismatch | A desk marks its HPL at the Tokyo close and the risk system snapshots at the London close. What does the PLA test show, and what is the remedy?
> A low Spearman correlation with a normal KS: with equal session volatilities the two series share one of two sessions, so the Pearson correlation is 0.5 and the Spearman 0.483, which is red.
> The distributions are the same, so KS stays green.
> MAR32.31 FAQ1 allows the RTPL snapshot time to be aligned to the HPL snapshot time.

> [!question]- frtb-pla-zone-table | State the PLA zones and their consequences.
> Green: Spearman above 0.80 and KS below 0.09; no consequence.
> Red: Spearman below 0.70 or KS above 0.12; the desk moves to the standardised approach (MAR32.43).
> Amber: everything else; the desk stays on the model and the bank pays a capital surcharge (MAR32.44, MAR33.45).
> The inequalities are strict, so values exactly on a threshold are amber.

> [!question]- frtb-pla-readmission | A desk went red last quarter. This quarter its metrics are in the amber range and it passes backtesting. Is it back on the model?
> No.
> MAR32.43(2) keeps an ineligible desk out until it produces outcomes in the PLA green zone and has satisfied the backtesting requirement over the past 12 months.
> The same amber metrics would leave a desk that was in the model on the model with a surcharge, so the outcome depends on the desk's history.

> [!question]- frtb-pla-surcharge-formula | Write the amber surcharge and compute it for amber desks with standalone SA of 25, green desks with 75, $SA_{G,A} = 80$ and $IMA_{G,A} = 50$.
> Surcharge $= k \times \max(0, SA_{G,A} - IMA_{G,A})$ with $k = 0.5 \times \sum_{\text{amber}} SA_i / \sum_{\text{green, amber}} SA_i$ (MAR33.45).
> $k = 0.5 \times 25/100 = 0.125$ and the surcharge is $0.125 \times 30 = 3.75$.
> $k$ uses standalone desk figures; the amount it multiplies uses the diversified figure for the group.

> [!question]- frtb-pla-surcharge-bounds | What are the smallest and largest values of the surcharge factor k, and what does the largest mean?
> 0 when no in-model desk is amber and 0.5 when all of them are.
> At 0.5 the bank gives back half of the difference between the standardised and model requirements for its in-model desks.
> Red desks are outside both sums, and there is no surcharge when the model requirement exceeds the standardised one.

> [!question]- frtb-pla-diagnostic-signatures | A desk fails PLA. How do the two metrics help you find the cause?
> A low Spearman with a normal KS points to a missing risk factor or a data timing mismatch: days do not line up but the distributions are similar.
> A high Spearman with a high KS points to a location or scale difference, such as theta, carry or a valuation adjustment present in one series only.
> Both failing together points to a pricing simplification or a hedged desk whose RTPL is much less volatile than its HPL.

> [!question]- frtb-pla-jurisdictions-2026 | How do the EU, the UK and the US treat the PLA test as of 2026?
> EU: the Basel thresholds with four zones in the EBA standards, but Article 495i of the CRR, inserted by Delegated Regulation (EU) 2026/1221, lets institutions keep desks on the model without meeting the requirement until 31 December 2029.
> UK: PRA CP9/26 proposes a three-year monitoring period from the 1 January 2028 start, with both metrics reported and no automatic consequence.
> US: the March 2026 proposal uses the KS metric alone, with a three-year transition before the add-on and the red-zone consequence apply.

## Further reading

- Basel Committee on Banking Supervision, Basel Framework, chapter MAR32, paragraphs MAR32.20 to MAR32.45 and their FAQs, https://www.bis.org/committees/bcbs/basel-framework/standard/mar/32/inforce/2023-01-01/published/2020-03-27.
- Basel Framework, chapter MAR33, paragraphs MAR33.13 (FAQ1), MAR33.43 and MAR33.45, https://www.bis.org/committees/bcbs/basel-framework/standard/mar/33/inforce/2023-01-01/published/2020-06-05.
- European Banking Authority, *Final draft RTS on back-testing requirements and profit and loss attribution requirements*, EBA/RTS/2020/02, 27 March 2020, adopted as Commission Delegated Regulation (EU) 2022/2059; and *Final report on draft RTS amending the FRTB delegated regulations*, EBA/RTS/2024/18, 13 August 2024.
- European Commission, Delegated Regulation (EU) 2026/1221 of 4 June 2026 (document C(2026) 3647 final), Article 495i and recital 5.
- Prudential Regulation Authority, CP9/26, *Basel 3.1: Adjustments to the internal model approach for market risk*, 19 June 2026, proposal 1.
- Office of the Comptroller of the Currency, Federal Reserve Board and FDIC, proposed rule, *Federal Register* volume 91, 27 March 2026, document 2026-05959, section V.A.8.e and proposed section 213.
- European Central Bank, *Targeted Review of Internal Models: project report*, April 2021, section 4.4 on market risk.
- Kendall and Gibbons, *Rank Correlation Methods*, fifth edition, 1990, and Fieller, Hartley and Pearson, "Tests for rank correlation coefficients. I", *Biometrika* 44, 1957, for Spearman's coefficient and its sampling distribution.
- Smirnov, "Table for estimating the goodness of fit of empirical distributions", *Annals of Mathematical Statistics* 19(2), 1948, for the two-sample distribution.

## In this repo and The-Distinguished-Engineer

- [FRTB: Backtesting and P&L Attribution Testing](../17-Regulatory-Capital-Basel-and-FRTB/12-FRTB-Backtesting-and-PLA-Testing.md) is the overview this note deepens.
- [Backtesting and the Capital Multiplier](20-Backtesting-and-the-Capital-Multiplier.md) covers the other desk-level test, which shares the HPL series.
- [IMA Capital Aggregation and the SA Floor](21-IMA-Capital-Aggregation-and-SA-Floor.md) places the surcharge inside the full capital formula.
- [Global FRTB implementation status](23-Global-Implementation-Status-2026.md) tracks the jurisdictional rules cited here.
- [frtb_19_pla_test.py](code/frtb_19_pla_test.py) prints and asserts every number in this note.
- [frtb_engine/ima/pla.py](code/frtb_engine/ima/pla.py) is the engine module, tested by [test_ima_pla.py](code/frtb_engine/tests/test_ima_pla.py) and [test_ima_pla_exact.py](code/frtb_engine/tests/test_ima_pla_exact.py).
