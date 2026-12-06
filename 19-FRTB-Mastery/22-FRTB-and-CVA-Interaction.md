---
type: concept
track: [quant-risk, quant-dev]
tier: senior
status: solid
prereqs: [cva-capital-charge-sa-cva-and-ba-cva, frtb-sensitivities-based-method-delta, frtb-trading-and-banking-book-boundary, sensitivity-definitions-and-crif]
est_hours: 6
sources: [Basel Framework MAR50 Credit valuation adjustment framework (version effective 1 January 2023 and last updated 8 July 2020 with FAQs as read on bis.org on 4 December 2026), Basel Framework MAR21 and MAR22 (as read on bis.org on 4 December 2026), Basel Framework CRE53.20 effective maturity, Regulation (EU) No 575-2013 Articles 273a and 382 and 385 and 386 as consolidated on 1 January 2026, PRA PS17-23 chapter 4, US joint proposal 91 FR 14952 (27 March 2026)]
---

# FRTB and CVA Interaction

## TL;DR

- CVA risk capital (MAR50) is a separate requirement on the bank's CVA portfolio, but the standardised approach to it, SA-CVA, is an adaptation of the FRTB standardised approach: sensitivities, risk weights, buckets, $K_b$ and cross-bucket aggregation, with no curvature and no default charge (MAR50.27).
- SA-CVA nets each CVA sensitivity against the eligible hedges' sensitivity, $WS_k = RW_k(s_k^{CVA} - s_k^{Hdg})$, and adds a hedging disallowance $R \sum (RW_k s_k^{Hdg})^2$ with $R = 1\%$ inside each bucket (MAR50.52, MAR50.53).
- The boundary rule is MAR50.11: eligible external CVA hedges leave the market risk calculation and join the CVA portfolio; ineligible ones stay in the trading book under FRTB; an internal CVA hedge puts the CVA desk's leg in the CVA portfolio and the trading desk's leg in the trading book.
- BA-CVA is the default and SA-CVA needs supervisory approval (MAR50.7); a bank with at most EUR 100 billion of non-centrally cleared notional may instead set CVA capital to 100% of its CCR capital (MAR50.9).
- In this note's example, treating two CDS hedges as ineligible raises total capital from 3.15 million (SA-CVA with hedges) to 6.95 million (SA-CVA without them plus FRTB credit spread delta on the hedges).

## Learning objectives

- Map each SA-CVA component to its FRTB-SA counterpart and name every difference.
- Compute SA-CVA delta and vega for a small CVA portfolio with hedges, and BA-CVA reduced and full on the same portfolio.
- Apply MAR50.11 to external and internal CVA hedges and say where each is capitalised.
- State the eligibility criteria for CVA hedges under BA-CVA and SA-CVA.
- Explain the choice between BA-CVA, SA-CVA and the 100%-of-CCR alternative, and how the EU, UK and US texts differ.

## Core concepts

### What CVA risk is, and why it is next to FRTB

CVA is the adjustment to the default-free value of derivatives and SFTs for the counterparty's possible default (MAR50.2).
Regulatory CVA excludes the bank's own default and must be computed under constraints set out in MAR50.32 to MAR50.36 (MAR50.3).
CVA risk is the risk of losses from changes in CVA due to counterparty credit spreads and the market risk factors that drive the transactions' values (MAR50.4).

The CVA requirement applies to all covered transactions, in the banking book and the trading book: derivatives except those with a qualified CCP and specified client-cleared trades, and fair-valued SFTs whose CVA risk the supervisor considers material (MAR50.5).
It is computed on the CVA portfolio, which is the CVA of all covered transactions plus eligible CVA hedges, as a standalone requirement (MAR50.6).
So CVA risk is market risk on an accounting adjustment that the market risk framework itself excludes, which is why it has its own chapter but reuses the FRTB machinery.

### Three ways to compute it

