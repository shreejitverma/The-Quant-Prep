# frtb_engine

A readable, tested implementation of the Basel market risk standard (MAR) for the notes in `19-FRTB-Mastery/`.
It needs numpy and the standard library only.
Every parameter is typed in from the consolidated Basel Framework on bis.org and carries its paragraph cite in a comment.
It is a teaching engine: portfolios, model outputs and the sample CRIF file are hypothetical, and nothing here is a bank's approved implementation.

## Module map

| Module | Covers | Basel text |
| :--- | :--- | :--- |
| `core` | `RiskClass`, `RiskMeasure`, `Scenario`, the `Sensitivity` record and the result dataclasses with full drill-down | MAR20, MAR21 |
| `crif` | CRIF-style CSV reader and writer with row-level validation (`read_crif`, `parse_rows`, `write_crif`) | MAR21 to MAR23 inputs |
| `sa.params` | Every table of the standardised approach: buckets, risk weights, correlations, scenario adjustments | MAR21, MAR22, MAR23, MAR40 |
| `sa.sbm` | Delta, vega and curvature: netting, weighting, within-bucket and across-bucket aggregation, three scenarios | MAR21 |
| `sa.drc` | Standardised default risk charge: gross JTD, maturity scaling, netting by seniority, hedge benefit ratio, CTP | MAR22 |
| `sa.rrao` | Residual risk add-on: classification and the gross-notional charge | MAR23 |
| `sa.ssa` | Simplified standardised approach with its four scaling factors | MAR40 |
| `sa.capital` | `SaPortfolio`, the SA total per bank and per desk | MAR20.4, MAR11.8 |
| `sa.allocation` | Euler, standalone, pro rata and incremental contributions, and pre-trade impact | management tool, not Basel text |
| `ima.types` | P&L per risk factor, desk records, zones | MAR31 to MAR33 |
| `ima.es` | 97.5% expected shortfall, liquidity horizons and the cascade, analytic benchmarks | MAR33.1 to MAR33.12 |
| `ima.stress` | Stress-period search, reduced-set scaling, the 75% test | MAR33.5 to MAR33.8 |
| `ima.rfet` | Risk factor eligibility test and regulatory bucketing | MAR31.12 to MAR31.18 |
| `ima.nmrf` | Stress scenario capital and its aggregation | MAR33.16, MAR33.17 |
| `ima.ssrm_eu` | The EU's prescribed NMRF method | Delegated Regulation (EU) 2024/397 |
| `ima.pla` | Spearman and Kolmogorov-Smirnov metrics, zones, exact KS p-values | MAR32.20 to MAR32.44 |
| `ima.backtest` | Desk and bank-wide backtesting, the multiplier, binomial zone statistics | MAR32.4 to MAR32.19, MAR99 |
| `ima.drc_ima` | Two-factor default simulation, Vasicek and finite-pool benchmarks, calibration helpers | MAR33.18 to MAR33.39 |
| `ima.capital` | IMCC, C_A, the amber surcharge, ACR_total, the output floor | MAR33.13 to MAR33.15, MAR33.40 to MAR33.46, RBC20.4 |
| `cva.params`, `cva.ba_cva`, `cva.sa_cva` | BA-CVA in full and a delta and vega sketch of SA-CVA | MAR50 |
| `rules.boundary` | Reclassification surcharge and run-off, internal risk transfers, structural FX | RBC25, MAR11.3 |
| `rules.desk_eligibility` | The quarterly desk state machine and the false-failure probability of desk backtesting | MAR32.19, MAR32.43, MAR32.44 |
| `rules.validation` | Kupiec, Christoffersen, PIT p-values, loss overshooting ratios | model validation practice |

Nothing is imported eagerly at the top level: import the module you need.
`frtb_engine.ima` imports its own modules, so `from frtb_engine import ima` exposes `ima.es`, `ima.ssrm_eu` and the rest.
Library modules have no `__main__` guard; tests and the note scripts `../frtb_NN_*.py` do.

## Running the tests

Each test file is a framework-free `unittest` script with independent oracles (brute force, exact fractions, closed forms, a second formula).
Run them from the repository root with an interpreter that has numpy:

```sh
for t in 19-FRTB-Mastery/code/frtb_engine/tests/test_*.py; do python3 "$t" || break; done
python3 tools/run_examples.py   # runs every test file and every note script in the repo
```

`tools/run_examples.py` is what CI runs, so a failing engine test fails the build.

## CRIF to capital

