---
type: concept
track: [quant-risk]
tier: advanced
status: solid
prereqs: [frtb-sensitivities-based-method-delta, frtb-default-risk-charge-and-residual-risk-add-on, basel-i-ii-2.5-iii-iv-evolution]
est_hours: 5
sources: [Basel Framework MAR40 Simplified standardised approach (version last updated 5 July 2024 with FAQs as read on bis.org on 4 December 2026), Basel Framework MAR11.7 and MAR11.8 (as read on bis.org on 4 December 2026), BCBS (2019) Minimum capital requirements for market risk (d457), Regulation (EU) No 575-2013 Articles 94 and 325 and 325a and 339 as consolidated on 1 January 2026, Commission Delegated Regulation (EU) 2026-1221 Articles 495s and 495u, PRA PS1-26 and its rule instrument, US joint proposal 91 FR 14952 (27 March 2026)]
---

# Simplified Standardised Approach

## TL;DR

- The simplified standardised approach (SSA) is the Basel 2.5 standardised method for market risk, kept for banks with small or simple trading books and recalibrated with four scaling factors: $1.30$ for interest rate, $3.50$ for equity, $1.90$ for commodity and $1.20$ for FX (MAR40.2).
- Its building blocks are position-based: specific risk by issuer and general market risk by maturity ladder for rates, 8% plus 8% for equities, 8% of the net open position for FX and gold, 15% plus 3% for commodities, and simple, delta-plus or scenario methods for options (MAR40.3 to MAR40.86).
- Use needs supervisory approval; MAR11.7 suggests the bank is not a G-SIB, uses the IMA for no desk and holds no correlation trading positions, and supervisors can still require the full SA.
- On this note's hypothetical book, SSA capital is 21.01 million against 18.99 million under the full SA: the 3.5 equity scalar more than offsets the SSA's lower rates charge and missing default charge.
- The EU (10% of assets and EUR 500 million) and the UK (10% and GBP 440 million) set hard thresholds; the US proposal has no SSA.

## Learning objectives

- State who may use the SSA and how the EU and UK thresholds work.
- Compute interest rate specific risk, the maturity-method general market risk, and the equity, FX and commodity charges.
- Apply the option methods: simplified, delta-plus and scenario.
- Apply the scaling factors and compare SSA with the full SA on the same book, explaining each difference.
- Explain why the scaling factors exist and why the comparison can go either way.

## Core concepts

### Who may use it

MAR11.7 lets supervisors allow banks that maintain smaller or simpler trading books to use the simplified alternative.
It lists indicative criteria a supervisor may consider:

- the bank is not a global systemically important bank;
- it uses the IMA for none of its trading desks;
- it holds no correlation trading positions.

Use needs supervisory approval and oversight, and a supervisor can require the full standardised approach for a bank with complex or sizeable risks in particular risk classes even if the criteria are met (MAR11.7(2)).
Every other bank computes the full standardised approach (MAR11.8).
The SSA's risk-weighted assets are 12.5 times its capital (MAR40.1).

### Why scaling factors

The SSA keeps the building blocks of the 1996 market risk amendment's standardised method.
Rather than redesign them, the 2019 standard recalibrates the result by multiplying each risk class (MAR40.2):

$$
K_{SSA} = 1.30\,K_{IR} + 3.50\,K_{EQ} + 1.90\,K_{CTY} + 1.20\,K_{FX}
$$

Each $K$ includes the option add-ons for that class.
FAQ1 to MAR40.2 applies the interest rate factor to everything in MAR40.3 to MAR40.40, securitisation positions included.

### Interest rate risk (MAR40.3 to MAR40.40)

Two separately computed charges (MAR40.4):

- specific risk: issuer risk, per security, long or short, with offsetting only within the identical issue (MAR40.5);
- general market risk: rate risk, with offsetting across securities through a maturity ladder (MAR40.23).

Specific risk weights (MAR40.6 Table 1):

| Category | Rating | Charge |
| :--- | :--- | :--- |
| Government | AAA to AA- | 0% |
| Government | A+ to BBB- | 0.25% (6 months or less), 1.00% (6 to 24 months), 1.60% (over 24 months) |
| Government | BB+ to B-, unrated | 8% |
| Government | below B- | 12% |
| Qualifying (PSEs, MDBs, investment grade by two agencies, and similar) | | 0.25%, 1.00%, 1.60% by residual maturity as above |
| Other | BB+ to BB-, unrated | 8% |
| Other | below BB- | 12% |

Securitisations take the banking-book risk weight divided by 12.5 (MAR40.14), and a credit derivative or securitisation charge may be capped at the maximum possible loss per position (MAR40.15).

