---
type: concept
track: [quant-risk, quant-dev]
tier: advanced
status: solid
prereqs: [capital-rwa-and-the-basel-framework, basel-i-ii-2.5-iii-iv-evolution, frtb-trading-and-banking-book-boundary, frtb-sensitivities-based-method-delta, frtb-internal-model-approach-es]
est_hours: 4
sources: [Basel Framework MAR10 MAR11 MAR12 MAR20 MAR30 MAR31 MAR32 MAR33 MAR40 MAR50 MAR90 MAR99 RBC20 RBC25 CRE20 (versions in force read on bis.org on 4 December 2026), BCBS d219 Fundamental review of the trading book (3 May 2012), BCBS d265 A revised market risk framework (31 October 2013), BCBS d305 Fundamental review of the trading book outstanding issues (December 2014), BCBS d352 Minimum capital requirements for market risk (14 January 2016), BCBS d395 FAQs on market risk capital requirements (26 January 2017), BCBS d408 Simplified alternative to the standardised approach (29 June 2017), BCBS press release of 7 December 2017 on finalising Basel III, BCBS d436 Revisions to the minimum capital requirements for market risk (22 March 2018), BCBS FAQs on market risk capital requirements (22 March 2018), BCBS d457 Minimum capital requirements for market risk (14 January 2019) and press release of 14 January 2019, BCBS d503 Basel Framework FAQs (5 June 2020)]
---

# FRTB Map and How to Read MAR

## TL;DR

- FRTB is not one document: it is the MAR standard of the consolidated Basel Framework, chapters MAR10 to MAR33 plus MAR40 (simplified approach), with MAR50 (CVA) beside it, MAR90 (transition) and MAR99 (guidance), and the boundary in RBC25.
- Every market risk capital number becomes RWA by one multiplier, 12.5, the reciprocal of the 8% minimum (MAR20.1, MAR33.46, MAR40.1, MAR50, RBC20.1), and enters the bank's RWA beside credit and operational risk, subject to the 72.5% output floor (RBC20.4).
- The standardised approach is the simple sum of three pieces: sensitivities-based method, default risk capital and residual risk add-on (MAR20.4); every bank computes it, including every IMA bank, for all desks together and for each model desk standalone (MAR11.8).
- The IMA is granted desk by desk (MAR12, MAR30.4) and kept quarter by quarter through backtesting, the PLA test and the risk factor eligibility test (MAR30.4, MAR32, MAR33.44).
- The text in force was built from d352 (January 2016) and d457 (January 2019), whose revisions cut the estimated capital increase over Basel 2.5 from about 40% to about 22% (BCBS press release, 14 January 2019).
- Read MAR like a statute: paragraph, footnotes, then the FAQs printed under it, which clarify the text without changing it.

## Learning objectives

- Locate any FRTB rule in the right MAR or RBC chapter and paragraph, and know which chapters a given team works from.
- Trace a capital number from sensitivities or P&L vectors to RWA and to the bank-wide capital ratio, including the output floor.
- Explain the 2012 to 2019 revision history and what changed between d352 and d457.
- Read a paragraph, its footnotes and its FAQs, and tell a rule from a clarification and from a national choice.
- Use the glossary and the study path of this section to plan the rest of the course.

## Core concepts

### The map

The market risk standard (MAR) of the consolidated Basel Framework has 15 chapters, all effective 1 January 2023 in the versions read on bis.org on 4 December 2026.

