---
type: concept
track: [quant-risk, quant-dev]
tier: senior
status: solid
prereqs: [frtb-internal-model-approach-es, ima-expected-shortfall-and-liquidity-horizons, var-and-expected-shortfall]
est_hours: 6
sources: [Basel Framework MAR33 Internal models approach capital requirements calculation (version effective 1 January 2023 last updated 5 June 2020) https://www.bis.org/committees/bcbs/basel-framework/standard/mar/33/inforce/2023-01-01/published/2020-06-05, Basel Framework MAR31 Internal models approach model requirements (version effective 1 January 2023) https://www.bis.org/committees/bcbs/basel-framework/standard/mar/31/inforce/2023-01-01/published/2020-03-27, Regulation (EU) No 575/2013 consolidated version of 1 January 2025 Article 325bc http://publications.europa.eu/resource/celex/02013R0575-20250101, US agencies Regulatory Capital Rule proposed rule 91 FR 14952 (27 March 2026) https://www.govinfo.gov/content/pkg/FR-2026-03-27/html/2026-05959.htm, PRA CP9/26 Basel 3.1 adjustments to the internal model approach for market risk (19 June 2026) https://www.bankofengland.co.uk/prudential-regulation/publication/2026/june/basel-3-1-adjustments-to-the-internal-model-approach-for-market-risk-consultation-paper, EBA Report Results from the 2025 Market Risk Benchmarking Exercise Part 1 IMA EBA/REP/2026/11 (June 2026), ECB Targeted Review of Internal Models Project report (April 2021) https://www.bankingsupervision.europa.eu/ecb/pub/pdf/ssm.trim_project_report~aa49bb624c.en.pdf]
---

# Stressed Calibration and the Reduced Risk Factor Set

Every expected shortfall number that reaches FRTB capital is calibrated to a period of stress, and almost no bank can run its full model on that period.
This note covers the indirect method the standard prescribes: the reduced set of risk factors, the search for the stress period, the ratio that scales the result back up, and the places where the rule text and its own FAQ disagree.
The overview is [FRTB: Internal Model Approach - Expected Shortfall](../17-Regulatory-Capital-Basel-and-FRTB/10-FRTB-Internal-Model-Approach-ES.md), and the liquidity-horizon cascade used throughout is in [IMA: Expected Shortfall and Liquidity Horizons](14-IMA-Expected-Shortfall-and-Liquidity-Horizons.md).
Every number below is printed and asserted by [frtb_15_stress_calibration.py](code/frtb_15_stress_calibration.py), which runs on `frtb_engine.ima.stress`.
The bank, its positions and its 2007 to 2026 P&L history are hypothetical.

## TL;DR

- Capital ES is $ES = ES_{R,S} \times \max(1, ES_{F,C} / ES_{R,C})$ (MAR33.6): the stressed ES of a reduced set of risk factors, scaled by the current full-to-reduced ratio, with the ratio floored at 1.
- The reduced set needs supervisory approval, must meet the modellability data standards, and must explain at least 75% of the full ES on average over the preceding 12 weeks, at group level (MAR33.5 and its FAQ2 and FAQ3).
- The stress period is the 12-month window, from a history reaching back to and including 2007, reviewed at least quarterly (MAR33.7).
- MAR33.7 says to pick the window with the largest portfolio loss; MAR33.5 FAQ1 says to maximise IMCC; on the hypothetical bank the two pick 2022-23 and 2008-09, and the IMCC differs by 23.5%.
- The ratio scaling is exact only when omitted factors scale with the reduced set in stress; in a Gaussian example the error runs from +38.7% to -31.6% depending on how the omitted block behaves.
- The estimated ratio is itself noisy: on one year of data its coefficient of variation is about 22%, larger than that of the ES it is built from.

## Learning objectives

- State the MAR33.5 to MAR33.8 requirements for stress calibration and the three ES numbers they need.
- Run a stress-period search and explain what the indicator, the window step and the history start do to the answer.
- Apply the 75% coverage test, including the averaging convention and the level at which it is measured.
- Derive when the ratio scaling is exact, and quantify its bias, its floor asymmetry and its sampling noise.
- Explain the conflict between MAR33.7 and MAR33.5 FAQ1, and how the EU and the US proposal resolve it.
- Recognise the supervisory findings on stressed calibration under Basel 2.5 that carry over to FRTB.

## Core concepts

### Why an indirect method

MAR33.5 opens with the objective: "The ES measure must be calibrated to a period of stress", and specifically it "must replicate an ES outcome that would be generated on the bank's current portfolio if the relevant risk factors were experiencing a period of stress".
It adds that this "is a joint assessment across all relevant risk factors, which will capture stressed correlation measures".
The direct way to do that is to replay the stress year on every current risk factor.
That fails on data: a bank's current model holds thousands of risk factors, and many of them (new issuers, new tenors, new volatility surfaces, new benchmark rates) have no observations in 2008.
MAR33.5(2) therefore prescribes "an indirect approach using a reduced set of risk factors": the bank specifies a subset "relevant for their portfolio and for which there is a sufficiently long history of observations", runs the stress year on that subset, and scales up.

Three ES numbers result, each a full liquidity-horizon cascade (MAR33.4).

| Symbol | Risk factors | Calibration period | Update |
| :--- | :--- | :--- | :--- |
| $ES_{R,S}$ | Reduced set | The 12-month stress period | Stress period at least quarterly (MAR33.7) |
| $ES_{R,C}$ | Reduced set | Current 12 months | With the current data |
| $ES_{F,C}$ | Full set of modellable factors | Current 12 months | Data at least every three months, more often when prices move materially (MAR33.8) |

### The formula (MAR33.6)

$$ES = ES_{R,S} \times \max\left(1, \frac{ES_{F,C}}{ES_{R,C}}\right)$$

MAR33.6: $ES_{R,S}$ "is calculated based on the most severe 12-month period of stress available over the observation horizon", it is then "scaled up by the ratio" of the current full ES to the current reduced ES, and "this ratio is floored at 1".
With $ES_{R,S} = 100$, $ES_{F,C} = 50$ and $ES_{R,C} = 40$ the ratio is 1.25 and the capital ES is 125.0.
If instead $ES_{R,C} = 55$, the raw ratio 0.909 is floored at 1 and the ES is 100.0 where proportional scaling would give 90.9; the floor adds 10.0%.

The same formula is applied to each broad risk class for the constrained ES (MAR33.14), and MAR33.15(1) requires that "the stress period used in the risk class level $ES_{R,S,i}$ should be the same as that used to calculate the portfolio-wide $ES_{R,S}$".
So there is one stress period for the whole bank, and one ratio per risk class plus one for the portfolio.

### The reduced set and the 75% rule (MAR33.5)

Three conditions apply to the reduced set.

1. It is "subject to supervisory approval" (MAR33.5(2)(a)).
2. It "must meet the data quality requirements for a modellable risk factor as outlined in MAR31.12 to MAR31.24" (MAR33.5(2)(a)), so a factor whose stress-period history is proxied or patched does not qualify automatically.
3. It "must be able to explain a minimum of 75% of the variation of the full ES model (ie the ES of the reduced set of risk factors should be at least equal to 75% of the fully specified ES model on average measured over the preceding 12-week period)" (MAR33.5(2)(b)).

The FAQs pin down two details.
FAQ3: "The average of the measurements of the ratio ... over the preceding 12-week period must be at least 75%", so the test statistic is the average of the daily ratios $ES_{R,C}/ES_{F,C}$, not the ratio of average ES numbers.
FAQ2: the test applies "at the group level for the aggregate of all desks with IMA model approval", not desk by desk.

The two averaging conventions can sit on opposite sides of the threshold.
For two observations with $(ES_{R,C}, ES_{F,C})$ of (60, 100) and (180, 200), the average of ratios is exactly 75% while the ratio of averages is 80%.
For (90, 100) and (120, 200) the average of ratios is again 75% and the ratio of averages is 70%.

The phrase "75% of the variation" is looser than it sounds.
For Gaussian P&L, ES is proportional to volatility, so if the omitted factors are uncorrelated with the reduced set an ES ratio of 75% corresponds to a variance share of $0.75^2 = 0.5625$.
The omitted factors may then carry up to 43.75% of the variance.

MAR31.26 principle six ties the reduced set to data quality in the stress period.
Stress data "should be sourced directly from the historical period whenever possible", and where a bank cannot justify the data it uses for products whose characteristics have changed, "the bank must omit the risk factor for the stressed period and meet the requirement of MAR33.5(2)(b)".
The same principle presumes that name-specific factors whose names did not exist in the stress period are outside the reduced set in their idiosyncratic part, and it requires exposures to omitted factors to be "mapped to the most suitable risk factor of the reduced set" for the stressed calculation.
So the reduced set is not only a list of factors: it comes with a mapping of every current exposure onto that list.

### The stress-period search (MAR33.7)

MAR33.7: "banks must identify the 12-month period of stress over the observation horizon in which the portfolio experiences the largest loss".
Four constraints follow in the same paragraph.

- History: "must, at a minimum, span back to and include 2007".
- Weighting: "Observations within this period must be equally weighted", which rules out exponentially weighted schemes inside the stress window.
- Frequency: "at least quarterly, or whenever there are material changes in the risk factors in the portfolio".
- Coupling: "Whenever a bank updates its 12-month stressed periods it must also update the reduced set of risk factors", since a factor's history may cover one candidate period and not another.

The search is on the current portfolio, so the stress period is a property of the positions, not of market history alone.
A rates-heavy book and a credit-heavy book looking at the same history can end up with different stress years.

Mechanically, the bank computes the indicator for each candidate 12-month window and takes the maximum.
Three implementation choices are not in the Basel text: the length of a "12-month period" in scenarios (250 here), the step between candidate windows, and the estimator.
`stress.stress_period_search` exposes all three and returns every candidate, so the search can be audited.

### MAR33.7 against MAR33.5 FAQ1: which quantity is maximised

The paragraph and the FAQ name different indicators.

- MAR33.7: the period "in which the portfolio experiences the largest loss", which reads as the portfolio-wide $ES_{R,S}$.
- MAR33.5 FAQ1, asked "What indicator must be maximised for the identification of the stressed period?": "The aggregate capital requirement for modellable risk factors (IMCC) as per MAR33.15 has to be maximised for the modellable risk factors."

IMCC is $\rho \cdot IMCC(C) + (1-\rho)\sum_i IMCC(C_i)$ with $\rho = 0.5$ (MAR33.15): half the portfolio-wide ES and half the sum of the five standalone risk-class ES numbers.
The two indicators agree when one period is worst for everything.
They disagree when a period has severe risk-class losses that offset each other inside the portfolio, because the constrained half of IMCC ignores the offset.

Jurisdictions have resolved this differently.
The EU writes the portfolio-level reading into law: Article 325bc(2)(c) CRR requires the stress period to be identified "in order to maximise the value of" $PES_t^{RS}$, the unconstrained reduced-set measure, using "an observation period starting at least from 1 January 2007".
The US proposal of March 2026 asks for the period during which the model-eligible positions "would experience the largest loss according to the banking organizations' policies and procedures approved by its primary Federal supervisor", and its Question 158 asks how "largest loss" should be defined.
A bank operating across regimes therefore needs the indicator as a configuration item, not a constant.

### What the ratio assumes

Write $F$ for the full set, $R$ for the reduced set and $O$ for the omitted factors.
The capital formula estimates the unobservable $ES_{F,S}$ by $ES_{R,S} \cdot ES_{F,C}/ES_{R,C}$, which is exact when

$$\frac{ES_{F,S}}{ES_{R,S}} = \frac{ES_{F,C}}{ES_{R,C}},$$

that is, when the omitted factors add the same proportion of risk in stress as they do today.
Take Gaussian P&L with an omitted block uncorrelated with the reduced set: current volatilities 3 (reduced) and 4 (omitted), so 5 in total and a ratio of 1.6667.
Let the reduced set be three times as volatile in the stress period, so the scaled estimate is 15.00 in volatility units.

| Behaviour of the omitted block in stress | True stressed volatility | Scaled estimate | Error |
| :--- | ---: | ---: | ---: |
| Also three times as volatile | 15.00 | 15.00 | 0.0% |
| Only 1.5 times (idiosyncratic factors that do not load on the crisis) | 10.82 | 15.00 | +38.7% |
| Five times (illiquid factors that gap) | 21.93 | 15.00 | -31.6% |

Four separate effects are at work in practice.

1. Proportionality bias, as in the table: the sign depends on whether the omitted factors are more or less stress-sensitive than the reduced set, and the omitted factors are by construction the ones with no stress history to check against.
2. Floor asymmetry: when the omitted factors hedge the reduced set, $ES_{F,C} < ES_{R,C}$ and the floor removes the benefit; with $ES_{F,C} = 40$, $ES_{R,C} = 60$ and $ES_{R,S} = 150$, capital ES is 150 against a proportional 100, an overstatement of 50%.
3. Current-period leakage: the ratio is recomputed daily on current data, so a volatility spike in the omitted factors today raises "stressed" capital one for one even though $ES_{R,S}$ has not moved.
4. Sampling noise: the ratio is a quotient of two estimates from about six tail scenarios each.

The script measures the fourth effect with 4,000 seeded one-year histories of the Gaussian example, for which the true ratio is 1.667.
The estimated ratio averages about 1.72, biased upward because it is a quotient of noisy estimates.
Its coefficient of variation is about 22%, against about 19% for $ES_{F,C}$ itself, so dividing two correlated ES estimates does not cancel their noise here.
In about 1% of histories the raw ratio falls below 1 and the floor binds although the true ratio is 1.667.
This is one reason the capital formula averages over 60 days (MAR33.41).

### Jurisdictional differences

| Item | Basel (MAR33.5 to MAR33.7) | EU (Article 325bc CRR) | US proposal (91 FR 14952, March 2026) |
| :--- | :--- | :--- | :--- |
| Approach | Indirect only | Indirect (subset of modellable factors) | Direct (full set through the stress period) or indirect |
| Coverage test | Average ratio at least 75% over the preceding 12 weeks | $\frac{1}{60}\sum_{k=0}^{59} PES^{RC}_{t-k}/PES^{FC}_{t-k} \ge 75\%$ | At least 75 percent "of the variability", by an out-of-sample $R^2$ measure over the preceding 60 business days |
| Indicator | Largest portfolio loss (MAR33.7); IMCC (FAQ1) | $PES_t^{RS}$ | Largest loss per approved policies |
| History | Back to and including 2007 | From 1 January 2007 at least | Back to at least 2007 |
| On breach | Not specified | Notify at once, repair within two weeks, otherwise revert some desks to the standardised approach | Not quoted here |

The EU's 60 business days are the Basel 12 weeks ($12 \times 5 = 60$) made precise.
The US test is a different statistic: an $R^2$ rewards a reduced-set ES that tracks the level of the full ES day by day, where the Basel average ratio only asks that it be large enough on average.
In the UK, the PRA's CP9/26 (19 June 2026) proposes "aligning the stress period used by firms in their ES models with the stress period used to calculate NMRF capital requirements", and clarifies that a GIRR internal hedges desk "may apply the same stress period and reduced set of risk factors as other market risk covered positions"; the final outcome of that consultation was not published at the time of writing (see [Global Implementation Status](23-Global-Implementation-Status-2026.md)).

### How banks implement it

The Basel 2.5 stressed VaR is the precedent, and dated supervisory sources describe what banks did with it.

- The ECB's TRIM project report (April 2021), covering 31 market risk investigations, found that "in most cases the stressed period for the sVaR spanned the years 2008 and 2009", while "five institutions used a different stressed period for at least one of their legal entities", which is 16% of the 31.
- The EBA's 2025 benchmarking report (EBA/REP/2026/11, June 2026) states that for their sVaR window "banks typically select periods that include either 2008-2009 or 2011, with a clear preference for 2008-2009", and isolates a subsample of 22 banks on 2008-2009.
- The same report shows what the choice does to comparability: restricting to banks on the same stress period lowers the average interquartile range of sVaR in all six asset classes it tabulates.

| Asset class (EBA/REP/2026/11 Table 8) | All banks | Same stress period |
| :--- | ---: | ---: |
| Equity | 32% | 18% |
| Interest rate | 21% | 14% |
| FX | 26% | 11% |
| Commodities | 21% | 12% |
| Credit spread | 36% | 29% |
| CTP all-in | 22% | 10% |

The falls are between 7 and 15 percentage points.
Under FRTB the same dispersion source remains, with two more degrees of freedom: the composition of the reduced set and the indicator.

A production process usually has these parts.

- A stress-history store holding, per reduced-set factor, a cleaned series back to 2007 with documented gap-filling, kept apart from the current-period store because its approval standard is different (MAR31.26 principle six).
- A mapping table from every current risk factor to itself (if in the reduced set) or to a reduced-set factor, reviewed whenever the set changes.
- A quarterly search job on the current portfolio, usually on a coarser grid first and exhaustively around the candidates, with the full candidate list retained as evidence.
- A daily job for the three ES numbers and the ratios, with the 60-day coverage average and an early-warning level above 75%.
- A governance step, because a change of stress period or reduced set is a model change that the supervisor expects to hear about.

The engine mirrors this: `stress.stress_period_search`, `stress.stress_scaling_ratio`, `stress.stress_calibrated_es`, `stress.reduced_set_coverage` and `stress.reduced_set_passes`.

## Worked examples

### Example 1: the hypothetical bank and its current numbers

The bank has eight risk factor groups, with calm-market daily P&L volatilities in USD thousand.

| Risk factor group | Liquidity horizon | Calm daily volatility | Reduced set |
| :--- | ---: | ---: | :--- |
| USD swap curve | 10 | 1,500 | Yes |
| EUR swap curve | 10 | 900 | Yes |
| Large-cap equity | 10 | 600 | Yes |
| EUR/USD spot | 10 | 300 | Yes |
| IG credit spreads | 40 | 700 | Yes |
| HY credit spreads | 60 | 500 | Yes |
| Equity implied volatility | 20 | 350 | No |
| Bespoke credit basis | 120 | 400 | No |

The script generates a hypothetical daily P&L history for 5,152 business days from 2 January 2007 to 30 September 2026, which gives 5,143 overlapping 10-day scenarios.
The generator places four volatility regimes at the dates of well-known episodes (2008-09, 2011-12, early 2020 and 2022) with made-up multipliers.
In the 2008-09 regime the rates positions gain when credit and equity lose; in the 2022 regime they lose together.

On the current 12 months, $ES_{F,C} = 22{,}420$ and $ES_{R,C} = 18{,}160$.
Coverage is 81.0% on the day and the portfolio scaling ratio is 1.2346.
By risk class the ratios are 1.0000 for interest rate and FX (nothing omitted), 1.3099 for credit spread and 1.5285 for equity.

### Example 2: two indicators, two stress periods

With a one-day step there are 4,894 candidate windows.

| Indicator | Window chosen | $ES_{R,S}$ | IMCC on that window |
| :--- | :--- | ---: | ---: |
| MAR33.7: largest portfolio $ES_{R,S}$ | 11 April 2022 to 6 April 2023 | 51,051 | 71,853 |
| MAR33.5 FAQ1: largest IMCC | 14 May 2008 to 11 May 2009 | 48,975 | 88,735 |

The portfolio ES differs by only 4.2% between the two windows, but the IMCC differs by 23.5%.
A bank that selects by portfolio ES would report an IMCC 19.0% below the one the FAQ asks for.

The decomposition shows why.

| Window | Unconstrained (portfolio ES times 1.2346) | Constrained (sum of scaled risk-class ES) | Constrained / unconstrained |
| :--- | ---: | ---: | ---: |
| 2022-23 | 63,028 | 80,678 | 1.28 |
| 2008-09 | 60,465 | 117,004 | 1.94 |

In 2008-09 the standalone credit, equity and rates losses are much larger, but the rates position hedges the others, so the portfolio number is slightly smaller than in 2022-23, when everything loses together at lower volatility.
The constrained term gives no credit for the hedge, and half of IMCC is the constrained term.

The best window touching each hypothetical episode:

| Episode | Best portfolio $ES_{R,S}$ | Best IMCC |
| :--- | ---: | ---: |
| 2008-09 credit crisis | 48,975 | 88,735 |
| 2011-12 sovereign stress | 31,013 | 47,430 |
| 2020 pandemic shock | 46,808 | 67,528 |
| 2022 rates sell-off | 51,051 | 71,853 |

The 2020 episode lasts under three months in the generator and still ranks close to the year-long ones, because a 97.5% ES needs only about six bad scenarios out of 250.

### Example 3: how fine the search grid has to be

Stepping the window start by 5, 21 or 63 scenarios leaves 979, 234 or 78 candidates.
The best IMCC found is 100.00%, 100.00% and 99.96% of the exhaustive maximum.
The indicator is flat near its peak because neighbouring windows share almost all their scenarios, so a monthly grid loses nothing here.
An exhaustive search costs 24,470 partial ES runs when the indicator is the portfolio ES (five cascade levels per window) and up to 102,774 when it is IMCC (21 per window), which is why coarse grids with local refinement are common.

### Example 4: the 75% test over 12 weeks

Twelve weeks of daily measurements are 60 values.
The daily ratio $ES_{R,C}/ES_{F,C}$ ranges from 77.2% to 81.0% and averages 78.5%, so the reduced set passes.
Now suppose the HY credit spread history for the stress period fails data review and the factor leaves the reduced set.
Coverage falls to 66.0% and the set fails; the bank must find another long-history factor to carry the HY exposure, or map that exposure to one, before the next quarterly update.

### Example 5: reading the ratio

The portfolio ratio of 1.2346 says the two omitted groups add 23.5% to the current ES.
Capital then assumes they would add the same 23.5% in 2008-09.
For the equity volatility group that is plausible or low, since implied volatility is highly stress-sensitive.
For the bespoke credit basis it depends on the basis.
The Gaussian table above shows that the answer can be wrong by a third in either direction, and no back-test can tell, because the omitted factors have no stress history.

## Pitfalls

- Selecting the stress period by portfolio ES where the supervisor expects IMCC, or the reverse: check which indicator the local rule names, since MAR33.7 and MAR33.5 FAQ1 differ and the EU text fixes $PES_t^{RS}$.
- Treating the stress period as a market fact: it is the worst year for the current portfolio and can move when positions change.
- Testing coverage with the ratio of averages, or on the latest day only: FAQ3 asks for the average of the ratios over 12 weeks.
- Testing coverage per desk: FAQ2 puts it at group level across all IMA desks.
- Reading "75% of the variation" as 75% of variance: a 75% ES ratio can leave 43.75% of the variance outside the reduced set.
- Forgetting the floor: a reduced set that drops hedges produces a ratio below 1, which is floored, so the capital ES overstates.
- Using different stress periods for the risk-class ES and the portfolio ES: MAR33.15(1) requires the same one.
- Updating the stress period without updating the reduced set and the mapping of omitted exposures (MAR33.7, MAR31.26 principle six).
- Putting factors with patched or proxied stress history into the reduced set: it must meet the MAR31.12 to MAR31.24 data standards.
- Weighting observations inside the stress window: MAR33.7 requires equal weights.
- Starting the history later than 2007 because data is thin: the horizon must span back to and include 2007.
- Assuming a short episode cannot win: a few weeks of extreme moves can fill the six-scenario tail of a 250-scenario window.

## Interview questions

> [!question]- frtb-stress-formula | Write the stress-calibrated expected shortfall and define its three inputs.
> $ES = ES_{R,S} \times \max(1, ES_{F,C}/ES_{R,C})$ (MAR33.6).
> $ES_{R,S}$ is the ES of the reduced set of risk factors over the 12-month stress period.
> $ES_{F,C}$ is the ES of the full set over the current 12 months, and $ES_{R,C}$ the ES of the reduced set over the current 12 months.
> Each is a liquidity-horizon-adjusted ES, and the ratio is floored at 1.

> [!question]- frtb-stress-why-indirect | Why does FRTB calibrate the stressed ES through a reduced set of risk factors instead of running the full model on the stress year?
> Because most current risk factors have no data in the stress period.
> MAR33.5(2) therefore prescribes an indirect approach: a reduced set "for which there is a sufficiently long history of observations" is run through the stress year and scaled by the current ratio of full to reduced ES.
> The US proposal of March 2026 also allows a direct approach with the full set, where a bank has the data.

> [!question]- frtb-stress-numeric-ratio | A bank has ES_R,S = 100, ES_F,C = 50 and ES_R,C = 40. What is the capital ES? What if ES_R,C were 55?
> $125$ in the first case: the ratio is $50/40 = 1.25$.
> In the second case the raw ratio is 0.909, which is floored at 1, so the ES is 100.
> Without the floor it would be 90.9, so the floor adds 10.0%.

> [!question]- frtb-stress-75-rule | State the 75% requirement on the reduced set precisely.
> The reduced set must explain at least 75% of the full ES model: the average of the ratio $ES_{R,C}/ES_{F,C}$ over the preceding 12-week period must be at least 75% (MAR33.5(2)(b) and FAQ3).
> It is measured at group level for all desks with IMA approval, not per desk (FAQ2).
> The set also needs supervisory approval and must meet the MAR31.12 to MAR31.24 data standards.

> [!question]- frtb-stress-avg-of-ratios | Two days have (ES_R,C, ES_F,C) of (90, 100) and (120, 200). Does the reduced set pass on those two days?
> Yes, exactly at the threshold: the average of the ratios is $(0.90 + 0.60)/2 = 75\%$.
> The ratio of the averages would be $210/300 = 70\%$ and would fail.
> MAR33.5 FAQ3 specifies the average of the ratios.

> [!question]- frtb-stress-variance-share | If the omitted risk factors are uncorrelated with the reduced set and P&L is Gaussian, what share of the variance can they carry while the reduced set still passes?
> Up to 43.75%.
> ES is proportional to volatility, so an ES ratio of 75% is a variance share of $0.75^2 = 56.25\%$ for the reduced set.
> "75% of the variation" is therefore weaker than 75% of variance.

> [!question]- frtb-stress-period-rules | What does MAR33.7 require of the stress period?
> It is the 12-month period, over an observation horizon that spans back to and includes 2007, in which the portfolio experiences the largest loss.
> Observations inside it are equally weighted.
> It is updated at least quarterly or on material changes in the portfolio's risk factors, and the reduced set is updated with it.

> [!question]- frtb-stress-33-7-vs-faq | MAR33.7 and the FAQ to MAR33.5 name different indicators for the stress-period search. What are they and when do they differ?
> MAR33.7 names the largest loss of the portfolio, read as the portfolio-wide $ES_{R,S}$; MAR33.5 FAQ1 says IMCC must be maximised.
> IMCC is half the portfolio ES plus half the sum of the standalone risk-class ES numbers.
> They differ when a period has large risk-class losses that offset inside the portfolio.
> On the note's hypothetical bank the first picks 2022-23 and the second 2008-09, and the IMCC is 23.5% higher on the second.

> [!question]- frtb-stress-eu-indicator | Which indicator does the EU rule use for the stress period, and how does it state the 75% test?
> Article 325bc(2)(c) CRR requires the period that maximises $PES_t^{RS}$, the unconstrained reduced-set measure, from an observation period starting at least on 1 January 2007.
> The 75% test is $\frac{1}{60}\sum_{k=0}^{59} PES^{RC}_{t-k}/PES^{FC}_{t-k} \ge 75\%$, an average of ratios over 60 business days.
> A bank that fails must notify its supervisor at once and repair the subset within two weeks, or move some desks to the standardised approach.

> [!question]- frtb-stress-same-period-classes | Can the constrained risk-class ES numbers use their own worst stress periods?
> No.
> MAR33.15(1): the stress period used for the risk-class level $ES_{R,S,i}$ should be the same as for the portfolio-wide $ES_{R,S}$.
> Each risk class has its own scaling ratio, but the bank has one stress period.

> [!question]- frtb-stress-ratio-assumption | Under what condition is the ratio scaling exact?
> When $ES_{F,S}/ES_{R,S} = ES_{F,C}/ES_{R,C}$: the omitted factors add the same proportion of risk in the stress period as they do today.
> In a Gaussian example with current volatilities 3 (reduced) and 4 (omitted) and a reduced set three times as volatile in stress, the estimate is exact if the omitted block also triples.
> It overstates by 38.7% if the omitted block rises only 1.5 times and understates by 31.6% if it rises five times.

> [!question]- frtb-stress-floor-asymmetry | What does the floor of 1 on the ratio do when the reduced set leaves out hedges?
> It overstates capital.
> If the omitted factors hedge the reduced set then $ES_{F,C} < ES_{R,C}$, the raw ratio is below 1 and the floor discards the benefit.
> With $ES_{F,C} = 40$, $ES_{R,C} = 60$ and $ES_{R,S} = 150$, the capital ES is 150 against a proportional 100, which is 50% higher.

> [!question]- frtb-stress-ratio-noise | How noisy is the ratio ES_F,C / ES_R,C when both are estimated on one year of overlapping 10-day data?
> In a seeded Gaussian experiment with a true ratio of 1.667, the estimate averages about 1.72 with a coefficient of variation of about 22%.
> That is more than the roughly 19% of $ES_{F,C}$ itself, so taking the quotient does not cancel the noise.
> In about 1% of histories the raw ratio falls below 1 and the floor binds.

> [!question]- frtb-stress-short-episode | Can a stress episode that lasts only a few weeks determine a 12-month stress period?
> Yes.
> A 250-scenario window has a 97.5% tail of 6.25 scenarios, so a few weeks of extreme 10-day moves can fill it.
> On the hypothetical bank an episode of under three months gives a best portfolio ES of 46,808 against 48,975 and 51,051 for two year-long episodes.

> [!question]- frtb-stress-search-grid | How many candidate windows does an exhaustive stress-period search have for a history from 2007 to late 2026, and does a coarser grid matter?
> About 4,900: the hypothetical calendar gives 5,143 overlapping 10-day scenarios and 4,894 windows of 250.
> Stepping by 21 scenarios leaves 234 windows and found 100.00% of the exhaustive maximum, and stepping by 63 found 99.96%, because adjacent windows overlap almost entirely.
> An exhaustive search on IMCC needs up to 21 partial ES runs per window, 102,774 in total.

> [!question]- frtb-stress-principle-six | What does modellability principle six say about data for the stressed ES?
> The data for $ES_{R,S}$ must reflect prices observed or quoted in the stress period and should be sourced directly from it where possible (MAR31.26).
> A bank must justify any difference from prices actually observed then, and where it cannot, it must omit the factor from the reduced set and still meet the 75% requirement.
> Exposures to omitted factors must be mapped to the most suitable reduced-set factor for the stressed calculation.

> [!question]- frtb-stress-svar-practice | Which stress periods did banks use for Basel 2.5 stressed VaR, and why does it matter for FRTB?
> Mostly 2008-2009.
> The ECB's TRIM report (April 2021) found that in most cases the sVaR period spanned 2008 and 2009, with five of 31 institutions using a different period for some entity.
> The EBA's 2025 benchmarking report found a clear preference for 2008-2009 over 2011, and lower sVaR dispersion in all six tabulated asset classes among banks on the same period, for example 32% against 18% for equity.
> FRTB keeps this source of dispersion and adds the reduced set and the choice of indicator.

> [!question]- frtb-stress-us-coverage | How does the US proposal of March 2026 differ from Basel on stress calibration?
> It allows a direct approach, with the full set of risk factors run through the stress period, as well as the indirect one.
> For the indirect approach it tests the reduced set with an out-of-sample $R^2$ measure over the preceding 60 business days instead of an average ratio.
> It leaves the definition of "largest loss" to the bank's supervisor-approved policies and asks for comment on it.

## Further reading

- Basel Committee on Banking Supervision, Basel Framework, chapter MAR33 (version effective 1 January 2023, last updated 5 June 2020), paragraphs MAR33.5 to MAR33.8 with FAQs, and MAR33.13 to MAR33.15, https://www.bis.org/committees/bcbs/basel-framework/standard/mar/33/inforce/2023-01-01/published/2020-06-05.
- Basel Framework, chapter MAR31, paragraph MAR31.26 (principle six), https://www.bis.org/committees/bcbs/basel-framework/standard/mar/31/inforce/2023-01-01/published/2020-03-27.
- Regulation (EU) No 575/2013, consolidated version of 1 January 2025, Article 325bc, http://publications.europa.eu/resource/celex/02013R0575-20250101.
- Office of the Comptroller of the Currency, Federal Reserve System and Federal Deposit Insurance Corporation, Regulatory Capital Rule, proposed rule, 91 FR 14952, 27 March 2026, section V.A.8.b, https://www.govinfo.gov/content/pkg/FR-2026-03-27/html/2026-05959.htm.
- Prudential Regulation Authority, CP9/26, *Basel 3.1: Adjustments to the internal model approach for market risk*, 19 June 2026, https://www.bankofengland.co.uk/prudential-regulation/publication/2026/june/basel-3-1-adjustments-to-the-internal-model-approach-for-market-risk-consultation-paper.
- European Banking Authority, *Results from the 2025 market risk benchmarking exercise, Part 1: IMA*, EBA/REP/2026/11, June 2026, section 4.2.5 and Table 8.
- European Central Bank, *Targeted Review of Internal Models: Project report*, April 2021, section 4.4, https://www.bankingsupervision.europa.eu/ecb/pub/pdf/ssm.trim_project_report~aa49bb624c.en.pdf.

## In this repo and The-Distinguished-Engineer

- [FRTB: Internal Model Approach - Expected Shortfall](../17-Regulatory-Capital-Basel-and-FRTB/10-FRTB-Internal-Model-Approach-ES.md) is the overview this note deepens.
- [IMA: Expected Shortfall and Liquidity Horizons](14-IMA-Expected-Shortfall-and-Liquidity-Horizons.md) covers the ES estimator and the cascade behind each of the three ES numbers.
- [Risk Factor Eligibility Test and Modellability Data](16-Risk-Factor-Eligibility-Test-and-Modellability-Data.md) covers the data standards the reduced set must meet.
- [NMRF Stress Scenario Capital](17-NMRF-Stress-Scenario-Capital.md) covers the separate stress periods used for non-modellable risk factors.
- [frtb_15_stress_calibration.py](code/frtb_15_stress_calibration.py) prints and asserts every number in this note.
- [frtb_engine/ima/stress.py](code/frtb_engine/ima/stress.py) is the engine module, tested by [test_ima_stress.py](code/frtb_engine/tests/test_ima_stress.py).