The maturity method for general market risk (MAR40.25 to MAR40.28):

1. Slot each position by residual maturity (fixed rate) or next reset (floating) into 13 bands, or 15 for coupons under 3%, and multiply by the band weight, from 0% for one month or less to 6.00% over 20 years (Table 4).
2. In each band, a vertical disallowance of 10% applies to the smaller of the matched weighted long and short (MAR40.27).
3. Within each zone (0 to 1 year, 1 to 4 years, over 4 years) the matched band residuals take a horizontal disallowance of 40%, 30% and 30% (Table 5).
4. Between zones, matched residuals take 40% for adjacent zones and 100% between zones 1 and 3.
5. Add the absolute net position that remains.

MAR40.28 does not say in which order the zones are matched; EU CRR Article 339(5) to (7) does: zones 1 and 2, then 2 and 3 (or the reverse), then 1 and 3.
The engine follows the EU order.
A duration method with a 5% vertical disallowance is available with supervisory consent (MAR40.29).

### Equity, FX and commodities

- Equity (MAR40.41 to MAR40.52): per national market, 8% of the gross position (specific) plus 8% of the net position (general); 2% on the net position in a diversified index contract (MAR40.47); 4% on index arbitrage carved out under MAR40.49 and MAR40.50.
- FX (MAR40.53 to MAR40.62): the shorthand method takes 8% of the sum of two amounts: the larger of the summed net longs and summed net shorts, and the absolute net gold position; the MAR40.61 Table 9 example is $8\% \times (300 + 35) = 26.8$.
  Gold is FX, not commodity (MAR40.53 footnote 19).
  A national authority may exempt a bank with insignificant FX business that takes no FX positions for its own account, provided gross FX business is at most 100% and the net open position is at most 2% of eligible capital (MAR40.62).
- Commodities (MAR40.63 to MAR40.73): the simplified approach charges 15% of the net and 3% of the gross position per commodity; the maturity ladder charges 1.5% on matched positions per band, 0.6% per band a net position is carried forward and 15% on the residual.

### Options (MAR40.74 to MAR40.86)

- Banks that only buy options may use the simplified approach (MAR40.76 Table 11): for a hedged position, the underlying's value times its specific plus general charge, minus the in-the-money amount, floored at zero; for a naked long option, the lesser of that charge and the option's value.
  MAR40.76's example: 100 shares at USD 10 with a put struck at USD 11 cost $1{,}000 \times 16\% - 100 = 60$.
- Banks that write options use the delta-plus method or the scenario approach (MAR40.74).
  Delta-plus puts delta-equivalent positions into the ladders, then adds a gamma charge, the sum of the negative net gamma impacts $\frac12 \Gamma\,VU^2$ per underlying with $VU$ at 8% for equity and FX and 15% for commodities, and a vega charge on a 25% proportional volatility shift (MAR40.80).
- The scenario approach revalues the options on a grid of underlying moves (8% equity and FX, 15% commodities, the yield changes of Table 4 for rates) and volatility shifts, and charges the worst loss (MAR40.81 to MAR40.86).

### What the SSA does not have

- No default risk charge: issuer default is inside the specific risk charge.
- No residual risk add-on: exotic risk shows up only through the option methods.
- No correlation scenarios, no curvature defined as a stress revaluation, no vega risk weights by liquidity horizon.
- No credit spread risk for sovereigns rated AA- or better: their specific risk weight is zero, while the full SA charges sovereign credit spread delta at 0.5% (bucket 1) and default at 2% for AA.

### How banks use it

- MAR11.7 makes the SSA an alternative for the bank's market risk requirement as a whole, not a desk-level option alongside the IMA.
- The SSA's inputs are positions and market values, so it runs from the general ledger and position systems rather than a pricing-library sensitivity engine.
- An SSA bank near the EU or UK threshold must monitor its market risk business monthly and run the full SA once it breaches.

### Jurisdictional differences

- EU: Article 325a(1) of the CRR permits the SSA where on- and off-balance-sheet business subject to market risk is at most 10% of total assets and at most EUR 500 million, assessed monthly; Article 325(2) applies the same four factors but leaves securitisation instruments unscaled, unlike FAQ1 to MAR40.2.
  Below the Article 94 small trading book thresholds, 5% of total assets and EUR 50 million, trading book positions may be treated under the credit risk framework instead.
  Until 31 December 2029, Delegated Regulation (EU) 2026/1221 applies a 0.9 multiplier to the SSA (Article 495s) and lets Article 94 firms use the SSA for non-trading book FX and commodity positions (Article 495u).
