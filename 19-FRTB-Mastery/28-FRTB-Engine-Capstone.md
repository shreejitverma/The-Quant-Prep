---
type: concept
track: [quant-risk, quant-dev]
tier: senior
status: solid
prereqs: [frtb-sensitivities-based-method-delta, frtb-sensitivities-based-method-vega-and-curvature, frtb-default-risk-charge-and-residual-risk-add-on, sensitivity-definitions-and-crif]
est_hours: 10
sources: [Basel Framework MAR20 Standardised approach general provisions and structure (version of 27 March 2020 as read on bis.org on 4 December 2026), Basel Framework MAR21 Standardised approach sensitivities-based method (version effective 1 January 2023 and last updated 23 March 2026 as read on bis.org on 4 December 2026), Basel Framework MAR22 Standardised approach default risk capital requirement (version of 27 March 2020), Basel Framework MAR23 Standardised approach residual risk add-on (version of 27 March 2020), Basel Framework MAR40 Simplified standardised approach (version last updated 5 July 2024), ISDA Solutions Infohub page ISDA CRIF (isda.org as read on 4 December 2026)]
---

# FRTB Engine Capstone

## TL;DR

- The engine in `code/frtb_engine/` turns a CRIF-style file into standardised approach capital with a full drill-down: scenario, risk class, measure, bucket, risk factor.
- On the hypothetical five-desk sample portfolio the result is SbM 91,462,085 + DRC 9,226,518 + RRAO 745,000 = 101,433,603, and RWA of 1,267,920,044.
- The correlation scenario is chosen once for the whole portfolio: low correlations bind here, although GIRR delta alone is largest under high correlations.
- Diversification exists only inside a risk class: the SbM is a simple sum across risk classes and measures, and the three SA components are a simple sum too.
- The prescribed correlation matrices are not all positive semidefinite, so the floor at zero inside the square root and the alternative specification are part of the calculation, not edge cases.
- The standardised approach is not sub-additive across desks: here the bank's DRC is larger than the sum of the desks' DRCs.

## Learning objectives

- Trace any standardised capital number from the total down to the trade-level sensitivities that produced it.
- Explain the architecture of an SA engine: parameters, validation, netting, aggregation, results.
- Reproduce a bucket-level risk position, a DRC bucket and an RRAO by hand from a CRIF file.
- Explain where the regulatory text leaves room and how an engine should record its reading.
- Design independent-oracle tests for a capital engine and extend the engine safely.

## Core concepts

### The engine at a glance

```mermaid
flowchart LR
    crif["CRIF-style CSV<br/>crif.py"] --> val["Validate each row<br/>sbm.factor_key"]
    val --> net["Net per risk factor<br/>MAR21.4(2)"]
    net --> ws["Weight: WS = RW x s<br/>params.py"]
    ws --> kb["Within bucket: K_b, S_b<br/>rho, 3 scenarios"]
    kb --> rc["Across buckets<br/>gamma, 3 scenarios"]
    rc --> sbm["SbM = max over scenarios<br/>MAR21.7"]
    crif --> drc["DRC: JTD, netting, HBR<br/>drc.py"]
    crif --> rrao["RRAO: gross notional<br/>rrao.py"]
    sbm --> sa["SA = SbM + DRC + RRAO<br/>capital.py"]
    drc --> sa
    rrao --> sa
```

| Module | Role | Basel reference |
| :--- | :--- | :--- |
| `core.py` | Enums, the `Sensitivity` record and immutable result objects | MAR21.1 |
| `sa/params.py` | Every prescribed table, each with its paragraph | MAR21.39 to MAR21.101, MAR22, MAR23, MAR40 |
| `sa/sbm.py` | Validation, netting, risk weights, correlations, aggregation, scenarios | MAR21.4 to MAR21.7 |
| `sa/drc.py` | Gross and net jump-to-default, hedge benefit ratio, three default risk classes | MAR22 |
| `sa/rrao.py` | Residual risk add-on with its exclusions | MAR23 |
| `sa/ssa.py` | Simplified standardised approach and its scaling factors | MAR40 |
| `sa/capital.py` | The total, RWA and desk-level standalone charges | MAR20.1, MAR20.4, MAR21.7 |
| `crif.py` | CRIF-style reader and writer with row-level errors | - |

Design choices that matter:

- Parameters are data, not logic: `params.py` holds tables and one-line formulas, and each carries its paragraph so a reviewer can check it against the text.
- Validation happens once, at the boundary: a sensitivity that reaches the aggregation is a valid regulatory risk factor.
- Results are immutable and complete: a `CapitalResult` contains every scenario, measure, bucket and factor, so no number needs to be recomputed to be explained.
- Bank elections are explicit configuration (`SbmConfig`): the reporting currency, the $\sqrt 2$ reductions of MAR21.44 and MAR21.88, the covered bond weight of MAR21.53 footnote 17 and the FX curvature scalar of MAR21.98.

### What the aggregation actually computes

Within a bucket (MAR21.4(4)):

