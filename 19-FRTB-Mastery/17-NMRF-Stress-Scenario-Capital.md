---
type: concept
track: [quant-risk, quant-dev]
tier: senior
status: solid
prereqs: [frtb-non-modellable-risk-factors, ima-expected-shortfall-and-liquidity-horizons, stressed-calibration-and-reduced-risk-factor-set, risk-factor-eligibility-test-and-modellability-data]
est_hours: 6
sources: [Basel Framework MAR33 Internal models approach capital requirements calculation (version effective 1 January 2023 last updated 5 June 2020) https://www.bis.org/committees/bcbs/basel-framework/standard/mar/33/inforce/2023-01-01/published/2020-06-05, Basel Framework MAR31 Internal models approach model requirements (version effective 1 January 2023) https://www.bis.org/committees/bcbs/basel-framework/standard/mar/31/inforce/2023-01-01/published/2020-03-27, Commission Delegated Regulation (EU) 2024/397 of 20 October 2023 on the calculation of the stress scenario risk measure (OJ L 29.1.2024) http://publications.europa.eu/resource/celex/32024R0397, Regulation (EU) No 575/2013 consolidated version of 1 January 2025 Article 325bk http://publications.europa.eu/resource/celex/02013R0575-20250101, PRA CP9/26 Basel 3.1 adjustments to the internal model approach for market risk (19 June 2026) https://www.bankofengland.co.uk/prudential-regulation/publication/2026/june/basel-3-1-adjustments-to-the-internal-model-approach-for-market-risk-consultation-paper, US agencies Regulatory Capital Rule proposed rule 91 FR 14952 (27 March 2026) https://www.govinfo.gov/content/pkg/FR-2026-03-27/html/2026-05959.htm, BCBS Basel III Monitoring Report March 2025 https://www.bis.org/publications/202503-qis-basel-iii-monitoring-report.pdf]
---

# NMRF Stress Scenario Capital

A risk factor that fails the eligibility test leaves the expected shortfall model and is capitalised on its own, by a stress scenario.
This note covers how that scenario is calibrated, directly and by the step-wise methods the EU prescribes for thin data, how the per-factor numbers are aggregated, why the result is often a large share of model capital, and what banks do about it.
The overview is [FRTB: Non-Modellable Risk Factors](../17-Regulatory-Capital-Basel-and-FRTB/11-FRTB-Non-Modellable-Risk-Factors.md), and the test that produces the list of non-modellable risk factors (NMRFs) is in [Risk Factor Eligibility Test and Modellability Data](16-Risk-Factor-Eligibility-Test-and-Modellability-Data.md).
Every number below is printed and asserted by [frtb_17_nmrf_ses.py](code/frtb_17_nmrf_ses.py), which runs on `frtb_engine.ima.nmrf` and `frtb_engine.ima.ssrm_eu`.
Every position, return series and NMRF inventory is hypothetical.

## TL;DR

- Each NMRF gets a stress scenario "at least as prudent as the ES calibration used for modelled risks (ie a loss calibrated to a 97.5% confidence threshold over a period of stress)", with a liquidity horizon of at least 20 days and one common stress period per risk class (MAR33.16).
- The Basel text does not say how to build the scenario; if none is acceptable to the supervisor the bank must use "the maximum possible loss".
- Aggregation (MAR33.17): $SES = \sqrt{\sum_i ISES_i^2} + \sqrt{\sum_j ISES_j^2} + \sqrt{(\rho\sum_k SES_k)^2 + (1-\rho^2)\sum_k SES_k^2}$ with $\rho = 0.6$, and the three terms add with no offset between them.
- The third term is a quadratic form with pairwise correlation $\rho^2 = 0.36$; for many equal factors it tends to 60% of the simple sum.
- SES is added to capital outside the 1.5 multiplier, but it loses the ES model's diversification and hedging: 50 uncorrelated factors cost 4.32 times their diversified ES as "other" NMRFs.
- The EU prescribes the method: a direct ES with 200 or more observations, or a step-wise shock calibrated historically (200 or more returns), by an asymmetrical sigma method (12 to 199), or by a fallback (fewer than 12), each with an uncertainty uplift.

## Learning objectives

- State what MAR33.16 fixes about the NMRF stress scenario and what it leaves open.
- Calibrate a stress scenario directly from a full stress-period history, and by the EU's historical, asymmetrical sigma and fallback methods.
- Apply the liquidity horizon floor, the non-linearity coefficient and the uncertainty compensation factor.
- Aggregate idiosyncratic credit, idiosyncratic equity and other NMRFs with the MAR33.17 formula and explain its implied correlation.
- Explain, with numbers, why NMRF capital is large relative to the same risk inside the ES model.
- Evaluate the mitigation levers: basis decomposition, systematic factors, bucket-level scenarios, data pooling and position management.

## Core concepts

### What MAR33.16 fixes

MAR33.16: "Capital requirements for each non-modellable risk factor (NMRF) are to be determined using a stress scenario that is calibrated to be at least as prudent as the ES calibration used for modelled risks (ie a loss calibrated to a 97.5% confidence threshold over a period of stress)."
Five rules follow in the same paragraph.

1. Stress period: "a bank must determine a common 12-month period of stress across all NMRFs in the same risk class", so there can be up to five NMRF stress periods, and none of them need be the ES stress period.
2. Liquidity horizon: "the greater of the liquidity horizon assigned to the risk factor in MAR33.12 and 20 days", and the supervisor "may require a higher liquidity horizon".
3. Granularity: one scenario per risk factor, or, "subject to supervisory approval", one per bucket "for risk factors that belong to curves, surfaces or cubes", using "the same buckets that the bank uses to disprove modellability".
4. Idiosyncratic factors: for NMRFs "arising from idiosyncratic credit spread risk" and from idiosyncratic equity risk, "a zero correlation assumption may be used when aggregating gains and losses provided the bank conducts analysis to demonstrate to its supervisor that this is appropriate".
5. Fallback: "In the event that a bank cannot provide a stress scenario which is acceptable for the supervisor, the bank will have to use the maximum possible loss as the stress scenario."

What the paragraph does not fix is the construction of the scenario: the shock size, how to handle sparse data, non-linear positions, or the scaling to the liquidity horizon.
Jurisdictions fill that gap differently, and the EU's version is the most detailed.

The horizon floor is the first cost.

| MAR33.12 horizon | NMRF horizon | Square-root scaling from 10 days |
| ---: | ---: | ---: |
| 10 | 20 | 1.414 |
| 20 | 20 | 1.414 |
| 40 | 40 | 2.000 |
| 60 | 60 | 2.449 |
| 120 | 120 | 3.464 |

A 10-day factor that becomes non-modellable is scaled by 1.414 instead of 1, which is 41.4% more before any other effect.

### Direct calibration

When a factor has a full history in the stress period, the direct route is to compute the portfolio's loss from each historical move of that factor alone and take the 97.5% ES.
All other risk factors are held constant, so the number is a stand-alone loss.
`nmrf.stress_scenario_capital` does this on a 10-day P&L vector and scales by $\sqrt{\max(LH, 20)/10}$; the square-root scaling is an implementation choice under the Basel text, and it is the prescribed rule in the EU.

The EU regulation calls this the direct method and allows it only with at least 200 losses in the series (Article 1(a)(iv)).
It adds an uncertainty compensation factor (Article 20):

$$UCF = 0.95 + \frac{1}{\sqrt{N - 1.5}}$$

and rescales (Article 16):

$$RSS = \max\left(0, \sqrt{\frac{LH_{adj}}{10}} \times SS \times UCF\right), \qquad LH_{adj} = \max(20, LH).$$

A bank using the direct method must also compute the step-wise result daily for 20 business days before each reporting date for monitoring (Article 1(a)(iii)).

### The step-wise method for thin data (EU)

An NMRF is by definition short of observations, so most are calibrated in two steps: first a shock for the risk factor, then the loss from that shock.
Commission Delegated Regulation (EU) 2024/397 selects the shock calibration by the number $N$ of 10-business-day returns available in the stress period (Article 3).

| Returns in the stress period | Method | Calibrated shock |
| :--- | :--- | :--- |
| 200 or more | Historical (Article 8) | $\widehat{ES}_{left}(Ret) \times UCF(N)$ downward, $\widehat{ES}_{right}(Ret) \times UCF(N)$ upward |
| 12 to 199 | Asymmetrical sigma (Article 9) | $(\mp\hat\mu_{half} + C_{ES}\,\hat\sigma_{half}) \times UCF(N_{half})$ with $C_{ES} = 3$ |
| Fewer than 12 | Fallback (Article 10) | Standardised risk weight $\times\, 1.15 \times \sqrt{10/LH}$, or a similar factor's shock $\times\, 1.35 / UCF$ |

The asymmetrical sigma method splits the returns at their median.
For each half it takes the mean $\hat\mu$ and the dispersion $\hat\sigma = \sqrt{\sum (Ret_i - \hat\mu)^2 / (N_{half} - 1.5)}$ around that mean, and sets the shock to the distance of the half's mean from zero plus three such deviations, times the uncertainty factor for the half's size.
Splitting at the median lets the down and up shocks differ, which matters for skewed factors.

For normal returns and a large sample, the lower half has mean $\sqrt{2/\pi} = 0.7979$ standard deviations below zero and dispersion $\sqrt{1 - 2/\pi} = 0.6028$, so the shock before the uncertainty factor is 2.6063 standard deviations.
The normal 97.5% ES is 2.3378, so the method is calibrated 11.5% above ES before the factor, and 5.9% above with the limiting factor of 0.95.

The uncertainty factor rises steeply as data thins.

| $N$ | 6 | 12 | 30 | 100 | 200 | 401 | 1000 |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| $UCF$ | 1.4214 | 1.2586 | 1.1373 | 1.0508 | 1.0210 | 1.0000 | 0.9816 |

It equals 1 at $N = 401.5$, so it is an uplift for any series that fits in a 12-month stress period.
With the minimum of 12 returns each half has 6, and the uplift is 42.1%.

The loss step applies a small grid of shocks (Article 3(1)(c)): $\frac{4}{5}CS_{down}$, $CS_{down}$, $\frac{4}{5}CS_{up}$ and $CS_{up}$.
The shock with the highest loss is the extreme scenario of future shock.
Testing the inner points catches positions whose worst loss is not at the extreme, such as a short option struck inside the range.

Non-linearity is handled by a coefficient $\kappa$ (Article 17).
With $loss_0$ the loss at the calibrated shock and $loss_{-1}$, $loss_{+1}$ the losses at $\frac{4}{5}$ and $\frac{6}{5}$ of it:

$$\kappa = \min\left(\max\left(0.9,\; 1 + \frac{loss_{-1} - 2\,loss_0 + loss_{+1}}{2\,loss_0}\,(\phi - 1) \times 25\right),\; 5\right)$$

where the tail parameter $\phi$ is 1.04 unless the historical method allows it to be estimated (Article 19).
The factor 25 is $1/h^2$ for the grid step $h = 1/5$, so the bracket is a second-derivative correction: zero for a linear position, positive for a loss that is convex in the shock.
$\kappa$ is 1 when the worst grid point is an inner one.
The rescaled measure is then $RSS = \max(0, \sqrt{LH_{adj}/10} \times SS \times \kappa)$.

Two fallbacks cover factors with fewer than 12 returns.
If the factor is also a standardised-approach risk factor, the shock is its sensitivities-based risk weight times $1.15 \times \sqrt{10/LH}$; the division by the horizon is undone by the rescaling, so the loss corresponds to 1.15 times the risk weight.
Otherwise the bank picks a similar factor of the same category and nature with at least 12 returns and multiplies its shock by $1.35 / UCF$, replacing that factor's own uncertainty uplift with a flat 35%.

Where even that fails, or the supervisor is not satisfied, the regulatory extreme scenario applies (Article 14): the maximum loss if it is finite, and otherwise a loss not exceeded "with a level of certainty equal to 99,95 % on a 10 business day horizon", scaled to the horizon.
For a normal factor a 99.95% move is 3.29 standard deviations, against 2.34 for the ES.

### The stress period for NMRFs

Basel asks for one common 12-month period per risk class (MAR33.16).
The EU makes the search explicit (Article 12): for each broad risk factor category the bank picks the 12-month period that maximises the sum of the rescaled stress scenario measures of the NMRFs in that category, over an observation period "starting at least from 1 January 2007", reviewed at least quarterly.
As a derogation it may use the period that maximises the category's partial expected shortfall, with evidence that this is a period of stress for its NMRFs.
The search may use sensitivity-based losses if the bank shows that would not change the period chosen (Article 13(4)).

So an EU bank can run up to six stress periods: one for the ES model and one per risk class for NMRFs.
The PRA's CP9/26 (June 2026) proposes "aligning the stress period used by firms in their ES models with the stress period used to calculate NMRF capital requirements", and the US proposal of March 2026 would "allow banking organizations to apply the same twelve-month historical stress period used to calculate IMCC".

### Aggregation (MAR33.17)

$$SES = \sqrt{\sum_{i=1}^{I} ISES_{NM,i}^2} + \sqrt{\sum_{j=1}^{J} ISES_{NM,j}^2} + \sqrt{\left(\rho \sum_{k=1}^{K} SES_{NM,k}\right)^2 + (1-\rho^2)\sum_{k=1}^{K} SES_{NM,k}^2}$$

- $I$: idiosyncratic credit spread NMRFs "that have been demonstrated to be appropriate to aggregate with zero correlation".
- $J$: idiosyncratic equity NMRFs with the same demonstration.
- $K$: all remaining NMRFs.
- $\rho = 0.6$.

Three properties matter.

**The third term is a correlation formula.**
Expanding $(\rho\sum s_k)^2 + (1-\rho^2)\sum s_k^2 = \sum s_k^2 + \rho^2\sum_{k\ne l}s_k s_l$ shows it is the quadratic form $s^\top C s$ with every off-diagonal correlation equal to $\rho^2 = 0.36$.
It lies between the root-sum-of-squares ($\rho = 0$) and the simple sum ($\rho = 1$).
For $n$ equal factors it is $\sqrt{0.36n^2 + 0.64n}$ times one factor.

| $n$ equal "other" factors | 1 | 2 | 5 | 10 | 50 | 100 | 1000 |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Third term as a share of the simple sum | 100.0% | 82.5% | 69.9% | 65.1% | 61.1% | 60.5% | 60.1% |
| Zero-correlation share | 100.0% | 70.7% | 44.7% | 31.6% | 14.1% | 10.0% | 3.2% |

Diversification in the third term is exhausted quickly: beyond a few dozen factors each additional one costs 60% of its stand-alone charge.

**All charges are positive.**
Each $SES_k$ is a loss with every other factor held constant, so a long and a short exposure to two correlated NMRFs both add; nothing in the formula lets one offset the other.

**The three terms add linearly.**
There is no diversification between idiosyncratic credit, idiosyncratic equity and the rest, and none between SES and the modelled capital it is added to.

The zero-correlation treatment has to be earned.
Footnote 2 of MAR33.16 describes the expected evidence: tests "on the residuals of panel regressions where the dependent variable is the change in issuer spread while the independent variables can be either a change in a market factor or a dummy variable for sector and/or region", checking the residuals for heteroscedasticity, serial correlation and cross-sectional correlation.
The EU regulation requires that such factors reflect idiosyncratic risk only, that their value "is not driven by systematic risk components", that "the correlation among risk factors is negligible", and that the bank documents the statistical tests (Article 16(3) and 16(4)).

### Where SES enters capital

MAR33.41 gives the capital for eligible desks as the greater of the most recent value and the 60-day average form:

$$C_A = \max\left(IMCC_{t-1} + SES_{t-1},\; m_c \cdot IMCC_{avg} + SES_{avg}\right).$$

The multiplier $m_c \ge 1.5$ applies to IMCC only.
SES is added in full and is not multiplied.
MAR33.13 FAQ1 adds a link to the P&L attribution test: a risk factor capitalised by neither ES nor SES is excluded from the risk-theoretical P&L, so an NMRF that is capitalised by SES remains part of it.

### Why NMRF capital is large

The Basel Committee's March 2025 monitoring report (data as of 30 June 2024) puts numbers on it: for Group 1 banks under the revised internal models approach, non-modellable risk factors are 21.3% of IMA capital, modellable risk factors 40.9% and the default risk charge 37.9%.
NMRF capital is 0.52 times the modellable ES capital, from risk factors that are by construction the less traded ones.
The PRA's CP9/26 says the same in words: "BCBS QIS data show that the NMRF framework drives a material portion of IMA capital requirements."

Four mechanisms produce this.

1. Loss of diversification: 50 uncorrelated factors, each with a stand-alone stressed ES of 1, diversify inside the ES model to $\sqrt{50} = 7.07$, or 10.61 after the 1.5 multiplier, while as 50 "other" NMRFs they aggregate to 30.53, which is 4.32 times the diversified ES and 2.88 times the multiplied number.
2. Loss of hedges: a scenario shocks one NMRF with everything else constant, so a hedge between an NMRF and a modellable factor is cut in two (Example 4).
3. Horizon floor and uncertainty uplifts: at least 20 days, plus in the EU an uplift that grows as data thins.
4. Separate stress periods: each risk class's NMRFs take their own worst year.

### Jurisdictional differences

| Item | Basel (MAR33.16, MAR33.17) | EU (Delegated Regulation 2024/397) | PRA CP9/26 proposal (June 2026) | US proposal (March 2026) |
| :--- | :--- | :--- | :--- | :--- |
| Scenario construction | Not prescribed | Direct or step-wise methods, prescribed formulas | Not changed by the proposal | Expected shortfall per risk factor through the stress period; alternatives with approval |
| Horizon | Max of MAR33.12 horizon and 20 days | The same, with square-root scaling | Not changed by the proposal | At least twenty days |
| Stress period | One per risk class | One per broad category, maximising the sum of RSS | Aligned with the ES stress period | May use the IMCC stress period |
| Categories | I, J (zero correlation) and K | ICSR, EIR and other, same formula, $\rho = 0.6$ | Type 1 (fails the count only): stays in ES plus a zero-correlation add-on; Type 2: as now; idiosyncratic split removed | Type A (zero correlation, also in IMCC) and type B (parameter 0.36) |
| Frequency | With capital | With capital | Type 2 monthly instead of daily | Not quoted here |

The US parameter of 0.36 is the Basel $\rho = 0.6$ squared, and the alternatives the agencies ask about in Question 159, 0.0625 and 0.16, are 0.25 and 0.4 squared.
Both the PRA and the US proposals respond to the same observation: a factor that fails only the price count can still be modelled, so it stays in the ES model and pays an additional diversified charge, while only factors that also fail the data-quality tests get the full NMRF treatment.
Neither proposal was final at the time of writing; see [Global Implementation Status](23-Global-Implementation-Status-2026.md).

### Practical mitigation

- Basis decomposition: footnote 3 of MAR31.13 lets a bank "add modellable risk factors, and replace non-modellable risk factors by a basis between these additional modellable risk factors and these non-modellable risk factors"; the basis is then the NMRF, so the bulk of the risk moves into the ES model and only the residual pays SES.
- Systematic factors with idiosyncratic residuals: modelling credit and equity as sector or index factors plus issuer residuals (MAR31.20) keeps the systematic part modellable and sends the residuals to the zero-correlation terms, if the demonstration succeeds.
- Bucket-level scenarios: with approval, one scenario per bucket instead of one per curve point (MAR33.16) lets exposures inside a bucket net.
- Data: pooled real-price data and committed quotes turn NMRFs into modellable factors; this is the only lever that removes the charge instead of shrinking it.
- Bucketing choice: regulatory buckets share observations across neighbouring points (MAR31.17), at some cost to the PLA test.
- Position management: because every charge is stand-alone and positive, reducing gross exposure to a non-modellable factor reduces SES even when net risk is unchanged.
- Desk scope: a desk whose NMRF charge exceeds its standardised charge can be left on the standardised approach.

### How it is implemented

The engine separates Basel text from jurisdictional method.
`nmrf.nmrf_liquidity_horizon` and `nmrf.ses_aggregate` are MAR33.16(1) and MAR33.17.
`nmrf.stress_scenario_capital` is a labelled implementation choice: the 97.5% ES of a stress-period 10-day P&L, scaled by the square root of time, or the maximum possible loss when passed.
`ssrm_eu` holds the EU formulas: `es_left`, `es_right`, `uncertainty_compensation_factor`, `historical_shocks`, `asymmetrical_sigma_shocks`, `calibrated_shocks`, the two fallbacks, `stepwise_scenario`, `nonlinearity_coefficient`, `tail_parameter`, `rescaled_stress_scenario` and `direct_method`.

In production the cost is in the revaluations.
Each NMRF needs the portfolio repriced under its own shocks with everything else frozen: four grid points and up to two more for $\kappa$ under the step-wise method, or a full series of 200 or more under the direct method, repeated per candidate stress period when the period is searched.
With thousands of NMRFs this is why the EU text allows sensitivity-based losses for the period search and why the PRA proposes monthly calculation for Type 2 factors.

## Worked examples

### Example 1: direct calibration with a full stress history

A hypothetical long credit position has a sensitivity of -40,000 (USD thousand per unit spread move) to a HY spread factor with 250 ten-day moves in its stress period.
The 97.5% ES of the 250 stress P&L values is 1,464.5.
The factor's horizon is 60 days, so the stress scenario capital is $1{,}464.5 \times \sqrt{6} = 3{,}587.3$.
Under the EU direct method the uncertainty factor for 250 observations is 1.0134, giving 3,635.5, which is 1.34% more.
If the supervisor accepted no scenario and the position's maximum possible loss were 25,000, the charge would be 25,000, which is 7.0 times the calibrated number.

### Example 2: a sparse factor under the EU step-wise method

A second factor has only 30 ten-day returns in the stress period, so the asymmetrical sigma method applies, with 15 returns in each half and an uncertainty factor of 1.2222.
The calibrated shocks are 5.49% down and 6.48% up, against largest observed moves of 3.91% and 4.67%.
The method extrapolates beyond the data, as it must with 30 points.

Two hypothetical positions on this factor, with a 40-day horizon:

| Position | Loss profile for a move $s$ | Worst grid loss | $\kappa$ | $RSS$ |
| :--- | :--- | ---: | ---: | ---: |
| Linear | $20{,}000\,s$ | 1,296.2 | 1.0000 | 2,592.3 |
| Short gamma | $5{,}000\,s + 400{,}000\,s^2$ | 2,004.1 | 1.0335 | 4,142.5 |

Both are worst at the full upward shock.
The linear position has a zero second difference and $\kappa = 1$; the rescaling is $\sqrt{40/10} = 2$.
The convex position gets a 3.35% uplift for the curvature beyond the calibrated shock.

A third factor has fewer than 12 returns.
If it is a 3-year rate in a currency with a 20-day horizon and a standardised risk weight of 1.2%, the fallback shock is $1.2\% \times 1.15 \times \sqrt{10/20} = 97.6$ basis points over 10 days; after the $\sqrt{20/10}$ rescaling the loss corresponds to 138 basis points, 1.15 times the risk weight.
If instead it borrows the 30-return factor's shock as a similar factor, the upward shock becomes 7.16%, which is 1.105 times that factor's own 6.48%.

### Example 3: aggregating an inventory

A hypothetical bank has 67 NMRF charges in USD thousand.

| Term | Factors | Simple sum | Aggregated | Share of sum |
| :--- | ---: | ---: | ---: | ---: |
| I: idiosyncratic credit, zero correlation | 40 | 4,459 | 754.3 | 16.9% |
| J: idiosyncratic equity, zero correlation | 15 | 2,598 | 728.0 | 28.0% |
| K: other, $\rho = 0.6$ | 12 | 5,366 | 3,495.9 | 65.1% |

$$SES = 754.3 + 728.0 + 3{,}495.9 = 4{,}978.3.$$

The 12 "other" factors are 18% of the count and 70% of the charge.
If the bank could not demonstrate zero correlation and all 67 factors went through the third term, SES would be 7,623.5, which is 1.53 times as much.
And if the three terms were combined in quadrature instead of added, the total would be 3,649.7; the linear addition costs the difference.

### Example 4: a hedge cut in two, and the basis that repairs it

A desk is long 100 of a non-modellable factor $X$ and short 100 of a modellable factor $Y$, each with unit volatility and a correlation of 0.95.
The true net 97.5% ES is 73.9.
Under the split treatment the ES model sees only the short $Y$ leg and the stress scenario sees only the long $X$ leg, each unhedged: $233.8 + 233.8 = 467.6$, which is 6.3 times the true risk before any multiplier.

Now apply footnote 3 of MAR31.13 and model $X = Y + \text{basis}$.
The $Y$ exposures cancel inside the ES model and the NMRF is the basis, whose volatility is $\sqrt{2(1 - 0.95)} = 0.316$.
The stress scenario charge is 73.9, the true net risk.
The decomposition is only as good as the evidence that the basis behaves like a basis, which is a modellability question under principles one and seven of MAR31.26.

### Example 5: bucket-level scenario

Three curve points in one non-modellable bucket have sensitivities of 100, -80 and 30, and the calibrated shock is 0.5 for each.
Charged separately they are 50, 40 and 15, which aggregate through the third term to 82.1.
A single bucket-level parallel scenario gives $|100 - 80 + 30| \times 0.5 = 25.0$, which is 30% of that.
MAR33.16 allows this only with supervisory approval; the EU regulation applies the calibrated shocks to every factor in the bucket together, at full size and at four fifths (Article 6).

## Pitfalls

- Assuming SES is multiplied by $m_c$: the 1.5 multiplier applies to IMCC only (MAR33.41).
- Using the ES model's stress period for NMRFs without checking: Basel requires a common period per risk class, which can differ from the ES period.
- Forgetting the 20-day floor for 10-day factors, a 41.4% increase on its own.
- Putting issuer factors in the zero-correlation terms without the residual tests of MAR33.16 footnote 2: they belong in the third term until the supervisor accepts the demonstration.
- Netting two NMRFs against each other: each charge is a stand-alone loss, and the aggregation has no negative terms.
- Reading $\rho = 0.6$ as the pairwise correlation: the implied correlation is $\rho^2 = 0.36$.
- Treating the three terms as diversifying: they add linearly, 4,978.3 against 3,649.7 in quadrature in the example.
- Leaving a hedge split across the modellability boundary when a basis decomposition is available: 6.3 times the true risk in the example.
- Applying only the extreme shock: a position can lose most at a smaller move, which is why the EU grid includes the four-fifths points.
- Ignoring curvature beyond the shock: under the EU method a convex loss raises $\kappa$ up to a cap of 5.
- Expecting more data to remove the EU uncertainty uplift within a stress year: the factor reaches 1 only at 401.5 observations.
- Counting on the maximum-possible-loss fallback as a neutral default: it was 7.0 times the calibrated charge in Example 1, and unbounded for short positions.

## Interview questions

> [!question]- frtb-nmrf-calibration-standard | What calibration standard does Basel set for the stress scenario of a non-modellable risk factor?
> It must be "at least as prudent as the ES calibration used for modelled risks (ie a loss calibrated to a 97.5% confidence threshold over a period of stress)" (MAR33.16).
> The stress period is a common 12-month period for all NMRFs in the same risk class.
> If no scenario is acceptable to the supervisor, the bank must use the maximum possible loss.
> The construction of the scenario itself is not prescribed.

> [!question]- frtb-nmrf-lh-floor | What liquidity horizon applies to an NMRF whose risk factor category has a 10-day horizon, and what does that do to the charge?
> 20 days: the greater of the MAR33.12 horizon and 20 days (MAR33.16(1)).
> With square-root scaling the 10-day loss is multiplied by $\sqrt{2} = 1.414$, so the charge is 41.4% higher than at 10 days.
> Horizons of 40, 60 and 120 days are unchanged, with scalings of 2.000, 2.449 and 3.464.

> [!question]- frtb-nmrf-aggregation-formula | Write the aggregation formula for NMRF capital and name its three terms.
> $SES = \sqrt{\sum_i ISES_i^2} + \sqrt{\sum_j ISES_j^2} + \sqrt{(\rho\sum_k SES_k)^2 + (1-\rho^2)\sum_k SES_k^2}$ with $\rho = 0.6$ (MAR33.17).
> The first term is idiosyncratic credit spread NMRFs and the second idiosyncratic equity NMRFs, each aggregated with zero correlation after a demonstration to the supervisor.
> The third is all other NMRFs.
> The three terms are added.

> [!question]- frtb-nmrf-implied-correlation | What pairwise correlation does the third term of the NMRF aggregation imply?
> $0.36$, which is $\rho^2$.
> $(\rho\sum s_k)^2 + (1-\rho^2)\sum s_k^2 = \sum s_k^2 + \rho^2\sum_{k \ne l} s_k s_l$, a quadratic form with off-diagonal correlation $\rho^2$.
> So it sits between zero correlation and a simple sum.

> [!question]- frtb-nmrf-two-factor-example | Two "other" NMRFs have stress scenario charges of 10 and 20. What is their aggregate?
> $\sqrt{644} = 25.4$.
> $(0.6 \times 30)^2 + 0.64 \times (100 + 400) = 324 + 320 = 644$.
> The simple sum is 30 and the zero-correlation aggregate is $\sqrt{500} = 22.4$.

> [!question]- frtb-nmrf-many-factors-limit | For a large number of equal "other" NMRFs, what share of the simple sum is the aggregate?
> It tends to 60%.
> For $n$ equal factors the third term is $\sqrt{0.36n^2 + 0.64n}$: 65.1% of the sum at $n = 10$, 61.1% at 50 and 60.5% at 100.
> Under zero correlation the shares would be 31.6%, 14.1% and 10.0%.

> [!question]- frtb-nmrf-zero-correlation-demo | What must a bank show to aggregate idiosyncratic credit NMRFs with zero correlation?
> That the zero-correlation assumption is appropriate, by analysis presented to its supervisor (MAR33.16).
> Footnote 2 describes tests on the residuals of panel regressions of issuer spread changes on market factors or sector and region dummies, checking for heteroscedasticity, serial correlation and cross-sectional correlation.
> In the note's inventory, failing the demonstration raises SES from 4,978.3 to 7,623.5, a factor of 1.53.

> [!question]- frtb-nmrf-multiplier | Is NMRF capital multiplied by the 1.5 model multiplier?
> No.
> MAR33.41: $C_A = \max(IMCC_{t-1} + SES_{t-1},\; m_c \cdot IMCC_{avg} + SES_{avg})$, so $m_c$ scales IMCC only.
> SES is added in full, with no diversification against IMCC.

> [!question]- frtb-nmrf-diversification-loss | Fifty uncorrelated risk factors each have a stand-alone stressed ES of 1. Compare their capital inside the ES model and as "other" NMRFs.
> Inside the model they diversify to $\sqrt{50} = 7.07$, or 10.61 after the 1.5 multiplier.
> As NMRFs the third term gives $\sqrt{0.36 \times 2500 + 0.64 \times 50} = 30.53$.
> That is 4.32 times the diversified ES and 2.88 times the multiplied number.

> [!question]- frtb-nmrf-hedge-split | A desk is long a non-modellable factor and short a modellable one with correlation 0.95, equal size and volatility. What happens to capital, and how can it be repaired?
> The ES model sees the short leg unhedged and the stress scenario sees the long leg unhedged, so the charge is about 6.3 times the true net ES (467.6 against 73.9 per 100 of exposure).
> Under footnote 3 of MAR31.13 the bank can model the non-modellable factor as the modellable one plus a basis, and treat the basis as the NMRF.
> The basis has volatility $\sqrt{2(1-0.95)} = 0.316$, so the stress charge falls to the true net risk.

> [!question]- frtb-nmrf-eu-method-ladder | Which calibration method does the EU regulation prescribe as a function of the number of stress-period returns?
> With 200 or more returns, the historical method: the tail ES of the returns times the uncertainty compensation factor.
> With 12 to 199, the asymmetrical sigma method.
> With fewer than 12, a fallback: 1.15 times the standardised risk weight scaled by $\sqrt{10/LH}$, or 1.35 times a similar factor's shock net of its uncertainty factor.
> The direct method, an ES of portfolio losses, also needs at least 200 observations (Delegated Regulation (EU) 2024/397, Articles 1, 3, 8, 9 and 10).

> [!question]- frtb-nmrf-ucf | What is the EU uncertainty compensation factor, and how large is it for 12, 30 and 250 observations?
> $UCF = 0.95 + 1/\sqrt{N - 1.5}$.
> It is 1.2586 for 12, 1.1373 for 30 and 1.0134 for 250.
> It reaches 1 only at $N = 401.5$, so it is an uplift for any 12-month series.
> In the asymmetrical sigma method $N$ is the size of each half, so 12 returns give 6 per half and a factor of 1.4214.

> [!question]- frtb-nmrf-sigma-method | Describe the asymmetrical sigma method and how it compares with a normal ES.
> Split the returns at the median; for each half compute its mean and its dispersion around that mean with divisor $N_{half} - 1.5$.
> The shock is the distance of the half's mean from zero plus $C_{ES} = 3$ dispersions, times the uncertainty factor.
> For normal returns the half has mean 0.7979 and dispersion 0.6028 standard deviations, so the shock is 2.6063 standard deviations against a 97.5% ES of 2.3378, which is 11.5% higher before the uncertainty factor.

> [!question]- frtb-nmrf-kappa | What does the non-linearity coefficient do in the EU method?
> It scales the loss at the calibrated shock for curvature: $\kappa = \min(\max(0.9, 1 + \frac{loss_{-1} - 2loss_0 + loss_{+1}}{2loss_0}(\phi - 1) \times 25), 5)$, with losses at 4/5, 1 and 6/5 of the shock and $\phi = 1.04$ by default.
> For a linear position the second difference is zero and $\kappa = 1$.
> In the note's short-gamma example $\kappa = 1.0335$.
> When the worst loss is at an inner grid point, $\kappa$ is 1.

> [!question]- frtb-nmrf-grid | Why does the EU step-wise method evaluate four shocks and not just the two extremes?
> Because the worst loss need not be at the largest move.
> The grid is 4/5 and 1 times the downward shock and 4/5 and 1 times the upward shock, and the scenario is the one with the highest loss (Article 3).
> A position such as a short option struck inside the range can lose more at the inner point.

> [!question]- frtb-nmrf-stress-period | How many stress periods can a bank end up with under Basel once NMRFs are included?
> Up to six: one for the ES model and one common period per risk class for NMRFs (MAR33.16), across five risk classes.
> The EU regulation picks each NMRF period to maximise the sum of the rescaled stress scenario measures in the category.
> The PRA's 2026 proposal and the US 2026 proposal would allow or require alignment with the ES stress period.

> [!question]- frtb-nmrf-bucket-level | Three points in one non-modellable bucket have sensitivities 100, -80 and 30 and a shock of 0.5. Compare per-factor and bucket-level charges.
> Per factor the charges are 50, 40 and 15, aggregating through the third term to 82.1.
> A bucket-level parallel scenario gives $|100 - 80 + 30| \times 0.5 = 25.0$, 30% of that.
> Bucket-level calculation needs supervisory approval and uses the same buckets as the modellability assessment (MAR33.16).

> [!question]- frtb-nmrf-share-of-capital | How large is NMRF capital in practice?
> In the Basel Committee's March 2025 monitoring report (data as of 30 June 2024), NMRFs are 21.3% of IMA capital for Group 1 banks, against 40.9% for modellable risk factors and 37.9% for the default risk charge.
> NMRF capital is therefore 0.52 times the modellable ES capital.
> The drivers are stand-alone scenarios, limited diversification, the horizon floor and separate stress periods.

> [!question]- frtb-nmrf-uk-us-types | How do the PRA's 2026 proposal and the US 2026 proposal change the treatment of factors that fail only the price count?
> Both keep them inside the ES model and add a diversified charge.
> The PRA's Type 1 factors pay an add-on with a zero-correlation assumption, and its Type 2 factors (failing the data standards too) are treated as now, calculated monthly.
> The US type A factors enter both IMCC and SES with zero correlation among themselves, and type B factors enter SES with a parameter of 0.36, which is Basel's 0.6 squared.

> [!question]- frtb-nmrf-mitigation | Name four ways a bank reduces NMRF capital and what each costs.
> Basis decomposition against a modellable factor, which needs evidence that the basis is stable.
> Systematic factors with idiosyncratic residuals, which needs the zero-correlation demonstration.
> Bucket-level scenarios, which need supervisory approval.
> More real-price data through pooling or committed quotes, which costs data fees and governance, and is the only one that removes the charge.
> Reducing gross exposure also helps because every charge is stand-alone and positive.

## Further reading

- Basel Committee on Banking Supervision, Basel Framework, chapter MAR33 (version effective 1 January 2023, last updated 5 June 2020), paragraphs MAR33.16, MAR33.17 and MAR33.41, https://www.bis.org/committees/bcbs/basel-framework/standard/mar/33/inforce/2023-01-01/published/2020-06-05.
- Basel Framework, chapter MAR31, paragraph MAR31.13 footnote 3 and MAR31.20, https://www.bis.org/committees/bcbs/basel-framework/standard/mar/31/inforce/2023-01-01/published/2020-03-27.
- Commission Delegated Regulation (EU) 2024/397 of 20 October 2023, OJ L, 29.1.2024, http://publications.europa.eu/resource/celex/32024R0397.
- Regulation (EU) No 575/2013, consolidated version of 1 January 2025, Article 325bk, http://publications.europa.eu/resource/celex/02013R0575-20250101.
- Prudential Regulation Authority, CP9/26, *Basel 3.1: Adjustments to the internal model approach for market risk*, 19 June 2026, proposal 3, https://www.bankofengland.co.uk/prudential-regulation/publication/2026/june/basel-3-1-adjustments-to-the-internal-model-approach-for-market-risk-consultation-paper.
- Office of the Comptroller of the Currency, Federal Reserve System and Federal Deposit Insurance Corporation, Regulatory Capital Rule, proposed rule, 91 FR 14952, 27 March 2026, section V.A.8.c, https://www.govinfo.gov/content/pkg/FR-2026-03-27/html/2026-05959.htm.
- Basel Committee on Banking Supervision, *Basel III Monitoring Report*, March 2025, market risk section, https://www.bis.org/publications/202503-qis-basel-iii-monitoring-report.pdf.

## In this repo and The-Distinguished-Engineer

- [FRTB: Non-Modellable Risk Factors](../17-Regulatory-Capital-Basel-and-FRTB/11-FRTB-Non-Modellable-Risk-Factors.md) is the overview this note deepens.
- [Risk Factor Eligibility Test and Modellability Data](16-Risk-Factor-Eligibility-Test-and-Modellability-Data.md) covers the test that produces the NMRF list.
- [Stressed Calibration and the Reduced Risk Factor Set](15-Stressed-Calibration-and-Reduced-Risk-Factor-Set.md) covers the ES stress period that NMRF periods may differ from.
- [IMA: Expected Shortfall and Liquidity Horizons](14-IMA-Expected-Shortfall-and-Liquidity-Horizons.md) covers the horizons and the ES estimator.
- [frtb_17_nmrf_ses.py](code/frtb_17_nmrf_ses.py) prints and asserts every number in this note.
- [frtb_engine/ima/nmrf.py](code/frtb_engine/ima/nmrf.py) and [frtb_engine/ima/ssrm_eu.py](code/frtb_engine/ima/ssrm_eu.py) are the engine modules, tested by [test_ima_nmrf.py](code/frtb_engine/tests/test_ima_nmrf.py) and [test_ima_ssrm_eu.py](code/frtb_engine/tests/test_ima_ssrm_eu.py).
