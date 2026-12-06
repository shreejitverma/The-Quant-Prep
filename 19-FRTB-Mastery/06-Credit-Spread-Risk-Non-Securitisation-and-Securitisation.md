---
type: concept
track: [quant-risk, quant-dev, quant-trader]
tier: advanced
status: solid
prereqs: [frtb-sensitivities-based-method-delta, sensitivity-definitions-and-crif, girr-delta-in-full]
est_hours: 7
sources: [Basel Framework MAR21 Standardised approach sensitivities-based method (version effective 1 January 2023 last updated 23 March 2026) read on bis.org 4 December 2026 https://www.bis.org/committees/bcbs/basel-framework/standard/mar/21/inforce/2023-01-01/published/2026-03-23, Regulation (EU) 2024/1623 (CRR3) amending Regulation (EU) No 575/2013 points (171) to (175), PRA Rulebook Market Risk Advanced Standardised Approach (CRR) Part Articles 325ah to 325ao in force 1 January 2027, Federal Register 91 FR 14952 (27 March 2026) joint proposal on regulatory capital section __.209(b)(2) to (4), EBA Report Results from the 2025 Market Risk Benchmarking Exercise Part 1 IMA EBA/REP/2026/11 (June 2026)]
---

# Credit Spread Risk: Non-Securitisation and Securitisation

## TL;DR

- CSR is three risk classes with three bucket grids: non-securitisation (18 buckets by credit quality and sector, MAR21.51), securitisation outside the correlation trading portfolio (25 tranche buckets by seniority, rating and asset class, MAR21.62) and the CTP (the 16 non-securitisation buckets without the index buckets 17 and 18, MAR21.58).
- Within a bucket $\rho = \rho^{\text{name}} \times \rho^{\text{tenor}} \times \rho^{\text{basis}}$: 35%, 65% and 99.9% for non-securitisations (80% name for the index buckets), 35%, 65% and 99% for the CTP, and 40% (tranche), 80% and 99.9% for non-CTP securitisations (MAR21.54, MAR21.55, MAR21.60, MAR21.68).
- Across non-securitisation buckets $\gamma = \gamma^{\text{rating}} \times \gamma^{\text{sector}}$, with 50% for IG against HY and Table 5 for sectors (MAR21.57); non-CTP buckets do not correlate at all ($\gamma = 0$, MAR21.70).
- The "other sector" buckets (16, and 25 for non-CTP) add absolute weighted sensitivities, and bucket 25 is added outside the square root (MAR21.56, MAR21.69, MAR21.71).
- A bond-CDS basis package costs $|WS|\sqrt{2(1 - \rho^{\text{basis}})}$: 4.47% of a leg for non-securitisations and 14.1% for the CTP in the medium scenario, and zero in the high scenario.
- Table 5 is not positive semidefinite (minimum eigenvalue -0.22029 medium, -0.525362 high), and a diversified long IG against short HY book in one sector triggers the alternative $S_b$ specification.

## Learning objectives

- Assign a bond, CDS, index, covered bond, tranche or CTP position to the right CSR risk class and bucket, including the rating, sector and index rules.
- Quote every CSR delta risk weight and correlation of MAR21.51 to MAR21.71.
- Compute $K_b$, $S_b$ and the across-bucket charge for a mixed bond and CDS book, and explain each correlation that bites.
- Explain why the CTP has a lower basis correlation, why non-CTP buckets do not offset, and why bucket 25 sits outside the square root.
- State the EU, UK and US differences in buckets and credit quality definitions.

## Core concepts

### Three risk classes, three sensitivities

| Risk class | Sensitivity to | Paragraph |
| :--- | :--- | :--- |
| Non-securitisation | Issuer bond and CDS spread curves at 0.5, 1, 3, 5 and 10 years | MAR21.9 |
| Securitisation non-CTP | The spread of the tranche, not of the underlying pool | MAR21.10 |
| Securitisation CTP | The spreads of the names underlying the securitisation or nth-to-default | MAR21.11 |

Bond and CDS spread curves of one issuer are distinct delta risk factors, and the bond-CDS basis is the only basis that $\rho^{\text{basis}}$ captures (FAQ3 to MAR21.9).
For curvature the two curves are one (MAR21.9(3)).
No floor is allowed on credit spreads in delta (FAQ4 to MAR21.9).

### Non-securitisation buckets and risk weights (MAR21.51 to MAR21.53)

| Sector | IG bucket | IG weight | HY and NR bucket | HY weight |
| :--- | ---: | ---: | ---: | ---: |
| Sovereigns, central banks, multilateral development banks | 1 | 0.5% | 9 | 2.0% |
| Local government, government-backed non-financials, education, public administration | 2 | 1.0% | 10 | 4.0% |
| Financials including government-backed financials | 3 | 5.0% | 11 | 12.0% |
| Basic materials, energy, industrials, agriculture, manufacturing, mining and quarrying | 4 | 3.0% | 12 | 7.0% |
| Consumer goods and services, transportation and storage, administrative and support services | 5 | 3.0% | 13 | 8.5% |
| Technology, telecommunications | 6 | 2.0% | 14 | 5.5% |
| Health care, utilities, professional and technical activities | 7 | 1.5% | 15 | 5.0% |
| Covered bonds | 8 | 2.5% (1.5% if rated AA- or higher, at the bank's discretion) | - | - |
| Other sector | 16 | 12.0% | | |
| IG indices | 17 | 1.5% | | |
| HY indices | 18 | 5.0% | | |

- Weights are the same for all five tenors of a bucket (MAR21.53), so the tenor dimension only matters through $\rho^{\text{tenor}}$.
- Covered bonds must meet LEX30.37, LEX30.39 and LEX30.40 (footnote 15); the optional 1.5% is footnote 17.
- Sector comes from a classification commonly used in the market; each issuer goes to one bucket only, and an issuer that cannot be classified goes to bucket 16 (MAR21.52).
- With two ratings mapping to different weights the higher weight applies; with three or more, the higher of the two lowest (FAQ1 to MAR21.51, following CRE21.10 and CRE21.11).
  Unrated issuers may be mapped from internal ratings with supervisory approval, or take the non-rated weights.
- Non-tranched GSE mortgage-backed securities such as Fannie Mae and Freddie Mac MBS go to bucket 2 at 1.0% (FAQ2 to MAR21.51).
- An index may be one risk factor only under the conditions of MAR21.31 (at least 20 constituents, no constituent above 25%, and so on); an index that fails them must be looked through (MAR21.34).
  Without look-through it goes to a sector bucket, as a single name, if more than 75% of it by weight maps there, and only otherwise to an index bucket: 17 if at least 75% of it is investment grade and 18 if not (MAR21.33).

### Within-bucket correlation (MAR21.54 to MAR21.56)

$$
\rho_{kl} = \rho_{kl}^{\text{name}} \cdot \rho_{kl}^{\text{tenor}} \cdot \rho_{kl}^{\text{basis}}
$$

| Factor | Buckets 1 to 15 | Buckets 17 and 18 |
| :--- | ---: | ---: |
| $\rho^{\text{name}}$, different issuers | 35% | 80% |
| $\rho^{\text{tenor}}$, different tenors | 65% | 65% |
| $\rho^{\text{basis}}$, bond against CDS | 99.9% | 99.9% |

Footnote 18's example, a five-year Apple bond against a ten-year Google CDS, is $35\% \times 65\% \times 99.9\% = 22.72725\%$.
Bucket 16 has no correlations: $K_b = \sum_k |WS_k|$ (MAR21.56), so longs and shorts of unclassified issuers never offset inside the bucket.

### Across buckets (MAR21.57)

$$
\gamma_{bc} = \gamma_{bc}^{\text{rating}} \cdot \gamma_{bc}^{\text{sector}}
$$

$\gamma^{\text{rating}}$ is 50% when both buckets are in 1 to 15 and one is IG and the other HY or NR, and 1 otherwise; $\gamma^{\text{sector}}$ is 1 for the same sector and Table 5 otherwise.

| Table 5 | 2/10 | 3/11 | 4/12 | 5/13 | 6/14 | 7/15 | 8 | 16 | 17 | 18 |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1/9 | 75% | 10% | 20% | 25% | 20% | 15% | 10% | 0% | 45% | 45% |
| 2/10 | | 5% | 15% | 20% | 15% | 10% | 10% | 0% | 45% | 45% |
| 3/11 | | | 5% | 15% | 20% | 5% | 20% | 0% | 45% | 45% |
| 4/12 | | | | 20% | 25% | 5% | 5% | 0% | 45% | 45% |
| 5/13 | | | | | 25% | 5% | 15% | 0% | 45% | 45% |
| 6/14 | | | | | | 5% | 20% | 0% | 45% | 45% |
| 7/15 | | | | | | | 5% | 0% | 45% | 45% |
| 8 | | | | | | | | 0% | 45% | 45% |
| 16 | | | | | | | | | 0% | 0% |
| 17 | | | | | | | | | | 75% |

Worked values, each checked against the engine: IG financials (3) against HY financials (11) 50%; IG financials against IG technology (6) 20%; IG financials against HY technology (14) $50\% \times 20\% = 10\%$; covered bonds (8) against IG sovereigns (1) 10% and against HY sovereigns (9) 5%; bucket 16 against anything 0%; IG index against HY index 75%; any single-name bucket against an index bucket 45%.

### The correlation trading portfolio (MAR21.58 to MAR21.61)

The CTP uses the non-securitisation bucket structure without buckets 17 and 18, with weights for longer liquidity horizons and a lower basis correlation (MAR21.58):

| Bucket | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 11 | 12 | 13 | 14 | 15 | 16 |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Weight (Table 6) | 4% | 4% | 8% | 5% | 4% | 3% | 2% | 6% | 13% | 13% | 16% | 10% | 12% | 12% | 12% | 13% |

$\rho^{\text{basis}}$ is 99% instead of 99.9% (MAR21.60), $\rho^{\text{name}}$ and $\rho^{\text{tenor}}$ are unchanged, and $\gamma$ is that of MAR21.57 (MAR21.61).
An index CTP instrument that cannot be decomposed goes to a single sector bucket if at least 75% of its constituents (by weight) share that sector, and to bucket 16 otherwise (FAQ1 to MAR21.58).

### Securitisations outside the CTP (MAR21.62 to MAR21.71)

Buckets 1 to 8 are senior IG, 9 to 16 non-senior IG and 17 to 24 HY and NR, each across eight sectors: RMBS prime, RMBS mid-prime, RMBS sub-prime, CMBS, ABS student loans, ABS credit cards, ABS auto and CLO non-CTP; bucket 25 is other sector (Table 7).

| Sector | RMBS prime | RMBS mid-prime | RMBS sub-prime | CMBS | ABS student | ABS cards | ABS auto | CLO |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Senior IG (Table 8) | 0.9% | 1.5% | 2.0% | 2.0% | 0.8% | 1.2% | 1.2% | 1.4% |

Non-senior IG is 1.25 times the senior weight (MAR21.65) and HY and NR 1.75 times (MAR21.66): bucket 9 is 1.125%, bucket 16 is 1.75%, bucket 17 is 1.575% and bucket 24 is 2.45%; bucket 25 is 3.5% (MAR21.67).

- $\rho^{\text{tranche}}$ is 1 only for the same tranche (more than 80% notional overlap) and 40% otherwise; $\rho^{\text{tenor}}$ is 80%; $\rho^{\text{basis}}$ 99.9% (MAR21.68).
  There is no issuer dimension: two tranches of one deal with the same tenor and curve still correlate at 40% (FAQ1 to MAR21.68).
- $\gamma = 0$ across buckets 1 to 24 (MAR21.70): a senior RMBS hedge does nothing for a CLO, and different seniorities of one sector do not offset.
- Bucket 25 takes $\sum |WS_k|$ (MAR21.69) and is added to the root of buckets 1 to 24 with no diversification (MAR21.71).

### The matrices are not always valid

Table 5 with its rating factor is not positive semidefinite: across all 18 buckets the minimum eigenvalue is -0.22029 in the medium scenario and -0.525362 in the high scenario, and 0.084783 in the low scenario.
The engine's tests record the same values, and the script re-derives them from a separately typed Table 5.
In practice this shows up as the across-bucket argument going negative for books that are long one rating and short the other in the same sector, which is exactly what the alternative $S_b$ specification of MAR21.4(5)(b) is for (Example 5).

## Worked examples

All numbers are printed and asserted by [code/frtb_06_csr_delta.py](code/frtb_06_csr_delta.py), which compares the engine with an oracle carrying its own tables and loops, and with closed forms.
Issuers, tranches and sensitivities are hypothetical; CS01 is per basis point, $s = \text{CS01}/0.0001$, and a long bond or sold protection has a negative CS01.

### Example 1: a non-securitisation bond and CDS book

| Bucket | Issuer | Tenor | Curve | CS01 per bp |
| ---: | :--- | ---: | :--- | ---: |
| 3 | BANK-A | 5y | Bond | -40,000 |
| 3 | BANK-A | 5y | CDS (bought protection) | +38,000 |
| 3 | BANK-A | 3y | Bond | -10,000 |
| 3 | BANK-B | 5y | Bond | -25,000 |
| 6 | TELCO-C | 10y | Bond | -30,000 |
| 11 | HYFIN-D | 5y | CDS (sold protection) | -8,000 |
| 1 | SOV-E | 10y | Bond | -50,000 |
| 8 | CB-F (AA covered bond, 1.5% elected) | 3y | Bond | -20,000 |
| 17 | IG-INDEX | 5y | CDS (bought protection) | +45,000 |
| 16 | OTHER-G | 3y | Bond | -5,000 |
| 16 | OTHER-H | 5y | CDS | +3,000 |

The BANK-A package weights to -20,000,000 (bond) and +19,000,000 (CDS) at 5%; at 99.9% the two legs almost cancel, and what is left of BANK-A correlates with its 3y bond at 65% and with BANK-B at 35%.

| Bucket | $K_b$ | $S_b$ |
| ---: | ---: | ---: |
| 1 | 2,500,000 | -2,500,000 |
| 3 | 15,066,096 | -18,500,000 |
| 6 | 6,000,000 | -6,000,000 |
| 8 | 3,000,000 | -3,000,000 |
| 11 | 9,600,000 | -9,600,000 |
| 16 | 9,600,000 | -2,400,000 |
| 17 | 6,750,000 | 6,750,000 |

- Bucket 16 is $12\% \times (5{,}000 + 3{,}000)/0.0001 = 9{,}600{,}000$: the short CDS adds to the long bond instead of hedging it, and $S_{16}$ never matters because bucket 16 has $\gamma = 0$ with everything.
- The IG index protection offsets the single-name buckets only through $\gamma = 45\%$; it never enters their $K_b$.

| Scenario | CSR non-securitisation delta |
| :--- | ---: |
| Medium | 23,566,496 |
| High | 24,029,754 |
| Low | 23,093,948 |

The requirement is 24,029,754 under the high scenario: the book is net long credit, so higher correlation hurts.
Without the covered bond election CB-F weighs 2.5% instead of 1.5% and the requirement is 24,673,702.

### Example 2: securitisations outside the CTP

| Bucket | Tranche | Tenor | CS01 per bp |
| ---: | :--- | ---: | ---: |
| 1 | RMBS-PRIME-A1 (senior IG) | 5y | -15,000 |
| 9 | RMBS-PRIME-B (non-senior IG) | 5y | -6,000 |
| 8 | CLO-AAA-1 (senior IG) | 5y | -12,000 |
| 8 | CLO-AAA-2 (senior IG) | 3y | +5,000 |
| 24 | CLO-BB-3 (HY) | 5y | -2,000 |
| 25 | OTHER-SEC | 3y | -1,000 |

$K_b$ is 1,350,000 (bucket 1), 675,000 (bucket 9), 1,599,925 (bucket 8), 490,000 (bucket 24) and 350,000 (bucket 25).
The two CLO tranches in bucket 8 correlate at only $40\% \times 80\% = 32\%$, so the short barely hedges the long.
With $\gamma = 0$ the charge is $\sqrt{\sum_{b \le 24} K_b^2} + K_{25}$: 2,603,438 (medium), 2,561,295 (high) and 2,644,808 (low), so the low scenario binds through bucket 8 alone.
Two tranches of one deal, same tenor and curve, 10,000 per bp long and short in bucket 1 still cost $0.9\% \times 10^8 \times \sqrt{2 \times 60\%} = 985{,}901$.

### Example 3: the CTP and the 99% basis

A CTP desk holds NAME-1 (bucket 4) as a bond against bought protection of 10,000 per bp, sold protection of 6,000 per bp on NAME-2 (bucket 4) and of 4,000 per bp on NAME-3 (bucket 13).
$K_4 = 3{,}065{,}126$ with $S_4 = -3{,}000{,}000$, $K_{13} = |S_{13}| = 4{,}800{,}000$, and $\gamma_{4,13} = 50\% \times 20\% = 10\%$ (IG against HY, and Table 5 gives 20% for 4/12 against 5/13).
The charge is 5,942,643 (medium), 5,958,922 (high) and 5,926,318 (low).

The basis package alone shows the difference between the classes.
A 5y bond against CDS on one name with CS01 of 10,000 per bp:

| Class | $|WS|$ per leg | Medium | High | Low |
| :--- | ---: | ---: | ---: | ---: |
| Non-securitisation, bucket 4 (3%, 99.9%) | 3,000,000 | 134,164 | 0 | 189,737 |
| CTP, bucket 4 (5%, 99%) | 5,000,000 | 707,107 | 0 | 1,000,000 |

Per unit of weighted sensitivity the CTP charge is $\sqrt{2 \times 1\%} / \sqrt{2 \times 0.1\%} = \sqrt{10}$ times the non-securitisation one, and the 5% weight against 3% adds a further factor of 5/3: the medium charge is 5.27 times larger.

### Example 4: across-bucket correlations to compute in an interview

| Pair | $\gamma$ |
| :--- | ---: |
| 3 against 11 (same sector, IG against HY) | 50% |
| 3 against 6 (IG financials against IG technology) | 20% |
| 3 against 14 (IG financials against HY technology) | 10% |
| 1 against 9 (IG against HY sovereigns) | 50% |
| 8 against 1 (covered bonds against IG sovereigns) | 10% |
| 8 against 9 (covered bonds against HY sovereigns) | 5% |
| 16 against 3 | 0% |
| 17 against 18 | 75% |
| 3 against 17 | 45% |
| 11 against 18 | 45% |

### Example 5: long IG financials against short HY financials

Four IG financial names (bucket 3) each with weighted sensitivity -1,000,000 (long credit) against four HY financial names (bucket 11) each with +1,000,000 (bought protection).
Each bucket has $K_b = 10^6\sqrt{4 + 12\rho^{\text{name}}}$: 2,863,564 in the medium scenario and 3,041,381 in the high scenario, while $|S_b| = 4{,}000{,}000$.
The across-bucket argument $2K_b^2 - 2\gamma S_b^2$ with $\gamma = 50\%$ is $400{,}000{,}000{,}000$ (medium), $2{,}300{,}000{,}000{,}000$ (low) and $-1{,}500{,}000{,}000{,}000$ in the high scenario.
The high scenario therefore clips $S_b$ to $\pm K_b$, giving 2,633,913, which binds against 632,456 (medium) and 1,516,575 (low).
A hedge that looks almost perfect in the medium scenario is charged 4.2 times as much once correlations are stressed.

## Pitfalls

- Computing non-CTP CS01 against the underlying pool, or CTP CS01 against the tranche: MAR21.10 and MAR21.11 say the opposite.
- Netting bond and CDS of one issuer as one risk factor; they are distinct (FAQ3 to MAR21.9), at 99.9% (99% in the CTP).
- Using the index buckets for an index that fails MAR21.31, or for a CTP index (no buckets 17 and 18 in the CTP, FAQ1 to MAR21.58).
- Expecting longs and shorts in bucket 16 or 25 to offset; they add in absolute value.
- Correlating non-CTP buckets, or folding bucket 25 inside the square root (MAR21.70, MAR21.71).
- Treating two tranches of one deal as one name (FAQ1 to MAR21.68).
- Rating by the best of several ratings instead of the second-best rule of FAQ1 to MAR21.51.
- Leaving issuers unmapped: a missing sector code sends the issuer to bucket 16 at 12% with no offsets, so data quality is capital.
- Floor spreads at zero in delta; only curvature has a floor option (FAQ4 to MAR21.9).

### Supervisory evidence

The EBA's market risk benchmarking collects SbM sensitivities, including CSR, and reports that minor inconsistencies at bank and instrument level remained after the 2023 exercise, that SbM validation portfolios were added in 2024, and that the 2025 SbM own funds figures had an 8% interquartile dispersion (EBA/REP/2026/11, paragraphs 38, 39 and 184).

### Jurisdictional differences that change CSR numbers

| Jurisdiction | Text | Difference from MAR21 |
| :--- | :--- | :--- |
| EU | CRR Articles 325ah to 325am as amended by Regulation (EU) 2024/1623, points (171) to (175) | Credit quality follows the credit-risk standardised approach (credit quality steps 1 to 3 and 4 to 6 for non-securitisations, steps 1 to 10 and 11 to 17 for the CTP, and the external ratings-based approach for non-CTP securitisations); covered bonds are named in the financials sector; an unrated covered bond may go to bucket 4 when its issuer has step 1 to 3; the non-securitisation grid has 20 buckets, with $\gamma^{\text{rating}}$ rules for buckets 18, 19 and 20. |
| UK | PRA Market Risk: Advanced Standardised Approach (CRR) Articles 325ah to 325ao, in force 1 January 2027 | Bucket 1 includes the UK central government and the Bank of England at 0.5% whatever the rating; bucket 8 is split into covered bonds rated AA- or higher (1.5%) and other IG covered bonds (2.5%); GSE mortgage-backed securities are written into bucket 2; ratings are by a nominated ECAI with internal-rating mapping for IRB firms. |
| US | Proposed section __.209(b)(2) to (4), 91 FR 15043 to 15044 and 15219 to 15227 | No external ratings (Dodd-Frank section 939A): buckets use investment grade, speculative grade and sub-speculative grade; 20 non-securitisation buckets with other sector in 18 and indices in 19 and 20; speculative-grade sovereigns at 3% instead of 2%; a separate sub-speculative sovereign bucket at 7% (16% in the CTP); real estate added to financials and GSE debt and public sector entities to bucket 2. |

## Interview questions

> [!question]- frtb-csr-three-classes | What are the three CSR risk classes and what is the sensitivity in each?
> Non-securitisation: issuer bond and CDS spread curves (MAR21.9).
> Securitisation outside the CTP: the tranche spread, not the pool (MAR21.10).
> CTP: the spreads of the underlying names (MAR21.11).
> Each has its own buckets, weights and correlations, and they are separate risk classes in the SbM sum.

> [!question]- frtb-csr-ns-buckets | How are non-securitisation CSR buckets defined?
> By credit quality (IG or HY and NR) and sector: buckets 1 to 7 IG sectors, 8 covered bonds, 9 to 15 the same sectors for HY and NR, 16 other sector, 17 IG indices and 18 HY indices (MAR21.51).
> An issuer belongs to one bucket only, and an unclassifiable issuer goes to 16 (MAR21.52).

> [!question]- frtb-csr-ns-weights | Quote the non-securitisation CSR weights for IG and HY financials and for sovereigns.
> IG financials 5.0% and HY financials 12.0%; IG sovereigns 0.5% and HY sovereigns 2.0% (Table 4, MAR21.53).
> Other sector is 12.0%, IG indices 1.5%, HY indices 5.0%, and covered bonds 2.5% or optionally 1.5% if rated AA- or higher (footnote 17).

> [!question]- frtb-csr-rho-decomposition | Write the CSR non-securitisation within-bucket correlation and compute a 5y bond of one issuer against a 10y CDS of another.
> $\rho = \rho^{\text{name}}\rho^{\text{tenor}}\rho^{\text{basis}}$ with 35%, 65% and 99.9% for buckets 1 to 15 (MAR21.54).
> Different name, tenor and curve: $35\% \times 65\% \times 99.9\% = 22.72725\%$, footnote 18's Apple and Google example.
> For buckets 17 and 18 the name factor is 80% (MAR21.55).

> [!question]- frtb-csr-basis-package | What does a bond-CDS basis package cost in CSR delta, and why is the CTP worse?
> $|WS|\sqrt{2(1 - \rho^{\text{basis}})}$: with 99.9% that is 4.47% of a leg in the medium scenario, 0 in the high scenario.
> The CTP uses 99% (MAR21.60), so the same package costs $\sqrt{10}$ times more per unit of weighted sensitivity, before the higher CTP weight.
> In the note a 10,000 per bp package costs 134,164 as a non-securitisation and 707,107 in the CTP.

> [!question]- frtb-csr-gamma | How is the across-bucket correlation for non-securitisation CSR built?
> $\gamma = \gamma^{\text{rating}}\gamma^{\text{sector}}$ (MAR21.57).
> $\gamma^{\text{rating}}$ is 50% when both buckets are in 1 to 15 with different rating categories, 1 otherwise; $\gamma^{\text{sector}}$ is 1 for the same sector and Table 5 otherwise.
> IG financials against HY technology is $50\% \times 20\% = 10\%$.

> [!question]- frtb-csr-bucket16 | How is the other sector bucket aggregated, and why does it matter?
> $K_{16} = \sum_k |WS_k|$, with no correlations (MAR21.56), and $\gamma = 0$ with every other bucket (Table 5).
> A long bond and a short CDS on unclassified names add rather than offset: in the note 5,000 and 3,000 per bp give $K_{16} = 9{,}600{,}000$.
> Missing sector data is therefore a direct capital cost.

> [!question]- frtb-csr-index-buckets | When can a credit index position use buckets 17 or 18?
> Only if the index meets MAR21.31: listed and widely recognised, at least 20 constituents, none above 25%, the largest 10% below 60% of the index and total market capitalisation of at least USD 40 billion.
> An index that fails those conditions must be looked through (MAR21.34).
> An index that meets them still goes to one sector bucket, as a single name, if more than 75% of it by weight maps there; only otherwise does it go to bucket 17 (at least 75% investment grade) or 18 (MAR21.33).
> Index names correlate at 80% within the bucket and the two index buckets at 75%.

> [!question]- frtb-csr-ctp | How does the CTP differ from non-securitisation CSR?
> Same sector grid without the index buckets (MAR21.58), higher weights (Table 6, for example 8% for IG financials and 16% for HY financials), $\rho^{\text{basis}}$ of 99% instead of 99.9% (MAR21.60) and the same $\gamma$ (MAR21.61).
> An index CTP instrument goes to one sector bucket if at least 75% of its constituents share it, and to bucket 16 otherwise (FAQ1 to MAR21.58).

> [!question]- frtb-csr-nonctp-weights | How are non-CTP securitisation weights built?
> Senior IG buckets 1 to 8 come from Table 8 (0.8% to 2.0%); non-senior IG multiplies by 1.25 and HY and NR by 1.75 (MAR21.65, MAR21.66); bucket 25 is 3.5% (MAR21.67).
> RMBS prime is 0.9% senior, 1.125% non-senior and 1.575% HY.

> [!question]- frtb-csr-nonctp-correlations | What correlations apply to non-CTP securitisations?
> Within a bucket $40\%$ between different tranches, $80\%$ between tenors and $99.9\%$ between curves (MAR21.68), with no issuer factor, so two tranches of one deal correlate at 40% (FAQ1 to MAR21.68).
> Across buckets 1 to 24, $\gamma = 0$ (MAR21.70), and bucket 25 is added outside the square root with no diversification (MAR21.71).

> [!question]- frtb-csr-alt-spec | Construct a CSR book that triggers the alternative S_b specification.
> Hold several long IG names in one sector bucket and several bought-protection HY names in the matching HY bucket.
> With four names a side at $\pm 1{,}000{,}000$ each, $|S_b| = 4{,}000{,}000 > K_b$, and the high-scenario argument $2K_b^2 - 2 \times 62.5\% S_b^2$ is $-1.5 \times 10^{12}$.
> Clipping $S_b$ to $\pm K_b$ gives 2,633,913, which binds against 632,456 in the medium scenario.

> [!question]- frtb-csr-psd | Is the CSR across-bucket correlation matrix positive semidefinite?
> No.
> Over all 18 non-securitisation buckets the minimum eigenvalue is -0.22029 in the medium scenario and -0.525362 in the high scenario; only the low scenario (0.084783) is valid.
> The alternative $S_b$ specification and the engine's floor flag exist because of this.

> [!question]- frtb-csr-ratings | An issuer has three ratings mapping to 5%, 5% and 12% weights. Which applies?
> Take the two ratings with the lowest weights and apply the higher of those: 5% (FAQ1 to MAR21.51, following CRE21.10 and CRE21.11).
> With two ratings mapping to different weights, the higher weight applies.

> [!question]- frtb-csr-gse | Where do Fannie Mae and Freddie Mac MBS sit for CSR?
> Non-tranched GSE MBS go to bucket 2 at 1.0% (FAQ2 to MAR21.51); for default risk their LGD is 75% unless they qualify as covered bonds.
> The UK writes this into its Table 4 rule, and the US proposal puts GSE debt and public sector entities in bucket 2.

> [!question]- frtb-csr-us-ratings | Why does the US proposal define CSR buckets differently?
> Section 939A of the Dodd-Frank Act removes references to credit ratings from federal regulation, so the proposal uses investment grade, speculative grade and sub-speculative grade definitions instead of ratings.
> It adds a sub-speculative sovereign bucket at 7% (16% in the CTP), raises speculative-grade sovereigns to 3% and moves other sector to bucket 18 with the indices in 19 and 20.

> [!question]- frtb-csr-covered-bonds | How are covered bonds treated in Basel, the UK and the EU?
> Basel: bucket 8 at 2.5%, or 1.5% at the bank's discretion if rated AA- or higher (MAR21.53 footnote 17).
> UK: bucket 8 has two rows, 1.5% for AA- or higher and 2.5% for other IG covered bonds.
> EU: covered bonds are named in the financials sector bucket, and an unrated covered bond may go to bucket 4 when the issuing institution has credit quality step 1 to 3 (Regulation (EU) 2024/1623).

## Further reading

- Basel Committee on Banking Supervision, Basel Framework, MAR21 (version effective 1 January 2023, last updated 23 March 2026), paragraphs 21.9 to 21.11, 21.31 to 21.34 and 21.51 to 21.71, bis.org.
- Basel Committee on Banking Supervision, *Minimum capital requirements for market risk*, January 2019 (d457).
- Regulation (EU) 2024/1623 amending Regulation (EU) No 575/2013, points (171) to (175).
- PRA Rulebook, Market Risk: Advanced Standardised Approach (CRR) Part, version in force 1 January 2027.
- Federal Register 91 FR 14952 (27 March 2026), proposed section __.209 and the supplementary information on credit spread buckets.
- EBA, *Results from the 2025 market risk benchmarking exercise, Part 1 IMA*, EBA/REP/2026/11, June 2026.

## In this repo and The-Distinguished-Engineer

- [FRTB: Sensitivities-Based Method - Delta](../17-Regulatory-Capital-Basel-and-FRTB/07-FRTB-Sensitivities-Based-Method-Delta.md) - the overview layer.
- [GIRR Delta in Full](05-GIRR-Delta-in-Full.md) - the same aggregation for rates, and the sovereign-curve rule that sends yield sensitivities to both GIRR and CSR.
- [Sensitivity Definitions and CRIF](04-Sensitivity-Definitions-and-CRIF.md) - the CS01 definition.
- [FRTB Engine Capstone](28-FRTB-Engine-Capstone.md) - the non-PSD findings across risk classes.
- [code/frtb_06_csr_delta.py](code/frtb_06_csr_delta.py) - every number in this note; [code/frtb_engine/sa/params.py](code/frtb_engine/sa/params.py) - the CSR tables.
