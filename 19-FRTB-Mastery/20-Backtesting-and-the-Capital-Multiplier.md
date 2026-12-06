---
type: concept
track: [quant-risk, quant-dev]
tier: senior
status: solid
prereqs: [frtb-backtesting-and-pla-testing, frtb-internal-model-approach-es, var-and-expected-shortfall, ima-expected-shortfall-and-liquidity-horizons, pla-test-in-practice]
est_hours: 6
sources: [Basel Framework MAR32 Internal models approach backtesting and P&L attribution test requirements (version effective 1 January 2023) https://www.bis.org/committees/bcbs/basel-framework/standard/mar/32/inforce/2023-01-01/published/2020-03-27, Basel Framework MAR99 Guidance on use of the internal models approach (version effective 1 January 2023) https://www.bis.org/committees/bcbs/basel-framework/standard/mar/99/inforce/2023-01-01/published/2020-03-27, Basel Framework MAR33 Internal models approach capital requirements calculation (version effective 1 January 2023) https://www.bis.org/committees/bcbs/basel-framework/standard/mar/33/inforce/2023-01-01/published/2020-06-05, Basel Framework MAR30 Internal models approach general provisions https://www.bis.org/committees/bcbs/basel-framework/standard/mar/30/inforce/2023-01-01/published/2024-07-05, ECB Targeted Review of Internal Models project report (April 2021), ECB guide to internal models (February 2024) market risk chapter section 3, US agencies proposed rule Federal Register 27 March 2026 document 2026-05959 proposed sections 204 and 213, EBA final draft RTS on backtesting and P&L attribution requirements EBA/RTS/2020/02 (27 March 2020), Kupiec (1995) Techniques for verifying the accuracy of risk measurement models. Journal of Derivatives 3(2), Christoffersen (1998) Evaluating interval forecasts. International Economic Review 39(4)]
---

# Backtesting and the Capital Multiplier

Capital under the internal models approach is an expected shortfall, but the model is policed with a one-day value-at-risk.
The overview is [FRTB: Backtesting and P&L Attribution Testing](../17-Regulatory-Capital-Basel-and-FRTB/12-FRTB-Backtesting-and-PLA-Testing.md); this note derives the zones and the multiplier from the binomial, measures how much power the tests have, and works through exception handling.
Every number is printed and asserted by [frtb_20_backtesting.py](code/frtb_20_backtesting.py), which runs on `frtb_engine.ima.backtest`.
The desks and their P&L are hypothetical.

## TL;DR

- Backtesting compares a one-day VaR with the actual P&L (APL) and the hypothetical P&L (HPL) over 250 days; the count that matters is the greater of the two (MAR32.4, MAR32.5, MAR99.8).
- Bank-wide, at 99%: 0 to 4 exceptions is green, 5 to 9 amber, 10 or more red, and the count sets the multiplier $m_c$ from 1.50 to 2.00 on the averaged modellable capital (MAR32.9, MAR33.41, MAR33.42).
- The zones come from Binomial(250, 1%): amber starts where the cumulative probability first reaches 95% (95.88% at five) and red where it first reaches 99.99% (ten) (MAR99.17).
- An accurate model is amber or red 10.8% of the time, and its expected multiplier is 1.5253, 1.7% above the floor.
- Desk level: more than 12 exceptions at 99% or more than 30 at 97.5% in 12 months sends the desk to the standardised approach (MAR32.19); an accurate model does that with probability $1.94 \times 10^{-6}$.
- The two levels have very different power: a normal model that understates volatility by a factor of 1.2 fails the desk test 1.6% of the time but puts the bank in amber or red 78.8% of the time.

## Learning objectives

- State the bank-wide and desk-level tests, with the P&L definitions and the counting rules.
- Derive the zone boundaries and the type 1 and type 2 error rates from the binomial distribution.
- Reconstruct the multiplier table from the coverage-scaling argument of MAR99.21 and say where it departs from it.
- Quantify the power of the desk-level thresholds and compare it with the bank-wide traffic light.
- Apply the rules for missing data and for exceptions caused by non-modellable risk factors.
- Explain why exceptions cluster and what a two-sided test adds to the traffic light.

## Core concepts

### Why VaR, why one day

MAR99.3 gives the reason: comparing a liquidity-horizon risk measure with trading outcomes over the same horizon "would probably not be a meaningful exercise", because portfolios change materially over multi-day periods.
So "the backtesting framework described here involves the use of risk measures calibrated to a one-day holding period".
Expected shortfall is also awkward to backtest directly, since it is an average of losses beyond a quantile and a single day's outcome says little about it.
Every internal model engine therefore produces three one-day VaR series alongside its expected shortfall: 99% bank-wide, and 99% and 97.5% per desk.

### Two P&L series and one count

Backtesting compares VaR "against each of the actual P&L (APL) and hypothetical P&L (HPL) over the prior 12 months" (MAR32.4).

- HPL revalues yesterday's closing positions with today's market data; it "must not take into account intraday trading nor new or modified deals" (MAR32.25).
- APL is the actual daily P&L with fees and commissions removed (MAR32.26); it includes intraday trading and every market-risk valuation adjustment whatever its update frequency (MAR32.27).
- Both use the pricing models that produce the reported daily P&L (MAR32.29).

MAR99.5 to MAR99.8 explain why both are required.
HPL gives an "uncontaminated test" of the risk measure, since the VaR assumes a static portfolio.
APL "can uncover cases where the risk measures are not accurately capturing trading volatility in spite of being calculated with integrity".
Fee income is excluded because it has "annuity-like characteristics" and could mask a weak model.

The counting rule is the same at both levels.
An exception occurs when the actual or hypothetical loss of a day exceeds the VaR for that day.
"Exceptions for actual losses are counted separately from exceptions for hypothetical losses; the overall number of exceptions is the greater of these two amounts" (MAR32.5(1), MAR32.18(1)).
A day on which the P&L or the VaR "is not available or impossible to compute ... will count as an outlier" (MAR32.5(2), MAR32.18(2)).

The greater-of rule is not the union of the two sets of days.
A desk with exceptions on days 1 to 3 in HPL and days 4 to 6 in APL has 3 exceptions, not 6.

### The bank-wide test and the binomial behind it

The bank-wide model is backtested at the 99th percentile (MAR32.5), on a portfolio whose scope is "updated quarterly based on the results of the latest trading desk-level backtesting, risk factor eligibility test and PLA tests" (MAR32.7).
"Bank-wide" means the desks the bank has nominated as in scope for the model (MAR30.4 FAQ1).

If the model is accurate and days are independent, the exception count over 250 days is Binomial(250, 0.01), with mean 2.5.
The script reproduces every cumulative probability printed in MAR99.17 Table 2.

| Exceptions | Cumulative probability | Zone | Multiplier (MAR32.9 Table 1) |
| ---: | ---: | :--- | ---: |
| 0 | 8.11% | green | 1.50 |
| 1 | 28.58% | green | 1.50 |
| 2 | 54.32% | green | 1.50 |
| 3 | 75.81% | green | 1.50 |
| 4 | 89.22% | green | 1.50 |
| 5 | 95.88% | amber | 1.70 |
| 6 | 98.63% | amber | 1.76 |
| 7 | 99.60% | amber | 1.83 |
| 8 | 99.89% | amber | 1.88 |
| 9 | 99.97% | amber | 1.92 |
| 10 or more | 99.99% | red | 2.00 |

The boundaries are defined by rule, not by table.
"The backtesting amber zone begins at the point such that the probability of obtaining that number or fewer exceptions equals or exceeds 95%", and the red zone where it "equals or exceeds 99.99%" (MAR99.17).
For 250 observations that gives 5 and 10.
For other sample sizes the same rule gives (3, 7) for 125 observations, (9, 15) for 500 and (15, 24) for 1,000.

An accurate model is green 89.22% of the time, amber 10.76% and red 0.025%.
The type 1 error of the five-exception cut-off is therefore 10.8%, the figure MAR99.11 Table 1 prints.

The type 2 errors show why there are three zones and not one threshold.

| True coverage of the model | Probability it is still green (fewer than 5 exceptions) |
| ---: | ---: |
| 98% | 43.9% |
| 97% | 12.8% |
| 96% | 2.7% |
| 95% | 0.5% |

A model that covers only 98% of outcomes, with twice the intended exception rate, is green 43.9% of the time, and a 97% model avoids the red zone 77.9% of the time.
MAR99.15 draws the conclusion: "there is no threshold number of exceptions that yields both a low probability of erroneously rejecting an accurate model and a low probability of erroneously accepting all of the relevant inaccurate models".

### The multiplier

The capital formula of MAR33.41 multiplies the 60-day average of the modellable capital requirement by $m_c$:

$$C_A = \max\left(IMCC_{t-1} + SES_{t-1},\; m_c \cdot IMCC_{avg} + SES_{avg}\right).$$

"The multiplication factor $m_c$ is fixed at 1.5 unless it is set at a higher level by the supervisory authority to reflect the addition of a qualitative add-on and/or a backtesting add-on" (MAR33.42).
The backtesting "plus will range from 0 to 0.5 based on the outcome of the backtesting of the bank's daily VaR at the 99th percentile based on current observations on the full set of risk factors" (MAR33.42(2)).
MAR32.9 Table 1 states the multiplier including the base of 1.5, so the plus is the table value less 1.5.
The qualitative add-on reflects shortfalls against the qualitative standards of MAR30.5 to MAR30.16 and is added on top.
The header of Table 1 points to MAR33.44 for the qualitative add-on, but MAR33.44 is about quarterly updating; the add-on is described in MAR33.42.

MAR99.21 explains where the amber values come from: "the increase in the multiplication factor should be sufficient to return the model to a 99th percentile standard".
Five exceptions in 250 days imply 98% coverage, and for a normal distribution the 99th percentile is 1.1327 times the 98th (2.3263 over 2.0537), which MAR99.21 rounds to "approximately 1.14".
Applying the same scaling to the base of 1.5 for each amber count:

| Exceptions | Implied coverage | $1.5 \times z_{99\%} / z_{\text{coverage}}$ | Table value |
| ---: | ---: | ---: | ---: |
| 5 | 98.0% | 1.699 | 1.70 |
| 6 | 97.6% | 1.765 | 1.76 |
| 7 | 97.2% | 1.826 | 1.83 |
| 8 | 96.8% | 1.884 | 1.88 |
| 9 | 96.4% | 1.940 | 1.92 |

The normal scaling reproduces the table to two decimals for five to eight exceptions and gives 1.94 against 1.92 for nine.
The table is what binds; the reconstruction explains its shape.
MAR99.21 itself says the calculation needs "additional statistical assumptions that are not likely to hold in all cases" and that concern about fat tails influenced the increments.

The multiplier applies to $IMCC_{avg}$ only, not to SES or to the default risk charge.
On that term, five exceptions add 13.3%, nine add 28.0% and the red zone adds 33.3%.
Because an accurate model lands in amber 10.76% of the time, its expected multiplier is 1.5253, so the traffic light costs an accurate model 1.7% of the averaged IMCC term on average.

In the red zone "the supervisor will automatically increase the multiplication factor applicable to the bank's model or may disallow use of the model" (MAR32.15).
The multiplier and any qualitative add-on are bank-level numbers: one desk's poor VaR raises the capital of every modelled desk.

### The desk-level test

"At the trading desk level, backtesting must compare each desk's one-day VaR measure (calibrated to the most recent 12 months' data, equally weighted) at both the 97.5th percentile and the 99th percentile, using at least one year of current observations of the desk's one-day P&L" (MAR32.18).
"If any given trading desk experiences either more than 12 exceptions at the 99th percentile or 30 exceptions at the 97.5th percentile in the most recent 12-month period, the capital requirement for all of the positions in the trading desk must be determined using the standardised approach" (MAR32.19).

The expected counts for an accurate desk model are 2.5 at 99% and 6.25 at 97.5%.
The failing counts of 13 and 31 are exception rates of 5.2% and 12.4%, which are 5.2 and 4.96 times the nominal rates.
For an accurate model with independent days, the probability of 13 or more at 99% is $1.94 \times 10^{-6}$ and of 31 or more at 97.5% is $3.9 \times 10^{-13}$.
The desk test is not a test of accuracy.
It is a backstop against a model that is badly wrong.

How wrong?
The desk fails half the time when its true exception rate is 5.06% at 99% or 12.25% at 97.5%.
For normal P&L those rates correspond to a true volatility of 1.42 and 1.69 times the model's, so the 99% leg binds first unless the tails are unusual.

| Volatility understated by factor | True rate at 99% | Desk fails at 99% | Desk fails at 97.5% | Bank amber or red | Expected $m_c$ |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 1.0 | 1.00% | 0.0002% | 0.0000% | 10.8% | 1.525 |
| 1.2 | 2.63% | 1.59% | 0.0006% | 78.8% | 1.766 |
| 1.3 | 3.68% | 13.45% | 0.0558% | 95.4% | 1.895 |
| 1.5 | 6.05% | 74.97% | 8.21% | 99.9% | 1.993 |

The last two columns treat the whole bank as having the same understatement.
The comparison is the point: a 20% understatement of volatility almost never removes a desk, but it puts the bank in amber or red 78.8% of the time and lifts the expected multiplier to 1.766.
The multiplier is the instrument that responds to moderate model weakness; desk removal is reserved for gross failure.

A desk with default risk exposure has a two-stage approval: the market risk model must pass backtesting and PLA first, and only then may the desk apply to model default risk (MAR32.19 footnote 1).

### What the estimator does to the count

Basel does not prescribe the quantile estimator.
With a one-year, equally weighted historical simulation the common choice at 99% is the third worst of 250 scenarios.
By exchangeability, tomorrow's loss exceeds the third worst of the last 250 independent, identically distributed observations with probability $3/251 = 1.195\%$, not 1%.
The expected count is 2.99 a year instead of 2.5.
At 97.5% the seventh worst is exceeded with probability $7/251 = 2.789\%$, for 6.97 a year against 6.25.
The shift is small against a threshold of 12, but at bank level it moves probability from green to amber, so the estimator belongs in the model documentation.

### Exceptions that may be disregarded

Two routes exist, and both run through the supervisor.

First, non-modellable risk factors (MAR32.6).
An outlier may be disregarded if the bank shows that it relates to a non-modellable risk factor, "the capital requirement for that non-modellable risk factor exceeds the actual or hypothetical loss for that day", and the supervisor is notified and does not object.
The bank must document the history of the risk factor's moves and evidence that it caused the loss.
FAQ1 confirms the treatment at desk level and settles two details.
The capital must be compared with the full loss, not with the excess over VaR: for a desk P&L of -1.5 million and a VaR of 1 million, a desk-level NMRF requirement of 0.8 million "would not be sufficient", although 0.8 exceeds the excess of 0.5.
And the bank "must be able to calculate a non-modellable risk factor capital requirement for the specific desk and not only for the respective risk factor across all desks".

Second, systemic events (MAR32.45).
During "significant cross-border financial market stress affecting several banks" or "a major regime shift", supervisors may let desks stay on the model while requiring the model to adapt, but "only ... under the most extraordinary, systemic circumstances".

Everything else counts.
"A bank must also document all of the exceptions generated from its ongoing backtesting programme, including an explanation for each exception" (MAR32.12).

### Independence, clustering and other tests

The binomial derivation assumes independent days.
Real exceptions cluster, because a one-year equally weighted window adapts slowly when volatility rises: Example 3 shows 7 of a desk's 9 hypothetical exceptions falling in the 100 days after a volatility shift.
Clustering means the true distribution of the count has a fatter right tail than the binomial, so both the amber zone and the desk threshold are reached more often than the table suggests, mostly in stress.
Volatility scaling is the usual remedy, and it is restricted: scaling "that results in a shorter observation period being used is not allowed", and scaling up to reflect a recent stress period needs "ex ante notification ... to the supervisor" (MAR32.18 FAQ1).

MAR32.13 allows more: "A bank may also implement backtesting for confidence intervals other than the 99th percentile, or may perform other statistical tests not set out in this standard".
Two standard additions are worth knowing.

- Kupiec's proportion-of-failures test compares the observed rate with the nominal rate by a likelihood ratio, $LR = -2\ln\left[(1-p)^{n-x}p^{x} / ((1-x/n)^{n-x}(x/n)^{x})\right]$, asymptotically chi-squared with one degree of freedom.
  On 250 days at 99% it does not reject for 1 to 6 exceptions at the 5% level (critical value 3.841) and rejects zero exceptions, with a p-value of 0.025.
  The traffic light never penalises a model for being too conservative; a two-sided test does.
- Christoffersen's test adds a check that exceptions are independent of each other, which targets the clustering described above.

### How it is implemented

- Daily: three VaR numbers per level, APL and HPL per desk and for the in-scope aggregate, stored with the exception flag and its cause.
- Each exception is analysed at portfolio and sub-portfolio level and explained (MAR32.12).
- Quarterly: the desk classification and the scope of the bank-wide portfolio are refreshed (MAR32.7, MAR33.44), and the multiplier applies to the capital calculation that follows.

In the engine, `backtest.exception_days` lists the exception days and `backtest.count_exceptions` and `backtest.backtest_exceptions` count them, with a `disregard` argument for days set aside under MAR32.6.
`backtest.desk_backtest` applies MAR32.19, `backtest.bankwide_zone` and `backtest.multiplication_factor` the table, and `backtest.zone_boundaries` the MAR99.17 rule for any sample size.
`backtest.type_1_error`, `backtest.type_2_error`, `backtest.coverage_scaling_multiplier`, `backtest.expected_multiplier` and `backtest.kupiec_pof` are the statistical helpers used in this note.

### Supervisory findings

The ECB's Targeted Review of Internal Models (project report, April 2021) covered all 31 significant institutions with market risk models and recorded 159 findings on regulatory backtesting, the second largest topic after VaR methodology.
Its summary is a checklist of what goes wrong in practice.

- Period and business days: no clear definition of business and non-business days, trading on local holidays without the days entering P&L or VaR, missing P&L for specific dates, and backtesting "not performed on exactly 250 business days".
- Actual P&L: fees, commissions and net interest income not clearly defined or not excluded; fair value adjustments undocumented, wrong or not reflected; incorrect treatment of credit and debit valuation adjustments; inconsistent treatment of theta.
- Hypothetical P&L: "insufficient alignment of pricing functions, market data and parametrisation between the economic P&L and the hypothetical P&L".

The same review harmonised qualitative increases of the multiplier across the 30 institutions in its second decision, using the number and severity of unremediated findings as inputs; the average increase was 0.63 on a base of 3 for VaR.
That was under the Basel 2.5 rules, but it shows how the qualitative add-on of MAR33.42 is set in practice: from findings, not from statistics.
The ECB guide to internal models (February 2024) expects each overshooting to be notified within five working days under the current CRR and analysed at portfolio and sub-portfolio level.

### Jurisdictional differences

- European Union: the EBA's technical standards (EBA/RTS/2020/02, adopted as Delegated Regulation (EU) 2022/2059) specify the elements of actual and hypothetical changes in portfolio value; the 2024 review (EBA/RTS/2024/18) left the backtesting provisions unchanged.
  The 2026 relief regulation suspends the consequences of the PLA test until the end of 2029 but not those of backtesting.
- United States: the proposal of 27 March 2026 keeps the 1.5 to 2 multiplier on the 60-day average and desk-level limits at 99% and 97.5%.
  Its preamble describes a desk as ineligible with "12 or more" exceptions at 99% or "30 or more" at 97.5%, while the proposed rule text says "more than 12" and "30", as Basel does; the rule text governs if finalised unchanged.
  It counts APL and HPL separately at each percentile, prorates the allowable exceptions for a desk with fewer than 250 days of data, lets exceptions on official holidays be disregarded, and with approval allows an NMRF-related exception to be disregarded when the attributed stressed expected shortfall "exceeds the difference between" the VaR and the loss, a lighter condition than the Basel FAQ's comparison with the full loss.
  Its hypothetical P&L excludes time effects.
- United Kingdom: PRA CP9/26 changes the PLA monitoring period, the eligibility test and the NMRF framework; it proposes no change to the backtesting thresholds.

## Worked examples

### Example 1: reading a bank-wide result

A bank's in-scope portfolio shows 6 exceptions against APL and 4 against HPL over the last 250 days.
The overall count is $\max(6, 4) = 6$.
That is the amber zone with $m_c = 1.76$.
If the supervisor has also imposed a qualitative add-on of 0.20, $m_c = 1.96$.
Under the binomial, six or more exceptions occur with probability $1 - 95.88\% = 4.12\%$ for an accurate model.
The Kupiec statistic for 6 in 250 is 3.56 with a p-value of 0.059: not rejected at 5%, yet already charged a 17.3% uplift on the averaged IMCC term ($1.76/1.50$).
The difference is deliberate: the traffic light acts on weak evidence, in proportion.

### Example 2: three desks

Each hypothetical desk has 500 days of P&L in USD thousand: 250 days to calibrate, then 250 days of backtesting against a rolling one-year historical VaR built from HPL.

| Desk | 99%: HPL, APL | 97.5%: HPL, APL | Counts used | Outcome |
| :--- | :--- | :--- | :--- | :--- |
| A, stable, HPL volatility 1,000, intraday P&L volatility 150 | 3, 2 | 6, 6 | 3 and 6 | passes |
| B, the same HPL, intraday P&L volatility 900 | 3, 13 | 6, 15 | 13 and 15 | fails |
| C, volatility 2.6 times higher for the last 100 days | 9, 11 | 16, 18 | 11 and 18 | passes |

Desks A and B have the same static-position P&L and the same VaR.
Desk B trades actively intraday, so its APL is 1.345 times as volatile as the HPL its VaR was calibrated on, which implies an expected APL exception rate of 4.19% at 99%.
Thirteen APL exceptions take it over the limit of 12 while its hypothetical backtest is clean.
The model is not wrong about the positions it sees; the VaR does not describe how the desk makes and loses money.

If three days of APL are missing for desk A, those days count as exceptions: its APL count rises from 2 to 5 and overtakes the HPL count, so the desk reports 5 instead of 3.
Data gaps consume the exception budget one for one.

### Example 3: clustering after a regime shift

Desk C's volatility rises 2.6 times on day 150 of the 250-day backtest.
Seven of its nine hypothetical exceptions at 99% fall in the 100 days after the shift, and four of those in the first 20 days.
The one-year window needs months to absorb the new regime, during which the VaR is too low every day.
The desk survives with 11, one below the limit, and a bank made of such desks would be deep in the red zone.
This is the mechanism behind the well-known pattern of exceptions arriving together across banks in a stress, and the reason MAR32.45 exists.

### Example 4: an exception caused by a non-modellable risk factor

A desk has 13 exceptions at 99%, one more than the limit.
On one of those days the loss of 3.0, against a VaR of 2.0, was driven by a move in a non-modellable basis for which the desk-level stress scenario capital is 3.4.
Since 3.4 exceeds the full loss of 3.0, the bank may ask for the day to be disregarded, with the history of the basis and evidence that it caused the loss.
If the supervisor does not object, the count is 12 and the desk stays on the model.
Had the desk-level NMRF capital been 2.5, above the excess of 1.0 over VaR but below the loss, the exception would stand, as in the FAQ's 1.5, 1.0 and 0.8 example.

### Example 5: what the multiplier costs an accurate model

For an accurate model the multiplier is 1.50 with probability 89.22%, between 1.70 and 1.92 with probability 10.76% and 2.00 with probability 0.025%.
Weighting the table by the binomial probabilities gives an expected multiplier of 1.5253.
A bank whose averaged IMCC term is 100 before the multiplier therefore expects $152.53$ against $150$ if the model is exactly right.
If the model understates volatility by a factor of 1.2 the expected multiplier is 1.766, an expected 17.7% above the floor, even though the desk-level test would remove a desk only 1.59% of the time.

## Pitfalls

- Counting the union of APL and HPL exception days: the rule is the greater of the two separate counts.
- Treating a missing P&L or VaR as a non-event: it is an exception.
- Reading the desk thresholds as "13 and 31 exceptions allowed": the desk fails at more than 12 or more than 30, so 12 and 30 pass.
- Thinking the desk test checks accuracy: an accurate model fails it with probability of order $10^{-6}$, and a model with volatility understated by 20% fails it 1.6% of the time.
- Forgetting that the bank-wide multiplier responds much earlier than the desk test, and that it applies to every modelled desk.
- Applying the multiplier to SES or the default risk charge: it scales the averaged IMCC only.
- Comparing NMRF capital with the excess over VaR when asking to disregard an exception: the Basel FAQ requires it to exceed the full loss, at desk level.
- Assuming independence: exceptions cluster after volatility shifts, so the binomial understates the chance of many exceptions.
- Leaving intraday trading out of the diagnosis: an APL-only failure points to trading activity or valuation adjustments, not to the risk factor model.
- Ignoring the quantile estimator: the third worst of 250 is exceeded 1.195% of the time out of sample.
- Reading zero exceptions as a good result: it has a probability of 8.1% for an accurate model, and a two-sided test rejects it at 5%.

## Interview questions

> [!question]- frtb-bt-apl-hpl-count-rule | A desk has 9 exceptions against APL and 5 against HPL at 99%. How many exceptions does it have?
> $9$.
> Exceptions for actual and hypothetical losses are counted separately and the overall number is the greater of the two (MAR32.18(1), MAR99.8).
> It is not the union of the exception days.

> [!question]- frtb-bt-why-var-not-es | Capital is a 97.5% expected shortfall over liquidity horizons. Why is backtesting done on one-day VaR?
> Because multi-day risk measures cannot be compared with outcomes of a portfolio that changes during the period (MAR99.3), and a one-day measure can be compared with a one-day P&L on static positions.
> ES is also an average beyond a quantile, so one day's outcome carries little information about it.
> Banks therefore produce one-day VaR at 99% bank-wide and at 99% and 97.5% per desk.

> [!question]- frtb-bt-zone-derivation | Derive the amber and red boundaries of the bank-wide traffic light.
> For an accurate model the count over 250 independent days is Binomial(250, 1%).
> Amber starts at the smallest count whose cumulative probability is at least 95%: 89.22% at four, 95.88% at five, so five.
> Red starts where it is at least 99.99%: ten.
> MAR99.17 states the rule so that boundaries for other sample sizes can be computed.

> [!question]- frtb-bt-other-sample-sizes | What are the amber and red boundaries for 500 observations?
> Amber from 9 and red from 15.
> Apply the MAR99.17 rule to Binomial(500, 1%): the first count with cumulative probability at least 95% and at least 99.99%.
> For 125 observations the boundaries are 3 and 7, and for 1,000 they are 15 and 24.

> [!question]- frtb-bt-type-1-error | How often is an accurate model placed in the amber or red zone?
> 10.8% of the time: 10.76% amber and 0.025% red.
> It is $1 - P(X \le 4) = 1 - 89.22\%$ for Binomial(250, 1%).

> [!question]- frtb-bt-type-2-error | A model's true coverage is 98% instead of 99%. How likely is it to be green?
> 43.9%.
> It is $P(X \le 4)$ for Binomial(250, 2%).
> For 97% coverage the figure is 12.8%, which is why MAR99.15 says no single threshold controls both errors.

> [!question]- frtb-bt-multiplier-table | State the multiplier for 4, 5, 9 and 10 bank-wide exceptions and what it multiplies.
> 1.50, 1.70, 1.92 and 2.00.
> It multiplies the 60-day average of the modellable capital requirement, $IMCC_{avg}$, in $C_A = \max(IMCC_{t-1} + SES_{t-1},\ m_c \cdot IMCC_{avg} + SES_{avg})$ (MAR33.41).
> SES and the default risk charge are not multiplied.

> [!question]- frtb-bt-multiplier-logic | Where does the value 1.70 for five exceptions come from?
> From scaling the model back to 99% coverage (MAR99.21).
> Five exceptions in 250 imply 98% coverage, and for a normal distribution the 99th percentile is 1.1327 times the 98th.
> $1.5 \times 1.1327 = 1.699$.
> The same calculation gives 1.765, 1.826 and 1.884 for six to eight exceptions, matching the table, and 1.940 for nine where the table says 1.92.

> [!question]- frtb-bt-expected-multiplier | What multiplier should an accurate model expect on average?
> About 1.5253, 1.7% above 1.5.
> Weight the table by the Binomial(250, 1%) probabilities: 89.22% at 1.50, 10.76% spread over 1.70 to 1.92, and 0.025% at 2.00.

> [!question]- frtb-bt-desk-thresholds | State the desk-level backtesting requirement and the probability that an accurate model fails it.
> More than 12 exceptions at 99% or more than 30 at 97.5% in the most recent 12 months moves the desk to the standardised approach (MAR32.19).
> For an accurate model with independent days, 13 or more at 99% has probability $1.94 \times 10^{-6}$ and 31 or more at 97.5% has probability $3.9 \times 10^{-13}$.
> The expected counts are 2.5 and 6.25.

> [!question]- frtb-bt-desk-test-power | By how much must a desk's VaR understate volatility before the desk-level test fails half the time, for normal P&L?
> By a factor of about 1.42 at 99% and 1.69 at 97.5%.
> The desk fails half the time when its true exception rate is 5.06% at 99% or 12.25% at 97.5%, and the factor is the ratio of the normal quantiles at the nominal and true rates.
> The 99% leg binds first.

> [!question]- frtb-bt-bank-versus-desk-power | A model understates volatility by a factor of 1.2 everywhere. What happens at desk level and at bank level?
> The true exception rate at 99% is 2.63%.
> A desk fails the 12-exception limit only 1.59% of the time, but the bank-wide count is 5 or more 78.8% of the time and the expected multiplier is 1.766.
> The multiplier is the mechanism that reacts to moderate model weakness.

> [!question]- frtb-bt-missing-data | A desk's APL is unavailable for three days in the window. How are those days treated?
> Each counts as an exception (MAR32.18(2)).
> In the note's example the APL count rises from 2 to 5 and overtakes the HPL count of 3, so the desk reports 5.

> [!question]- frtb-bt-nmrf-disregard | A desk loses 1.5 on a day when its VaR is 1.0, because of a non-modellable risk factor with desk-level capital of 0.8. Can the exception be disregarded?
> No.
> MAR32.6 requires the NMRF capital requirement to exceed the actual or hypothetical loss for the day, and FAQ1 confirms that this means the full loss of 1.5, not the excess of 0.5 over VaR.
> The capital must be calculated for the specific desk, the supervisor must be notified and not object, and the bank must evidence that the factor caused the loss.

> [!question]- frtb-bt-apl-only-failure | A desk passes backtesting against HPL and fails against APL. What does that tell you?
> The risk model describes the static positions adequately, but the desk's actual P&L is more volatile than its hypothetical P&L.
> The usual causes are intraday trading and valuation adjustments that are in the APL and not in the HPL.
> In the note's example an intraday P&L volatility of 900 on an HPL volatility of 1,000 makes the APL 1.345 times as volatile and produces 13 exceptions against 3.

> [!question]- frtb-bt-clustering | Why do backtesting exceptions cluster, and why does it matter for the zones?
> A one-year equally weighted VaR adapts slowly to a rise in volatility, so the VaR is too low on many consecutive days.
> In the note's example 7 of 9 exceptions fall in the 100 days after a volatility shift.
> The zones assume independent days, so clustering makes high counts more likely than the binomial says, mostly in stress.

> [!question]- frtb-bt-estimator-bias | A bank uses the third worst of 250 historical scenarios as its 99% VaR. What is the expected number of exceptions per year for independent, identically distributed P&L?
> About 2.99, not 2.5.
> By exchangeability the next observation exceeds the third worst of the previous 250 with probability $3/251 = 1.195\%$.
> At 97.5% the seventh worst gives $7/251 = 2.789\%$, or 6.97 a year against 6.25.

> [!question]- frtb-bt-kupiec | What does Kupiec's test add to the traffic light, and what does it say about zero exceptions in 250 days at 99%?
> It is a two-sided likelihood ratio test of the exception rate, so it also rejects models with too few exceptions.
> On 250 days at 99% it does not reject for 1 to 6 exceptions at the 5% level and rejects zero exceptions with a p-value of 0.025.
> The Basel traffic light treats zero as the best possible outcome.

> [!question]- frtb-bt-qualitative-add-on | Besides backtesting, what else can raise the multiplier?
> A qualitative add-on set by the supervisor (MAR33.42), reflecting shortfalls against the qualitative standards of MAR30.5 to MAR30.16.
> It is added to the backtesting-dependent value of MAR32.9 Table 1.
> In the ECB's TRIM the qualitative increases under the previous rules were derived from the number and severity of unremediated findings.

> [!question]- frtb-bt-us-proposal-differences | Name two ways the March 2026 US proposal treats desk-level backtesting differently from the Basel text.
> It prorates the allowable exceptions for a desk with fewer than 250 days of data and lets exceptions on official holidays be disregarded.
> With approval it also lets an NMRF-related exception be disregarded when the attributed stressed expected shortfall exceeds the difference between the VaR and the loss, where the Basel FAQ compares with the full loss.
> Its preamble says "12 or more" and "30 or more" exceptions while its rule text says "more than 12" and "30".

## Further reading

- Basel Committee on Banking Supervision, Basel Framework, chapter MAR32, paragraphs MAR32.1 to MAR32.19 and MAR32.45, https://www.bis.org/committees/bcbs/basel-framework/standard/mar/32/inforce/2023-01-01/published/2020-03-27.
- Basel Framework, chapter MAR99, paragraphs MAR99.1 to MAR99.21, https://www.bis.org/committees/bcbs/basel-framework/standard/mar/99/inforce/2023-01-01/published/2020-03-27.
- Basel Framework, chapter MAR33, paragraphs MAR33.41 to MAR33.44, https://www.bis.org/committees/bcbs/basel-framework/standard/mar/33/inforce/2023-01-01/published/2020-06-05.
- European Central Bank, *Targeted Review of Internal Models: project report*, April 2021, section 4.4 and the market risk multiplier example in section 5.
- European Central Bank, *ECB guide to internal models*, February 2024, market risk chapter, section 3 on regulatory back-testing.
- Office of the Comptroller of the Currency, Federal Reserve Board and FDIC, proposed rule, *Federal Register* volume 91, 27 March 2026, document 2026-05959, sections V.A.8.d and V.A.8.f and proposed sections 204(g) and 213(b).
- Kupiec, "Techniques for verifying the accuracy of risk measurement models", *Journal of Derivatives* 3(2), 1995.
- Christoffersen, "Evaluating interval forecasts", *International Economic Review* 39(4), 1998.

## In this repo and The-Distinguished-Engineer

- [FRTB: Backtesting and P&L Attribution Testing](../17-Regulatory-Capital-Basel-and-FRTB/12-FRTB-Backtesting-and-PLA-Testing.md) is the overview this note deepens.
- [The PLA Test in Practice](19-PLA-Test-in-Practice.md) covers the other desk-level test and the HPL definition in detail.
- [IMA Capital Aggregation and the SA Floor](21-IMA-Capital-Aggregation-and-SA-Floor.md) shows the multiplier inside the capital formula.
- [IMA: Expected Shortfall and Liquidity Horizons](14-IMA-Expected-Shortfall-and-Liquidity-Horizons.md) covers the risk measure being policed.
- [VaR and Expected Shortfall](../11-Risk-and-Trading/03-VaR-and-Expected-Shortfall.md) for the risk-measure foundations.
- [frtb_20_backtesting.py](code/frtb_20_backtesting.py) prints and asserts every number in this note.
- [frtb_engine/ima/backtest.py](code/frtb_engine/ima/backtest.py) is the engine module, tested by [test_ima_backtest.py](code/frtb_engine/tests/test_ima_backtest.py) and [test_ima_backtest_statistics.py](code/frtb_engine/tests/test_ima_backtest_statistics.py).
