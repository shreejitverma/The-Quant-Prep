---
type: concept
track: [quant-risk, quant-dev]
tier: senior
status: solid
prereqs: [frtb-default-risk-charge-and-residual-risk-add-on, credit-risk-capital-sa-and-irb, sensitivity-definitions-and-crif]
est_hours: 7
sources: [Basel Framework MAR22 Standardised approach default risk capital requirement (version of 27 March 2020 with FAQs as read on bis.org on 4 December 2026), Basel Framework MAR20 and MAR21 (as read on bis.org on 4 December 2026), Basel Framework MAR11 Definitions and application of market risk (as read on bis.org on 4 December 2026), BCBS (2019) Minimum capital requirements for market risk (d457), Regulation (EU) 2024/1623 (CRR3) and Commission Delegated Regulation (EU) 2026/1221 Articles 495l and 495q, PRA PS17/23 and PS1/26, US joint proposal 91 FR 14952 (27 March 2026), ECB Annual Report on supervisory activities 2025 section 1.4.3]
---

# Standardised DRC in Full

## TL;DR

- The standardised default risk charge (DRC) captures jump-to-default risk that credit spread shocks miss, for bonds, CDS, equities and options on them (MAR22.1), in three classes with no diversification between them: non-securitisations, securitisations outside the correlation trading portfolio (CTP) and the CTP (MAR22.4).
- Gross JTD is $\max(\text{LGD} \times \text{notional} + \text{P\&L}, 0)$ for a long and $\min(\cdot, 0)$ for a short, with LGD 100% for equity and non-senior debt, 75% for senior debt and 25% for covered bonds (MAR22.11, MAR22.12); it equals the loss on default given that recovery.
- Gross JTDs under one year are scaled by maturity with a three-month floor (MAR22.15, MAR22.18), then offset per obligor only where the short is the same or more junior than the long (MAR22.19).
- Per bucket, $DRC_b = \max(\sum RW \cdot JTD^{long} - HBR \sum RW \cdot |JTD^{short}|, 0)$ with an unweighted hedge benefit ratio $HBR = \sum JTD^{long} / (\sum JTD^{long} + \sum |JTD^{short}|)$ (MAR22.23 to MAR22.25), and buckets add (MAR22.26).
- The CTP uses one bucket per index, a portfolio-wide HBR, no bucket floor and a 50% weight on negative buckets (MAR22.44, MAR22.45).
- Because the HBR is unweighted and portfolio-dependent, DRC is not sub-additive: in the example, adding a desk whose own DRC is zero raises the bank's DRC from 25 to 45.42.

## Learning objectives

- Compute gross JTD for a bond, a CDS bought or sold, an equity, a bond option and an equity option, and check each against the loss on default.
- Apply the maturity scaling and the seniority offsetting rules and explain the cash-equity maturity choice.
- Compute the hedge benefit ratio and the bucket and total DRC for non-securitisations, securitisations non-CTP and the CTP.
- Explain why DRC is not sub-additive across desks and what that means for desk-level allocation.
- Name what a production DRC engine needs from reference data and where banks go wrong.

## Core concepts

### Why a separate default charge

The sensitivities-based method charges credit spread moves, which are continuous.
Default is a jump: a bond at 96 becomes a claim worth its recovery overnight.
MAR22.1 states the purpose: the DRC captures jump-to-default risk that may not be captured by credit spread shocks under the sensitivities-based method.
It also introduces two words that the whole chapter relies on:

- offsetting is the netting of exposures to the same obligor, where a short may be subtracted in full from a long;
- hedging is a partial benefit for shorts in other obligors, because the default of one name does not cancel the default of another.

The calculation has five steps (MAR22.3): gross JTD per exposure, offsetting per obligor into net long and net short, allocation to buckets, a hedge benefit ratio and risk weights within each bucket, and a simple sum across buckets.

### Scope

