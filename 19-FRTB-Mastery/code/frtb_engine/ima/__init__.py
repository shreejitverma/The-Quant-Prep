"""Internal models approach (IMA) half of the FRTB engine: MAR30 to MAR33 and MAR99.

Modules, in the order capital is built:

- `types`     P&L vectors per risk factor, desk records, zones.
- `es`        97.5% expected shortfall and the liquidity-horizon cascade (MAR33.1 to MAR33.12).
- `stress`    stress-period search and reduced-set scaling (MAR33.5 to MAR33.8).
- `rfet`      the risk factor eligibility test (MAR31.12 to MAR31.18).
- `nmrf`      stress-scenario capital for non-modellable risk factors (MAR33.16, MAR33.17).
- `ssrm_eu`   the EU's prescribed stress scenario risk measure for NMRFs (Delegated Regulation (EU) 2024/397:
              direct, historical, asymmetrical sigma and fallback methods); a jurisdictional variant of `nmrf`.
- `pla`       the P&L attribution test (MAR32.20 to MAR32.44).
- `backtest`  desk and bank-wide backtesting and the multiplier (MAR32.4 to MAR32.19, MAR99).
- `drc_ima`   the default risk capital model (MAR33.18 to MAR33.39).
- `capital`   IMCC, C_A, the amber surcharge and ACR_total (MAR33.13 to MAR33.15, MAR33.40 to MAR33.46).

Constants are quoted from the consolidated Basel Framework on bis.org (MAR30 to MAR33 and MAR99,
versions effective 1 January 2023) and each carries its paragraph cite.
"""

from . import backtest, capital, drc_ima, es, nmrf, pla, rfet, ssrm_eu, stress, types
from .types import BroadRiskClass, DeskRecord, FactorPnL, RiskFactor, Zone

__all__ = [
    "BroadRiskClass",
    "DeskRecord",
    "FactorPnL",
    "RiskFactor",
    "Zone",
    "backtest",
    "capital",
    "drc_ima",
    "es",
    "nmrf",
    "pla",
    "rfet",
    "ssrm_eu",
    "stress",
    "types",
]