| Chapter | Title | What a practitioner uses it for | Notes here |
| :--- | :--- | :--- | :--- |
| RBC25 | Boundary between the banking book and the trading book | Which instruments are in scope, reclassification, internal risk transfers | [02](02-Scope-Boundary-and-Internal-Risk-Transfers.md) |
| MAR10 | Market risk terminology | Definitions: HPL, APL, RTPL, real price, standalone | this note |
| MAR11 | Definitions and application of market risk | Scope, structural FX, choice of method, who must compute the SA | [02](02-Scope-Boundary-and-Internal-Risk-Transfers.md) |
| MAR12 | Definition of trading desk | The unit of model approval | [03](03-Trading-Desks-and-Model-Approval.md) |
| MAR20 | SA: general provisions and structure | SA = SbM + DRC + RRAO, monthly reporting, correlation trading portfolio | [04](04-Sensitivity-Definitions-and-CRIF.md), [28](28-FRTB-Engine-Capstone.md) |
| MAR21 | SA: sensitivities-based method | Delta, vega, curvature, buckets, risk weights, correlations | [04](04-Sensitivity-Definitions-and-CRIF.md), [05](05-GIRR-Delta-in-Full.md), [06](06-Credit-Spread-Risk-Non-Securitisation-and-Securitisation.md), [07](07-Equity-Commodity-and-FX-Delta-in-Full.md), [08](08-Vega-Risk-in-Depth.md), [09](09-Curvature-Risk-in-Depth.md), [10](10-SBM-Aggregation-Correlation-Scenarios-and-Allocation.md) |
| MAR22 | SA: default risk capital requirement | Jump-to-default, netting, hedge benefit ratio | [11](11-Standardised-DRC-in-Full.md) |
| MAR23 | SA: residual risk add-on | Exotic and other residual risks | [12](12-Residual-Risk-Add-On-in-Practice.md) |
| MAR30 | IMA: general provisions | Approval, qualitative standards, validation, stress testing | [03](03-Trading-Desks-and-Model-Approval.md), [27](27-Model-Validation-and-Supervisory-Review.md) |
| MAR31 | IMA: model requirements | Risk factors, the risk factor eligibility test | [16](16-Risk-Factor-Eligibility-Test-and-Modellability-Data.md) |
| MAR32 | IMA: backtesting and PLA test | Bank-wide and desk backtesting, PLA zones | [19](19-PLA-Test-in-Practice.md), [20](20-Backtesting-and-the-Capital-Multiplier.md) |
| MAR33 | IMA: capital requirements calculation | ES, liquidity horizons, stress calibration, SES, DRC, aggregation | [14](14-IMA-Expected-Shortfall-and-Liquidity-Horizons.md), [15](15-Stressed-Calibration-and-Reduced-Risk-Factor-Set.md), [17](17-NMRF-Stress-Scenario-Capital.md), [18](18-IMA-Default-Risk-Charge-Model.md), [21](21-IMA-Capital-Aggregation-and-SA-Floor.md) |
| MAR40 | Simplified standardised approach | The recalibrated Basel II method for small books | [13](13-Simplified-Standardised-Approach.md) |
| MAR50 | Credit valuation adjustment framework | BA-CVA and SA-CVA, the other half of "market risk RWA" | [22](22-FRTB-and-CVA-Interaction.md) |
| MAR90 | Transitional arrangements | PLA Pillar 1 consequences from 1 January 2024 | this note |
| MAR99 | Guidance on use of the IMA | Backtesting statistics, the zone boundaries, modellability examples | [16](16-Risk-Factor-Eligibility-Test-and-Modellability-Data.md), [20](20-Backtesting-and-the-Capital-Multiplier.md) |

MAR21 was last updated on 23 March 2026 and MAR30 and MAR40 on 5 July 2024; the other chapters carry a 2020 publication of the 2023 version (27 March, 5 June, or 8 July for MAR50).
A team's daily reading list follows its job: a risk-methodology team lives in MAR21 to MAR23 and MAR33, model validation in MAR30 and MAR32, regulatory reporting in MAR20.2 and MAR33.44, and the trading book control function in RBC25 and MAR12.

### How capital flows to RWA

Under the standardised approach:

$$
\text{SA} = \text{SbM} + \text{DRC} + \text{RRAO} \qquad (\text{MAR20.4})
$$

$$
\text{SbM} = \max_{s \in \{\text{medium}, \text{high}, \text{low}\}} \sum_{\text{risk class}} \left(\text{Delta}_s + \text{Vega}_s + \text{Curvature}_s\right) \qquad (\text{MAR21.7})
$$

Under the IMA the aggregate is (MAR33.41 to MAR33.45, and [note 21](21-IMA-Capital-Aggregation-and-SA-Floor.md)):

$$
\text{IMA}_{G,A} = C_A + \text{DRC}, \qquad C_A = \max\left(\text{IMCC}_{t-1} + \text{SES}_{t-1},\ m_c \cdot \overline{\text{IMCC}} + \overline{\text{SES}}\right)
$$

$$
\text{ACR}_{\text{total}} = \min\left(\text{IMA}_{G,A} + \text{surcharge} + C_U,\ \text{SA}_{\text{all desks}}\right) + \max\left(0,\ \text{IMA}_{G,A} - \text{SA}_{G,A}\right)
$$