- Non-securitisations: bonds, loans in the trading book, CDS, equities, and derivatives on them; credit and equity derivatives are looked through to their constituent issuers (MAR22.5).
- Securitisations non-CTP: tranches and positions decomposed into replicating tranches (MAR22.27, MAR22.28).
- CTP: the correlation trading portfolio of MAR20.5, including its single-name and index hedges, which are removed from the non-securitisation class (MAR22.6).
- Sovereign, public sector entity and multilateral development bank claims may get a zero risk weight at national discretion (MAR22.7).
- An equity investment in a fund that cannot be looked through is an unrated equity, with the maximum risk weight the fund's mandate allows if it may invest mainly in high-yield or distressed names (MAR22.8).
  These generated exposures cannot offset or diversify other exposures.

### Gross JTD (MAR22.9 to MAR22.14)

$$
JTD_{long} = \max(LGD \times \text{notional} + P\&L, 0), \qquad JTD_{short} = \min(LGD \times \text{notional} + P\&L, 0)
$$

- Long and short are about the default, not the instrument: a long exposure loses money if the obligor defaults (MAR22.10).
  A sold put on a bond and sold CDS protection are long; bought protection is short.
- The notional is positive for a long and negative for a short, and a P&L loss is negative (MAR22.13).
- P&L is market value minus notional, the mark-to-market already taken, so it is not double counted (MAR22.11, MAR22.14).
- The JTD is computed exposure by exposure, before any netting (MAR22.9).

LGD by seniority (MAR22.12):

| Instrument | LGD |
| :--- | ---: |
| Equity and non-senior debt | 100% |
| Senior debt | 75% |
| Covered bonds (as defined in MAR21.51) | 25% |
| Payoff not linked to recovery (the FX-credit hybrid example of MAR22.12(4)) | no LGD multiplication |

The formula is the loss on default.
For a long bond, $LGD \times F + (MV - F) = MV - (1 - LGD) F$: the market value lost minus the recovery received.
The script checks every helper against that direct calculation rather than against MAR22.11.

MAR22.14 Table 1 fixes the inputs instrument by instrument:

| Instrument | Notional | Bond-equivalent market value | P&L |
| :--- | :--- | :--- | :--- |
| Bond | Face value | Market value | Market value - face |
| CDS | CDS notional | Notional + MtM of the CDS | MtM of the CDS |
| Sold put on a bond | Option notional | Strike amount - option value | (Strike amount - option value) - notional |
| Bought call on a bond | 0 | Option value | Option value |

Two FAQs widen the table:

- a convertible bond is a vanilla bond plus a long equity option, and the option's P&L must be included (FAQ2 to MAR22.14);
- for a multi-name product, the JTD of each name is the value with that name defaulted at zero recovery minus the value with no default (FAQ1 to MAR22.5).

The engine uses the difference with the opposite sign from the FAQ, so a default loss is positive and a default gain is negative in line with MAR22.10 and MAR22.11.
For a bought equity call it records the option value lost on default, and for a bought equity put it records the current option value less the strike received on default.
That is a reading for single names, which MAR22.14 does not list.

### Maturity scaling (MAR22.15 to MAR22.18)

$$
JTD^{scaled} = JTD \times \frac{\min(\max(M, 0.25), 1)}{1}
$$

- Exposures under one year and their hedges are scaled by the fraction of the one-year capital horizon (MAR22.15); the scaling applies to gross JTD (footnote 1 to MAR22.15).
- The weight is floored at three months (MAR22.18).
- Cash equity is assigned either three months or more than one year, at the bank's choice, and nothing in between (MAR22.16 and FAQ1 to MAR22.16, which bis.org repeats as FAQ1 to MAR22.15).
- For derivatives, the maturity of the contract counts, not of the underlying (MAR22.17).
- If contractual terms let both legs unwind at the first maturity with no default exposure beyond it, the net JTD is zero (FAQ1 to MAR22.18).

The cash-equity choice is a hedging decision.
The FAQ's own example is a one-month index future short EUR 10 million against cash equity long EUR 10 million: both are treated as three-month positions, and $\frac14 \times 10 - \frac14 \times 10 = 0$.
Put the stock at "more than one year" instead and the future hedges only a quarter of it, leaving a net long JTD of 7.5 million.

