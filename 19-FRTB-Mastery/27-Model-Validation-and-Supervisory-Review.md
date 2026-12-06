---
type: concept
track: [quant-risk, quant-dev]
tier: senior
status: solid
prereqs: [frtb-backtesting-and-pla-testing, frtb-internal-model-approach-es, var-and-expected-shortfall, trading-desks-and-model-approval, sensitivity-definitions-and-crif, ima-expected-shortfall-and-liquidity-horizons]
est_hours: 6
sources: [Basel Framework MAR21 MAR30 MAR32 MAR33 MAR99 (versions effective 1 January 2023 read on bis.org on 4 December 2026), ECB guide to internal models (June 2026) Market risk CRR3 chapter sections 3 and 4, ECB Targeted Review of Internal Models project report (April 2021) sections 4.4.1 and 4.4.2, EBA final draft RTS on the assessment methodology for the FRTB internal model approach EBA/RTS/2023/05 and press release (21 November 2023), PRA SS1/23 Model risk management principles for banks (effective 17 May 2024), Federal Reserve SR 26-2 Revised Guidance on Model Risk Management (17 April 2026), Kupiec (1995) Techniques for verifying the accuracy of risk measurement models Journal of Derivatives 3(2), Christoffersen (1998) Evaluating interval forecasts International Economic Review 39(4)]
---

# Model Validation and Supervisory Review

## TL;DR

- Basel requires a validation unit separate from model development that validates every IMA model initially, after significant changes and at least annually, and that validation must include PLA and backtesting, tests of assumptions, an assessment of the HPL methodology and hypothetical portfolios (MAR30.8, MAR30.17).
- Regulatory backtesting is a coarse pass or fail; validation adds statistical tests with power: Kupiec rejects 7 exceptions in 250 days at 99% (p = 0.0190), Christoffersen catches clustering that counting misses, and PIT p-values test the whole forecast distribution.
- The ECB expects, as best practice, Kupiec and Christoffersen tests, a uniformity test of PIT p-values, an ES/VaR ratio check against a 0.9 threshold, a direct ES backtest and a split of results into modellable and non-modellable risk factors at bank level, with Kupiec, Christoffersen and PIT uniformity also applied to each IMA desk (guide, June 2026, paragraph 76).
- SA sensitivities are not an approved model but they are the fallback, the benchmark and the floor input, they must come from the independent risk control unit's pricing models (MAR21.17), and an independent challenger can verify the aggregation.
- Supervisors find the same weaknesses repeatedly: the ECB's TRIM recorded over 900 market risk findings in 31 banks, most on VaR methodology (240), regulatory backtesting (159) and IMA scope (152), with P&L definitions the most common backtesting failure.

## Learning objectives

- State what an FRTB model validation must cover and who must perform it.
- Run and interpret Kupiec, Christoffersen and PIT-uniformity tests, and know their power and their blind spots.
- Reproduce and question the ECB's ES/VaR ratio threshold.
- Design the validation of SA sensitivities and of an FRTB engine.
- Describe how EU, UK and US supervisors review models and what they typically find.

## Core concepts

### What the standard requires

| Requirement | Content | Paragraph |
| :--- | :--- | :--- |
| Independence | A distinct unit, separate from the one that designs and implements the models, performs initial and ongoing validation of all IMA models, at least annually | MAR30.8 |
| Scope of validation | Conceptual soundness and all material risks; at development, after significant changes and periodically, especially after structural market or portfolio changes | MAR30.17 |
| Mandatory content | PLA and backtesting; tests that assumptions do not underestimate risk (for example normality, pricing models); assessment of the HPL methodology; hypothetical portfolios testing structural features, proxies, basis risk and concentration | MAR30.17(1) to (3) |
| Independent review | Internal audit or external auditor reviews the whole system annually, including data, pricing model approval, volatility and correlation assumptions, valuation and risk transformation, backtesting and PLA, and the alignment of the capital and internal models | MAR30.16 |
| External validation | Auditors or supervisors confirm internal validation works, formulas and pricing are validated by a unit independent of trading, the model structure fits the business, and backtesting and PLA results and inputs are available | MAR30.18 |
| Change control | Prior supervisory approval of significant model changes | MAR30.14 |
| PLA data | RTPL input data may be aligned to HPL data only for documented, justified differences in provider, snapshot or input-data transformation, while each engine retains its own valuation methodology; HPL may never be aligned to RTPL, and residual operational noise may not be adjusted away | MAR32.30 to MAR32.33 |

