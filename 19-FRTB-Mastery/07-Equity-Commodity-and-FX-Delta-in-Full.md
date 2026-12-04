---
type: concept
track: [quant-risk, quant-dev, quant-trader]
tier: advanced
status: solid
prereqs: [frtb-sensitivities-based-method-delta, sensitivity-definitions-and-crif, girr-delta-in-full]
est_hours: 6
sources: [Basel Framework MAR21 Standardised approach sensitivities-based method (version effective 1 January 2023 last updated 23 March 2026) read on bis.org 4 December 2026 https://www.bis.org/committees/bcbs/basel-framework/standard/mar/21/inforce/2023-01-01/published/2026-03-23, Regulation (EU) 2024/1623 (CRR3) amending Regulation (EU) No 575/2013 point (176) on Article 325as, PRA Rulebook Market Risk Advanced Standardised Approach (CRR) Part Articles 325ap to 325aw in force 1 January 2027, PRA Rulebook Market Risk Internal Model Approach (CRR) Part Article 325bd(8) and (9), Federal Register 91 FR 14952 (27 March 2026) joint proposal on regulatory capital section __.209(b)(5) to (7), EBA Report Results from the 2025 Market Risk Benchmarking Exercise Part 1 IMA EBA/REP/2026/11 (June 2026)]
---

# Equity, Commodity and FX Delta in Full

## TL;DR

- Equity has two delta risk factors per issuer, spot and repo; 13 buckets by market capitalisation (USD 2 billion), economy (advanced or emerging) and sector, plus other sector (11) and two index buckets (12, 13); spot weights from 15% to 70% and repo weights one hundredth of spot (MAR21.72 to MAR21.77).
- Equity correlations: 99.9% between spot and repo of one issuer, 15% to 25% between large-cap names, 7.5% and 12.5% between small caps, 80% inside the index buckets, and across buckets 15%, 45%, 75% or 0% (MAR21.78 to MAR21.80).
- Commodity has 11 buckets with weights from 20% (precious metals) to 80% (freight); within a bucket $\rho = \rho^{\text{cty}} \times 99\%^{\text{tenor}} \times 99.9\%^{\text{location}}$ and across buckets 20%, or 0% with "other" (MAR21.82 to MAR21.85).
- FX has one bucket per currency against the reporting currency, a single 15% weight divided by $\sqrt 2$ for the specified pairs and their first-order crosses, and $\gamma = 60\%$ (MAR21.86 to MAR21.89).
- The reporting currency is a capital decision: the same self-financed FX book costs 3,430,089 for a USD bank, 3,190,563 for a EUR bank and 4,820,114 for a DKK bank, because no pair against DKK is specified.
- The equity $\gamma$ matrix is not positive semidefinite in the high scenario (minimum eigenvalue -0.230874), and a book with one name per bucket gets zero high-scenario equity delta because clipping $S_b$ to $K_b$ changes nothing.

## Learning objectives

- Assign an equity, equity index, commodity or FX position to its risk factors and bucket, including market capitalisation, economy, sector, delivery location and the reporting currency.
- Quote every equity, commodity and FX delta weight and correlation of MAR21.72 to MAR21.89.
- Compute $K_b$ and the risk class charge by hand for each of the three classes under the three correlation scenarios.
- Quantify how the reporting currency and the specified-pair election change FX delta capital.
- State the EU, UK and US differences that change these numbers.

## Core concepts

### Equity risk factors and buckets (MAR21.12, MAR21.72 to MAR21.76)

Delta risk factors are every equity spot price and every equity repo rate (MAR21.12(1)); vega and curvature apply to spot only.
The spot sensitivity is the value change for a 1% relative move divided by 0.01 (MAR21.21) and the repo sensitivity the value change for a 1 basis point parallel shift of the repo term structure divided by 0.0001 (MAR21.22).

| Bucket | Market cap | Economy | Sector | Spot weight | Repo weight |
| ---: | :--- | :--- | :--- | ---: | ---: |
| 1 | Large | Emerging | Consumer goods and services, transportation and storage, administrative and support, healthcare, utilities | 55% | 0.55% |
| 2 | Large | Emerging | Telecommunications, industrials | 60% | 0.60% |
| 3 | Large | Emerging | Basic materials, energy, agriculture, manufacturing, mining and quarrying | 45% | 0.45% |
| 4 | Large | Emerging | Financials, real estate, technology | 55% | 0.55% |
| 5 | Large | Advanced | As bucket 1 | 30% | 0.30% |
| 6 | Large | Advanced | As bucket 2 | 35% | 0.35% |
| 7 | Large | Advanced | As bucket 3 | 40% | 0.40% |
| 8 | Large | Advanced | As bucket 4 | 50% | 0.50% |
| 9 | Small | Emerging | All sectors of buckets 1 to 4 | 70% | 0.70% |
| 10 | Small | Advanced | All sectors of buckets 5 to 8 | 50% | 0.50% |
| 11 | Other sector | | | 70% | 0.70% |
| 12 | Large-cap advanced-economy indices (non-sector specific) | | | 15% | 0.15% |
| 13 | Other equity indices (non-sector specific) | | | 25% | 0.25% |

- Large cap means a market capitalisation of at least USD 2 billion (MAR21.74), measured for one listed legal entity, or its group if it is the listed parent, across all stock markets; related listed entities may never be added up (MAR21.73).
- The advanced economies are Canada, the United States, Mexico, the euro area, the United Kingdom, Norway, Sweden, Denmark, Switzerland, Japan, Australia, New Zealand, Singapore and Hong Kong SAR (MAR21.75).
- A multinational or multi-sector issuer goes to the bucket of its most material region and sector (MAR21.76 and FAQ1 to MAR21.75), and all issuers of one industry go to the same sector.
- An index that meets MAR21.31 may be one risk factor in bucket 12 or 13, or in a sector bucket if more than 75% of it maps there (MAR21.33).

### Equity correlations (MAR21.78 to MAR21.80)

| Pair | $\rho_{kl}$ |
| :--- | :--- |
| Spot against repo of the same issuer | 99.9% |
| Two spots, or two repos, of different issuers: buckets 1 to 4 | 15% |
| Buckets 5 to 8 | 25% |
| Bucket 9 | 7.5% |
| Bucket 10 | 12.5% |
| Buckets 12 and 13 | 80% |
| Spot of one issuer against repo of another | the value above $\times$ 99.9% |

Bucket 11 has no correlations: $K_b = \sum_k |WS_k|$ (MAR21.79).
Across buckets: 15% if both are in 1 to 10, 0% if either is 11, 75% between 12 and 13, and 45% otherwise, which covers every single-name bucket against an index bucket (MAR21.80).

### Commodity buckets and correlations (MAR21.13, MAR21.81 to MAR21.85)

A commodity delta risk factor is a commodity price by delivery location and tenor: 0, 0.25, 0.5, 1, 2, 3, 5, 10, 15, 20 or 30 years (MAR21.13(1)).
Spot positions go to the 0-year tenor and futures and forwards to their contract tenor (FAQ2 to MAR21.13); for electricity the risk factor may be the forward price.

| Bucket | Name | Weight | $\rho^{\text{cty}}$ |
| ---: | :--- | ---: | ---: |
| 1 | Energy - solid combustibles | 30% | 55% |
| 2 | Energy - liquid combustibles | 35% | 95% |
| 3 | Energy - electricity and carbon trading | 60% | 40% |
| 4 | Freight | 80% | 80% |
| 5 | Metals - non-precious | 40% | 60% |
| 6 | Gaseous combustibles | 45% | 65% |
| 7 | Precious metals (including gold) | 20% | 55% |
| 8 | Grains and oilseed | 35% | 45% |
| 9 | Livestock and dairy | 25% | 15% |
| 10 | Softs and other agriculturals | 35% | 40% |
| 11 | Other commodity | 50% | 15% |

$$
\rho_{kl} = \rho_{kl}^{\text{cty}} \cdot \rho_{kl}^{\text{tenor}} \cdot \rho_{kl}^{\text{basis}}
$$

with $\rho^{\text{cty}} = 1$ for the same commodity and Table 12 otherwise, $\rho^{\text{tenor}} = 99\%$ between different tenors and $\rho^{\text{basis}} = 99.9\%$ between different delivery locations (MAR21.83).
Footnote 21's example, Brent one-year Le Havre against WTI five-year Oklahoma, is $95\% \times 99\% \times 99.9\% = 93.95595\%$.

- Two commodities are distinct if the market treats two contracts as distinct when they differ only in the commodity delivered; WTI and Brent typically are (MAR21.83(1)(a)).
- Each electricity delivery interval specified in a contract (peak, off-peak) and each production region is a distinct electricity commodity; each freight type and route, and each delivery week, is a distinct freight commodity (MAR21.84).
- A contract deliverable in five ports has the same location as another only if that one is deliverable in the same five ports (footnote 6).
- A swap on a commodity spread has two delta risk factors, one per leg (FAQ1 to MAR21.83).

Across buckets $\gamma = 20\%$ between buckets 1 to 10 and 0% with bucket 11 (MAR21.85).
Unlike equity and CSR, bucket 11 still uses the correlation formula inside the bucket; only its $\gamma$ is zero.

### FX (MAR21.14, MAR21.86 to MAR21.89)

The FX delta risk factors are the exchange rates between each currency an instrument references and the reporting currency (MAR21.14(1)(a)).
A USD/JPY forward of a CAD-reporting bank has two factors, USD/CAD and JPY/CAD (footnote 7).
Onshore and offshore, and deliverable and non-deliverable, variants of a currency are one risk factor (MAR21.14(4) and FAQ2 to MAR21.14).

- Each currency against the reporting currency is a bucket with one risk factor and one net sensitivity (MAR21.86), so $K_b = |WS_b|$ and $S_b = WS_b$.
- The weight is 15% (MAR21.87), divided by $\sqrt 2$ at the bank's discretion for the specified pairs, USD against EUR, JPY, GBP, AUD, CAD, CHF, MXN, CNY, NZD, RUB, HKD, SGD, TRY, KRW, SEK, ZAR, INR, NOK and BRL, and for first-order crosses of those pairs such as EUR/AUD (MAR21.88, footnotes 22 and 23).
- Across buckets $\gamma = 60\%$ (MAR21.89), so the charge is $\sqrt{(1 - \gamma)\sum_b WS_b^2 + \gamma(\sum_b WS_b)^2}$, an identity worth knowing: an FX book with zero net weighted sensitivity still pays $\sqrt{40\%}$ of its root-sum-square.

The reporting currency defines the risk factors, so it decides which pairs are specified and which position carries no FX risk at all.
With supervisory approval a bank may measure FX against a single base currency instead, provided it also captures the translation risk between the base and the reporting currency and converts the result at spot (MAR21.14(1)(b) to (d)); the bank must show the base currency does not inappropriately reduce capital.

### The equity $\gamma$ matrix is not positive semidefinite

In the high scenario the 13 equity buckets have $\gamma$ of 18.75% (1 to 10 among themselves), 56.25% (single name against index) and 93.75% (12 against 13), and the matrix has a minimum eigenvalue of -0.230874; the medium (0.015301) and low (0.261476) matrices are valid.
A witness: one name in each of buckets 1 to 10 with weighted sensitivity +1,000,000 and one in each index bucket with -3,000,000 gives $S^\top \Gamma S = -5.75 \times 10^{12}$ in the high scenario.
With one name per bucket $|S_b| = K_b$ already, so the alternative specification of MAR21.4(5)(b) changes nothing, the argument stays negative and the engine floors the high-scenario charge at zero and raises its `floored` flag.
The requirement survives only because MAR21.7 takes the largest scenario: 2.7839 million (low) against 1.0 million (medium).

## Worked examples

All numbers are printed and asserted by [code/frtb_07_eq_cmdty_fx_delta.py](code/frtb_07_eq_cmdty_fx_delta.py), which compares the engine with an oracle carrying its own tables and loops, with closed forms for two-factor cases, and for FX with the equicorrelation identity.
Every position is hypothetical; the reporting currency is USD unless stated.

### Example 1: an equity book with a forward, a short, an index hedge and unclassified names

| Bucket | Name | Factor | Sensitivity |
| ---: | :--- | :--- | ---: |
| 8 | MEGATECH (large-cap advanced technology) | Spot | +20,000,000 |
| 8 | MEGATECH (six-month forward) | Repo | -10,000,000 |
| 8 | BANKCO | Spot | -8,000,000 |
| 5 | UTILCO | Spot | +6,000,000 |
| 12 | US-LARGE-INDEX (future, no look-through) | Spot | -15,000,000 |
| 9 | EM-SMALLCO | Spot | +1,000,000 |
| 11 | UNCLASSIFIED-X | Spot | +2,000,000 |
| 11 | UNCLASSIFIED-Y | Spot | -1,500,000 |

The repo sensitivity of a long six-month forward is about minus spot exposure times maturity, -10,000,000 per unit of rate.
In bucket 8 the weighted sensitivities are 10,000,000 (MEGATECH spot at 50%), -50,000 (MEGATECH repo at 0.50%) and -4,000,000 (BANKCO at 50%), and

$$
K_8 = \sqrt{WS_1^2 + WS_2^2 + WS_3^2 + 2(99.9\%) WS_1 WS_2 + 2(25\%) WS_1 WS_3 + 2(25\% \times 99.9\%) WS_2 WS_3} = 9{,}752{,}097.
$$

| Bucket | $K_b$ | $S_b$ |
| ---: | ---: | ---: |
| 5 | 1,800,000 | 1,800,000 |
| 8 | 9,752,097 | 5,950,000 |
| 9 | 700,000 | 700,000 |
| 11 | 2,450,000 | 350,000 |
| 12 | 2,250,000 | -2,250,000 |

Bucket 11 is $70\% \times 3{,}500{,}000 = 2{,}450{,}000$: the long and the short add.
The charge is 9,880,671 (medium), 9,464,879 (high) and 10,279,658 (low), so the low scenario binds: the book is hedged, and lower correlation weakens the hedges.
Without the index future the requirement is 10,650,930: a 15 million index hedge saves only 371,272 because the index correlates with bucket 8 at 45%, which the low scenario cuts to 33.75%.

### Example 2: a commodity book

| Bucket | Commodity | Tenor | Location | Sensitivity |
| ---: | :--- | ---: | :--- | ---: |
| 2 | WTI | 1y | Cushing | +5,000,000 |
| 2 | WTI | 2y | Cushing | -2,000,000 |
| 2 | Brent | 1y | North Sea | -4,500,000 |
| 7 | Gold | 0 (spot) | London | +3,000,000 |
| 7 | Silver | 0 (spot) | London | -1,000,000 |
| 3 | German power, peak | 0.25y | DE | +2,000,000 |
| 3 | German power, off-peak | 0.25y | DE | -2,000,000 |
| 6 | Natural gas | 0.5y | Henry Hub | +1,500,000 |

| Bucket | $K_b$ | $S_b$ |
| ---: | ---: | ---: |
| 2 | 669,116 | -525,000 |
| 3 | 1,314,534 | 0 |
| 6 | 675,000 | 675,000 |
| 7 | 517,687 | 400,000 |

Peak and off-peak power are distinct commodities (MAR21.84(1)) at 40%, so the "hedged" power pair has $K_3 = 1{,}200{,}000 \times \sqrt{2 \times 60\%} = 1{,}314{,}534$ and is the largest bucket of the book.
The charge is 1,667,810 (medium), 1,503,018 (high) and 1,817,723 (low), and the low scenario binds.

Three two-leg spreads of 5,000,000 a leg in bucket 2 ($|WS| = 1{,}750{,}000$) isolate each correlation factor:

| Spread | $\rho$ (medium) | Medium | High | Low |
| :--- | :--- | ---: | ---: | ---: |
| WTI Cushing against WTI Houston, same tenor | 99.9% | 78,262 | 0 | 110,680 |
| WTI one-year against WTI two-year, same location | 99% | 247,487 | 0 | 350,000 |
| WTI Cushing against Brent North Sea, same tenor | $95\% \times 99.9\%$ | 558,631 | 0 | 790,024 |

All three are perfect hedges in the high scenario because each $\rho$ is above 80%.

### Example 3: one FX book, five reporting currencies

A self-financed book with net open positions, in USD equivalent: EUR +30,000,000, JPY -20,000,000, GBP +10,000,000, DKK +5,000,000, BRL -4,000,000 and USD -21,000,000.
For a USD bank the factors are EUR, JPY, GBP, DKK and BRL against USD, weighted to 3,181,981, -2,121,320, 1,060,660, 750,000 (DKK is not specified, 15%) and -424,264.
For a bank reporting in any other currency the USD position becomes a risk factor and the reporting currency's own position drops out.

| Reporting currency | Medium | High | Low | Requirement |
| :--- | ---: | ---: | ---: | ---: |
| USD | 3,192,155 | 2,934,994 | 3,430,089 | 3,430,089 |
| EUR | 3,129,963 | 3,068,167 | 3,190,563 | 3,190,563 |
| GBP | 2,925,040 | 2,369,100 | 3,391,030 | 3,391,030 |
| CHF | 2,934,357 | 2,323,710 | 3,438,208 | 3,438,208 |
| DKK | 4,129,225 | 3,296,589 | 4,820,114 | 4,820,114 |
| USD, no $\sqrt 2$ election | 4,350,000 | 3,943,032 | 4,722,023 | 4,722,023 |

- The EUR bank pays least because its largest position, EUR, carries no FX risk for it.
- The DKK bank pays most: DKK is not in footnote 22, so no pair against DKK is specified or a first-order cross, and every weight is the full 15%.
- Every requirement is bound by the low scenario: the book is long and short, so $\gamma = 45\%$ removes hedge benefit.
- A single specified pair is simple: 10,000,000 of EUR exposure for a USD bank costs $15\%/\sqrt 2 \times 10^7 = 1{,}060{,}660$.

## Pitfalls

- Summing the market capitalisations of related listed entities to reach USD 2 billion (forbidden by MAR21.73), or classifying by country of incorporation rather than the most material region (FAQ1 to MAR21.75).
- Forgetting equity repo: every forward, swap or financing trade has a repo delta, with weights one hundredth of spot and 99.9% correlation to the issuer's spot.
- Charging vega or curvature on equity repo (MAR21.12(2) and (3) exclude it).
- Expecting longs and shorts of unclassified issuers in bucket 11 to offset.
- Treating peak and off-peak power, two freight routes or two delivery weeks as one commodity; MAR21.84 makes them distinct at the bucket's $\rho^{\text{cty}}$.
- Booking a commodity spread swap as one spread factor instead of two legs (FAQ1 to MAR21.83).
- Putting spot commodity at the first forward tenor instead of the 0-year tenor.
- Creating an FX factor for the reporting currency, or two factors for onshore and offshore variants of one currency (MAR21.14(4)).
- Treating a cross pair of a USD bank, such as EUR/JPY, as one factor instead of EUR/USD and JPY/USD.
- Assuming the specified-pair list is "the G10": it includes MXN, CNY, RUB, HKD, SGD, TRY, KRW, ZAR, INR and BRL, and excludes DKK.

### Supervisory evidence

The EBA's market risk benchmarking collects SbM sensitivities and own funds requirements for hypothetical portfolios; it reports minor inconsistencies at bank and instrument level after the 2023 exercise, SbM validation portfolios from 2024 and an 8% interquartile dispersion of SbM own funds requirements in 2025 (EBA/REP/2026/11, paragraphs 38, 39 and 184).

### Jurisdictional differences that change these numbers

| Jurisdiction | Text | Difference from MAR21 |
| :--- | :--- | :--- |
| EU | Regulation (EU) 2024/1623, point (176), amending CRR Article 325as | Commodity bucket 3 is electricity only; EU ETS carbon trading is bucket 3a at 40% and non-EU ETS carbon trading bucket 3b at 60%. |
| UK | PRA Market Risk: Advanced Standardised Approach (CRR) Articles 325ap, 325as, 325at and 325av; IMA Part Article 325bd(8) and (9), in force 1 January 2027 | Large cap means a market capitalisation greater than GBP 1.60 billion; commodity bucket 3 is split into 3a electricity and 3b carbon trading, both 60% with 40% intra-bucket correlation; the FX weight of the most liquid currency pairs, any pair formed from twenty listed currencies including RUB, "shall be" divided by $\sqrt 2$. |
| US | Proposed section __.209(b)(5) to (7), 91 FR 15046 to 15048 and 15227 to 15232 | "Liquid market economy" replaces advanced economy and is reviewed annually against five criteria, with an initial list that adds Israel, South Korea, Taiwan, Chile and Malaysia; twelve commodity buckets with carbon trading separate from electricity and a commodity index bucket; the FX reduction applies to any pair formed from nineteen listed currencies, which omits RUB. |

## Interview questions

> [!question]- frtb-eq-risk-factors | What are the equity delta risk factors, and which measures apply to each?
> Every equity spot price and every equity repo rate (MAR21.12(1)).
> Spot carries delta, vega and curvature; repo carries delta only (MAR21.12(2) and (3)).
> Repo weights are one hundredth of the spot weights of the same bucket (MAR21.77).

> [!question]- frtb-eq-buckets | How are equity buckets defined?
> By market capitalisation (large at USD 2 billion or more), economy (advanced or emerging) and sector: buckets 1 to 4 large emerging, 5 to 8 large advanced, 9 small emerging, 10 small advanced, 11 other sector, 12 large-cap advanced indices and 13 other indices (MAR21.72, MAR21.74).
> Multinational issuers go to their most material region and sector (MAR21.76).

> [!question]- frtb-eq-weights | Quote three equity spot weights and explain the pattern.
> 30% for large-cap advanced consumer and utilities (bucket 5), 50% for large-cap advanced financials and technology (bucket 8), 70% for small-cap emerging and for other sector (9 and 11), 15% for large-cap advanced indices (12).
> Weights rise for emerging markets, small caps and unclassified names, and fall for diversified indices.

> [!question]- frtb-eq-rho | Give the equity within-bucket correlations.
> 99.9% between spot and repo of one issuer; between different issuers 15% (buckets 1 to 4), 25% (5 to 8), 7.5% (9), 12.5% (10) and 80% (12, 13), the same for two repos, and times 99.9% for spot against repo of different issuers (MAR21.78).
> Bucket 11 has no correlations and sums absolute weighted sensitivities (MAR21.79).

> [!question]- frtb-eq-gamma | What is the equity across-bucket correlation?
> 15% between buckets 1 to 10, 0% with bucket 11, 75% between 12 and 13, and 45% otherwise, for example any single-name bucket against an index bucket (MAR21.80).
> The high-scenario version of this matrix is not positive semidefinite.

> [!question]- frtb-eq-index-hedge | Why does a large index future hedge reduce equity delta so little?
> The index sits in bucket 12 and correlates with single-name buckets at only 45%, 33.75% in the low scenario.
> In the note a 15 million index short reduces the requirement from 10,650,930 to 10,279,658.
> Look-through would put the constituents into their own buckets, where the hedge works at bucket level instead.

> [!question]- frtb-eq-psd-witness | Construct an equity book whose high-scenario delta charge is zero although it has large gross risk.
> One name in each of buckets 1 to 10 at +1,000,000 weighted sensitivity and one in each index bucket at -3,000,000.
> With high-scenario $\gamma$ of 18.75%, 56.25% and 93.75% the across-bucket argument is $-5.75 \times 10^{12}$, and clipping $S_b$ to $K_b$ changes nothing because each bucket has one name, so the charge is floored at zero.
> MAR21.7 rescues the requirement through the low scenario, 2.7839 million.

> [!question]- frtb-cmdty-buckets | Quote the commodity weights for crude oil, gold, electricity and freight.
> Liquid combustibles (crude) 35%, precious metals 20%, electricity and carbon trading 60%, freight 80% (Table 11, MAR21.82).
> Other commodity is 50%.

> [!question]- frtb-cmdty-rho | Write the commodity within-bucket correlation and compute Brent one-year Le Havre against WTI five-year Oklahoma.
> $\rho = \rho^{\text{cty}}\rho^{\text{tenor}}\rho^{\text{basis}}$ with Table 12 for different commodities, 99% for different tenors and 99.9% for different delivery locations (MAR21.83).
> $95\% \times 99\% \times 99.9\% = 93.95595\%$ (footnote 21).

> [!question]- frtb-cmdty-distinct | When are two electricity contracts distinct commodities?
> When they differ in the delivery time interval specified in the contract (peak against off-peak) or in the region of production (MAR21.84(1)).
> Distinct commodities in bucket 3 correlate at only 40%, so a peak against off-peak position of 2,000,000 a leg costs 1,314,534 in the note.
> Freight is distinct by type, route and delivery week (MAR21.84(2)).

> [!question]- frtb-cmdty-spreads | How are calendar, location and inter-commodity spreads charged?
> Each leg is a risk factor and the spread charge is $|WS|\sqrt{2(1 - \rho)}$ for equal legs.
> At 1,750,000 per leg: location (99.9%) 78,262, calendar (99%) 247,487, WTI against Brent ($95\% \times 99.9\%$) 558,631 in the medium scenario, and zero in the high scenario for all three.

> [!question]- frtb-cmdty-gamma | How are commodity buckets aggregated?
> $\gamma = 20\%$ between buckets 1 to 10 and 0% if either is bucket 11 (MAR21.85).
> Unlike equity and CSR, commodity bucket 11 still uses correlations inside the bucket.

> [!question]- frtb-fx-risk-factors | What are the FX delta risk factors of a USD/JPY forward for a CAD-reporting bank?
> Two: USD/CAD and JPY/CAD (MAR21.14(1)(a), footnote 7).
> Each currency against the reporting currency is its own bucket with one factor (MAR21.86).
> Onshore and offshore, deliverable and non-deliverable variants of a currency are not distinguished (MAR21.14(4), FAQ2).

> [!question]- frtb-fx-sqrt2 | Which FX pairs may use 15% divided by the square root of 2?
> USD against EUR, JPY, GBP, AUD, CAD, CHF, MXN, CNY, NZD, RUB, HKD, SGD, TRY, KRW, SEK, ZAR, INR, NOK and BRL, and first-order crosses of those pairs such as EUR/AUD (MAR21.88, footnotes 22 and 23).
> The reduced weight is 10.607%, so 10,000,000 of EUR exposure for a USD bank costs 1,060,660 on its own.

> [!question]- frtb-fx-closed-form | Give a closed form for FX delta capital.
> Each bucket has one factor, so $K_b = |WS_b|$, and with a single $\gamma$ the charge is $\sqrt{(1 - \gamma)\sum WS_b^2 + \gamma(\sum WS_b)^2}$.
> $\gamma$ is 60%, 75% and 45% in the medium, high and low scenarios.
> A book with zero net weighted sensitivity still pays $\sqrt{1 - \gamma}$ of its root-sum-square.

> [!question]- frtb-fx-reporting-currency | How does the reporting currency change FX capital?
> It defines the risk factors: the reporting currency's own position has no FX risk, the others are measured against it, and it decides which pairs are specified.
> In the note one self-financed book costs 3,430,089 for a USD bank, 3,190,563 for a EUR bank and 4,820,114 for a DKK bank, because DKK is not on the specified list.
> A base currency alternative needs supervisory approval and must capture translation risk (MAR21.14(1)(b) to (d)).

> [!question]- frtb-eqfx-jurisdictions | Name one EU, one UK and one US difference in equity, commodity or FX delta.
> EU: EU ETS carbon trading has its own commodity bucket at 40% (Regulation (EU) 2024/1623, point (176)).
> UK: large cap is above GBP 1.60 billion, and the $\sqrt 2$ FX reduction for the most liquid pairs is written as "shall be".
> US: "liquid market economies" replace advanced economies, there is a commodity index bucket, and RUB is not on the FX list.

## Further reading

- Basel Committee on Banking Supervision, Basel Framework, MAR21 (version effective 1 January 2023, last updated 23 March 2026), paragraphs 21.12 to 21.14, 21.21 to 21.24 and 21.72 to 21.89, bis.org.
- Basel Committee on Banking Supervision, *Minimum capital requirements for market risk*, January 2019 (d457).
- Regulation (EU) 2024/1623 amending Regulation (EU) No 575/2013, point (176).
- PRA Rulebook, Market Risk: Advanced Standardised Approach (CRR) Part and Market Risk: Internal Model Approach (CRR) Part, version in force 1 January 2027.
- Federal Register 91 FR 14952 (27 March 2026), proposed section __.209 and the supplementary information on equity, commodity and FX buckets.
- EBA, *Results from the 2025 market risk benchmarking exercise, Part 1 IMA*, EBA/REP/2026/11, June 2026.

## In this repo and The-Distinguished-Engineer

- [FRTB: Sensitivities-Based Method - Delta](../17-Regulatory-Capital-Basel-and-FRTB/07-FRTB-Sensitivities-Based-Method-Delta.md) - the overview layer.
- [Sensitivity Definitions and CRIF](04-Sensitivity-Definitions-and-CRIF.md) - the 1% relative bump and the FX risk factors of a cross trade.
- [GIRR Delta in Full](05-GIRR-Delta-in-Full.md) - the same $\sqrt 2$ logic for rates and the alternative $S_b$ specification.
- [FRTB Engine Capstone](28-FRTB-Engine-Capstone.md) - the full SA total and the non-PSD findings.
- [code/frtb_07_eq_cmdty_fx_delta.py](code/frtb_07_eq_cmdty_fx_delta.py) - every number in this note; [code/frtb_engine/sa/params.py](code/frtb_engine/sa/params.py) - the tables.
