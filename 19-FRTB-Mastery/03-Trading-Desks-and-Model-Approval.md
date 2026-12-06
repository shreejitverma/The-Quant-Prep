---
type: concept
track: [quant-risk, quant-dev]
tier: advanced
status: solid
prereqs: [frtb-backtesting-and-pla-testing, frtb-internal-model-approach-es, frtb-implementation-challenges-and-desk-strategy, frtb-map-and-how-to-read-mar, scope-boundary-and-internal-risk-transfers]
est_hours: 6
sources: [Basel Framework MAR10 MAR11 MAR12 MAR30 MAR32 MAR33 MAR90 MAR99 RBC25 (versions effective 1 January 2023 read on bis.org on 4 December 2026), ECB guide to internal models (June 2026) Market risk CRR3 chapter section 2, PRA Rulebook Trading Book (CRR) Part Article 104b (in force from 1 January 2027), US joint proposal Regulatory Capital Rules Category I and II Banking Organizations (Federal Register 27 March 2026 document 2026-05959) definitions and sections __.204 and __.212, BCBS Minimum capital requirements for market risk d457 (January 2019)]
---

# Trading Desks and Model Approval

## TL;DR

- The trading desk is the unit of internal model approval: the bank proposes the structure, the supervisor approves it as part of model approval (MAR12.2), and every desk needs a head trader, a business strategy, a risk scope, limits and weekly risk reports (MAR12.4, MAR12.5).
- Model approval has three prongs: bank-wide qualitative standards, nominating desks in or out of scope (never because the SA is cheaper), and desk-by-desk approval kept alive by quarterly backtesting and PLA tests (MAR30.4).
- A desk leaves the IMA for the SA if it has more than 12 exceptions at 99% or more than 30 at 97.5% over 12 months (MAR32.19) or lands in the PLA red zone (MAR32.43); it comes back only when green in PLA and clean in backtesting, so an amber result does not readmit it.
- Desk backtesting is a coarse filter: a correct model fails it with probability 1.936e-06 in a year, and true volatility must exceed the model's by about 42% (a 30% volatility understatement) before a desk fails half the time; PLA and internal validation do the fine work.
- Amber desks stay on the model with a surcharge $k \times \max(0, \text{SA}_{G,A} - \text{IMA}_{G,A})$, and at least 10% of the bank's market risk capital must come from eligible desks for the bank to keep the IMA (MAR32.2, MAR33.45).

## Learning objectives

- Design a trading desk structure that meets MAR12 and survives supervisory review.
- Lay out the IMA approval process and the qualitative and validation standards of MAR30.
- Classify desks by backtesting and PLA, track their status quarter by quarter and compute the capital consequence.
- Quantify how strict desk-level backtesting is for a correct and a mis-scaled model.
- Compare the EU, UK and US treatments of desks and approval.

## Core concepts

### What a trading desk is (MAR12)

A trading desk is "a group of traders or trading accounts that implements a well defined business strategy operating within a clear risk management structure" (MAR12.1); MAR10.3 adds that it pursues revenue or market presence by assuming and managing risk.
The bank defines its desks, consistent with its organisation, writes a policy document per desk, and the supervisor approves the structure as part of initial and ongoing model approval and may judge whether it is granular enough for the bank's size (MAR12.2).
Sub-desks below the approved structure need no approval and play no role in capital (MAR12.3).

The key attributes of MAR12.4:

| Attribute | Requirement |
| :--- | :--- |
| Identity | An unambiguously defined group of traders or trading accounts; each trading account belongs to one desk only |
| Head trader | One, or up to two with clearly separated roles or one overseeing the other; direct oversight of the desk |
| Traders | Each with a defined speciality; presumed on one desk; working across desks only with a justified reason, never to improve backtesting or PLA outcomes |
| Risk scope | The desk's overall risk class and permitted risk factors, consistent with its objectives |
| Reporting line and pay | Clear line to senior management; a compensation policy linked to the desk's objectives |
| Business strategy | Documented, with an annual budget and staffing plan and management information covering revenue, costs and RWA |
| Economics | What the strategy earns from, how much is customer-driven, permissible instruments, hedging strategy, expected hedge slippage, expected holding period |
| Risk management | Named oversight groups; limits based on the business strategy, reviewed at least annually; trader mandates |
| Reports | At least weekly: P&L reviewed by Product Control, internal and regulatory risk measures including desk VaR and ES, their sensitivities, backtesting and p-values |

