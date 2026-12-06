---
type: concept
track: [quant-risk, quant-dev, quant-trader]
tier: advanced
status: solid
prereqs: [frtb-sensitivities-based-method-delta, frtb-trading-and-banking-book-boundary, sensitivity-definitions-and-crif]
est_hours: 6
sources: [Basel Framework MAR21 Standardised approach sensitivities-based method (version effective 1 January 2023 last updated 23 March 2026) read on bis.org 4 December 2026 https://www.bis.org/committees/bcbs/basel-framework/standard/mar/21/inforce/2023-01-01/published/2026-03-23, Regulation (EU) 2024/1623 (CRR3) amending Regulation (EU) No 575/2013 Official Journal L 19 June 2024 point (170) on Article 325ae, PRA Rulebook Market Risk Advanced Standardised Approach (CRR) Part Articles 325ae to 325ag in force 1 January 2027, PRA Rulebook Market Risk Internal Model Approach (CRR) Part Article 325bd(8), Federal Register 91 FR 14952 (27 March 2026) joint proposal on regulatory capital section __.209(b)(1), EBA Report Results from the 2025 Market Risk Benchmarking Exercise Part 1 IMA EBA/REP/2026/11 (June 2026)]
---

# GIRR Delta in Full

## TL;DR

- GIRR delta has one bucket per currency (MAR21.41); inside it every risk-free curve (OIS, each term-rate tenor, onshore and offshore, repo) is a separate set of ten tenor risk factors, plus one flat inflation factor and one flat cross-currency basis factor (MAR21.8(1)).
- Risk weights fall from 1.7% at 0.25 years to 1.1% from 5 years (Table 1, MAR21.42), 1.6% for inflation and cross-currency basis (MAR21.43), and may be divided by $\sqrt 2$ for EUR, USD, GBP, AUD, JPY, SEK, CAD and the bank's domestic reporting currency (MAR21.44).
- Correlations: $\max(e^{-3\%|T_k - T_l|/\min(T_k,T_l)}, 40\%)$ across tenors of one curve (MAR21.46), 99.9% across curves at the same tenor (MAR21.45), the product of the two otherwise (MAR21.47), 40% between inflation and rates (MAR21.48), 0% for cross-currency basis against anything (MAR21.49) and 50% across currencies (MAR21.50).
- The 99.9% curve correlation is the whole capital of a curve basis trade: $|WS|\sqrt{2 \times 0.1\%}$ in the medium scenario and exactly zero in the high scenario, where $1.25 \times 99.9\%$ is capped at 100%.
- The published Table 2 is the footnote 13 formula rounded to 0.1%, and neither matrix is positive semidefinite: a $\pm 1$ vector of weighted sensitivities gives $K_b^2 = -1.044$ on the printed table.
- On the hypothetical five-currency book below the $\sqrt 2$ election cuts GIRR delta from 7,667,479 to 5,334,585, and a bank whose domestic currency is the hedging currency can end up with more capital, not less.

## Learning objectives

- Map every GIRR instrument to its regulatory risk factors: curve, tenor, inflation and cross-currency basis, in the right currency bucket.
- Quote and apply every GIRR delta risk weight and correlation from MAR21.42 to MAR21.50, including the $\sqrt 2$ reduction and the 99.9% different-curve factor.
- Compute $K_b$, $S_b$ and the across-currency aggregation by hand for a multi-currency book under the three correlation scenarios.
- Explain why Table 2 is not positive semidefinite, what the engine does about it and when the alternative $S_b$ specification bites.
- State the differences in the EU, UK and US texts that change GIRR numbers.

## Core concepts

### Risk factors (MAR21.8)

A GIRR delta risk factor has two coordinates: a risk-free yield curve of one currency and one of ten tenors, 0.25, 0.5, 1, 2, 3, 5, 10, 15, 20 and 30 years (MAR21.8(1)).

- The curve is built from the trading book money market instruments with the lowest credit risk, such as OIS, or from the market-implied swap curves the bank marks to (MAR21.8(1)(a)).
- If swap data are insufficient the most appropriate sovereign curve may be used, but then any sensitivity to the yield $y = r + cs$ that cannot be split is allocated to both GIRR and CSR (MAR21.8(1)(b)).
- An OIS curve and a term-rate curve are two curves; so are two term rates of different tenor (three-month and six-month Euribor) and an onshore and an offshore curve of one currency (MAR21.8(1)(c), FAQ1).
- Inflation is one flat risk factor per currency, added up by simple sum, and only for instruments whose cash flows depend functionally on an inflation measure (MAR21.8(2)).
- Cross-currency basis is one flat risk factor per currency, either the basis over USD or the basis over EUR and never both (MAR21.8(3)); a term-structured basis curve may be used in pricing and its tenor sensitivities summed (FAQ3 to MAR21.8).
- Repo rates of fixed income funding trades are GIRR risk factors on a repo curve per currency (FAQ6 to MAR21.8).
- Sensitivities are assigned to the prescribed tenors by linear interpolation or the method most consistent with the pricing functions (footnote 3), never computed on internal tenors (FAQ2 to MAR21.8), and no floor is allowed on rates (FAQ7 to MAR21.8).

The bucket is the currency (MAR21.41), so every curve, inflation and basis factor of a currency meets inside one $K_b$.

### Risk weights (MAR21.42 to MAR21.44)

| Tenor | 0.25y | 0.5y | 1y | 2y | 3y | 5y | 10y | 15y | 20y | 30y | Inflation, cross-currency basis |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Risk weight (Table 1, MAR21.42; MAR21.43 for inflation and basis) | 1.7% | 1.7% | 1.6% | 1.3% | 1.2% | 1.1% | 1.1% | 1.1% | 1.1% | 1.1% | 1.6% |
| Divided by $\sqrt 2$ | 1.2021% | 1.2021% | 1.1314% | 0.9192% | 0.8485% | 0.7778% | 0.7778% | 0.7778% | 0.7778% | 0.7778% | 1.1314% |

A GIRR risk weight is an absolute rate move: 1.1% is a 110 basis point shock to the 10-year rate, applied to $s_k = \text{PV01}/0.0001$.
The weights fall with tenor because short rates move more than long rates in stress (MAR21.40 says every weight is calibrated to the liquidity-adjusted horizon of its risk class).

The $\sqrt 2$ reduction is a bank discretion for the specified currencies of footnote 12: EUR, USD, GBP, AUD, JPY, SEK, CAD and the bank's domestic reporting currency (MAR21.44).
The factor is a liquidity horizon adjustment: the same currencies have a 10-day horizon in the internal models approach instead of 20 days (see [IMA: Expected Shortfall and Liquidity Horizons](14-IMA-Expected-Shortfall-and-Liquidity-Horizons.md)), and $\sqrt{20/10} = \sqrt 2$ under square-root-of-time scaling.
The US proposal states the same rationale: OTC rate derivatives in liquid currencies have a shorter liquidity horizon, so the weight may be divided by the square root of two (91 FR 15043).
MAR21.44 says "the above risk weights", which reaches the 1.6% of MAR21.43 as well; the EU and US texts say so explicitly.

### Correlations within a currency (MAR21.45 to MAR21.49)

| Pair of weighted sensitivities | $\rho_{kl}$ | Paragraph |
| :--- | :--- | :--- |
| Same curve, different tenors | $\max\!\left(e^{-\theta \frac{|T_k - T_l|}{\min(T_k, T_l)}}, 40\%\right)$, $\theta = 3\%$ (Table 2) | MAR21.46, footnote 13 |
| Same tenor, different curves | 99.9% | MAR21.45 |
| Different tenors, different curves | Table 2 value $\times$ 99.9% | MAR21.47 |
| Two inflation curves in one currency | 99.9% | FAQ1 to MAR21.47 |
| Inflation against any rate tenor | 40% | MAR21.48 |
| Cross-currency basis against a rate tenor, inflation, or another basis curve | 0% | MAR21.49 |

Footnote 13's own example: one-year against five-year Eonia is $e^{-0.03 \times 4/1} = 88.692\%$, printed as 88.7%; against five-year three-month Euribor it is $88.692\% \times 99.9\% = 88.603\%$ (footnote 14).

The tenor kernel divides the gap by the shorter tenor, so it is a correlation in log-tenor space: 1y against 2y gives the same 97.0% as 10y against 20y.
The 40% floor binds from a tenor ratio of about 31 ($e^{-0.03(x - 1)} = 0.4$ at $x \approx 31.5$), which is why only the 0.25y and 0.5y rows reach it.

MAR21.45 also lets a bank add up the cross-currency basis of an onshore and an offshore curve of one currency by simple sum instead of treating them as two curves at 0%.

### Across currencies (MAR21.50) and the formulas

Across buckets $\gamma_{bc} = 50\%$ for every pair of currencies.
The bucket and risk class formulas are those of MAR21.4(4) and (5):

$$
K_b = \sqrt{\max\!\left(0, \sum_k WS_k^2 + \sum_k \sum_{l \ne k} \rho_{kl} WS_k WS_l\right)}, \qquad
\text{Delta} = \sqrt{\sum_b K_b^2 + \sum_b \sum_{c \ne b} \gamma_{bc} S_b S_c},
$$

with $S_b = \sum_k WS_k$, replaced by $\max(\min(S_b, K_b), -K_b)$ if the outer argument is negative (MAR21.4(5)(b)).
With a single $\gamma$ the outer sum has a closed form that a reviewer can check on a calculator: $\sum_b K_b^2 + \gamma\left[(\sum_b S_b)^2 - \sum_b S_b^2\right]$.

Every correlation is then stressed: high $\min(1.25\rho, 100\%)$, low $\max(2\rho - 100\%, 75\%\rho)$, with $\gamma$ treated the same way (MAR21.6), and the requirement is the largest of the three scenario totals across all risk classes (MAR21.7).
Two consequences specific to GIRR:

- Any $\rho \ge 80\%$ becomes 100% in the high scenario, so curve basis (99.9%), neighbouring tenors (97%) and two inflation curves are perfect hedges there.
- In the low scenario $2\rho - 1$ binds for $\rho > 80\%$: 99.9% becomes 99.8% and doubles the residual $1 - \rho$, so a well-hedged book is often bound by the low scenario.

### Table 2 is a rounded formula, and it is not a valid correlation matrix

MAR21.46 sets the correlations "in the following Table 2" and footnote 13 says Table 2 "is determined by" the formula.
The largest gap between the printed table and the formula is 0.000475, at 0.25y against 5y.
The UK rule writes the formula, not the table (PRA Market Risk: Advanced Standardised Approach (CRR) Part Article 325af(2)), so the engine uses the unrounded formula and the note quantifies the difference.

Neither matrix is positive semidefinite.
The printed Table 2 has two negative eigenvalues, -0.1651 and -0.1061, and the unrounded formula matrix -0.165 and -0.1063; the 40% floor is not the cause, because the exponential kernel in $|T_k - T_l|/\min$ is not a valid kernel either (the engine's test file records this).
A witness: weighted sensitivities $(-1, 0, 1, 1, 0, -1, -1, -1, 1, 1)$ on the ten tenors give $WS^\top \rho\, WS = -1.044$ on the printed table and -1.0433 on the formula.
MAR21.4(4) floors $K_b^2$ at zero, so such a book has $K_b = 0$ and a desk that builds it on purpose pays no GIRR delta for real curve risk.
The [Capstone](28-FRTB-Engine-Capstone.md) records the same finding for CSR and equity $\gamma$.

## Worked examples

All numbers are printed and asserted by [code/frtb_05_girr_delta.py](code/frtb_05_girr_delta.py), which checks the engine against an oracle written from the MAR21 text with its own parameter literals and explicit loops, and against closed forms.
The book and every sensitivity are hypothetical; the reporting currency is USD and the bank takes the $\sqrt 2$ election unless stated.
PV01 is signed as in MAR21.19, the value change for a one basis point rise in the rate, so a receive-fixed position has a negative PV01 and a pay-fixed position a positive one.

### Example 1: a multi-currency rates book end to end

| Currency | Curve | Tenor | PV01 per bp |
| :--- | :--- | ---: | ---: |
| USD | OIS | 2y | +25,000 |
| USD | OIS | 5y | -5,000 (receive-fixed swap) and -55,000 (basis swap OIS leg) |
| USD | TERM3M | 5y | +55,000 (basis swap term leg) |
| USD | OIS | 10y | +40,000 |
| USD | OIS | 30y | -10,000 |
| EUR | ESTR | 1y | +15,000 |
| EUR | ESTR | 10y | -35,000 |
| EUR | EURIBOR6M | 10y | +30,000 |
| EUR | Inflation (HICP) | flat | -8,000 |
| EUR | Cross-currency basis over USD | flat | +5,000 |
| GBP | SONIA | 5y | -20,000 |
| GBP | SONIA | 20y | +12,000 |
| JPY | TONA | 10y | +18,000 |
| BRL | PRE | 1y | -6,000 |
| BRL | PRE | 3y | +4,000 |

Step 1, net and weight.
The two USD 5y OIS trades net to -60,000 per bp before weighting (MAR21.4(2)), so $s = -600{,}000{,}000$ and $WS = 1.1\%/\sqrt 2 \times s = -4{,}666{,}905$.
BRL is not a specified currency and keeps the full Table 1 weights.

Step 2, bucket by bucket (medium scenario):

| Bucket | $K_b$ | $S_b$ |
| :--- | ---: | ---: |
| USD | 4,237,666 | 4,242,641 |
| EUR | 1,490,721 | 968,736 |
| GBP | 798,213 | -622,254 |
| JPY | 1,400,071 | 1,400,071 |
| BRL | 532,982 | -480,000 |

USD $K_b$ is just below $S_b$: the tenors that remain are highly correlated, and the 5y basis swap contributes almost nothing because its two legs sit at 99.9%.
JPY has one factor, so $K_b = |S_b|$.

Step 3, across currencies with $\gamma = 50\%$, then the scenarios:

| Scenario | GIRR delta |
| :--- | ---: |
| Medium | 5,242,038 |
| High | 5,334,585 |
| Low | 5,147,827 |

The requirement is 5,334,585 under the high scenario: the book is net short duration across currencies (it gains when rates rise), so higher correlation adds more than it removes.
The medium total equals $\sqrt{\sum K_b^2 + 0.5[(\sum S_b)^2 - \sum S_b^2]}$ to the unit, which is how the script checks the engine's across-bucket step.

Step 4, the elections.
Without the $\sqrt 2$ election the requirement is 7,667,479; the four specified currencies each scale by exactly $\sqrt 2$ and BRL does not move, so the ratio is not $\sqrt 2$.
A bank whose domestic reporting currency is BRL may also divide BRL by $\sqrt 2$ (MAR21.44), which shrinks BRL $S_b$ to -339,411 and raises the requirement to 5,421,726: BRL is long duration in a book that is short duration overall, and making it smaller removes hedge benefit across currencies.
The election lowers each bucket but can raise the total; that is a property of the aggregation, not an error.

Step 5, the rounding question.
Running the same book on the printed Table 2 gives USD $K_b$ of 4,237,834 instead of 4,237,666 and a requirement of 5,334,664 instead of 5,334,585: immaterial here, but a reconciliation between two systems that disagree on table versus formula will never tie to the unit.

### Example 2: curve basis is priced by one correlation

Pay 10y OIS and receive 10y three-month term rate with PV01 of 50,000 per bp on each leg.
Each leg has $|WS| = 3{,}889{,}087$, and the only correlation is the 99.9% of MAR21.45, so $K_b = |WS|\sqrt{2(1 - \rho)}$:

| Scenario | $\rho$ | Capital |
| :--- | ---: | ---: |
| Medium | 99.9% | 173,925 |
| High | 100% (capped) | 0 |
| Low | 99.8% | 245,967 |

The low scenario binds, and the charge is 6.3% of one outright leg.
A bank that wrongly builds one blended curve per currency would report zero basis risk in every scenario.

### Example 3: a PV01-neutral steepener is not capital-neutral

Receive 2y and pay 10y on USD OIS, PV01 of 50,000 per bp each: $WS_{2y} = -4{,}596{,}194$ (1.3%/$\sqrt 2$) and $WS_{10y} = 3{,}889{,}087$ (1.1%/$\sqrt 2$), with $\rho = e^{-0.03 \times 8/2} = 88.692\%$.

| Scenario | Capital |
| :--- | ---: |
| Medium | 2,131,336 |
| High | 707,107 |
| Low | 2,930,049 |

The low scenario binds at 2,930,049.
In the high scenario $1.25 \times 88.692\% > 100\%$, so the charge is just $|WS_{2y} + WS_{10y}| = 707{,}107$.
Hedging to equal weighted sensitivity (10y PV01 scaled by 1.3/1.1) gives 2,185,775, more than the PV01-neutral trade, and the medium-scenario minimum sits at $WS_{10y} = \rho |WS_{2y}|$, a 10y PV01 of 52,409 per bp, with capital $|WS_{2y}|\sqrt{1 - \rho^2} = 2{,}123{,}084$.
The capital-minimising hedge is a regression hedge, not a duration hedge, and it is a different hedge in each scenario.

### Example 4: inflation

A EUR zero-coupon inflation swap receiving inflation with an inflation PV01 of +60,000 per bp and a 10y ESTR PV01 of -6,000 per bp has $WS_{\text{infl}} = 6{,}788{,}225$, $WS_{10y} = -466{,}690$ and, at 40%, a medium charge of 6,615,391.
A spread trade long 60,000 per bp of euro-area HICP and short the same of French CPI is two inflation curves of one currency at 99.9% (FAQ1 to MAR21.47), so the charge is $6{,}788{,}225 \times \sqrt{0.002} = 303{,}579$.

### Example 5: when the alternative $S_b$ specification bites

Inflation and cross-currency basis are uncorrelated with each other (MAR21.49), so a bucket holding equal weighted sensitivities to both has $|S_b| = 2w > K_b = \sqrt 2\, w$.
Take EUR inflation and EUR basis each at +10,000 per bp ($w = 1{,}131{,}371$, $K = 1{,}600{,}000$, $S = 2{,}262{,}742$) against GBP inflation and GBP basis each at -8,000 per bp ($w = 905{,}097$, $K = 1{,}280{,}000$, $S = -1{,}810{,}193$).

- Medium: $\gamma = 50\%$ and the argument is $2(w_a - w_b)^2$, so the charge is 320,000.
- Low: $\gamma = 37.5\%$ gives 1,061,320.
- High: $\gamma = 62.5\%$ makes the argument $-921{,}600{,}000{,}000$, so $S_b$ is clipped to $\pm K_b$ (MAR21.4(5)(b)) and the charge becomes $\sqrt{K_a^2 + K_b^2 - 2 \times 62.5\% K_a K_b} = 1{,}280{,}000$, which binds.

Without the clip the high scenario would have no real square root; with it, the capital is four times the medium number.

## Pitfalls

- One curve per currency: OIS, each term-rate tenor, onshore and offshore are separate curves (MAR21.8(1)(c)), and collapsing them hides basis risk that costs real capital in the low scenario.
- Treating inflation or cross-currency basis as term structures: both are flat, one number per currency (MAR21.8(2) and (3)).
- Booking a basis over USD and a basis over EUR for the same currency (MAR21.8(3) allows one).
- Applying $\sqrt 2$ to a non-specified currency, or forgetting that the domestic reporting currency qualifies (footnote 12 to MAR21.44).
- Assuming the $\sqrt 2$ election always lowers capital; it lowers each bucket but can raise the total when the reduced bucket was a hedge (Example 1).
- Hedging on PV01 and expecting capital to vanish: risk weights differ by tenor, and the minimum-capital hedge depends on $\rho$ and on the scenario (Example 3).
- Using the printed Table 2 in one system and the formula in another and chasing the difference as a bug.
- Not flooring $K_b^2$ at zero, or not reporting when it binds: Table 2 is not positive semidefinite.
- Flooring shocked rates at zero: no floor is permitted for GIRR (FAQ7 to MAR21.8).
- Using 99.9% between two cross-currency basis curves: MAR21.49 sets 0% unless the bank uses the onshore and offshore simple-sum option of MAR21.45.

### Supervisory evidence

The EBA has collected SbM sensitivities and own funds figures in its market risk benchmarking since the 2022 exercise; after the 2023 exercise it found no major issues but minor inconsistencies at bank and instrument level, introduced SbM validation portfolios in 2024, and reports an 8% interquartile dispersion of SbM own funds requirements in the 2025 exercise (EBA/REP/2026/11, paragraphs 37 to 39 and 184).

### Jurisdictional differences that change GIRR numbers

| Jurisdiction | Text | Difference from MAR21 |
| :--- | :--- | :--- |
| EU | CRR Article 325ae(3) as replaced by Regulation (EU) 2024/1623, point (170) | The weights of the most liquid currencies of Article 325bd(7)(b) and the domestic currency "shall be" the Table 3 weights divided by $\sqrt 2$, and the 1.6% inflation and basis weights likewise: written as a requirement, not a discretion. |
| UK | PRA Market Risk: Advanced Standardised Approach (CRR) Part Articles 325ae and 325af, in force 1 January 2027 | Same mandatory wording; the currencies are AUD, CAD, EUR, GBP, JPY, SEK and USD plus the domestic currency (IMA Part Article 325bd(8)(a)); the tenor correlation is written as the formula, not as a rounded table. |
| US | Proposed section __.209(b)(1), 91 FR 15218 to 15219 (27 March 2026) | USD, AUD, CAD, EUR, JPY, SEK and GBP "and any other currencies specified" by the agency may be divided by $\sqrt 2$, including inflation and basis; the different-inflation-curve 99.9% of the Basel FAQ is written into the rule. |

## Interview questions

> [!question]- frtb-girr-buckets-and-factors | What is a GIRR delta bucket, and what are the risk factors inside it?
> One bucket per currency (MAR21.41).
> Inside it: each risk-free curve of that currency (OIS, each term-rate tenor, onshore and offshore, repo) at ten tenors from 0.25 to 30 years, plus one flat inflation factor and one flat cross-currency basis factor (MAR21.8(1)).
> All of them meet in a single $K_b$.

> [!question]- frtb-girr-rw-table | Quote the GIRR delta risk weights.
> 1.7% at 0.25y and 0.5y, 1.6% at 1y, 1.3% at 2y, 1.2% at 3y and 1.1% from 5y to 30y (Table 1, MAR21.42).
> 1.6% for inflation and for cross-currency basis (MAR21.43).
> They are absolute rate shocks applied to $s_k = \text{PV01}/0.0001$.

> [!question]- frtb-girr-sqrt2 | Which currencies get the square root of 2 reduction, and why that factor?
> EUR, USD, GBP, AUD, JPY, SEK, CAD and the bank's domestic reporting currency, at the bank's discretion (MAR21.44 and footnote 12).
> The factor reflects a shorter liquidity horizon: these currencies have 10 days instead of 20 in the internal models approach, and $\sqrt{20/10} = \sqrt 2$.
> The 1.7% weight becomes 1.2021% and 1.1% becomes 0.7778%.

> [!question]- frtb-girr-sqrt2-raises | Can taking the square root of 2 election increase GIRR delta capital?
> Yes.
> It shrinks every weighted sensitivity of the reduced bucket, which lowers that $K_b$ but also the cross-currency hedge it provided through $\gamma S_b S_c$.
> In the note's book a BRL-domestic bank dividing BRL by $\sqrt 2$ moves the requirement from 5,334,585 to 5,421,726, because BRL is long duration in a book that is short duration overall.

> [!question]- frtb-girr-tenor-rho | Give the GIRR correlation between two tenors of the same curve and compute 1y against 5y.
> $\rho = \max(e^{-3\% |T_k - T_l| / \min(T_k, T_l)}, 40\%)$ (MAR21.46 footnote 13).
> For 1y and 5y: $e^{-0.03 \times 4 / 1} = 88.692\%$, printed as 88.7% in Table 2.
> Dividing by the shorter tenor makes the correlation depend on the tenor ratio, so 1y against 2y equals 10y against 20y.

> [!question]- frtb-girr-different-curve | What correlation applies between OIS and a term-rate curve of the same currency?
> 99.9% at the same tenor (MAR21.45) and the Table 2 value times 99.9% at different tenors (MAR21.47).
> One-year OIS against five-year three-month term rate is $88.692\% \times 99.9\% = 88.603\%$.
> Two inflation curves of one currency also correlate at 99.9% (FAQ1 to MAR21.47).

> [!question]- frtb-girr-basis-trade | A 10y OIS versus 10y term-rate basis swap has a weighted sensitivity of 3,889,087 on each leg. What is its GIRR delta charge?
> $K_b = |WS|\sqrt{2(1 - \rho)}$.
> Medium ($\rho$ = 99.9%) 173,925; high ($\rho$ capped at 100%) 0; low ($\rho$ = 99.8%) 245,967, which binds.
> The whole capital comes from one correlation parameter.

> [!question]- frtb-girr-inflation | How is inflation risk captured in GIRR delta?
> One flat factor per currency with a 1.6% weight (MAR21.8(2), MAR21.43), present only when a cash flow depends functionally on an inflation index.
> It correlates at 40% with every rate tenor (MAR21.48) and at 99.9% with another inflation curve of the same currency (FAQ1 to MAR21.47).
> It carries no curvature requirement (MAR21.8(5)(b)).

> [!question]- frtb-girr-xccy | How is cross-currency basis treated?
> One flat factor per currency, measured either over USD or over EUR but not both (MAR21.8(3)), with a 1.6% weight (MAR21.43).
> It correlates at 0% with rate tenors, inflation and any other basis curve (MAR21.49), except that onshore and offshore basis of one currency may be added by simple sum (MAR21.45).
> Tenor sensitivities from a term-structured basis curve may be summed (FAQ3 to MAR21.8).

> [!question]- frtb-girr-gamma | How are GIRR currencies aggregated, and what is the closed form?
> With $\gamma_{bc} = 50\%$ for every pair of currencies (MAR21.50).
> Because there is one $\gamma$, $\sum_b K_b^2 + \sum_{b \ne c} \gamma S_b S_c = \sum_b K_b^2 + \gamma[(\sum S_b)^2 - \sum S_b^2]$, which can be checked on a calculator.

> [!question]- frtb-girr-scenarios | What happens to GIRR correlations in the high and low scenarios?
> High: $\min(1.25\rho, 1)$, so every $\rho \ge 80\%$ becomes a perfect hedge, including curve basis and neighbouring tenors.
> Low: $\max(2\rho - 1, 0.75\rho)$, so 99.9% becomes 99.8% and doubles the unhedged fraction.
> $\gamma = 50\%$ becomes 62.5% and 37.5% (MAR21.6).

> [!question]- frtb-girr-steepener | Why is a PV01-neutral 2s10s steepener not capital-neutral, and what hedge minimises its medium charge?
> The weights differ (1.3% at 2y, 1.1% at 10y) and the tenors correlate at 88.692%, not 100%.
> The medium-scenario minimum is at $WS_{10y} = \rho |WS_{2y}|$, a regression hedge, with capital $|WS_{2y}|\sqrt{1 - \rho^2}$: 2,123,084 against 2,131,336 for the PV01-neutral trade in the note.
> The low scenario binds anyway at 2,930,049, so the optimal hedge depends on the scenario.

> [!question]- frtb-girr-table2-psd | Is GIRR Table 2 a valid correlation matrix?
> No.
> The printed table has eigenvalues -0.1651 and -0.1061, and the unrounded formula matrix is not positive semidefinite either.
> Weighted sensitivities $(-1, 0, 1, 1, 0, -1, -1, -1, 1, 1)$ give $K_b^2 = -1.044$, so MAR21.4(4)'s floor at zero is doing real work and should be monitored.

> [!question]- frtb-girr-table-vs-formula | Should an engine use Table 2 or the footnote 13 formula?
> MAR21.46 publishes the table and says it is determined by the formula; the UK rule writes the formula.
> The largest gap is 0.000475 (0.25y against 5y), and on the note's book the difference in the requirement is 5,334,664 against 5,334,585.
> Pick one, document it and use the same choice in every system that must reconcile.

> [!question]- frtb-girr-alt-spec | When does the alternative specification of S_b bite in GIRR, and what does it do?
> When $\sum K_b^2 + \sum \gamma S_b S_c < 0$, which needs buckets with $|S_b| > K_b$ hedged against each other.
> Inflation and basis at 0% correlation give exactly that: in the note, EUR against GBP has a high-scenario argument of $-921{,}600{,}000{,}000$.
> $S_b$ is replaced by $\max(\min(S_b, K_b), -K_b)$ (MAR21.4(5)(b)), and the charge becomes 1,280,000.

> [!question]- frtb-girr-sovereign-curve | What happens when a bank builds the risk-free curve from sovereign bonds?
> It is allowed when swap data are insufficient (MAR21.8(1)(b)).
> If the bank cannot split the yield into $r + cs$, any sensitivity to the yield goes to both GIRR and CSR, so the sovereign bond is charged twice rather than exempted from CSR.
> Bond-CDS basis must still be captured in CSR.

> [!question]- frtb-girr-repo | Where do fixed income repo rate sensitivities go?
> To GIRR, on a repo curve per currency (FAQ6 to MAR21.8).
> Equity repo is a separate equity risk factor with its own weights (MAR21.12, MAR21.77).

> [!question]- frtb-girr-jurisdictions | Name a GIRR difference between Basel, the EU, the UK and the US texts.
> The EU and UK write the $\sqrt 2$ reduction as "shall be", not as the bank discretion of MAR21.44 (CRR Article 325ae(3) as amended by Regulation (EU) 2024/1623; PRA Article 325ae(3)).
> The UK writes the tenor correlation as a formula rather than a rounded table.
> The US proposal allows the agency to add currencies to the specified list (section __.209(b)(1)(iv)).

## Further reading

- Basel Committee on Banking Supervision, Basel Framework, MAR21 (version effective 1 January 2023, last updated 23 March 2026), paragraphs 21.4 to 21.8 and 21.40 to 21.50, bis.org.
- Basel Committee on Banking Supervision, *Minimum capital requirements for market risk*, January 2019 (d457).
- Regulation (EU) 2024/1623 amending Regulation (EU) No 575/2013, point (170).
- PRA Rulebook, Market Risk: Advanced Standardised Approach (CRR) Part and Market Risk: Internal Model Approach (CRR) Part, version in force 1 January 2027.
- Federal Register 91 FR 14952 (27 March 2026), proposed section __.209.
- EBA, *Results from the 2025 market risk benchmarking exercise, Part 1 IMA*, EBA/REP/2026/11, June 2026.

## In this repo and The-Distinguished-Engineer

- [FRTB: Sensitivities-Based Method - Delta](../17-Regulatory-Capital-Basel-and-FRTB/07-FRTB-Sensitivities-Based-Method-Delta.md) - the overview layer.
- [Sensitivity Definitions and CRIF](04-Sensitivity-Definitions-and-CRIF.md) - how the PV01 ladder behind every number here is produced.
- [IMA: Expected Shortfall and Liquidity Horizons](14-IMA-Expected-Shortfall-and-Liquidity-Horizons.md) - the liquidity horizons behind the $\sqrt 2$.
- [FRTB Engine Capstone](28-FRTB-Engine-Capstone.md) - where GIRR delta sits in the full SA total.
- [code/frtb_05_girr_delta.py](code/frtb_05_girr_delta.py) - every number in this note; [code/frtb_engine/sa/params.py](code/frtb_engine/sa/params.py) and [code/frtb_engine/sa/sbm.py](code/frtb_engine/sa/sbm.py) - the parameters and the aggregation.
