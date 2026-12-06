---
type: concept
track: [quant-risk, quant-trader, quant-dev]
tier: senior
status: solid
prereqs: [frtb-implementation-challenges-and-desk-strategy, frtb-sensitivities-based-method-delta, frtb-sensitivities-based-method-vega-and-curvature, frtb-default-risk-charge-and-residual-risk-add-on, frtb-non-modellable-risk-factors, frtb-trading-and-banking-book-boundary, pla-test-in-practice, backtesting-and-the-capital-multiplier, ima-capital-aggregation-and-sa-floor, frtb-engine-capstone]
est_hours: 7
sources: [Basel Framework MAR21 Standardised approach sensitivities-based method https://www.bis.org/committees/bcbs/basel-framework/standard/mar/21/inforce/2023-01-01/published/2026-03-23, Basel Framework MAR23 Standardised approach residual risk add-on https://www.bis.org/committees/bcbs/basel-framework/standard/mar/23/inforce/2023-01-01/published/2020-03-27, Basel Framework MAR12 Definition of trading desk https://www.bis.org/committees/bcbs/basel-framework/standard/mar/12/inforce/2023-01-01/published/2020-03-27, Basel Framework MAR30 Internal models approach general provisions https://www.bis.org/committees/bcbs/basel-framework/standard/mar/30/inforce/2023-01-01/published/2024-07-05, Basel Framework MAR31 Internal models approach model requirements https://www.bis.org/committees/bcbs/basel-framework/standard/mar/31/inforce/2023-01-01/published/2020-06-05, Basel Framework MAR33 Internal models approach capital requirements calculation https://www.bis.org/committees/bcbs/basel-framework/standard/mar/33/inforce/2023-01-01/published/2020-06-05, Basel Framework RBC20 Calculation of minimum risk-based capital requirements https://www.bis.org/committees/bcbs/basel-framework/standard/rbc/20/inforce/2023-01-01/published/2020-11-26, Basel Framework RBC25 Boundary between the banking book and the trading book https://www.bis.org/committees/bcbs/basel-framework/standard/rbc/25/inforce/2023-01-01/published/2020-03-27, EBA Report Results from the 2025 Market Risk Benchmarking Exercise Part 1 IMA EBA/REP/2026/11 (June 2026), PRA CP9/26 Basel 3.1 adjustments to the internal model approach for market risk (19 June 2026), Commission Delegated Regulation (EU) 2026/1221 (Commission document C(2026) 3647 final of 4 June 2026), US agencies proposed rule Federal Register 27 March 2026 document 2026-05959, ECB Targeted Review of Internal Models project report (April 2021)]
---

# Capital Optimisation and Desk Strategy

This note is about the decisions a trading business takes because of the FRTB rules: which desks to put on the internal model, how to hedge so that the standardised approach recognises it, and how to manage curvature, residual risk, non-modellable risk factors and desk structure.
The overview is [FRTB: Implementation Challenges and Desk Strategy](../17-Regulatory-Capital-Basel-and-FRTB/13-FRTB-Implementation-Challenges-and-Desk-Strategy.md); the mechanics come from the [aggregation note](21-IMA-Capital-Aggregation-and-SA-Floor.md).
Every number is printed and asserted by [frtb_25_capital_optimisation.py](code/frtb_25_capital_optimisation.py), which runs on `frtb_engine`.
All positions, desks and model outputs are hypothetical.

Optimisation here means choosing among compliant structures with their real capital cost in view.
The rules anticipate the obvious games and close them: a desk may not be left out of model scope because the standardised approach is cheaper for it (MAR30.4(2)), and traders may not be spread across desks "for the only purpose of avoiding other trading desk requirements (eg to optimise the likelihood of success in the backtesting and profit and loss attribution tests)" (MAR12.4(1)).

## TL;DR

- A desk's model number has to beat its marginal standardised requirement, $SA_{\text{all desks}} - C_U$, not its standalone one; on the sample bank the marginal figure is 95.8% to 100.0% of the standalone figure by desk.
- Under the sensitivities-based method a hedge is worth what the prescribed correlation says under the worst of three scenarios: a 10-year swap hedged with the 5-year point leaves 34.4% of the requirement, and a hedge in another currency raises it to 111.8%.
- Curvature offsets only inside one risk factor: long options remove 70% of a short-gamma requirement on the same name and 4.5% on another name of the same equity bucket, and a book of long options alone has zero curvature requirement.
- The residual risk add-on is 1.0% or 0.1% of gross notional with no netting; only an exactly matching back-to-back trade, or listing or clearing eligibility for the 0.1% category, removes it (MAR23.7).
- Non-modellable capital falls less than proportionally with the factor count: 20 equal factors cost 12.52 in the $\rho = 0.6$ term and 10 cost 6.51, while the same total in one large factor costs more.
- By 2026 the supervisors themselves describe model adoption as limited: the EBA expects most EU model banks to move to the standardised approach, and the EU, the UK and the US have all eased the PLA and non-modellability rules.

## Learning objectives

- Compute the marginal standardised requirement of a desk and use it as the break-even for the model decision.
- Quantify the recognition a hedge receives under the sensitivities-based method across the three correlation scenarios.
- Explain which option positions offset in the curvature charge and which do not.
- Compute the residual risk add-on and state the exemptions.
- Rank the ways of reducing non-modellable capital: making factors modellable, proxy-plus-basis decomposition, and the zero-correlation classification.
- State the constraints on internal risk transfers and on desk structure, and the capital effect of each.
- Summarise the dated public evidence on internal model adoption.

## Core concepts

### The model decision, desk by desk

Model approval is by desk.
The bank nominates desks as in or out of scope in writing, cannot choose "out" because the standardised number is lower, and a desk not nominated at approval is ineligible "for a period of at least one year" (MAR30.4(2)).
Inside those limits the business question is whether the model is worth its cost for a given desk.

The capital side of the answer comes from MAR33.43.
Moving a group of desks onto the model lowers $ACR_{total}$ only if their model number is below $SA_{\text{all desks}} - C_U$, the marginal standardised requirement of those desks inside the whole book.
The model number for a desk is roughly

$$m_c \times IMCC + SES + DRC, \qquad m_c \ge 1.5,$$

plus a share of any PLA surcharge.
Four things decide the comparison.

- Diversification the model recognises and the standardised approach does not, reduced by half across risk classes through $\rho = 0.5$ (MAR33.15).
- Liquidity horizons: a desk in 120-day risk factors has its 10-day ES scaled by up to $\sqrt{12}$.
- Non-modellable risk factors, which add SES without multiplier relief or diversification against IMCC.
- The multiplier, which is a bank-wide number: one desk's exceptions raise every modelled desk's capital.

Then two bank-level constraints sit on top.
The output floor of RBC20.4 caps the total benefit of all models at 27.5% of standardised RWA, so a bank whose floor already binds gains nothing at the margin from a market risk model.
And the model has running costs that the capital number does not show: daily ES at three calibrations, the eligibility test, PLA and backtesting per desk, and the validation and supervisory work behind them.

The decision is also asymmetric in time.
A desk can lose model status in a quarter through a red PLA result or desk backtesting, and returns only after green PLA metrics and a clean 12 months, so the standardised number is the fallback the desk must be able to live with at any time.

### Hedging under the sensitivities-based method

The standardised approach recognises a hedge through prescribed correlations, and it takes the worst of three scenarios.
Under the low-correlation scenario each correlation $\rho$ is replaced by $\max(2\rho - 100\%,\ 75\% \times \rho)$, and under the high scenario by $\min(1.25\rho, 100\%)$ (MAR21.6).
For two equal and opposite weighted sensitivities $WS$ and $-WS$, the residual requirement is $WS\sqrt{2(1-\rho)}$, so the low scenario is the one that prices imperfect hedges.

Three levels of recognition exist.

1. Same risk factor: sensitivities net before any weighting or correlation (MAR21.4), so the hedge is fully recognised.
2. Same bucket, different risk factor: recognised through $\rho$ within the bucket.
3. Different bucket: recognised through $\gamma$ across buckets, which is low by design, 50% between currencies for interest rate risk (MAR21.50).

For general interest rate risk the within-bucket correlations are 99.90% between two curves at the same tenor (MAR21.45) and, between tenors on one curve, $\max(e^{-3\% \times |T_k - T_l| / \min(T_k, T_l)},\ 40\%)$ (MAR21.46).
Example 2 turns these into residuals.

The same logic applies to every risk class, with different numbers.
In equities a single name sits in a sector bucket and an index in bucket 12 or 13, and the correlation between those buckets is 45% (MAR21.80).
An index hedge of a single-name position is therefore a cross-bucket hedge with a low prescribed correlation and a different risk weight, and receives little recognition.

Two practical rules follow.

- Hedge in the risk factor, not near it, where the capital matters: same curve, same tenor point, same name.
- A proxy hedge in another bucket can raise the standardised requirement even when it reduces economic risk.

### Curvature: netting only inside the risk factor

Curvature risk is the loss beyond delta under an upward and a downward shock of each risk factor, $CVR^+$ and $CVR^-$, where a positive value is a loss (MAR21.5).
Within a bucket,

$$K_b = \max(K_b^+, K_b^-), \qquad K_b^\pm = \sqrt{\max\left(0,\; \sum_k \max(CVR_k^\pm, 0)^2 + \sum_{k \ne l}\rho_{kl}\,CVR_k^\pm CVR_l^\pm\,\psi(CVR_k^\pm, CVR_l^\pm)\right)},$$

with $\psi = 0$ when both values are negative and 1 otherwise, and $\rho_{kl}$ the squared delta correlation (MAR21.100).

Three features drive how option books are managed.

- Negative CVRs, the long-gamma positions, are floored at zero on their own, so a book that is long options everywhere has no curvature requirement.
- A long-gamma position reduces the requirement of a short-gamma position fully only when both are on the same risk factor, where the CVRs net before the formula.
- Across risk factors the offset passes through a squared correlation, which is small: 0.0625 for two large-cap names in an advanced-economy sector bucket, where the delta correlation is 25%.

So selling gamma on one name and buying it on a correlated name leaves most of the curvature requirement in place.

### The residual risk add-on

The add-on is "the simple sum of gross notional amounts of the instruments bearing residual risks, multiplied by a risk weight": 1.0% for instruments with an exotic underlying and 0.1% for instruments bearing other residual risks (MAR23.8).
Exotic underlyings are those outside delta, vega, curvature and default risk treatment, with longevity, weather, natural disasters and future realised volatility as the examples (MAR23.3).
Other residual risks cover gap, correlation and behavioural risk: barriers, Asians, digitals, baskets, best-ofs, spread options, Bermudans and quantos are named (MAR23.5).

It is notional-based and has no netting, so the ways to reduce it are few and exact.

- Back-to-back: "In cases where a transaction exactly matches with a third-party transaction ... the instruments used in both transactions must be excluded" (MAR23.7).
- Listed or clearable: "Any instrument that is listed and/or eligible for central clearing must be excluded from the RRAO for other residual risks", but not for exotic underlyings (MAR23.7).
- Hedges that do not exactly match stay in: "Hedges may be excluded from the RRAO only if the hedge exactly matches the trade" (MAR23.7 FAQ1).

A hedged exotic book therefore pays the add-on on the trade and on its hedge.
Because the charge is on notional and not on risk, it weighs most on low-margin, large-notional structured business, and it is avoided entirely only by the internal model, where residual risks are meant to be captured by the model or by non-modellable capital.

### Reducing non-modellable capital

Non-modellable risk factors are capitalised by stress scenarios aggregated under MAR33.17, with a liquidity horizon of at least 20 days (MAR33.16).
There are four levers.

1. Pass the eligibility test.
   A risk factor needs 24 real price observations a year with no 90-day period holding fewer than four, or 100 observations in 12 months (MAR31.13).
   Real prices include the bank's own trades, verifiable third-party trades, and committed quotes collected through a vendor, platform or exchange (MAR31.12), and vendor-pooled observations count if the vendor is audited and provides dates and identifiers (MAR31.14).
   Buying pooled data is the direct way to turn a factor modellable.
2. Bucket curves and surfaces.
   For a point on a curve or surface the bank may count observations per bucket, under its own bucketing or the regulatory buckets (MAR31.16), so that one observation supports every factor in the bucket.
3. Decompose into a modellable proxy and a basis.
   "A bank may add modellable risk factors, and replace non-modellable risk factors by a basis between these additional modellable risk factors and these non-modellable risk factors. This basis will then be considered a non-modellable risk factor" (MAR31.13 footnote 3).
   The stress scenario then applies to the basis, which is much less volatile than the outright factor.
4. Classify as idiosyncratic where it can be shown.
   Idiosyncratic credit spread and equity factors may be aggregated with zero correlation if the bank demonstrates that is appropriate (MAR33.16(2)); all others share $\rho = 0.6$.

The third term of MAR33.17, $\sqrt{(\rho\sum SES_k)^2 + (1-\rho^2)\sum SES_k^2}$, behaves like 0.6 times a simple sum for many small factors, plus a concentration term.
Removing factors reduces it almost proportionally, and one large factor costs more than many small ones of the same total.

Every lever interacts with the PLA test.
A factor removed from the model entirely would lower SES but must also leave the RTPL (MAR33.13 FAQ1), which pushes the desk towards amber or red.
The optimisation is over the pair, not over SES alone.

### Internal risk transfers

An internal risk transfer is "an internal written record of a transfer of risk within the banking book, between the banking and the trading book or within the trading book (between different desks)" (RBC25.18).
The treatment depends on the direction and the risk.

| Transfer | Recognition | Paragraph |
| :--- | :--- | :--- |
| Trading book to banking book | None | RBC25.19 |
| Banking book credit or equity risk to trading book | Only if the trading book enters an external hedge with an eligible third party that exactly matches the internal transfer | RBC25.21 |
| Banking book interest rate risk to trading book | Only through a dedicated, supervisor-approved internal risk transfer desk, capitalised on a stand-alone basis | RBC25.25 |
| Between trading desks | Generally recognised | RBC25.28 |

The stand-alone rule for the interest rate transfer desk is the costly one: its positions are capitalised "separate from any other GIRR or other market risks generated by activities in the trading book" (RBC25.25(3)).
The desk needs no traders, and only the quantitative desk requirements apply to it (RBC25.25 FAQ1).
It may hedge externally itself, or through another desk acting as agent if the internal leg exactly matches the external hedge (RBC25.27).

Between trading desks there is "no constraint", but when one desk is on the model and the other on the standardised approach the aggregation "does not recognise portfolio effects" between them (RBC25.28 FAQ1).
A transfer that moves risk from a modelled desk to a standardised desk therefore moves it between two calculations that do not net.

### Desk structure

"Trading desks are defined by the bank but subject to the regulatory approval of the supervisor for capital purposes", and supervisors "may determine, based on the size of the bank's overall trading operations, whether the proposed trading desk definitions are sufficiently granular" (MAR12.2).
A desk needs a head trader, a defined risk scope, a documented business strategy with an annual budget, limits and at least weekly risk reporting (MAR12.4).
Sub-desks may exist for internal purposes without approval, but "would not be used in the market risk capital framework" (MAR12.3).

Within those limits, structure changes four capital quantities.

- The PLA outcome, because the test is on the desk's net P&L: a book and its hedge should sit in the same desk, and a desk whose modelled risk is hedged elsewhere will look bad on correlation.
- The weights in the surcharge factor $k$, which use standalone desk requirements $SA_i$: a small amber desk costs less than a large amber desk.
- The size of the fallback: a red result moves the whole desk to the standardised approach, so broad desks put more capital at risk on one test.
- The standardised portfolios themselves: $C_U$ and $SA_{G,A}$ are computed on groups of desks, and netting between the groups is lost.

These pull in different directions.
Broad desks dilute a local model weakness and keep hedges with their books, at the price of a larger cliff.
Narrow desks contain a failure, at the price of more desks near the thresholds and of splitting hedges from positions.
Supervisory approval of the structure is the binding constraint, and the Basel text names PLA and backtesting optimisation as an unacceptable sole reason for assigning traders across desks.

### What the public evidence says about model adoption

Dated regulatory sources describe adoption of the new model approach as narrow and the rules as under revision.

- European Banking Authority, June 2026 (EBA/REP/2026/11): the 2025 benchmarking exercise covered 43 banks from 13 EU countries with approved market risk models, and for 2026 the internal model data collection is dropped because "most banks currently under IMA are expected to move their OFR calculation to ASA".
- European Central Bank, April 2021: 31 significant institutions had internal market risk models under the previous rules when the Targeted Review of Internal Models examined them.
- European Commission, June 2026 (Delegated Regulation (EU) 2026/1221): non-modellable risk factors "have been seen as a key obstacle to developing internal models for market risk"; until 31 December 2029 a risk factor may be treated as modellable with at least two verifiable prices, with a liquidity horizon of 250 divided by the number of prices, rounded up to the next regulatory horizon (Article 495j), and the PLA requirement is not binding (Article 495i).
- Prudential Regulation Authority, June 2026 (CP9/26): the model approach "is predominantly used by major trading firms", "BCBS QIS data show that the NMRF framework drives a material portion of IMA capital requirements", and "significantly more factors are identified as NMRF than would be expected"; the PRA proposes 16 instead of 24 observations for risk factors with horizons above 20 days, a new class of NMRF that stays in the ES model, a three-year PLA monitoring period and a marginal-standardised aggregation.
- US agencies, March 2026: the impact analysis of the re-proposal assumes that removing the Spearman test raises "the share of modeled capital requirements" by 20 percentage points and that "shifting positions from the standardized approach to internal models reduces capital requirements by 50 percent", a ratio the agencies derive from their special data collection.

Read together: the standardised approach is the working assumption for most desks at most banks, the two obstacles supervisors name are non-modellable risk factors and the PLA test, and where the model does apply it is expected to roughly halve the requirement for the positions it covers.
None of these sources gives a count of banks approved under the new approach, so no such count is quoted here; jurisdiction dates are in [Global FRTB implementation status](23-Global-Implementation-Status-2026.md).

### How it is implemented

Banks run this as a standing process, not a one-off study.

- A what-if service on top of the capital engines: standardised capital on arbitrary desk groupings, and the marginal contribution of a trade or a desk.
- Pre-trade capital for large or exotic trades, using the standardised engine as the conservative default.
- A desk scorecard each quarter: PLA metrics with their trend, exception counts, the count and capital of non-modellable factors, and the gap between model and standardised numbers.
- An annual review of desk structure and model scope ahead of the nomination to the supervisor.

In the engine, `standardised_capital(portfolio.for_desks(...))` gives any desk grouping, `sbm_capital` the scenario detail, `rrao_capital` the add-on, `nmrf.ses_aggregate_values` and `rfet.rfet` the non-modellable side, and `capital.aggregate_capital` the total.

## Worked examples

### Example 1: standalone against marginal standardised capital

The sample five-desk bank of the [engine capstone](28-FRTB-Engine-Capstone.md), in USD.

| Desk | Standalone SA | Marginal SA ($SA_{\text{all desks}}$ less SA of the other four) | Marginal over standalone |
| :--- | ---: | ---: | ---: |
| COMM | 8,232,666 | 8,232,666 | 100.0% |
| CREDIT | 27,055,392 | 26,262,015 | 97.1% |
| EQD | 25,793,557 | 25,654,889 | 99.5% |
| FXO | 15,733,068 | 15,312,699 | 97.3% |
| RATES | 25,832,668 | 24,757,590 | 95.8% |

The marginals add to 100,219,858, below $SA_{\text{all desks}}$ of 101,433,603.
COMM's commodity risk does not net against anything on the other desks, so its marginal and standalone figures coincide.
RATES nets against the bond positions of the CREDIT desk, so 4.2% of its standalone requirement is diversification the bank would give up by modelling it alone.

Two hypothetical desks, in USD million, against those break-evens.

- A liquid rates desk with IMCC 9.0, SES 0.5 and DRC 1.0: $1.5 \times 9.0 + 0.5 + 1.0 = 15.00$, which is 60.6% of its marginal standardised requirement of 24.76.
- A credit desk with IMCC 8.0, SES 9.0 and DRC 2.5: $1.5 \times 8.0 + 9.0 + 2.5 = 23.50$, which is 89.5% of 26.26.

The credit desk's saving is thin because SES is larger than its IMCC, and it disappears under stress on the model: at a multiplier of 2.0 the number is 27.50, above the standardised alternative.
The bank may not drop the desk from scope for that reason, so the levers are the ones in this note: fewer non-modellable factors, or a different desk boundary.

### Example 2: what a hedge is worth

Take a 10-year USD swap position whose weighted sensitivity is 100, and hedge it with an equal and opposite weighted sensitivity.

| Hedge | Medium | High | Low | Requirement (worst case) |
| :--- | ---: | ---: | ---: | ---: |
| Same tenor, same curve | 0.0 | 0.0 | 0.0 | 0.0 |
| Same tenor, another curve (99.9%) | 4.5 | 0.0 | 6.3 | 6.3 |
| 5-year point, same curve | 24.3 | 0.0 | 34.4 | 34.4 |
| 5-year point, another curve | 24.7 | 0.0 | 34.9 | 34.9 |
| 10-year EUR swap (another bucket) | 100.0 | 86.6 | 111.8 | 111.8 |

The 5-year and 10-year points have a correlation of $e^{-3\% \times 5/5} = 0.9704$, which the low scenario turns into 0.9409; $100\sqrt{2(1-0.9409)} = 34.4$.
The high scenario caps both correlations at 100%, which is why its column is zero for the same-currency hedges: the scenario that matters for a hedged book is the low one.
The EUR hedge is in a different bucket with $\gamma = 50\%$: in the medium scenario the requirement is unchanged at $\sqrt{100^2 + 100^2 - 2 \times 0.5 \times 100^2} = 100.0$, and in the low scenario, with $\gamma = 37.5\%$, it rises to 111.8.
A trader who hedges USD duration with EUR swaps has reduced economic risk and increased standardised capital by 11.8%.

The same in equities.
Long 100 of a large-cap name in bucket 8 (risk weight 50%) requires 50.0.
Shorting 100 of an index in bucket 12 (risk weight 15%) against it gives 45.3, 43.4 and 47.1 in the three scenarios, so the requirement is 47.1: a reduction of 5.8% for a hedge of equal market value.
No index hedge does better than 47.1; that minimum is reached at a short of 112.5.

### Example 3: curvature offsets

Equity bucket 8, name correlation 25%, so the curvature correlation is 0.0625.
A short option position on name AAA has $CVR^+ = 8$ and $CVR^- = 10$.

| Book | Curvature requirement |
| :--- | ---: |
| Short options on AAA | 10.00 |
| Plus long options on AAA ($CVR$ of -6 and -7) | 3.00 |
| Plus long options on BBB instead (same $CVR$) | 9.55 |
| Long options on AAA and BBB only | 0.00 |
| Short options on AAA and on BBB | 14.58 |

On the same name the CVRs net to 2 and 3 and the requirement falls by 70%.
On another name of the bucket the long position enters only through the cross term: $\sqrt{10^2 + 2 \times 0.0625 \times 10 \times (-7)} = 9.55$, a fall of 4.5%.
Two short positions aggregate to $\sqrt{2 \times 100 + 2 \times 0.0625 \times 100} = 14.58$, close to the zero-correlation figure of 14.14.

### Example 4: the residual risk add-on

| Position | Category | Gross notional (USD) | Add-on |
| :--- | :--- | ---: | ---: |
| Longevity swap | Exotic underlying | 500m | 5,000,000 |
| Barrier option | Other residual risk | 2,000m | 2,000,000 |
| Hedge of the barrier, not identical | Other residual risk | 2,000m | 2,000,000 |
| Listed digital option | Other, listed | 300m | 0 |
| Client total return swap and its back-to-back | Other, exactly matched | 400m each | 0 |

The total is 9,000,000, or 112,500,000 of RWA.
The barrier and its hedge cost 4,000,000 together, twice the unhedged trade.
Each 1bn of exotic-underlying notional costs 125,000,000 of RWA whatever its risk.

### Example 5: non-modellable capital

Twenty non-modellable factors with a stress scenario charge of 1.0 each, all in the $\rho = 0.6$ term:

$$\sqrt{(0.6 \times 20)^2 + 0.64 \times 20} = 12.52,$$

against a simple sum of 20 and a zero-correlation figure of 4.47.

- Make 10 of them modellable: $\sqrt{36 + 6.4} = 6.51$, a fall of 48.0%.
- Show instead that 10 are idiosyncratic credit: $\sqrt{10} + 6.51 = 3.16 + 6.51 = 9.67$.
- Concentrate the same total of 20 as one factor of 11 and nine of 1: 15.07.

For many equal factors the term tends to 0.6 of the simple sum (0.6003 per unit with 2,000 factors), so removing factors is worth close to 60% of their standalone charge each, and one concentrated factor is worth more than that.

On eligibility, a risk factor the bank trades every 16 days has 23 observations in 12 months and at least 5 in every 90-day period: it fails on the count of 24.
Three vendor-pooled prices, one of them on a day the bank also traded, take the count to 25 distinct days and the factor passes.
Forty observations in two clusters fail, because one 90-day period has none.
A factor that turns non-modellable also moves to a horizon of at least 20 days, a factor of $\sqrt 2 = 1.414$ on horizon alone for a 10-day factor.

Under the EU relief of Article 495j, a factor with 5 verifiable prices would be modellable with a horizon of $250/5 = 50$ days, rounded up to 60; with 12 prices, 20.8 days, rounded up to 40.

### Example 6: desk structure

Take the two desks of the [PLA note](19-PLA-Test-in-Practice.md): desk A models a daily volatility of 900 and omits 120; desk B models 600 and omits 470.
Their population Spearman correlations are 0.990 and 0.773, so B is amber.
As one desk the correlation is 0.905 and the desk is green, although it still omits 16.7% of its P&L variance, against 38.0% for B alone.
Merging has not improved the model; it has diluted the weakness below the threshold.
That is the reason desk granularity is a supervisory decision (MAR12.2).

The surcharge weight moves the other way.
With B a separate amber desk and standalone requirements of 40, 25, 15 and 20, $k = 0.5 \times 25/100 = 0.125$.
If A and B were one desk with a standalone requirement of 62 and that desk were amber, $k = 0.5 \times 62/97 = 0.320$.
A large desk in the amber zone hands back far more of the model benefit than a small one.

Last, the stand-alone rule for the interest rate transfer desk.
A rates desk has a client position with a weighted sensitivity of 60 at the 10-year point.
The transfer desk holds the trading-book leg of a banking-book hedge, -100, and an external hedge of +80.
Capitalised alone the transfer desk requires 20.0 and the rates desk 60.0, a total of 80.0.
As one netting set the same three positions would require 40.0.
The 40.0 difference is the price of the ring-fence in RBC25.25(3), and it is why banks hedge the transfer desk externally as closely as they can.

## Pitfalls

- Comparing a desk's model number with its standalone standardised number: the break-even is the marginal requirement inside the whole book.
- Leaving a desk out of model scope because the standardised approach is cheaper for it: MAR30.4(2) prohibits that reason.
- Assuming a hedge that works economically works in the standardised approach: recognition is set by the prescribed correlation under the low scenario, and cross-bucket hedges can raise the requirement.
- Expecting long gamma on one name to offset short gamma on another: the cross term uses a squared correlation.
- Treating the residual risk add-on as risk-sensitive: it is on gross notional, the hedge pays too, and only exact back-to-back trades are excluded.
- Removing a non-modellable factor from the model to save SES: it must then leave the RTPL, and the PLA test pays for it.
- Counting vendor prices twice: only one observation per day counts towards the eligibility test.
- Routing banking-book rate hedges through an ordinary trading desk: recognition needs the dedicated, approved transfer desk, capitalised alone.
- Designing desks around the PLA thresholds: the supervisor approves the structure, and the text names test optimisation as an unacceptable sole purpose.
- Ignoring the output floor: when it binds, market risk model savings are worth nothing at the margin.
- Planning on one jurisdiction's rule: by 2026 the EU, UK and US texts differ on the PLA test, non-modellability and aggregation.

## Interview questions

> [!question]- frtb-opt-marginal-sa-breakeven | What standardised number must a desk's model capital beat for the model to reduce the bank's requirement?
> The desk's marginal standardised requirement, $SA_{\text{all desks}} - C_U$, where $C_U$ is the standardised requirement of the other desks as one portfolio.
> It is below the desk's standalone requirement because putting the desk on the model gives up its netting with the rest of the standardised book.
> On the note's bank the RATES desk has a standalone requirement of 25,832,668 and a marginal one of 24,757,590, 95.8% of it.

> [!question]- frtb-opt-scope-prohibition | Can a bank keep a desk on the standardised approach because that is cheaper than the model for that desk?
> Not for that reason.
> MAR30.4(2) says the bank must not nominate desks as out of scope because the standardised requirement is lower than the model requirement.
> A desk not nominated at approval is also ineligible for at least one year.

> [!question]- frtb-opt-desk-model-number | A desk has IMCC of 8.0, SES of 9.0 and DRC of 2.5. What is its model number at multipliers of 1.5 and 2.0, and what does that say about the desk?
> $23.50$ and $27.50$.
> The multiplier applies to IMCC only: $1.5 \times 8.0 + 9.0 + 2.5$ and $2.0 \times 8.0 + 9.0 + 2.5$.
> SES is larger than IMCC, so non-modellable risk factors decide the economics; against a marginal standardised requirement of 26.26 the saving is 10.5% at best and negative in the red zone.

> [!question]- frtb-opt-low-scenario | Which correlation scenario prices an imperfect hedge under the sensitivities-based method, and what does it do to the correlation?
> The low-correlation scenario.
> It replaces each $\rho$ by $\max(2\rho - 100\%,\ 75\% \times \rho)$ (MAR21.6).
> For equal and opposite weighted sensitivities the residual is $WS\sqrt{2(1-\rho)}$, which is largest when $\rho$ is lowest.

> [!question]- frtb-opt-tenor-hedge-residual | A 10-year swap position with weighted sensitivity 100 is hedged with an equal and opposite weighted sensitivity at the 5-year point of the same curve. What is the standardised requirement?
> $34.4$.
> The tenor correlation is $e^{-3\% \times 5/5} = 0.9704$, which the low scenario lowers to $2 \times 0.9704 - 1 = 0.9409$.
> $100\sqrt{2(1-0.9409)} = 34.4$, against 24.3 in the medium scenario.

> [!question]- frtb-opt-basis-hedge-residual | The same position is hedged at the same tenor on a different curve of the same currency. What is left?
> $6.3$.
> The correlation between two curves at the same tenor is 99.90% (MAR21.45), 99.80% in the low scenario, and $100\sqrt{2 \times 0.002} = 6.3$.

> [!question]- frtb-opt-cross-currency-hedge | A USD rates position is hedged with an equal and opposite weighted sensitivity in EUR swaps. What happens to the GIRR requirement?
> It rises from 100.0 to 111.8.
> The two currencies are different buckets with $\gamma = 50\%$ (MAR21.50), so the medium scenario leaves the requirement at 100.0.
> In the low scenario $\gamma = 37.5\%$ and $\sqrt{2 \times 100^2 \times (1 - 0.375)} = 111.8$.

> [!question]- frtb-opt-index-hedge-equity | How much does an index short reduce the equity delta requirement of a long single-name position of equal market value?
> By 5.8% in the note's example.
> A bucket 8 name has a risk weight of 50% and a bucket 12 index 15%, with a cross-bucket correlation of 45% (MAR21.80).
> The requirement falls from 50.0 to 47.1 in the low scenario, and no index hedge size does better than 47.1.

> [!question]- frtb-opt-curvature-long-only | What is the curvature requirement of a book that is long options on every name?
> Zero.
> Long-gamma positions have negative CVRs, each is floored at zero in the bucket formula, and $\psi$ removes the cross term between two negative values (MAR21.5).

> [!question]- frtb-opt-curvature-offset | A short option position has a curvature requirement of 10. How much do long options with a CVR of -7 remove on the same name, and on another name in the same equity bucket with a name correlation of 25%?
> 70% on the same name and 4.5% on the other name.
> On the same risk factor the CVRs net to 3 before the formula.
> On another name the offset is through the squared correlation: $\sqrt{100 + 2 \times 0.0625 \times 10 \times (-7)} = 9.55$.

> [!question]- frtb-opt-rrao-number | Compute the residual risk add-on for a 500m longevity swap, a 2,000m barrier option and its 2,000m non-identical hedge.
> $9{,}000{,}000$.
> $1.0\% \times 500\text{m} + 0.1\% \times (2{,}000\text{m} + 2{,}000\text{m})$ (MAR23.8).
> The hedge pays as well, because the add-on is on gross notional with no netting.

> [!question]- frtb-opt-rrao-exemptions | Which trades escape the residual risk add-on?
> Trades that exactly match a third-party transaction, where both legs are excluded (MAR23.7).
> Instruments that are listed or eligible for central clearing, for the 0.1% category only; exotic underlyings stay in.
> A hedge that is not an exact back-to-back does not qualify (MAR23.7 FAQ1).

> [!question]- frtb-opt-nmrf-aggregation-effect | Twenty non-modellable factors each carry a stress charge of 1.0 in the rho = 0.6 term. What is the aggregate, and what is it after ten become modellable?
> $12.52$, then $6.51$.
> $\sqrt{(0.6 \times 20)^2 + 0.64 \times 20}$ and $\sqrt{(0.6 \times 10)^2 + 0.64 \times 10}$ (MAR33.17).
> Halving the count cuts the charge by 48.0%, close to proportional.

> [!question]- frtb-opt-nmrf-levers | Name four ways to reduce non-modellable capital.
> Pass the eligibility test with more real prices, including audited vendor-pooled observations (MAR31.12 to MAR31.14).
> Count observations per bucket for points on curves and surfaces (MAR31.16).
> Replace the factor by a modellable proxy plus a non-modellable basis (MAR31.13 footnote 3).
> Demonstrate that idiosyncratic credit or equity factors can be aggregated with zero correlation (MAR33.16).

> [!question]- frtb-opt-rfet-example | A risk factor trades every 16 days. Does it pass the eligibility test, and what would fix it?
> It fails: 23 observations in 12 months against the 24 required, although every 90-day period has at least 5.
> Three vendor-pooled prices, one on a day the bank also traded, give 25 distinct days and it passes.
> Clustered prices would still fail the 90-day condition whatever the count.

> [!question]- frtb-opt-nmrf-pla-tradeoff | Why not simply drop a troublesome non-modellable factor from the model to save SES?
> Because a factor capitalised by neither ES nor a stress scenario must be excluded from the RTPL (MAR33.13 FAQ1).
> The PLA test then sees its P&L in the HPL only, the correlation falls, and the desk risks amber or red.
> The trade-off is SES against the surcharge or the loss of the desk.

> [!question]- frtb-opt-irt-girr-desk | How is a banking-book interest rate hedge transferred to the trading book recognised, and what does it cost?
> Only through a dedicated internal risk transfer desk approved by the supervisor, documented against the banking-book risk, and capitalised on a stand-alone basis (RBC25.25).
> The stand-alone rule removes netting with the rest of the rates business: in the note's example the transfer desk needs 20.0 and the rates desk 60.0, against 40.0 as one netting set.

> [!question]- frtb-opt-irt-credit | A banking-book loan is hedged with a CDS bought internally from the trading book. When is the loan treated as hedged?
> Only if the trading book enters an external hedge with an eligible third-party protection provider that exactly matches the internal transfer, and that hedge meets the credit risk mitigation requirements for the banking-book exposure (RBC25.21).
> Otherwise the internal leg is ignored and the external hedge is fully in market risk capital (RBC25.23).
> Transfers from the trading book to the banking book get no recognition at all (RBC25.19).

> [!question]- frtb-opt-merge-desks | Merging an amber desk into a large green desk can turn the combined desk green. Has the model improved, and what limits this?
> No.
> In the note's example a desk with a population Spearman of 0.773 merged with one at 0.990 gives 0.905, while the combined desk still omits 16.7% of its P&L variance.
> Desk definitions need supervisory approval, supervisors judge whether they are granular enough (MAR12.2), and the text names PLA and backtesting optimisation as an unacceptable sole purpose for assigning traders across desks (MAR12.4).

> [!question]- frtb-opt-adoption-evidence | What do dated regulatory sources say about how widely the new internal models approach is used?
> The EBA's June 2026 benchmarking report says most EU banks then on internal models are expected to move their own funds calculation to the standardised approach.
> The European Commission and the PRA, both in June 2026, name non-modellable risk factors and the PLA test as the obstacles and ease both.
> The US agencies' March 2026 impact analysis assumes that moving positions to models halves their requirement and that dropping the Spearman test raises the modelled share by 20 percentage points.

## Further reading

- Basel Committee on Banking Supervision, Basel Framework, chapter MAR21, paragraphs MAR21.4 to MAR21.6, MAR21.45 to MAR21.50, MAR21.80 and MAR21.100, https://www.bis.org/committees/bcbs/basel-framework/standard/mar/21/inforce/2023-01-01/published/2026-03-23.
- Basel Framework, chapter MAR23, https://www.bis.org/committees/bcbs/basel-framework/standard/mar/23/inforce/2023-01-01/published/2020-03-27.
- Basel Framework, chapter MAR12, paragraphs MAR12.1 to MAR12.5, and chapter MAR30, paragraph MAR30.4.
- Basel Framework, chapter MAR31, paragraphs MAR31.12 to MAR31.16, and chapter MAR33, paragraphs MAR33.13, MAR33.16, MAR33.17 and MAR33.43.
- Basel Framework, chapter RBC25, paragraphs RBC25.18 to RBC25.29, https://www.bis.org/committees/bcbs/basel-framework/standard/rbc/25/inforce/2023-01-01/published/2020-03-27.
- European Banking Authority, *Results from the 2025 market risk benchmarking exercise, Part 1: IMA*, EBA/REP/2026/11, June 2026.
- European Commission, Delegated Regulation (EU) 2026/1221 of 4 June 2026 (document C(2026) 3647 final), Articles 495i to 495k.
- Prudential Regulation Authority, CP9/26, *Basel 3.1: Adjustments to the internal model approach for market risk*, 19 June 2026.
- Office of the Comptroller of the Currency, Federal Reserve Board and FDIC, proposed rule, *Federal Register* volume 91, 27 March 2026, document 2026-05959, impact analysis.
- European Central Bank, *Targeted Review of Internal Models: project report*, April 2021.

## In this repo and The-Distinguished-Engineer

- [FRTB: Implementation Challenges and Desk Strategy](../17-Regulatory-Capital-Basel-and-FRTB/13-FRTB-Implementation-Challenges-and-Desk-Strategy.md) is the overview this note deepens, and [Capital-Aware Trading, KVA and RWA Limits](../17-Regulatory-Capital-Basel-and-FRTB/20-Capital-Aware-Trading-KVA-and-RWA-Limits.md) covers how the capital cost reaches the trader.
- [IMA Capital Aggregation and the SA Floor](21-IMA-Capital-Aggregation-and-SA-Floor.md) derives the break-even and the output floor effect used here.
- [The PLA Test in Practice](19-PLA-Test-in-Practice.md) and [Backtesting and the Capital Multiplier](20-Backtesting-and-the-Capital-Multiplier.md) cover the tests that desk structure is judged against.
- [FRTB Engine Capstone](28-FRTB-Engine-Capstone.md) and [Sensitivity Definitions and CRIF](04-Sensitivity-Definitions-and-CRIF.md) cover the standardised inputs.
- [frtb_25_capital_optimisation.py](code/frtb_25_capital_optimisation.py) prints and asserts every number in this note.