Either way, risk-weighted assets are 12.5 times the capital requirement (MAR20.1 for the SA, MAR33.46 for the IMA, MAR40.1 for the simplified approach, and the same multiplier for CVA in MAR50).
Because $12.5 \times 8\% = 1$, an RWA of $12.5K$ needs total capital of exactly $K$ at the 8% minimum of RBC20.1: the multiplier only converts a capital number into the RWA currency in which credit and operational risk are expressed.
RBC20.9 then defines market risk RWA as the trading book and banking book FX and commodity RWA from MAR20 to MAR23, MAR30 to MAR33 or MAR40, plus CVA RWA from MAR50.
Finally RBC20.4 sets the RWA used in the ratios as the larger of the bank's own-approach RWA and 72.5% of the RWA under the standardised approaches only, the output floor.
For an IMA bank the market risk input to the floor base is the standardised approach, not the model (RBC20.11(5)), which is the all-desk SA that MAR11.8(1) already makes it compute.

### Who must compute what (MAR11.7 to MAR11.9)

- Every bank computes the SA unless its supervisor allows the simplified approach of MAR40 (MAR11.8).
- Indicative criteria for the simplified approach: not a G-SIB, no IMA desk, no correlation trading positions; the supervisor can still demand the full SA (MAR11.7).
- An IMA bank also computes the SA for all instruments across all desks, and for each IMA-eligible desk as a standalone regulatory portfolio, as the fallback and the benchmark (MAR11.8).
- Securitisation exposures and fund investments that cannot be looked through stay on the SA (MAR11.9); securitisations may not sit on an IMA desk at all (FAQ2 to MAR30.4).
- The SA is reported monthly (MAR20.2); IMA eligibility tests run quarterly (MAR30.4(3)(c), MAR33.44) and the IMA capital averages are computed at quarter end (MAR33.44).

### The revision history, 2012 to 2019

| Date | Document | What it did |
| :--- | :--- | :--- |
| 3 May 2012 | d219, *Fundamental review of the trading book* (consultative) | Opened the review: a more objective boundary, expected shortfall, desk-level model approval |
| 31 October 2013 | d265, *A revised market risk framework* (consultative) | Detailed proposals with liquidity horizons and a revised SA |
| December 2014 | d305, *Outstanding issues* (consultative) | Remaining design questions, including the SA |
| 14 January 2016 | d352, *Minimum capital requirements for market risk* | The first final standard: revised boundary, IMA, SA, ES under stress, market illiquidity; effective 1 January 2019 |
| 26 January 2017 | d395, FAQs | First interpretive answers |
| 29 June 2017 | d408, *Simplified alternative to the standardised approach* (consultative) | A reduced SbM for small banks, or a recalibrated Basel II method |
| 7 December 2017 | Basel III finalisation press release | Implementation moved from 2019 to 1 January 2022, with a review of the calibration of both approaches |
| 22 March 2018 | d436, *Revisions to the minimum capital requirements for market risk* (consultative), and updated FAQs | SA risk sensitivity and GIRR, equity and FX recalibration, revised desk assessment, risk factor eligibility, scope clarifications |
| 14 January 2019 | d457, *Minimum capital requirements for market risk* | The standard in force today; corrected version 25 February 2019 |
| 27 March 2020 | GHOS deferral | Implementation moved to 1 January 2023 |

The changes from d352 to d457 that a practitioner sees every day:

- The simplified standardised approach became a recalibrated Basel II standardised approach with scaling factors 1.30, 3.50, 1.90 and 1.20 for interest rate, equity, commodity and FX risk (MAR40.2), not the reduced SbM d408 had floated.
- GIRR, FX and some CSR risk weights were recalibrated (MAR21.42, MAR21.53, MAR21.87); the bank's optional $\sqrt 2$ reduction for specified currencies and pairs was already in d352 and was kept, with FX extended to first-order crosses of the specified pairs (MAR21.44, MAR21.88).
- The P&L attribution test was rebuilt on two metrics, Spearman correlation and the Kolmogorov-Smirnov distance, with an amber zone that keeps a desk on the IMA under a capital surcharge (MAR32.42 to MAR32.44, MAR33.45).
- The risk factor eligibility test was clarified, including the 24 observations with no 90-day period of fewer than four, or 100 observations (MAR31.13).
- The capital estimate: the 2019 framework was expected to raise total market risk capital by a weighted average of about 22% over Basel 2.5, against about 40% for the 2016 version (BCBS press release, 14 January 2019).

