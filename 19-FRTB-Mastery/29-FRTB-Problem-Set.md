---
type: problem-set
track: [quant-risk, quant-dev]
tier: senior
status: solid
prereqs: [frtb-map-and-how-to-read-mar, scope-boundary-and-internal-risk-transfers, trading-desks-and-model-approval, sensitivity-definitions-and-crif, girr-delta-in-full, credit-spread-risk-non-securitisation-and-securitisation, equity-commodity-and-fx-delta-in-full, vega-risk-in-depth, curvature-risk-in-depth, sbm-aggregation-correlation-scenarios-and-allocation, standardised-drc-in-full, residual-risk-add-on-in-practice, simplified-standardised-approach, ima-expected-shortfall-and-liquidity-horizons, stressed-calibration-and-reduced-risk-factor-set, risk-factor-eligibility-test-and-modellability-data, nmrf-stress-scenario-capital, ima-default-risk-charge-model, pla-test-in-practice, backtesting-and-the-capital-multiplier, ima-capital-aggregation-and-sa-floor, frtb-and-cva-interaction, global-implementation-status-2026, frtb-technology-data-and-vendors, capital-optimisation-and-desk-strategy, regulatory-reporting-and-pillar-3-disclosure, model-validation-and-supervisory-review, frtb-engine-capstone]
est_hours: 10
sources: [Basel Framework MAR21 MAR22 MAR23 MAR31 MAR32 MAR33 MAR40 MAR50 MAR99 and RBC20 RBC25 (versions effective 1 January 2023 as cited paragraph by paragraph in notes 01 to 28 of this section and read there on bis.org on 4 December 2026), Commission Delegated Regulation (EU) 2024/397 on the stress scenario risk measure (as cited in note 17), PRA CP9/26 Basel 3.1 adjustments to the internal model approach for market risk (19 June 2026 - as cited in notes 16 and 21), PRA Rulebook Trading Book (CRR) Part Article 104a (as cited in note 02), US joint proposal on regulatory capital rules (Federal Register 27 March 2026 - as cited in notes 02 and 13 and 21), Vasicek (2002) The distribution of loan portfolio value - Risk 15(12), Kupiec (1995) Techniques for verifying the accuracy of risk measurement models - Journal of Derivatives 3(2)]
---

# FRTB Problem Set

## TL;DR

- Thirty-six problems of the kind a senior market-risk quant, model validator or FRTB developer is asked, covering every block of this section: the sensitivities-based method by hand, default risk, the residual add-on, the simplified approach, every step of the internal models approach, the boundary, CVA and the EU, UK and US variants.
- Most wrong answers come from six habits: netting what the rule does not net, forgetting that the largest of three scenarios is taken on the total, treating the aggregation formulas as norms, scaling the whole ES by one horizon, reading a threshold as inclusive, and adding desk numbers.
- The numbers to carry in your head: $\sqrt{2}$ for specified currencies and pairs, $\gamma = 50\%$ for GIRR and $60\%$ for FX, LGD 100/75/25, RRAO 1.0% and 0.1%, ES at 97.5%, horizons 10/20/40/60/120, $\rho = 0.5$ in IMCC and $0.6$ in SES, 24 and 100 in the RFET, 0.80/0.70 and 0.09/0.12 in the PLA test, 5 and 10 exceptions, $m_c \ge 1.5$, and the 72.5% output floor.
- Every answer is computed twice by [frtb_29_problem_set.py](code/frtb_29_problem_set.py): by `frtb_engine` and by an independent route (the MAR formula as a plain loop, exact fractions, brute force over the definition, a closed form, or a second implementation in another engine module), and the two are asserted equal.
- All books, model outputs and dates are hypothetical; parameters carry their MAR paragraph.

## Learning objectives

- Compute delta, vega and curvature capital for small books by hand, under all three correlation scenarios, and say which scenario binds and why.
- Recognise where the standardised formulas stop behaving like a risk measure: non-PSD matrices, the $S_b$ clip, the unweighted hedge benefit ratio.
- Run the standardised DRC, the RRAO classification and the simplified approach on paper.
- Chain the IMA from partial ES numbers to the liquidity-adjusted ES, the stress-calibrated ES, IMCC, $C_A$ and $ACR_{total}$, and place the output floor on top.
- Decide RFET, PLA and backtesting outcomes at their edges, where implementations go wrong.
- State how the EU, UK and US texts change a Basel answer, and price the difference.

## Core concepts

### How to use this set

Attempt each card before opening it, with a calculator and the relevant MAR paragraph open.
The six worked examples below are the multi-step problems, written the way you would talk through them in an interview; the cards cover all thirty-six.
Problem numbers match the `pNN_` functions of the script, so a wrong answer can be traced to the line that computes it.

### Problem map

