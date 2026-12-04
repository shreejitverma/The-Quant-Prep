---
type: concept
track: [quant-risk, quant-dev]
tier: senior
status: solid
prereqs: [implementation-status-by-jurisdiction, frtb-sensitivities-based-method-delta, frtb-internal-model-approach-es, frtb-backtesting-and-pla-testing, bcbs-239-risk-data-aggregation]
est_hours: 4
sources: [BCBS DIS50 November 2021 revision, Commission Implementing Regulations EU 2021/453 and 2024/3172, EBA ITS 2024/02 and 2026 market risk guidance, PRA PS1/26 and appendices, Federal Reserve Regulation Q and FFIEC 102, UBS Group 30 June 2026 Pillar 3 Report]
---

# Regulatory reporting and Pillar 3 disclosure

## TL;DR

- Pillar 3 is public disclosure, while prudential returns give supervisors the detailed data required for their jurisdiction.
- The current BCBS DIS50 standard uses MR1 for full SA, MRB and MR2 for IMA, and MR3 for simplified SA.
- Measure, date, currency, consolidation scope and local rule version determine whether figures can be compared.
- A mixed-model bank's MR1 covers desks capitalised under SA, and MR2 separately presents the all-desk SA comparator.
- EU and UK transition rules can require simultaneous reporting under new and legacy methods.

## Learning objectives

- Identify the official DIS50 templates and reconcile their main quantities.
- Distinguish active FRTB supervisory returns from proposed detail templates in the EU, UK and US.
- Read a bank's market risk disclosure and explain a change using the table, units and accompanying narrative.

## Core concepts

### Basel Framework disclosures

