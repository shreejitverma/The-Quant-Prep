---
type: concept
track: [quant-risk, quant-dev]
tier: advanced
status: solid
prereqs: [frtb-sensitivities-based-method-delta, frtb-sensitivities-based-method-vega-and-curvature]
est_hours: 6
sources: [Basel Framework MAR21 Standardised approach sensitivities-based method (version effective 1 January 2023 and last updated 23 March 2026 as read on bis.org on 4 December 2026), Basel Framework MAR20 Standardised approach general provisions and structure (version of 27 March 2020), ISDA Solutions Infohub page ISDA CRIF (isda.org as read on 4 December 2026), Giles and Glasserman (2006) Smoking adjoints fast Monte Carlo Greeks Risk 19(1), Capriotti (2011) Fast Greeks by algorithmic differentiation Journal of Computational Finance 14(3)]
---

# Sensitivity Definitions and CRIF

## TL;DR

- The sensitivities-based method starts from numbers the regulator defines exactly: a delta is a bump-and-revalue quotient with a prescribed bump (1 basis point absolute for rates, credit spreads and equity repo; 1% relative for equity, commodity and FX spot), not a textbook Greek (MAR21.19 to MAR21.24).
- Vega is the option's vega multiplied by its implied volatility (MAR21.25), and curvature is two full revaluations under an upward and a downward shock with the delta effect removed (MAR21.5).
- Every sensitivity must come from the pricing models the independent risk control unit uses to report risk or actual P&L (MAR21.17), in the reporting currency (MAR21.15), on the prescribed tenor grid.
- Bump-and-revalue costs one valuation per risk factor; adjoint algorithmic differentiation gives all first-order sensitivities for a small multiple of one valuation, but curvature is always a revaluation.
- A bumped delta and an analytic delta differ by a second-order term: 1.054% for the at-the-money call below, which is the gamma term $\frac{1}{2}\Gamma S^2 \times 1\%$ to leading order.
- CRIF is the ISDA column-based file format for exchanging risk data; this section's engine reads a CRIF-style file and rejects any row that is not a valid regulatory risk factor.

## Learning objectives

- State the delta, vega and curvature definition of MAR21 for each of the seven risk classes, with the bump size, the unit and the tenor grid.
- Convert a desk's PV01, CS01, delta and vega into regulatory sensitivities and weighted sensitivities.
- Compute $CVR_k^+$ and $CVR_k^-$ for an option and explain their signs.
- Compare bump-and-revalue, analytic Greeks and adjoint differentiation by cost and accuracy, and quantify the gap between them.
- Lay out sensitivities in a CRIF-style file and name the validation a capital engine must run on it.

## Core concepts

### The four rules that come before any formula

1. Sensitivities are expressed in the bank's reporting currency (MAR21.15).
2. A sensitivity is the change in the market value of the instrument when one risk factor is shifted and all others are held at their current level (MAR21.16).
3. Delta, vega and curvature must be based on instrument prices or pricing models that an independent risk control unit uses to report market risks or actual profits and losses to senior management (MAR21.17).
4. Those models must sit inside a prudent valuation framework that meets CAP50 (MAR21.18).

Rule 3 is the one that shapes systems.
The standardised approach does not come with its own pricing models: it reuses the bank's, so a capital number is only as good as the valuation behind it.
FAQ1 to MAR21.16 allows an alternative formulation of a sensitivity if the bank shows its supervisor that the result is very close to the prescribed one.

### Risk factors by class (MAR21.8 to MAR21.14)

| Risk class | Delta risk factors | Vega risk factors | Curvature risk factors |
| :--- | :--- | :--- | :--- |
| GIRR | Each risk-free curve per currency at 0.25, 0.5, 1, 2, 3, 5, 10, 15, 20 and 30 years; one flat inflation curve; one flat cross-currency basis curve | Implied volatility by option maturity and by residual maturity of the underlying, each on 0.5, 1, 3, 5 and 10 years | One per currency: all curves and tenors shifted in parallel |
| CSR non-securitisation | Issuer bond and CDS spread curves at 0.5, 1, 3, 5 and 10 years | Implied volatility by issuer and option maturity | One per issuer: bond and CDS curves are a single curve |
| CSR securitisation non-CTP | Tranche spread curves at the same five tenors | By tranche and option maturity | One per tranche |
| CSR securitisation CTP | Spread curves of the underlying names at the same five tenors | By name and option maturity | One per underlying name |
| Equity | Spot prices and repo rates | Implied volatility by issuer and option maturity (spot only) | Spot prices only |
| Commodity | Prices by commodity and delivery location at 0, 0.25, 0.5, 1, 2, 3, 5, 10, 15, 20 and 30 years | By commodity and option maturity | One per commodity: the whole curve shifted in parallel |
| FX | The exchange rate of each currency against the reporting currency | By currency pair and option maturity | Each currency against the reporting currency |