### FRTB-specific validation areas

- Expected shortfall: the historical window and weighting, the liquidity-horizon cascade, the stress period search and the 75% explanatory power of the reduced risk factor set (notes [14](14-IMA-Expected-Shortfall-and-Liquidity-Horizons.md) and [15](15-Stressed-Calibration-and-Reduced-Risk-Factor-Set.md)).
- Risk factor eligibility: evidence that real prices are real, the bucketing, and that the RFET count is per risk factor as modelled ([note 16](16-Risk-Factor-Eligibility-Test-and-Modellability-Data.md)).
- NMRF: that the stress scenario reaches the required severity and that the aggregation follows MAR33.17 ([note 17](17-NMRF-Stress-Scenario-Capital.md)).
- PLA: that HPL, RTPL and APL definitions match MAR10.31 to MAR10.33 and MAR32.22 to MAR32.29, and that any RTPL data alignment meets MAR32.30 to MAR32.33 ([note 19](19-PLA-Test-in-Practice.md)).
- Default risk model: PD and LGD sources, the two-factor structure, the 99.9% one-year horizon and constant positions ([note 18](18-IMA-Default-Risk-Charge-Model.md)).
- Pricing models: the same models drive HPL, sensitivities and the ES revaluation, or the differences are measured; MAR30.10 calls for the capital and internal risk models to cover the same risk factors and use similar valuation models where both use them.

### Statistical tests on exceptions

With $x$ exceptions in $n$ days at coverage $1-p$:

$$
\text{LR}_{\text{POF}} = -2\ln\frac{(1-p)^{n-x}p^{x}}{(1-\hat p)^{n-x}\hat p^{x}}, \quad \hat p = x/n, \qquad \text{LR}_{\text{POF}} \sim \chi^2_1 \text{ under } H_0 \quad \text{(Kupiec 1995)}
$$

Kupiec's test is two-sided: too few exceptions also reject, because a model that never breaks is too conservative or not measuring the right P&L.
Christoffersen (1998) tests whether exceptions cluster with a two-state Markov chain:

$$
\text{LR}_{\text{ind}} = -2\ln\frac{(1-\pi)^{n_{00}+n_{10}}\pi^{n_{01}+n_{11}}}{(1-\pi_{01})^{n_{00}}\pi_{01}^{n_{01}}(1-\pi_{11})^{n_{10}}\pi_{11}^{n_{11}}} \sim \chi^2_1,
$$

with $\pi_{ij}$ the probability of state $j$ after state $i$; the sum with the Kupiec statistic is the conditional coverage test, $\chi^2_2$.
Clustering means the model reacts too slowly to volatility, which matters for FRTB because capital uses 60-day averages.

### PIT p-values and uniformity

If the model's forecast distribution is right, the realised P&L's place in it, $p_t = F_t(\text{P\&L}_t)$, is uniform on $[0, 1]$.
For a historical simulation the ECB specifies $p(x)$ by linear interpolation between $p_k = k/(n+1)$ at the sorted scenario P&Ls and logistic tails beyond them, $p(x) = a^{x/x_1}/(1 + a^{x/x_1})$ with $a = p_1/(1-p_1)$ below the worst scenario and the mirror image above the best (guide, footnote 17).
The tails only behave when the worst scenario is a loss and the best a gain; the engine raises an error otherwise.
Uniformity can be tested with the Kolmogorov-Smirnov distance, whose asymptotic 5% critical value for 250 points is $1.358/\sqrt{250} = 0.0859$.
The KS distance weighs the whole distribution, so it can miss a tail problem that exception counts see at once, as Example 3 shows.

### The ECB's internal validation expectations (guide, June 2026, section 4)

- At least annual validation, the whole cycle no longer than one year, findings sent to the management body, and remediation tracked (paragraphs 70 to 73).
- Internal backtesting at least for every portfolio with its own VaR or ES limit, ideally daily, with the same P&L definitions as regulatory backtesting (paragraphs 74 and 75).
- Best-practice tests for the top of the house: (a) Kupiec and Christoffersen, (b) uniformity of PIT p-values of APL and HPL, (c) the ratio of 97.5% ES to 99% VaR averaged over 250 days and over the latest quarter, not below 0.9, (d) a direct ES backtest of the bank's choice, (e) the split of backtesting results between modellable and non-modellable risk factors; (a) and (b) also for every IMA desk (paragraph 76).
- On request: one, preferably three, years of economic, hypothetical and actual P&L, ES and VaR series; overshooting dates with causes; the loss overshooting ratio $(-\text{P\&L} - \text{VaR})/\text{VaR}$; and the PIT p-values (paragraph 77).
- A policy for hypothetical portfolios covering their definition, analysis and reporting, designed around the bank's business and not limited to EBA or Basel benchmarking portfolios (paragraphs 78 to 85 and footnote 20).