### Offsetting per obligor (MAR22.19 to MAR22.21)

- Long and short gross JTDs to the same obligor may be offset where the short is of the same or lower seniority than the long (MAR22.19(1)).
  A short equity may offset a long bond; a short bond may not offset a long equity.
- A guaranteed bond is an exposure to the obligor or the guarantor according to the credit risk mitigation rules of CRE22 (MAR22.19(2)).
- Exposures of more than one year offset fully; a short under one year offsets only its scaled amount (MAR22.19(3)).
- The result can be a net long and a net short to the same obligor at once, aggregated separately (MAR22.21).

With seniority ranks covered < senior < non-senior < equity, the engine uses each short against the eligible longs from the most senior short first.
Because the sets of longs a short may offset are nested, this greedy order reaches the largest permitted offset, which the engine's tests confirm against a minimum-cut bound.

### Buckets, HBR and risk weights (MAR22.22 to MAR22.26)

Three buckets: corporates, sovereigns, and local governments and municipalities (MAR22.22).

$$
HBR = \frac{\sum \text{net } JTD_{long}}{\sum \text{net } JTD_{long} + \sum |\text{net } JTD_{short}|}
$$

$$
DRC_b = \max\left( \sum_{i \in long} RW_i \, JTD_i - HBR \times \sum_{i \in short} RW_i \, |JTD_i|, \; 0 \right)
$$

Default risk weights by credit quality, the same for all three buckets (MAR22.24 Table 2):

| AAA | AA | A | BBB | BB | B | CCC | Unrated | Defaulted |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 0.5% | 2% | 3% | 6% | 15% | 30% | 50% | 15% | 100% |

- The HBR is computed on unweighted net JTDs summed across rating bands (MAR22.23), while the capital uses weighted ones.
- With two external ratings that map to different weights, the higher weight applies; with three or more, the higher of the two lowest (FAQ1 to MAR22.24).
- Where no external rating is available or recognised, a bank may with supervisory approval map internal ratings to the seven external grades, or use the unrated weight (same FAQ).
- There is no hedging across buckets: total non-securitisation DRC is the sum of the bucket charges (MAR22.26).

Why the HBR is unweighted: a CCC short hedges a AAA long only in the sense that defaults are correlated through the cycle, and the committee chose a single ratio rather than a correlation model.
The side effect is that a bank full of shorts in safe names gets little credit for shorts in risky names.

### Securitisations outside the CTP (MAR22.27 to MAR22.35)

- Gross JTD is the market value, with no LGD, because the securitisation risk weight already contains it (MAR22.27).
- Offsetting is allowed only within the same tranche of the same pool, or across maturities of otherwise identical exposures, or where a set of shorts replicates a long exactly (MAR22.29, MAR22.30).
- Buckets: one corporates bucket for all regions, plus 11 asset classes by four regions, plus an other bucket (MAR22.31, MAR22.32).
- Risk weights come from the banking-book securitisation framework (CRE40 to CRE44) with the maturity set to one year, and the capital for a cash securitisation position can be capped at its fair value (MAR22.34).
- Within a bucket the non-securitisation formula applies with its own HBR; buckets add with no hedging (MAR22.33, MAR22.35).

### The correlation trading portfolio (MAR22.36 to MAR22.45)

- Tranches take their market value as JTD, as do the single-name and index hedges (MAR22.36, MAR22.37).
- An nth-to-default basket is a tranche with attachment $(N - 1)/\text{names}$ and detachment $N/\text{names}$ (MAR22.38).
- Offsetting is permitted across maturities of the same index family, series and tranche, and by replication or decomposition for vanilla structures, never for exotic ones such as CDO-squared (MAR22.39).
- Each index is its own bucket, and a bespoke tranche goes to the bucket of the index it is a tranche of (MAR22.40, MAR22.41).

$$
DRC_b = \sum_{long} RW \, JTD - HBR_{ctp} \sum_{short} RW \, |JTD|, \qquad DRC_{CTP} = \max\left( \sum_b \left[ \max(DRC_b, 0) + 0.5 \min(DRC_b, 0) \right], 0 \right)
$$