Details that are easy to miss:

- An OIS curve and a term-rate swap curve in the same currency are two curves, and so are two term-rate curves of different tenor and the onshore and offshore curves of one currency (MAR21.8(1)(c)).
- Inflation and cross-currency basis have no term structure: all sensitivities for a currency are added to one number (MAR21.8(2) and (3)), and FAQ3 to MAR21.8 allows tenor-level sensitivities to be summed.
- There is no curvature requirement for inflation and cross-currency basis (MAR21.8(5)(b)), and no vega or curvature requirement for equity repo rates (MAR21.12).
- Spot commodity positions go to the 0-year tenor and futures to the tenor of the contract (FAQ2 to MAR21.13).
- A trade between two non-reporting currencies has two FX risk factors, one for each currency against the reporting currency (MAR21.14(1)(a)).
- Sensitivities must be assigned to the prescribed tenors by linear interpolation or the method most consistent with the bank's pricing functions (footnote 3 to MAR21.8); capital may not be computed on internal tenors (FAQ2 to MAR21.8).
- Repo rates of fixed income funding trades are GIRR risk factors, with a repo curve per currency (FAQ6 to MAR21.8).

### Delta definitions (MAR21.19 to MAR21.24)

| Risk factor | Definition | Bump | Paragraph |
| :--- | :--- | :--- | :--- |
| GIRR tenor $t$ | $s_{k,r_t} = \dfrac{V_i(r_t + 0.0001, cs_t) - V_i(r_t, cs_t)}{0.0001}$ | 1 bp absolute | MAR21.19 |
| Credit spread tenor $t$ | $s_{k,cs_t} = \dfrac{V_i(r_t, cs_t + 0.0001) - V_i(r_t, cs_t)}{0.0001}$ | 1 bp absolute | MAR21.20 |
| Equity spot | $s_k = \dfrac{V_i(1.01\,EQ_k) - V_i(EQ_k)}{0.01}$ | 1% relative | MAR21.21 |
| Equity repo | $s_k = \dfrac{V_i(RTS_k + 0.0001) - V_i(RTS_k)}{0.0001}$ | 1 bp parallel shift of the repo term structure | MAR21.22 |
| Commodity | $s_k = \dfrac{V_i(1.01\,CTY_k) - V_i(CTY_k)}{0.01}$ | 1% relative | MAR21.23 |
| FX | $s_k = \dfrac{V_i(1.01\,FX_k) - V_i(FX_k)}{0.01}$ | 1% relative | MAR21.24 |

Units follow from the divisor.
A GIRR or CSR sensitivity is the value change per unit of rate, so it is the desk's PV01 or CS01 per basis point multiplied by 10,000, and the risk weight is a rate move (1.1% is 110 basis points).
An equity, commodity or FX sensitivity is the value change per 100% move, close to delta times spot times quantity, and the risk weight is a relative price move.
In MAR21.24, $FX_k$ is the price of one unit of the foreign currency in units of the reporting currency.
Where the bank has no counterparty-specific curve for a money market instrument, its PV01 may be used as a proxy for its CS01 (FAQ1 to MAR21.20).
Whether the PV01 is to zero rates or to market rates follows the pricing model of MAR21.17 (FAQ2 to MAR21.5).

### Vega (MAR21.25 to MAR21.30)

$$
s_k = \text{vega} \times \text{implied volatility}
$$

Vega is the change in the option's market value for a small change in its implied volatility $\sigma_i$, and both vega and the implied volatility must come from the independent risk control unit's models (MAR21.25).
Multiplying by the volatility turns an absolute vega into a sensitivity to a relative volatility move, so the vega risk weight, 100% for most classes and 77.78% for large-cap and index equities (MAR21.92), is a relative shock to volatility.

- Because vega is multiplied by its own volatility, the product is the same under a normal or a log-normal model; either may be used for GIRR and CSR, and the log-normal assumption is mandatory for equity, commodity and FX (MAR21.28 and its footnote 9).
- First-order sensitivities of options are computed with implied volatility either held constant (sticky strike) or following a sticky delta rule (MAR21.27).
- An option with no maturity goes to the longest prescribed maturity and also to the residual risk add-on; an option with no strike or barrier, or several, is mapped to the strikes and maturity used internally and also goes to the add-on (MAR21.26).
- Vega sensitivities ignore the impact of credit valuation adjustments (MAR21.30).
- A bank that measures vega differently for internal purposes may transform its numbers into the regulatory definition (MAR21.29).

