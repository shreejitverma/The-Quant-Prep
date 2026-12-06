---
type: concept
track: [quant-risk, quant-dev]
tier: senior
status: solid
prereqs: [frtb-default-risk-charge-and-residual-risk-add-on, frtb-internal-model-approach-es, credit-risk-capital-sa-and-irb, ima-expected-shortfall-and-liquidity-horizons]
est_hours: 7
sources: [Basel Framework MAR33 Internal models approach capital requirements calculation (version effective 1 January 2023 last updated 5 June 2020) https://www.bis.org/committees/bcbs/basel-framework/standard/mar/33/inforce/2023-01-01/published/2020-06-05, BCBS Guidelines for computing capital for incremental risk in the trading book (July 2009) https://www.bis.org/publications/200907-standards-guidelines-computing-capital-incremental-risk-trading-book.pdf, Regulation (EU) No 575/2013 consolidated version of 1 January 2025 Articles 325bl to 325bp http://publications.europa.eu/resource/celex/02013R0575-20250101, Commission Delegated Regulation (EU) 2023/1578 of 20 April 2023 on default probabilities and losses given default under the internal default risk model (OJ L 193 1.8.2023) http://publications.europa.eu/resource/celex/32023R1578, US agencies Regulatory Capital Rule proposed rule 91 FR 14952 (27 March 2026) https://www.govinfo.gov/content/pkg/FR-2026-03-27/html/2026-05959.htm, ECB Targeted Review of Internal Models Project report (April 2021) https://www.bankingsupervision.europa.eu/ecb/pub/pdf/ssm.trim_project_report~aa49bb624c.en.pdf, EBA Report Results from the 2025 Market Risk Benchmarking Exercise Part 1 IMA EBA/REP/2026/11 (June 2026), BCBS Basel III Monitoring Report March 2025 https://www.bis.org/publications/202503-qis-basel-iii-monitoring-report.pdf, Vasicek (2002) The distribution of loan portfolio value. Risk 15(12) 160-162]
---

# The IMA Default Risk Charge Model

A bank on the internal models approach needs a second model next to its expected shortfall engine: a default simulation for every credit and equity position on its model desks.
This note covers what that model must contain, how its inputs are sourced and calibrated, how it differs from the incremental risk charge it replaced, and how it is validated when it cannot be backtested.
The overview is [FRTB: Default Risk Charge and Residual Risk Add-On](../17-Regulatory-Capital-Basel-and-FRTB/09-FRTB-Default-Risk-Charge-and-Residual-Risk-Add-On.md), which covers the standardised version.
Every number below is printed and asserted by [frtb_18_ima_drc.py](code/frtb_18_ima_drc.py), which runs on `frtb_engine.ima.drc_ima`.
Every obligor, portfolio, return history and transition matrix is hypothetical.

## TL;DR

- The default risk charge (DRC) model is a value-at-risk model at "a one-tail, 99.9 percentile confidence level" over one year, run weekly, with capital the greater of the latest measure and the 12-week average (MAR33.20, MAR33.22).
- It must be "a default simulation model with two types of systematic risk factors"; each obligor needs a non-zero loading on each type plus an idiosyncratic factor (MAR33.20 and FAQ3).
- Positions are held constant for the year, or 60 days for designated equity sub-portfolios (MAR33.23); equity default means the price goes to zero (MAR33.21).
- PDs come from approved IRB estimates where they exist, are not market-implied, and are floored at 0.03%; LGDs follow the same hierarchy (MAR33.24, MAR33.37 to MAR33.39).
- Default correlations must be based on credit spreads or listed equity prices, over at least 10 years including a stress period, at a one-year horizon (MAR33.20, MAR33.27).
- Unlike the incremental risk charge it covers default only (no migration), includes equities, and replaces the constant level of risk with a constant position.

## Learning objectives

- State the MAR33.18 to MAR33.39 requirements for the default risk model and locate each in the model's design.
- Build a two-factor Gaussian default model, derive pairwise asset and default correlations, and check a simulation against the Vasicek limit and the exact finite-pool distribution.
- Source PDs and LGDs under the IRB-first hierarchy, apply the floor, and scale a PD to a 60-day equity horizon.
- Calibrate factor loadings from equity or spread returns and explain why the window must include stress.
- Compare the DRC model with the Basel 2.5 incremental risk charge on scope, horizon and rebalancing assumptions.
- Design a validation programme for a 99.9% one-year model that cannot be backtested.

## Core concepts

### What the charge is

MAR33.18: "Banks must have a separate internal model to measure the default risk of trading book positions."
MAR33.19 defines the risk: "the risk of direct loss due to an obligor's default as well as the potential for indirect losses that may arise from a default event."
Spread moves short of default, including rating migration, are market risk and belong to the expected shortfall model; the DRC model sees only the jump to default.

Scope (MAR33.21): all positions on model desks that have default risk, except those on the standardised approach.
"Sovereign exposures (including those denominated in the sovereign's domestic currency), equity positions and defaulted debt positions must be included in the model", and "for equity positions, the default of an issuer must be modelled as resulting in the equity price dropping to zero".
Approval is joint: a desk with credit spread and default risk must be approved for both or it goes to the standardised approach (MAR33.36).

The risk measure (MAR33.20):

1. "Default risk must be measured using a value-at-risk (VaR) model."
2. "Banks must use a default simulation model with two types of systematic risk factors."
3. "Default correlations must be based on credit spreads or on listed equity prices", from "a period of 10 years that includes a period of stress as defined in MAR33.5" and "a one-year liquidity horizon".
4. "The VaR calculation must be conducted weekly and be based on a one-year time horizon at a one-tail, 99.9 percentile confidence level."

A 99.9% one-year event is a 1-in-1,000-year loss, and in a Gaussian factor model it corresponds to the systematic factor sitting 3.090 standard deviations into its bad tail.

Capital (MAR33.22) is "the greater of: the average of the DRC requirement model measures over the previous 12 weeks; or the most recent DRC requirement model measure".
A series of 100 for eleven weeks then 160 gives 160; 160 for eleven weeks then 100 gives the average, 155.
The DRC is added to the non-default capital with no diversification: $IMA_{G,A} = C_A + DRC$ (MAR33.43).

### The loss per obligor

MAR33.30 requires, "for each and every position subjected to the model, an incremental loss amount relative to the current valuation that the bank would incur in the event that the obligor of the position defaults", and MAR33.33 that it be "in excess of the mark-to-market losses already taken into account in the current valuation".
A bond with a face value of 100, already marked at 40, with an expected recovery of 30, has a jump-to-default loss of 10, not 70.

Netting is narrow.
The model "may reflect netting of long and short exposures to the same obligor", accounting for "different losses in the different instruments (eg differences in seniority)" (MAR33.25).
Across obligors, "the basis risk between long and short exposures of different obligors must be modelled explicitly", and "the pre-netting of positions before input into the model other than as described in MAR33.25 is not allowed" (MAR33.26).
So a short index hedge against long single names enters as a set of short obligor exposures and offsets only on paths where its names default.

Non-linear positions must be captured (MAR33.32): the loss on an option when its underlying defaults is its revaluation at the default state, not delta times a price move.
For equity derivatives with multiple underlyings a simplified approach based on individual jump-to-default sensitivities may be approved; FAQ1 says that relief does not extend to credit derivatives.

### Two types of systematic factor

MAR33.20 FAQ3 spells out the structure: "Systematic risk in a DRC requirement model must be accounted for via multiple systematic factors of two different types", and the default variable "must be an obligor-specific function of the systematic factors of both types and of an idiosyncratic factor".
Its example is a Merton-type model with regional and industry factors:

$$X_i = b_{R,i}\,Z_{R(i)} + b_{I,i}\,Z_{I(i)} + \sqrt{1 - b_{R,i}^2 - b_{I,i}^2}\;\varepsilon_i, \qquad \text{default if } X_i < \Phi^{-1}(PD_i).$$

"There must be at least one non-zero factor loading for the region type and at least one non-zero factor loading for the industry type."
A one-factor model, the structure behind the IRB formula, is therefore not acceptable, and neither is a model whose second factor has a zero loading for some obligors.

With independent standard normal factors, two obligors' asset correlation is the sum of the loading products over the factors they share.
For hypothetical loadings $b_R = 0.4$ and $b_I = 0.3$:

| Pair | Asset correlation |
| :--- | ---: |
| Same region and same industry | 0.25 |
| Same region only | 0.16 |
| Same industry only | 0.09 |
| Neither | 0.00 |

The systematic share of variance is 0.25 and the idiosyncratic loading is 0.866.
The two-type structure is what produces a gradation of correlations; a single factor would give one number for every pair.

Asset correlation is not default correlation.
The joint default probability of two obligors is $\Phi_2(\Phi^{-1}(PD_a), \Phi^{-1}(PD_b); \rho)$, and the correlation of the default indicators follows from it.
At an asset correlation of 0.25:

| PD of each obligor | Joint default probability relative to independence | Default correlation |
| ---: | ---: | ---: |
| 0.03% | 16.1 times | 0.45% |
| 0.10% | 10.3 times | 0.93% |
| 1.00% | 4.4 times | 3.41% |
| 5.00% | 2.5 times | 7.67% |

Default correlations of a few percent cannot be estimated from default counts in a trading book of investment-grade names, which is why the standard requires correlations inferred from spreads or equity prices.

### The large-pool limit and granularity

For a large pool of identical obligors that share both factors, the model reduces to one factor with $\rho = b_R^2 + b_I^2$, and the 99.9% default rate is Vasicek's formula:

$$q_{0.999} = \Phi\left(\frac{\Phi^{-1}(PD) + \sqrt{\rho}\,\Phi^{-1}(0.999)}{\sqrt{1-\rho}}\right).$$

With $PD = 2\%$ and loadings 0.3 and 0.4 ($\rho = 0.25$) the limit is 27.85%, which is 13.9 times the PD.
Real books are finite, and granularity adds to the limit.
The exact distribution of the default count is a binomial mixture over the factor.

| Equal obligors in the pool | Exact 99.9% default count | Share of the pool | Relative to the limit |
| ---: | ---: | ---: | ---: |
| 20 | 7 | 35.0% | 1.26 |
| 40 | 13 | 32.5% | 1.17 |
| 200 | 57 | 28.5% | 1.02 |
| 1000 | 280 | 28.0% | 1.01 |

The engine's simulation with 400,000 paths reproduces the exact count of 13 for the 40-obligor pool and the expected loss to within sampling error.
These two benchmarks, the analytic limit and the exact finite pool, are the first tests any DRC implementation should pass.

At 99.9% a single name can be invisible on its own: an obligor with a PD of 0.05% has a stand-alone 99.9% loss of zero, because it defaults in fewer than one path in a thousand, while one with a PD of 0.15% has a stand-alone loss equal to its full jump-to-default.
The quantile is discontinuous in concentration, which is why MAR33.29 requires the model to "reflect the effect of issuer and market concentrations" and why MAR33.34 singles out "the model's treatment of concentrations" for validation.

### PD and LGD sourcing

MAR33.24 sets three rules: default risk is measured "for each obligor"; "PDs implied from market prices are not acceptable unless they are corrected to obtain an objective probability of default" (footnote 3: "Market-implied PDs are not acceptable"); and "PDs are subject to a floor of 0.03%".

MAR33.37 gives the hierarchy.
"Where a bank has approved PD estimates as part of the internal ratings-based (IRB) approach, this data must be used."
Otherwise PDs "must be computed using a methodology consistent with the IRB methodology" and must:

- not be risk-neutral;
- be "measured based on historical default data including both formal default events and price declines equivalent to default losses", where possible from "publicly traded securities over a complete economic cycle", with a "minimum historical observation period" of "five years";
- be based on default frequency "over a one-year period", or on a theoretical basis such as "geometric scaling" where that is shown to match historical experience;
- and may come from "external sources", "provided they can be shown to be relevant for the bank's portfolio".

MAR33.38 applies the same hierarchy to LGDs, which must be "determined from a market perspective, based on a position's current market value less the position's expected market value subsequent to default", must "reflect the type and seniority of the position" and "cannot be less than zero".
MAR33.39 closes the loop: "Banks must establish a hierarchy ranking their preferred sources for PDs and LGDs, in order to avoid the cherry-picking of parameters."

The floor matters for the best credits.
A PD of 0.01% is raised to 0.03%, three times as high, and since sovereigns "must be included in the model" the floor creates a default charge for holdings of the highest-rated government bonds.

MAR33.31 adds a requirement that simple models miss: "Loss estimates must reflect the economic cycle; for example, the model must incorporate the dependence of the recovery on the systemic risk factors."
In a large pool with $PD = 2\%$ and $\rho = 0.25$, a constant LGD of 60% gives a 99.9% loss rate of 16.71%.
If instead the LGD is 60% on average and 10 points worse per standard deviation of the systematic factor (a hypothetical rule), it is 90.9% in the 99.9% state and the loss rate is 25.32%, which is 1.52 times as much; a simulation with 2,000 names gives about 25.0%.

### Constant position and the equity horizon

MAR33.23: "A bank must assume constant positions over the one-year horizon, or 60 days in the context of designated equity sub-portfolios."
MAR33.23 FAQ2 explains the change of concept: "the capital horizon is now meant to always be synonymous with the new definition of liquidity horizon and no new positions are added when positions expire during the capital horizon."
For positions maturing within the year, "any maturity of a long or short position must be accounted for when the ability to maintain a constant position within the liquidity horizon cannot be contractually assured", and MAR33.28 requires the model to "account for the risk in the timing of defaults to capture the relative risk from the maturity mismatch of long and short positions of less than one-year maturity".
A three-month hedge of a two-year bond therefore protects only against defaults in the first three months.

For equities the bank may apply "a minimum liquidity horizon of 60 days" (MAR33.20).
FAQ1 allows correlations calibrated to 60 days "in the case that a separate calculation is performed for equity sub-portfolios and these desks deal predominately in equity exposures"; for a joint calculation with bonds the correlations stay at one year, but the bank may "consistently use a 60-day probability of default (PD) for equities and a one-year PD for bonds".
With geometric scaling and 60 of 250 business days, one-year PDs of 0.03%, 2% and 15% become 60-day PDs of 0.007%, 0.484% and 3.825%.
For a large equity pool with a 2% one-year PD the 99.9% default rate falls from 27.8% to 11.4%, 0.41 times, which is less than proportional to the PD because the quantile is concave in it.
The day-count convention is an implementation choice.

### Correlation calibration

MAR33.27 lists the requirements.

1. Correlations "must be based on objective data and not chosen in an opportunistic way where a higher correlation is used for portfolios with a mix of long and short positions and a low correlation used for portfolios with long only exposures".
2. The bank "must validate that its modelling approach for these correlations is appropriate for its portfolio, including the choice and weights of its systematic risk factors".
3. They "must be measured over a liquidity horizon of one year".
4. They "must be calibrated over a period of at least 10 years".
5. "Banks must reflect all significant basis risks in recognising these correlations, including, for example, maturity mismatches, internal or external ratings, vintage etc."

MAR33.20 FAQ2 closes the data question: "Only credit spreads or listed equity prices are permitted. No additional data sources (eg rating time series) are permitted."

The usual calibration regresses each obligor's standardised return on the region and industry factor returns.
`drc_ima.calibrate_factor_loadings` does this and returns the loadings and the explained share of variance.

Why the 10 years must include stress: systematic variance is a larger share of total variance in a crisis.
Take hypothetical true loadings of 0.5 and 0.4, so the calm-period systematic share is 0.410, and let systematic volatility double in one year of ten.
The population share is 0.735 in the stress year and 0.475 for the ten years pooled.
On 520 hypothetical weekly returns the estimate is about 0.50 with the stress year and about 0.43 without it.
For a large pool with a PD of 1% the 99.9% default rate is 32.5% at the calm correlation and 39.3% at the pooled one, 21% higher.

The one-year horizon creates an estimation problem: ten years hold ten non-overlapping annual returns, and the standard error of a correlation of 0.4 estimated from ten observations is about 0.28, against about 0.037 from 520 weekly returns.
Banks therefore estimate on higher-frequency or overlapping data and must then show that the result is appropriate at a one-year horizon; the choice is one of the first things a validator checks.

The first requirement is about the sign of the correlation effect.
The script scales the loadings of a hypothetical book of 100 long names and of the same book with 100 matching short names.

| Systematic share of variance | 100 longs | With 100 matching shorts | Hedged as a share of unhedged |
| ---: | ---: | ---: | ---: |
| 0.05 | about 102 | about 82 | 80% |
| 0.21 | about 153 | about 92 | 60% |
| 0.48 | about 251 | about 101 | 40% |
| 0.85 | about 394 | about 92 | 23% |

The directional measure rises 3.9 times across the range while the hedged one stays between 82 and 101.
The recognised hedge benefit therefore grows with correlation, from 20% to 77%, which is the reason the correlation level cannot be chosen by looking at the book.

### Compared with the incremental risk charge

The Basel 2.5 incremental risk charge (IRC) is the model most banks start from.
The Committee's 2009 guidelines define it as "an estimate of the default and migration risks of unsecuritised credit products over a one-year capital horizon at a 99.9 percent confidence level, taking into account the liquidity horizons of individual positions or sets of positions".

| Feature | IRC (BCBS guidelines, July 2009) | FRTB DRC model (MAR33.18 to MAR33.39) |
| :--- | :--- | :--- |
| Risks | Default and migration | Default only; migration is in the ES through spread risk |
| Confidence and horizon | 99.9%, one year | 99.9%, one year |
| Rebalancing | "Constant level of risk": positions rolled at the end of their liquidity horizons | Constant position for the year |
| Liquidity horizon | Per position, with "a floor of three months" | One year; 60 days optional for equity sub-portfolios |
| Equity | Optional, with supervisory approval | Mandatory, default as price to zero |
| Securitisations | Excluded | Excluded from the model |
| Factor structure | Not prescribed; correlations "supported by analysis of objective data" | Two types of systematic factor |
| Correlation data | Not prescribed | Credit spreads or listed equity prices only, at least 10 years with stress |
| PD floor | None in the guidelines | 0.03% |

The rebalancing assumption changes the default probability that matters.
Under a constant level of risk an investment-grade position is replaced each quarter by a fresh investment-grade name, so it never accumulates migration.
Under a constant position the name is held, and a downgrade in the first quarter raises the default probability for the rest of the year.
With a hypothetical quarterly matrix (IG to IG 97.00%, IG to HY 2.95%, IG to default 0.05%; HY to IG 2%, HY to HY 96%, HY to default 2%):

| Start | Held for the year | Rolled quarterly into the same rating | Ratio |
| :--- | ---: | ---: | ---: |
| IG | 0.529% | 0.200% | 2.65 |
| HY | 7.543% | 7.763% | 0.97 |

A one-year PD already contains this effect, since it is the default frequency of names held for a year.
The comparison shows why a bank cannot carry its IRC parameters over unchanged: an IRC that rolled three-month positions used a lower effective default probability for investment-grade names than a constant-position model does.

The installed base is documented.
The ECB's TRIM project report (April 2021) reviewed 19 IRC models at 17 institutions: 14 were calculated weekly, all were Monte Carlo models, 13 used a constant position over 12 months and the other 6 a constant level of risk, and 14 of the 17 institutions (82%) used a Gaussian copula.
It found that 11 of the 19 models (58%) "assumed PDs lower than one basis point", typically for highly rated sovereigns, against a FRTB floor of 3 basis points, and that two-thirds of institutions assumed constant recovery rates.
The EBA's 2025 benchmarking report (EBA/REP/2026/11) found among 27 respondents 12 using market convention as the LGD source, 3 using IRB models and 12 other sources; PDs came from rating agencies in 64% of cases, from IRB in 21% and from other sources in 14%; and many respondents used more than two systematic factors.

### Validation

MAR33.34 states the problem: "Owing to the high confidence standard and long capital horizon of the DRC requirement, robust direct validation of the DRC model through standard backtesting methods at the 99.9%/one-year soundness standard will not be possible."
Validation "necessarily must rely more heavily on indirect methods including but not limited to stress tests, sensitivity analyses and scenario analyses", "particularly with regard to the model's treatment of concentrations", and "such tests must not be limited to the range of events experienced historically".
MAR33.35 adds that "banks should strive to develop relevant internal modelling benchmarks".

A validation programme built on this usually has these parts.

- Implementation tests: the simulation against the Vasicek limit, against the exact binomial mixture for a homogeneous pool, and for expected loss against $\sum PD_i \times JTD_i$.
- Monte Carlo error: the 99.9% quantile rests on one path in a thousand, so its stability across seeds and batches is reported with the number.
- Parameter sensitivity: PDs shifted by a rating notch, LGDs made cycle-dependent, loadings scaled up and down, for both directional and hedged books.
- Structural benchmarks: a one-factor version, a different copula, the standardised DRC for the same positions.
- Concentration tests: single-name and sector add-ons, and the largest names defaulted deterministically.
- Data tests: the correlation window, the stress period it contains, spreads against equities, and the mapping of obligors without their own data to proxies.
- Lower-quantile checks: realised default losses against the model's distribution at levels where data exist, as a plausibility test and not as a backtest.

Supervisory findings on the IRC show where such programmes fail.
In TRIM, "just over 80%" of institutions with IRC models received at least one high-severity finding on them.
Findings on distributions and correlation appeared in 94% of the 17 IRC investigations and findings on ratings, PDs and recovery rates in 88%.
The report describes "insufficient or no justification of crucial modelling approaches such as the copula assumptions, of the choice of risk factors or of the correlation assumptions themselves", correlation data "of bad quality and/or not sufficiently validated", and "PDs close to or equal to zero ... without proper justification".
The EBA's benchmarking adds the outcome measure: the average interquartile dispersion of IRC across banks on the same hypothetical portfolios was 43% in the 2025 exercise, higher than for the other metrics in the report.

### Jurisdictional differences

| Item | Basel | EU (Articles 325bl to 325bp CRR, Delegated Regulation 2023/1578) | US proposal (March 2026) |
| :--- | :--- | :--- | :--- |
| Internal default model | Required for model desks | Required for model desks | None: one default risk capital requirement, "the same under both the standardized and models-based measures" |
| PD floor | 0.03% | 0.03%; 0.01% for exposures with a 0% risk weight under Articles 114 to 118 and for covered bonds at a 10% risk weight | Not applicable |
| PD and LGD source | IRB where approved, then IRB-consistent or external | IRB where permitted and the data are available; otherwise internal methodology or external sources under the delegated regulation | Not applicable |
| Fallback values | Not specified | PD at least the higher of the highest investment-grade PD and the average PD in scope; LGD at least 75% subordinated, 45% senior unsecured, 11.25% covered bonds, 25% other | Not applicable |
| Equity horizon | 60 days optional | 60 days optional (Article 325bn(3)) | Not applicable |

The EU fallback applies only where no external source is available and an IRB-standard methodology is not feasible or is disproportionate, and the positions treated that way are capped: the share $m$ of the default risk requirement they account for must be at most 10%, or the bank must seek further sources and run sensitivity analysis (Delegated Regulation 2023/1578, Article 1(2)).
Where a higher PD or LGD would lower the charge, as for net short positions, the fallback values become caps instead of floors (Article 1(4) and Article 3(4)).
The EU's 2026 relief regulation adds a temporary zero multiplier on PDs for certain sovereign obligors, covered in [Global Implementation Status](23-Global-Implementation-Status-2026.md).
The US proposal's single standardised default charge covers model-eligible and model-ineligible positions together, "to recognize offsetting of long and short positions across" them.

The weight of the charge is visible in the Basel Committee's March 2025 monitoring report (data as of 30 June 2024): for Group 1 banks the DRC is 37.9% of IMA capital, 0.61 times the ES and NMRF capital combined.

### How it is implemented

`drc_ima.Obligor` holds a netted jump-to-default amount, a PD, the two factor indices and the two loadings, and rejects a zero loading on either type (MAR33.20 FAQ3).
`drc_ima.simulate_default_losses` draws the factors and thresholds in chunks; `drc_ima.drc_model_measure` takes the 99.9% quantile; `drc_ima.drc_capital_requirement` applies MAR33.22.
`drc_ima.vasicek_loss_quantile`, `drc_ima.conditional_pd` and `drc_ima.homogeneous_pool_loss_quantile` are the analytic benchmarks; `drc_ima.joint_default_probability` and `drc_ima.default_correlation` convert asset correlation; `drc_ima.calibrate_factor_loadings` and `drc_ima.scale_pd` support calibration.
The module documents what it leaves out and a production model must have: correlated region and industry factors, recovery that depends on the systematic factors, default timing within the year for positions maturing early, and full revaluation of non-linear positions at default.

## Worked examples

### Example 1: a hypothetical trading book

The book has 60 obligors over 3 regions and 4 industries, with hypothetical one-year PDs from 0.02% (AA) to 15% (CCC), LGDs of 60% or 75%, and loadings of 0.35 and 0.30.
45 names are net long with a total jump-to-default of 975.75 (USD million) and 15 are net short with 329.25, so the net is 646.5.
Nine names have a PD below 0.03% and are raised to the floor.

The expected loss is 15.93, and the simulation gives 15.95.
The DRC measure, the 99.9% quantile over 400,000 paths, is about 134: 14% of gross long jump-to-default and 8 times the expected loss.
Four batches of 100,000 paths give between 130 and 135, which is the Monte Carlo error to report with the number.

### Example 2: what the shorts are worth

With the 45 long names only, the measure is about 140.
The shorts are 34% of long jump-to-default but reduce the measure by about 4%.
They are on different obligors, so they pay only on paths where those names default, and at 99.9% the loss is driven by a handful of long defaults.
This is MAR33.26 in numbers: offsetting across obligors comes through the modelling of joint defaults, not through netting.

### Example 3: concentration

Adding 97.6 of jump-to-default, a tenth of the long total, to a single B-rated name raises the measure to about 221, an increase of 87.
Almost all of the added exposure reaches capital, because a name with a 4% PD defaults in far more than one path in a thousand.
Spread over many names the same exposure would add a fraction of that.

### Example 4: calibrating loadings

An obligor's weekly equity returns are regressed on a region index and an industry index over 10 hypothetical years.
With the stress year in the window the explained share of variance is about 0.50; without it, about 0.43.
A validator would ask which window was used, whether it contains the MAR33.5 stress period, and how the weekly estimate was shown to hold at a one-year horizon.

## Pitfalls

- Using a one-factor model, or letting an obligor load on only one of the two factor types: MAR33.20 FAQ3 requires a non-zero loading on each.
- Using CDS-implied PDs: market-implied PDs are not acceptable unless corrected to objective probabilities (MAR33.24).
- Forgetting the 0.03% floor for sovereigns and other top-rated names, or forgetting that sovereigns are in scope at all.
- Netting long and short positions across different obligors before the simulation: only same-obligor netting is allowed as an input (MAR33.25, MAR33.26).
- Treating a short-dated hedge as protection for the full year: the timing of defaults and maturity mismatches must be modelled (MAR33.28).
- Using constant recovery rates: MAR33.31 requires recovery to depend on the systematic factors, and the difference was 1.52 times in the large-pool example.
- Calibrating correlations on a calm window, or on rating transitions: the data must be spreads or listed equity prices over at least 10 years including stress.
- Estimating correlations from ten annual returns and reporting them without error bars: the standard error is about 0.28 for a correlation of 0.4.
- Choosing the correlation level after looking at whether the book is hedged: MAR33.27 forbids it, and the hedge benefit ranged from 20% to 77% with the correlation in the example.
- Carrying over an IRC with a constant level of risk: the DRC assumes constant positions, which raises the effective default probability of investment-grade names.
- Quoting the 99.9% quantile without its simulation error.
- Leaving equities out, or modelling equity default as a large fall: the price goes to zero (MAR33.21).
- Expecting to backtest the model: MAR33.34 says direct validation at this standard is not possible.

## Interview questions

> [!question]- frtb-drcm-risk-measure | State the risk measure of the internal default risk model and how capital is derived from it.
> A value-at-risk at a one-tail 99.9th percentile over a one-year horizon, from a default simulation model, calculated weekly (MAR33.20).
> Capital is the greater of the most recent measure and the average of the measures over the previous 12 weeks (MAR33.22).
> It is added to the non-default capital of eligible desks without diversification (MAR33.43).

> [!question]- frtb-drcm-two-factor | What does "two types of systematic risk factors" require of the model?
> Each obligor's default variable must be a function of systematic factors of two different types and of an idiosyncratic factor, with at least one non-zero loading on each type (MAR33.20 and FAQ3).
> The Committee's example is a Merton-type model with regional and industry factors: $X_i = b_R Z_R + b_I Z_I + \sqrt{1 - b_R^2 - b_I^2}\,\varepsilon_i$, default when $X_i$ falls below $\Phi^{-1}(PD_i)$.
> A one-factor model does not qualify.

> [!question]- frtb-drcm-asset-correlation | Obligors load 0.4 on their region factor and 0.3 on their industry factor. What is the asset correlation of two obligors in the same region and industry, the same region only, and neither?
> 0.25, 0.16 and 0.
> With independent factors the correlation is the sum of loading products over shared factors: $0.4^2 + 0.3^2$, $0.4^2$, and nothing.
> Sharing only the industry gives 0.09.

> [!question]- frtb-drcm-default-vs-asset-correlation | Two obligors each have a PD of 1% and an asset correlation of 0.25. What is their default correlation?
> About 3.41%.
> The joint default probability is the bivariate normal probability at the two thresholds, 4.4 times the product of the PDs, and the default correlation is $(J - PD^2)/(PD(1-PD))$.
> At a PD of 0.03% it is only 0.45%, which is why default correlations cannot be estimated from default counts.

> [!question]- frtb-drcm-vasicek | A large homogeneous pool has a PD of 2% and an asset correlation of 0.25. What is its 99.9% default rate?
> 27.85%, which is 13.9 times the PD.
> $q = \Phi\left((\Phi^{-1}(0.02) + \sqrt{0.25}\,\Phi^{-1}(0.999))/\sqrt{0.75}\right)$, with $\Phi^{-1}(0.999) = 3.090$.
> Multiply by the LGD for the loss rate: 16.71% at a 60% LGD.

> [!question]- frtb-drcm-granularity | How does a finite number of obligors change the 99.9% default rate relative to the large-pool limit?
> It raises it.
> For PD 2% and correlation 0.25 the exact 99.9% default count is 7 of 20 (35.0%), 13 of 40 (32.5%), 57 of 200 (28.5%) and 280 of 1000 (28.0%), against a limit of 27.85%.
> The exact distribution is a binomial mixture over the systematic factor, and it is a standard check on the simulation.

> [!question]- frtb-drcm-pd-rules | What are the rules on probabilities of default in the model?
> Approved IRB estimates must be used where they exist; otherwise the methodology must be consistent with IRB (MAR33.37).
> PDs must not be market-implied or risk-neutral, must rest on at least five years of historical default data, and are measured over one year.
> External sources may be used if relevant to the portfolio, and a documented hierarchy of sources is required (MAR33.39).
> All PDs are floored at 0.03% (MAR33.24).

> [!question]- frtb-drcm-pd-floor | A sovereign has an internal PD of 0.01%. What PD does the model use, and does the position need capital at all?
> 0.03%, three times the estimate.
> Sovereign exposures, including those in the sovereign's domestic currency, must be included in the model (MAR33.21).
> The EU sets a lower floor of 0.01% for exposures with a 0% risk weight under the credit risk standardised approach.

> [!question]- frtb-drcm-lgd | How is loss given default defined for the model, and what does MAR33.31 add?
> From a market perspective: the position's current market value less its expected market value after default, reflecting type and seniority and floored at zero (MAR33.38).
> IRB estimates are used where approved.
> MAR33.31 requires loss estimates to reflect the economic cycle, with recovery dependent on the systematic factors.
> In a large-pool example a cycle-dependent LGD raised the 99.9% loss rate from 16.71% to 25.32%, 1.52 times.

> [!question]- frtb-drcm-constant-position | What does the constant position assumption mean, and how are positions maturing within the year treated?
> Positions are held unchanged for the one-year horizon, with no rebalancing and no new positions when old ones expire (MAR33.23 and FAQ2).
> A position maturing within the year stops contributing at maturity unless its maintenance is contractually assured.
> The model must capture the timing of defaults so that a short-dated hedge protects only until it matures (MAR33.28).

> [!question]- frtb-drcm-equity | How are equity positions treated in the default risk model?
> They must be included, and default is modelled as the equity price falling to zero (MAR33.21).
> A bank may apply a minimum liquidity horizon of 60 days to designated equity sub-portfolios (MAR33.20, MAR33.23).
> Correlations may be calibrated to 60 days only for a separate equity calculation; in a joint calculation with bonds they stay at one year while a 60-day PD may be used for the equities (FAQ1).

> [!question]- frtb-drcm-60-day-pd | Scale a one-year PD of 2% to a 60-day horizon by geometric scaling, and say what it does to a large pool's 99.9% default rate at a correlation of 0.25.
> About 0.484%, from $1 - 0.98^{60/250}$.
> The 99.9% default rate falls from 27.8% to 11.4%, which is 0.41 times.
> The PD falls to 0.24 of its value but the quantile falls less, because it is concave in the PD.

> [!question]- frtb-drcm-correlation-data | What data may be used to calibrate default correlations, over what window and horizon?
> Only credit spreads or listed equity prices; MAR33.20 FAQ2 rules out additional sources such as rating time series.
> The data must cover at least 10 years including a period of stress, and the correlations must be measured over a one-year liquidity horizon (MAR33.20, MAR33.27).
> The bank must document when it uses spreads and when equities.

> [!question]- frtb-drcm-stress-in-window | Why does it matter that the correlation window includes a stress period?
> Systematic variance is a larger share of total variance in stress, so a calm window understates the loadings.
> In a hypothetical case with a calm systematic share of 0.410 and systematic volatility doubled in one year of ten, the pooled share is 0.475.
> For a large pool with a 1% PD the 99.9% default rate rises from 32.5% to 39.3%, 21% more.

> [!question]- frtb-drcm-opportunistic | What does MAR33.27 mean by correlations chosen "in an opportunistic way"?
> A higher correlation for portfolios with a mix of long and short positions and a lower one for long-only portfolios.
> Higher correlation raises the capital of a directional book and raises the recognised benefit of hedges.
> In the note's example the measure for 100 longs rises 3.9 times across the correlation range while the hedged book stays between 82 and 101, so the hedged share falls from 80% to 23% of the unhedged.

> [!question]- frtb-drcm-netting | A desk is long bonds of 45 issuers and short CDS on 15 other issuers. How do the shorts enter the model?
> As separate short obligor exposures; only long and short exposures to the same obligor may be netted before the simulation (MAR33.25, MAR33.26).
> They reduce the loss only on paths where their own names default.
> In the note's book the shorts are 34% of long jump-to-default but reduce the 99.9% measure by about 4%.

> [!question]- frtb-drcm-vs-irc | Name four differences between the FRTB default risk model and the Basel 2.5 incremental risk charge.
> The IRC covers default and migration, the DRC default only.
> The IRC assumes a constant level of risk with positions rolled at liquidity horizons of at least three months, the DRC a constant position for the year.
> Equity is optional in the IRC and mandatory in the DRC.
> The DRC prescribes two types of systematic factor, correlation data from spreads or equity prices over at least 10 years, and a PD floor of 0.03%; the IRC guidelines prescribe none of these.

> [!question]- frtb-drcm-constant-level-of-risk | Why does a constant position give a higher default probability than a constant level of risk for an investment-grade name?
> Because the held name can be downgraded and then default, while a rolled position is reset to investment grade each period.
> With a hypothetical quarterly matrix (IG to HY 2.95%, IG to default 0.05%, HY to default 2%) the one-year default probability is 0.529% held against 0.200% rolled quarterly, a ratio of 2.65.
> For the high-yield start the two are close, 7.543% against 7.763%.

> [!question]- frtb-drcm-validation | The model cannot be backtested at 99.9% over one year. How is it validated?
> By indirect methods: stress tests, sensitivity analyses and scenario analyses, especially on concentrations, not limited to historical events (MAR33.34), and by internal modelling benchmarks (MAR33.35).
> In practice: the simulation against the Vasicek limit and the exact finite-pool distribution, Monte Carlo error of the quantile, sensitivity to PDs, LGDs and loadings, alternative copulas and factor structures, and comparison with the standardised DRC.
> The validation is described as an ongoing process agreed between the bank and its supervisor.

> [!question]- frtb-drcm-supervisory-findings | What did supervisors find when they reviewed IRC models, and what does it imply for DRC models?
> In the ECB's TRIM project (report of April 2021), just over 80% of institutions with IRC models received at least one high-severity finding on them.
> Findings on distributions and correlation appeared in 94% of the 17 IRC investigations and on ratings, PDs and recovery rates in 88%.
> Typical issues were unjustified copula and correlation assumptions, poor correlation data, and PDs below one basis point in 11 of 19 models.
> The FRTB text answers several directly: prescribed correlation data, a PD floor of 3 basis points and a source hierarchy.

> [!question]- frtb-drcm-us | How does the US proposal of March 2026 treat default risk for desks on the models-based measure?
> It has no internal default model.
> The default risk capital requirement is "the same under both the standardized and models-based measures", calculated once over all market risk covered positions so that long and short positions offset across model-eligible and model-ineligible positions.
> The models-based measure is therefore a models-based non-default requirement plus a standardised default charge.

## Further reading

- Basel Committee on Banking Supervision, Basel Framework, chapter MAR33 (version effective 1 January 2023, last updated 5 June 2020), paragraphs MAR33.18 to MAR33.39 with FAQs, https://www.bis.org/committees/bcbs/basel-framework/standard/mar/33/inforce/2023-01-01/published/2020-06-05.
- Basel Committee on Banking Supervision, *Guidelines for computing capital for incremental risk in the trading book*, July 2009, https://www.bis.org/publications/200907-standards-guidelines-computing-capital-incremental-risk-trading-book.pdf.
- Regulation (EU) No 575/2013, consolidated version of 1 January 2025, Articles 325bl to 325bp, http://publications.europa.eu/resource/celex/02013R0575-20250101.
- Commission Delegated Regulation (EU) 2023/1578 of 20 April 2023, OJ L 193, 1.8.2023, p. 7, http://publications.europa.eu/resource/celex/32023R1578.
- Office of the Comptroller of the Currency, Federal Reserve System and Federal Deposit Insurance Corporation, Regulatory Capital Rule, proposed rule, 91 FR 14952, 27 March 2026, section V.A.9, https://www.govinfo.gov/content/pkg/FR-2026-03-27/html/2026-05959.htm.
- European Central Bank, *Targeted Review of Internal Models: Project report*, April 2021, section 4.4, https://www.bankingsupervision.europa.eu/ecb/pub/pdf/ssm.trim_project_report~aa49bb624c.en.pdf.
- European Banking Authority, *Results from the 2025 market risk benchmarking exercise, Part 1: IMA*, EBA/REP/2026/11, June 2026, analysis of IRC.
- Basel Committee on Banking Supervision, *Basel III Monitoring Report*, March 2025, https://www.bis.org/publications/202503-qis-basel-iii-monitoring-report.pdf.
- Vasicek, "The distribution of loan portfolio value", *Risk* 15(12), 2002.

## In this repo and The-Distinguished-Engineer

- [FRTB: Default Risk Charge and Residual Risk Add-On](../17-Regulatory-Capital-Basel-and-FRTB/09-FRTB-Default-Risk-Charge-and-Residual-Risk-Add-On.md) covers the standardised default risk charge.
- [Credit Risk Capital: SA and IRB](../17-Regulatory-Capital-Basel-and-FRTB/03-Credit-Risk-Capital-SA-and-IRB.md) covers the IRB estimates and the one-factor formula the model borrows from.
- [IMA: Expected Shortfall and Liquidity Horizons](14-IMA-Expected-Shortfall-and-Liquidity-Horizons.md) covers the model that capitalises spread and migration risk.
- [Stressed Calibration and the Reduced Risk Factor Set](15-Stressed-Calibration-and-Reduced-Risk-Factor-Set.md) covers the stress period the correlation window must include.
- [frtb_18_ima_drc.py](code/frtb_18_ima_drc.py) prints and asserts every number in this note.
- [frtb_engine/ima/drc_ima.py](code/frtb_engine/ima/drc_ima.py) is the engine module, tested by [test_ima_drc.py](code/frtb_engine/tests/test_ima_drc.py) and [test_ima_drc_calibration.py](code/frtb_engine/tests/test_ima_drc_calibration.py).