For every desk the bank must also have inventory ageing reports, daily limit reports with breaches and follow-up, intraday limit reports where it trades intraday, and market liquidity assessments (MAR12.5).
Banking book FX and commodity positions sit on notional desks (MAR12.6), and the GIRR internal risk transfer desk is exempt from the qualitative criteria (FAQ1 to RBC25.25); both meet only the quantitative tests if modelled.

### Model approval (MAR30)

The use of internal models needs the supervisor's explicit approval (MAR30.1), which requires at minimum a conceptually sound risk management system implemented with integrity, enough skilled staff in trading, risk control, audit and back office, a track record of reasonable accuracy, a stress testing programme, and positions held only on desks approved for the model and passing the tests (MAR30.2).
The supervisor may require a period of initial monitoring and live testing first (MAR30.3), and the bank must provide a one-year backtesting and PLA report for approval (MAR32.3).

MAR30.4 sets the three prongs:

1. The organisational infrastructure, including the desk structure, and the bank-wide model meet the qualitative criteria of MAR30.5 to MAR30.16; "bank-wide" means the desks nominated as in scope (FAQ1 to MAR30.4).
2. The bank nominates desks in and out of scope in writing (MAR30.4(2)(a)); it "must not nominate trading desks to be out-of-scope for model approval due to capital requirements ... determined using the standardised approach being lower" (MAR30.4(2)(b)); out-of-scope desks use the SA with all other SA positions (MAR30.4(2)(c)); desks not nominated at approval are ineligible for at least a year from the latest approval (MAR30.4(2)(d)).
3. The supervisor approves desks individually; each must pass the PLA test and backtesting on an ongoing basis, tested quarterly (MAR30.4(3)(a) to (c)); risk factors passing the RFET go into ES, the others into SES (MAR30.4(3)(d), (e)).

Securitisations are outside the IMA, so they may not sit on an IMA desk; their hedges may sit with them on SA desks (FAQ2 to MAR30.4).
Desks with issuer default risk pass a two-stage approval: the market risk model first, then the default risk model, and a desk failing either goes to the SA (footnote 1 to MAR32.19).

The qualitative standards a supervisor tests (MAR30.5 to MAR30.16):

- An independent risk control unit designs and runs the risk management system, produces daily reports and reports to senior management (MAR30.6), and runs desk-level backtesting and PLA (MAR30.7).
- A validation unit separate from model development validates all IMA models initially and at least annually (MAR30.8); [note 27](27-Model-Validation-and-Supervisory-Review.md) covers it.
- The board and senior management are actively involved and can enforce position reductions (MAR30.9).
- The capital model and the internal risk model share their core design, valuation models and risk factor set, deviating only where regulation requires (MAR30.10).
- Stress testing is reviewed monthly by senior management and feeds the capital assessment and limits (MAR30.11, MAR30.12, MAR30.19 to MAR30.23).
- Significant model changes need prior approval (MAR30.14), and the model must cover every position in its scope (MAR30.15).
- Internal audit or the external auditor reviews the whole measurement system at least annually, in enough detail to say which desks are affected by any failing (MAR30.16).

### Keeping a desk on the model (MAR32 and MAR33)

| Test | Frequency | Failure | Paragraph |
| :--- | :--- | :--- | :--- |
| Desk backtesting, one-day VaR at 99% and 97.5% against APL and HPL, last 12 months | Daily data, quarterly classification | More than 12 exceptions at 99% or more than 30 at 97.5% | MAR32.18, MAR32.19 |
| PLA test, Spearman correlation and KS distance between RTPL and HPL over 250 days | Quarterly | Red if correlation below 0.70 or KS above 0.12; amber between red and green | MAR32.42 |
| Bank-wide backtesting, 99% VaR | Daily data | Sets $m_c$ from 1.50 to 2.00 | MAR32.9, MAR33.42 |
| Share of capital from eligible desks | Quarterly | Below 10% of aggregate market risk capital: the bank loses IMA eligibility | MAR32.2 |

The path rules (MAR32.43, MAR32.44):