- $HBR_{ctp}$ uses the long and short positions of the whole CTP, not of the bucket (MAR22.44).
- There is no floor at bucket level, so a bucket can be negative (MAR22.44).
- MAR22.45's example: index buckets of +100 and -100 give $\max(100 - 50, 0) = 50$; footnote 2 explains that a cross-index short is discounted twice, by $HBR_{ctp}$ and by the 0.5.

### Rule ambiguities worth knowing

- MAR22.39 sits in the CTP section but says the offsetting rules apply "to JTD risk positions for securitisations (non-CTP)"; the context makes clear it means the CTP.
- MAR22.27 and MAR22.37 say JTD is the "market value" of a tranche or hedge, which is close to zero for a synthetic tranche or a CDS at par; the bond-equivalent market value of Table 1 (notional plus MtM) is the reading that gives a loss-on-default number, and the engine takes the market value as an input either way.
- MAR22.20 says scaling "can" be applied to both legs when both are under one year, while MAR22.15 says all exposures under one year "and their hedges are scaled": the engine always scales.

### How banks implement it

- The inputs are reference data more than market data: obligor legal-entity identifier, issuer hierarchy and guarantor, seniority, covered-bond eligibility, external ratings from every recognised agency and the jurisdiction's rating-selection rule, and the residual maturity of each contract.
  This is the same golden-source problem as for credit risk, which is why DRC failures are usually data failures.
- Look-through of indices and multi-name products (MAR22.5) needs constituent weights and a revaluation per name, which for index options and tranches is a full repricing per constituent.
- Securitisation risk weights come from the banking-book securitisation engine run with a one-year maturity (MAR22.34), so the two engines must share tranche data.
- The cash-equity maturity election (MAR22.16) and the sovereign zero-weight discretion (MAR22.7) are bank- or jurisdiction-level settings that must be documented and applied consistently.

### Jurisdictional differences

- EU: the CRR3 standardised rules bind from 1 January 2027 (see [Global Implementation Status 2026](23-Global-Implementation-Status-2026.md)).
  Until 31 December 2029, Article 495q of Commission Delegated Regulation (EU) 2026/1221 lets a bank give cash equity that hedges a derivative the derivative's maturity, and give equity derivatives a three-month maturity: a direct relaxation of the MAR22.16 choice the Basel FAQ refuses.
  Article 495l of the same regulation sets a zero multiplier on internal-model DRC probabilities of default for obligors that qualify for a zero standardised DRC weight.
- UK: in PS1/26 (paragraph 3.31) the PRA says Fannie Mae, Freddie Mac and the Federal Home Loan Bank System are separate obligors, and that UMBS to-be-announced positions and eligible deliverable pools may be treated as one name; PS17/23 bars central government and central bank exposures from the IMA DRC model, so those positions take the standardised DRC.
- US: the joint proposal published on 27 March 2026 (91 FR 14952) removes US sovereign exposures, specified supranational entities and multilateral development banks from the non-securitisation DRC, and adds LGDs of 50% for US public sector entities, 75% for GSE debt not guaranteed by the GSEs and 25% for GSE debt guaranteed by them; it remains a proposal as of 4 December 2026.
- The sovereign discretion of MAR22.7 is therefore exercised differently by jurisdiction, so the same book can carry a different sovereign charge in two legal entities of one group.

### Supervisory findings

The ECB's 2025 annual report on supervisory activities (section 1.4.3) summarises on-site inspections of the alternative standardised approach: booking issues that prevented sensitivities from being fed, incomplete sign-offs, no internal audit review, inconsistent calculation scope, incorrect bucketing and the improper calculation of notional values in residual risk add-ons.
It does not single out DRC findings, but the same pattern of data and scope failures is what a DRC review looks for: a missing seniority, a stale rating or a mis-mapped obligor changes the charge without any model being wrong.

## Worked examples

All numbers are printed and asserted by [code/frtb_11_drc.py](code/frtb_11_drc.py), which recomputes each one in exact fractions from the loss on default rather than through the engine.
Every position, price and rating is hypothetical; amounts are USD millions.