$$
K_b = \sqrt{\max\Bigl(0, \sum_k WS_k^2 + \sum_k \sum_{l \ne k} \rho_{kl}\, WS_k\, WS_l\Bigr)}, \qquad S_b = \sum_k WS_k
$$

Across buckets (MAR21.4(5)):

$$
\text{Delta (or vega)} = \sqrt{\sum_b K_b^2 + \sum_b \sum_{c \ne b} \gamma_{bc}\, S_b\, S_c}
$$

If the argument is negative, $S_b$ is replaced by $\max(\min(\sum_k WS_k, K_b), -K_b)$ (MAR21.4(5)(b)).
Curvature uses $CVR^+$ and $CVR^-$ in place of weighted sensitivities, takes the worse of the two scenarios per bucket and switches off cross terms between two negative positions with $\psi$ (MAR21.5(3) and (4)).
Every aggregation is run under medium, high ($\min(1.25\rho, 1)$) and low ($\max(2\rho - 1, 0.75\rho)$) correlations, the charges of all risk classes and measures are added per scenario, and the largest total is the requirement (MAR21.6, MAR21.7).

### The matrices are not always valid

The text prescribes correlations pair by pair, and nothing makes the resulting matrix positive semidefinite.
`tests/test_sa_params.py` computes the eigenvalues and records the facts:

| Matrix | Smallest eigenvalue | Consequence |
| :--- | ---: | :--- |
| GIRR tenor correlations, Table 2 as published | -0.1651 (a second one at -0.1061) | $K_b^2$ can be negative: the floor at zero is needed |
| CSR non-securitisation $\gamma$, 18 buckets, medium | -0.2203 | The across-bucket argument can be negative |
| CSR non-securitisation $\gamma$, high | -0.5254 | Same, more often |
| CSR non-securitisation $\gamma$, low | +0.0848 | Valid |
| Equity $\gamma$, 13 buckets, high | -0.2309 | The across-bucket argument can be negative |
| Commodity $\gamma$, all scenarios | positive | Valid |

A concrete witness for Table 2: weighted sensitivities of -1, +1, +1, -1, -1, -1, +1, +1 at the 0.25y, 1y, 2y, 5y, 10y, 15y, 20y and 30y tenors give a quadratic form of -1.044.
The capital for that bucket is zero, although every position is open.
The 40% floor in the formula is not the cause: the kernel $e^{-\theta |T_k - T_l| / \min(T_k, T_l)}$ is not positive definite even without it.
An engine must therefore floor $K_b^2$ at zero as MAR21.4(4) says, apply the alternative specification, and flag any case where the across-bucket argument stays negative, because the text does not say what to do then.

### Where the text leaves room

Each of these is a reading, recorded in the module docstrings and applied in one place:

- Curvature correlations are the squared delta correlations, and the high and low scenarios are applied to the squared value (MAR21.100, MAR21.101).
- FX vega uses one bucket per currency pair, because the vega risk factor of MAR21.14(2) is a pair while MAR21.91 points back to the delta buckets.
- The GIRR curvature shock carries the $\sqrt 2$ election of MAR21.44 (MAR21.99 says "highest prescribed delta risk weight").
- The simple-sum treatment of the CSR non-CTP other-sector bucket (MAR21.71) is applied to vega and curvature as well as delta.
- The GIRR tenor correlation is the unrounded footnote formula, of which Table 2 is the 0.1% rounding; the vega risk weight for large-cap equities is $55\% \times \sqrt 2 = 77.7817\%$, published as 77.78%.
- Securitisation default risk weights are inputs: MAR22.34 and MAR22.42 take them from the banking book securitisation framework.

Two footnote formulas (footnote 13 to MAR21.46 and footnote 24 to MAR21.92) are images that the bis.org page did not serve on 4 December 2026.
The tables they generate are served, and the tests confirm that the formulas reproduce every published entry.

### How the engine is tested

- Parameter tests re-derive every formula-driven table and compare it with the published literals, and compare all shared tables with the section 17 overview script (no discrepancy was found).
- A brute-force aggregator with explicit loops and correlation rules typed again from the text is compared with the engine for every risk class and scenario.
- Hand-calculated portfolios pin individual rules: the alternative specification, $\psi$, the other-sector buckets, the FX scalar, the three-month floor in DRC.
- DRC offsetting by seniority is compared with a minimum-cut formula in exact fractions over hundreds of random books.
- Properties: capital scales linearly, does not depend on row order, and delta and vega are unchanged when every sign flips.
- Text examples are reproduced: the FX shorthand example of MAR40.61 (26.8) and the footnote correlations of MAR21.54 and MAR21.83.

### Where the internal models approach plugs in

The IMA half of the engine (`frtb_engine/ima/`) imports the types in `core.py` and needs three things from the standardised side, all served by `sa/capital.py`:

- the SA requirement of each IMA-eligible desk as a standalone portfolio (MAR11.8(2)) (`standardised_by_desk`), with the scenario maximum taken desk by desk (MAR21.7(2)(b));
- the SA requirement of the desks outside model scope as one portfolio (`standardised_capital(portfolio.for_desks(...))`, MAR33.40);
- the SA requirement of all desks together, which is calculated and reported monthly whatever the model status (MAR20.2).