### Curvature (MAR21.5, MAR21.98, MAR21.99)

For each curvature risk factor $k$ the bank revalues every instrument $i$ after an upward and a downward shock and removes what delta already explains:

$$
CVR_k^+ = -\sum_i \left\{ V_i\!\left(x_k^{RW(\text{Curvature})^+}\right) - V_i(x_k) - RW_k^{\text{Curvature}} \times s_{ik} \right\}
$$

$$
CVR_k^- = -\sum_i \left\{ V_i\!\left(x_k^{RW(\text{Curvature})^-}\right) - V_i(x_k) + RW_k^{\text{Curvature}} \times s_{ik} \right\}
$$

A positive $CVR$ is a loss beyond the delta estimate.

- The delta $s_{ik}$ is the same number used for the delta charge, computed with the same volatility assumptions (FAQ1 to MAR21.5).
- For FX and equity, $s_{ik}$ is the delta sensitivity; for GIRR, CSR and commodity it is the sum of the delta sensitivities to all tenors of the curve (MAR21.5(2)(f)).
- For FX and equity the shock is a relative shift equal to the delta risk weight (MAR21.98).
- For GIRR, CSR and commodity the shock is a parallel shift of all tenors by the highest delta risk weight of the bucket (MAR21.99); for commodities the shift is relative, so gold at 20% is repriced at 1.2 and 0.8 times every tenor price (FAQ1 to MAR21.99).
- A downward credit spread shock may be floored at a zero spread, with the risk weight in $CVR^-$ capped at the spread level (FAQ2 to MAR21.99); no floor is allowed for GIRR, where rates may go negative (FAQ7 to MAR21.8).
- For FX options that do not reference the reporting currency, $CVR^+$ and $CVR^-$ may be divided by 1.5 (MAR21.98).
- Curvature may be computed for all instruments, including linear ones, if done consistently and for the whole book (MAR21.2(4)); a linear payoff has zero curvature, so this changes nothing for them.

The text does not say whether the GIRR curvature shock uses the 1.7% of Table 1 or that weight divided by $\sqrt 2$ for a specified currency.
The engine carries the bank's election through, giving 1.20208% for USD, and flags it as a reading.

### Indices and funds (MAR21.31 to MAR21.37)

Index instruments and multi-underlying options are looked through for delta and curvature.
A bank may instead treat a listed, widely recognised equity or credit index as one risk factor when it can look through it, it has at least 20 constituents, no constituent exceeds 25%, the largest 10% of constituents are below 60% of the index and the constituents' market capitalisation is at least USD 40 billion (MAR21.31).
The index sensitivity then goes to a sector bucket if more than 75% of the index maps there, and otherwise to an index bucket (MAR21.33).
Delta and curvature must use the same choice (MAR21.32).
Vega for an index option uses the option's own implied volatility, without look-through (MAR21.38).

### How sensitivities are generated in practice

| Method | How | Cost for $n$ risk factors | Error |
| :--- | :--- | :--- | :--- |
| Bump-and-revalue | Reprice with each factor shifted | $n + 1$ valuations | The prescribed quantity itself for delta; for a derivative, a second-order term proportional to the bump |
| Analytic Greeks | Differentiate the pricing formula | One formula per Greek | None, but only where a closed form exists |
| Adjoint algorithmic differentiation (AAD) | Propagate derivatives backwards through the pricing code | A small multiple of one valuation, independent of $n$ | Machine precision for the derivative |

Bump-and-revalue reproduces the regulatory definition literally and works for any model, which is why it is the default for curvature: $CVR$ is a pair of full revaluations and no first-order method can supply it.
Adjoint differentiation exploits the fact that a price is one output of many inputs: one backward sweep gives the derivative to every input (Giles and Glasserman 2006; Capriotti 2011).
For the four-year bond below, bumping ten tenors needs 11 valuations, and one forward plus one backward sweep returns the same ladder.

The methods do not return the same number.
A bumped quotient is $V'(x) + \frac{1}{2}V''(x)h$ to second order, so it differs from the derivative by a convexity or gamma term.
MAR21.19 to MAR21.24 define the sensitivity as the quotient; a bank that reports the derivative relies on FAQ1 to MAR21.16 and must show the two are very close.

Practical consequences of MAR21.17:

- The curve construction, the interpolation and the volatility surface behind a capital sensitivity are those of the official end-of-day valuation, not a separate risk approximation.
- Sensitivities are produced on the pricing model's native risk factors (market quotes, pillar dates, surface nodes) and then projected onto the regulatory tenors, which is where the interpolation rule of footnote 3 applies.
- The delta in the curvature formula and the delta in the delta charge must be the same object, so a system cannot mix an adjoint delta in one and a bumped delta in the other.
- A trade that cannot be priced under the shocked market (a calibration failure at a 70% equity move) needs a documented fallback, because the shock size is not negotiable.

