---
type: concept
track: [quant-risk, quant-dev]
tier: senior
status: solid
prereqs: [frtb-implementation-challenges-and-desk-strategy, frtb-sensitivities-based-method-delta, frtb-non-modellable-risk-factors, frtb-backtesting-and-pla-testing, bcbs-239-risk-data-aggregation]
est_hours: 4
sources: [BCBS MAR21 MAR31 MAR32 and MAR33, BCBS 239 and January 2026 lineage newsletter, ISDA CRIF and Capital Models Benchmarking, S&P Global Market Intelligence, ICE Data Services, LSEG, Bloomberg, ActiveViam, Murex, Xcelerit]
---

# FRTB technology, data and vendors

## TL;DR

- Freeze positions, market inputs, pricer versions and desk mappings before running capital.
- Match the SA sensitivity definitions at the pricing boundary, then exchange typed risk inputs and run jurisdiction-specific aggregation.
- Keep ES scenario losses, daily P&L for eligibility tests and real-price evidence as distinct datasets with explicit join keys.
- Validate pooled real-price evidence against the bank's risk-factor map and retain the evidence needed for audit.
- Publish capital from complete runs that can be replayed down to individual inputs.

## Learning objectives

- Trace trade valuation into an SA risk record, the aggregator and a published capital cell.
- Explain when bump-and-revalue and adjoint algorithmic differentiation (AAD) agree and why full curvature shocks still matter.
- Design as-of joins for desk P&L, historical scenarios and the risk factor eligibility test (RFET).
- Map commercial offerings to a named stage of the pipeline and specify acceptance evidence for each.

## Core concepts

### Positions to capital

**Typical implementation pattern**

```mermaid
flowchart LR
    P["Trade and desk snapshot"] --> V["Versioned valuation"]
    M["Market and reference-data snapshot"] --> V
    V --> S["SA sensitivities and shocked values"]
    S --> C["Risk interchange and validation"]
    C --> A["Jurisdiction-specific SA aggregation"]
    V --> H["Front-office hypothetical P&L"]
    M --> R["Risk-pricer P&L and historical scenarios"]
    P --> R
    O["Eligible real-price evidence"] --> F["RFET and factor eligibility"]
    H --> D["Desk PLA and backtesting"]
    R --> D
    R --> I["IMA capital and fallback routing"]
    F --> I
    D --> I
    A --> I
    A --> G["Capital ledger and disclosure"]
    I --> G
```