The 1,096 days between d352 and d457 and the 1,461 days between the first and the final go-live date (1 January 2019 to 1 January 2023) explain why many banks ran FRTB as reporting-only for years before capital became binding; [note 23](23-Global-Implementation-Status-2026.md) has the jurisdictions.

### How to read a MAR paragraph

1. Cite at paragraph level, with sub-paragraph and footnote: MAR21.44, MAR22.12(4), footnote 3 to MAR21.8.
2. Read the footnotes: several rules live there, such as the interpolation rule for tenors (footnote 3 to MAR21.8) and the two-stage default risk approval (footnote 1 to MAR32.19).
3. Read the FAQs printed under the paragraph: the Basel Committee publishes them "to help promote consistent interpretation of the framework" (d503, 5 June 2020) and the consolidated framework shows them directly underneath the paragraphs they relate to.
   An FAQ clarifies the text; when an FAQ and a later paragraph seem to differ, record both and the reading you apply ([note 15](15-Stressed-Calibration-and-Reduced-Risk-Factor-Set.md) has the MAR33.5 FAQ against MAR33.7 on stress periods).
4. Check the version: the Basel Framework keeps every chapter version with its effective date, and the national rule may follow an older or a newer text.
5. Separate the Basel standard from the national rule: the EU's CRR3, the UK's PRA Rulebook and the US proposal number the same requirements differently and add their own choices (notes [02](02-Scope-Boundary-and-Internal-Risk-Transfers.md), [03](03-Trading-Desks-and-Model-Approval.md) and [23](23-Global-Implementation-Status-2026.md)).
6. Watch for formulas that differ from the words: MAR33.41 says "weighted average" but its formula uses plain averages, and MAR33.17 adds SES terms linearly; an engine must document which it implements.
7. Watch for discretions written into the text, and whose they are: the $\sqrt 2$ election is the bank's (MAR21.44), while zero sovereign DRC risk weights (MAR22.7) and the dealer exception for capital instruments (MAR11.5) are national discretions.

### Glossary

| Term | Meaning | Source |
| :--- | :--- | :--- |
| Market risk | Risk of losses in on- and off-balance sheet positions from movements in market prices | MAR10.1 |
| Trading desk | Group of traders or trading accounts following defined strategies; the unit of model approval | MAR10.3, MAR12.1 |
| Pricing model | Model that values an instrument or its change as a function of risk factors | MAR10.4 |
| Look-through | Capitalising underlyings of an index, multi-underlying option or fund as if held directly | MAR10.8 |
| Risk factor, risk position, bucket, risk class | The SbM vocabulary; the seven risk classes are GIRR, CSR non-securitisation, CSR securitisation non-CTP, CSR CTP, equity, commodity, FX | MAR10.9 to MAR10.12 |
| Delta, vega, curvature | Linear sensitivity, implied volatility sensitivity, loss beyond delta under up and down shocks | MAR10.14 to MAR10.16 |
| SbM | Sensitivities-based method | MAR21 |
| DRC | Default risk capital: jump-to-default risk, standardised (MAR22) or modelled (MAR33.18 onward) | MAR22, MAR33 |
| RRAO | Residual risk add-on: 1.0% or 0.1% of gross notional | MAR23 |
| CTP | Correlation trading portfolio | MAR20.5 |
| VaR, ES | Value at risk; expected shortfall, the average loss beyond VaR at a confidence level | MAR10.17, MAR10.18 |
| JTD | Jump-to-default: loss from a sudden default | MAR10.19 |
| Liquidity horizon | Time to exit or hedge a position in stressed markets without moving prices | MAR10.20 |
| Offset, hedge, diversification | Netting in one risk factor; counterbalancing correlated positions; portfolio risk reduction | MAR10.21 to MAR10.24 |
| Standalone | Capitalised in a discrete, non-diversifiable portfolio | MAR10.25 |
| Real price | Price of an actual bank transaction, an arm's length transaction or a firm quote | MAR10.26 |
| Modellable risk factor, NMRF | Risk factor that passes, or fails, the eligibility test | MAR10.27, MAR31.12 |
| RFET | Risk factor eligibility test | MAR31.12 to MAR31.24 |
| Backtesting | Comparing one-day VaR with APL and HPL | MAR10.28, MAR32.4 |
| PLA test | Comparing RTPL with HPL by desk | MAR10.29, MAR32.20 |
| APL, HPL, RTPL | Actual P&L; hypothetical P&L on static positions; risk-theoretical P&L from the risk model | MAR10.31 to MAR10.33 |
| IMCC | Internally modelled capital charge: ES mixed from unconstrained and constrained parts with $\rho = 0.5$ | MAR33.15 |
| SES | Stress scenario capital for NMRFs | MAR33.16, MAR33.17 |
| $C_A$, $C_U$ | Capital of eligible IMA desks; SA capital of out-of-scope or ineligible desks | MAR33.40, MAR33.41 |
| $m_c$ | IMA multiplier, 1.5 plus backtesting and qualitative add-ons | MAR33.42 |
| IRT | Internal risk transfer between books or desks | RBC25.18 |
| Output floor | 72.5% of standardised RWA as a floor on total RWA | RBC20.4 |