| Problems | Topic | Notes |
| :--- | :--- | :--- |
| P1 to P2 | GIRR delta within and across currencies | [05](05-GIRR-Delta-in-Full.md), [04](04-Sensitivity-Definitions-and-CRIF.md) |
| P3 to P5 | Equity, FX and credit spread delta | [07](07-Equity-Commodity-and-FX-Delta-in-Full.md), [06](06-Credit-Spread-Risk-Non-Securitisation-and-Securitisation.md) |
| P6 | Vega risk weights and maturity correlation | [08](08-Vega-Risk-in-Depth.md) |
| P7 to P8 | Curvature signs and the $\psi$ function | [09](09-Curvature-Risk-in-Depth.md) |
| P9 to P11 | Non-PSD matrices, the $S_b$ clip, allocation | [10](10-SBM-Aggregation-Correlation-Scenarios-and-Allocation.md) |
| P12 to P14 | Standardised DRC: netting, seniority, sub-additivity | [11](11-Standardised-DRC-in-Full.md) |
| P15 | RRAO classification and charge | [12](12-Residual-Risk-Add-On-in-Practice.md) |
| P16 | Simplified standardised approach | [13](13-Simplified-Standardised-Approach.md) |
| P17 to P18 | ES against VaR, the liquidity-horizon cascade | [14](14-IMA-Expected-Shortfall-and-Liquidity-Horizons.md) |
| P19 to P20 | Stressed calibration and IMCC | [15](15-Stressed-Calibration-and-Reduced-Risk-Factor-Set.md), [21](21-IMA-Capital-Aggregation-and-SA-Floor.md) |
| P21 | RFET counting | [16](16-Risk-Factor-Eligibility-Test-and-Modellability-Data.md) |
| P22 | SES aggregation | [17](17-NMRF-Stress-Scenario-Capital.md) |
| P23 to P24 | IMA DRC and default correlation | [18](18-IMA-Default-Risk-Charge-Model.md) |
| P25 to P26 | PLA zones and metrics | [19](19-PLA-Test-in-Practice.md) |
| P27 to P28 | Backtesting, the multiplier, Kupiec | [20](20-Backtesting-and-the-Capital-Multiplier.md), [27](27-Model-Validation-and-Supervisory-Review.md) |
| P29 to P31 | $C_A$, $ACR_{total}$, the output floor | [21](21-IMA-Capital-Aggregation-and-SA-Floor.md), [01](01-FRTB-Map-and-How-to-Read-MAR.md), [26](26-Regulatory-Reporting-and-Pillar-3-Disclosure.md) |
| P32 to P33 | Desk strategy and the desk state machine | [25](25-Capital-Optimisation-and-Desk-Strategy.md), [03](03-Trading-Desks-and-Model-Approval.md) |
| P34 | Boundary: reclassification, IRT, structural FX | [02](02-Scope-Boundary-and-Internal-Risk-Transfers.md) |
| P35 | EU stress scenario risk measure | [17](17-NMRF-Stress-Scenario-Capital.md), [23](23-Global-Implementation-Status-2026.md) |
| P36 | BA-CVA | [22](22-FRTB-and-CVA-Interaction.md) |

The engine that checks the answers is described in [the capstone](28-FRTB-Engine-Capstone.md) and its [README](code/frtb_engine/README.md); the systems that run these calculations at scale are in [note 24](24-FRTB-Technology-Data-and-Vendors.md).

### Formulas the problems use

Within a bucket and across buckets (MAR21.4), under each scenario of MAR21.6:

$$
K_b = \sqrt{\max\Big(0, \sum_k WS_k^2 + \sum_{k \ne l} \rho_{kl} WS_k WS_l\Big)},
\qquad
\text{Delta} = \sqrt{\sum_b K_b^2 + \sum_{b \ne c} \gamma_{bc} S_b S_c}.
$$

High correlations are $\min(1.25\rho, 1)$ and low ones $\max(2\rho - 1, 0.75\rho)$.
If the across-bucket argument is negative, $S_b$ is replaced by $\max(\min(S_b, K_b), -K_b)$ (MAR21.4(5)(b)).

Curvature within a bucket (MAR21.5), for each of the up and down sides, with $\psi = 0$ only when both CVRs are negative:

$$
K_b^{\pm} = \sqrt{\max\Big(0, \sum_k \max(CVR_k^{\pm}, 0)^2 + \sum_{k \ne l} \rho_{kl}\, CVR_k^{\pm} CVR_l^{\pm}\, \psi\Big)}.
$$

Standardised DRC per bucket (MAR22.23 to MAR22.25):

$$
DRC_b = \max\Big(\sum RW \cdot JTD^{long} - HBR \sum RW \cdot |JTD^{short}|,\ 0\Big),
\qquad
HBR = \frac{\sum JTD^{long}}{\sum JTD^{long} + \sum |JTD^{short}|}.
$$

The IMA chain (MAR33.4, MAR33.6, MAR33.15, MAR33.17, MAR33.41, MAR33.43):

$$
ES = \sqrt{ES_T(P)^2 + \sum_{j \ge 2} \Big(ES_T(P, j) \sqrt{\tfrac{LH_j - LH_{j-1}}{T}}\Big)^2},
\qquad
ES_{cal} = ES_{R,S} \times \max\Big(1, \frac{ES_{F,C}}{ES_{R,C}}\Big),
$$

$$
IMCC = 0.5\, IMCC(C) + 0.5 \sum_i IMCC(C_i),
\qquad
C_A = \max\big(IMCC_{t-1} + SES_{t-1},\ m_c\, IMCC_{avg} + SES_{avg}\big),
$$

$$
ACR_{total} = \min\big(IMA_{G,A} + \text{surcharge} + C_U,\ SA_{\text{all desks}}\big) + \max\big(0,\ IMA_{G,A} - SA_{G,A}\big).
$$

## Worked examples

### Example 1 (P1, P2, P11): a rates book from PV01 to allocated capital

A USD reporting bank has a USD swap book with PV01 of $+50{,}000$ at 2 years and $-30{,}000$ at 5 years on one curve, and a EUR desk with PV01 of $+20{,}000$ at 10 years.
Both currencies are specified, so the bank divides the risk weights by $\sqrt{2}$ (MAR21.44).

1. Sensitivities are PV01 divided by 0.0001 (MAR21.19), and risk weights are 1.3% at 2 years and 1.1% at 5 and 10 years (MAR21.42).
   $WS_{2y} = 5 \times 10^8 \times 0.013/\sqrt{2} = 4{,}596{,}194.08$ and $WS_{5y} = -2{,}333{,}452.38$.
2. Tenor correlation is $\max(e^{-0.03 \times 3/2}, 40\%) = 0.955997$ (MAR21.46).
3. USD alone: $K_b$ is 2,462,489.39 (medium), 2,262,741.70 (high, where $1.25\rho$ caps at 1 and $K_b$ is the net weighted sensitivity) and 2,647,207.59 (low, $\rho = 0.911995$).
   The low scenario binds because the book is a hedge: lower correlation means less offset.
   The 5-year leg leaves 57.6% of the capital of the 2-year leg alone.