- UK: the PRA's Article 325a(1) thresholds are 10% of total assets and GBP 440 million, with the same factors, under rules effective 1 January 2027 (PS1/26).
- US: the March 2026 proposal (91 FR 14952) has a standardised and a models-based measure but no simplified standardised approach; it would apply the market risk framework to Category I and II holding companies and to banking organisations with more than USD 5 billion of trading activity or trading activity of at least 10% of total assets.
- Others: India's final directions of 21 September 2026 bring in the SSA from 1 April 2027, and Switzerland's SSA adapts its former domestic standardised approach (see [Global Implementation Status 2026](23-Global-Implementation-Status-2026.md)).

## Worked examples

All numbers are printed and asserted by [code/frtb_13_ssa.py](code/frtb_13_ssa.py).
The book, the flat 4% USD zero curve and the spreads are hypothetical; the reporting currency is USD and amounts are USD millions.

### The book

| Position | Detail | Market value |
| :--- | :--- | ---: |
| B1 | US Treasury, 4% annual coupon, 4.5 years, face 100, long | 101.652737 |
| B2 | US Treasury, 4%, 1.5 years, face 60, short | -61.118584 |
| B3 | BBB corporate CORPB (consumer goods), 4%, 3.5 years, spread 120 bp | 19.560824 |
| B4 | BB corporate HYCO (consumer goods), 6%, 2.5 years, spread 350 bp | 4.950892 |
| Stocks | US: A +10 (financials), B +6 (consumer), C -4 (financials); Japan: JP +3 (materials) | |
| FX | EUR +30, JPY -12 (the Japanese stock included), GBP +5 | |
| Gold | +4 | |
| WTI | 6-month forward +10, 1-year forward -6 | |

### Example 1: SSA

Specific risk: the Treasuries are AA so 0%; B3 is qualifying over 24 months, $1.6\% \times 19.560824$; B4 is other BB, $8\% \times 4.950892$; total 0.709045.

General market risk by the maturity method: B1 sits in the 4 to 5 year band (2.75%, zone 3), B2 in 1 to 2 years (1.25%, zone 2), B3 in 3 to 4 years (2.25%, zone 2), B4 in 2 to 3 years (1.75%, zone 2).
There is one position per band, so no vertical disallowance.
Zone 2 has weighted longs 0.526759 against a weighted short 0.763982: 30% of the matched 0.526759 is 0.158028.
Zone 2's residual short 0.237223 offsets zone 3's long at 40%: 0.094889.
The net position left is 2.558227, so interest rate capital is $0.709045 + 2.558227 + 0.158028 + 0.094889 = 3.520189$.

Equity: US gross 20 and net 12, Japan 3 and 3: $8\% \times 23 + 8\% \times 15 = 3.04$.
FX: longs 35 against shorts 12, plus gold 4: $8\% \times 39 = 3.12$.
Commodity: WTI net 4 and gross 16: $15\% \times 4 + 3\% \times 16 = 1.08$.

| Class | Unscaled | Factor | Scaled |
| :--- | ---: | ---: | ---: |
| Interest rate | 3.520189 | 1.30 | 4.576245 |
| Equity | 3.040000 | 3.50 | 10.640000 |
| FX | 3.120000 | 1.20 | 3.744000 |
| Commodity | 1.080000 | 1.90 | 2.052000 |
| Total | 10.760189 | | 21.012245 |

### Example 2: the full SA on the same book

Sensitivities come from bump-and-revalue on the same bonds (MAR21.19 and MAR21.20), each checked against a closed form; the stock, FX and commodity deltas equal the positions because they are linear (MAR21.21, MAR21.23, MAR21.24).
The bank elects the $\sqrt 2$ reductions for GIRR in USD and for the specified FX pairs (MAR21.44, MAR21.88).

| Scenario | GIRR | CSR | Equity | FX | Commodity | SbM |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| Medium | 3.129653 | 3.240904 | 5.659329 | 2.895039 | 1.787456 | 16.712381 |
| High | 3.092009 | 3.436716 | 5.622722 | 2.733130 | 1.777639 | 16.662216 |
| Low | 3.166850 | 3.032474 | 5.695700 | 3.048360 | 1.797220 | 16.740605 |

The low correlation scenario binds, so SbM is 16.740605.
DRC: the two Treasuries are both longer than one year and of the same seniority, so they offset fully to a net JTD of 30.534154, charged 2% as AA: 0.610683.
The corporate bucket holds the two bonds and four stocks with an HBR of 0.903058 and a charge of 1.636949.
Full SA capital is $16.740605 + 0.610683 + 1.636949 = 18.988236$.
If the jurisdiction applies the MAR22.7 zero weight to the US sovereign, it falls to 18.377553.