### CRIF: the interchange format

ISDA describes its Common Risk Interchange Format as an industry standard for the exchange of risk data, first built for the ISDA SIMM and since extended to the inputs of FRTB-SA, SA-CVA and SA-CCR capital calculations and their benchmarking (isda.org, read 4 December 2026).
It is a column-based, machine-readable file whose rules are set out in ISDA risk data standards for each model.
Those standards were not available for this note, so the file used here is CRIF-style: it keeps the familiar sensitivity columns and claims no conformance to an ISDA version.

| Column | Content |
| :--- | :--- |
| `Desk`, `TradeID` | Trading desk and trade |
| `RiskType` | Risk class and measure, for example `GIRR_DELTA`, `EQ_VEGA`, `FX_CURV`; also `DRC_NONSEC`, `DRC_SECNONCTP`, `DRC_SECCTP`, `RRAO_EXOTIC`, `RRAO_OTHER` |
| `Qualifier` | Currency, issuer, tranche, commodity or currency pair |
| `Bucket` | Regulatory bucket: a currency for GIRR and FX, a number elsewhere |
| `Label1` | Tenor, or option maturity for vega |
| `Label2` | Curve name, `INFLATION`, `XCCY`, `BOND` or `CDS`, `SPOT` or `REPO`, delivery location, or residual underlying maturity for GIRR vega |
| `Amount`, `AmountCurrency`, `AmountUSD` | The sensitivity and its currency |
| `CVRUp`, `CVRDown` | Curvature rows only: $CVR^+$ and $CVR^-$ |
| `Notional`, `PnL`, `MaturityYears`, `CreditQuality`, `Seniority`, `RiskWeight`, `Flag` | Default risk and residual risk rows |

The engine's reader (`frtb_engine/crif.py`) validates each row before any capital is computed and reports the row number: an unknown bucket, a missing or off-grid tenor, a curvature row that carries an `Amount`, a negative gross notional, an amount that cannot be expressed in the reporting currency.
A file format is an interface contract: netting, bucketing and risk weights belong to the engine, and the file carries only trade-level sensitivities that are already on regulatory risk factors.

## Worked examples

All numbers are printed and asserted by [code/frtb_04_sensitivities.py](code/frtb_04_sensitivities.py).
The portfolio and market data are hypothetical, and the reporting currency is USD.

### Example 1: a PV01 ladder three ways

A 100m four-year bond pays a 4% annual coupon and is discounted on a USD OIS zero curve plus a flat 120 bp issuer spread, with linear interpolation of zero rates between regulatory tenors.
Its value is 95,736,247.
Bumping each of the ten tenors by 1 basis point and dividing by 0.0001 gives:

| Tenor | $s_k$ (bump) | PV01 per bp |
| ---: | ---: | ---: |
| 1y | -3,793,330 | -379 |
| 2y | -7,223,514 | -722 |
| 3y | -180,080,365 | -18,008 |
| 5y | -169,768,897 | -16,977 |

The four-year cash flow sits between two vertices, so linear interpolation splits it evenly between 3y and 5y; no other tenor is touched.
The ladder takes 11 valuations.
A hand-written adjoint, one forward and one backward sweep, returns the exact derivatives, which sum to -360,902,519 against -360,866,106 for the bumps.
The largest gap is about 1.03 parts in 10,000 of the largest sensitivity, and the script checks that it equals the convexity term $\frac{1}{2}V''h$ tenor by tenor.
One parallel bump of the whole curve gives -360,832,155, a third number, because the convexity of a parallel move includes the cross terms between tenors.
With the $\sqrt 2$ election for USD, the 3y weighted sensitivity is $1.2\% / \sqrt 2 \times -180{,}080{,}365 = -1{,}528{,}033$.

### Example 2: the same bond's CS01

Shifting the issuer spread at each CSR tenor gives -7,405,268 at 1y, -183,692,302 at 3y and -169,768,897 at 5y.
As exact derivatives (the adjoint), the total equals the total PV01 sensitivity, -360,902,519, because a fixed-rate bond discounts at $r + cs$ and a parallel move in either curve is the same move; the bumped ladders sum to slightly different numbers because each carries its own convexity term.
The distribution differs: the CSR grid has no 2-year vertex, so the 2-year coupon is split between 1y and 3y.

### Example 3: a short equity call, all three measures