Nothing in `sa/` imports `ima/`, so the standardised engine runs alone.

## Worked examples

Every number is printed and asserted by [code/frtb_28_capstone.py](code/frtb_28_capstone.py) from [code/data/frtb_sample_crif.csv](code/data/frtb_sample_crif.csv).
The portfolio is hypothetical: five desks (RATES, CREDIT, EQD, FXO, COMM), 49 trades and 96 rows, with USD as the reporting currency and both $\sqrt 2$ elections taken.

### Example 1: load and validate

The file holds 72 sensitivities, 18 default risk rows and 6 residual risk rows.
Five rows are quoted in EUR with `AmountUSD` alongside, and a USD bank takes `AmountUSD`.
Corrupting one row at a time shows the validation:

```text
CRIF row 24: unknown bucket '19' for CSR_NS
CRIF row 2: GIRR tenor '7' is not a prescribed vertex (0.25, 0.5, 1, 2, 3, 5, 10, 15, 20, 30)
CRIF row 2: missing tenor
```

### Example 2: the SbM drill-down

| Risk class | Measure | Medium | High | Low |
| :--- | :--- | ---: | ---: | ---: |
| GIRR | Delta | 12,450,138 | 12,551,494 | 12,347,950 |
| GIRR | Vega | 5,307,369 | 3,358,571 | 6,712,401 |
| GIRR | Curvature | 5,722,325 | 5,677,037 | 5,767,257 |
| CSR non-securitisation | Delta | 10,193,946 | 9,123,933 | 11,161,852 |
| CSR non-securitisation | Vega | 1,900,000 | 1,900,000 | 1,900,000 |
| CSR non-securitisation | Curvature | 350,000 | 350,000 | 350,000 |
| CSR securitisation non-CTP | Delta | 3,161,765 | 3,161,765 | 3,161,765 |
| CSR securitisation CTP | Delta | 3,000,000 | 3,069,507 | 2,928,844 |
| Equity | Delta | 12,115,105 | 11,277,456 | 12,898,471 |
| Equity | Vega | 4,174,287 | 3,896,771 | 4,434,469 |
| Equity | Curvature | 4,399,659 | 4,348,132 | 4,450,590 |
| Commodity | Delta | 5,329,516 | 4,773,625 | 5,832,666 |
| Commodity | Vega | 1,300,000 | 1,300,000 | 1,300,000 |
| Commodity | Curvature | 1,100,000 | 1,100,000 | 1,100,000 |
| FX | Delta | 11,563,434 | 9,937,712 | 12,987,220 |
| FX | Vega | 2,098,943 | 2,158,703 | 2,037,430 |
| FX | Curvature | 2,131,666 | 2,171,405 | 2,091,172 |
| **Scenario total** | | **86,298,153** | **80,156,112** | **91,462,085** |

The requirement is the low-scenario total, 91,462,085.
The script recomputes all 51 cells from the CSV rows with plain loops over the raw formulas and matches each one.

Three things to read off the table:

- The scenario is chosen for the portfolio.
  GIRR delta, CTP delta, FX vega and FX curvature are larger under high correlations, but the bank does not get to pick per line.
  Taking each risk class's own worst scenario would give 91,602,749, which is 140,664 more than the rule.
- Lines with one risk factor, such as CSR vega and commodity vega, do not move with the scenario at all.
- CSR non-CTP delta is 3,161,765 in every scenario: one risk factor per bucket and $\gamma = 0$ (MAR21.70) give $\sqrt{2{,}790{,}000^2 + 1{,}487{,}500^2}$, from 0.9% of 310m in bucket 1 and $1.4\% \times 1.25$ of 85m in bucket 16.

By risk class, the low scenario splits into GIRR 24,827,608, CSR non-securitisation 13,411,852, CSR non-CTP 3,161,765, CSR CTP 2,928,844, equity 21,783,530, commodity 8,232,666 and FX 17,115,821.

### Example 3: trace GIRR delta to its inputs

The USD bucket after netting across desks:

| Curve | Tenor | $s_k$ | RW | $WS_k$ |
| :--- | ---: | ---: | ---: | ---: |
| INFLATION | - | 260,000,000 | 1.1314% | 2,941,564 |
| OIS | 0.25 | 40,000,000 | 1.2021% | 480,833 |
| OIS | 1 | -310,000,000 | 1.1314% | -3,507,250 |
| OIS | 2 | -1,450,000,000 | 0.9192% | -13,328,963 |
| IBOR3M | 2 | 380,000,000 | 0.9192% | 3,493,107 |
| OIS | 3 | -45,000,000 | 0.8485% | -381,838 |
| OIS | 5 | 2,390,000,000 | 0.7778% | 18,589,837 |
| IBOR3M | 5 | -420,000,000 | 0.7778% | -3,266,833 |
| OIS | 10 | -1,995,000,000 | 0.7778% | -15,517,458 |
| OIS | 30 | 520,000,000 | 0.7778% | 4,044,651 |