Use the November 2021 revision of DIS50, effective 1 January 2023.
The BIS version history also contains older MR labels, including templates for an IMA RWA flow statement and separate VaR comparisons.
In the current standard the VaR comparison is part of the MR2 narrative. [BCBS revisions of 11 November 2021](https://www.bis.org/bcbs/publ/d529.htm) · [Current DIS50](https://www.bis.org/committees/bcbs/basel-framework/standard/dis/50/inforce/2023-01-01/published/2021-11-11)

| BCBS table or template | Content and scope |
| --- | --- |
| **MRA - General qualitative disclosure requirements related to market risk** | Annual flexible narrative on strategy, hedging, book designation and transfers, governance, internal risk transfers and risk systems for banks subject to the framework. |
| **MR1 - Market risk under the standardised approach** | Semiannual fixed capital requirements by sensitivities-based risk class, by DRC for non-securitisations and each securitisation portfolio, and for the residual risk add-on, plus the total and change narrative. |
| **MRB - Qualitative disclosures for banks using the IMA** | Annual flexible account of trading desks, IMA coverage, ES and stress-window methods, the NMRF stress-scenario measure (SES), DRC models and their validation. |
| **MR2 - Market risk for banks using the IMA** | Quarterly fixed group capital table for unconstrained and constrained ES, individual regulatory risk class ES, internal models capital charge (IMCC), SES, DRC, PLA surcharge and model-eligible desk subtotal, plus the SA comparisons and total capital requirement. |
| **MR3 - Market risk under the simplified standardised approach** | Semiannual fixed capital table by risk class for outright positions and by option method, with specific risk for securitisation. |

For a bank using both approaches, MR1 covers desks capitalised under SA and reconciles to the SA fallback amount shown in MR2.
The all-desk SA figure in MR2 covers the same bank with every desk treated under SA for that comparator.
The MR2 calculation distinguishes green and amber desks, their difference between IMA and SA, the fallback SA and the all-desk comparison in the total required by MAR33.43.
Read the current-quarter latest, average, high and low columns with the specified daily window for ES, IMCC and SES and weekly window for DRC, using the previous quarter's latest and average columns as comparisons.
The backtesting exception column and the VaR versus actual gains and losses narrative evaluate model behaviour, while ES and the other charges feed required capital.
Read MRB for which desks, instruments and modelling choices sit behind the result.
Reconcile MR1 to the relevant minimum-capital column in OV1 and use the DIS50 linkages to distinguish the modelled contribution from market risk RWA and the standardised output-floor basis in CMS1.
The standard's capital-to-RWA conversion is $12.5$, the reciprocal of the $8\%$ minimum total capital ratio. [BCBS DIS50.1 to DIS50.2 and template instructions](https://www.bis.org/committees/bcbs/basel-framework/standard/dis/50/inforce/2023-01-01/published/2021-11-11) · [BCBS RBC20.1 and RBC20.9, effective 1 January 2023](https://www.bis.org/committees/bcbs/basel-framework/standard/rbc/20/inforce/2023-01-01/published/2020-11-26)

### EU COREP and public disclosures

Commission Implementing Regulation (EU) 2021/453 applied from 5 October 2021.
Its COREP specific market risk reporting templates are **C 90.00**, trading book and market risk thresholds, and **C 91.00**, the alternative standardised approach (ASA) own-funds summary for in-scope institutions.
The latter shows unweighted delta, capital across the correlation scenarios and the DRC and residual risk components.
The binding legacy market risk returns use C 18.00 to C 23.00 for SA and C 24.00 for IMA during the deferral. [Implementing Regulation (EU) 2021/453, Articles 1 to 5 and Annexes](https://eur-lex.europa.eu/eli/reg_impl/2021/453/oj/eng) · [EBA reporting guidance on the original deferral, August 2024](https://www.eba.europa.eu/sites/default/files/2024-08/89032d91-4cd4-47c7-9496-3954db595933/FRTB%20postponement%20-%20Technical%20issues%20and%20Supervisory%20Benchmarking.pdf)

The EBA's final draft EBA/ITS/2024/02 and April 2026 consultation show the design for the expanded return family.
Use the following codes to navigate those drafts and verify the final taxonomy and reference date before filing. [EBA final draft, January 2024](https://www.eba.europa.eu/sites/default/files/2024-01/3b524236-7899-4b45-9561-4f565d9f5872/Final%20Report%20on%20amending%20ITS%20on%20reporting%20requirements%20for%20market%20risk%20%28FRTB%20reporting%29.pdf) · [EBA market risk consultation module, April 2026](https://www.eba.europa.eu/publications-and-media/publications/consultation-module-market-risk)

| Draft code or family | Data to expect |
| --- | --- |
| C 91.01 | Expanded ASA own-funds summary, including separate portfolio breakouts. |
| C 92.01 to C 92.06 and C 92.07.1 and C 92.07.2 | ASA sensitivities-based method detail by risk class, including separate FX templates. |
| C 93.00 | ASA residual risk add-on detail. |
| C 94.01 to C 94.03 | ASA default risk charge for non-securitisation, non-correlation securitisation and correlation trading portfolios. |
| C 95.00 | Alternative internal model approach (AIMA) summary. |
| C 96.01.1 to C 96.03 and C 96.04.1 to C 96.05.2 | AIMA RFET and stress-period detail, ES and partial ES, backtesting and attribution detail, and stress-scenario risk measures for NMRFs. |
| C 97.00 | AIMA trading desk information. |
| C 98.01.1 and C 98.01.2 and C 98.02.1 and C 98.02.2 | AIMA default risk and default model correlations. |
| C 99.00 | Economic profits and losses for the covered market risk business. |

On 6 November 2026 the EBA announced an extended timeline for the ITS package, with the first reference date for new requirements moved to 31 December 2027 and an instruction to follow its transition guidance when binding FRTB starts on 1 January 2027.
The final market risk taxonomy and any template-specific deviations from the package timeline are unconfirmed as of 4 December 2026.
The April draft proposed deleting the stress-period template C 96.01.2, which illustrates why an earlier inventory cannot be used as a production submission specification. [EBA announcement, 6 November 2026](https://www.eba.europa.eu/publications-and-media/press-releases/eba-outlines-next-steps-supervisory-reporting-simplification-and-extends-implementation-timelines) · [EBA November 2026 presentation](https://www.eba.europa.eu/sites/default/files/2026-11/68a429b8-963d-47bb-898b-8910014379b4/Day%202%20-%20consolidated%20presentation%20%281%29.pdf#page=54) · [EBA April consultation, market risk module](https://www.eba.europa.eu/publications-and-media/publications/consultation-module-market-risk)

Under the transition guidance, firms electing the Article 495v overall multiplier continue parallel legacy capital reporting and disclosure and report FRTB ASA in C 91.00 after the targeted adjustments and before the overall multiplier.
For public disclosure, use EU MRA and MRB for qualitative information and EU MR1, EU MR2 and EU MR3 for ASA, AIMA and SSA as applicable, with the EBA's instructions for any parallel CRR2 disclosure.
The FRTB public quantitative templates show amounts after targeted relief or multipliers and before the overall multiplier.
Tie the binding capital amount and the unscaled FRTB disclosure to their respective bases in the transition article and EBA guidance. [Commission Implementing Regulation (EU) 2024/3172, Section 15](https://eur-lex.europa.eu/eli/reg_impl/2024/3172/2026-04-16/eng) · [EBA transition guidance, August 2026](https://eba.europa.eu/sites/default/files/2026-08/363c9362-68f8-43ad-bf66-8a86c63e6b8e/3rd%20FRTB%20DA%20-%20Technical%20issues%20and%20Supervisory%20Benchmarking.pdf)

### UK and US

Under PRA PS1/26, the UK reporting package applies from 1 January 2027, with the FRTB IMA starting on 1 January 2028.
The supervisory own-funds templates include OF 90.00 for market risk authorisations, OF 91.01 to OF 91.10 for ASA and OF 18.00 to OF 23.00 for SSA.
The final package includes FRTB IMA templates OF 24.01 to OF 24.03 and retains the C 24.00 and FSA005 legacy returns during the IMA transition where applicable.
UKB MR1 discloses ASA capital components for in-scope firms, and UKB MRB and UKB MR2 cover the new IMA.
An institution with a transitional IMA permission follows the specified legacy disclosure provisions for the transitional period, including UK MRB, UK MR2-A, UK MR2-B, UK MR3 and UK MR4 as applicable.
Read the reporting annex for supervisory return scope and the disclosure annex for public table scope. [PRA PS1/26, January 2026](https://www.bankofengland.co.uk/prudential-regulation/publication/2026/january/implementation-of-the-basel-3-1-final-rules-policy-statement) · [PRA final returns and instructions](https://www.bankofengland.co.uk/-/media/boe/files/prudential-regulation/policy-statement/2026/january/ps126app17.pdf) · [PRA rule instrument, IMA disclosure transition](https://www.bankofengland.co.uk/-/media/boe/files/prudential-regulation/policy/pra-rulebook-instruments-2026.pdf#page=472)

In the US, FFIEC 102 is the current detailed Market Risk Regulatory Report for institutions subject to the market risk capital rule.
It collects VaR, stressed VaR, specific risk, incremental and comprehensive risk capital, positions subject to de minimis treatment and resulting RWA.
Consolidated holding company returns report market-risk RWA in FR Y-9C Schedule HC-R, and bank Call Reports use Schedule RC-R.
Regulation Q Subpart F also sets public disclosure requirements, including quarterly VaR and stressed VaR measures, applicable incremental and comprehensive risk measures, and comparisons of VaR with realised outcomes.
The March 2026 expanded risk-based approach proposal would change capital and disclosure, with information collection amendments handled separately.
Binding US FRTB returns and a first reference date are unconfirmed as of 4 December 2026. [FFIEC 102 current form and instructions](https://www.ffiec.gov/resources/reporting-forms/ffiec102) · [Federal Reserve holding-company return](https://www.federalreserve.gov/apps/reportingforms/Report/Index/FR_Y-9C) · [FFIEC Call Report, September 2026](https://www.ffiec.gov/resources/reporting-forms/ffiec031) · [Federal Reserve Regulation Q §217.212](https://www.federalreserve.gov/frrs/regulations/section-217212-market-risk-disclosures.htm) · [Joint US proposal, 27 March 2026](https://www.govinfo.gov/content/pkg/FR-2026-03-27/html/2026-05959.htm)

### Reading a disclosure

Start with the reporting entity, consolidation perimeter, reference dates, method and units in the bank's table headings.
Read the scope of each row and identify any local additions, including rows for internal risk transfers or supervisory add-ons.
Use the narrative and key metrics to trace a change to portfolio, market, methodology or scope movements where the bank provides that attribution.
For a comparison across banks, reconcile SA versus IMA coverage, any output floor or transitional basis, currency and any difference between charges and RWA.
An increase in a component measures the change in regulatory RWA or capital on the table's stated basis.
The public total alone cannot identify the positions, shock moves or hedges that produced it.

## Worked examples

### UBS Group MR1

Use UBS Group's *30 June 2026 Pillar 3 Report*, printed page 41, published 14 August 2026.
The report says UBS applies FRTB SA, and the MR1 column is in USD millions of **RWA**.
The consolidated SA total rose from USD 23,756 million at 31 December 2025 to USD 32,276 million at 30 June 2026.
That is an increase of USD 8,520 million, or 35.86% of the earlier total.
The current equity-risk component was USD 7,765 million, or 24.06% of the current total.
The corresponding Basel minimum charge for that equity-risk RWA is USD 621.20 million after conversion.
That conversion excludes capital buffers and any separate entity-level adjustments.
UBS attributes the overall movement mainly to asset size and other changes in Group Treasury linked to hedging activity and to movements in the Investment Bank.
The table quantifies the equity share, while the narrative supplies the bank's explanation of the overall change. [UBS Group report, printed page 41](https://www.ubs.com/content/dam/assets/cc/investor-relations/quarterlies/2026/2q26/pillar-3-2q26.pdf#page=43) · [UBS publication record](https://www.ubs.com/global/en/investor-relations/financial-information/pillar-3-disclosures.html) · [Run the arithmetic](code/frtb_26_reporting.py)

## Pitfalls

- Older and local templates can reuse the same label for a different purpose.
- Adding MR1 to the total in MR2 counts the SA fallback twice.
- Dividing a local RWA column by the conversion factor a second time after it has been converted understates capital.
- Summing already-rounded component lines can differ from the reported total.
- A combined market risk number cannot establish that an individual desk passed PLA.
- A proposed COREP template code cannot establish a binding filing date.

## Interview questions

> [!question]- frtb-report-public-vs-return | What distinguishes a Pillar 3 disclosure from COREP?
> Pillar 3 makes prescribed prudential information public, while COREP submits prescribed returns to supervisors.

> [!question]- frtb-report-mra | What is the purpose of MRA?
> It describes market risk governance, booking, hedging, internal transfers and risk reporting.

> [!question]- frtb-report-mr1 | What does MR1 cover?
> It shows the full standardised approach capital breakdown for positions in scope of that approach.

> [!question]- frtb-report-mixed-scope | How does IMA use change MR1 scope?
> MR1 shows the portfolios of desks capitalised under SA.
> MR2 separately gives the all-desk SA comparator.

> [!question]- frtb-report-mrb | What does MRB add to the numbers?
> It describes the IMA trading desks, model coverage, calibration, default and non-modellable risk methodologies and validation.

> [!question]- frtb-report-mr2 | What does current Basel MR2 report?
> It reports group IMA capital components, desk eligibility effects, SA comparators and backtesting information.

> [!question]- frtb-report-mr3 | What is current Basel MR3?
> It is market risk under the simplified standardised approach, with outright product and option-method detail.

> [!question]- frtb-report-vares | Why does MR2 mention VaR alongside ES?
> VaR supplies the backtesting comparison while ES feeds the model-based capital calculation.

> [!question]- frtb-report-units | What do you check before reconciling MR1 and OV1?
> Check the reporting perimeter and whether the selected column is capital or RWA, then convert as necessary.

> [!question]- frtb-report-eu-threshold | Which EU return determines the trading book and market risk thresholds?
> C 90.00 reports the inputs used to assess those thresholds.

> [!question]- frtb-report-eu-asa | What is the purpose of C 91.00?
> It summarises EU ASA market risk capital and includes the sensitivity and correlation-scenario breakdown.

> [!question]- frtb-report-eu-transition | Why can an EU firm have parallel market risk figures?
> An institution choosing the overall multiplier reports under both the legacy framework and the FRTB approaches as prescribed during transition.

> [!question]- frtb-report-uk-transition | Which UK supervisory returns bridge the IMA transition?
> C 24.00 and FSA005 continue for the relevant legacy IMA population during the transition.

> [!question]- frtb-report-us-return | Which US return collects the current market risk capital calculation?
> FFIEC 102 collects the detailed market risk measures and RWA for covered institutions.

> [!question]- frtb-report-us-disclosure | Where are US public market risk requirements specified?
> Regulation Q §217.212 specifies them for covered Federal Reserve-regulated institutions, with parallel agency rules.

> [!question]- frtb-report-ubs-equity | What share of UBS Group's June 2026 SA market risk RWA came from the equity-risk row?
> $24.06\%$, using USD 7,765 million of equity-risk RWA and USD 32,276 million of total SA market risk RWA.

> [!question]- frtb-report-attribution | Can a component share explain a period-on-period move?
> It shows the concentration of reported RWA at the reference date.
> Explaining movement requires prior-period quantities and any drivers, portfolio changes or methodology changes described by the bank.

## Further reading

- Read the official [DIS50 market risk disclosure chapter, November 2021 revision](https://www.bis.org/committees/bcbs/basel-framework/standard/dis/50/inforce/2023-01-01/published/2021-11-11).
- Compare the [EBA supervisory reporting framework versions, accessed 4 December 2026](https://www.eba.europa.eu/risk-and-data-analysis/reporting/reporting-frameworks).
- Trace market risk to the capital ratio and RWA in [Capital, RWA and the Basel Framework](../17-Regulatory-Capital-Basel-and-FRTB/01-Capital-RWA-and-the-Basel-Framework.md).
