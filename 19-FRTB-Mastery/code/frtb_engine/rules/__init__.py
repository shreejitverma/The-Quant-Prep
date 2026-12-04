"""Governance rules around the capital calculation: the boundary, desk eligibility and model validation.

These modules implement the parts of the market risk standard that decide *which* calculation applies
and *whether a model may be used*, rather than the capital formulas themselves:

- `boundary`          RBC25: reclassification surcharge and its run-off, net short banking book positions,
                      internal risk transfer recognition, the ratio-neutral structural FX position (MAR11.3).
- `desk_eligibility`  MAR32.19, MAR32.43 and MAR32.44: the quarterly desk state machine and the false-failure
                      probability of desk-level backtesting for a correct model.
- `validation`        Model validation statistics used by banks and expected by supervisors (ECB guide to
                      internal models, June 2026, Market risk CRR3 chapter, section 4): Kupiec and Christoffersen
                      tests, probability-integral-transform p-values, the loss overshooting ratio, ES/VaR ratios.

Import the module you need, for example `from frtb_engine.rules import validation`.
"""