### Example 1: gross JTD by instrument

| Position | Notional | P&L | Gross JTD |
| :--- | ---: | ---: | ---: |
| Long senior bond, face 20 at 96 | 20 | -0.80 | 14.20 |
| Long subordinated bond, face 5 at 88 | 5 | -0.60 | 4.40 |
| Long covered bond, face 25 at 101 | 25 | 0.25 | 6.50 |
| Bought CDS protection 25, MtM +0.3 | -25 | 0.30 | -18.45 |
| Sold CDS protection 10, MtM -0.6 | 10 | -0.60 | 6.90 |
| Sold put on a bond, face 8, strike 97, premium 0.15 | 8 | -0.39 | 5.61 |
| Bought call on a bond, face 5, premium 0.2 | 0 | 0.20 | 0.20 |

Read each as a loss on default.
The senior bond is worth 19.2 and recovers 5, a loss of 14.2.
The bought protection pays $0.75 \times 25 = 18.75$ and gives up an asset worth 0.3, a gain of 18.45, so its JTD is -18.45.
The sold put obliges the bank to pay 7.76 for a bond worth 2, and its 0.15 liability disappears: a loss of 5.61.

### Example 2: a worked credit book

One desk holds seven obligors.

| Obligor | Rating | Positions | Net long | Net short |
| :--- | :--- | :--- | ---: | ---: |
| ACME | BBB | senior bond 20 at 96, subordinated bond 5 at 88, cash equity 4 (more than one year), bought senior CDS 25 | 8.40 | 4.25 |
| BETA | BB | sold 6-month CDS 10 (MtM -0.6), short 2-year bond 3 at 92 | 1.44 | 0 |
| GAMMA | A | sold 6-month put (face 8, strike 97), bought 1-year call (premium 0.2) | 3.005 | 0 |
| DELTA | AA | covered bond 25 at 101 | 6.50 | 0 |
| EQCO | unrated | bought equity call worth 1, short stock 2, both at three months | 0 | 0.25 |
| SOV1 | AA | long 10-year bond 30 at 99 | 22.20 | 0 |
| SOV2 | A | short 2-month bill 10 at 100 | 0 | 1.875 |

ACME shows the seniority rule.
The senior CDS gain of 18.45 can offset the senior bond's 14.2 but not the subordinated bond (4.4) or the equity (4), which are more junior.
ACME therefore ends with a net long of 8.4 and a net short of 4.25 at the same time; ignoring the rule would have netted to 4.15.

BETA and GAMMA show maturity scaling: the 6-month sold CDS counts half (3.45), the short bond's gain of 2.01 offsets it, and the 6-month put counts 2.805.
SOV2's two-month bill is floored at three months, so its gain of 7.5 counts a quarter.

| Bucket | HBR | Weighted long | Weighted short | DRC |
| :--- | ---: | ---: | ---: | ---: |
| Corporates | 3869/4769 = 0.811281 | 0.940150 | 0.292500 | 0.702850 |
| Sovereigns | 296/321 = 0.922118 | 0.444000 | 0.056250 | 0.392131 |

Non-securitisation DRC is $0.702850 + 0.392131 = 1.094981$ million.
If the jurisdiction applies the MAR22.7 zero weight to both sovereigns, the sovereign bucket charge is zero.

### Example 3: maturity scaling and the cash-equity hedge

The weights are 0.25 for one month (the floor), 0.5 for six months, 0.75 for nine months and 1 from one year.
The FAQ hedge of a cash equity against a one-month future nets to zero with the stock at three months and leaves 7.5 with the stock at more than one year.

### Example 4: securitisations

In the bucket residential MBS / Europe, a bank is long 10 and short 4 of pool P1's mezzanine tranche (risk weight 40%, net 6), short 3 of P1's senior tranche (15%) and short 2 of pool P2's mezzanine (40%).
Only the first pair offsets (MAR22.29), so $HBR = 6 / (6 + 5) = 6/11$ and $DRC = 0.40 \times 6 - \frac{6}{11}(0.15 \times 3 + 0.40 \times 2) = 1.718182$ million.