| Approach | Who | Hedges recognised | Paragraphs |
| :--- | :--- | :--- | :--- |
| BA-CVA reduced | Default for all banks | None | MAR50.14 to MAR50.16 |
| BA-CVA full | Banks that hedge CVA | Single-name CDS, single-name contingent CDS, index CDS on counterparty spreads | MAR50.17 to MAR50.26 |
| SA-CVA | With supervisory approval | Counterparty spread and exposure hedges | MAR50.27 to MAR50.77 |
| 100% of CCR capital | Banks at or below EUR 100 billion non-centrally cleared notional | None | MAR50.9 |

- Banks must use BA-CVA unless approved for SA-CVA; footnote 1 to MAR50.7 contrasts this with market risk, where the standardised approach needs no approval.
- An SA-CVA bank may carve out netting sets to BA-CVA, and may split a legal netting set into two synthetic ones if that follows its accounting CVA treatment or the limits of its approval (MAR50.8).
- The 100% of CCR alternative applies to the whole portfolio, recognises no hedges and can be removed by the supervisor (MAR50.9).
- SA-CVA eligibility requires, at a minimum, the ability to model exposure and compute CVA and its sensitivities at least monthly, and a CVA desk or similar function (MAR50.30).

### SA-CVA as an FRTB-SA on regulatory CVA

MAR50.27 says it directly: SA-CVA is an adaptation of the market risk standardised approach of MAR20 to MAR23, with reduced granularity of risk factors and without default and curvature risk.

| Element | FRTB-SA (MAR21) | SA-CVA (MAR50) |
| :--- | :--- | :--- |
| Input | Sensitivities of instrument values | Sensitivities of aggregate regulatory CVA and of eligible hedges (MAR50.47) |
| Netting per risk factor | Net sensitivities across instruments | $s_k = s_k^{CVA} - s_k^{Hdg}$, CVA positive (MAR50.52) |
| Measures | Delta, vega, curvature | Delta and vega only (MAR50.42) |
| Risk classes | GIRR, CSR (three), equity, commodity, FX | IR, FX, counterparty credit spread, reference credit spread, equity, commodity (MAR50.43) |
| Default risk | DRC | None |
| Bucket formula | $K_b = \sqrt{\max(0, \sum \rho WS WS)}$ | Adds $R \sum_k (WS_k^{Hdg})^2$, $R = 1\%$ (MAR50.53(1)) |
| Correlation scenarios | Low, medium, high | None |
| Multiplier | None | $m_{CVA} = 1$, which a supervisor may raise (MAR50.41) |
| Vega | For options | Always computed, shifting both path-generation and option-pricing volatilities (MAR50.48) |
| Reporting frequency | Monthly | Monthly, and on supervisor request (MAR50.28) |

$$
K_b = \sqrt{\sum_k WS_k^2 + \sum_k \sum_{l \ne k} \rho_{kl} WS_k WS_l + R \sum_k \left(WS_k^{Hdg}\right)^2}, \qquad K = m_{CVA} \sqrt{\sum_b K_b^2 + \sum_b \sum_{c \ne b} \gamma_{bc} S_b S_c}
$$

MAR50.53(3) always clips the bucket sum to $S_b = \max(-K_b, \min(\sum_k WS_k, K_b))$.

Risk factors are coarser than in FRTB:

- IR: five tenors (1, 2, 5, 10, 30 years) plus inflation for the reporting currency and USD, EUR, GBP, AUD, CAD, SEK and JPY, with risk weights 1.11%, 0.93%, 0.74%, 0.74%, 0.74% and 1.11%; one parallel factor plus inflation at 1.58% elsewhere (MAR50.56, MAR50.57).
  The tenor shift applies to all curves of the currency at once.