4. Add EUR: $K_{EUR} = S_{EUR} = 1{,}555{,}634.92$, $S_{USD} = 2{,}262{,}741.70$ and $\gamma = 50\%$ (MAR21.50).
   The totals are 3,464,657.85 (medium), 3,455,430.51 (high) and 3,473,860.68 (low).
   Across buckets the two net positions have the same sign, so a higher $\gamma$ would raise capital, but the within-bucket effect in USD is larger and the low scenario still binds; the three totals are within 0.53% of each other.
5. Euler allocation under the binding scenario gives each one-bucket desk $(K_b^2 + \gamma S_b S_c)/C$: USD 2,397,248.71 and EUR 1,076,611.97, which add up to 3,473,860.68.
6. Standalone capital is 2,647,207.59 and 1,555,634.92, a diversification benefit of 728,981.83.
   Incremental capital is 1,918,225.76 and 826,653.09, which leaves 728,981.83 unallocated.

What the interviewer wants: the scenario is chosen once on the total, the regulation prescribes only the standalone desk number (MAR11.8), and the three allocations answer three different questions.

### Example 2 (P10): when the square root argument goes negative

A desk is long 20 small-cap emerging-market names (bucket 9) and short 20 small-cap advanced-economy names (bucket 10), sized so that every weighted sensitivity is $\pm 1{,}000{,}000$.
Name correlations are 7.5% and 12.5% (MAR21.78) and $\gamma = 15\%$ (MAR21.80).

1. With $n$ equal weights, $K_b^2 = n + n(n-1)\rho$ in units of $10^{12}$, and $S_b = \pm n$ in units of $10^6$.
2. Medium scenario, in units of $10^{12}$: $K_9^2 + K_{10}^2 = 1.8n + 0.2n^2$ and the cross term is $-2 \times 0.15\, n^2$, so the argument is $1.8n - 0.1n^2 = -4.00$ at $n = 20$.
3. The alternative specification clips each $S_b$ to $\pm K_b$ and recomputes: capital is 9,941,579.
4. High scenario: the raw argument is $-15.00$, the clip applies again and capital is 10,492,011, which binds.
5. Low scenario: the argument is $+7.00$, no clip, and capital is 2,645,751.
6. The switching point that matters is the binding one: the high argument $1.75n - 0.125n^2$ is exactly zero at $n = 14$ (the medium one, $1.8n - 0.1n^2$, only at $n = 18$).
   With 14 names a side capital is 3,346,640 (low scenario, no clip); with 15 it is 8,199,284 (high scenario, clipped).

Going from 14 to 15 names a side multiplies the requirement by 2.45.
The cause is that $\gamma$ between buckets 9 and 10 exceeds the name correlations inside them, so the across-bucket matrix is not consistent with the within-bucket ones; the clip is the rule's patch, and it is discontinuous.

### Example 3 (P12): standardised DRC with a maturity mismatch

Long 10,000,000 face of a BBB senior bond of issuer A, marked 400,000 below par, maturity 5 years; bought 6,000,000 of CDS protection on A maturing in 6 months; bought 4,000,000 of one-year protection on issuer B, rated BB.

1. Gross JTD (MAR22.11) with the senior LGD of 75% (MAR22.12): long A is $0.75 \times 10{,}000{,}000 - 400{,}000 = 7{,}100{,}000$; short A is $-4{,}500{,}000$; short B is $-3{,}000{,}000$.
2. Maturity scaling (MAR22.15): the six-month hedge counts for half, $-2{,}250{,}000$.
3. Net A: $7{,}100{,}000 - 2{,}250{,}000 = 4{,}850{,}000$ long; B stays 3,000,000 short, because netting is per obligor only.
4. $HBR = 4{,}850{,}000 / 7{,}850{,}000 = 0.617834$.
5. $DRC = \max(6\% \times 4{,}850{,}000 - 0.617834 \times 15\% \times 3{,}000{,}000, 0) = 12{,}974.52$.
6. Without the short in B the charge is 291,000; with a one-month hedge on A the three-month floor (MAR22.18) leaves a net long of 5,975,000.

The short in a different, lower-rated name removes 95.5% of the charge although it hedges nothing about A's default: the hedge benefit ratio is unweighted and the short carries a 15% weight against 6%.

### Example 4 (P18 to P20, P22, P29): from partial ES numbers to $C_A$

1. Cascade: with $ES_T(P, j) = 10, 7, 5, 3, 1$ for horizons 10, 20, 40, 60 and 120 days, $ES = \sqrt{100 + 49 \times 1 + 25 \times 2 + 9 \times 2 + 1 \times 6} = \sqrt{223} = 14.9332$.
   Scaling the whole 10-day ES to 120 days would give 34.6410.
2. Stress calibration: with $ES_{R,S} = 30$, $ES_{F,C} = 12$ and $ES_{R,C} = 10$, the calibrated ES is 36.00; if the reduced set showed 13 the ratio would floor at 1 and the answer would be 30.00.
3. The 75% test averages the weekly ratios: six weeks at 9/10 and six at 3/6 average 0.7000 and fail, although the ratio of the averages is 0.7500.
4. IMCC: the five risk classes, each scaled by its own ratio with the floor, sum to 59.20, so $IMCC = 0.5 \times 36 + 0.5 \times 59.20 = 47.60$, which is 1.3222 times the diversified number.
5. SES: idiosyncratic credit charges of 3 and 4 give 5, idiosyncratic equity charges of 5 and 12 give 13, and other charges of 2, 3 and 6 give $\sqrt{(0.6 \times 11)^2 + 0.64 \times 49} = 8.6556$; the three terms add to 26.6556.
   The simple sum is 35.0 and a zero-correlation sum of all seven would be 15.5885.