The desk is short 100,000 one-year at-the-money calls on TECHA: spot 100, volatility 30%, rate 4%, repo rate 0.5%.
The Black-Scholes price is 13.4499 and the position is worth -1,344,985.

- Delta: $(V(1.01 S) - V(S)) / 0.01 = -6{,}084{,}632$, against $\Delta \times S \times \text{quantity} = -6{,}021{,}190$.
  The bump is 1.054% larger in magnitude, which is the gamma term $\frac{1}{2}\Gamma S^2 \times 1\%$ to leading order.
- Repo: a 1 bp parallel shift divided by 0.0001 gives +6,020,250 (analytic +6,021,190).
  With a one-year maturity the analytic repo sensitivity is exactly the negative of the analytic delta sensitivity.
- Vega: a one volatility point bump gives a vega whose product with 30% is -1,149,076 (analytic -1,149,260).
- Curvature: TECHA is in bucket 8, so the shock is its 50% delta risk weight.

For the upward shock the delta estimate of the loss is $50\% \times 6{,}084{,}632 = 3{,}042{,}316$ and the actual loss is 4,084,548, so $CVR^+ = 1{,}042{,}232$.
For the downward shock the delta estimate of the gain is the same 3,042,316, but a short call can gain no more than its premium: the actual gain is 1,334,763, so $CVR^- = 1{,}707{,}554$.
The downward scenario is the worse one for a short call, which a gamma approximation ($\frac{1}{2}\Gamma (RW \cdot S)^2 = 1{,}596{,}194$, symmetric by construction) cannot show.
Shocked prices come from a second pricer that integrates the payoff numerically instead of using the closed form.

### Example 4: FX with and without the reporting currency

A six-month forward to buy EUR 10m against USD has one risk factor, EUR, with $s = 10{,}665{,}840$.
A six-month forward to buy EUR 10m against JPY at 160 has two for a USD bank: $s(\text{EUR}) = 10{,}665{,}840$ and $s(\text{JPY}) = -10{,}645{,}355$.
Both forwards are linear in each exchange rate, so the 1% bump reproduces the analytic value exactly.
The two EUR sensitivities net to one EUR risk factor before weighting.

### Example 5: a commodity forward has no curvature

A one-year forward on 100,000 barrels of WTI at 72, with the forward price at 75, has $s = 7{,}198{,}718$.
Shocking the price by the 35% bucket risk weight and removing $RW \times s$ leaves $CVR^+ = CVR^- = 0$ to rounding: the delta term explains a linear payoff completely.

### Example 6: GIRR curvature of a long bond

Shifting every USD tenor by $1.7\% / \sqrt 2 = 1.20208\%$ and removing the sum of the tenor deltas gives $CVR^+ = -99{,}662$ and $CVR^- = -103{,}756$.
Both are negative: a long bond is long convexity, so both shocks beat the delta estimate and there is no curvature charge.
The second-order estimate $-\frac{1}{2}V''RW^2 = -101{,}690$ sits between the two.

### Example 7: from sensitivities to a CRIF file to capital

The sensitivities above become 16 CRIF rows, for example:

```text
CREDIT,BOND-XYZ,GIRR_DELTA,USD,USD,1,OIS,-3793330.380320549,USD,-3793330.380320549,,,,,,,,,
CREDIT,BOND-XYZ,GIRR_CURV,USD,USD,,,,,,-99661.62521689758,-103755.9149463363,,,,,,,
EQD,TECHA-CALL,EQ_VEGA,TECHA,8,1,,-1149076.4949026655,USD,-1149076.4949026655,,,,,,,,,
```

Reading the file back gives an identical portfolio, and the engine returns under the medium scenario:

| Risk class | Measure | Capital |
| :--- | :--- | ---: |
| GIRR | Delta | 2,938,973 |
| GIRR | Curvature | 0 |
| CSR non-securitisation | Delta | 9,793,183 |
| Equity | Delta | 3,012,245 |
| Equity | Vega | 893,772 |
| Equity | Curvature | 1,707,554 |
| Commodity | Delta | 2,519,551 |
| FX | Delta | 1,824,410 |

The scenario totals are 22,689,689 (medium), 22,977,188 (high) and 22,351,366 (low), so the SbM requirement is 22,977,188 with high correlations binding: the book is directional.
Each line is checked by hand with parameters typed from MAR21.
Equity delta combines a spot weighted sensitivity of -3,042,316 (50%) and a repo weighted sensitivity of 30,101 (0.50%) at 99.9% correlation.
Equity vega is $55\% \times \sqrt 2 \times 1{,}149{,}076 = 893{,}772$.
FX delta combines EUR at 2,262,566 and JPY at -1,129,110 with $\gamma = 60\%$.

## Pitfalls