In the CTP, MAR22.45's bucket-level example gives $\max(100 + 0.5 \times (-100), 0) = 50$.
Entered as two positions with a 100% risk weight, a long of 100 in CDX NA IG and a short of 100 in Major Sovereign, the portfolio-wide $HBR_{ctp}$ is 1/2: the CDX bucket is 100, the sovereign bucket $-\frac12 \times 100 = -50$, and the total is $\max(100 - 25, 0) = 75$.
The short is discounted twice, as footnote 2 to MAR22.45 says.

### Example 5: DRC is not sub-additive across desks

Desk A is long 100 of JTD in X and short 100 in Y, both CCC (50%): $HBR = 1/2$, $DRC_A = 50 - 25 = 25$.
Desk B holds only a macro hedge, short 1,000 of JTD in a AAA name W (0.5%): no longs, so $DRC_B = 0$.
Together: $HBR = 100 / 1{,}200 = 1/12$ and $DRC = 50 - \frac{50 + 5}{12} = 45.4167$, more than the 25 of the two desks alone.
The large, low-risk short dilutes the HBR and with it the benefit of desk A's matched CCC hedge.
Sub-additivity also fails in the other direction: desk C, long 1,000 in a AAA name, has $DRC_C = 5$, but A and C together need only $55 - \frac{1{,}100}{1{,}200} \times 50 = 9.1667$ against 30 separately.

Consequences for practice:

- desk-level DRC does not add up to the bank-level charge, so any allocation to desks (Euler, pro rata or incremental) is a management choice, not a regulatory number;
- a desk can change another desk's capital without trading with it, which a limit framework built on standalone desk DRC will miss;
- IMA desks are charged standalone SA DRC for the comparison of MAR11.8(2), which is again not additive.

## Pitfalls

- Signing JTD by the instrument instead of by the default outcome: a sold put on a bond and sold protection are long.
- Applying the LGD to a securitisation or a CTP position: their JTD is the market value (MAR22.27, MAR22.37).
- Netting a senior short against a junior long: only a short of the same or lower seniority offsets (MAR22.19(1)).
- Scaling net JTD instead of gross JTD for maturity (footnote 1 to MAR22.15).
- Putting cash equity at a maturity between three months and one year to fit a hedge: not permitted (FAQ1 to MAR22.16).
- Weighting the HBR: it is computed on unweighted net positions (MAR22.23).
- Flooring CTP buckets at zero or using a bucket-level HBR in the CTP (MAR22.44).
- Treating a convertible bond as a vanilla bond (FAQ2 to MAR22.14).
- Adding desk-level DRC and expecting the bank number.
- Assuming a sovereign zero weight everywhere: MAR22.7 is a national discretion.

## Interview questions

> [!question]- frtb-drc-purpose | What risk does the standardised DRC capture that the sensitivities-based method does not?
> Jump-to-default risk: the sudden loss when an obligor defaults (MAR22.1).
> CSR delta, vega and curvature charge continuous spread moves; a default is a jump to recovery that no spread shock of the prescribed size reproduces.
> The DRC also gives only limited recognition to hedges, through offsetting per obligor and a partial hedge benefit ratio.

> [!question]- frtb-drc-gross-jtd-formula | Write the gross JTD formula and the LGDs.
> $JTD_{long} = \max(LGD \times \text{notional} + P\&L, 0)$ and $JTD_{short} = \min(LGD \times \text{notional} + P\&L, 0)$ (MAR22.11).
> LGD is 100% for equity and non-senior debt, 75% for senior debt and 25% for covered bonds, with no LGD where the payoff is not linked to recovery (MAR22.12).
> Notional is signed by direction and P&L is market value minus notional (MAR22.13).

> [!question]- frtb-drc-bond-jtd | A senior bond with face 20 million trades at 96. What is its gross JTD, and why is that the right number?
> $14.2$ million.
> $0.75 \times 20 + (19.2 - 20) = 14.2$.
> It is the loss on default: the position is worth 19.2 and recovers $0.25 \times 20 = 5$.