6. $C_A$: after 59 days at IMCC 40 and SES 20, the latest day is 47.60 and 26.6556.
   The latest-day candidate is 74.2556 and the averaged one $1.5 \times 40.1267 + 20.1109 = 80.3009$, so $C_A = 80.3009$.
   With seven bank-wide exceptions $m_c = 1.83$ and $C_A = 93.5427$; a jump to IMCC 70 and SES 30 makes the latest day bind at 100.

### Example 5 (P30 to P32): the aggregate, the floor and the desk decision

Three modelled desks have standalone SA of 40 (RATES, green), 30 (FX, green) and 30 (CREDIT, amber); together their SA is 85.
$C_A = 45$, $DRC = 15$, an out-of-model desk has $C_U = 25$ and the SA of all desks is 105.

1. $k = 0.5 \times 30/100 = 0.15$ and the surcharge is $0.15 \times (85 - 60) = 3.75$ (MAR33.45).
2. $ACR_{total} = \min(60 + 3.75 + 25, 105) + \max(0, 60 - 85) = 88.75$, and the IMA share is 71.83%.
3. If the model cost 95 against $SA_{G,A} = 85$: $\min(120, 105) + 10 = 115$, which is above the all-standardised 105.
   The cap is not a cap on the total.
4. US 2026 proposal and PRA CP9/26 form: $IMA_{G,A} + (SA_{\text{all}} - SA_{G,A}) = 80$ against Basel's $60 + 25 = 85$ before the surcharge, because the out-of-model desk is charged its marginal 20 and not its standalone 25.
5. Output floor: with 9,000 of other nominated RWA and 13,500 of other standardised RWA, nominated RWA is 10,109.375 and $72.5\%$ of standardised RWA is 10,739.06, so the floor binds by 629.69.
   The model saves 203.125 of market RWA before the floor and nothing after it.
6. Desk decision: CREDIT's standalone SA is 30 but it adds only 25 to the whole book.
   Inside the model it adds 22 to $IMA_{G,A}$; outside it adds 27 to $C_U$ (52 against 25), so $ACR_{total}$ is 85 with the desk in and 90 with it out.
   The model is worth 5.00 on this desk before the surcharge and 1.25 once the desk is amber.

### Example 6 (P25): the KS grid

On 250 days each empirical CDF moves in steps of $1/250 = 0.004$, so the KS metric is a multiple of 0.004.

1. Green needs KS strictly below 0.09: $0.09 \times 250 = 22.5$, so the largest green value is 22 steps, 0.088.
2. Red needs KS strictly above 0.12: $0.12 \times 250 = 30$ exactly, so 30 steps is amber and red starts at 31 steps, 0.124.
3. Exact probabilities for two independent samples: $P(KS \ge 23/250) = 0.2409$, $P(KS \ge 30/250) = 0.0546$ and $P(KS \ge 31/250) = 0.0427$.
4. The p-values printed in MAR32.42 (0.264 and 0.055) are the asymptotic ones at 0.09 and 0.12: 0.2634 and 0.0546.

An implementation that compares a floating-point $30 \times 0.004$ with $0.12$ can put a desk in the wrong zone, which is why the engine counts steps as integers.

## Pitfalls

- Netting a bond against a CDS on the same name in CSR delta: they are different risk factors with $\rho = 99.9\%$, and the low scenario lowers it to 99.8%.
- Assuming the hedged book binds in the high scenario: hedges bind in low, directional books in high, and the choice is made on the total.
- Treating USD/BRL as an unspecified pair: it is on the MAR21.88 list, so its risk weight takes the $\sqrt{2}$.
- Flooring curvature per trade instead of per risk factor, or letting a long-gamma name offset a short-gamma name in another risk factor at full value.
- Applying the scenario adjustment before squaring the curvature correlation.
- Offsetting a short senior bond against long equity of the same obligor in DRC.
- Netting RRAO notionals of an exotic and its near-match hedge: only an exact back-to-back is excluded.
- Scaling the whole ES by $\sqrt{LH/10}$, or applying one horizon to an instrument that matures before it.
- Testing the reduced set with the ratio of averages instead of the average of ratios.
- Counting two real prices on one day twice in the RFET, or forgetting the 90-day condition when the count is above 24.
- Applying $m_c$ to SES, or treating $SA_{\text{all desks}}$ as a cap on $ACR_{total}$.
- Quoting Basel answers for a bank under CRR3, the PRA Rulebook or the US proposal without checking the variant.

## Interview questions

> [!question]- frtb-ps-girr-steepener | P1. USD PV01 is +50,000 at 2y and -30,000 at 5y on one curve, with the sqrt(2) election. What is GIRR delta capital and which scenario binds?
> $2{,}647{,}207.59$, in the low scenario.
> $WS = 4{,}596{,}194.08$ and $-2{,}333{,}452.38$ with $\rho = e^{-0.045} = 0.955997$ (MAR21.46); $K_b$ is 2,462,489.39 medium, 2,262,741.70 high (correlation capped at 1) and 2,647,207.59 low ($\rho = 0.911995$).
> A hedged book binds in low; the hedge leaves 57.6% of the 2-year leg's capital.

> [!question]- frtb-ps-girr-two-ccy | P2. Add EUR PV01 of +20,000 at 10y to the P1 book. What is GIRR delta capital?
> $3{,}473{,}860.68$, still in the low scenario.
> $K_{EUR} = 1{,}555{,}634.92$, $S_{USD} = 2{,}262{,}741.70$, $\gamma = 50\%$ (MAR21.50); medium is 3,464,657.85 and high 3,455,430.51.
> The three scenarios are within 0.53% of each other because the within-bucket and across-bucket effects pull in opposite directions.