- Feeding a PV01 per basis point as $s_k$: the regulatory sensitivity is 10,000 times larger, because the quotient divides by 0.0001.
- Feeding delta in shares, or delta times spot for a 1-unit move, without checking it equals the 1% quotient divided by 0.01.
- Using an analytic delta in the delta charge and a bumped delta in the curvature formula; FAQ1 to MAR21.5 requires the same delta.
- Subtracting only one tenor's delta in GIRR, CSR or commodity curvature instead of the sum over the curve.
- Reporting vega without multiplying by implied volatility, or multiplying a normal vega by a log-normal volatility.
- Computing capital on internal tenors, or dropping a cash flow that falls between vertices instead of interpolating it.
- Treating an EUR/JPY trade of a USD bank as one risk factor.
- Approximating curvature with gamma: at a 50% shock the approximation is symmetric and the truth is not.
- Applying a zero floor to shocked interest rates; a floor is allowed only for credit spreads in curvature.
- Treating a file that parses as a file that is right: bucket assignment, the sign convention and the reporting currency need validation before aggregation.

## Interview questions

> [!question]- frtb-sens-pv01-definition | How does MAR21.19 define the GIRR delta sensitivity, and how does it relate to a desk's PV01?
> $s_{k,r_t} = (V_i(r_t + 0.0001, cs_t) - V_i(r_t, cs_t)) / 0.0001$: shift the risk-free rate at tenor $t$ by 1 basis point and divide the value change by 0.0001.
> The numerator is the desk's PV01 per basis point, so $s_k$ is PV01 times 10,000, the value change per unit of rate.
> The risk weight is then a rate move: 1.1% means 110 basis points.

> [!question]- frtb-sens-pv01-to-ws | A USD position has a 3-year PV01 of -18,008 per basis point. What is its regulatory sensitivity and its weighted sensitivity if the bank elects the square root of 2 reduction?
> $s_k = -18{,}008 / 0.0001 \approx -180{,}080{,}000$; the unrounded example value is -180,080,365.
> The 3-year risk weight is 1.2% (MAR21.42), divided by $\sqrt 2$ for a specified currency (MAR21.44), so $WS = 0.012 / \sqrt 2 \times -180{,}080{,}365 = -1{,}528{,}033$.

> [!question]- frtb-sens-equity-delta-units | What is the regulatory equity delta, and why is it not exactly delta times spot?
> $s_k = (V_i(1.01\,EQ_k) - V_i(EQ_k)) / 0.01$ (MAR21.21): a 1% relative bump divided by 0.01.
> To second order it equals $\Delta S + \frac{1}{2}\Gamma S^2 \times 0.01$ per unit.
> For a short position of 100,000 one-year at-the-money calls (spot 100, volatility 30%) the quotient is -6,084,632 against -6,021,190 for $\Delta S$, a 1.054% gap that is the gamma term.

> [!question]- frtb-sens-fd-gap | Your adjoint Greeks differ from the prescribed bump quotients by about 1%. Can you use them for capital?
> Only under FAQ1 to MAR21.16: an alternative formulation is acceptable if it comes from the independent risk control unit's pricing models and the bank shows its supervisor the results are very close to the prescribed formulation.
> The gap is not noise: a quotient with bump $h$ is $V' + \frac{1}{2}V''h$, so it is the second-order term and can be computed and reported.
> Whichever delta is used must also be the one in the curvature formula (FAQ1 to MAR21.5).

> [!question]- frtb-sens-vega-definition | How is the vega sensitivity defined, and why does the normal versus log-normal choice not matter for GIRR?
> $s_k = \text{vega} \times \text{implied volatility}$ (MAR21.25).
> Vega times its own volatility is the value change for a relative move in volatility, and that product is the same whether volatility is quoted as normal or log-normal (footnote 9 to MAR21.28).
> GIRR and CSR may therefore use either; equity, commodity and FX must use log-normal (MAR21.28).

> [!question]- frtb-sens-vega-number | A short one-year call position on a large-cap advanced-economy stock has vega times implied volatility of -1,149,076. What is its vega capital on its own?
> $893{,}772$.
> The stock is in bucket 8, so the 20-day liquidity horizon applies and $RW = \min(55\% \times \sqrt{20/10}, 100\%) = 77.78\%$ (MAR21.92).
> With one risk factor, $K_b = |WS| = 0.55 \times \sqrt 2 \times 1{,}149{,}076 = 893{,}772$.