### Example 3: the comparison

| Class | SSA (scaled) | Full SA |
| :--- | ---: | ---: |
| Rates and credit spread | 4.576245 | 6.199324 (GIRR + CSR) |
| Equity | 10.640000 | 5.695700 |
| FX | 3.744000 (gold included) | 3.048360 |
| Commodity | 2.052000 | 1.797220 (gold included) |
| Default risk | inside specific risk | 2.247632 |
| Total | 21.012245 | 18.988236 |

The SSA is 1.1066 times the full SA here, and the reasons are visible class by class:

- rates and credit are cheaper under the SSA, because AA government bonds carry no specific risk while the full SA charges their credit spread and default;
- equity is almost twice as expensive under the SSA, because 16% of a stock's value times 3.5 is far more than a 30% to 50% risk weight diversified at 25% within a bucket;
- FX and commodity are close, with gold moving from one class to the other.

With the EU's 0.9 multiplier until 2029 the two become 18.911021 (SSA) and 17.314176 (full SA, where it applies to SbM only).
A rates-heavy book would come out the other way, so neither approach is uniformly cheaper.

## Pitfalls

- Treating the SSA as a desk-level fallback for an IMA bank: MAR11.7's indicative criteria exclude any bank with an IMA desk.
- Forgetting the scaling factors, or applying them before the option add-ons instead of to each class total including them.
- Putting gold in commodities under the SSA or in FX under the full SA.
- Netting equities across national markets in general market risk.
- Netting different issues of the same issuer in specific risk (MAR40.5).
- Using the coupon-3%-or-more ladder for zero-coupon bonds, which belong in the low-coupon column.
- Assuming SSA is always cheaper: equity-heavy books pay more.
- Applying Basel's scaling to EU securitisation positions, or the EU's unscaled treatment elsewhere.

## Interview questions

> [!question]- frtb-ssa-what | What is the simplified standardised approach?
> The 1996 standardised market risk method (specific and general risk by position, maturity ladders, simple FX and commodity charges, option methods), kept for banks with small or simple trading books.
> The 2019 standard multiplies its risk-class charges by 1.30 (interest rate), 3.50 (equity), 1.90 (commodity) and 1.20 (FX) (MAR40.2).

> [!question]- frtb-ssa-eligibility | Which banks may use the SSA under Basel?
> Those whose supervisor allows it for smaller or simpler trading books (MAR11.7).
> The indicative criteria: not a G-SIB, no IMA desk and no correlation trading positions; supervisors can still require the full SA for complex or sizeable risks.

> [!question]- frtb-ssa-eu-uk-thresholds | What are the EU and UK thresholds for the SSA?
> EU: market risk business of at most 10% of total assets and at most EUR 500 million, assessed monthly (CRR Article 325a(1)).
> UK: 10% of total assets and GBP 440 million (PRA rules effective 1 January 2027).

> [!question]- frtb-ssa-scaling-formula | Write the SSA capital formula.
> $K = 1.30\,K_{IR} + 3.50\,K_{EQ} + 1.90\,K_{CTY} + 1.20\,K_{FX}$, each $K$ including its option charges (MAR40.2); RWA is 12.5 times $K$ (MAR40.1).

> [!question]- frtb-ssa-specific-risk | What is the specific risk charge on a BBB corporate bond with 3.5 years to maturity, and on an AA government bond?
> $1.60\%$ for the BBB bond: it is qualifying (investment grade) with more than 24 months left.
> $0\%$ for the AA government bond (MAR40.6 Table 1).

> [!question]- frtb-ssa-vertical-disallowance | Explain the vertical disallowance with the MAR40.27 example.
> In each time band, 10% of the smaller of the matched weighted longs and shorts is charged for basis and gap risk.
> With weighted longs of 100 and shorts of 90 the disallowance is 9 and the band's net position is 10 long.

> [!question]- frtb-ssa-horizontal | What are the horizontal disallowances of the maturity method?
> Within zones: 40% in zone 1 (up to one year), 30% in zones 2 (one to four years) and 3 (over four years).
> Between adjacent zones 40%, between zones 1 and 3 100% (MAR40.28 Table 5).
> The EU fixes the matching order: zones 1 and 2, then 2 and 3 (or reversed), then 1 and 3 (CRR Article 339).

> [!question]- frtb-ssa-equity | A bank is long 10 and 6 and short 4 in US stocks and long 3 in a Japanese stock. What is the unscaled SSA equity charge?
> $3.04$.
> Per market: US $8\% \times 20 + 8\% \times 12 = 2.56$; Japan $8\% \times 3 + 8\% \times 3 = 0.48$ (MAR40.42, MAR40.43); markets do not net.