> [!question]- frtb-ps-equity-pair | P3. Long 10m and short 8m of two names in equity bucket 8, and long 5m in bucket 5. What is equity delta capital?
> $6{,}007{,}287$, low scenario.
> Risk weights 50% and 30% (MAR21.77), name correlation 25%, $\gamma = 15\%$; medium $K_8 = 5{,}567{,}764$, $K_5 = 1{,}500{,}000$, $S_8 = 1{,}000{,}000$, giving 5,805,170 medium and 5,595,757 high.
> Capital is 57.2% of the gross weighted sensitivity of 10,500,000: a pair trade at 25% correlation is barely a hedge.

> [!question]- frtb-ps-fx-specified | P4. A USD bank is long EUR 20m, short JPY 15m and long PLN 5m (USD equivalents). What is FX delta capital with and without the sqrt(2) election?
> $2{,}216{,}805$ with it and $3{,}009{,}360$ without, both in the low scenario.
> EUR and JPY are specified pairs against USD, so their weight is $15\%/\sqrt{2}$; PLN keeps 15% (MAR21.87, MAR21.88): $WS = 2{,}121{,}320$, $-1{,}590{,}990$ and $750{,}000$, with $\gamma = 60\%$.
> Medium is 2,005,255 and high 1,768,579.

> [!question]- frtb-ps-csr-bond-cds | P5. In CSR bucket 4: bond CS01 +12,000 and CDS CS01 -10,000 on ACME, bond CS01 +6,000 on BOLT, all at 5y. What is capital, and what does ACME alone cost?
> $2{,}133{,}008$, high scenario; ACME alone costs 634,980.
> $WS = 3.6$m, $-3.0$m and $1.8$m at a 3% weight (MAR21.53); bond against CDS has $\rho = 99.9\%$ and different names 35% (MAR21.54).
> ACME's net weighted sensitivity is 600,000, but the basis correlation gives 617,738 medium and 634,980 low, 5.8% more than full netting.

> [!question]- frtb-ps-vega-rw | P6. What are the vega risk weights by risk class, and what is the capital of +400,000 of 1y vega against -300,000 of 3y vega on one large-cap name?
> 100% everywhere except large-cap equity at 77.78%; the calendar spread costs 108,629.
> $RW = \min(0.55\sqrt{LH/10}, 1)$ with horizons 60, 120, 20, 60, 120 and 40 days (MAR21.92).
> Option-maturity correlation is $e^{-0.01 \times 2/1} = 0.980199$ (MAR21.93, applied to equity by MAR21.94 with a delta correlation of 1 for one name); capital is 94,473 medium, 77,782 high and 108,629 low ($\rho = 0.960397$).

> [!question]- frtb-ps-curvature-signs | P7. One equity risk factor. What is curvature capital for (CVR+, CVR-) of (-40, -90), (120, 30), (-20, 50) and (-15, 70)?
> $0$, $120$, $50$ and $70$.
> CVR is a loss when positive (MAR21.5); $K_b = \max(K_b^+, K_b^-)$ with each side floored at zero.
> A long-gamma book has zero curvature capital, and its gains offset nothing else.

> [!question]- frtb-ps-curvature-psi | P8. Two names in equity bucket 8 with CVR of (+100, -60), (-100, +60) and (-100, -60), same up and down. What is curvature capital in each case?
> 97.1468, 55.1135 and 0 (all low scenario for the first two).
> Curvature correlation is the delta correlation squared, $0.25^2 = 0.0625$, then scenario-adjusted to 0.078125 high and 0.046875 low (MAR21.100, MAR21.6).
> Medium values are 96.1769 and 53.3854; $\psi = 0$ removes the cross term only when both CVRs are negative.
> On the same name the same two positions would net to 40.

> [!question]- frtb-ps-non-psd | P9. Is the GIRR tenor correlation matrix of MAR21.46 a valid correlation matrix? What follows?
> No: its smallest eigenvalue is $-0.165140$ as published and $-0.165025$ from the unrounded formula.
> The 40% floor is not the cause: without it the smallest eigenvalue is still $-0.149534$.
> So $K_b$ is not a norm: a ten-tenor book whose weighted sensitivities are the unit eigenvector times 100,000,000, 262,317,530 of gross weighted sensitivity, has $K_b = 0$ in the medium scenario after the floor at zero.
> Validators should test for it and risk managers should not rely on SbM alone for curve-shape limits.

> [!question]- frtb-ps-sb-clip | P10. Long 20 names in equity bucket 9 and short 20 in bucket 10, every |WS| = 1,000,000. What is equity delta capital?
> $10{,}492{,}011$, high scenario, through the alternative specification.
> In units of $10^{12}$ the across-bucket argument is $-4.00$ medium and $-15.00$ high, so $S_b$ is clipped to $\pm K_b$ (MAR21.4(5)(b)): 9,941,579 medium; low has $+7.00$ and 2,645,751.
> The binding switch is the high argument, exactly zero at 14 names: 14 names a side cost 3,346,640 (low binds) and 15 cost 8,199,284 (high, clipped), 2.45 times as much.

> [!question]- frtb-ps-allocation | P11. Allocate the P2 requirement to the USD and EUR desks by Euler, standalone and incremental methods.
> Euler: 2,397,248.71 and 1,076,611.97, summing to 3,473,860.68.
> Standalone: 2,647,207.59 and 1,555,634.92, which exceed the total by 728,981.83.
> Incremental: 1,918,225.76 and 826,653.09, which fall short by 728,981.83.
> Only the standalone desk number is regulatory (MAR11.8); Euler is the one that adds up, under the binding scenario only.

