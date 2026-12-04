"""FRTB engine: a tested, readable implementation of the Basel market risk standard (MAR).

Layout
- `core`  shared enums, the `Sensitivity` record and the result dataclasses (imported by both halves);
- `crif`  CRIF-style CSV reader and writer with row-level validation;
- `sa`    standardised approach: `params` (MAR tables), `sbm` (MAR21), `drc` (MAR22), `rrao` (MAR23),
          `ssa` (MAR40) and `capital` (the SA total, per bank and per desk);
- `ima`   internal models approach (MAR30 to MAR33), built on `core`.

Nothing is imported eagerly: import the module you need, for example `from frtb_engine.sa.capital import standardised_capital`.
See 19-FRTB-Mastery/README.md and notes 04 and 28.
"""