The 5-year OIS sensitivity is the RATES desk's 2,600m less the CREDIT desk's 210m of bond PV01: netting is by risk factor across the whole portfolio (MAR21.4(2)).
Every risk weight is the Table 1 value divided by $\sqrt 2$, because USD is a specified currency.
The weighted sensitivities sum to $S_{USD} = -6{,}452{,}349$, and with the correlations of MAR21.45 to MAR21.48 the bucket gives $K_{USD} = 9{,}384{,}917$ (medium), 9,662,784 (high) and 9,098,568 (low).
The sum of absolute weighted sensitivities is 65,552,334, so netting and correlation keep 14.3% of it.

The other two buckets are BRL with $K = 4{,}186{,}243$ and $S = -3{,}450{,}000$, and EUR with $K = 6{,}055{,}310$ and $S = 961{,}665$.
BRL is neither specified nor the reporting currency, so it keeps the full 1.2% and 1.1%.
The EUR cross-currency basis factor, with a weighted sensitivity of -3,846,661, has zero correlation with everything else (MAR21.49), so $K_{EUR}^2$ is the rates part plus that number squared.
With $\gamma = 50\%$ (MAR21.50):

$$
\text{GIRR delta} = \sqrt{\textstyle\sum_b K_b^2 + 2 \times 0.5\,(S_{BRL} S_{EUR} + S_{BRL} S_{USD} + S_{EUR} S_{USD})} = 12{,}450{,}138
$$

### Example 4: FX delta and an equity bucket by hand

FX nets to EUR 128m (88m and 23m on FXO, 17m on EQD), JPY -87m and BRL 19m.
All three pairs against USD are specified, so the risk weight is $15\% / \sqrt 2 = 10.6066\%$ and the weighted sensitivities are 13,576,450, -9,227,743 and 2,015,254.
With $\gamma = 60\%$ the charge is 11,563,434 (medium), 9,937,712 (high) and 12,987,220 (low).
Long EUR against short JPY is a partial hedge, so the low scenario is the worst.

Equity bucket 8 holds TECHA spot (net -14m, weighted -7,000,000), TECHA repo (weighted 275,000) and TECHB spot (weighted 10,500,000).
The correlations are 99.9% between TECHA spot and its repo, 25% between the two spots and $25\% \times 99.9\%$ between TECHA repo and TECHB spot (MAR21.78), giving $K_8 = 10{,}962{,}289$ and $S_8 = 3{,}775{,}000$.

Equity curvature shows $\psi$ at work.
In bucket 8, TECHA has $CVR^+ = 4.6$m and TECHB has $CVR^+ = -0.6$m, with correlation $0.25^2$: $K_8^+ = 4{,}562{,}346$ against $K_8^- = 1{,}750{,}357$, so the upward scenario is selected.
Bucket 12 (SPX) is long gamma, with both $CVR$ values negative: $K_{12} = 0$, the tie is resolved to the upward scenario and $S_{12} = -900{,}000$.
That negative $S_{12}$ still enters the cross term, because only one of the pair is negative, and the charge falls from 4,562,346 to 4,399,659.

### Example 5: default risk

Corporates bucket, net JTD per obligor after LGD, P&L, maturity scaling and offsetting:

| Obligor | Net JTD | RW | RW x JTD |
| :--- | ---: | ---: | ---: |
| BANKA | 2,950,000 | 3% | 88,500 |
| BANKB | 9,000,000 | 6% | 540,000 |
| MINERCO | 13,000,000 | 6% | 780,000 |
| HYRETAIL | 8,300,000 | 15% | 1,245,000 |
| RETAILCO | 17,000,000 | 6% | 1,020,000 |
| EMSMALLCO | 6,000,000 | 15% | 900,000 |
| HYBANK | -9,600,000 | 30% | -2,880,000 |
| TECHA | -19,000,000 | 2% | -380,000 |

- BANKA: a 40m senior bond marked 1.2m below par is a JTD of $0.75 \times 40 - 1.2 = 28.8$m, and 35m of bought CDS protection with a 0.4m gain is -25.85m; same seniority, so they offset to 2.95m.
- TECHA: 48m of stock held at the three-month maturity the bank elected (MAR22.16) counts for 12m, against a one-year short of 31m through options: the name is net short 19m.
- Net long is 56,250,000 and net short 28,600,000, so $HBR = 56.25 / 84.85 = 0.66293$ (MAR22.23).
- $DRC = 4{,}573{,}500 - 0.66293 \times 3{,}260{,}000 = 2{,}412{,}333$ (MAR22.25).