> [!question]- frtb-sens-cvr-formula | Write the curvature risk position for the upward shock and explain each term.
> $CVR_k^+ = -\sum_i \{ V_i(x_k^{RW^+}) - V_i(x_k) - RW_k^{\text{Curvature}} \times s_{ik} \}$ (MAR21.5(2)).
> The first two terms are the full revaluation P&L under the upward shock, the third is what the delta sensitivity predicts for that shock, and the leading minus sign makes a loss beyond delta positive.
> The downward version adds $RW \times s_{ik}$ instead of subtracting it.

> [!question]- frtb-sens-cvr-short-call | For a short at-the-money call with a 50% shock, which curvature scenario is worse and why?
> The downward one: $CVR^- = 1{,}707{,}554$ against $CVR^+ = 1{,}042{,}232$ in the example.
> Up: delta predicts a loss of 3,042,316 and the actual loss is 4,084,548, a shortfall of 1,042,232.
> Down: delta predicts a gain of 3,042,316, but the option can only fall to zero, so the actual gain is 1,334,763 and the shortfall is 1,707,554.
> A gamma approximation gives the same number both ways and misses this.

> [!question]- frtb-sens-cvr-linear-zero | What is the curvature risk position of a commodity forward?
> Zero in both scenarios.
> The payoff is linear in the price, so the revaluation P&L under the shock equals $RW \times s$ exactly and the bracket in the $CVR$ formula vanishes.
> This is why MAR21.2(4) can let a bank include linear instruments in curvature without changing their charge.

> [!question]- frtb-sens-curvature-shock-sizes | How large is the curvature shock in each risk class?
> FX and equity: a relative shift equal to the delta risk weight of the risk factor (MAR21.98).
> GIRR, CSR and commodity: a parallel shift of all tenors of the curve by the highest delta risk weight of the bucket (MAR21.99).
> For GIRR that is the 1.7% of the 0.25-year tenor, or 1.2021% after the $\sqrt 2$ election for a specified currency, the engine's reading of a point the text leaves open; for commodities the shift is relative, so gold is repriced at 1.2 and 0.8 times each tenor price (FAQ1 to MAR21.99).

> [!question]- frtb-sens-curvature-which-delta | Which delta is subtracted in the curvature formula?
> The same delta used in the delta charge, computed under the same assumptions (FAQ1 to MAR21.5).
> For FX and equity it is the delta sensitivity to the risk factor; for GIRR, CSR and commodity it is the sum of the delta sensitivities to all tenors of the curve (MAR21.5(2)(f)).
> Using one tenor's delta, or a delta from another model, leaves first-order risk inside the curvature number.

> [!question]- frtb-sens-fx-non-reporting-pair | A USD-reporting bank holds an EUR/JPY forward. What are its FX delta risk factors?
> Two: EUR against USD and JPY against USD (MAR21.14(1)(a)).
> For a forward to buy EUR 10m against JPY the sensitivities are $s(\text{EUR}) = +10{,}665{,}840$ and $s(\text{JPY}) = -10{,}645{,}355$ in the example.
> They enter separate FX buckets, each netted with every other exposure to that currency.

> [!question]- frtb-sens-reporting-currency | In which currency are sensitivities expressed, and what is the base currency alternative?
> The bank's reporting currency (MAR21.15).
> With supervisory approval FX risk may instead be measured against a single base currency, provided the bank also captures the translation risk between the base and the reporting currency and converts the result at the spot rate (MAR21.14(1)(b) to (d)).

> [!question]- frtb-sens-tenor-mapping | A swap has a cash flow at 4 years, which is not a GIRR tenor. Where does its sensitivity go?
> To the neighbouring vertices, 3y and 5y, by linear interpolation or the method most consistent with the bank's pricing functions (footnote 3 to MAR21.8).
> With linear interpolation of zero rates the 4-year flow splits evenly, which is why the example ladder has -180,080,365 at 3y and -169,768,897 at 5y.
> Capital cannot be computed on internal tenors (FAQ2 to MAR21.8).

> [!question]- frtb-sens-bump-vs-aad-cost | Compare the cost of bump-and-revalue and adjoint differentiation for a GIRR delta ladder.
> Bump-and-revalue needs one base valuation plus one per risk factor: 11 valuations for the ten GIRR tenors of one curve.
> An adjoint computes all first-order sensitivities in one forward and one backward sweep, a small multiple of one valuation regardless of the number of inputs.
> Curvature gains nothing from adjoints: it is defined by two full revaluations.

> [!question]- frtb-sens-pricing-model-source | Which pricing models may be used to produce SbM sensitivities?
> Those that an independent risk control unit uses to report market risks or actual profits and losses to senior management (MAR21.17).
> The standardised approach assumes those models are an appropriate basis for capital, so the bank must have a prudent valuation framework meeting CAP50 (MAR21.18).
> A separate, simplified model built only for capital would not satisfy this.