### Study path through this section

| Block | Notes | Goal |
| :--- | :--- | :--- |
| Scope | 01 map (this note), [02 boundary and IRTs](02-Scope-Boundary-and-Internal-Risk-Transfers.md), [03 desks and model approval](03-Trading-Desks-and-Model-Approval.md) | Know what is in scope and who decides the method |
| Standardised approach | [04 sensitivities and CRIF](04-Sensitivity-Definitions-and-CRIF.md), [05 GIRR](05-GIRR-Delta-in-Full.md), [06 CSR](06-Credit-Spread-Risk-Non-Securitisation-and-Securitisation.md), [07 equity commodity and FX](07-Equity-Commodity-and-FX-Delta-in-Full.md), [08 vega](08-Vega-Risk-in-Depth.md), [09 curvature](09-Curvature-Risk-in-Depth.md), [10 aggregation](10-SBM-Aggregation-Correlation-Scenarios-and-Allocation.md), [11 DRC](11-Standardised-DRC-in-Full.md), [12 RRAO](12-Residual-Risk-Add-On-in-Practice.md), [13 simplified approach](13-Simplified-Standardised-Approach.md) | Compute the SA by hand and by engine |
| Internal models | [14 ES and liquidity horizons](14-IMA-Expected-Shortfall-and-Liquidity-Horizons.md), [15 stressed calibration](15-Stressed-Calibration-and-Reduced-Risk-Factor-Set.md), [16 RFET](16-Risk-Factor-Eligibility-Test-and-Modellability-Data.md), [17 NMRF](17-NMRF-Stress-Scenario-Capital.md), [18 IMA DRC](18-IMA-Default-Risk-Charge-Model.md), [19 PLA](19-PLA-Test-in-Practice.md), [20 backtesting](20-Backtesting-and-the-Capital-Multiplier.md), [21 aggregation and SA floor](21-IMA-Capital-Aggregation-and-SA-Floor.md) | Compute IMA capital and keep desks eligible |
| Interaction and practice | [22 CVA](22-FRTB-and-CVA-Interaction.md), [23 implementation status](23-Global-Implementation-Status-2026.md), [24 technology and vendors](24-FRTB-Technology-Data-and-Vendors.md), [25 capital optimisation](25-Capital-Optimisation-and-Desk-Strategy.md), [26 reporting and Pillar 3](26-Regulatory-Reporting-and-Pillar-3-Disclosure.md), [27 model validation](27-Model-Validation-and-Supervisory-Review.md) | Run FRTB inside a bank |
| Synthesis | [28 engine capstone](28-FRTB-Engine-Capstone.md), [29 problem set](29-FRTB-Problem-Set.md) | Put it together |

Read 01 to [04](04-Sensitivity-Definitions-and-CRIF.md) first, then either the SA block (risk methodology, regulatory reporting) or the IMA block (model development, validation), and finish with [27](27-Model-Validation-and-Supervisory-Review.md), [28](28-FRTB-Engine-Capstone.md) and [29](29-FRTB-Problem-Set.md).
The generated table in [the section README](README.md) lists every note with its tier, hours and card count.

## Worked examples

All numbers are printed and asserted by [code/frtb_01_map.py](code/frtb_01_map.py).
The portfolio and the bank are hypothetical; the reporting currency is USD.

### Example 1: a four-line portfolio from sensitivities to RWA