- A red or backtesting-failing desk goes to the SA, with its positions pooled with the out-of-scope desks in $C_U$ (MAR33.40).
- It stays on the SA until it produces a PLA green result and has met the backtesting requirement over the past 12 months; an amber result keeps it on the SA.
- An amber desk is still an IMA desk, pays a share of the surcharge, and returns to green once green and passing backtesting.
- The Pillar 1 consequences of amber and red apply from 1 January 2024 (MAR90.1).

FAQ1 to MAR30.2 makes the quarterly mechanics concrete: update the set of eligible desks, the reduced risk factor set and the stress period at the start of each 60-day (or 12-week) averaging window, using test results dated close to the previous quarter end, so the averages run on a stable set of desks.
MAR33.44 repeats that the averages are needed only at quarter end.

### How strict is desk-level backtesting?

With independent days, a correct model's 99% exceptions over 250 days are Binomial(250, 1%) with mean 2.5, and its 97.5% exceptions Binomial(250, 2.5%) with mean 6.25.
A 99% exception is also a 97.5% exception, so the pair is multinomial: each day is beyond the 99% VaR (1%), between the two VaRs (1.5%) or neither (97.5%).
Summing the multinomial exactly, a correct model fails MAR32.19 with probability 1.936e-06, almost all of it from the 99% count; the 97.5% count adds at most 3.9e-13.
If P&L is normal and the true volatility is $k$ times the model's, the daily exception probabilities become $1 - \Phi(z_{99}/k)$ and $1 - \Phi(z_{97.5}/k)$.
Failure probability is 5.36% at $k = 1.25$, 75.0% at $k = 1.5$ and 50% at $k = 1.4193$, when the daily 99% exception rate is 0.0506.
So desk backtesting removes grossly wrong models; detecting moderate mis-specification is the job of the PLA test, the bank-wide multiplier and internal validation tests such as Kupiec's ([note 27](27-Model-Validation-and-Supervisory-Review.md)).

### Jurisdictional differences

- EU: trading desks are set in CRR Article 104b and IMA permission desk by desk in Article 325az.
  The ECB may ask which desks hold banking book instruments, IRTs, banking book interest rate hedges, multiple legal entities, equity or credit spread risk factors, xVA hedges or back-to-back trades (guide, June 2026, section 2.2, paragraph 6).
  Desk requirements apply at each consolidation level for which approval is sought (paragraph 7); in section 2.4, there is no risk-class partial use inside a desk and the ES and DRC models go together (paragraph 14), the ECB may ask for the SA against IMA difference to test out-of-scope nominations (paragraph 15), the 10% threshold is monitored at least at each quarter-end at each approval level and if the SA share exceeds 90% the SA is used for all desks (paragraph 16), and new desks need new permission with desk status history kept for at least three years (paragraph 18).
- UK: from 1 January 2027 the Trading Book (CRR) Part Article 104b(2) requires at least one and no more than two head dealers per desk and forbids a desk structure "structured solely for the purpose of optimising own funds requirements"; banking book FX and commodity positions and, where no dedicated desk exists, GIRR internal hedges sit on notional desks exempt from the qualitative requirements (Article 104b(3) to (5)).
- US proposal (27 March 2026): a trading desk is a unit that buys or sells market risk covered positions, structured for a well-defined business strategy, with appropriate limit setting and review, coordinated trading, common risk metrics and limits, joint compliance reporting and trades booked together (definitions); a model-eligible desk needs the agency's approval under section __.212(b)(2) and keeps it only while it remains eligible; the models-based measure adds a "PLA add-on" inside $\text{IMA}_{G,A}$ instead of a separate amber surcharge (section __.204(c)).

### Desk design in practice

- Granularity trades off against PLA: a desk that mixes products priced by different models or driven by different risk factors is harder to explain with RTPL, while a desk cut too fine loses hedges between desks; MAR12.4 forbids allocating traders across desks to improve test outcomes.
- The SA standalone number of each eligible desk (MAR11.8) is both the fallback cost and the surcharge weight, so the desk that most needs the model is the one whose SA is largest relative to its IMA.
- A desk that fails costs its standalone SA immediately, and after a backtesting failure it returns only once the exceptions have rolled out of the 12-month window; that persistence is a reason to monitor the PLA metrics and exception counts between the quarterly tests.
- Supervisory findings from the ECB's TRIM (pre-FRTB, April 2021) show where approvals fail: 159 findings on regulatory backtesting, most on how APL and HPL were defined (fees, commissions, valuation adjustments, theta) and on business-day definitions and missing P&L days, and 152 on IMA scope (TRIM report, section 4.4.2).