> [!question]- frtb-sens-bond-pv01-equals-cs01 | For a fixed-rate bond, how do total PV01 and total CS01 compare, and do their ladders match?
> The totals are equal: the bond discounts at $r + cs$, so a parallel move in either curve changes the value identically (-360,902,519 for both in the example, as exact derivatives).
> The ladders differ because the grids differ: GIRR has a 2-year vertex and CSR does not, so the 2-year coupon is split between the 1-year and 3-year CSR tenors.

> [!question]- frtb-sens-repo-sensitivity | How is the equity repo sensitivity defined, and which measures apply to it?
> A parallel shift of the equity's repo term structure by 1 basis point, with the value change divided by 0.0001 (MAR21.22).
> Repo rates carry a delta requirement only: there is no vega and no curvature requirement for equity repo rates (MAR21.12).
> The repo risk weight is one hundredth of the spot weight in each bucket (MAR21.77).

> [!question]- frtb-sens-sticky | What volatility assumption applies when computing an option's delta for the SbM?
> Either implied volatility stays constant, the sticky strike approach, or it follows a sticky delta rule under which volatility does not vary for a given delta (MAR21.27).
> The choice changes delta for skewed surfaces, and the curvature revaluation must use the same assumption as the delta (FAQ1 to MAR21.5).

> [!question]- frtb-sens-inflation-xccy | How are inflation and cross-currency basis treated as GIRR risk factors?
> Each is one flat risk factor per currency with no term structure, so all sensitivities are added to a single number (MAR21.8(2) and (3)).
> Both carry a 1.6% risk weight (MAR21.43), and neither has a curvature requirement (MAR21.8(5)(b)).
> Cross-currency basis is measured over USD or over EUR, never both (MAR21.8(3)(a) and (b)).

> [!question]- frtb-sens-index-lookthrough | When may a bank skip look-through for an equity or credit index?
> When the index is listed and widely recognised, can be looked through, has at least 20 constituents, has no constituent above 25%, has its largest 10% of constituents below 60% of the index and has total constituent market capitalisation of at least USD 40 billion (MAR21.31).
> The single index sensitivity then maps to a sector bucket if more than 75% of the index belongs there, and otherwise to an index bucket (MAR21.33).

> [!question]- frtb-sens-crif-columns | What is CRIF and what must a capital engine check before using a CRIF file?
> The ISDA Common Risk Interchange Format: a column-based file of trade-level risk data, built for the ISDA SIMM and extended to standardised capital models including FRTB-SA.
> The core sensitivity columns are the risk type, qualifier, bucket, two labels and the amount with its currency.
> Before aggregating, the engine must check that each row is a valid regulatory risk factor: a known bucket, a tenor on the prescribed grid, the right label for the risk type, the sign and unit convention, and an amount in the reporting currency.

## Further reading

- Basel Committee on Banking Supervision, Basel Framework, MAR21 (version effective 1 January 2023, last updated 23 March 2026), paragraphs 21.5 and 21.8 to 21.38, bis.org.
- Basel Committee on Banking Supervision, *Minimum capital requirements for market risk*, January 2019 (d457).
- ISDA, *ISDA CRIF* (Solutions Infohub, isda.org) and the ISDA risk data standards for each model.
- Mike Giles and Paul Glasserman, "Smoking adjoints: fast Monte Carlo Greeks", *Risk*, January 2006.
- Luca Capriotti, "Fast Greeks by algorithmic differentiation", *Journal of Computational Finance* 14(3), 2011.

## In this repo and The-Distinguished-Engineer

- [FRTB: Sensitivities-Based Method - Delta](../17-Regulatory-Capital-Basel-and-FRTB/07-FRTB-Sensitivities-Based-Method-Delta.md) and [Vega and Curvature](../17-Regulatory-Capital-Basel-and-FRTB/08-FRTB-Sensitivities-Based-Method-Vega-and-Curvature.md) - the overview layer.
- [Sensitivities and Revaluation](../11-Risk-and-Trading/12-Sensitivities-and-Revaluation.md) - bump-and-revalue and AAD in general.
- [The Greeks](../05-Derivatives-and-Volatility/05-The-Greeks.md) - the analytic Greeks used as the independent route.
- [code/frtb_04_sensitivities.py](code/frtb_04_sensitivities.py) - every number in this note.
- [code/frtb_engine/crif.py](code/frtb_engine/crif.py) and [code/frtb_engine/sa/sbm.py](code/frtb_engine/sa/sbm.py) - the reader, the validation and the risk factor conventions.
- [FRTB Engine Capstone](28-FRTB-Engine-Capstone.md) - the same pipeline on a multi-desk portfolio.