The book holds two USD swaps with GIRR sensitivities of +200,000,000 at 5 years and -150,000,000 at 10 years (PV01s of +20,000 and -15,000 per basis point), a senior BBB bond of issuer ACME with a CSR sensitivity of -5,000,000 at 5 years (bucket 4), the bond's default risk (notional 10,000,000, market value 9,800,000, 5-year maturity), a weather swap with 20,000,000 notional and a CMS spread option with 50,000,000 notional.

- GIRR: both tenors carry 1.1% (MAR21.42), divided by $\sqrt 2$ for USD (MAR21.44), and $\rho = \max(e^{-3\% \times 5/5}, 40\%) = 0.970446$ (MAR21.46).
  The three correlation scenarios of MAR21.6 give $K_b$ of 508,461 (medium), 388,909 (high, $\rho = 100\%$) and 604,827 (low, $\rho = \max(2\rho - 1, 0.75\rho)$).
- CSR: one risk factor, so $K_b = 3.0\% \times 5{,}000{,}000 = 150{,}000$ in every scenario (MAR21.53 Table 4).
- Scenario totals are 658,461, 538,909 and 754,827, so SbM = 754,827: the low scenario binds because the two swaps offset, and less correlation means less offset.
- DRC: $JTD = 75\% \times 10{,}000{,}000 - 200{,}000 = 7{,}300{,}000$ (MAR22.11, MAR22.12), maturity scaling capped at one (MAR22.15), times 6% for BBB (MAR22.24): 438,000.
- RRAO: $1\% \times 20{,}000{,}000 + 0.1\% \times 50{,}000{,}000 = 250{,}000$ (MAR23.8).
- SA = 754,827 + 438,000 + 250,000 = 1,442,827, and RWA = 12.5 x 1,442,827 = 18,035,335.

The engine's `standardised_capital` returns the same numbers, each checked against a hand calculation with parameters typed from the text.

### Example 2: the 12.5 multiplier

$12.5 \times 8\% = 1$, so 18,035,335 of RWA needs 1,442,827 of total capital at the 8% minimum: the capital requirement itself.
A CET1 requirement of 4.5% on the same RWA is 811,590 and the conservation buffer adds 2.5%, but those percentages apply to total RWA, not to market risk separately (RBC20.1 and its footnote).

### Example 3: market risk RWA inside the output floor

A hypothetical bank has 900,000,000 of credit RWA from its IRB models, 1,450,000,000 of credit RWA under the standardised approach, 120,000,000 of operational risk RWA, and the 18,035,335 of market risk RWA above.

- Own-approach RWA: 900,000,000 + 18,035,335 + 120,000,000 = 1,038,035,335.
- Floor: 72.5% x (1,450,000,000 + 18,035,335 + 120,000,000) = 72.5% x 1,588,035,335 = 1,151,325,618.
- The floor binds and adds 113,290,283 of RWA.

While the floor binds, one more unit of market risk RWA raises total RWA by 0.725, not 1: market risk capital efforts are worth less at a floor-bound bank, and an IMA bank's floor contribution is its SA number, not its model number.
Ignore the transitional percentages of RBC90 here; [note 23](23-Global-Implementation-Status-2026.md) has the dates by jurisdiction.

### Example 4: reading three paragraphs together

Question: may an IMA bank leave a desk out of model scope because the SA is cheaper for it?
MAR30.4(2)(b) says no: a bank "must not nominate trading desks to be out-of-scope for model approval due to capital requirements for a particular trading desk determined using the standardised approach being lower than those determined using the IMA".
MAR30.4(2)(d) adds that a desk not nominated at approval is ineligible for at least one year, and MAR11.8 that the standalone SA of each eligible desk is computed anyway, so the supervisor can see the comparison.
[Note 03](03-Trading-Desks-and-Model-Approval.md) shows how the ECB asks for that comparison in practice.

## Pitfalls

- Citing the 2016 text (d352) or a consultative paper for a rule: only the consolidated MAR in force is the Basel standard, and national law is the binding rule.
- Treating the FAQ as optional: it is how the Committee says the text is to be read, and supervisors examine against it.
- Forgetting that CVA RWA is part of market risk RWA in RBC20.9 but is computed in MAR50 with its own rules, and that eligible CVA hedges leave the market risk calculation (RBC25.30).
- Assuming an IMA bank skips the SA: it computes it monthly for all desks and per eligible desk standalone (MAR11.8, MAR20.2).
- Reading 12.5 as a penalty: it is $1/8\%$, a unit conversion.
- Treating the SA total as additive across desks: SbM and DRC diversify across desks, so the sum of desk-level SA numbers exceeds the bank-level SA ([note 28](28-FRTB-Engine-Capstone.md) shows the gap).
- Confusing the backtesting multiplier of MAR32.9 with the 12.5 RWA multiplier: the first scales IMCC inside $C_A$, the second converts capital to RWA.
- Quoting the QIS impact figures as a forecast for a bank: they are sample-based weighted averages from the Committee's monitoring.