Sovereigns: USGOV has a JTD of 114,500,000 at a 0% weight under the national discretion of MAR22.7, and BRGOV 15,900,000 at 15%, giving 2,385,000.
Securitisations outside the CTP: a 21m CLO tranche less a six-month 6m short in the same tranche counted at half (18m at 11%) gives 1,980,000, and a 64m RMBS tranche at 1.6% gives 1,024,000; the total is 3,004,000.
CTP: the portfolio-wide ratio is $HBR_{ctp} = 26 / 81 = 0.32099$, so the CDX bucket is $2{,}340{,}000 - 0.32099 \times 2{,}400{,}000 = 1{,}569{,}630$ and the short-only iTraxx bucket is -288,889; negative buckets count at half, so the total is $1{,}569{,}630 - 0.5 \times 288{,}889 = 1{,}425{,}185$ (MAR22.44, MAR22.45).
The three classes add with no diversification (MAR22.4): $4{,}797{,}333 + 3{,}004{,}000 + 1{,}425{,}185 = 9{,}226{,}518$.

### Example 6: residual risk

| Trade | Kind | Gross notional | Add-on |
| :--- | :--- | ---: | ---: |
| TECHA-BARRIER | Other | 120,000,000 | 120,000 |
| BASKET-BESTOF | Other | 75,000,000 | 75,000 |
| BASKET-BESTOF-B2B | Other | 75,000,000 | excluded: back-to-back |
| LISTED-DIGITAL | Other | 50,000,000 | excluded: listed |
| VARIANCE-SWAP | Exotic | 30,000,000 | 300,000 |
| LONGEVITY-SWAP | Exotic | 25,000,000 | 250,000 |

$RRAO = 0.1\% \times 195\text{m} + 1.0\% \times 55\text{m} = 745{,}000$ (MAR23.8).
A listed instrument is excluded only from the other-residual-risk category; with an exotic underlying it stays in (MAR23.7).

### Example 7: the total and the desks

The SbM, DRC and RRAO components above give $SA = 101{,}433{,}603$ and $RWA = 1{,}267{,}920{,}044$, both calculated before rounding (MAR20.1, MAR20.4).

| Desk | SbM | DRC | RRAO | SA standalone |
| :--- | ---: | ---: | ---: | ---: |
| COMM | 8,232,666 | 0 | 0 | 8,232,666 |
| CREDIT | 22,207,479 | 4,847,913 | 0 | 27,055,392 |
| EQD | 23,586,652 | 1,711,905 | 495,000 | 25,793,557 |
| FXO | 15,733,068 | 0 | 0 | 15,733,068 |
| RATES | 23,197,668 | 2,385,000 | 250,000 | 25,832,668 |
| **Sum** | 92,957,531 | 8,944,817 | 745,000 | **102,647,349** |

The desks sum to 102,647,349, which is 1,213,745 (1.2%) above the bank.
That small figure hides two opposite effects.
SbM is 1,495,446 lower for the bank, because the CREDIT desk's bond PV01 nets against the RATES desk in GIRR and the EQD desk's EUR exposure joins the FXO desk's in FX.
DRC is 281,701 higher for the bank than for the desks added together: the bank has one corporates bucket and one hedge benefit ratio of 0.66293, against 0.77596 on the CREDIT desk alone and 0.54762 on the EQD desk alone.
The CREDIT desk's HYBANK short, weighted at 2,880,000, loses hedge benefit at bank level, and the EQD desk's TECHA short, weighted at only 380,000, gains some; the first effect dominates.
RRAO has no netting and is exactly additive.

### Example 8: what-ifs

Without the two $\sqrt 2$ elections the SA rises by 9,568,601 to 111,002,204.
FX delta goes from 12,987,220 to 18,366,702, exactly $\sqrt 2$ times, because every pair in the book is specified.
GIRR delta goes from 12,347,950 to 16,537,069, a factor of 1.3393, because the BRL bucket never had the reduction.

The alternative specification: ten IG banks with a sensitivity of -24m each (bucket 3) against ten HY banks with +10m each (bucket 11).
Under low correlations $K_3 = K_{11} = 6{,}958{,}448$ while $S_3 = -12{,}000{,}000$ and $S_{11} = +12{,}000{,}000$, and with $\gamma = 0.5 \times 0.75$ the argument of the square root is negative.
Clipping $S_b$ to $\pm K_b$ gives 7,779,781.

### Example 9: the IMA hook

Suppose RATES and FXO have model approval and COMM, CREDIT and EQD do not (a hypothetical scope).
The SA of the three standardised desks as one portfolio is 61,363,315, which is the standardised term the IMA aggregate needs.
The SA of the two in-model desks is 41,565,735, and the two portfolios together cost 1,495,446 more than the single SA portfolio, because the GIRR and FX netting between the groups is lost.

## Pitfalls

- Choosing the worst scenario per risk class: the maximum is taken over portfolio totals (MAR21.7(1)), and for a desk-level standalone charge over that desk's totals (MAR21.7(2)(b)).
- Weighting before netting: sensitivities to the same risk factor net first, across trades and desks (MAR21.4(2)).
- Letting a negative square-root argument raise an error or return NaN: the within-bucket argument is floored at zero by rule, and the across-bucket one has the alternative specification.
- Assuming the correlation matrices are valid: Table 2 itself has two negative eigenvalues.
- Treating desk-level SA numbers as additive or as an upper bound: DRC can be larger for the bank than for the desks combined.
- Forgetting that cash equity sits at three months or more than one year in DRC, which can turn a hedged name into a net short.
- Applying the $\sqrt 2$ reduction to every currency: for GIRR it is seven specified currencies plus the reporting currency, and for FX the specified pairs and their first-order crosses.
- Using banking-book securitisation risk weights in percent as if they were fractions of JTD.
- Netting RRAO: it is a gross notional charge, and only an exact back-to-back trade removes it.
- Trusting a CRIF file because it parses: an engine must reject off-grid tenors and unknown buckets with the row number.

