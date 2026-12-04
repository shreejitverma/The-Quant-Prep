---
type: concept
track: [quant-risk, quant-dev]
tier: senior
status: solid
prereqs: [frtb-internal-model-approach-es, frtb-non-modellable-risk-factors, frtb-backtesting-and-pla-testing, capital-rwa-and-the-basel-framework, ima-expected-shortfall-and-liquidity-horizons, pla-test-in-practice, backtesting-and-the-capital-multiplier, frtb-engine-capstone]
est_hours: 7
sources: [Basel Framework MAR33 Internal models approach capital requirements calculation (version effective 1 January 2023) https://www.bis.org/committees/bcbs/basel-framework/standard/mar/33/inforce/2023-01-01/published/2020-06-05, Basel Framework MAR32 Internal models approach backtesting and P&L attribution test requirements https://www.bis.org/committees/bcbs/basel-framework/standard/mar/32/inforce/2023-01-01/published/2020-03-27, Basel Framework MAR30 Internal models approach general provisions https://www.bis.org/committees/bcbs/basel-framework/standard/mar/30/inforce/2023-01-01/published/2024-07-05, Basel Framework MAR20 Standardised approach general provisions and structure https://www.bis.org/committees/bcbs/basel-framework/standard/mar/20/inforce/2023-01-01/published/2020-03-27, Basel Framework RBC20 Calculation of minimum risk-based capital requirements (version effective 1 January 2023) https://www.bis.org/committees/bcbs/basel-framework/standard/rbc/20/inforce/2023-01-01/published/2020-11-26, Basel Framework RBC25 Boundary between the banking book and the trading book https://www.bis.org/committees/bcbs/basel-framework/standard/rbc/25/inforce/2023-01-01/published/2020-03-27, PRA CP9/26 Basel 3.1 adjustments to the internal model approach for market risk (19 June 2026), US agencies proposed rule Federal Register 27 March 2026 document 2026-05959 proposed section 204, Commission Delegated Regulation (EU) 2026/1221 Article 495m (Commission document C(2026) 3647 final of 4 June 2026), EBA final draft RTS on backtesting and P&L attribution requirements EBA/RTS/2020/02 (27 March 2020)]
---

# IMA Capital Aggregation and the SA Floor

This note assembles the market risk capital requirement of a bank that uses the internal models approach for some desks and the standardised approach for the rest.
The overview is [FRTB: Internal Model Approach - Expected Shortfall](../17-Regulatory-Capital-Basel-and-FRTB/10-FRTB-Internal-Model-Approach-ES.md); the pieces come from the notes on [expected shortfall](14-IMA-Expected-Shortfall-and-Liquidity-Horizons.md), the [PLA test](19-PLA-Test-in-Practice.md) and [backtesting](20-Backtesting-and-the-Capital-Multiplier.md).
Every number is printed and asserted by [frtb_21_ima_aggregation.py](code/frtb_21_ima_aggregation.py), which runs the whole chain on `frtb_engine`.
The bank, its positions, its model outputs and its P&L are hypothetical.

## TL;DR

- $IMCC = 0.5 \times IMCC(C) + 0.5 \times \sum_i IMCC(C_i)$: half of the fully diversified stress-calibrated ES and half of the sum of five risk-class ES numbers (MAR33.15).
- $C_A = \max(IMCC_{t-1} + SES_{t-1},\ m_c \cdot IMCC_{avg} + SES_{avg})$ with 60-day averages and $m_c \ge 1.5$ on IMCC only (MAR33.41, MAR33.42).
- $IMA_{G,A} = C_A + DRC$, where DRC is the greater of the latest weekly default risk measure and its 12-week average (MAR33.22, MAR33.43).
- $ACR_{total} = \min(IMA_{G,A} + \text{surcharge} + C_U,\ SA_{\text{all desks}}) + \max(0,\ IMA_{G,A} - SA_{G,A})$ (MAR33.43): out-of-model desks add their standalone standardised requirement $C_U$, with no netting against modelled desks.
- There is no percentage floor against the standardised approach inside MAR33; the binding comparison is the output floor of RBC20.4, 72.5% of all-standardised RWA across every risk type, in which market risk enters as the standardised approach for all desks.
- On the hypothetical five-desk bank the requirement is 77,227,229 against 101,433,603 all-standardised, 23.9% lower, with $C_U$ and the PLA surcharge together making up 53.4% of it.

## Learning objectives

- Compute IMCC from the three ES numbers at portfolio and risk-class level, including the floor on the scaling ratio and the weekly-ratio form.
- Build $C_A$ from 60 days of IMCC and SES and say when each branch of the maximum binds.
- Assemble $ACR_{total}$ for a bank with green, amber, red and out-of-scope desks, and identify which standardised numbers are needed.
- Explain what the minimum and the add-back in MAR33.43 do, and when moving a desk onto the model raises capital.
- Relate the market risk requirement to the output floor and say what the floor does to the value of a model.
- State how the 2026 UK, US and EU texts change the aggregation.

## Core concepts

### The chain

| Step | Formula | Paragraph |
| :--- | :--- | :--- |
| Stress-calibrated ES | $ES = ES_{R,S} \times \max(1,\ ES_{F,C}/ES_{R,C})$ | MAR33.6 |
| Unconstrained charge | $IMCC(C)$: that ES on all modellable risk factors of the in-model desks | MAR33.13 |
| Constrained charges | $IMCC(C_i)$: the same with only risk class $i$ shocked, for five classes | MAR33.14 |
| Modellable capital | $IMCC = \rho\,IMCC(C) + (1-\rho)\sum_i IMCC(C_i)$, $\rho = 0.5$ | MAR33.15 |
| Non-modellable capital | $SES$: stress scenarios, aggregated in three terms | MAR33.16, MAR33.17 |
| Modelled capital | $C_A = \max(IMCC_{t-1} + SES_{t-1},\ m_c\,IMCC_{avg} + SES_{avg})$ | MAR33.41 |
| Default risk | $DRC = \max(\text{latest},\ \text{12-week average})$ | MAR33.22 |
| In-model total | $IMA_{G,A} = C_A + DRC$ | MAR33.43 |
| Out-of-model desks | $C_U$: standardised approach on all such desks as one portfolio | MAR33.40 |
| Surcharge | $k \times \max(0,\ SA_{G,A} - IMA_{G,A})$ | MAR33.45 |
| Total | $ACR_{total} = \min(IMA_{G,A} + \text{surcharge} + C_U,\ SA_{\text{all desks}}) + \max(0,\ IMA_{G,A} - SA_{G,A})$ | MAR33.43 |
| RWA | $12.5 \times ACR_{total}$ | MAR33.46 |

The subscript $G,A$ means the desks in the PLA green or amber zone that also pass backtesting; they are the desks "approved and eligible" for the model (MAR33.41).

### IMCC: half the benefit of cross-class diversification

The bank runs its ES model once with every modellable risk factor shocked, "with no supervisory constraints on cross-risk class correlations" (MAR33.13), and once per broad risk class with "all other risk factors ... held constant" (MAR33.14).
The five classes are interest rate, equity, foreign exchange, commodity and credit spread.
Each of the six numbers is stress-calibrated by the same formula, and "the stress period used in the risk class level $ES_{R,S,i}$ should be the same as that used to calculate the portfolio-wide $ES_{R,S}$" (MAR33.15(1)).
The ratio $ES_{F,C}/ES_{R,C}$ "is floored at 1" (MAR33.6), separately for the portfolio and for each class.

The weighted average has a simple reading.
$IMCC(C)$ recognises the model's own correlations between risk classes, and $\sum_i IMCC(C_i)$ recognises none.
With $\rho = 0.5$ the bank keeps half of the cross-class diversification its model measures.
Writing $r = \sum_i IMCC(C_i)/IMCC(C)$ for the undiversified ratio,

$$IMCC = IMCC(C) \times \left(\rho + (1-\rho)\,r\right).$$

MAR33.15 FAQ1 uses this form to cut the computational load: $ES_{R,S}$, $ES_{F,C}$ and $ES_{R,C}$ "must be calculated daily", while the ratio $r$ "may be calculated on a weekly basis", provided this does not systematically underestimate risk and the bank can switch to daily on request.
The FAQ counts "up to 63 daily ES calculations" otherwise, a figure derived in the [expected shortfall note](14-IMA-Expected-Shortfall-and-Liquidity-Horizons.md).

A desk whose risk sits in one class has $r = 1$ and pays no penalty.
A bank with offsetting exposures across classes can have $r$ well above 1.
On one scenario set ES is subadditive, so the class ES numbers sum to at least the portfolio ES when the class P&Ls add up to the portfolio P&L; with a separate scaling ratio per class $r \ge 1$ is the normal case, not a theorem.

### SES and what is not multiplied

Each non-modellable risk factor gets a stress scenario "calibrated to be at least as prudent as the ES calibration used for modelled risks", over a liquidity horizon that is the greater of its MAR33.12 horizon and 20 days (MAR33.16).
The aggregate of MAR33.17 has three terms that add linearly:

$$SES = \sqrt{\sum_i ISES_{NM,i}^2} + \sqrt{\sum_j ISES_{NM,j}^2} + \sqrt{\left(\rho\sum_k SES_{NM,k}\right)^2 + (1-\rho^2)\sum_k SES_{NM,k}^2},\qquad \rho = 0.6.$$

The first two are idiosyncratic credit spread and idiosyncratic equity factors that the bank has shown may be aggregated with zero correlation; everything else is in the third.
There is no diversification between the three terms, and none between SES and IMCC.
The multiplier $m_c$ does not apply to SES: it scales $IMCC_{avg}$ only.

### $C_A$: the latest day against the scaled average

$$C_A = \max\left(IMCC_{t-1} + SES_{t-1},\; m_c \cdot IMCC_{avg} + SES_{avg}\right).$$

MAR33.41 describes the second branch as "a weighted average of the previous 60 days scaled by a multiplier", while its formula uses the plain averages $IMCC_{avg}$ and $SES_{avg}$; the engine and the usual reading take a simple average.
$m_c$ is 1.5 plus the backtesting add-on of MAR32.9 Table 1 and any qualitative add-on (MAR33.42).

With $m_c \ge 1.5$ the averaged branch binds in ordinary conditions.
The latest day binds only when $IMCC_{t-1}$ exceeds roughly $m_c$ times the 60-day average, that is after a jump of more than 50% in the bank's modellable risk.
The requirement is therefore a smoothed number with a floor that follows sudden increases in risk at once and decreases only slowly.

On timing, "the averages of the previous 60 days (IMCC, SES) and or respectively 12 weeks (DRC) have only to be calculated at the end of the quarter for the purpose of calculating the capital requirement" (MAR33.44).
MAR30.2 FAQ1 adds that the measures entering those averages "should be calculated based on a stable set of desks": the results of backtesting, the PLA test and the risk factor eligibility test update the set of eligible desks, the reduced set and the stress period "at the beginning of the 60-day (or 12-week) calculation period".

### The default risk charge

Default risk is a separate model: a one-year, 99.9% VaR of default losses, computed weekly (MAR33.20).
"The DRC requirement model capital requirement is the greater of: the average of the DRC requirement model measures over the previous 12 weeks; or the most recent DRC requirement model measure" (MAR33.22).
It is added to $C_A$ with no multiplier and no diversification against market risk.
Securitisation positions are outside the model and are capitalised by the standardised approach.

### Which desks are where

| Desk status | How it arises | Capital treatment |
| :--- | :--- | :--- |
| Green | Nominated and approved; passes desk backtesting; PLA green | In $IMA_{G,A}$ |
| Amber | As green, but PLA amber | In $IMA_{G,A}$; contributes to the surcharge through $k$ |
| Red or ineligible | Nominated, but fails desk backtesting or PLA | In $C_U$ |
| Out of scope | Not nominated for the model | In $C_U$ |

The bank must nominate in-scope and out-of-scope desks in writing, and "must not nominate trading desks to be out-of-scope for model approval due to capital requirements for a particular trading desk determined using the standardised approach being lower than those determined using the IMA" (MAR30.4(2)).
Desks not nominated at approval are ineligible "for a period of at least one year" (MAR30.4(2)).
$C_U$ "is to be calculated by aggregating all such risks and applying the standardised approach" (MAR33.40): one standardised portfolio made of every out-of-model desk.

To remain a model bank at all, "a minimum of 10% of the bank's aggregated market risk capital requirement must be based on positions held in trading desks that qualify for use of the bank's internal models", assessed quarterly (MAR32.2).
The text gives no formula for that share; the engine's reading is $IMA_{G,A}$ plus any surcharge over $ACR_{total}$.

### The standardised numbers a model bank needs

The aggregation needs four different standardised calculations, each on a different set of desks.

| Number | Set of desks | Used for |
| :--- | :--- | :--- |
| $SA_i$ | Each green or amber desk on its own | The weights in $k$ (MAR33.45) |
| $SA_{G,A}$ | All green and amber desks as one portfolio | The surcharge base and the add-back |
| $C_U$ | All red and out-of-scope desks as one portfolio | The out-of-model requirement |
| $SA_{\text{all desks}}$ | Every desk as one portfolio | The cap, the output floor base, reporting and disclosure |

The standardised approach "must be calculated and reported to the relevant supervisor on a monthly basis" for the whole book (MAR20.2), and on demand (MAR20.3), whatever the model status.
The four numbers are not additive.
The sensitivities-based method nets by risk factor across the whole portfolio, so splitting a book raises the total, and the standardised default risk charge can move either way because the hedge benefit ratio is computed per portfolio.

### Reading the MAR33.43 formula

$$ACR_{total} = \min\left(IMA_{G,A} + \text{surcharge} + C_U,\; SA_{\text{all desks}}\right) + \max\left(0,\; IMA_{G,A} - SA_{G,A}\right).$$

The first argument of the minimum is the natural sum: the model for the desks it covers, the surcharge, and the standardised approach for the rest.
That sum recognises no offset between modelled and non-modelled desks.
RBC25.28 FAQ1 says so directly: the aggregation "does not recognise portfolio effects between trading desks that use either the standardised approach or the internal models approach in order to ensure a sufficiently conservative aggregation of risks".

The minimum caps the sum at the all-standardised requirement.
The cap matters because $C_U + SA_{G,A}$ is normally larger than $SA_{\text{all desks}}$: carving desks out of the standardised portfolio loses the netting between the two groups.
Without the cap, a bank could face a higher requirement for adopting a model that is cheaper than the standardised approach on the desks it covers.

The add-back restores prudence in the opposite case.
If the model's own number exceeds the standardised number for the same desks, the excess is added on top, whether or not the cap has bitten.
So a model that says risk is higher than the standardised approach says is never capped away.

Three regimes follow.

| Condition | $ACR_{total}$ |
| :--- | :--- |
| Sum below $SA_{\text{all desks}}$ and $IMA_{G,A} \le SA_{G,A}$ | $IMA_{G,A} + \text{surcharge} + C_U$ |
| Sum above $SA_{\text{all desks}}$ and $IMA_{G,A} \le SA_{G,A}$ | $SA_{\text{all desks}}$ |
| $IMA_{G,A} > SA_{G,A}$ | $\min(\cdot) + (IMA_{G,A} - SA_{G,A})$, above $SA_{\text{all desks}}$ once the cap binds |

The practical consequence is a break-even that is not the obvious one.
Adding a group of desks to the model lowers the requirement only if $IMA_{G,A}$ is below $SA_{\text{all desks}} - C_U$, the marginal standardised requirement of those desks inside the whole book, which is smaller than their standalone $SA_{G,A}$.

### Is there an SA floor?

Not as a percentage inside the market risk chapter.
Three mechanisms tie the model number to the standardised one, and they are often run together under the name.

1. The cap and the add-back of MAR33.43, described above, which bound the mixed requirement between the cheaper route and the all-standardised number plus any model excess.
2. The PLA surcharge of MAR33.45, which hands back up to half of the model benefit when desks are amber.
3. The output floor of RBC20.4, which applies to the bank's total RWA.

The output floor is the binding one in the Basel design.
The RWA a bank uses is the higher of the sum of credit, market and operational RWA under its nominated approaches, and "72.5% of the sum of the elements ... calculated using only the standardised approaches listed in RBC20.11" (RBC20.4).
For market risk, "if a bank uses the IMA for market risk, then the standardised approach for market risk" enters the floor base (RBC20.11(5)), that is $12.5 \times SA_{\text{all desks}}$, and the model is not permitted in the base (RBC20.12).
The floor is subject to the transitional arrangements of RBC90.

Because the floor is on the total, it is not a floor on market risk.
A bank with a large benefit from credit risk models can have the floor bind while its market risk model saves little, and a trading bank with standardised credit risk may never feel it.
When the floor binds, RWA equals 72.5% of standardised RWA and the model numbers drop out at the margin: more model benefit changes nothing, and each unit of standardised market RWA costs 0.725 units of RWA.
Within market risk alone the most a model can be worth under a binding floor is therefore 27.5% of the standardised number.

### How it is implemented

A capital run for a model bank is an orchestration of separate engines.

- The ES engine produces the three scenario sets per level and the risk-class decomposition; the NMRF engine produces the stress scenarios; the default risk model runs weekly.
- The standardised engine runs on four desk groupings, not one.
- Desk status is a slowly changing input: it is fixed at the start of the averaging period from the quarterly tests (MAR30.2 FAQ1), so a desk that turns red changes $C_U$, $SA_{G,A}$ and the scope of the ES model at once.
- The aggregation layer stores every intermediate number, because the Pillar 3 template for model banks discloses the unconstrained and constrained ES, IMCC, SES, DRC, the surcharge and the standardised comparisons; see [Regulatory reporting and Pillar 3 disclosure](26-Regulatory-Reporting-and-Pillar-3-Disclosure.md).

In the engine, `capital.imcc_from_es` and `capital.imcc_from_weekly_ratio` give IMCC, `nmrf.ses_aggregate` gives SES, `capital.modelled_capital` gives $C_A$, `drc_ima.drc_capital_requirement` the default risk requirement, `capital.desk_status` and `capital.next_desk_zone` the desk classification, `capital.amber_surcharge` the surcharge and `capital.aggregate_capital` the total, with `cap_binds` and `add_back` exposing which regime applies.
`capital.floored_rwa` applies RBC20.4, and `capital.marginal_sa_aggregate` the variant discussed next.

### Jurisdictional differences

The aggregation is the part of the model approach that jurisdictions are changing most in 2026.

- United Kingdom: PRA CP9/26 (19 June 2026) observes that under the simple sum, "as a firm starts to move from predominantly using ASA to applying IMA for a small part of their portfolio, capital requirements can increase artificially", because "diversification benefit is lost".
  It proposes that "instead of ASA requirements for non-modelled positions being added to IMA capital requirements as a simple sum, the difference between the ASA for all positions and the ASA for IMA positions would be used", and to replace the existing partial caps with a permission to cap total requirements at the full standardised level.
- United States: the proposal of 27 March 2026 defines the non-default requirement under the models-based measure as $IMA_{G,A} + (SA_{\text{all desks}} - SA_{G,A})$ (proposed section 204(c)), with a single default risk calculation for all desks, a fallback requirement and an add-on for redesignations added on top.
  $IMA_{G,A}$ there includes the PLA add-on and excludes default risk.
- European Union: the EBA's technical standards define the surcharge with $k$ taken over all desks not classified green; Article 495m of the CRR, inserted by Delegated Regulation (EU) 2026/1221, lets institutions use 12-week averages in place of 60-business-day averages until 31 December 2029, and the regulation allows weekly rather than daily ES and stress scenario calculations in that period.

The UK and US forms replace $C_U$ by the marginal standardised requirement of the non-modelled desks.
They coincide with the Basel number only when there is no netting between the two groups.

## Worked examples

All five examples use one hypothetical bank: the five-desk sample portfolio of the [engine capstone](28-FRTB-Engine-Capstone.md), in USD.
Four desks are nominated for the model (RATES, FXO, EQD, CREDIT) and COMM is out of scope.

### Example 1: the standardised numbers

| Portfolio | Standardised requirement |
| :--- | ---: |
| COMM alone | 8,232,666 |
| CREDIT alone | 27,055,392 |
| EQD alone | 25,793,557 |
| FXO alone | 15,733,068 |
| RATES alone | 25,832,668 |
| Sum of the five desks | 102,647,349 |
| All desks as one portfolio, $SA_{\text{all desks}}$ | 101,433,603 |
| EQD, FXO and RATES as one portfolio, $SA_{G,A}$ | 66,938,923 |
| COMM and CREDIT as one portfolio, $C_U$ | 35,288,057 |

$SA_{G,A} + C_U$ exceeds $SA_{\text{all desks}}$ by 793,377: the netting between the two groups that the split loses.
The standalone figures of EQD, FXO and RATES add to 67,359,292, against 66,938,923 for the three as one portfolio.

### Example 2: desk status

Each nominated desk has 500 days of hypothetical P&L; the tests use the latest 250.

| Desk | Spearman | KS | Exceptions at 99% | Exceptions at 97.5% | Zone |
| :--- | ---: | ---: | ---: | ---: | :--- |
| RATES | 0.980 | 0.032 | 4 | 6 | green |
| FXO | 0.960 | 0.056 | 4 | 10 | green |
| EQD | 0.782 | 0.104 | 5 | 7 | amber |
| CREDIT | 0.555 | 0.132 | 1 | 6 | red |

All four pass desk backtesting (limits of 12 and 30).
EQD is amber on both PLA metrics, and CREDIT is red on both, so CREDIT joins COMM in $C_U$.

### Example 3: IMCC, SES, $C_A$ and DRC

The ES numbers are hypothetical model outputs for the three in-model desks, in USD million.

| Level | $ES_{R,S}$ | $ES_{F,C}$ | $ES_{R,C}$ | Ratio used | Charge |
| :--- | ---: | ---: | ---: | ---: | ---: |
| Portfolio, $IMCC(C)$ | 14.0 | 9.0 | 8.1 | 1.111 | 15.556 |
| Interest rate | 8.0 | 5.0 | 4.6 | 1.087 | 8.696 |
| FX | 6.5 | 4.2 | 4.0 | 1.050 | 6.825 |
| Equity | 9.0 | 6.0 | 5.0 | 1.200 | 10.800 |
| Credit spread | 1.5 | 1.0 | 1.1 | 1 (floored) | 1.500 |

The credit spread ratio $1.0/1.1$ is below 1 and is floored.
The class charges sum to 27.821, so

$$IMCC = 0.5 \times 15.556 + 0.5 \times 27.821 = 21.688.$$

The undiversified ratio is $27.821/15.556 = 1.7885$, so $IMCC = IMCC(C) \times 1.3942$: the constraint adds 39.4% to the fully diversified number.

SES comes from five idiosyncratic equity factors (0.6, 0.5, 0.4, 0.4, 0.3) and four other factors (1.2, 0.9, 0.7, 0.5):

$$SES = \sqrt{0.6^2 + 0.5^2 + 0.4^2 + 0.4^2 + 0.3^2} + \sqrt{(0.6 \times 3.3)^2 + 0.64 \times 2.99} = 1.010 + 2.415 = 3.425.$$

Bank-wide backtesting on the three in-model desks shows 3 exceptions against APL and 2 against HPL, so the count is 3, the zone is green and $m_c = 1.50$.
The three desks' own counts at 99% add to 13; the bank-wide count is not their sum, because exceptions need not coincide and the bank VaR diversifies.

Over the last 60 days IMCC rose into the quarter end, with $IMCC_{avg} = 19.672$ and $SES_{avg} = 3.340$.

$$C_A = \max(21.688 + 3.425,\; 1.50 \times 19.672 + 3.340) = \max(25.113,\; 32.848) = 32.848.$$

At $m_c = 1.7$ the same averages give 36.783 and at 2.0 they give 42.685.
The latest day would bind only if $IMCC_{t-1}$ exceeded 1.50 times $IMCC_{avg}$.

The twelve weekly default risk measures end at 2.95 and average 3.1708, so $DRC = 3.1708$.

### Example 4: the surcharge and the total

$IMA_{G,A} = 32{,}848{,}372 + 3{,}170{,}833 = 36{,}019{,}205$.

$$k = 0.5 \times \frac{25{,}793{,}557}{67{,}359{,}292} = 0.1915, \qquad \text{surcharge} = 0.1915 \times (66{,}938{,}923 - 36{,}019{,}205) = 5{,}919{,}966.$$

$$ACR_{total} = \min(77{,}227{,}229,\; 101{,}433{,}603) + \max(0,\; 36{,}019{,}205 - 66{,}938{,}923) = 77{,}227{,}229.$$

RWA is $12.5 \times 77{,}227{,}229 = 965{,}340{,}363$.
The requirement is 24,206,374 below the all-standardised number, 23.9% lower.
It is made of $C_A$ 42.5%, DRC 4.1%, the surcharge 7.7% and $C_U$ 45.7%.
The share from model-eligible desks is 54.3%, well above the 10% minimum.

### Example 5: what moves the number

| Change | $ACR_{total}$ | Comment |
| :--- | ---: | :--- |
| Base case | 77,227,229 | EQD amber, CREDIT red |
| EQD back in the green zone | 71,307,263 | The surcharge of 5,919,966 disappears |
| Marginal form $IMA_{G,A} + (SA_{\text{all desks}} - SA_{G,A})$, no surcharge | 70,513,885 | $C_U$ of 35,288,057 becomes 34,494,680 |
| CREDIT repaired, all four nominated desks green, $IMA_{G,A} = 50.5$m | 58,732,666 | Only COMM left in $C_U$ |

The difference between the second and third rows is 793,377, the netting lost between the two groups in Example 1.
That is the amount the UK and US formulations give back.

Now suppose only RATES is on the model.
$SA_{G,A} = 25{,}832{,}668$ and $C_U = 76{,}676{,}014$ for the other four desks, a sum of 102,508,682, which is 1,075,078 above $SA_{\text{all desks}}$.

| $IMA_{G,A}$ for RATES | $ACR_{total}$ | Cap binds | Add-back |
| ---: | ---: | :--- | ---: |
| 20.0m | 96,676,014 | no | 0 |
| 25.5m | 101,433,603 | yes | 0 |
| 28.0m | 103,600,936 | yes | 2,167,332 |

At 25.5m the model is cheaper than the standardised approach for the desk (25.83m), yet the simple sum exceeds the all-standardised requirement and the cap sets the answer.
The model lowers capital only below $SA_{\text{all desks}} - C_U = 24{,}757{,}590$.
At 28.0m the model is more expensive than the standardised approach for its desk, and the excess of 2,167,332 is added to the capped amount.

### Example 6: the output floor

Market risk RWA is 965.3m with the model and 1,267.9m all-standardised.
Add hypothetical credit and operational RWA (USD million).

| Bank | Credit RWA, nominated | Credit RWA, standardised | Operational RWA | Pre-floor RWA | 72.5% of standardised | RWA used |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| Trading bank | 2,500.0 | 3,100.0 | 900.0 | 4,365.3 | 3,819.2 | 4,365.3 |
| IRB-heavy bank | 4,000.0 | 6,200.0 | 900.0 | 5,865.3 | 6,066.7 | 6,066.7 |

For the first bank the floor does not bind and the market risk model is worth its full 23.9%.
For the second the floor adds 201.4, and from there a further fall in model market RWA changes nothing, while 100 more of standardised market RWA adds 72.5.
The same market risk model has a different value in the two banks, which is why the model decision cannot be taken inside the market risk function alone.
The framework's own illustration in RBC20.13 has pre-floor RWA of 76, standardised RWA of 140 and floored RWA of 101.5.

## Pitfalls

- Multiplying SES or DRC by $m_c$: the multiplier applies to the 60-day average of IMCC only.
- Diversifying SES against IMCC, or the three SES terms against each other: they add.
- Forgetting the floor of 1 on $ES_{F,C}/ES_{R,C}$ at risk-class level: it applies to each of the six ES numbers separately.
- Using a different stress period for the risk-class ES than for the portfolio ES: MAR33.15(1) requires the same one.
- Computing $k$ with $SA_{G,A}$ in the denominator: the weights use the sum of standalone $SA_i$, which is a different number.
- Adding desk-level standardised numbers to get $C_U$ or $SA_{G,A}$: each is one standardised portfolio, and the standardised approach is not additive across desks.
- Comparing a desk's model number with its standalone standardised number to decide whether the model saves capital: the break-even is the marginal number $SA_{\text{all desks}} - C_U$.
- Reading the minimum in MAR33.43 as a floor: it is a cap at the all-standardised requirement, and the add-back can take the total above it.
- Calling the output floor a market risk floor: it applies to total RWA across risk types, with standardised market risk for all desks in its base.
- Changing the desk set inside the 60-day window: the averages should be computed on a stable set of desks fixed at the start of the period.
- Assuming the Basel sum everywhere: the UK proposal and the US proposal use the marginal standardised requirement of the non-modelled desks.

## Interview questions

> [!question]- frtb-agg-imcc-formula | Write IMCC and explain each term.
> $IMCC = \rho\,IMCC(C) + (1-\rho)\sum_i IMCC(C_i)$ with $\rho = 0.5$ (MAR33.15).
> $IMCC(C)$ is the stress-calibrated ES with all modellable risk factors shocked, $ES_{R,S} \times \max(1, ES_{F,C}/ES_{R,C})$.
> $IMCC(C_i)$ is the same with only broad risk class $i$ shocked, for interest rate, credit spread, equity, FX and commodity.
> The bank keeps half of the cross-class diversification its model measures.

> [!question]- frtb-agg-imcc-worked | IMCC(C) is 15.556 and the risk-class charges are 8.696, 6.825, 10.800 and 1.500. What is IMCC, and how much does the constraint add?
> $21.688$.
> The class charges sum to 27.821, and $0.5 \times 15.556 + 0.5 \times 27.821 = 21.688$.
> That is 1.3942 times the fully diversified number, an addition of 39.4%.

> [!question]- frtb-agg-ratio-floor | A risk class has ES_R,S = 1.5, ES_F,C = 1.0 and ES_R,C = 1.1. What is its IMCC(C_i)?
> $1.5$.
> The ratio $ES_{F,C}/ES_{R,C} = 0.909$ is floored at 1 (MAR33.6), so the charge is $ES_{R,S}$ itself.
> The floor applies to the portfolio and to each risk class separately.

> [!question]- frtb-agg-weekly-ratio | Must all the risk-class ES numbers be computed every day?
> No.
> MAR33.15 FAQ1 rewrites $IMCC = IMCC(C) \times (\rho + (1-\rho)\,r)$ with $r = \sum_i IMCC(C_i)/IMCC(C)$.
> $ES_{R,S}$, $ES_{F,C}$ and $ES_{R,C}$ for the portfolio are daily, while the ratio $r$ may be updated weekly if that does not systematically understate risk and the bank can switch to daily on request.

> [!question]- frtb-agg-ca-formula | Write C_A and say which branch normally binds.
> $C_A = \max(IMCC_{t-1} + SES_{t-1},\ m_c \cdot IMCC_{avg} + SES_{avg})$ with 60-day averages (MAR33.41).
> With $m_c \ge 1.5$ the averaged branch binds in ordinary conditions.
> The latest day binds only when IMCC has jumped to roughly $m_c$ times its 60-day average.

> [!question]- frtb-agg-ca-worked | IMCC and SES are 21.688 and 3.425 today, their 60-day averages are 19.672 and 3.340, and m_c is 1.5. What is C_A, and what would it be at m_c = 2.0?
> $32.848$, and $42.685$ at 2.0.
> The latest-day branch is $25.113$ and the averaged branch is $1.5 \times 19.672 + 3.340 = 32.848$.
> The multiplier scales only the IMCC average, so the red zone adds $0.5 \times 19.672 = 9.836$.

> [!question]- frtb-agg-what-is-multiplied | Which components of the model requirement are scaled by the multiplier?
> Only the 60-day average of IMCC.
> SES enters at its average and at its latest value unscaled, and the default risk charge is added outside $C_A$ as the greater of its latest value and 12-week average (MAR33.22).

> [!question]- frtb-agg-ses-three-terms | How are non-modellable risk factor charges aggregated, and against what do they diversify?
> In three terms that add: idiosyncratic credit spread factors with zero correlation, idiosyncratic equity factors with zero correlation, and all others with $\rho = 0.6$ (MAR33.17).
> The third term is $\sqrt{(\rho\sum SES_k)^2 + (1-\rho^2)\sum SES_k^2}$.
> There is no diversification between the three terms or against IMCC.

> [!question]- frtb-agg-acr-formula | Write the aggregate capital requirement for a bank with modelled and non-modelled desks.
> $ACR_{total} = \min(IMA_{G,A} + \text{surcharge} + C_U,\ SA_{\text{all desks}}) + \max(0,\ IMA_{G,A} - SA_{G,A})$ (MAR33.43).
> $IMA_{G,A} = C_A + DRC$ for the green and amber desks, $C_U$ is the standardised requirement of the other desks as one portfolio, and RWA is 12.5 times the result (MAR33.46).

> [!question]- frtb-agg-cap-purpose | Why does MAR33.43 take a minimum with the all-desk standardised requirement?
> Because the simple sum gives no netting between modelled and non-modelled desks.
> $C_U + SA_{G,A}$ is normally above $SA_{\text{all desks}}$, so a bank could otherwise pay more for adopting a model that is cheaper on the desks it covers.
> The cap limits the mixed requirement to what the bank would hold with no model.

> [!question]- frtb-agg-add-back | What does the term max(0, IMA_G,A - SA_G,A) do?
> It adds the excess of the model's number over the standardised number for the same desks.
> Without it the cap would let a bank whose model shows more risk than the standardised approach hold only the standardised amount.
> In the note's example a model number of 28.0m against a desk SA of 25.83m gives $101{,}433{,}603 + 2{,}167{,}332 = 103{,}600{,}936$.

> [!question]- frtb-agg-breakeven | A desk's standalone SA is 25.83m. Its model number is 25.5m. Does putting only this desk on the model reduce the bank's capital?
> Not necessarily, and not in the note's example.
> The other desks cost 76.68m as a standardised portfolio, so the sum is 102.18m, above the all-standardised 101.43m, and the cap sets the requirement at 101.43m.
> The model reduces capital only if its number is below $SA_{\text{all desks}} - C_U = 24.76$m, the desk's marginal standardised requirement.

> [!question]- frtb-agg-four-sa-numbers | Which standardised calculations does a model bank need for the aggregation?
> Four.
> $SA_i$ for each green or amber desk on its own, for the weights in $k$.
> $SA_{G,A}$ for all green and amber desks as one portfolio, for the surcharge base and the add-back.
> $C_U$ for all red and out-of-scope desks as one portfolio.
> $SA_{\text{all desks}}$ for the whole book, for the cap, the output floor and reporting.

> [!question]- frtb-agg-red-desk-effect | A nominated desk turns red. Which numbers in the aggregation change?
> $C_U$ rises because the desk joins the out-of-model standardised portfolio.
> $SA_{G,A}$ and the sum of $SA_i$ fall, which changes the surcharge base and $k$.
> $IMA_{G,A}$ is recomputed without the desk, including the scope of the bank-wide ES and backtesting.
> $SA_{\text{all desks}}$ does not change.

> [!question]- frtb-agg-ten-percent | What is the 10% requirement?
> At least 10% of the bank's aggregated market risk capital requirement must come from positions in desks that qualify for the model, assessed quarterly (MAR32.2).
> Below that the bank is not eligible to use the model at all.
> In the note's example the share is 54.3%.

> [!question]- frtb-agg-sa-floor | Is there a floor on IMA capital relative to the standardised approach?
> Not as a percentage inside MAR33.
> The comparison that binds is the output floor of RBC20.4: total RWA is at least 72.5% of total RWA computed with standardised approaches only, in which market risk enters as the standardised approach for all desks (RBC20.11).
> Inside MAR33 the links are the cap and add-back of MAR33.43 and the PLA surcharge of MAR33.45.

> [!question]- frtb-agg-output-floor-binding | A bank's output floor binds. What is the marginal value of reducing its modelled market risk RWA, and of reducing its standardised market risk RWA?
> Zero for the modelled number, and 0.725 per unit for the standardised number.
> When the floor binds, RWA equals 72.5% of the all-standardised total, so model outputs drop out at the margin.
> In the note's example the floor adds 201.4m of RWA to an IRB-heavy bank, after which only standardised numbers matter.

> [!question]- frtb-agg-marginal-variant | How do the March 2026 US proposal and PRA CP9/26 change the aggregation?
> Both replace the standalone standardised requirement of the non-modelled desks by the marginal one: $IMA_{G,A} + (SA_{\text{all desks}} - SA_{G,A})$.
> That keeps the standardised netting between modelled and non-modelled desks.
> On the note's bank it turns a $C_U$ of 35,288,057 into 34,494,680, a difference of 793,377.

> [!question]- frtb-agg-stable-desk-set | When during the quarter do test results change the set of desks entering the averages?
> At the beginning of the 60-day (or 12-week) calculation period.
> MAR30.2 FAQ1 says the risk measures entering the averages should be calculated on a stable set of desks, with backtesting, PLA and eligibility test results, the reduced set and the stress period updated at the start of the period.
> The averages themselves need only be computed at the end of the quarter (MAR33.44).

## Further reading

- Basel Committee on Banking Supervision, Basel Framework, chapter MAR33, paragraphs MAR33.13 to MAR33.17, MAR33.22 and MAR33.40 to MAR33.46, https://www.bis.org/committees/bcbs/basel-framework/standard/mar/33/inforce/2023-01-01/published/2020-06-05.
- Basel Framework, chapter MAR30, paragraphs MAR30.2 (FAQ1) and MAR30.4, https://www.bis.org/committees/bcbs/basel-framework/standard/mar/30/inforce/2023-01-01/published/2024-07-05.
- Basel Framework, chapter MAR32, paragraph MAR32.2, and chapter MAR20, paragraphs MAR20.2 and MAR20.3.
- Basel Framework, chapter RBC20, paragraphs RBC20.4 and RBC20.11 to RBC20.13, https://www.bis.org/committees/bcbs/basel-framework/standard/rbc/20/inforce/2023-01-01/published/2020-11-26.
- Basel Framework, chapter RBC25, paragraph RBC25.28 and FAQ1, https://www.bis.org/committees/bcbs/basel-framework/standard/rbc/25/inforce/2023-01-01/published/2020-03-27.
- Prudential Regulation Authority, CP9/26, *Basel 3.1: Adjustments to the internal model approach for market risk*, 19 June 2026, proposal 4.
- Office of the Comptroller of the Currency, Federal Reserve Board and FDIC, proposed rule, *Federal Register* volume 91, 27 March 2026, document 2026-05959, section V.A.3.b and proposed section 204(c).
- European Commission, Delegated Regulation (EU) 2026/1221 of 4 June 2026 (document C(2026) 3647 final), Article 495m and recital 9.

## In this repo and The-Distinguished-Engineer

- [FRTB: Internal Model Approach - Expected Shortfall](../17-Regulatory-Capital-Basel-and-FRTB/10-FRTB-Internal-Model-Approach-ES.md) and [Capital, RWA and the Basel Framework](../17-Regulatory-Capital-Basel-and-FRTB/01-Capital-RWA-and-the-Basel-Framework.md) are the overviews this note builds on.
- [IMA: Expected Shortfall and Liquidity Horizons](14-IMA-Expected-Shortfall-and-Liquidity-Horizons.md), [The PLA Test in Practice](19-PLA-Test-in-Practice.md) and [Backtesting and the Capital Multiplier](20-Backtesting-and-the-Capital-Multiplier.md) supply the inputs.
- [FRTB Engine Capstone](28-FRTB-Engine-Capstone.md) builds the standardised numbers of the same five-desk bank.
- [Capital Optimisation and Desk Strategy](25-Capital-Optimisation-and-Desk-Strategy.md) uses the break-even of this note to decide which desks to model.
- [frtb_21_ima_aggregation.py](code/frtb_21_ima_aggregation.py) prints and asserts every number in this note.
- [frtb_engine/ima/capital.py](code/frtb_engine/ima/capital.py) is the engine module, tested by [test_ima_capital.py](code/frtb_engine/tests/test_ima_capital.py) and [test_ima_capital_aggregation.py](code/frtb_engine/tests/test_ima_capital_aggregation.py).