> [!question]- frtb-ps-drc-hbr | P12. Long 10m BBB senior bond of A (P&L -0.4m, 5y), short 6m of A by 6-month CDS, short 4m of BB name B by 1-year CDS. What is DRC?
> $12{,}974.52$.
> Net long A is $7.1\text{m} - 0.5 \times 4.5\text{m} = 4{,}850{,}000$; short B is 3,000,000; $HBR = 0.617834$; $6\% \times 4.85\text{m} - HBR \times 15\% \times 3\text{m}$ (MAR22.11 to MAR22.25).
> Without the B short it is 291,000.
> A one-month hedge is weighted at the three-month floor, leaving 5,975,000 net long.

> [!question]- frtb-ps-drc-seniority | P13. Same BB obligor, 10m each side. What is DRC for long senior bond against short equity, and for long equity against short senior bond?
> $0$ and $857{,}143$.
> A short offsets a long only if it is of the same or lower seniority (MAR22.19): short equity offsets the senior bond fully (7.5m against 10m).
> Long equity against a short senior bond does not net: long 10m, short 7.5m, $HBR = 0.571429$, $15\% \times 10\text{m} - HBR \times 15\% \times 7.5\text{m}$.

> [!question]- frtb-ps-drc-subadditive | P14. Desk 1 is long 10m and short 10m of two CCC equities; desk 2 is short 90m of a AAA equity. What is DRC per desk and together?
> 2,500,000 and 0 standalone; 4,504,545.45 together.
> Desk 1 has $HBR = 0.5$: $5\text{m} - 0.5 \times 5\text{m}$.
> Together $HBR = 10/110 = 0.090909$, and the extra short adds only 0.5% of 90m to the offset: $5\text{m} - 0.090909 \times 5.45\text{m}$.
> The whole exceeds the sum of the parts by 2,004,545.45: an unweighted HBR lets a low-risk short dilute a real hedge.

> [!question]- frtb-ps-rrao | P15. Classify and charge: a 50m variance swap, a 200m Bermudan swaption, a 100m back-to-back barrier, an 80m listed Asian option, a 20m listed weather future, a 300m European swaption.
> $900{,}000$ in total.
> Variance swap: exotic underlying, 1.0%, 500,000 (MAR23.3, MAR23.8).
> Bermudan: other residual risk, 0.1%, 200,000 (MAR23.5).
> Back-to-back barrier and listed Asian: excluded (MAR23.7).
> Listed weather future: exotic, and the listing exclusion does not apply to exotic underlyings, 200,000.
> European swaption: no RRAO.
> Hedging the variance swap with a 49m near-match raises its charge from 500,000 to 990,000 and the total to 1,390,000, because only an exact back-to-back is excluded (MAR23.7 and its FAQ1).

> [!question]- frtb-ps-ssa | P16. Simplified approach: one equity market long 10m and short 4m; FX long EUR 8m, short JPY 5m, gold 1m; one commodity long 6m, short 2m. What is capital?
> $8{,}060{,}000$.
> Equity $8\% \times 14\text{m} + 8\% \times 6\text{m} = 1{,}600{,}000$; FX $8\% \times (\max(8, 5) + 1)\text{m} = 720{,}000$; commodity $15\% \times 4\text{m} + 3\% \times 8\text{m} = 840{,}000$ (MAR40).
> Scaling factors 3.50, 1.20 and 1.90 (MAR40.2) turn 3,160,000 into 8,060,000, a factor of 2.551.
> Eligibility differs by jurisdiction: the EU and UK set size thresholds and the US proposal has no simplified approach (see [note 13](13-Simplified-Standardised-Approach.md)).

> [!question]- frtb-ps-es-var | P17. How does 97.5% ES compare with 99% VaR for a normal and for a Student-t with 3 degrees of freedom?
> Ratio 1.0049 for the normal and 1.1099 for the $t_3$.
> Normal: ES 2.3378 against VaR 2.3263 standard deviations, which is why 97.5% was chosen.
> $t_3$ (unit scale): ES 5.0396 against VaR 4.5407.
> The move to ES is capital-neutral only for thin tails.

> [!question]- frtb-ps-lh-cascade | P18. Partial 10-day ES values are 10, 7, 5, 3 and 1 for horizons of at least 10, 20, 40, 60 and 120 days. What is the liquidity-adjusted ES? What horizon does IR volatility get on a 30-day instrument?
> $14.9332 = \sqrt{223}$, and 40 days.
> Each level is scaled by $\sqrt{(LH_j - LH_{j-1})/10}$: factors 1, 1, $\sqrt{2}$, $\sqrt{2}$, $\sqrt{6}$ (MAR33.4).
> Scaling everything to 120 days would give 34.6410.
> IR volatility is 60 days, but an instrument maturing sooner takes the next horizon above its maturity (MAR33.12 FAQ4).

> [!question]- frtb-ps-stress-ratio | P19. ES_R,S = 30, ES_F,C = 12, ES_R,C = 10. What is the capital ES? Does a reduced set pass whose weekly ES_R,C / ES_F,C was 9/10 in six of the last 12 weeks and 3/6 in the other six?
> $36.00$, and no.
> $30 \times \max(1, 12/10)$ (MAR33.6); with $ES_{R,C} = 13$ the ratio floors at 1 and the answer is 30.00.
> The 75% test uses the average of the weekly ratios, 0.7000 (MAR33.5(2)(b) and its FAQ3); the ratio of the averages, 72/96 = 0.7500, would wrongly pass.

> [!question]- frtb-ps-imcc | P20. IMCC(C) = 36 and the five risk-class charges are 19.2, 15, 12, 8 and 5. What is IMCC?
> $47.60$.
> $0.5 \times 36 + 0.5 \times 59.20$ (MAR33.15), 1.3222 times the diversified figure.
> The class charges use the same stress period as the portfolio and their own ratios, each floored at 1.

