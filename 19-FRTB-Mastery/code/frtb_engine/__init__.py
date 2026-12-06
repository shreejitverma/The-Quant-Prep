"""FRTB engine: a tested, readable implementation of the Basel market risk standard (MAR).

Layout
- `core`  shared enums, the `Sensitivity` record and the result dataclasses (imported by both halves);
- `crif`  CRIF-style CSV reader and writer with row-level validation;
- `sa`    standardised approach: `params` (MAR tables), `sbm` (MAR21), `drc` (MAR22), `rrao` (MAR23),
          `ssa` (MAR40), `capital` (the SA total, per bank and per desk) and `allocation` (Euler, standalone,
          pro rata and incremental contributions, pre-trade impact);
- `ima`   internal models approach (MAR30 to MAR33), built on `core`, with the EU NMRF method in `ima.ssrm_eu`;
- `cva`   CVA risk capital (MAR50): `ba_cva` and a delta and vega sketch of SA-CVA in `sa_cva`;
- `rules` the governance rules around the calculation: `boundary` (RBC25), `desk_eligibility` (MAR32) and
          `validation` (backtesting statistics used in model validation).

Nothing is imported eagerly: import the module you need, for example `from frtb_engine.sa.capital import standardised_capital`.
See README.md in this package, 19-FRTB-Mastery/README.md and notes 04 and 28.
"""