## Worked examples

All numbers are printed and asserted by [code/frtb_03_desks_model_approval.py](code/frtb_03_desks_model_approval.py).
Desk P&L is simulated (seed 20261204, Student t P&L with 5 degrees of freedom scaled to unit variance); every desk and capital input is hypothetical.

### Example 1: four desks through the quarterly tests

Each desk's VaR uses a model volatility (RATES 1.05, CREDIT 1.10, EMFX 1.10, EXOTICS 0.60) and its RTPL equals HPL plus noise (15%, 70%, 100% and 20% of the P&L volatility).

| Desk | Exceptions 99% | Exceptions 97.5% | Spearman | KS | PLA zone | Backtest | Status |
| :--- | ---: | ---: | ---: | ---: | :--- | :--- | :--- |
| RATES | 1 | 3 | 0.981 | 0.044 | green | pass | IMA green |
| CREDIT | 3 | 5 | 0.758 | 0.084 | amber | pass | IMA amber |
| EMFX | 3 | 6 | 0.632 | 0.164 | red | pass | SA |
| EXOTICS | 23 | 30 | 0.967 | 0.044 | green | fail | SA |

- CREDIT is amber on correlation alone: 0.758 is between 0.70 and 0.80 while its KS of 0.084 is below 0.09.
- EMFX fails both PLA metrics: the risk model misses half of what drives its P&L.
- EXOTICS explains its P&L well but understates risk: 23 exceptions at 99% fail MAR32.19, while exactly 30 at 97.5% would not have failed on their own, since the rule is "more than 30".

Each figure is checked against brute-force exception counts, Spearman's rank-difference formula and a brute-force KS distance.

### Example 2: the capital consequence

Hypothetical standalone SA capital: RATES 40, CREDIT 30, EMFX 25, EXOTICS 35 (millions); SA of RATES and CREDIT together 60, of EMFX and EXOTICS together 52, of all desks 110; modelled capital $C_A = 28$ and IMA DRC 6 for the green and amber desks.

- $k = 0.5 \times 30 / (40 + 30) = 3/14 = 0.2143$ (MAR33.45).
- Surcharge $= k \times \max(0, 60 - 34) = 39/7 = 5.5714$.
- $\text{ACR}_{\text{total}} = \min(34 + 5.5714 + 52, 110) + \max(0, 34 - 60) = 641/7 = 91.5714$, and RWA = 1144.64.
- The IMA share is $39.5714 / 91.5714 = 43.2\%$, above the 10% of MAR32.2.

### Example 3: quarterly paths

| Desk | Q1 | Q2 | Q3 | States |
| :--- | :--- | :--- | :--- | :--- |
| EMFX | red, pass | amber, pass | green, pass | SA, SA, IMA green |
| EXOTICS | green, fail | green, pass | amber, pass | SA, IMA green, IMA amber |
| CREDIT | amber, pass | amber, pass | green, pass | IMA amber, IMA amber, IMA green |

EMFX's amber Q2 does not readmit it (MAR32.43(2)).
The EXOTICS path assumes the trailing 12-month backtest is clean again by Q2, which in reality takes the failing exceptions rolling out of the window.
The engine's `rules.desk_eligibility.state_path` is checked against a transition table written from the text.

### Example 4: the power of desk backtesting

- Correct model: 1.936e-06 per year.
- True volatility 25% above the model's: 5.36%.
- 50% above: 75.0%, and a seeded simulation of 20,000 years gives 0.745 with a standard error of 0.0031.
- Half of desks fail only at $k = 1.4193$.

## Pitfalls

- Drawing desks to suit capital rather than the business: MAR12.4 and the UK's Article 104b(2) both forbid optimising test outcomes or own funds by desk design.
- Nominating a desk out of scope because its SA is lower (MAR30.4(2)(b)), then trying to bring it in within a year (MAR30.4(2)(d)).
- Putting securitisations, or positions outside the model's approved scope, on an IMA desk (FAQ2 to MAR30.4).
- Treating an amber PLA result as a way back from the SA: return needs green and clean backtesting (MAR32.43).
- Counting a missing P&L or VaR day as no exception: it counts as an exception (MAR32.18(2)).
- Changing the desk set mid-quarter so the 60-day averages mix desks (FAQ1 to MAR30.2).
- Approving the market risk model on a credit desk and assuming the DRC model comes with it: it is a second stage (footnote 1 to MAR32.19).
- Reading desk backtesting as a sensitive accuracy test: true volatility can be 25% above the model's (a 20% volatility understatement) and the desk still passes 94.6% of the time.