> [!question]- frtb-ps-rfet | P21. In a 365-day window, which pass the RFET: 24 observations 15 days apart from day 7; 30 observations nine days apart around a 91-day hole; 100 on consecutive days then nothing; 99 on consecutive days; 25 observations on 23 days; 16 observations 22 days apart from day 17?
> Pass, fail, pass, fail, fail, fail under Basel.
> The 24 rule also needs four in every 90-day period (the first has a minimum of 6, the second 0); the 100 rule ignores gaps (MAR31.13).
> Only one observation per day counts, so 25 prices on 23 days is 23.
> Under the PRA's CP9/26 proposal of 16 observations for factors with horizons above 20 days, the last case passes (fewest in 90 days: 4).

> [!question]- frtb-ps-ses | P22. Idiosyncratic credit NMRF charges 3 and 4, idiosyncratic equity 5 and 12, other 2, 3 and 6. What is SES? What does a 10-day ES of 4 become on a 10-day and a 60-day factor?
> $26.6556$; 5.6569 and 9.7980.
> $5 + 13 + \sqrt{(0.6 \times 11)^2 + (1 - 0.36) \times 49} = 5 + 13 + 8.6556$ (MAR33.17); the three terms add linearly.
> The simple sum is 35.0 and full zero correlation would give 15.5885.
> The horizon is floored at 20 days (MAR33.16(1)), so the scalings are $\sqrt{2}$ and $\sqrt{6}$ under square-root-of-time.

> [!question]- frtb-ps-ima-drc | P23. For a large homogeneous pool with PD 1% and asset correlation 20%, what is the 99.9% default rate? What does the PD floor do to a 0.01% name? What is the DRC requirement after eleven weeks at 40 and a latest week at 52?
> $14.5525\%$, which is 14.55 times the PD (loss rate 10.9144% at LGD 75%).
> The 0.03% floor (MAR33.24(2)) lifts the tail default rate from 0.4489% to 1.0966%, a factor of 2.44.
> The requirement is the greater of the latest measure and the 12-week average (MAR33.22): 52.00; with eleven weeks at 52 and a latest 40 it is 51.00.

> [!question]- frtb-ps-default-corr | P24. Two obligors with PD 1% and asset correlation 20%. What are the joint default probability and the default correlation?
> 0.033892% and 2.4133%.
> Joint default is 3.39 times the independent value of 0.01%.
> Default correlation is far below asset correlation at low PDs, which is why MAR33.20 specifies what correlations are estimated from rather than observed joint defaults.

> [!question]- frtb-ps-pla-zones | P25. Give the PLA zone for (Spearman, KS) of (0.85, 0.088), (0.85, 0.092), (0.80, 0.05), (0.70, 0.05), (0.69, 0.05), (0.90, 0.120), (0.90, 0.124).
> Green, amber, amber, amber, red, amber, red.
> Green needs Spearman above 0.80 and KS below 0.09; red is Spearman below 0.70 or KS above 0.12 (MAR32.42), all strict.
> On 250 days KS moves in steps of 0.004: green up to 22 steps, amber 23 to 30, red from 31.
> Exact tail probabilities are 0.2409 at 23 steps, 0.0546 at 30 and 0.0427 at 31.

> [!question]- frtb-ps-pla-hand | P26. HPL = (1, -2, 3, 0.5, -1) and RTPL = (0.8, -1.5, 2, 1, -2.5). Compute the Spearman correlation and the KS statistic.
> $0.8$ and $0.2$.
> Ranks are (4, 1, 5, 3, 2) and (3, 2, 5, 4, 1), the squared rank differences sum to 4, and $1 - 6 \times 4/(5 \times 24) = 0.8$.
> The two empirical CDFs never differ by more than one step of $1/5$.

> [!question]- frtb-ps-backtest | P27. What multiplier follows 4, 5, 7, 9 and 10 bank-wide exceptions? How often is an accurate model amber or red, and what is its expected multiplier?
> 1.50, 1.70, 1.83, 1.92 and 2.00 (MAR32.9).
> An accurate 99% model shows five or more exceptions 10.78% of the time and ten or more 0.025% of the time; its expected multiplier is 1.5253.
> A model whose true coverage is 98% is still green 43.87% of the time.
> At desk level an accurate model fails MAR32.19 with probability $1.936 \times 10^{-6}$.
> An exception blamed on an NMRF can be set aside only if the NMRF capital exceeds the whole loss (MAR32.6).

> [!question]- frtb-ps-kupiec | P28. Nine exceptions in 250 days at 99%. What does the Kupiec test say, and what does Basel say?
> $LR = 10.2290$, p-value 0.00138: unconditional coverage is rejected at any usual level.
> Basel puts nine exceptions in amber with $m_c = 1.92$.
> The validator's test and the supervisor's table answer different questions: one is a hypothesis test, the other a capital schedule.

> [!question]- frtb-ps-ca | P29. IMCC was 40 and SES 20 for 59 days and is 47.60 and 26.6556 today. What is C_A at m_c = 1.5, and at 1.83?
> $80.3009$ and $93.5427$.
> Latest day: 74.2556; averaged: $1.5 \times 40.1267 + 20.1109 = 80.3009$ (MAR33.41).
> The multiplier applies to IMCC only.
> A jump to IMCC 70 and SES 30 makes the latest day bind at 100.

> [!question]- frtb-ps-acr | P30. C_A = 45, DRC = 15, C_U = 25, SA of modelled desks together 85, SA of all desks 105; standalone SA 40, 30 (green) and 30 (amber). What is ACR_total?
> $88.75$.
> $k = 0.5 \times 30/100 = 0.15$ and the surcharge is $0.15 \times 25 = 3.75$ (MAR33.45); $\min(88.75, 105) + 0$ (MAR33.43).
> If the model cost 95 the answer would be $105 + 10 = 115$: above the all-standardised number.
> The US 2026 proposal and PRA CP9/26 replace $C_U$ with $SA_{\text{all}} - SA_{G,A} = 20$, giving 80 against 85 before the surcharge.