> [!question]- frtb-ssa-fx-shorthand | Compute the MAR40.61 Table 9 example FX charge.
> $26.8$.
> Net longs JPY 50, EUR 100, GBP 150 sum to 300; net shorts CAD 20 and USD 180 sum to 200; gold is 35 short.
> $8\% \times (\max(300, 200) + 35) = 8\% \times 335 = 26.8$.

> [!question]- frtb-ssa-commodity | What is the simplified-approach charge on a commodity with 10 long and 6 short?
> $1.08$.
> $15\% \times |10 - 6| + 3\% \times (10 + 6) = 0.6 + 0.48$ (MAR40.72, MAR40.73).

> [!question]- frtb-ssa-option-simplified | Work through the MAR40.76 example of the simplified approach for options.
> 100 shares at USD 10 hedged with a put struck at USD 11: $1{,}000 \times 16\% = 160$ (8% specific plus 8% general), minus the in-the-money amount $(11 - 10) \times 100 = 100$, gives 60.
> For a naked long option the charge is the lesser of the underlying charge and the option's value.

> [!question]- frtb-ssa-delta-plus | How does the delta-plus method charge gamma and vega?
> Gamma: for each option $\frac12 \Gamma\,VU^2$ with $VU$ the underlying value times 8% (equity, FX) or 15% (commodity) or the Table 4 weight (rates); impacts are netted per underlying and only negative nets are charged.
> Vega: the vega of all options on an underlying times a 25% proportional volatility shift, in absolute value, summed over underlyings (MAR40.80).

> [!question]- frtb-ssa-gold | Where does gold go under the SSA and under the full SA?
> SSA: foreign exchange, added in absolute value to the net open position (MAR40.53 footnote 19, MAR40.60).
> Full SA: commodity bucket 7, precious metals, with a 20% risk weight.

> [!question]- frtb-ssa-vs-sa-direction | On this note's book the SSA is 21.01 and the full SA 18.99. Why, and could it go the other way?
> Equity drives it: $3.5 \times 3.04 = 10.64$ under the SSA against 5.70 under the full SA.
> Rates go the other way: AA Treasuries carry no SSA specific risk but carry CSR and DRC under the full SA, so a rates-heavy book can be cheaper under the SSA.

> [!question]- frtb-ssa-no-drc-rrao | What components of the full SA have no counterpart in the SSA?
> The default risk charge (issuer default sits inside specific risk), the residual risk add-on, credit spread risk on top-rated sovereigns, the correlation scenarios and curvature defined as a stress revaluation.

> [!question]- frtb-ssa-us | Does the US proposal include an SSA?
> No.
> The March 2026 proposal (91 FR 14952) has a standardised and a models-based measure, and would apply the market risk framework to Category I and II holding companies and to banking organisations with more than USD 5 billion of trading activity or trading activity of at least 10% of total assets.

> [!question]- frtb-ssa-eu-securitisation | How does the EU's SSA scaling differ from Basel's for securitisations?
> CRR Article 325(2) applies 1.3 to debt instruments excluding securitisation instruments, which stay unscaled.
> FAQ1 to MAR40.2 applies the interest rate factor to all of MAR40.3 to MAR40.40, securitisations included.

## Further reading

- Basel Committee on Banking Supervision, Basel Framework, MAR40 (version last updated 5 July 2024) and MAR11, bis.org.
- Basel Committee on Banking Supervision, *Amendment to the capital accord to incorporate market risks*, January 1996, the origin of the SSA's building blocks.
- Basel Committee on Banking Supervision, *Minimum capital requirements for market risk*, January 2019 (d457).
- Regulation (EU) No 575/2013, Articles 94, 325, 325a and 339, consolidated text.
- Prudential Regulation Authority, PS1/26, bankofengland.co.uk.

## In this repo and The-Distinguished-Engineer

- [Basel I, II, 2.5, III, IV Evolution](../17-Regulatory-Capital-Basel-and-FRTB/02-Basel-I-II-2.5-III-IV-Evolution.md) - where the SSA comes from.
- [FRTB: Sensitivities-Based Method - Delta](../17-Regulatory-Capital-Basel-and-FRTB/07-FRTB-Sensitivities-Based-Method-Delta.md) - the full SA it is compared with.
- [code/frtb_13_ssa.py](code/frtb_13_ssa.py) - every number in this note.
- [code/frtb_engine/sa/ssa.py](code/frtb_engine/sa/ssa.py) - the SSA building blocks, specific risk and option methods.