### The 0.9 ES/VaR threshold

For a normal P&L the population ratio $\text{ES}_{97.5\%}/\text{VaR}_{99\%}$ is $\phi(z_{0.975})/(0.025\,z_{0.99}) = 1.0049$, which is why the Committee chose 97.5% ES as the counterpart of 99% VaR; for a Student $t$ with 5 degrees of freedom it is 1.0466.
Footnote 19 of the guide says the 0.9 threshold is the one-sided lower 95% confidence bound assuming $t_5$ P&L and 250 scenarios, averaged over 250 days.
Simulating one day's estimate from 250 $t_5$ scenarios gives a 5% quantile of about 0.900, which reproduces the threshold.
The lower bound for an average of daily ratios depends on their joint distribution, including the overlap between historical scenario windows.
The single-day simulation checks the scale of the threshold.
A ratio persistently below 0.9 warrants investigation of the scenario distribution and the model's tail estimates.

### Validating SA sensitivities and the engine

The SA has no model approval, but it is the fallback for failing desks, the benchmark in MAR11.8, the all-desk comparator for the PLA surcharge cap in MAR33.43 and the output floor input, and the supervisor can demand it at any time (MAR20.3).
Its inputs come from the bank's own pricing models used by the independent risk control unit (MAR21.17) within a CAP50 prudent valuation framework (MAR21.18), and an alternative formulation of a sensitivity is acceptable only if the bank shows it is very close to the prescribed one (FAQ1 to MAR21.16).
A practical control set:

- Sensitivity checks: bump against analytic or adjoint deltas with the gap explained by the convexity term ([note 04](04-Sensitivity-Definitions-and-CRIF.md)), sign conventions, tenor mapping, and the same delta in the delta and curvature charges (FAQ1 to MAR21.5).
- Parameter checks: every table in the engine typed from MAR21 and tested (the section's engine tests do this, and found that the published GIRR, some CSR and equity correlation matrices are not positive semidefinite).
- Challenger calculation: an independent re-implementation of the aggregation on a sample of buckets, run every reporting cycle.
- Reconciliation: CRIF row counts and totals from source systems to the engine, and capital movements explained by position, market and parameter changes.

### Supervisory review

- EU: the ECB's TRIM (report of April 2021, models under the pre-FRTB rules) reviewed all 31 significant institutions with internal market risk models; 17 of the investigations also covered IRC models.
  It produced more than 900 findings, about 29 per investigation, rated 26% F1, 48% F2, 23% F3 and 3% F4 by increasing severity, with about 60% of market risk investigations producing at least one high-severity finding on VaR and sVaR methodology (TRIM report, executive summary and section 4.4.2).
  For FRTB the EBA's final draft RTS on the assessment methodology, under CRR Article 325az(8)(b), sets the techniques supervisors must apply to governance, the ES and stress scenario risk measure, and the default risk model (EBA, 21 November 2023).
- UK: SS1/23 sets five model risk management principles for UK-incorporated banks: model identification and risk classification, governance, development, implementation and use, independent model validation, and model risk mitigants, effective 17 May 2024.
- US: SR 26-2 of 17 April 2026, issued by the Federal Reserve, OCC and FDIC, superseded SR 11-7 (2011) with revised model risk guidance that emphasises a risk-based approach tailored to the bank's model risk profile and is expected to be most relevant to banks above 30 billion dollars of assets.

The TRIM findings most relevant to an FRTB validation function: missing or incomplete internal backtesting and hypothetical portfolio testing, validation that did not assess pricing in the VaR engine, data cleansing and proxy weaknesses, and risks-not-in-the-model frameworks without cumulative quantification (TRIM report, section 4.4.2).

## Worked examples

All numbers are printed and asserted by [code/frtb_27_model_validation.py](code/frtb_27_model_validation.py).
Simulations use numpy's default generator with seed 27 (PIT) and 76 (ES/VaR ratio); inputs are hypothetical.

### Example 1: Kupiec on 7 exceptions

A desk has 7 exceptions at 99% in 250 days.
$\hat p = 0.028$, $\text{LR} = 5.4970$, the $\chi^2_1$ p-value is 0.0190 and the exact binomial $P(X \ge 7) = 0.0137$: reject at 5%.
At 250 days the test rejects for excess exceptions starting at 7, where the Basel bank-wide traffic light is amber with multiplier 1.83 (MAR32.9).
Zero exceptions also give $\text{LR} = 5.0252$, a rejection: the model is too conservative to be informative.

### Example 2: clustered exceptions

Exceptions fall on days 40, 41, 42, 120, 121, 200 and 230.
The transition counts are $(n_{00}, n_{01}, n_{10}, n_{11}) = (238, 4, 4, 3)$, so $\pi_{01} = 0.0165$ and $\pi_{11} = 0.4286$: an exception today makes one tomorrow 26 times more likely.
$\text{LR}_{\text{ind}} = 13.49$ with p = 0.00024, and conditional coverage $\text{LR}_{\text{cc}} = 18.98$ with p = 0.000075.
The same 7 exceptions spread evenly would pass the independence test; only the timing differs.

### Example 3: PIT p-values

Each day the model supplies 250 scenario P&Ls from a normal distribution and the realised P&L is standard normal.

| Model volatility | KS to uniform | 5% critical value | 99% exceptions |
| ---: | ---: | ---: | ---: |
| 1.0 (correct) | 0.0328 | 0.0859 | 1 |
| 0.8 (20% low) | 0.0735 | 0.0859 | 11 |
| 0.7 (30% low) | 0.1024 | 0.0859 | 18 |

The 20% understatement passes the uniformity test but produces 11 exceptions, enough for the bank-wide red zone: the KS distance is dominated by the body of the distribution, where a 20% scale error moves p-values little.
Run both: uniformity tests catch shape and location problems, exception tests catch the tail.
For the 30% case the mean loss overshooting ratio is 0.238 and the largest 0.730: the worst loss was 73% beyond the VaR.
At the scenario points the PIT is exact: a P&L equal to the third-worst of 250 scenarios has $p = 3/251 = 0.0120$.

### Example 4: the ES/VaR ratio

Population ratios: 1.0049 for a normal P&L and 1.0466 for $t_5$.
From 20,000 simulated days of 250 $t_5$ scenarios, the one-day estimate has mean 1.026 and a 5% quantile of about 0.900 (standard error 0.0006), the ECB's threshold.
The estimate's mean sits below the population value because the 99% VaR estimate from 250 points and the 6.25-point ES average are biased differently.

### Example 5: an SA challenger catches a configuration defect

A USD GIRR ladder of +150,000,000 (2y), -220,000,000 (5y) and +90,000,000 (10y) gives 505,479 in production with the bank's $\sqrt 2$ election, and an independent re-implementation of MAR21.42 to MAR21.46 gives the same number.
A run without the election returns 714,855, exactly $\sqrt 2$ times more: a challenger that only compared totals to last month would see a 41% jump, while one that recomputes from parameters names the cause.

### Example 6: what TRIM found

The nine topic totals of TRIM's market risk findings sum to 915: VaR and sVaR methodology 240 (26.2%), regulatory backtesting 159 (17.4%), scope of the IMA 152 (16.6%), IRC 120 (13.1%), validation and internal backtesting 91 (9.9%), risks not in the model engines 73 (8.0%), governance 41 (4.5%), other 22 (2.4%), internal audit 17 (1.9%).
That is 29.5 per investigation over 31 banks; the report quotes an average of 29.

## Pitfalls

- Validation that re-runs the developer's tests: independence means a separate unit with its own challenge, not a signature on the same results (MAR30.8).
- Relying on regulatory backtesting as validation: desk backtesting fails a model that understates volatility by 25% only 5.36% of the time ([note 03](03-Trading-Desks-and-Model-Approval.md)).
- Reporting only a KS uniformity result: it can pass a model with a badly understated tail.
- Ignoring exception clustering because the count is acceptable.
- Building hypothetical portfolios only from benchmarking exercises (guide, footnote 20), or from products the desk does not trade.
- Treating the HPL methodology as given: MAR30.17(2) makes it a validation object, and TRIM found APL and HPL definitions the most common backtesting weakness.
- Aligning HPL to RTPL data, or smoothing operational noise, to pass PLA (MAR32.33).
- Validating the SA engine only by month-on-month totals: parameter and aggregation errors look like market moves.
- Applying an ES/VaR ratio threshold derived for single-day estimates to averages without saying so.

## Interview questions

> [!question]- frtb-mv-independence | Who must validate FRTB internal models and how often?
> A distinct unit separate from the one that designs and implements the models, initially and on an ongoing basis, at least annually (MAR30.8).
> Validation is also required after significant changes and when market structure or the portfolio changes materially (MAR30.17).

> [!question]- frtb-mv-mandatory-content | What must model validation include under MAR30.17?
> PLA and backtesting; tests that assumptions such as normality or pricing models do not underestimate risk; an assessment of the HPL calculation methodology; and hypothetical portfolios testing structural features, including conservative proxies, basis risk between longs and shorts and concentration risk.

> [!question]- frtb-mv-kupiec | Compute and interpret the Kupiec test for 7 exceptions in 250 days at 99%.
> $\hat p = 0.028$, $\text{LR} = -2\ln[(0.99^{243}0.01^{7})/(0.972^{243}0.028^{7})] = 5.4970$, p-value 0.0190 from $\chi^2_1$: reject correct coverage at 5%.
> The exact binomial probability of 7 or more is 0.0137.

> [!question]- frtb-mv-kupiec-zero | Can zero exceptions fail Kupiec's test?
> Yes: with 250 days at 99%, $\text{LR} = -500\ln 0.99 = 5.0252$, above the 5% critical value of 3.84.
> The test is two-sided; a model that never breaks is too conservative or not measuring the P&L it claims to.

> [!question]- frtb-mv-christoffersen | What does the Christoffersen independence test detect and how?
> Clustering of exceptions: it compares a model where an exception's probability is the same every day with a Markov chain where it depends on yesterday's state, $\text{LR} \sim \chi^2_1$.
> In the example, $\pi_{11} = 0.4286$ against $\pi_{01} = 0.0165$ gives $\text{LR} = 13.49$, p = 0.00024.

> [!question]- frtb-mv-pit | What are PIT p-values and why test their uniformity?
> The realised P&L's cumulative probability under the day's forecast distribution; if the model is right they are uniform on $[0, 1]$.
> The ECB expects a uniformity test of APL and HPL p-values for the bank and every IMA desk (guide, paragraph 76(b)), computed with interpolation between scenarios and logistic tails (footnote 17).

> [!question]- frtb-mv-pit-blind-spot | Can a model pass a PIT uniformity test and still fail backtesting?
> Yes: in the example a model with volatility 20% too low has a KS distance of 0.0735, below the 0.0859 critical value, yet 11 exceptions at 99% in 250 days.
> The KS distance is driven by the body of the distribution; the tail needs exception-based or tail-weighted tests.

> [!question]- frtb-mv-es-var-ratio | What is the ECB's ES/VaR ratio check and where does 0.9 come from?
> The ratio of 97.5% ES to 99% one-day VaR, averaged over 250 days and over the latest quarter, should not fall below 0.9 (guide, paragraph 76(c)).
> Footnote 19 calls 0.9 the one-sided lower 95% bound for $t_5$ P&L and 250 scenarios; a simulation of the single-day estimate reproduces about 0.900, while the population ratio is 1.0466 for $t_5$ and 1.0049 for a normal.

> [!question]- frtb-mv-lor | What is the loss overshooting ratio?
> On each overshooting day, $(-\text{P\&L} - \text{VaR})/\text{VaR}$: how far beyond the VaR the loss went, as a fraction of VaR (guide, paragraph 77(c)).
> It measures the severity of exceptions, which counts ignore; in the 30% understatement example the mean is 0.238 and the largest 0.730.

> [!question]- frtb-mv-hpl-alignment | May a bank align HPL and RTPL input data to pass PLA?
> Only RTPL input data may be aligned to HPL data, for documented and justified differences in data providers, snapshot times or transformations, with the effect measured (MAR32.30, MAR32.31).
> HPL may never be aligned to RTPL and residual operational noise may not be adjusted away (MAR32.33).

> [!question]- frtb-mv-sa-validation | How should a bank validate its SA sensitivities when the SA needs no model approval?
> Show the sensitivities come from the independent risk control unit's pricing models under CAP50 prudent valuation (MAR21.17, MAR21.18), that any alternative formulation is very close to the prescribed one (FAQ1 to MAR21.16), that parameters match MAR21, and recompute the aggregation independently each cycle.
> The SA matters as fallback, benchmark, cap and floor input.

> [!question]- frtb-mv-challenger | A production GIRR delta charge rises 41% overnight with no position change. What do you check first?
> Configuration and parameters: a lost $\sqrt 2$ election scales USD GIRR weights by exactly $\sqrt 2$, from 505,479 to 714,855 in the example.
> An independent challenger that recomputes from MAR21 parameters identifies the cause; a total-only comparison does not.

> [!question]- frtb-mv-trim-numbers | What did the ECB's TRIM find in market risk models?
> More than 900 findings across 31 banks, about 29 per investigation; the largest topics were VaR and sVaR methodology (240), regulatory backtesting (159), IMA scope (152) and IRC (120); about 60% of investigations had at least one high-severity VaR methodology finding (TRIM report, April 2021).

> [!question]- frtb-mv-trim-pnl | What was the most common regulatory backtesting finding in TRIM?
> The definition of actual P&L: fees, commissions and net interest income not clearly defined or not excluded, and fair value and other adjustments not documented, wrong or not reflected; 94% of investigations had an APL finding (TRIM report, section 4.4.2, Figure 9).

> [!question]- frtb-mv-hypothetical-portfolios | What does the ECB expect of hypothetical portfolio testing?
> A policy for defining, analysing and reporting hypothetical portfolios designed around the bank's business and trading strategies, with compositions that isolate structural features such as proxies, and not limited to EBA or Basel benchmarking portfolios (guide, paragraphs 78 to 82 and footnote 20).
> ES and VaR models can meet it through sufficiently granular internal backtesting on hypothetical P&L (paragraphs 83 to 85).

> [!question]- frtb-mv-supervisory-frameworks | Name the model risk frameworks a validation team must meet in the EU, UK and US.
> EU: CRR IMA requirements assessed under the EBA's RTS on assessment methodology (EBA/RTS/2023/05) and the ECB guide to internal models.
> UK: PRA SS1/23, five principles, effective 17 May 2024.
> US: SR 26-2 of 17 April 2026, which superseded SR 11-7.

> [!question]- frtb-mv-change-approval | What happens when a bank wants to change its IMA model significantly?
> It needs prior supervisory approval (MAR30.14), and validation must be repeated for the significant change (MAR30.17).
> In the EU, material changes and extensions of use, and material changes to the reduced set of risk factors, need separate permission (ECB guide, section 2.4, paragraph 18).

> [!question]- frtb-mv-es-backtest | Why does the ECB not prescribe an ES backtest, and what does it expect?
> Because ES backtesting methodology is still developing; it expects banks to explore and apply direct ES backtesting approaches from the literature or their own studies and to justify the choice (guide, paragraph 76(d)).
> Regulatory backtesting itself stays on one-day VaR (MAR32.4).

## Further reading

- Basel Committee on Banking Supervision, *The Basel Framework*, MAR30 and MAR32 (bis.org, read 4 December 2026).
- European Central Bank, *ECB guide to internal models*, June 2026, Market risk CRR3 chapter, sections 3 and 4.
- European Central Bank, *Targeted Review of Internal Models: Project report*, April 2021, section 4.4.
- European Banking Authority, *Final draft RTS on the assessment methodology for the IMA under the FRTB*, EBA/RTS/2023/05, 21 November 2023.
- Prudential Regulation Authority, *SS1/23 Model risk management principles for banks*, May 2023, effective 17 May 2024.
- Board of Governors of the Federal Reserve System, *SR 26-2: Revised Guidance on Model Risk Management*, 17 April 2026.
- Paul Kupiec, "Techniques for verifying the accuracy of risk measurement models", *Journal of Derivatives* 3(2), 1995.
- Peter Christoffersen, "Evaluating interval forecasts", *International Economic Review* 39(4), 1998.

## In this repo and The-Distinguished-Engineer

- [FRTB: Backtesting and PLA Testing](../17-Regulatory-Capital-Basel-and-FRTB/12-FRTB-Backtesting-and-PLA-Testing.md) - the overview.
- [VaR and Expected Shortfall](../11-Risk-and-Trading/03-VaR-and-Expected-Shortfall.md) and [Liquidity and Model Risk](../11-Risk-and-Trading/16-Liquidity-and-Model-Risk.md) - the risk measures and model risk in general.
- [Trading Desks and Model Approval](03-Trading-Desks-and-Model-Approval.md) - approval and desk eligibility.
- [IMA: Expected Shortfall and Liquidity Horizons](14-IMA-Expected-Shortfall-and-Liquidity-Horizons.md) - the model being validated.
- [code/frtb_27_model_validation.py](code/frtb_27_model_validation.py) - every number in this note.
- [code/frtb_engine/rules/validation.py](code/frtb_engine/rules/validation.py) - Kupiec, Christoffersen, PIT, uniformity and LOR.