- FX: one factor per currency against the reporting currency, 11% (MAR50.61).
- Counterparty credit spread: tenors 0.5, 1, 3, 5 and 10 years per entity, sector buckets with IG and HY or NR weights, an optional bucket 8 for qualified indices, and $\rho = \rho_{tenor} \rho_{name} \rho_{quality}$ (MAR50.63 to MAR50.65).
- Reference credit spread, equity and commodity: one factor per bucket, a simultaneous shift of everything in it (MAR50.66 to MAR50.77).
- Vega risk weights are 100%, except 78% for large-cap equity buckets (MAR50.73).

### The boundary: where CVA hedges are capitalised (MAR50.10, MAR50.11)

- All external CVA hedges that are covered transactions, eligible or not, are included in the CVA calculation of the counterparty providing the hedge.
- Eligible external CVA hedges are excluded from the market risk capital calculation of MAR10 to MAR40.
- Ineligible external CVA hedges are trading book instruments capitalised under MAR10 to MAR40.
- An internal CVA hedge is two offsetting positions, the CVA desk's and the trading desk's:
  - if ineligible, both legs sit in the trading book and cancel, with no effect on the CVA portfolio;
  - if eligible, the CVA desk's leg joins the CVA portfolio and the trading desk's leg stays in the trading book under FRTB;
  - an internal hedge involving an instrument subject to curvature, DRC or the RRAO is eligible only if the trading desk exactly offsets it with an external counterparty.

The last rule prevents a bank from moving options or credit default exposure from the trading book into the CVA portfolio, where curvature and default are not charged, through an internal trade.

### Eligible hedges

- BA-CVA: only transactions used and managed to mitigate counterparty credit spread risk (MAR50.17), and only single-name CDS, single-name contingent CDS and index CDS (MAR50.18).
  A single-name instrument must reference the counterparty, a legally related entity (parent and subsidiary or two subsidiaries of a common parent), or an entity in the same sector and region (MAR50.19), with correlations of 100%, 80% and 50% (MAR50.26).
- SA-CVA: only whole transactions used and managed to mitigate CVA risk, never split (MAR50.37), hedging either the counterparty spread or the exposure component (MAR50.38); instruments not eligible for the IMA, such as tranched credit derivatives, cannot be CVA hedges (MAR50.39).
- In SA-CVA an instrument that hedges credit spread delta goes wholly to counterparty credit spread or wholly to reference credit spread, never split (MAR50.44).

### BA-CVA in one paragraph

$SCVA_c = \frac{RW_c}{\alpha} \sum_{NS} M_{NS}\, EAD_{NS}\, DF_{NS}$ with $\alpha = 1.4$ and $DF = (1 - e^{-0.05M})/(0.05M)$ for non-IMM banks or 1 for IMM banks (MAR50.15).
$K_{reduced} = \sqrt{(\rho \sum_c SCVA_c)^2 + (1 - \rho^2)\sum_c SCVA_c^2}$ with $\rho = 50\%$ and capital $0.65\,K_{reduced}$ (MAR50.14).
The full version is $0.65(\beta K_{reduced} + (1 - \beta) K_{hedged})$ with $\beta = 0.25$, where $K_{hedged}$ subtracts single-name hedges per counterparty ($SNH_c$), index hedges systematically ($IH$), and adds back a misalignment term $HMA_c$ for indirect hedges (MAR50.20 to MAR50.25).
The product $EAD \times M$ is a proxy for the area under the discounted expected exposure profile (footnote 3 to MAR50.15); the script derives both from the same profile used for SA-CVA.

### Choosing BA-CVA or SA-CVA

- SA-CVA rewards hedging of exposure risk (rates, FX) and recognises tenor and name structure; BA-CVA recognises only credit hedges and has a 25% floor through $\beta$.
- SA-CVA charges vega on every counterparty, options or not (MAR50.48), and in a model where exposure scales with volatility that vega equals the CVA itself.
- SA-CVA needs an exposure engine that produces regulatory CVA sensitivities monthly under MAR50.32 to MAR50.36, which is a large model and validation investment.
- A bank can mix: SA-CVA for hedged, liquid counterparties and BA-CVA for carved-out netting sets (MAR50.8).