> [!question]- frtb-ps-output-floor | P31. The P30 bank has 9,000 of other nominated RWA and 13,500 of other standardised RWA. What is RWA after the output floor, and what is the model worth?
> $10{,}739.06$, and nothing at the margin.
> Nominated RWA is $9{,}000 + 12.5 \times 88.75 = 10{,}109.375$; the floor is $72.5\% \times (13{,}500 + 12.5 \times 105)$ (RBC20.4).
> The model saves 203.125 of market RWA before the floor, but the floor binds by 629.69 and moving every desk to the standardised approach gives the same RWA.

> [!question]- frtb-ps-desk-decision | P32. The credit desk has standalone SA of 30, adds 25 to the bank's SA, adds 22 to IMA_G,A in the model and 27 to C_U outside it. Keep it in the model?
> Yes, for a benefit of 5.00, falling to 1.25 once the desk is amber.
> $ACR_{total}$ is 85 with the desk in and 90 with it out.
> The comparison is the model number against the change in $C_U$, not against the standalone 30, and under the US and PRA form it would be against the marginal 25.

> [!question]- frtb-ps-desk-states | P33. A green desk records, by quarter: PLA amber; green; red; amber; green with a failed backtest; green with a pass. Where is it capitalised after each quarter?
> IMA amber, IMA green, SA, SA, SA, IMA green.
> Amber keeps the desk in the model with a surcharge (MAR32.44); red or a failed desk backtest sends it to the standardised approach (MAR32.19, MAR32.43).
> Once out, an amber result does not readmit it: it needs PLA green and a passed 12-month backtest (MAR32.43(2)).

> [!question]- frtb-ps-boundary | P34. A reclassification cuts capital from 12 to 9 and the positions run off 100, 60, 20, 0. What is the surcharge path under Basel, the UK and the US proposal? Is a credit IRT of 100 recognised when the external hedges are 60 + 40, and when they are 60 + 39? What structural FX position immunises a 12.5% capital ratio against 800 of RWA in the foreign currency?
> Basel with a proportional run-off agreed with the supervisor, and US 2026: 3.0, 1.8, 0.6, 0.0; UK: 3.0, 3.0, 3.0, 0.0.
> The surcharge is the capital reduction, floored at zero, run off as the positions mature in a manner agreed with the supervisor (RBC25.15); the UK rule holds it until maturity, the US proposal lets it fall with the balance sheet value.
> A credit IRT of 100 is recognised only if the external hedges match it exactly, which several hedges may do together (60 + 40, RBC25.21(3)); with 60 + 39 the banking book is unhedged, the external hedge stays in market risk and the IRT's trading book leg is excluded (RBC25.23).
> A structural FX position of $12.5\% \times 800 = 100$ immunises a 12.5% ratio (MAR11.3).

> [!question]- frtb-ps-eu-ssrm | P35. Under the EU stress scenario risk measure, what is the uncertainty compensation factor for 12, 200, 401 and 402 observations, and the fallback shock from a 30% risk weight at a 20-day horizon?
> 1.2586, 1.0210, 1.000031 and 0.999969; 24.3952%.
> The factor is $0.95 + 1/\sqrt{N - 1.5}$, so it is an uplift up to 401 observations and a small discount from 402.
> The fallback is $RW \times 1.15 \times \sqrt{10/LH}$; from a similar factor with a 10% shock on 50 returns it is 12.3446%.
> Basel prescribes none of this: its only fallback is the maximum possible loss (MAR33.16(3)), so an EU bank's SES is not comparable with a Basel-text one.

> [!question]- frtb-ps-ba-cva | P36. Reduced BA-CVA for a bank without IMM approval: an IG financial with one netting set of EAD 40m and effective maturity 5y, and an HY technology name with one netting set of EAD 10m and 2y. What is CVA capital?
> $4{,}255{,}585$.
> $SCVA = RW/1.4 \times M \times EAD \times DF$ with $DF = (1 - e^{-0.05M})/(0.05M)$ and weights 5% and 5.5%: 6,319,978 and 747,706 (MAR50.15, MAR50.16).
> $K_{reduced} = \sqrt{(0.5 \sum SCVA)^2 + 0.75 \sum SCVA^2} = 6{,}547{,}055$, times 0.65 (MAR50.14).
> Diversification saves 7.4% against the simple sum: the charge is dominated by the largest counterparty.

## Further reading

- Basel Committee on Banking Supervision, the consolidated Basel Framework, chapters MAR10 to MAR99 and RBC25: <https://www.bis.org/committees/bcbs/basel-framework/standard/mar>.
- Basel Committee on Banking Supervision (2019), Explanatory note on the minimum capital requirements for market risk (d457 note).
- O. Vasicek (2002), The distribution of loan portfolio value, Risk 15(12).
- P. Kupiec (1995), Techniques for verifying the accuracy of risk measurement models, Journal of Derivatives 3(2).
- The jurisdictional texts cited in [note 23](23-Global-Implementation-Status-2026.md), [note 02](02-Scope-Boundary-and-Internal-Risk-Transfers.md), [note 16](16-Risk-Factor-Eligibility-Test-and-Modellability-Data.md), [note 17](17-NMRF-Stress-Scenario-Capital.md) and [note 21](21-IMA-Capital-Aggregation-and-SA-Floor.md).
- The overview problem set: [Regulatory Capital Problem Set](../17-Regulatory-Capital-Basel-and-FRTB/21-Regulatory-Capital-Problem-Set.md).

## In this repo and The-Distinguished-Engineer

- [frtb_29_problem_set.py](code/frtb_29_problem_set.py) computes every number above twice and asserts agreement.
- [frtb_engine](code/frtb_engine/README.md) is the engine; its tests are in `code/frtb_engine/tests/`.
- [FRTB Engine Capstone](28-FRTB-Engine-Capstone.md) runs the same engine on a five-desk CRIF file.