## Interview questions

> [!question]- frtb-map-chapters | Name the MAR chapters that make up FRTB and say what each covers.
> MAR10 terminology, MAR11 scope and methods, MAR12 trading desk, MAR20 to MAR23 the standardised approach (structure, SbM, DRC, RRAO), MAR30 to MAR33 the IMA (general provisions, model requirements, backtesting and PLA, capital calculation), MAR40 the simplified approach, MAR50 CVA, MAR90 transition, MAR99 guidance.
> The boundary is in RBC25, outside MAR.

> [!question]- frtb-map-rwa-multiplier | Why is market risk RWA 12.5 times the capital requirement?
> Because 12.5 is $1/8\%$: the 8% total capital minimum of RBC20.1 applied to 12.5K returns exactly K.
> The multiplier puts the market risk requirement in the same RWA units as credit and operational risk (MAR20.1, MAR33.46, MAR40.1).

> [!question]- frtb-map-sa-structure | What are the components of the standardised approach and how are they combined?
> SbM plus DRC plus RRAO, a simple sum (MAR20.4).
> SbM itself is delta plus vega plus curvature per risk class, summed across classes under each of three correlation scenarios, with the largest scenario total taken (MAR21.7).

> [!question]- frtb-map-ima-bank-sa | Which standardised calculations must an IMA bank run?
> The SA for all instruments across all desks, whether or not they are IMA-eligible, and the SA for each IMA-eligible desk as a standalone portfolio (MAR11.8).
> These give the fallback for desks that fail the tests, the benchmark for the model, the $\text{SA}_{\text{all desks}}$ cap in the aggregation formula and the output floor input.

> [!question]- frtb-map-ssa-criteria | Which banks may use the simplified standardised approach?
> Those allowed by their supervisor, with indicative criteria: not a G-SIB, no IMA desk and no correlation trading positions (MAR11.7).
> The supervisor can still require the full SA for complex or sizeable risks.

> [!question]- frtb-map-floor-marginal | A bank's output floor binds. By how much does one unit of extra market risk RWA raise its total RWA?
> By 0.725.
> Total RWA is $0.725 \times$ standardised RWA, and an SA bank's market risk RWA enters that base one for one (RBC20.4).
> In the example, the floor of 1,151,325,618 exceeds own-approach RWA of 1,038,035,335.

> [!question]- frtb-map-impact | What capital impact did the Basel Committee estimate for the 2019 framework?
> A weighted average increase of about 22% in total market risk capital over Basel 2.5, against about 40% for the 2016 framework (BCBS press release, 14 January 2019).
> Both are sample-based estimates, not predictions for a given bank.

> [!question]- frtb-map-history | Give the main documents of the FRTB revision history with dates.
> d219 consultative (May 2012), d265 consultative (October 2013), d305 outstanding issues (December 2014), d352 standard (14 January 2016), d395 FAQs (January 2017), d408 simplified alternative (June 2017), d436 consultative revisions (22 March 2018), d457 standard (14 January 2019).
> Go-live moved from 1 January 2019 to 1 January 2022 (December 2017) and to 1 January 2023 (March 2020).

> [!question]- frtb-map-d352-to-d457 | What changed from the 2016 standard to the 2019 standard?
> A simplified standardised approach for small books, clarified scope, refined FX and index treatment, recalibrated GIRR, FX and some CSR risk weights, a revised desk-level assessment (the PLA test with Spearman and KS metrics and an amber zone) and revised risk factor eligibility requirements (d457 summary).

> [!question]- frtb-map-faq-status | What is the status of a Basel FAQ?
> It clarifies how the standard is to be read, published "to help promote consistent interpretation of the framework" (d503), and is shown directly under the paragraph it relates to in the consolidated framework.
> Treat it as part of the reading of the paragraph; where it seems to conflict with another paragraph, document both and the reading applied.