## Interview questions

> [!question]- frtb-deskapp-definition | What is a trading desk for FRTB purposes and who defines it?
> A group of traders or trading accounts implementing a well-defined business strategy within a clear risk management structure (MAR12.1).
> The bank proposes the structure per its organisation, with a policy document per desk; the supervisor approves it as part of initial and ongoing model approval and may require more granularity (MAR12.2).

> [!question]- frtb-deskapp-head-trader | How many head traders may a desk have?
> One, or up to two if their roles are clearly separated or one has ultimate oversight of the other (MAR12.4(1)(b)).
> The UK rule from 2027 says at least one and no more than two head dealers (Trading Book (CRR) Part Article 104b(2)).

> [!question]- frtb-deskapp-attributes | What documentation and reports must every desk have?
> A documented business strategy with annual budget, staffing plan and management information on revenue, costs and RWA; a risk scope and permitted risk factors; limits reviewed at least annually and trader mandates; at least weekly P&L and risk reports including VaR, ES, sensitivities, backtesting and p-values (MAR12.4).
> Plus inventory ageing, daily limit, intraday limit and market liquidity reports (MAR12.5).

> [!question]- frtb-deskapp-three-prongs | What are the three prongs of IMA approval?
> Bank-wide qualitative criteria for the organisation, desk structure and model (MAR30.5 to MAR30.16); nomination of desks in and out of scope in writing; and supervisory approval desk by desk, kept by quarterly PLA tests and backtesting, with RFET deciding between ES and SES for each risk factor (MAR30.4).

> [!question]- frtb-deskapp-cherry-picking | May a bank leave a desk out of model scope because the SA charge is lower?
> No (MAR30.4(2)(b)).
> Desks not nominated at approval are also ineligible for at least one year from the latest approval (MAR30.4(2)(d)), and the ECB may ask for the SA against IMA difference to test the motive (guide, section 2.4, paragraph 15).

> [!question]- frtb-deskapp-backtest-rule | When does a desk fail desk-level backtesting?
> With more than 12 exceptions at the 99% VaR or more than 30 at the 97.5% VaR in the most recent 12 months, counting the greater of APL and HPL exceptions and treating a missing P&L or VaR as an exception (MAR32.18, MAR32.19).
> All the desk's positions then go to the SA.

> [!question]- frtb-deskapp-pla-zones | What are the PLA zones and their consequences?
> Green: Spearman above 0.80 and KS below 0.09; red: Spearman below 0.70 or KS above 0.12; amber otherwise (MAR32.42).
> Red desks go to the SA (MAR32.43); amber desks stay on the IMA and pay a share of the capital surcharge (MAR32.44, MAR33.45).

> [!question]- frtb-deskapp-return | A desk went red last quarter and is amber this quarter. Is it back on the IMA?
> No.
> It stays on the SA until it produces a PLA green result and has met the backtesting requirement over the past 12 months (MAR32.43).

> [!question]- frtb-deskapp-surcharge | How is the amber surcharge computed?
> $k \times \max(0, \text{SA}_{G,A} - \text{IMA}_{G,A})$ with $k = 0.5 \times \sum_{\text{amber}} \text{SA}_i / \sum_{\text{green and amber}} \text{SA}_i$ (MAR33.45).
> With standalone SA of 40 green and 30 amber, $k = 3/14$; with $\text{SA}_{G,A} = 60$ and $\text{IMA}_{G,A} = 34$ the surcharge is 5.5714.

> [!question]- frtb-deskapp-ten-percent | What is the 10% rule?
> At least 10% of the bank's aggregate market risk capital requirement must come from positions on desks that qualify for the internal model by passing backtesting and PLA, assessed quarterly (MAR32.2).
> Below it, the bank loses eligibility for the IMA; the ECB applies the threshold at each level of approval.