> [!question]- frtb-drc-cds-direction | Is bought CDS protection a long or a short DRC exposure, and what is its JTD for notional 25 million and MtM +0.3 million on senior debt?
> Short, because default produces a gain (MAR22.10); JTD $= -18.45$ million.
> Notional is -25 and P&L is the MtM +0.3 (MAR22.14 Table 1), so $\min(0.75 \times (-25) + 0.3, 0) = -18.45$.
> The protection pays 18.75 and the bank gives up an asset worth 0.3.

> [!question]- frtb-drc-sold-put | Why is a sold put on a bond a long DRC exposure, and how is its P&L defined?
> Default makes the put pay off, so the seller loses: a long credit exposure (MAR22.10).
> Notional is the option notional and P&L is (strike amount - option value) - notional (MAR22.14 Table 1).
> For face 8, strike 97 and premium 0.15, senior: $0.75 \times 8 + (7.76 - 0.15 - 8) = 5.61$.

> [!question]- frtb-drc-call-on-bond | What is the DRC notional of a bought call on a bond, and where does the risk show up?
> Zero, because the call will not be exercised after a default (MAR22.14(2)(c)).
> The loss is the option's value, which enters through the P&L term: JTD equals the premium.

> [!question]- frtb-drc-maturity-scaling | How does maturity enter the DRC?
> Gross JTD of exposures under one year and their hedges is multiplied by maturity in years (MAR22.15 and footnote 1), with a floor of three months (MAR22.18) and no scaling from one year.
> For derivatives the contract maturity counts, not the underlying's (MAR22.17).
> A six-month position counts half; a one-month position counts a quarter.

> [!question]- frtb-drc-cash-equity-maturity | A desk hedges cash equity with a one-month index future. Which maturity should it give the stock, and why does it matter?
> Three months.
> MAR22.16 allows only three months or more than one year for cash equity; the future is floored at three months (MAR22.18).
> With both at three months, $\frac14 \times 10 - \frac14 \times 10 = 0$ (FAQ1 to MAR22.16); with the stock at more than one year, a net long of 7.5 out of 10 remains.

> [!question]- frtb-drc-seniority-offset | ACME has a senior bond JTD of 14.2, a subordinated bond 4.4, equity 4 and bought senior CDS of -18.45. What are its net positions?
> Net long 8.4 and net short 4.25.
> A short may offset only longs of the same or higher seniority (MAR22.19(1)), so the senior CDS absorbs the 14.2 senior long and nothing else.
> The leftover 4.25 short cannot offset the junior longs, and both net amounts are carried (MAR22.21).

> [!question]- frtb-drc-hbr | Define the hedge benefit ratio and explain why it is unweighted.
> $HBR = \sum JTD_{long}^{net} / (\sum JTD_{long}^{net} + \sum |JTD_{short}^{net}|)$, summed across rating bands within a bucket (MAR22.23).
> It discounts net shorts against net longs in other obligors because their defaults do not fully offset.
> It is a deliberately simple ratio, so a large short in a safe name dilutes the credit given to a short in a risky one.

> [!question]- frtb-drc-bucket-formula | Write the bucket DRC for non-securitisations.
> $DRC_b = \max(\sum_{long} RW_i JTD_i - HBR \sum_{short} RW_i |JTD_i|, 0)$ (MAR22.25), with the rating risk weights of MAR22.24: 0.5%, 2%, 3%, 6%, 15%, 30%, 50%, unrated 15%, defaulted 100%.
> The three buckets (corporates, sovereigns, local governments) add with no hedging between them (MAR22.26).

> [!question]- frtb-drc-ratings | Two agencies rate an issuer A and BBB. Which default risk weight applies?
> $6\%$, the BBB weight.
> With two ratings mapping to different weights the higher weight applies; with three or more, the higher of the two lowest (FAQ1 to MAR22.24, consistent with CRE21.10 and CRE21.11).

> [!question]- frtb-drc-sec-jtd | How is gross JTD defined for a securitisation, and why no LGD?
> The market value of the tranche (MAR22.27).
> The banking-book securitisation risk weight, taken with a one-year maturity (MAR22.34), already contains the loss given default, so applying an LGD would count it twice.

