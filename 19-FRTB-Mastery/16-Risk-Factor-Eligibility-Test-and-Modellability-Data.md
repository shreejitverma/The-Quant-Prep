---
type: concept
track: [quant-risk, quant-dev]
tier: senior
status: solid
prereqs: [frtb-non-modellable-risk-factors, frtb-internal-model-approach-es, ima-expected-shortfall-and-liquidity-horizons, stressed-calibration-and-reduced-risk-factor-set]
est_hours: 6
sources: [Basel Framework MAR31 Internal models approach model requirements (version effective 1 January 2023) https://www.bis.org/committees/bcbs/basel-framework/standard/mar/31/inforce/2023-01-01/published/2020-03-27, Commission Delegated Regulation (EU) 2022/2060 of 14 June 2022 on the criteria for assessing the modellability of risk factors (OJ L 276 26.10.2022) http://publications.europa.eu/resource/celex/32022R2060, Regulation (EU) No 575/2013 consolidated version of 1 January 2025 Article 325be http://publications.europa.eu/resource/celex/02013R0575-20250101, PRA CP9/26 Basel 3.1 adjustments to the internal model approach for market risk (19 June 2026) https://www.bankofengland.co.uk/prudential-regulation/publication/2026/june/basel-3-1-adjustments-to-the-internal-model-approach-for-market-risk-consultation-paper, US agencies Regulatory Capital Rule proposed rule 91 FR 14952 (27 March 2026) https://www.govinfo.gov/content/pkg/FR-2026-03-27/html/2026-05959.htm, BCBS Basel III Monitoring Report March 2025 https://www.bis.org/publications/202503-qis-basel-iii-monitoring-report.pdf, ECB Targeted Review of Internal Models Project report (April 2021) https://www.bankingsupervision.europa.eu/ecb/pub/pdf/ssm.trim_project_report~aa49bb624c.en.pdf]
---

# Risk Factor Eligibility Test and Modellability Data

A risk factor enters the expected shortfall model only if the bank can show that the market it comes from actually trades.
This note covers the evidence test that decides it: what counts as a real price, the two counting criteria, how curves and surfaces are bucketed, what pooled vendor data changes, and the data principles that still apply after the count is passed.
The overview is [FRTB: Non-Modellable Risk Factors](../17-Regulatory-Capital-Basel-and-FRTB/11-FRTB-Non-Modellable-Risk-Factors.md).
Every number below is printed and asserted by [frtb_16_rfet_modellability.py](code/frtb_16_rfet_modellability.py), which runs on `frtb_engine.ima.rfet`.
Every observation calendar, curve and risk factor inventory is hypothetical.

## TL;DR

- A risk factor is modellable only if it passes the risk factor eligibility test (RFET) and the bank also meets the seven data principles of MAR31.26; passing the RFET is "a necessary condition", not a sufficient one (MAR31.12).
- The RFET counts real prices: own transactions, verifiable third-party transactions, committed quotes, and vendor prices backed by one of those; collateral valuations and indicative quotes do not count (MAR31.12).
- Pass with at least 24 real price observations a year and no 90-day period with fewer than four, or with at least 100 in the previous 12 months, counting at most one per day (MAR31.13).
- The 90-day condition tolerates a gap of at most 87 days between consecutive observations; the 100 rule ignores gaps entirely, so 100 observations in one season pass.
- Points on curves and surfaces are tested by bucket: the bank's own buckets with one risk factor each, or the regulatory buckets of MAR31.16 Table 1 (9, 6, 5 and 5 buckets in rows A to D).
- For randomly timed trades the 90-day condition binds before the count: with 24 expected observation days a year, 53.0% of years reach 24 but only about 20% pass.

## Learning objectives

- Decide whether a price record is a real price under MAR31.12 and which risk factors it is representative of.
- Apply both RFET criteria to a set of observation dates, including the one-per-day rule and the permitted one-month lag.
- Bucket a curve, a surface and a cube under the regulatory and the own bucketing approaches and count the resulting NMRFs.
- Explain the trade-off between RFET and the PLA test that the choice of buckets creates.
- State the vendor-data conditions and explain what pooled data does to pass rates.
- Apply the seven modellability principles of MAR31.26 after the count is passed.
- Compare the Basel test with the EU regulation, the PRA's 2026 proposal and the US 2026 proposal.

## Core concepts

### Where the test sits

MAR31.12: a bank "must determine which risk factors within its trading desks that have received approval to use the internal models approach ... are eligible to be included in the bank's internal expected shortfall (ES) model".
The decision has two stages.

1. The RFET (MAR31.12 to MAR31.22): "identification of a sufficient number of real prices that are representative of the risk factor".
2. The modellability principles (MAR31.23 to MAR31.26): the data used to calibrate the model must be appropriate; where they are not, the supervisor "may choose to deem the data unsuitable" and the factor "must be excluded from the ES model and subject to capital requirements as an NMRF" (MAR31.23).

A factor that fails either stage is a non-modellable risk factor and is capitalised by a stress scenario, covered in [NMRF Stress Scenario Capital](17-NMRF-Stress-Scenario-Capital.md).
The test applies only to desks with model approval; a desk on the standardised approach has no RFET.

### What a real price is (MAR31.12)

A price is real if it meets at least one of four criteria.

1. "It is a price at which the institution has conducted a transaction."
2. "It is a verifiable price for an actual transaction between other arms-length parties."
3. It comes from "a committed quote made by (i) the bank itself or (ii) another party", which "must be collected and verified through a third-party vendor, a trading platform or an exchange".
4. It is obtained from a third-party vendor, where the transaction or committed quote "has been processed through the vendor", or the vendor "agrees to provide evidence of the transaction or committed quote to supervisors upon request", or the price meets one of the first three criteria.

Two exclusions and two clarifications complete the definition.

- "Collateral reconciliations or valuations cannot be considered real prices" (MAR31.12).
- An indicative quote is not committed, so it meets none of the criteria; FAQ1 defines a committed quote as "a price from an arm's length provider at which the provider of the quote must buy or sell the financial instrument".
- Size matters: FAQ2 accepts "orderly transactions and eligible committed quotes with a non-negligible volume, as compared to usual transaction sizes for the bank, reflective of normal market conditions".
- One price can serve several factors: "Any real price that is observed for a transaction should be counted as an observation for all of the risk factors for which it is representative" (MAR31.13).

Representativeness is defined by extraction: a real price is representative of a risk factor "where the bank is able to extract the value of the risk factor from the value of the real price", under documented mapping policies (MAR31.15).
A corporate bond trade can therefore support both the issuer's credit spread and, in principle, the interest rate curve it is priced off.

### The two criteria (MAR31.13)

A risk factor passes if either holds, assessed "on a quarterly basis".

1. "At least 24 real price observations per year (measured over the period used to calibrate the current ES model, with no more than one real price observation per day to be included in this count)", and "over the previous 12 months there must be no 90-day period in which fewer than four real price observations are identified".
   This criterion "must be monitored on a monthly basis".
2. "At least 100 real price observations over the previous 12 months", again one per day.

Some arithmetic makes the criteria concrete.

- 24 a year is one observation every 15.2 days; 100 a year is one every 3.65 days, or 40% of 250 business days.
- 365 days hold four disjoint 90-day periods, so the 90-day condition alone needs at least 16 observations; 16 placed in quarterly fours meet it, but fail the count of 24.
- The longest gap between two consecutive observations that the first criterion tolerates is 87 days: a 90-day period that begins on the first empty day then has four days left after the gap, and each of them must carry an observation; a gap of 88 days leaves a 90-day period with three.
- The same logic applies at the start of the window: a factor first observed on day 87 of the 12 months (counting from 0) fails, because the first 90 days hold at most three observations.
- The second criterion has no spacing condition: 100 observations on 100 consecutive days pass, whatever happens in the other 265.

Footnote 2 allows for late data: when observations arrive with a lag, "the period used for the RFET may differ from the period used to calibrate the current ES model", by no more than one month.
FAQ1 confirms the one-month limit applies to internal data too.
FAQ2 covers benchmark reform: for a new benchmark rate the bank may count observations of the old rate from before its discontinuation together with those of the new rate, until one year after the discontinuation.
Footnote 3 allows a decomposition that matters in practice: a bank "may add modellable risk factors, and replace non-modellable risk factors by a basis between these additional modellable risk factors and these non-modellable risk factors", and that basis is then the NMRF.

### Vendor data (MAR31.14)

A bank may count real prices "based on information collected from a third-party vendor provided all of the following criteria are met".

1. The vendor communicates "the number of corresponding real prices observed and the dates at which they have been observed".
2. The vendor provides, "individually, a minimum necessary set of identifier information to enable banks to map real prices observed to risk factors".
3. The vendor "is subject to an audit regarding the validity of its pricing information", with results available to the supervisor and to banks; if the audit is unsatisfactory the supervisor may stop the bank using that vendor's data.

The bank does not need to see the price itself, only that it existed, when, and on what.
That is what makes pooling possible: contributors' trades are counted without disclosing terms to competitors.
Calibration data is a separate matter, because "the data used for calibration of the model does not need to be the same data used to pass the RFET" (MAR31.22).

Providers document their pools; the claims below are theirs, cited in [FRTB technology, data and vendors](24-FRTB-Technology-Data-and-Vendors.md).

| Offering | What the provider documents |
| :--- | :--- |
| S&P Global Market Intelligence FRTB modellability service | Pools trades and committed quotes from sources including OSTTRA, Totem, electronic platforms and exchanges, with mapping, bucketing and RFET analytics. [Product factsheet, 2023](https://cdn.ihsmarkit.com/www/pdf/0523/FRTB-Modellability-service.pdf) |
| ICE Data Services RPO and RFET service | Observation-level data from public, third-party and proprietary sources, with trade or quote metadata. [Submission to US agencies, 18 January 2024](https://www.federalreserve.gov/SECRS/2024/January/20240122/R-1813/R-1813_011824_157220_368371330167_1.pdf) |
| Bloomberg FRTB data solution | Trade and committed-quote RFET data alongside pricing and reference data. [Product documentation, accessed 4 December 2026](https://professional.bloomberg.com/solutions/regulation/frtb/) |

Why pooling matters follows from the arithmetic of a single dealer's flow.
Suppose each calendar day independently has an observation, with a given expected number of observation days a year; the count is then binomial, and the script simulates 4,000 years per rate to add the 90-day condition.

| Expected observation days a year | P(count at least 24), exact | Passes the RFET | Passes with a count of 16 |
| ---: | ---: | ---: | ---: |
| 12 | 0.1% | about 0% | about 0% |
| 24 | 53.0% | about 20% | about 21% |
| 36 | 98.9% | about 77% | about 77% |
| 48 | 100.0% | about 96% | about 96% |
| 60 | 100.0% | about 100% | about 100% |

Three readings follow.
A dealer that sees one trade a month in a name cannot pass on its own data; five such dealers pooling trades on different days reach 60 expected days and pass almost surely.
For irregular trading the 90-day condition is the binding one: at 36 expected days nearly every year reaches 24, yet about a quarter of years still fail on a quiet quarter.
And lowering the count from 24 to 16 changes little for irregular flow, because the count was not what failed.

### Bucketing curves and surfaces (MAR31.16 to MAR31.19)

Where a risk factor is "a point on a curve or a surface (and other higher dimensional objects such as cubes)", real prices are counted per bucket, and the bank chooses between two approaches.

- The own bucketing approach: "each bucket must include only one risk factor", all of which must be risk factors of the risk-theoretical P&L used in the PLA test, and "the buckets must be non-overlapping".
- The regulatory bucketing approach: the standard buckets of Table 1.

| Row | Used for | Buckets | Edges |
| :--- | :--- | ---: | :--- |
| A | Interest rate, FX and commodity factors with one maturity dimension, in years | 9 | 0, 0.75, 1.5, 4, 7, 12, 18, 25, 35 |
| B | The same classes with several maturity dimensions, per dimension | 6 | 0, 0.75, 4, 10, 18, 30 |
| C | Credit spread and equity maturities; expiry of implied volatilities | 5 | 0, 1.5, 3.5, 7.5, 15 |
| D | Strike dimension as option delta | 5 | 0, 0.05, 0.3, 0.7, 0.95 |

Buckets are closed on the left; the last bucket of rows A to C is open-ended, while row D ends below a delta of 1.00 (the EU text closes it at $\delta \le 1$).
Implied volatilities other than swaptions use rows C and D, so a volatility surface has $5 \times 5 = 25$ buckets.
Swaption volatilities use rows B, C and D, so a cube has $6 \times 5 \times 5 = 150$.
Keeping every bucket modellable needs at least $24 \times 25 = 600$ and $24 \times 150 = 3{,}600$ bucket-observation-days a year.

Two rules make the regulatory buckets generous.
MAR31.17: "Banks may count all real price observations allocated to a bucket to assess whether it passes the RFET for any risk factors that belong to the bucket", so a 4.6-year and a 6.9-year trade both support the 5-year and the 7-year points in row C.
MAR31.18: observations of maturing instruments normally stay in the bucket they were first allocated to, and may be moved to the adjacent shorter bucket when the bank no longer models the longer one; either way "a real price observation may only be counted in a single maturity bucket".
The further limit that a price may be reallocated only once is EU text (Delegated Regulation 2022/2060, Article 5(5)(c)), not Basel.

Footnote 5 states the trade-off that drives the choice: "The use of more granular buckets may facilitate a trading desk's success in meeting the requirements of the PLA test, but additional granularity may challenge a bank's ability to source a sufficient number of real observed prices per bucket to satisfy the RFET."
Because the own buckets must be the RTPL risk factors, the bank cannot use fine factors for PLA and coarse buckets for RFET at once.

Parametric curves get no shortcut: if the risk factors are the parameters of a fitted function, "the RFET must be passed at the level of the market data used to calibrate the function's parameters" (MAR31.19).

### Systematic and idiosyncratic factors (MAR31.20, MAR31.21)

A bank may model credit and equity through systematic factors "designed to capture market-wide movements for a given economy, region or sector".
Real prices of "market indices or instruments of individual issuers may be considered representative for a systematic risk factor as long as they share the same attributes".
The idiosyncratic risk of a specific issuer "would be a non-modellable risk factor (NMRF) unless there are sufficient real price observations of that issuer".
This is the main structural lever on NMRF counts: a sector spread curve passes easily on pooled issuer trades, while each issuer's residual spread is tested on that issuer's trades alone and, when it fails, lands in the zero-correlation idiosyncratic term of the NMRF aggregation.

### After the count: the seven principles (MAR31.25, MAR31.26)

MAR31.25: "Banks must not rely solely on the number of observations of real prices to determine whether a risk factor is modellable."

| Principle | Requirement (MAR31.26) |
| ---: | :--- |
| 1 | Combinations of modellable factors are generally modellable; interpolation must be consistent with PLA mappings; extrapolation needs supervisory approval, a "reasonable distance" and more than one modellable factor. |
| 2 | The data must capture both general market risk and idiosyncratic risk; otherwise an NMRF charge applies to what is missing. |
| 3 | The data must reflect volatility and correlation and must not understate volatility, for example through averaging or proxies. |
| 4 | The data must reflect prices observed or quoted in the market, with periodic reconciliation of risk prices to front office and back office prices. |
| 5 | Data updated "at a minimum on a monthly basis, but preferably daily"; regression parameters re-estimated generally at least every two weeks. |
| 6 | Stress-period data for $ES_{R,S}$ must reflect that period, or the factor leaves the reduced set. |
| 7 | Proxies must be limited and similar in region, quality and type; multifactor betas must be empirical, and judgment-based coefficients "generally should be considered as NMRFs". |

Principle one contains a trap for interpolated points: a factor derived from modellable factors "that are mapped to distinct buckets of a given curve/surface is modellable only if this risk factor also passes the RFET".
Interpolating across two passing buckets does not make the bucket in between pass.

MAR31.24 adds a systemic valve: in a widespread loss of trading activity a supervisor may treat as modellable a factor that no longer passes, but "such a response should not facilitate a decrease in capital requirements" and is reserved for "the most extraordinary, systemic circumstances".

### Jurisdictional differences

| Item | Basel (MAR31) | EU (Delegated Regulation 2022/2060) | PRA CP9/26 proposal (June 2026) | US proposal (March 2026) |
| :--- | :--- | :--- | :--- | :--- |
| Term | Real price | Verifiable price | Verifiable price | Real price |
| Count | 24 with four per 90 days, or 100 | The same, on distinct observation dates | 16 instead of 24 for liquidity horizons above 20 days | 24 for horizons of 20 days or less, 16 for all others |
| Period | Previous 12 months, lag up to one month | 12 months ending at the previous reporting reference date, or a shifted period ending no more than one month earlier | Not changed by the proposal | Prior twelve months, lag up to one month |
| New issues | No provision | No provision in the regulation | Pro-rated during the first 12 months | Pro-rated from the issuance date |
| Failing factors | NMRF, outside the ES model | The same | Type 1 (fails the count only) stays in ES with an add-on; Type 2 as before | Type A (fails the count only) in both IMCC and SES; Type B in SES only |

The EU regulation adds detail the Basel text leaves open.
Article 2(2) disqualifies prices between entities of the same group, prices of "negligible volume", quotes whose bid-offer spread "deviates substantially" from market, and transactions or quotes made "with the sole purpose of identifying a sufficient number of verifiable prices".
Article 2(5)(d) requires the bank to verify that the vendor is audited "at least annually".
Article 5(3) allows a standard bucket to be subdivided, and its delta row ends at $0.95 \le \delta \le 1$.
Article 325be(2a) CRR lets a supervisor treat failing factors as modellable in extraordinary circumstances for "not more than six months within one financial year".

The PRA's rationale for the lower count is that longer liquidity horizons already charge for illiquidity, so there is "a risk of double-counting illiquidity".
The US proposal gives the pro-rating example of a bond issued six months earlier, which needs 8 real prices, half of 16.
The final form of both proposals was not known at the time of writing; see [Global Implementation Status](23-Global-Implementation-Status-2026.md).

### The effect on NMRF counts and capital

The Basel Committee's monitoring data shows how much rides on the test.
In the March 2025 Basel III Monitoring Report (data as of 30 June 2024), for Group 1 banks under the revised internal models approach, modellable risk factors contribute 40.9% of IMA capital, non-modellable risk factors 21.3% and the default risk charge 37.9% (the shares sum to 100.1% through rounding).
NMRF capital is therefore 0.52 times the modellable ES capital and 34.2% of non-default IMA capital.
The PRA's CP9/26 states that "BCBS QIS data show that the NMRF framework drives a material portion of IMA capital requirements" and that "significantly more factors are identified as NMRF than would be expected" from its existing risks-not-in-VaR framework.

A hypothetical inventory shows the mechanics.
The script draws 600 risk factors whose expected observation days a year are lognormal with a population median of 40 (sample median 36), gives 291 of them a liquidity horizon above 20 days, and simulates one year of independent daily observations.
Under the Basel count, 256 factors (42.7%) are NMRFs.
With a count of 16 for the 291 long-horizon factors, 255 (42.5%) are.
The lower count rescues one factor out of 600, because randomly timed observations fail on the 90-day condition first.
The proposal matters more for factors that trade on a regular cycle of fewer than 24 dates a year, such as quarterly or monthly instruments, which this inventory does not contain.

### How it is implemented

- An evidence store keeps each candidate observation with its date, evidence type, source and instrument identifiers, so that the count can be reproduced and one-per-day applied after de-duplicating the same trade arriving from a venue and from a pool.
- A mapping layer assigns each observation to every risk factor or bucket it is representative of, under the documented policy of MAR31.15.
- A monthly job runs the count, and the quarterly result drives the NMRF list for the next period; changes in modellability change the ES model's factor set, so they are released like model changes.
- A watch list tracks factors near the edge: fewer than about 30 observation days, or a 90-day minimum of four or five.

The engine: `rfet.is_real_price` and `rfet.real_price_days` filter and de-duplicate, `rfet.rfet` applies both criteria and returns the counts, `rfet.regulatory_bucket` and `rfet.rfet_by_bucket` implement Table 1, and `rfet.rfet_by_edges` counts over any non-overlapping buckets for the own approach.
"12 months" as 365 calendar days and a 90-day period as 90 consecutive calendar days inside them are implementation choices, not Basel text.

Supervisory experience with the predecessor regime points at the same weak spots.
In the ECB's TRIM project report (April 2021), data quality findings on VaR and stressed VaR appeared in 81% of market risk investigations, findings on proxies and regressions in 65%, and findings on risk factors in 58%; a majority of the risk factor findings concerned factors "missing or inadequately modelled (e.g. modelled with overly reduced granularity)".
Those are principles three, seven and one of MAR31.26 in older language.

## Worked examples

### Example 1: six observation calendars

All six are assessed on 30 September 2026 over the preceding 365 days.

| Risk factor | Observation days | Fewest in any 90 days | Result |
| :--- | ---: | ---: | :--- |
| A: 24 evenly spaced, every 15 days | 24 | 5 | Modellable |
| B: 23 evenly spaced | 23 | 4 | NMRF |
| C: 40 weekly, with a summer gap | 40 | 0 | NMRF |
| D: 100 on consecutive days in one season | 100 | 0 | Modellable |
| E: 99 on consecutive days in one season | 99 | 0 | NMRF |
| F: 28 in four week-long bursts at quarter-ends | 28 | 5 | Modellable |

B fails by one observation.
C has more observations than A but a 99-day gap, above the 87-day limit.
D and E differ by one day: the 100 rule is a cliff, and D passes with nothing for 265 days.
F shows that the 90-day condition is satisfied by bursts roughly a quarter apart; the bursts here end 92, 92 and 91 days apart, and each 90-day period still catches at least five observations.

### Example 2: which records count

A hypothetical risk factor has 73 price records in the year.

| Source | Records | Real price |
| :--- | ---: | :--- |
| Own transactions | 10 | Yes |
| Vendor prices backed by transactions | 12 | Yes |
| Third-party transactions from a repository, on the same days as six of the own trades | 6 | Yes |
| Committed quotes from a trading platform | 3 | Yes |
| Indicative broker quotes | 30 | No |
| Collateral valuations from margin calls | 12 | No |

31 records are real prices, on 25 distinct days, because six third-party records fall on days already counted.
The factor passes: 25 days, and at least 5 in every 90-day period.
On the bank's own 10 transactions alone it would fail, so modellability here depends on external evidence.
Had the indicative quotes and margin valuations been counted, the tally would have been 66 days, which is the error an evidence-type field exists to prevent.

### Example 3: a credit spread curve under both bucketing approaches

A hypothetical issuer curve has eight tenor points (1, 2, 3, 5, 7, 10, 20 and 30 years) and 132 bond and CDS trades in the year.

Regulatory row C:

| Bucket | Maturity range (years) | Observation days | Tenor points | Result |
| ---: | :--- | ---: | :--- | :--- |
| 1 | 0 to 1.5 | 8 | 1y | NMRF |
| 2 | 1.5 to 3.5 | 18 | 2y, 3y | NMRF |
| 3 | 3.5 to 7.5 | 69 | 5y, 7y | Modellable |
| 4 | 7.5 to 15 | 28 | 10y | Modellable |
| 5 | 15 and above | 6 | 20y, 30y | NMRF |

Own bucketing, one tenor point per bucket with edges at the midpoints:

| Tenor | Observation days | Fewest in any 90 days | Result |
| ---: | ---: | ---: | :--- |
| 1y | 8 | 2 | NMRF |
| 2y | 9 | 2 | NMRF |
| 3y | 9 | 2 | NMRF |
| 5y | 52 | 12 | Modellable |
| 7y | 20 | 5 | NMRF |
| 10y | 28 | 6 | Modellable |
| 20y | 0 | 0 | NMRF |
| 30y | 6 | 1 | NMRF |

Three of the eight points are modellable under the regulatory buckets and two under the own buckets.
The 7-year point is the difference: its own 20 observation days fall short of 24, but in the regulatory bucket it shares the 69 days of the 3.5 to 7.5 year range.
The 2-year and 3-year points share 18 observation days, six short of 24, so they fail under both approaches.
Under the regulatory approach the curve has five NMRF tenor points; with supervisory approval the stress scenario capital may be computed per bucket instead (MAR33.16), which here means three NMRF buckets.

### Example 4: a maturing bond

A bond with an original maturity of 4 years was issued 8 months ago and traded on its issue date.
At issue it belongs to row C bucket 3 (3.5 to 7.5 years).
Its remaining maturity is now 3.33 years, which is bucket 2.
Under MAR31.18 and its footnote 7 the observation stays in bucket 3 by default; the bank may reallocate it to bucket 2 if it no longer models the longer bucket, and may not count it in both.

## Pitfalls

- Treating a passed RFET as modellability: the seven principles of MAR31.26 still apply, and the supervisor can declare a passing factor non-modellable.
- Counting indicative quotes, consensus marks or collateral valuations as real prices.
- Counting two records on one day as two observations, or the same trade twice because it arrived from a venue and from a pooled feed.
- Checking only the annual count: 40 observations with a 99-day gap fail; the 90-day condition allows a gap of at most 87 days.
- Assuming the 100 rule has a spacing condition: it has none, which makes it a cliff at 99.
- Forgetting the start of the window: a factor that began trading late fails the 90-day condition for its early months, whatever its recent activity.
- Using fine buckets for PLA and coarse ones for RFET: under the own approach the buckets are the RTPL risk factors.
- Treating an interpolated point as modellable because its neighbours are: a factor in its own bucket must pass the RFET itself (principle one).
- Testing the parameters of a fitted curve instead of the market data used to fit them (MAR31.19).
- Letting RFET and calibration periods drift more than one month apart (footnote 2 and FAQ1 of MAR31.13).
- Assuming the vendor's audit is the vendor's problem: without an audit available to the supervisor the bank cannot use the data (MAR31.14).
- Expecting a lower count to rescue irregularly traded factors: in the hypothetical inventory a count of 16 rescued one factor in 600.

## Interview questions

> [!question]- frtb-rfet-two-criteria | State the two ways a risk factor can pass the risk factor eligibility test.
> Either at least 24 real price observations per year with no 90-day period in the previous 12 months containing fewer than four, or at least 100 real price observations in the previous 12 months (MAR31.13).
> At most one observation per day counts in either case.
> The test is assessed quarterly and the first criterion is monitored monthly.

> [!question]- frtb-rfet-real-price | What counts as a real price, and what explicitly does not?
> A price at which the bank itself transacted, a verifiable price of an actual transaction between other arms-length parties, a committed quote collected and verified through a vendor, trading platform or exchange, or a vendor price backed by one of those (MAR31.12).
> Collateral reconciliations and valuations cannot be real prices.
> An indicative quote is not committed, so it meets none of the criteria.

> [!question]- frtb-rfet-necessary-not-sufficient | A risk factor has 150 real price observations spread through the year. Is it modellable?
> Not necessarily.
> Passing the RFET is "a necessary condition" (MAR31.12); the bank must also show the calibration data meet the principles of MAR31.25 and MAR31.26.
> If they do not, the supervisor may deem the data unsuitable and the factor becomes an NMRF (MAR31.23).

> [!question]- frtb-rfet-max-gap | What is the longest gap between two consecutive observations that the 24-observation criterion allows?
> 87 days.
> A 90-day period that contains the gap must still hold four observations, which leaves room for a gap of at most 87 days with daily observations around it.
> A gap of 88 days leaves a 90-day period with only three.

> [!question]- frtb-rfet-min-for-90-day | What is the smallest number of observations in a year that can satisfy the 90-day condition on its own?
> $16$.
> A 365-day window contains four disjoint 90-day periods and each needs four observations.
> Sixteen observations in quarterly fours achieve it, but they still fail the Basel count of 24.

> [!question]- frtb-rfet-100-cliff | A commodity factor trades on 100 consecutive days in one season and not at all for the rest of the year. Does it pass, and what if it had traded on 99 days?
> It passes with 100 and fails with 99.
> The 100-observation criterion has no spacing condition, so the 265-day gap does not matter.
> With 99 the factor falls back on the first criterion, where some 90-day period has no observations.

> [!question]- frtb-rfet-one-per-day | A bank has 31 real price records for a factor, six of them third-party prints on days when it also traded. How many observations does it have?
> $25$.
> No more than one real price observation per day is counted (MAR31.13), so the six same-day records add nothing.
> In the note's example the 25 days pass, with at least 5 in every 90-day period.

> [!question]- frtb-rfet-bucket-rows | How many buckets do the four rows of the regulatory bucketing table have, and what are they for?
> Row A has 9 buckets, for interest rate, FX and commodity factors with one maturity dimension.
> Row B has 6, for the same classes with several maturity dimensions.
> Row C has 5, for credit spread and equity maturities and the expiry of implied volatilities.
> Row D has 5, for the strike dimension expressed as delta (MAR31.16 Table 1).

> [!question]- frtb-rfet-surface-count | How many regulatory buckets does an equity implied volatility surface have, and a swaption volatility cube?
> 25 and 150.
> Implied volatilities other than swaptions use rows C and D, $5 \times 5$; swaptions use rows B, C and D, $6 \times 5 \times 5$.
> Keeping all of them modellable needs at least 600 and 3,600 bucket-observation-days a year at 24 each.

> [!question]- frtb-rfet-own-vs-regulatory | What are the conditions on the own bucketing approach, and what trade-off does it create?
> Each bucket must contain exactly one risk factor, the risk factors must be those of the risk-theoretical P&L used in the PLA test, and buckets must not overlap (MAR31.16).
> Finer buckets help the PLA test but each needs its own 24 observations.
> In the note's curve example three of eight tenor points are modellable under the regulatory buckets and two under own buckets.

> [!question]- frtb-rfet-bucket-sharing | Two trades, one at 4.6 years and one at 6.9 years, are observed on an issuer's credit curve. Which curve points do they support under the regulatory buckets?
> Every point between 3.5 and 7.5 years, so both the 5-year and the 7-year points.
> MAR31.17 lets all observations allocated to a bucket count for any risk factor in that bucket.
> Each observation still counts in only one bucket (MAR31.18).

> [!question]- frtb-rfet-maturing-bond | A 4-year bond was issued 8 months ago. Which credit spread bucket does its issue-date price count in today?
> By default bucket 3 of row C (3.5 to 7.5 years), where it was first allocated, even though its remaining maturity of 3.33 years is now in bucket 2.
> If the bank no longer models the longer bucket it may reallocate the observation to bucket 2.
> It can be counted in one bucket only (MAR31.18 and footnote 7).

> [!question]- frtb-rfet-vendor-conditions | Under what conditions can a bank count real prices collected by a third-party vendor?
> The vendor must give the number of real prices and their dates, provide enough identifier information to map them to risk factors, and be subject to an audit of its pricing information whose results are available to supervisors and banks (MAR31.14).
> The bank does not need the transaction prices themselves for the count.
> Calibration data may come from a different source (MAR31.22).

> [!question]- frtb-rfet-pooling-probability | A dealer sees on average 24 randomly timed observation days a year in a risk factor. How likely is the factor to pass?
> About 20%.
> If each day independently has an observation, the count reaches 24 in 53.0% of years, but the 90-day condition fails most of those.
> At 36 expected days about 77% pass and at 60 almost all, which is the case for pooling data across dealers.

> [!question]- frtb-rfet-principles | Name three of the seven modellability principles that apply after the RFET is passed.
> Any three of these (MAR31.26).
> The data may include combinations of modellable factors, with interpolation consistent with PLA mappings.
> The data must capture both general and idiosyncratic risk.
> The data must not understate volatility and must reflect correlations.
> The data must reflect observed or quoted prices, reconciled to front and back office prices.
> The data must be updated at least monthly and preferably daily.
> Stress-period data must reflect that period.
> Proxies must be limited and similar, with empirical betas.

> [!question]- frtb-rfet-interpolation-trap | The 2-year and 5-year buckets of a curve pass the RFET and the 3-year point sits in a failing bucket. Can the bank treat the 3-year point as modellable by interpolation?
> No.
> Principle one says a risk factor derived from modellable factors mapped to distinct buckets is modellable only if it also passes the RFET.
> The 3-year point is in its own bucket, so that bucket needs the observations.

> [!question]- frtb-rfet-idiosyncratic | How does the RFET treat a sector credit spread factor differently from an issuer's idiosyncratic spread?
> A systematic factor can use real prices of indices or of any issuers that share its attributes (MAR31.20), so it pools observations.
> The idiosyncratic risk of a specific issuer is an NMRF unless that issuer itself has enough real price observations.
> This split is why many NMRFs are idiosyncratic credit and equity factors.

> [!question]- frtb-rfet-lag | The vendor's observation data arrives three weeks late. Which period can the bank use for the RFET?
> A one-year period ending up to one month before the assessment.
> Footnote 2 of MAR31.13 allows the RFET period to differ from the ES calibration period by no more than one month, and FAQ1 applies the same limit to internal data.
> The EU regulation calls this a shifted period and requires it to be applied consistently.

> [!question]- frtb-rfet-pra-us-16 | What changes to the count do the PRA's CP9/26 and the US proposal of March 2026 make?
> Both lower the count from 24 to 16 for less liquid factors: the PRA for liquidity horizons above 20 days, the US proposal for all horizons other than 20 days or less.
> Both pro-rate the requirement for new issues, so a bond issued six months ago needs 8 under the US text.
> Both also keep factors that fail only the count inside the ES model, as Type 1 (PRA) or type A (US), with an additional charge.

> [!question]- frtb-rfet-nmrf-share | How large is NMRF capital in the Basel Committee's monitoring data?
> For Group 1 banks in the March 2025 Basel III Monitoring Report (data as of 30 June 2024), non-modellable risk factors are 21.3% of IMA capital, against 40.9% for modellable risk factors and 37.9% for the default risk charge.
> That makes NMRF capital 0.52 times the modellable ES capital and 34.2% of non-default IMA capital.

## Further reading

- Basel Committee on Banking Supervision, Basel Framework, chapter MAR31 (version effective 1 January 2023), paragraphs MAR31.12 to MAR31.26 with footnotes and FAQs, https://www.bis.org/committees/bcbs/basel-framework/standard/mar/31/inforce/2023-01-01/published/2020-03-27.
- Commission Delegated Regulation (EU) 2022/2060 of 14 June 2022, OJ L 276, 26.10.2022, p. 60, http://publications.europa.eu/resource/celex/32022R2060.
- Regulation (EU) No 575/2013, consolidated version of 1 January 2025, Article 325be, http://publications.europa.eu/resource/celex/02013R0575-20250101.
- Prudential Regulation Authority, CP9/26, *Basel 3.1: Adjustments to the internal model approach for market risk*, 19 June 2026, proposals 2 and 3, https://www.bankofengland.co.uk/prudential-regulation/publication/2026/june/basel-3-1-adjustments-to-the-internal-model-approach-for-market-risk-consultation-paper.
- Office of the Comptroller of the Currency, Federal Reserve System and Federal Deposit Insurance Corporation, Regulatory Capital Rule, proposed rule, 91 FR 14952, 27 March 2026, section V.A.8.a, https://www.govinfo.gov/content/pkg/FR-2026-03-27/html/2026-05959.htm.
- Basel Committee on Banking Supervision, *Basel III Monitoring Report*, March 2025, market risk section, https://www.bis.org/publications/202503-qis-basel-iii-monitoring-report.pdf.
- European Central Bank, *Targeted Review of Internal Models: Project report*, April 2021, section 4.4, https://www.bankingsupervision.europa.eu/ecb/pub/pdf/ssm.trim_project_report~aa49bb624c.en.pdf.

## In this repo and The-Distinguished-Engineer

- [FRTB: Non-Modellable Risk Factors](../17-Regulatory-Capital-Basel-and-FRTB/11-FRTB-Non-Modellable-Risk-Factors.md) is the overview this note deepens.
- [NMRF Stress Scenario Capital](17-NMRF-Stress-Scenario-Capital.md) covers what a failing factor costs.
- [Stressed Calibration and the Reduced Risk Factor Set](15-Stressed-Calibration-and-Reduced-Risk-Factor-Set.md) covers principle six and the reduced set.
- [FRTB technology, data and vendors](24-FRTB-Technology-Data-and-Vendors.md) covers the evidence store and vendor offerings.
- [frtb_16_rfet_modellability.py](code/frtb_16_rfet_modellability.py) prints and asserts every number in this note.
- [frtb_engine/ima/rfet.py](code/frtb_engine/ima/rfet.py) is the engine module, tested by [test_ima_rfet.py](code/frtb_engine/tests/test_ima_rfet.py) and [test_ima_rfet_buckets.py](code/frtb_engine/tests/test_ima_rfet_buckets.py).