```python
from pathlib import Path

from frtb_engine import crif
from frtb_engine.sa.capital import standardised_by_desk, standardised_capital
from frtb_engine.sa.sbm import SbmConfig

config = SbmConfig(reporting_currency="USD")
portfolio = crif.read_crif(Path("19-FRTB-Mastery/code/data/frtb_sample_crif.csv"), config)
result = standardised_capital(portfolio, config)

print(result.capital)          # 101,433,603 = SbM 91,462,085 + DRC 9,226,518 + RRAO 745,000
print(result.sbm.binding)      # Scenario.LOW
print(result.rwa)              # 1,267,920,044 = 12.5 x capital
for desk, desk_result in standardised_by_desk(portfolio, config).items():
    print(desk, desk_result.capital)   # COMM 8,232,666 ... RATES 25,832,668; the five sum to 102,647,349
```

Run it with `19-FRTB-Mastery/code` on `sys.path` (the note scripts insert it themselves).
The figures are those asserted by `../frtb_28_capstone.py`.
Drill down with `result.sbm.scenario(Scenario.LOW).get(RiskClass.GIRR, RiskMeasure.DELTA).bucket("USD")` to reach $K_b$, $S_b$ and each weighted sensitivity.
For the IMA side, `ima.capital.aggregate_capital` takes the model numbers and the standardised numbers from `standardised_capital(portfolio.for_desks(...))`; `../frtb_21_ima_aggregation.py` shows the whole chain.

## Documented interpretation choices

Where the Basel text is silent, ambiguous or contradicts itself, the engine picks one reading and says so in the code.

| Topic | Choice | Where |
| :--- | :--- | :--- |
| CRIF | "CRIF-style" columns with this engine's own RiskType vocabulary; no claim of conformance to an ISDA CRIF version | `crif` |
| GIRR tenor correlation | The unrounded formula of MAR21.46, not the printed Table 2; neither matrix is positive semidefinite | `sa.params`, `sa.sbm` |
| Non-PSD correlations | $K_b$ is floored at zero as the formula says; a negative across-bucket argument after the $S_b$ clip is floored and flagged, never silent | `sa.sbm` |
| Curvature correlations | The delta correlation is squared first, then the MAR21.6 scenario adjustment is applied | `sa.sbm` |
| Elections | The $\sqrt{2}$ reductions for GIRR and FX, the FX curvature scalar and the cross-currency basis netting are explicit `SbmConfig` switches | `sa.sbm` |
| DRC offsetting | Shorts are used from the most senior to the most junior, which maximises the offset MAR22.19 allows | `sa.drc` |
| RRAO classification | An instrument that is both exotic and "other" takes the 1.0% weight | `sa.rrao` |
| ES and VaR estimators | With $m = n(1 - \alpha)$, the average of the worst $m$ losses with a fractional weight on the next; Basel prescribes no estimator | `ima.es` |
| Stress period | 250 trading days per window; the indicator maximised is IMCC as in MAR33.5 FAQ1, although MAR33.7 words it as the largest portfolio loss | `ima.stress` |
| Reduced-set test | The average of the ratios over the 12 weeks, not the ratio of the averages | `ima.stress` |
| RFET window | "12 months" is 365 calendar days ending on the assessment date; one observation per day | `ima.rfet` |
| NMRF scenario | A 97.5% ES of the stress-period P&L scaled by $\sqrt{\max(LH, 20)/10}$; the scenario method itself is not Basel text | `ima.nmrf` |
| SES aggregation | The three terms of MAR33.17 add linearly | `ima.nmrf` |
| C_A averages | MAR33.41 says "weighted average" but its formula uses plain 60-day averages; plain averages are used | `ima.capital` |
| 10% IMA share | Capital of the eligible desks over ACR_total; MAR32.2 gives no formula | `ima.capital` |
| Jurisdictional variants | The US 2026 and PRA CP9/26 marginal standardised aggregate, the PRA count of 16 in the RFET, the EU NMRF method and the three surcharge run-off conventions are separate, labelled functions or parameters | `ima.capital`, `ima.rfet`, `ima.ssrm_eu`, `rules.boundary` |
| SA DRC across desks | Not sub-additive; desk numbers are standalone and are not expected to sum to the bank number | `sa.drc`, `sa.capital` |

The notes that discuss each choice are [10](../../10-SBM-Aggregation-Correlation-Scenarios-and-Allocation.md), [14](../../14-IMA-Expected-Shortfall-and-Liquidity-Horizons.md), [15](../../15-Stressed-Calibration-and-Reduced-Risk-Factor-Set.md), [16](../../16-Risk-Factor-Eligibility-Test-and-Modellability-Data.md), [17](../../17-NMRF-Stress-Scenario-Capital.md), [21](../../21-IMA-Capital-Aggregation-and-SA-Floor.md) and [28](../../28-FRTB-Engine-Capstone.md).