Start with an immutable position set keyed by trade, legal entity, book, desk and close date.
Couple it to the close's curves, fixing and calendar conventions, volatility surfaces, reference data, FX conversion rates and approved pricer version.
Store explicit snapshots for product terms, instrument-to-issuer mappings, fund or index constituents, and trading book classification.
Reconcile the trade population and base present values to product control before distributing valuation jobs.
Under MAR21.17, SA inputs must come from the instrument prices or pricing models the independent risk control unit uses to report market risk or actual P&L to senior management.
The front-office pricer is a feasible upstream source when that control requirement is met and shared assumptions are reconciled. [BCBS MAR21, consolidated update of 23 March 2026](https://www.bis.org/committees/bcbs/basel-framework/standard/mar/21/inforce/2023-01-01/published/2026-03-23)

**Bump-and-revalue** prices the base and shocked market states and divides the price change by the prescribed shift for a first-order sensitivity.
Bump the factor defined by the regulation and map quote derivatives through curve construction if the pricer differentiates in another coordinate system.
Record the shock direction, units, market data currency and conversion rate so that a derivative per unit of rate and a PV change per basis point cannot be interchanged silently.
**AAD** runs the pricer forward to record the operations, then propagates adjoints backwards from the scalar PV to its input factors.
If calibration is part of the mapping, include the calibration derivatives or apply the relevant Jacobian separately.
A derivative and a finite regulatory bump can differ for nonlinear or discontinuous payoffs, so validate tolerances against the prescribed calculation by product and factor, particularly near exercise, barriers and interpolation knots.
For stochastic pricers, use common random numbers for the base and bumped runs when testing the sensitivity.
Retain explicit up and down scenario revaluations for the curvature calculation and check the delta offset in each direction. [BCBS MAR21.5 and MAR21.15 to MAR21.25](https://www.bis.org/committees/bcbs/basel-framework/standard/mar/21/inforce/2023-01-01/published/2026-03-23) · [Xcelerit, FRTB SBA sensitivity methods, accessed 4 December 2026](https://www.xcelerit.com/resources/boosting-frtb-sba-sensitivities-market-risk)

### Risk records and the aggregation boundary

ISDA's Common Risk Interchange Format (CRIF) specifies a shared vocabulary for exchanging inputs to standardised capital calculations.
Its common fields describe the risk type, qualifier, bucket, labels and amount with currency, while FRTB-specific conventions supply the meaning and layout for the relevant charge.
At ingestion, validate the schema version, measure, qualifier, tenor, currency, sign and completeness of shock pairs.
Carry trade, desk, model and snapshot identifiers in the surrounding lineage so that a standardised test file can coexist with a bank's audit trail.
Preserve gross jump-to-default positions and attributes and residual-risk notional inputs until their own charge-specific netting or inclusion rules are applied.
Net identical eligible sensitivity keys before weighting and running the prescribed correlation scenarios, and persist the governing scenario and its bucket results.
Use versioned jurisdiction and effective-date rules to keep those outputs reproducible.
A desk contribution to a nonlinear group charge depends on the allocation method, so keep standalone desk capital and allocated group capital in separate fields. [BCBS MAR20 to MAR23, current on 4 December 2026](https://www.bis.org/committees/bcbs/basel-framework/standard/mar) · [ISDA CRIF format, accessed 4 December 2026](https://www.isda.org/isda-solutions-infohub/common-risk-interchange-format/)

ISDA Capital Models Benchmarking uses CRIF inputs and reference outputs to test aggregation for different jurisdictions.
Its hypothetical portfolio exercises test a wider chain that includes trade booking, input generation and modelling choices.
A matching aggregation result verifies results conditional on the supplied rows, so a separate portfolio exercise should exercise pricers, data mapping and conventions upstream. [ISDA benchmarking factsheet, 2021](https://www.isda.org/a/Q6DgE/ISDA-SA-Benchmarking-Factsheet.pdf) · [ISDA Capital Models Benchmarking, accessed 4 December 2026](https://www.isda.org/isda-solutions-infohub/isda-capital-models-benchmarking/)

### IMA scenario losses, P&L and observation evidence

Store an ES P&L vector for each portfolio, scenario set and risk-factor mask, keyed by historical shock date and horizon.
Apply the same historical scenario keys across desks before adding P&L and taking portfolio ES, so cross-desk hedges retain their joint behaviour.
Keep current and stress windows, full and reduced sets, and liquidity-horizon masks explicit throughout the job.
Store actual P&L (APL), hypothetical P&L (HPL) and risk-theoretical P&L (RTPL) as daily desk series with a separate purpose from the ES vectors.
Backtesting uses APL and HPL against VaR, while profit and loss attribution (PLA) compares HPL with RTPL.
Use prior-close positions for HPL, applying the current close through the front-office valuation process with the specified exclusions.
Generate RTPL from the desk risk valuation engine using its modelled factor inventory including non-modellable risk factors (NMRFs).
Align the desk scope, close, reporting currency and treatment of time effects before testing.
Where MAR32 permits alignment of shared input data, document the source, fixing or transformation change and retain comparable aligned and unaligned RTPL runs.
When investigating differences, bridge by trade and factor to distinguish cut-off or data changes from pricer approximations and omitted factors. [BCBS MAR32.20 to MAR32.32, effective 1 January 2023](https://www.bis.org/committees/bcbs/basel-framework/standard/mar/32/inforce/2023-01-01/published/2020-03-27) · [BCBS MAR33, effective 1 January 2023](https://www.bis.org/committees/bcbs/basel-framework/standard/mar/33/inforce/2023-01-01/published/2020-06-05)

Maintain separate real-price evidence, market levels for valuation, and time series for historical risk shocks.
Record event time and ingestion time, source identifiers, corrections and cancellations, and the methodology version used to map each instrument to a representative risk factor.
Use explicit time zones and market calendars, flag stale or missing marks, and version curve or surface construction and proxy histories.
Keep raw and normalised inputs so a corrected feed can be incorporated without losing the original reported view.
In the RFET evidence store, distinguish own trades, independently verifiable trades and eligible committed quotes from indicative marks.
When pooling internal and vendor observations, map to the bank's factors, resolve duplicate events, apply the relevant day-count rules and retain the observation dates and identifiers.
Vendor evidence must meet the audit and minimum identifier requirements in MAR31.14, and the bank still owns the representativeness mapping and the calibration-data assessment.
A factor can have a usable valuation series and fail the RFET, in which case the NMRF route applies to eligible IMA desks under the applicable rules. [BCBS MAR31.12 to MAR31.24, effective 1 January 2023](https://www.bis.org/committees/bcbs/basel-framework/standard/mar/31/inforce/2023-01-01/published/2020-03-27)

### Compute scale, lineage and daily controls

Estimate work using the trade count, valuation complexity and the number of factor shocks or historical scenarios.
AAD can reduce the repeated first-order repricings, but recording the derivative tape consumes memory and calibration and full-shock valuations still carry a cost.
Cache calibrated market states by snapshot and scenario, partition pricing by trade or scenario, and process results in bounded batches.
Reduce P&L vectors only after checking scenario keys and component completeness, and preserve enough trade-level drill-down to investigate material movements.
Use deterministic partition identities and a run manifest so retrying a failed worker cannot add the same P&L twice.
Block publication when a required partition is missing and record the approved disposition of quarantined inputs.
Measure the full close from source arrival to signed-off capital so that queueing, I/O and reconciliation time are visible alongside CPU usage.

BCBS 239 calls for governance, sound data architecture and accurate, complete, timely and adaptable aggregation and reporting.
A concrete lineage chain is capital cell → run and rule version → scenario and bucket totals → accepted input row → desk, trade, model, market snapshot and source event.
Preserve reconciliations, exception decisions, run inputs and approval history so an audit or supervisory request can replay the original result.
Assign an owner to each transition, including source data, pricer, eligibility decisions and the published return. [BCBS 239, 9 January 2013](https://www.bis.org/publications/201301-guidelines-principles-effective-risk-data-aggregation-and-risk-reporting) · [BCBS implementation newsletter, 6 January 2026](https://www.bis.org/publications/implementation-principles-effective-risk-data-aggregation-and-risk-reporting-bcbs-239-principles)

### Vendor offerings and real-price pools

| Offering | Capability documented by the provider |
| --- | --- |
| S&P Global Market Intelligence FRTB Data Service and Modellability Service | Pools trades and committed quotes from sources including OSTTRA, Totem, electronic platforms and exchanges, and documents mapping, bucketing and configurable RFET analytics. [S&P Global product factsheet, 2023](https://cdn.ihsmarkit.com/www/pdf/0523/FRTB-Modellability-service.pdf) |
| ICE Data Services RPO/RFET service | Supplies observation-level data drawn from public, third-party and proprietary sources, substantiating trade or quote metadata and RFET analysis. [ICE submission to US agencies, 18 January 2024](https://www.federalreserve.gov/SECRS/2024/January/20240122/R-1813/R-1813_011824_157220_368371330167_1.pdf) · [ICE service factsheet, accessed 4 December 2026](https://www.ice.com/publicdocs/data/ICE_Factsheet_FRTB.pdf) |
| LSEG Refinitiv Trade Discovery | Delivers processed instrument-level RPOs with trade cancellation handling. [LSEG developer documentation, accessed 4 December 2026](https://developers.lseg.com/en/api-catalog/refinitiv-data-platform/refinitiv-trade-discovery-bulk) |
| Bloomberg FRTB Data Solution | Offers trade and committed-quote RFET data as well as pricing, funds and reference datasets. [Bloomberg product documentation, accessed 4 December 2026](https://professional.bloomberg.com/solutions/regulation/frtb/) |
| ActiveViam FRTB Accelerator | Documents SA sensitivity ingestion including trade keys, currency and up/down shocked prices, plus what-if simulations. [ActiveViam sensitivity schema](https://assets.activeviam.com/products/solutions/frtb/3.1/online-help/documentation-measures/interpret-impl/acr/sa/sa-sbm/fx/data-model-core/sensitivities.html) · [ActiveViam Accelerator documentation, accessed 4 December 2026](https://assets.activeviam.com/products/solutions/frtb/2.4/online-help/index.html) |
| Murex MX.3 for FRTB | Documents SA and IMA calculation and deployment as a standalone solution or as part of MX.3 enterprise market risk. [Murex product documentation, accessed 4 December 2026](https://www.murex.com/en/frtbsolution) · [Murex SA implementation announcement, 7 January 2025](https://www.murex.com/en/news/bank-hangzhou-extends-scope-mx3-frtb-solution) |

For a real-price feed, ask for a sample that includes cancellation history, observation identifiers and evidence available to supervisors.
For an aggregation engine, replay a shared CRIF case and reconcile scenario totals, charge components and the rule configuration used.
For an integrated pricer, reprice a masked historical scenario and explain the gap to the front-office result using the same position and data snapshots.

## Worked examples

### Finite bump and a reverse derivative

Take a hypothetical pricer in arbitrary PV units with input factors $x$ and $y$.

$$
V(x,y)=100+4x-3y+2x^2
$$

At $(1,2)$, the base PV is $100$ and the reverse derivatives are $8$ and $-3$ respectively.
With a hypothetical upward $x$ bump of $0.01$, the forward quotient is $8.02$.
The central quotient is $8.00$ and the difference between the upward full revaluation and the local delta prediction is $0.0002$ PV units.
The finite-difference gap is the quadratic term divided by the shift, while the full-revaluation residual is the quadratic term itself.
This calculation illustrates a pricing control using hypothetical shifts and units.

### Size the scenario job

A hypothetical batch with 2,000 positions, 500 historical shocks and 5 factor masks has 5,000,000 position-scenario-mask cells before reuse.
That count is a workload estimate and carries no assumption about the time required to price a cell.
The batch can cache common shocked curves, stream trade chunks and reconcile the count of completed cells to the input manifest. [Run the worked calculations](code/frtb_24_technology.py)

## Pitfalls

- Rebuilding yesterday's scenarios from today's corrected curve history can make a historical disclosure impossible to reproduce.
- Reusing an AAD derivative per unit of rate in a field defined as a finite PV change introduces a unit error.
- Joining on row order can turn joint shocks into unrelated shocks after a date drops out.
- Counting the same trade from a venue and a pooled feed as independent evidence inflates the RFET inputs.
- Treating a missing partition as a zero sensitivity can publish understated capital.
- Reconstructing HPL from first-order sensitivities can discard valuation effects that the PLA process is meant to reveal.

## Interview questions

> [!question]- frtb-tech-snapshot | What must be frozen before the capital run?
> Freeze the scoped positions, desk and book assignments, market and reference snapshots, models, currencies and effective rule version.

> [!question]- frtb-tech-price-source | Can the SA engine use front-office prices?
> Yes when the prices or pricing models meet the independent risk-control use requirement and the source is reconciled.

> [!question]- frtb-tech-bump-units | What does a regulatory sensitivity contract specify?
> It specifies the factor, perturbation, units, pricing convention and reporting currency.

> [!question]- frtb-tech-aad | What does an adjoint propagate?
> It propagates derivatives of the scalar PV backwards through the operations to the inputs.

> [!question]- frtb-tech-finite-shock | Why can a finite quotient differ from an adjoint derivative?
> The quotient contains finite-shift effects from nonlinearity, discontinuities or calibration changes.

> [!question]- frtb-tech-curvature | Why preserve the shocked values?
> They capture the full nonlinear move and allow the delta offset to be computed and checked separately.

> [!question]- frtb-tech-crif | What goes across the CRIF boundary?
> Standardised risk inputs with defined qualifiers, buckets, labels, measures, amounts and currencies.

> [!question]- frtb-tech-benchmark-scope | Does a passing aggregation benchmark verify the pricers?
> It verifies the calculations conditional on the supplied inputs.
> A hypothetical portfolio exercise tests booking and risk generation as well.

> [!question]- frtb-tech-vector-join | How do you preserve cross-desk diversification in historical ES?
> Add aligned scenario P&Ls across desks before taking the portfolio tail measure.

> [!question]- frtb-tech-pla-series | Which daily series does PLA compare?
> It compares desk HPL from the front-office valuation process with RTPL from the risk valuation engine.

> [!question]- frtb-tech-alignment | What should you preserve after permissible input alignment?
> Preserve the adjustment rationale and results from the aligned and unaligned RTPL inputs.

> [!question]- frtb-tech-rpo-versus-mark | Can an indicative mark be treated as eligible RFET evidence?
> Use eligible actual transactions or committed quotes with verifiable evidence.

> [!question]- frtb-tech-pooled-observation | What remains the bank's responsibility after buying a real-price pool?
> The bank must establish representativeness, resolve overlap and demonstrate that the evidence and calibration data meet the applicable standard.

> [!question]- frtb-tech-retry | How do you safely retry a valuation partition?
> Key output writes to the run and partition so each completed block contributes once.

> [!question]- frtb-tech-published-cell | What constitutes useful lineage for a capital cell?
> Trace the cell to rule version, aggregation components, accepted risk row and source trade, valuation model and market observation.

> [!question]- frtb-tech-compute-count | Does a scenario cell count tell you runtime?
> It sizes the work.
> Runtime also depends on portfolio mix, model cost, reuse, memory pressure, data movement and scheduling.

## Further reading

- Read the valuation model requirement and exact sensitivity definitions in [BCBS MAR21, 23 March 2026 update](https://www.bis.org/committees/bcbs/basel-framework/standard/mar/21/inforce/2023-01-01/published/2026-03-23).
- Compare real-price admissibility with calibration-data assessment in [BCBS MAR31, effective 1 January 2023](https://www.bis.org/committees/bcbs/basel-framework/standard/mar/31/inforce/2023-01-01/published/2020-03-27).
- Trace the control framework in the section overview on [BCBS 239](../17-Regulatory-Capital-Basel-and-FRTB/18-BCBS-239-Risk-Data-Aggregation.md).
- Inspect ISDA's example interface from CRIF to capital in the [FRTB-SA calculator API, accessed 4 December 2026](https://perun.isda.org/capital-benchmark/api-docs).