## Interview questions

> [!question]- frtb-cap-sa-structure | How do the three components of the standardised approach combine, and what is the RWA for the sample portfolio?
> By simple sum, with no diversification between them: $SA = SbM + DRC + RRAO$ (MAR20.4).
> Here $91{,}462{,}085 + 9{,}226{,}518 + 745{,}000 = 101{,}433{,}603$.
> RWA is 12.5 times the capital requirement (MAR20.1): 1,267,920,044.

> [!question]- frtb-cap-binding-scenario-portfolio-level | GIRR delta is largest under high correlations but the portfolio's SbM uses low. Why?
> MAR21.7(1) sums delta, vega and curvature across all risk classes within each scenario, and MAR21.7(2) takes the largest of the three totals.
> The totals are 86,298,153 (medium), 80,156,112 (high) and 91,462,085 (low), so low binds for every line, including GIRR delta at 12,347,950 rather than its own maximum of 12,551,494.
> Picking each risk class's own worst scenario would give 91,602,749, which is 140,664 too much.

> [!question]- frtb-cap-netting-before-weighting | The RATES desk has a 5-year USD OIS sensitivity of +2,600m and the CREDIT desk -210m from a bond. What enters the bank's GIRR bucket?
> One net sensitivity of +2,390m.
> Sensitivities to the same risk factor net across all instruments in the portfolio before weighting (MAR21.4(2)), whichever desk holds them.
> For a desk-level standalone charge each desk keeps its own number (MAR21.7(2)(b)).

> [!question]- frtb-cap-girr-usd-diversification | In the USD GIRR bucket the absolute weighted sensitivities sum to 65,552,334 and the medium-scenario risk position is 9,384,917. What explains the difference?
> Offsetting inside the bucket: $K_b$ is 14.3% of the gross.
> The long 5y position is 95.6% correlated with the short 2y and 97.0% with the short 10y (MAR21.46 Table 2), so most of it is offset.
> What remains is curve risk, basis risk between OIS and the term-rate curve at 99.9%, and the inflation position at 40% correlation.

> [!question]- frtb-cap-sqrt2-effect | Dropping the square root of 2 elections raises FX delta by exactly 41.42% but GIRR delta by only 33.93%. Why?
> Every FX pair in the book (EUR, JPY and BRL against USD) is a specified pair, so every weighted sensitivity scales by $\sqrt 2$ and so does the charge: 12,987,220 to 18,366,702.
> In GIRR only USD and EUR are specified currencies; BRL already had the full Table 1 weights, so the GIRR charge rises by a factor of 1.3393, from 12,347,950 to 16,537,069.
> The elections are worth 9,568,601 of SA capital to this bank.

> [!question]- frtb-cap-xccy-zero-correlation | How does a cross-currency basis sensitivity enter its GIRR bucket?
> As a separate risk factor with a 1.6% risk weight (MAR21.43) and zero correlation to every yield curve tenor, to inflation and to any other basis curve (MAR21.49).
> Its weighted sensitivity therefore adds in quadrature: $K_b^2 = K_{\text{rates}}^2 + WS_{\text{xccy}}^2$.
> In the sample the EUR basis factor contributes -3,846,661 this way.

> [!question]- frtb-cap-fx-low-binds | The FX book is long EUR 128m and short JPY 87m against USD. Which correlation scenario gives the largest FX delta?
> Low: 12,987,220, against 11,563,434 for medium and 9,937,712 for high.
> With $\gamma = 60\%$ (MAR21.89) the long and short positions partly hedge, and $\partial K^2 / \partial \gamma = 2 S_b S_c$ is negative for opposite signs.
> Lower correlation means less hedge recognition, so the charge rises.

> [!question]- frtb-cap-curvature-long-gamma | An equity bucket has both curvature positions negative. What are its K and S, and does it affect other buckets?
> $K_b = 0$, because only positive $CVR$ values enter the squares and $\psi$ removes cross terms between two negative values (MAR21.5(3)).
> The tie between $K_b^+$ and $K_b^-$ is resolved by comparing $\sum CVR^+$ with $\sum CVR^-$, and $S_b$ is the larger, still negative.
> It does affect other buckets: against a bucket with positive $S$, $\psi = 1$ and the negative $S_b$ reduces the cross term.
> In the sample this takes equity curvature from 4,562,346 to 4,399,659.