> [!question]- frtb-deskapp-backtest-power | How likely is a correct VaR model to fail desk backtesting in a year, and what does it take to fail half the time?
> About 1.936e-06, essentially $P(\text{Binomial}(250, 1\%) > 12)$.
> With normal P&L, the true volatility must be 1.4193 times the model's for a 50% failure probability; at 1.25 times it is only 5.36%.

> [!question]- frtb-deskapp-drc-two-stage | How are desks with issuer default risk approved?
> In two stages: the market risk model must pass backtesting and PLA first, then the desk may apply to model default risk; failing either sends the desk to the SA (footnote 1 to MAR32.19).
> The ECB expects the ES and DRC models to be used together on a desk (guide, section 2.4, paragraph 14).

> [!question]- frtb-deskapp-securitisation | Can a securitisation sit on an IMA desk?
> No: securitisations are out of scope of the IMA and must sit on SA desks, possibly with their hedges (FAQ2 to MAR30.4).

> [!question]- frtb-deskapp-quarter-timing | When in the quarter should eligibility tests be updated for capital?
> At the start of each 60-day (or 12-week) averaging period, using backtesting, PLA and RFET results dated close to the previous quarter end, so the averages are computed on a stable set of desks (FAQ1 to MAR30.2, MAR33.44).

> [!question]- frtb-deskapp-qualitative | Name five qualitative standards a supervisor checks before approving an IMA.
> An independent risk control unit reporting to senior management (MAR30.6); independent annual validation (MAR30.8); active board and senior management involvement (MAR30.9); the same core design and risk factors in the capital and internal models (MAR30.10); prior approval of significant model changes (MAR30.14); an annual independent review of the whole system (MAR30.16).

> [!question]- frtb-deskapp-notional | What is a notional trading desk?
> A desk with no traders or trading accounts that holds banking book FX and commodity positions for market risk capital (MAR12.6); for the IMA it meets only the quantitative desk requirements (FAQ1 to MAR12.6).
> The GIRR IRT desk is treated similarly (FAQ1 to RBC25.25).

> [!question]- frtb-deskapp-us-desk | How does the US March 2026 proposal define a trading desk and handle PLA?
> A unit that buys or sells market risk covered positions, structured for a well-defined business strategy, with appropriate limit setting and review, coordinated trading, common risk metrics and limits, joint compliance reporting and trades booked together.
> Model-eligible desks need agency approval (section __.212(b)(2)), and a PLA add-on enters the models-based measure inside $\text{IMA}_{G,A}$ (section __.204(c)).

> [!question]- frtb-deskapp-exotics-case | A desk has 23 exceptions at 99% and 30 at 97.5% over 250 days. Does it pass?
> No: 23 is more than 12.
> The 97.5% count of 30 alone would pass, since the rule is more than 30 (MAR32.19).

## Further reading

- Basel Committee on Banking Supervision, *The Basel Framework*, MAR12, MAR30, MAR32, MAR33 and MAR99 (bis.org, read 4 December 2026).
- European Central Bank, *ECB guide to internal models*, June 2026, Market risk CRR3 chapter, section 2.
- Prudential Regulation Authority, *PRA Rulebook: Trading Book (CRR) Part*, Article 104b, in force from 1 January 2027.
- Federal Reserve, OCC and FDIC, proposed rule of 27 March 2026, definitions and sections __.204 and __.212.

## In this repo and The-Distinguished-Engineer

- [FRTB: Backtesting and PLA Testing](../17-Regulatory-Capital-Basel-and-FRTB/12-FRTB-Backtesting-and-PLA-Testing.md) and [Implementation Challenges and Desk Strategy](../17-Regulatory-Capital-Basel-and-FRTB/13-FRTB-Implementation-Challenges-and-Desk-Strategy.md) - the overview layer.
- [Scope, Boundary and Internal Risk Transfers](02-Scope-Boundary-and-Internal-Risk-Transfers.md) - notional and IRT desks.
- [Model Validation and Supervisory Review](27-Model-Validation-and-Supervisory-Review.md) - the validation side of approval.
- [code/frtb_03_desks_model_approval.py](code/frtb_03_desks_model_approval.py) - every number in this note.
- [code/frtb_engine/ima/capital.py](code/frtb_engine/ima/capital.py) and [code/frtb_engine/rules/desk_eligibility.py](code/frtb_engine/rules/desk_eligibility.py) - desk status, surcharge, aggregation and the quarterly state machine.