The example below has SA-CVA above full BA-CVA, because the vega terms are large; a hedged rates book with exposure hedges can come out the other way.

### Jurisdictional differences

- EU: CRR Article 382(4) keeps exemptions Basel does not have, including transactions with non-financial counterparties below the EMIR clearing threshold, certain intragroup transactions and transactions with counterparties given a 0% risk weight, with the CVA charge for them still reported.
  The simplified approach of Article 385 sets CVA capital equal to CCR risk-weighted exposure amounts divided by 12.5, but only for banks within Article 273a(2): derivative business of at most 5% of total assets and EUR 100 million, far below Basel's EUR 100 billion of notional.
- UK: PS17/23 removes exemptions for sovereigns, non-financial counterparties and pension funds, introduces a lower risk weight for pension funds and retains exemptions for client clearing and intragroup trades.
  The alternative approach is available at or below GBP 88 billion of non-centrally cleared derivatives notional, subject to prior notification to the PRA. [PS17/23, paragraphs 4.27 to 4.29](https://www.bankofengland.co.uk/prudential-regulation/publication/2023/december/implementation-of-the-basel-3-1-standards-near-final-policy-statement-part-1)
- US: the March 2026 proposal provides a basic measure using BA-CVA and a standardised measure that includes SA-CVA and BA-CVA.
  It covers Category I and II depository institution holding companies and their depository institution subsidiaries subject to the proposed market risk framework.
  It also covers other banks subject to that framework whose four-quarter average aggregate OTC derivatives gross notional reaches the USD 1 trillion threshold, adjusted for CPI-W.
  Supervisors may make case-by-case scope determinations. [91 FR 14952, section V.B.2](https://public-inspection.federalregister.gov/2026-05959.pdf#page=390)

### How banks organise it

- A CVA desk owns the CVA portfolio and its hedges; it buys single-name and index CDS for spread risk and trades rates and FX hedges for exposure risk, internally or externally.
- The capital engine needs two feeds that are usually in different systems: CVA sensitivities from the exposure simulation (the same model as accounting CVA, MAR50.33) and hedge sensitivities from the trading book's pricing library.
- Each hedge needs an eligibility flag and, for internal hedges, a link to the trading desk's offsetting leg and, where required, to the external back-to-back trade, so that the trading book and CVA engines do not double count or drop it.

## Worked examples

All numbers are printed and asserted by [code/frtb_22_cva.py](code/frtb_22_cva.py).
The trades, curves, volatilities and index composition are hypothetical; the reporting currency is USD and the bank is treated as an IMM bank for BA-CVA (so $DF = 1$).

### The CVA portfolio

| Item | Detail |
| :--- | :--- |
| BANKCO (financial, IG, bucket 2) | 5-year at-the-money USD swap, notional 1 billion, normal rate volatility 100 bp |
| INDCO (industrial, IG, bucket 3) | 3-year at-the-money EUR forward, EUR 500 million, EURUSD 1.10, volatility 10% |
| Hedge 1 | Bought 5-year CDS protection on BANKCO, notional 10 million, coupon 100 bp |
| Hedge 2 | Bought 5-year index CDS on a 125-name IG index (bucket 8, qualified index), notional 10 million, coupon 60 bp |

The example approximates regulatory CVA as $LGD \sum_i DF(t_i)\,EE(t_i)\,(Q(t_{i-1}) - Q(t_i))$ on a quarterly grid with $LGD = 60\%$ and survival from the credit triangle, $Q(t) = e^{-s(t)t/LGD}$.
CVA is 470,749 for BANKCO and 546,761 for INDCO.
The model's exposures are linear in FX spot and in volatility, so the FX delta and both vegas equal the CVA itself, which the script checks.

Counterparty credit spread sensitivities, per unit of spread:

| Name | 3y CVA | 5y CVA | 5y hedge |
| :--- | ---: | ---: | ---: |
| BANKCO | 26,222,385 | 22,545,889 | 39,454,981 |

The CDS hedges the 5-year point while the CVA sits across the 3-year and 5-year points, so the tenor mismatch is only partly recognised through $\rho_{tenor} = 90\%$.

### Example 1: SA-CVA

| Component | Capital |
| :--- | ---: |
| IR delta | 22,719 |
| IR vega | 470,749 |
| FX delta | 60,144 |
| FX vega | 546,761 |
| Counterparty credit spread delta | 2,050,942 |
| SA-CVA | 3,151,315 |

Without the two hedges, counterparty credit spread delta is 3,279,051 and SA-CVA 4,380,137.
FX delta is $11\% \times 546{,}761$, and each vega is $100\% \times$ CVA.

### Example 2: BA-CVA on the same portfolio

EAD and effective maturity come IMM-style from the same exposure profiles: EAD is 1.4 times effective EPE over the first year, and $M$ is the CRE53.20 ratio without the five-year cap.

| Counterparty | EAD | M | $SCVA_c$ |
| :--- | ---: | ---: | ---: |
| BANKCO ($RW = 5\%$) | 16,888,966 | 4.3299 | 2,611,718 |
| INDCO ($RW = 3\%$) | 23,600,545 | 4.5390 | 2,295,470 |

The index weight is 0.7 times the name-weighted average Table 1 weight of a hypothetical composition (25 financials, 30 consumer, 20 technology, 25 basic materials, 25 health care, all IG): 0.02058.
Reduced BA-CVA is 2,524,797; full BA-CVA, with $K_{hedged} = 2{,}064{,}658$, is 1,637,720.
Here SA-CVA (3,151,315) is above both, because its vega terms add 1,017,509 that BA-CVA does not see.

### Example 3: eligible versus ineligible hedges

If the two CDS were ineligible, for example because the bank cannot show they are managed as CVA hedges (MAR50.37), MAR50.11 sends them to the trading book.
SA-CVA then rises to 4,380,137, and the hedges attract FRTB-SA credit spread delta of 2,569,266 (BANKCO CDS in bucket 3 at 5%, the index CDS in bucket 17 at 1.5%, correlated at 45%).
Their DRC is zero on their own because bought protection is a short JTD and a bucket with no long has no charge (MAR22.25).
Summing the unrounded components gives 6,949,402 to the nearest unit, against 3,151,315 when the hedges are eligible.
In this example, losing hedge recognition more than doubles the combined capital for the CVA portfolio and the two CDS.

## Pitfalls

- Capitalising an eligible external CVA hedge twice, in SA-CVA and in FRTB-SA (MAR50.11 excludes it from market risk).
- Signing the hedge sensitivity like the CVA's: with CVA positive, bought protection has a positive spread sensitivity and offsets through the minus sign of MAR50.52 (footnote 5).
- Splitting one hedge between counterparty and reference credit spread (MAR50.44) or across eligible and ineligible parts (MAR50.37).
- Treating an internal CVA hedge that attracts curvature, DRC or RRAO as eligible without the external back-to-back (MAR50.11).
- Using tranched credit derivatives as SA-CVA hedges (MAR50.39).
- Forgetting vega when the portfolio has no options: MAR50.48 makes it always material.
- Applying the market risk low and high correlation scenarios to SA-CVA, or omitting $R$ and $m_{CVA}$.
- Assuming the EU and UK exemption sets match: the EU keeps NFC and sovereign exemptions, the UK removed them.

## Interview questions

> [!question]- frtb-cva-sa-cva-vs-sbm | How does SA-CVA differ from the FRTB sensitivities-based method?
> It is applied to sensitivities of regulatory CVA and of eligible hedges, netted as $s^{CVA} - s^{Hdg}$; it has delta and vega but no curvature and no default charge; risk factors are coarser; each bucket adds a hedging disallowance $R \sum (WS^{Hdg})^2$ with $R = 1\%$; there are no correlation scenarios; and the result is multiplied by $m_{CVA} = 1$ (MAR50.27, MAR50.42 to MAR50.53).

> [!question]- frtb-cva-hedging-disallowance | What does the R term in the SA-CVA bucket formula do?
> It adds $1\%$ of the sum of squared weighted hedge sensitivities inside the square root (MAR50.53), so a hedge that exactly matches the CVA sensitivity still leaves $K_b = \sqrt{R}\,|WS^{Hdg}| = 10\%$ of the hedge's weighted sensitivity.
> It stops perfect hedging from removing all capital.

> [!question]- frtb-cva-boundary-external | Where is an eligible external CVA hedge capitalised, and where is an ineligible one?
> Eligible: in the CVA portfolio under BA-CVA or SA-CVA, and excluded from market risk (MAR50.11).
> Ineligible: in the trading book under MAR10 to MAR40.
> Either way, if it is a covered transaction, it also enters the CVA calculation for the hedge counterparty.

> [!question]- frtb-cva-boundary-internal | How is an eligible internal CVA hedge treated?
> The CVA desk's leg joins the CVA portfolio and the trading desk's opposite leg stays in the trading book under FRTB (MAR50.11).
> If the instrument carries curvature, DRC or RRAO, it is eligible only if the trading desk exactly offsets it with an external counterparty.
> An ineligible internal hedge cancels inside the trading book.

> [!question]- frtb-cva-ba-eligible | Which instruments are eligible hedges under BA-CVA?
> Single-name CDS, single-name contingent CDS and index CDS, used and managed to mitigate counterparty credit spread risk (MAR50.17, MAR50.18).
> A single-name hedge must reference the counterparty, a legally related entity or an entity in the same sector and region, with $r_{hc}$ of 100%, 80% or 50% (MAR50.19, MAR50.26).

> [!question]- frtb-cva-sa-eligible | Which hedges are eligible under SA-CVA?
> Whole transactions used and managed to mitigate CVA risk, hedging either counterparty spread or exposure risk (MAR50.37, MAR50.38).
> Instruments not eligible for the IMA, such as tranched credit derivatives, are excluded (MAR50.39).

> [!question]- frtb-cva-approach-choice | Which CVA approach does a bank use by default, and what alternatives exist?
> BA-CVA by default; SA-CVA needs supervisory approval (MAR50.7), with netting sets carved out to BA-CVA allowed (MAR50.8).
> A bank with at most EUR 100 billion of non-centrally cleared derivative notional may set CVA capital to 100% of CCR capital for the whole portfolio, with no hedge recognition (MAR50.9).

> [!question]- frtb-cva-sa-eligibility-criteria | What must a bank have to be approved for SA-CVA?
> At least the ability to model exposure and compute CVA and CVA sensitivities to the MAR50 risk factors monthly, and a CVA desk or similar function for CVA risk management and hedging (MAR50.30).
> Its regulatory CVA must meet MAR50.32 to MAR50.36, including using the accounting CVA exposure models and data (MAR50.33).

> [!question]- frtb-cva-ir-factors | What are the SA-CVA interest rate delta risk factors for USD?
> Five tenors, 1, 2, 5, 10 and 30 years, plus inflation, each a 1 bp shift applied to all USD curves at that tenor (MAR50.56).
> Risk weights 1.11%, 0.93%, 0.74%, 0.74%, 0.74% and 1.11%; other currencies have one parallel factor and inflation at 1.58% (MAR50.57).

> [!question]- frtb-cva-ccs-rho | How is the correlation between two counterparty credit spread sensitivities built?
> $\rho = \rho_{tenor}\rho_{name}\rho_{quality}$: tenor 100% or 90%, name 100%, 90% if legally related or 50% otherwise, quality 100% or 80% (MAR50.65).
> Bucket 8 indices use 100%, 90% for the same index with different series, 80% otherwise.

> [!question]- frtb-cva-vega-always | Why can SA-CVA vega be large for a portfolio with no options?
> CVA is itself an option on exposure, and MAR50.48 makes vega always material, shifting both the volatilities used to generate exposure paths and those used to price options.
> When exposure scales with volatility, the vega sensitivity equals CVA, so with a 100% risk weight the vega charge is of the order of CVA itself: 470,749 and 546,761 in the example.

> [!question]- frtb-cva-ba-ead-m | What does $EAD \times M$ stand for in BA-CVA?
> A proxy for the area under the discounted expected exposure profile of the netting set (footnote 3 to MAR50.15).
> $\alpha = 1.4$ converts EAD back to EEPE, and DF adds discounting for non-IMM banks, whose effective maturity is undiscounted.

> [!question]- frtb-cva-ineligible-cost | In the example, what happens to capital if the two CDS hedges are ineligible?
> It rises from 3,151,315 to 6,949,402.
> SA-CVA without the hedges is 4,380,137, and the hedges add FRTB-SA credit spread delta of 2,569,266 in the trading book; their DRC alone is zero because they are short JTD with no long.

> [!question]- frtb-cva-sa-vs-ba-example | Why is SA-CVA above full BA-CVA in the example?
> SA-CVA is 3,151,315 and full BA-CVA 1,637,720.
> SA-CVA charges IR and FX vega of 1,017,509 together, and BA-CVA has no exposure-risk component at all; the credit spread parts are of similar size.

> [!question]- frtb-cva-eu-uk-exemptions | How do the EU and UK differ on CVA exemptions?
> The EU keeps CRR Article 382(4) exemptions, such as non-financial counterparties below the EMIR clearing threshold, certain intragroup trades and counterparties with a 0% risk weight.
> The UK removed the sovereign, non-financial counterparty and pension fund exemptions in PS17/23, kept client clearing and intragroup ones, and allows 100% of CCR capital at or below GBP 88 billion of non-cleared notional with prior PRA notification (PS17/23, paragraph 4.27).

> [!question]- frtb-cva-split-hedge | Can one CDS be split between the counterparty and reference credit spread risk classes?
> No.
> A credit spread hedge is assigned in its entirety to one class (MAR50.44), consistent with MAR50.37's rule that only whole transactions can be eligible hedges.

## Further reading

- Basel Committee on Banking Supervision, Basel Framework, MAR50 (version last updated 8 July 2020), bis.org.
- Basel Committee on Banking Supervision, *Targeted revisions to the credit valuation adjustment risk framework*, July 2020.
- Regulation (EU) No 575/2013, Articles 273a, 382, 385 and 386, consolidated text.
- Prudential Regulation Authority, PS17/23, chapter 4.
- Federal Register, Volume 91, pages 14952 to 15329, 27 March 2026.
- Jon Gregory, *The xVA Challenge*, 4th edition, Wiley, 2020.

## In this repo and The-Distinguished-Engineer

- [CVA Capital Charge: SA-CVA and BA-CVA](../17-Regulatory-Capital-Basel-and-FRTB/05-CVA-Capital-Charge-SA-CVA-and-BA-CVA.md) - the overview layer.
- [FRTB: Trading and Banking Book Boundary](../17-Regulatory-Capital-Basel-and-FRTB/06-FRTB-Trading-and-Banking-Book-Boundary.md) - the boundary rules MAR50.11 builds on.
- [code/frtb_22_cva.py](code/frtb_22_cva.py) - every number in this note.
- [code/frtb_engine/cva/sa_cva.py](code/frtb_engine/cva/sa_cva.py) and [code/frtb_engine/cva/ba_cva.py](code/frtb_engine/cva/ba_cva.py) - the SA-CVA and BA-CVA engine.