> [!question]- frtb-cap-drc-cash-equity-maturity | A desk holds 48m of a stock and is short 31m of the same name through one-year options. What is the net JTD if the bank assigns cash equity a three-month maturity?
> Net short 19m.
> Cash equity is assigned either three months or more than one year (MAR22.16), and a three-month exposure is scaled by one quarter (MAR22.15, MAR22.18): $48 \times 0.25 = 12$m long.
> The one-year short is unscaled, so $12 - 31 = -19$m.
> Electing more than one year instead would leave 17m net long, and in the sample portfolio that lowers the corporates DRC from 2,412,333 to 2,367,212, because a longer bucket raises the hedge benefit ratio on the remaining short.

> [!question]- frtb-cap-drc-hbr | A corporates bucket has net long JTD of 56.25m with a risk-weighted sum of 4.5735m and net short JTD of 28.6m with a risk-weighted sum of 3.26m. What is its DRC?
> $2{,}412{,}333$.
> $HBR = 56.25 / (56.25 + 28.6) = 0.66293$, from unweighted amounts (MAR22.23).
> $DRC_b = \max(4.5735 - 0.66293 \times 3.26, 0) = 2.412333$m (MAR22.25).

> [!question]- frtb-cap-drc-not-subadditive | Can a bank's DRC exceed the sum of its desks' standalone DRCs?
> Yes: in the sample the desks sum to 8,944,817 and the bank is at 9,226,518.
> The hedge benefit ratio is computed per bucket from all net long and net short positions, so pooling desks changes the discount applied to every short.
> A desk with a high ratio of its own (0.77596 on the CREDIT desk) loses hedge benefit on its shorts when the bank-wide ratio is lower (0.66293).

> [!question]- frtb-cap-ctp-negative-bucket | How does the CTP default risk charge treat an index bucket that holds only short positions?
> Its bucket charge is negative, because there is no floor at bucket level and the short positions are multiplied by the portfolio-wide $HBR_{ctp}$ (MAR22.44).
> Negative buckets are then recognised at 50% and the total is floored at zero (MAR22.45).
> In the sample: $1{,}569{,}630 - 0.5 \times 288{,}889 = 1{,}425{,}185$.

> [!question]- frtb-cap-rrao-exclusions | Which trades escape the residual risk add-on?
> A trade that exactly matches a third-party trade (back-to-back), together with its match, and any listed or centrally clearable instrument in the other-residual-risk category (MAR23.7).
> A listed or clearable instrument with an exotic underlying stays in.
> Hedges that are not exact matches do not net: the charge is on gross notional, 1.0% for exotic underlyings and 0.1% for other residual risks (MAR23.8).

> [!question]- frtb-cap-desk-standalone | The five desks' standalone SA charges sum to 102,647,349 and the bank's is 101,433,603. Decompose the difference.
> The difference is 1,213,745: SbM is 1,495,446 lower for the bank and DRC is 281,701 higher.
> The SbM saving comes only from risk classes shared by desks (GIRR between RATES and CREDIT, FX between FXO and EQD), since risk classes add without diversification.
> RRAO is additive.

> [!question]- frtb-cap-non-psd | Is the GIRR tenor correlation matrix of MAR21.46 a valid correlation matrix?
> No: Table 2 as published has two negative eigenvalues, -0.1651 and -0.1061.
> Weighted sensitivities of -1, +1, +1, -1, -1, -1, +1, +1 at 0.25y, 1y, 2y, 5y, 10y, 15y, 20y and 30y give a quadratic form of -1.044, so $K_b$ is floored at zero as MAR21.4(4) prescribes.
> The CSR and equity $\gamma$ matrices are also not positive semidefinite in some scenarios, which is why the alternative specification exists.

> [!question]- frtb-cap-alternative-spec | When is the alternative specification of MAR21.4(5)(b) used, and what does it do?
> When the across-bucket argument $\sum K_b^2 + \sum\sum \gamma_{bc} S_b S_c$ is negative.
> Each $S_b$ is replaced by $\max(\min(\sum WS_k, K_b), -K_b)$, so the cross terms cannot outweigh the squares.
> Example: $K_3 = K_{11} = 6{,}958{,}448$ with $S_3 = -12{,}000{,}000$ and $S_{11} = +12{,}000{,}000$ at $\gamma = 0.375$ is negative; after clipping the charge is 7,779,781.

> [!question]- frtb-cap-non-ctp-no-scenario | Why can a risk class show the same capital in all three correlation scenarios?
> Because no correlation enters its calculation.
> CSR non-CTP delta in the sample has one risk factor in each of two buckets and $\gamma = 0$ across buckets 1 to 24 (MAR21.70), so it is $\sqrt{2{,}790{,}000^2 + 1{,}487{,}500^2} = 3{,}161{,}765$ whatever the scenario.
> A line with a single risk factor behaves the same way.

> [!question]- frtb-cap-validation-design | Where should validation sit in a capital engine, and what should it reject?
> At the boundary, before netting, with an error that names the row.
> It should reject anything that is not a regulatory risk factor: an unknown bucket, a tenor off the prescribed grid, a missing curve or basis label, a curvature row carrying a sensitivity, a negative gross notional, an amount that cannot be expressed in the reporting currency.
> After that point the aggregation can assume valid input, and a wrong number cannot be caused by a silently dropped or misrouted row.