> [!question]- frtb-map-mar90 | What does MAR90 say?
> The PLA test runs from 1 January 2023 and its outcomes are used for Pillar 2 from that date; the Pillar 1 consequences of the amber and red zones (MAR32.43, MAR32.44, MAR33.43) apply from 1 January 2024 (MAR90.1).

> [!question]- frtb-map-hpl-rtpl | Define APL, HPL and RTPL.
> APL: the actual daily P&L, including intraday trading and new deals, excluding fees, commissions and separately capitalised or CET1-deducted valuation adjustments (MAR10.31).
> HPL: end-of-previous-day positions revalued at today's market data (MAR10.32).
> RTPL: the P&L predicted by the desk's risk management model with all its risk factors, including NMRFs (MAR10.33).

> [!question]- frtb-map-real-price | What counts as a real price?
> A price from an actual transaction by the bank, an actual transaction between other arm's length parties such as on an exchange, or a firm quote at which the bank could transact (MAR10.26).

> [!question]- frtb-map-standalone | What does "standalone" mean in MAR?
> Risk positions booked in a discrete, non-diversifiable portfolio whose risk can neither offset nor be offset by other positions (MAR10.25).
> It is the treatment of the GIRR internal risk transfer desk (RBC25.25(3)) and of each eligible desk's SA benchmark (MAR11.8).

> [!question]- frtb-map-two-multipliers | Which two multipliers appear in IMA capital and what does each do?
> $m_c$, at least 1.5 plus backtesting and qualitative add-ons, scales the average IMCC inside $C_A$ (MAR33.41, MAR33.42, MAR32.9).
> 12.5 converts the final capital requirement into RWA (MAR33.46).

> [!question]- frtb-map-cva-in-market-rwa | Is CVA part of market risk RWA?
> Yes in the RWA sum: RBC20.9 defines market risk RWA as the MAR20 to MAR40 trading book RWA plus CVA RWA from MAR50.
> But CVA has its own approaches and eligible CVA hedges are removed from the market risk calculation (RBC25.30).

> [!question]- frtb-map-reporting-frequency | How often are the SA and the IMA tests run?
> The SA is calculated and reported monthly (MAR20.2).
> Backtesting and the PLA test update desk eligibility quarterly, the RFET and the stress period are refreshed quarterly, and the 60-day and 12-week averages are needed at quarter end (MAR30.4(3)(c), MAR33.44).

> [!question]- frtb-map-low-scenario | In the example, why does the low correlation scenario bind for two USD swaps?
> The 5-year and 10-year sensitivities have opposite signs, so correlation produces offset: high correlation (100%) gives 388,909, medium 508,461, low 604,827.
> Less correlation means less hedge benefit, so the low scenario is the largest and sets SbM with the CSR line.

## Further reading

- Basel Committee on Banking Supervision, *The Basel Framework*, MAR10 to MAR99, RBC20, RBC25 (bis.org, read 4 December 2026).
- Basel Committee on Banking Supervision, *Minimum capital requirements for market risk*, January 2019 (d457), its explanatory note and the press release of 14 January 2019.
- Basel Committee on Banking Supervision, *Minimum capital requirements for market risk*, January 2016 (d352).
- Basel Committee on Banking Supervision, *Revisions to the minimum capital requirements for market risk*, consultative document, March 2018 (d436).
- Basel Committee on Banking Supervision, *Fundamental review of the trading book*, May 2012 (d219), and *A revised market risk framework*, October 2013 (d265).

## In this repo and The-Distinguished-Engineer

- [Capital, RWA and the Basel Framework](../17-Regulatory-Capital-Basel-and-FRTB/01-Capital-RWA-and-the-Basel-Framework.md) and [Basel I to IV evolution](../17-Regulatory-Capital-Basel-and-FRTB/02-Basel-I-II-2.5-III-IV-Evolution.md) - the overview layer.
- [Scope, Boundary and Internal Risk Transfers](02-Scope-Boundary-and-Internal-Risk-Transfers.md) and [Trading Desks and Model Approval](03-Trading-Desks-and-Model-Approval.md) - the next two notes.
- [Sensitivity Definitions and CRIF](04-Sensitivity-Definitions-and-CRIF.md) and [FRTB Engine Capstone](28-FRTB-Engine-Capstone.md) - the SA end to end.
- [Global Implementation Status](23-Global-Implementation-Status-2026.md) - which text binds where.
- [code/frtb_01_map.py](code/frtb_01_map.py) - every number in this note.