> [!question]- frtb-drc-sec-offsetting | Can a long mezzanine tranche of pool P1 offset a short senior tranche of P1, or a short mezzanine tranche of P2?
> Neither.
> Non-CTP offsetting is limited to the same tranche of the same pool; different tranches of one pool and the same attachment points on different pools do not offset (MAR22.29).
> Exact replication by a set of shorts is the exception (MAR22.30).

> [!question]- frtb-drc-ctp-aggregation | How does the CTP aggregate buckets, and what is the MAR22.45 example result?
> $DRC_{CTP} = \max(\sum_b [\max(DRC_b, 0) + 0.5 \min(DRC_b, 0)], 0)$, with one bucket per index, no floor per bucket and an HBR computed over the whole CTP (MAR22.44).
> Buckets of +100 and -100 give $\max(100 - 50, 0) = 50$.
> The cross-index short is discounted twice, by $HBR_{ctp}$ and by 0.5 (footnote 2).

> [!question]- frtb-drc-nth-to-default | How is a third-to-default basket on 10 names treated in the CTP DRC?
> As a tranche with attachment $(3 - 1)/10 = 20\%$ and detachment $3/10 = 30\%$ (MAR22.38).

> [!question]- frtb-drc-non-subadditive | Give an example where combining two desks raises DRC.
> Desk A: long 100 and short 100 of JTD in two CCC names, $HBR = 1/2$, $DRC = 50 - 25 = 25$.
> Desk B: short 1,000 in a AAA name only, $DRC = 0$.
> Together $HBR = 1/12$ and $DRC = 50 - 55/12 = 45.42$: the unweighted HBR lets the cheap short dilute the hedge benefit of desk A.

> [!question]- frtb-drc-desk-allocation | What does non-sub-additivity mean for allocating DRC to desks?
> Standalone desk charges do not add to the bank's charge, so any allocation is a management convention (pro rata, Euler or incremental), not a regulatory figure.
> A desk can change another's capital without trading with it, which limits built on standalone numbers miss.

> [!question]- frtb-drc-convertible | How must a convertible bond be treated in the DRC?
> As a vanilla bond plus a long equity option, with the option's P&L in the JTD (FAQ2 to MAR22.14).
> Treating it as a plain bond understates the loss, because default also destroys the conversion option's value.

> [!question]- frtb-drc-sovereign-zero | Does every bank get a zero DRC weight on its home sovereign?
> No.
> MAR22.7 allows a zero default risk weight for sovereigns, public sector entities and multilateral development banks at national discretion, and allows a non-zero weight for some foreign governments.
> The choice belongs to the jurisdiction and must be applied consistently.

## Further reading

- Basel Committee on Banking Supervision, Basel Framework, MAR22 (version of 27 March 2020 with FAQs), bis.org.
- Basel Committee on Banking Supervision, *Minimum capital requirements for market risk*, January 2019 (d457).
- Basel Framework CRE40 to CRE44 for the securitisation risk weights that MAR22.34 imports.
- Regulation (EU) 2024/1623 (CRR3) and Commission Delegated Regulation (EU) 2026/1221, eur-lex.europa.eu.

## In this repo and The-Distinguished-Engineer

- [FRTB: Default Risk Charge and Residual Risk Add-On](../17-Regulatory-Capital-Basel-and-FRTB/09-FRTB-Default-Risk-Charge-and-Residual-Risk-Add-On.md) - the overview layer.
- [Credit Risk Capital: SA and IRB](../17-Regulatory-Capital-Basel-and-FRTB/03-Credit-Risk-Capital-SA-and-IRB.md) - the rating mapping and credit risk mitigation the DRC borrows.
- [code/frtb_11_drc.py](code/frtb_11_drc.py) - every number in this note.
- [code/frtb_engine/sa/drc.py](code/frtb_engine/sa/drc.py) - the engine, including the Table 1 instrument helpers.
- [FRTB Engine Capstone](28-FRTB-Engine-Capstone.md) - DRC inside the full standardised approach.