> [!question]- frtb-cap-oracle-testing | How do you test a regulatory capital engine so that a wrong number cannot pass?
> With independent routes: re-derive formula-driven tables and compare with the published literals; recompute the aggregation with a brute-force implementation written separately from the text; pin small portfolios calculated by hand; reproduce the examples in the regulation.
> Add properties such as linear scaling, order invariance and sign symmetry of delta and vega.
> A test that compares the engine with itself, or two copies of one formula, proves nothing.

> [!question]- frtb-cap-ima-hook | What does the internal models approach need from the standardised engine?
> The standardised requirement of each IMA-eligible desk as a standalone portfolio (MAR11.8(2)), the requirement of the desks outside model scope as one portfolio, and the requirement of all desks together, which is calculated and reported monthly regardless of model approval (MAR20.2, MAR21.7(2)).
> In the sample, a split into in-model desks (RATES, FXO) and standardised desks gives 41,565,735 and 61,363,315, which is 1,495,446 more than the single SA portfolio.

## Further reading

- Basel Committee on Banking Supervision, Basel Framework, MAR20 to MAR23 and MAR40, bis.org.
- Basel Committee on Banking Supervision, *Minimum capital requirements for market risk*, January 2019 (d457).
- ISDA, *ISDA CRIF* (Solutions Infohub, isda.org).
- Nicholas J. Higham, "Computing the nearest correlation matrix - a problem from finance", *IMA Journal of Numerical Analysis* 22(3), 2002, for what a non-PSD matrix means and how it is usually repaired outside a prescribed-parameter setting.

## In this repo and The-Distinguished-Engineer

- [Sensitivity Definitions and CRIF](04-Sensitivity-Definitions-and-CRIF.md) - where the inputs come from.
- [code/frtb_28_capstone.py](code/frtb_28_capstone.py) and [code/data/frtb_sample_crif.csv](code/data/frtb_sample_crif.csv) - every number in this note.
- [code/frtb_engine/core.py](code/frtb_engine/core.py), [sa/params.py](code/frtb_engine/sa/params.py), [sa/sbm.py](code/frtb_engine/sa/sbm.py), [sa/drc.py](code/frtb_engine/sa/drc.py), [sa/rrao.py](code/frtb_engine/sa/rrao.py), [sa/ssa.py](code/frtb_engine/sa/ssa.py), [sa/capital.py](code/frtb_engine/sa/capital.py) and [crif.py](code/frtb_engine/crif.py) - the engine.
- [FRTB: Sensitivities-Based Method - Delta](../17-Regulatory-Capital-Basel-and-FRTB/07-FRTB-Sensitivities-Based-Method-Delta.md), [Vega and Curvature](../17-Regulatory-Capital-Basel-and-FRTB/08-FRTB-Sensitivities-Based-Method-Vega-and-Curvature.md) and [DRC and RRAO](../17-Regulatory-Capital-Basel-and-FRTB/09-FRTB-Default-Risk-Charge-and-Residual-Risk-Add-On.md) - the overview layer.
- [FRTB Engine](../18-Pricing-and-Risk-Systems/10-FRTB-Engine.md) - the production system around this calculation.

## Exercises: extend the engine

Each exercise names the rule, the place to change and a test that would prove it.

1. GIRR vega for inflation and cross-currency basis (FAQ4 to MAR21.8).
   The engine rejects these rows.
   Add them along the option-maturity dimension only, decide and document the correlation with yield-curve vega, and test a single-factor case by hand.
2. Onshore and offshore cross-currency basis (MAR21.45).
   Add the election to aggregate both curves of a currency by simple sum, and show the capital with and without it.
3. Index look-through (MAR21.31 to MAR21.34).
   Write a pre-processor that expands an index sensitivity into constituents, or routes it to a sector or index bucket by the 75% rule, and test that delta and curvature use the same choice.
4. FX base currency approach (MAR21.14(1)(b) to (d)).
   Compute FX risk against a base currency plus the translation risk, convert at spot, and compare with the reporting-currency result.
5. Capital allocation.
   Compute Euler contributions of each desk to a delta charge, $WS_k \, \partial K / \partial WS_k$, check that they sum to the charge, and state what happens at the floor and under the alternative specification.
6. Securitisation default risk weights (MAR22.34).
   Derive the weight of a tranche from the banking book securitisation standardised approach with a one-year maturity instead of taking it as an input.
7. Incremental capital.
   Cache $K_b$ and $S_b$ per bucket and scenario so that the effect of one new trade is computed without re-aggregating untouched buckets, and prove equality with a full run on random books.
8. A conformant CRIF adapter.
   Map a file that follows the ISDA risk data standards for FRTB-SA to this engine's row format, with a test file for each risk type.
9. The IMA aggregate.
   Using `frtb_engine.ima`, combine the model charge of the in-scope desks with `standardised_capital(portfolio.for_desks(out_of_scope))`, and reproduce the 61,363,315 of Example 9 as the standardised term.
10. Scale.
    Generate a million CRIF rows over a few thousand risk factors, profile the run, and vectorise the within-bucket step without changing any result in the test suite.
