---
type: concept
track: [quant-risk]
tier: senior
status: solid
prereqs: [implementation-status-by-jurisdiction, frtb-trading-and-banking-book-boundary, frtb-implementation-challenges-and-desk-strategy]
est_hours: 5
sources: [BCBS MAR and RCAP dashboard, September 2026 Basel III monitoring report, EU CRR3 and delegated regulations, PRA PS1/26 and CP9/26, US joint capital rule proposals, national regulators cited below]
---

# Global FRTB implementation status as of 4 December 2026

## TL;DR

- Track supervisory reporting, binding standardised capital and the availability of desk-level internal model approval separately.
- The EU starts binding FRTB capital on 1 January 2027 with temporary relief, after two delegated deferrals.
- The UK starts the standardised rules on 1 January 2027 and the new IMA on 1 January 2028.
- The US March 2026 proposal remains a proposal, with legacy market risk requirements still in force.
- Early adopters include Canada, Switzerland, Japan, Singapore and Hong Kong, with local scope, permissions and transitional treatments.

## Learning objectives

- Establish which market risk methodology drives a reporting figure or capital requirement at a specified legal entity and date.
- Read delegated legislation, regulator implementation instruments and RCAP evidence without conflating their roles.
- Identify local departures that affect standardised inputs, model eligibility or the final capital comparison.
- Build a rule-version schedule that can support simultaneous legacy, FRTB and comparator runs.

## Core concepts

### Basel baseline and monitoring

The Basel Committee on Banking Supervision (BCBS) issued the revised minimum market risk capital standard on 14 January 2019.
The original release specified 1 January 2022, and the consolidated Basel III implementation milestone following the GHOS deferral of 27 March 2020 was 1 January 2023.
The Basel benchmark includes a sensitivities-based full standardised approach (SA), a simplified standardised approach (SSA) for eligible banks and a supervisor-approved internal models approach (IMA) for eligible desks.
An IMA bank calculates standardised charges for non-eligible desks and relevant all-desk comparators.
Domestic law or supervisory rules establish the applicable requirements and reporting dates for each entity. [BCBS revised standard, 14 January 2019](https://www.bis.org/publications/201901-standards-minimum-capital-requirements-market-risk) · [GHOS deferral, 27 March 2020](https://www.bis.org/media-releases/20200327-governors-and-heads-supervision-announce-deferral-basel-iii-implementation-increase-operational) · [Consolidated BCBS MAR11 and MAR30](https://www.bis.org/committees/bcbs/basel-framework/standard/mar)

Use the RCAP implementation dashboard, dated 30 November 2026, for the stage of adoption and links to domestic documents.
The same programme separately assesses the consistency of domestic rules with the Basel standard.
Use the Basel III monitoring reports for estimated capital effects under full implementation on the report's reference portfolio, with the market-risk dashboard for the market risk contribution.
The 24 March 2026 report used data at 30 June 2025, and the 23 September 2026 report used data at 31 December 2025.
These are sample-based estimates with a different purpose from the RCAP implementation dates or a bank's actual binding charge. [BCBS RCAP dashboard, 30 November 2026](https://www.bis.org/committees/bcbs/rcap-dashboard) · [BCBS monitoring report, 24 March 2026](https://www.bis.org/publications/202603-qis-basel-iii-monitoring-report) · [BCBS monitoring report, 23 September 2026](https://www.bis.org/publications/202609-qis-basel-iii-monitoring-report)

### Jurisdiction matrix

SA reporting means a supervisory FRTB return or implementation exercise where a separate milestone is known.
A capital start date normally comes with its domestic return cycle, and the table calls out a separate reporting start where confirmed.
IMA availability means the rules provide a route to approval.
An individual bank or desk needs its own permission and continuing eligibility.

| Jurisdiction | FRTB supervisory reporting | Binding standardised capital and IMA | Local scope or departure |
| --- | --- | --- | --- |
| European Union | In-scope firms have filed ASA under the reporting-only framework since the ITS applied on 5 October 2021. | ASA, SSA and permission-based alternative IMA apply from 1 January 2027, with relief through 31 December 2029. | Temporary targeted and optional overall multipliers, plus specific IMA default and PLA relief, apply as described below. [Reporting ITS](https://eur-lex.europa.eu/eli/reg_impl/2021/453/oj/eng) · [CRR3](https://eur-lex.europa.eu/eli/reg/2024/1623/oj/eng) · [Relief regulation, OJ 11 September 2026](https://eur-lex.europa.eu/eli/reg_del/2026/1221/oj/eng/pdf) |
| United Kingdom | The ASA reporting package starts on 1 January 2027, with transitional returns for existing IMA and new IMA reporting from 1 January 2028. | ASA and SSA start on 1 January 2027, alongside the revised boundary, and permission-based FRTB IMA starts on 1 January 2028. | Existing IMA permissions have a transition during 2027, and the final ASA has fund look-through and residual-risk permission provisions. [PRA PS1/26, 20 January 2026](https://www.bankofengland.co.uk/prudential-regulation/publication/2026/january/implementation-of-the-basel-3-1-final-rules-policy-statement) |
| United States | Legacy market risk collections such as FFIEC 102 apply to covered firms, with a binding FRTB return start unconfirmed. | Current Subpart F rules apply, and both FRTB-style SA and desk model treatment are proposed with no confirmed effective date. | The reproposal uses a single expanded risk-based capital stack for the largest banking organisations and revises the trading-activity scope and PLA. [Regulation Q](https://www.federalreserve.gov/frrs/regulations/regulation-q-capital-adequacy-of-bank-holding-companies-savings-and-loan-holding-companies-and-state-member-banks.htm) · [Joint proposal, 27 March 2026](https://www.govinfo.gov/content/pkg/FR-2026-03-27/html/2026-05959.htm) |
| Canada | Basel Capital Adequacy Reporting (BCAR) carries the applicable SA and IMA data. | OSFI implemented revised market risk in fiscal Q1 2024, starting November 2023 or January 2024 depending on fiscal year-end, with SA and approved IMA in CAR Chapter 9. | OSFI allows specified exclusions for eligible collateral valuation adjustment and exposure-component funding valuation adjustment hedges. [CAR 2024 overview and transition](https://www.osfi-bsif.gc.ca/sites/default/files/2023-12/car24_chpt1_0.pdf) · [Current rule cycle, 10 September 2026](https://www.osfi-bsif.gc.ca/en/guidance/guidance-library/capital-adequacy-requirements-car-2027-chapter-9-market-risk) · [BCAR instructions](https://www.osfi-bsif.gc.ca/en/data-forms/reporting-returns/filing-financial-returns/financial-reporting-instructions/2026-basel-capital-adequacy-reporting-bcar) |
| Switzerland | FRTB is part of the prudential regime from 1 January 2025, and FINMA can require parallel SA runs for approved models. | MarO-FINMA provides SA, SSA and an authorised model approach from 1 January 2025. | The Swiss SSA adapts the former domestic SA, and permissions are institution-specific. [FINMA ordinances, 27 March 2024](https://www.finma.ch/en/news/2024/03/20240327-mm-basel-iii-umsetzung/) · [FINMA risk-model authorisation, accessed 4 December 2026](https://www.finma.ch/de/bewilligung/banken-und-wertpapierh%C3%A4user/bewilligungsaenderung/bewilligungs-und-genehmigungspflichten/risikomodelle/) |
| Japan | FSA capital and disclosure notices follow the relevant institution cohort, with a general earlier reporting-only date unconfirmed. | SA, eligible simplified treatment and permission-based modelling under the final rules apply from 31 March 2024 to internationally active and domestic internal-model institutions except highest designated parent companies. | Other domestic institutions and those parent companies apply the final package from 31 March 2025, with early adoption by notification possible from 31 March 2023. [FSA implementation schedule and final notices](https://www.fsa.go.jp/policy/basel_ii/) · [FSA English summary, 4 April 2024](https://www.fsa.go.jp/en/newsletter/weekly2024/581.html) · [FSA consolidated bank capital notice, 7 July 2025](https://www.fsa.go.jp/policy/basel_ii/ginkou1_clean.pdf) |
| Australia | Current market risk returns follow ARS 116.0, and a new FRTB reporting date is unconfirmed. | APS 116, effective 1 January 2025, uses the existing standard method or an APRA-approved model. | APRA plans to consult on a simplified FRTB, without NMRFs or modelled DRC and with streamlined internal risk transfers, with final timing unconfirmed. [APS 116 instrument, 27 November 2024](https://www.apra.gov.au/standards/aps-116) · [ARS 116.0 reporting](https://www.apra.gov.au/standards/ars-1160) · [APRA roadmap and corporate plan](https://www.apra.gov.au/news-and-publications/apras-roadmap-capital-and-liquidity-reforms-authorised-deposit-taking) |
| Singapore | The supervisory reporting phase started on 1 July 2024, before binding revised market risk capital. | MAS Notice 637 Part VIII applies SA, SSA and approved IMA from 1 January 2025 for banks incorporated in Singapore. | MAS specifies a Pillar 1 surcharge under Part VIII for applicable positions and requirements, including in the standardised market RWA calculation for the output floor. [MAS response to consultations, 20 September 2023](https://www.mas.gov.sg/-/media/mas-media-library/publications/consultations/ppd/2023/responses-to-public-consultations-on-mas-notice-637_20-sep-2023.pdf#page=4) · [Notice 637, 1 July 2024 version](https://www.mas.gov.sg/-/media/mas-media-library/regulation/notices/ppd/notice-637/mas-notice-637-effective-1-jul-2024.pdf) · [Notice 637, 1 January 2025 version](https://www.mas.gov.sg/-/media/mas-media-library/regulation/notices/ppd/notice-637/mas-notice-637-effective-1-january-2025.pdf) |
| Hong Kong SAR | The reporting-only stage started on 1 July 2024 under the revised Banking (Capital) Rules. | Binding standardised (STM), simplified and approval-based IMA rules started on 1 January 2025. | Local rules provide a de minimis capital exemption and require all-desk STM calculation for an IMA bank. [HKMA implementation briefing, 5 February 2024](https://www.hkma.gov.hk/media/eng/doc/about-the-hkma/legislative-council-issues/20240205e1.pdf#page=31) · [Commencement gazette notice, 10 October 2024](https://www.info.gov.hk/gia/general/202410/10/P2024101000354.htm) · [HKMA MR-1, revised 19 December 2025](https://brdr.hkma.gov.hk/eng/doc-ldg/docId/getPdf/20251217-8-EN/MR-1.pdf) |
| India | The final directions prescribe SSA capital, and a separate earlier full-SA reporting start is unconfirmed. | Final RBI directions of 21 September 2026 bring SSA into effect on 1 April 2027 for commercial banks within scope, with the existing rules applying in the interim. | The directions use SSA and supply local specific-risk treatment for Indian government securities, with a full-SA or IMA regime unconfirmed. [RBI final Directions and Table 1](https://www.rbi.org.in/Scripts/NotificationUser.aspx?Id=13705) · [RBI release, 21 September 2026](https://rbi.org.in/Scripts/BS_PressReleaseDisplay.aspx?prid=63636) |

The Hong Kong start date of 1 January 2025 comes from the commencement notice for the revised capital rules.
The date of 1 January 2026 in HKMA MR-1 is the effective date of the subsequent module revision associated with the Banking (Capital) (Amendment) Rules 2025. [Hong Kong commencement notice](https://www.info.gov.hk/gia/general/202410/10/P2024101000354.htm) · [HKMA MR-1 §1.5](https://brdr.hkma.gov.hk/eng/doc-ldg/docId/getPdf/20251217-8-EN/MR-1.pdf#page=8)

### Other G20 jurisdictions

France, Germany and Italy share the EU capital-rule dates in the matrix.
The sources below document additional national positions or explicitly limited evidence. [BCBS RCAP implementation history, 30 November 2026](https://www.bis.org/committees/bcbs/rcap-dashboard)

| Jurisdiction | Reporting, binding capital and model status |
| --- | --- |
| Argentina | The revised capital regime applies from 1 August 2026 under BCRA Communication A 8394 and uses a revised boundary and an SSA-style construction with component-specific scalars. The associated accounting return was amended from the August 2026 reporting period, with separate full-SA reporting and FRTB IMA unconfirmed. [BCRA rule, 29 January 2026](https://www.bcra.gob.ar/archivos/Pdfs/comytexord/A8394.pdf) · [BCRA regulatory summary](https://www.bcra.gob.ar/archivos/Pdfs/PublicacionesEstadisticas/informes/Normativa0126.pdf) · [BCRA return changes in Communication A 8427](https://www.bcra.gob.ar/archivos/Pdfs/comytexord/A8427.pdf) |
| Brazil | BCB's phased design introduced boundary and governance in January 2023 and DRC in July 2024, followed by binding SA sensitivity RWA and revised reporting from 1 January 2027 for in-scope segments. Resolution BCB 470 has a domestic real-denominated GIRR schedule, and a final FRTB IMA date is unconfirmed. [BCB phase announcement, 30 April 2025](https://www.bcb.gov.br/detalhenoticia/20653/nota) · [Resolution BCB 470, as amended](https://www.bcb.gov.br/estabilidadefinanceira/exibenormativo?numero=470&tipo=Resolu%C3%A7%C3%A3o+BCB) · [BCB reporting instruction 785](https://www.bcb.gov.br/estabilidadefinanceira/exibenormativo?numero=785&tipo=Instru%C3%A7%C3%A3o+Normativa+BCB) |
| China | NFRA rules apply from 1 January 2024, with tiered methods and a supervisory approval route for IMA by desk. Previously approved market risk models reverted to SA pending approval under the revised regime and the approval process includes parallel running. A separate national SA reporting-only commencement is unconfirmed. [NFRA Capital Rules, Articles 97 to 103](https://www.nfra.gov.cn/cn/view/pages/rulesDetail.html?docId=1134197&itemId=4214) · [NFRA transitional arrangements](https://www.nfra.gov.cn/cn/view/pages/governmentDetail.html?docId=1134198&generaltype=1&itemId=861) |
| Indonesia | OJK's market risk circular applies from 1 January 2024 and provides SA and simplified SA, with solo RWA reporting starting at the January 2024 position and consolidated reporting at the March 2024 position. Its prescribed capital methods are standardised. [OJK Basel implementation statement](https://ojk.go.id/en/kanal/perbankan/implementasi-basel/Pages/International-Financial-Reports.aspx) · [OJK circular and annexes, December 2022](https://ojk.go.id/id/regulasi/Pages/Perhitungan-Aset-Tertimbang-Menurut-Risiko-untuk-Risiko-Pasar-Bagi-Bank-Umum.aspx) |
| Korea | Revised rules apply from 1 January 2023 under the Detailed Regulations on Banking Supervision, with monthly market risk capital reporting for in-scope banks, binding SA and a simplified approach requiring approval, and a separate earlier reporting date unconfirmed. The domestic schedule prescribes standardised methods for capital. [Korean Financial Supervisory Service, Schedule 3-2 §§34 and 35](https://www.law.go.kr/LSW/flDownload.do?bylClsCd=200201&flSeq=144131431) · [BCBS jurisdictional implementation history, 30 November 2026](https://www.bis.org/pages/implementation-regulatory-consistency-assessment-programme-rcap/basel-iii-adoptionstatus.xlsx) |
| Mexico | The latest BCBS RCAP history records market risk requirements applying across positions and says the authorities are considering a trading and banking book distinction. FRTB SA reporting, binding SA and IMA dates are unconfirmed. [BCBS jurisdictional implementation history, 30 November 2026](https://www.bis.org/pages/implementation-regulatory-consistency-assessment-programme-rcap/basel-iii-adoptionstatus.xlsx) |
| Saudi Arabia | SAMA's revised SA and permission-based IMA apply from 1 January 2023, with a simplified alternative subject to local approval and an initial PLA monitoring arrangement. Its rulebook specifies SA calculations for model banks and approach-specific public disclosures. [SAMA market risk rules, December 2022](https://rulebook.sama.gov.sa/en/minimum-capital-requirements-market-risk) · [SAMA disclosure rules](https://www.rulebook.sama.gov.sa/en/22-market-risk) |
| South Africa | The Prudential Authority's road map scheduled SA reporting from 1 January 2025 and SA capital from 1 July 2025. The regime provides SA, SSA subject to local eligibility and permission, and approved IMA, for which the road map set binding phases on 1 July 2025 and 1 July 2026. [Prudential Communication 18 of 2024, Appendix A](https://www.resbank.co.za/content/dam/sarb/publications/prudential-authority/pa-public-awareness/covid-19-response/2024/Prudential%20Communication%2018%20of%202024-FRTB%20and%20CVA%20implementation%20roadmap.pdf) · [Prudential standard and determinations, 30 June 2025](https://www.resbank.co.za/en/home/publications/publication-detail-pages/prudential-authority/pa-public-awareness/Communication/2025/Prudential-Communication-9-of-2025) · [SARB Financial Stability Review, November 2026](https://www.resbank.co.za/content/dam/sarb/publications/reviews/finstab-review/2026/second-edition/fsr-nov-2026.pdf#page=68) |
| Türkiye | The banking regulator has published separate draft standardised and simplified-standardised rules. Final application, FRTB reporting and new IMA dates are unconfirmed. [BDDK draft SA](https://www.bddk.org.tr/Mevzuat/DokumanGetir/1336) · [BDDK draft SSA](https://www.bddk.org.tr/Mevzuat/DokumanGetir/1287) · [RCAP history, 30 November 2026](https://www.bis.org/pages/implementation-regulatory-consistency-assessment-programme-rcap/basel-iii-adoptionstatus.xlsx) |

For Russia, the RCAP history says that implementation information has not been collected since 2021.
A current FRTB position for Russia is unconfirmed. [Notes tab of the BCBS implementation history](https://www.bis.org/pages/implementation-regulatory-consistency-assessment-programme-rcap/basel-iii-adoptionstatus.xlsx)

### EU legal sequence and relief

CRR3, Regulation (EU) 2024/1623 of 31 May 2024, introduced the binding FRTB approaches and otherwise generally applied from 1 January 2025.
Under Article 461a, Commission Delegated Regulation (EU) 2024/2795 of 24 July 2024 moved the FRTB own-funds application to 1 January 2026.
Commission Delegated Regulation (EU) 2025/1496 of 12 June 2025 moved it again to 1 January 2027.
During the deferral, firms continued applying the legacy market risk capital framework and reporting FRTB ASA where required.
Delegated Regulation (EU) 2026/1221 of 4 June 2026 applies from 1 January 2027 and introduces temporary relief while retaining that start date. [CRR3 Article 3](https://eur-lex.europa.eu/eli/reg/2024/1623/oj/eng) · [First deferral](https://eur-lex.europa.eu/eli/reg_del/2024/2795/oj/eng) · [Second deferral](https://eur-lex.europa.eu/eli/reg_del/2025/1496/oj/eng) · [Relief regulation, OJ 11 September 2026](https://eur-lex.europa.eu/eli/reg_del/2026/1221/oj/eng/pdf)

Until 31 December 2029, Article 495s requires a $0.90$ multiplier for ASA sensitivities-based-method capital and for SSA capital.
The ASA multiplier applies to the sensitivities-based component, with DRC and residual-risk treatment governed separately.
Article 495l requires a zero multiplier on internal DRC probability-of-default estimates for an issuer or obligor whose exposures qualify for zero SA DRC risk weight.
This includes qualifying sovereigns and uses the SA DRC test as the eligibility condition.
Basel MAR22.7 gives national authorities discretion over zero SA DRC risk weights for sovereigns, public sector entities and multilateral development banks, while MAR33.21 explicitly includes domestic-currency sovereign trading positions in the IMA DRC scope.
A default treatment leaves applicable general interest rate and other market risk charges to their own rules. [EU relief regulation, Articles 495l and 495s](https://eur-lex.europa.eu/eli/reg_del/2026/1221/oj/eng/pdf) · [BCBS MAR22.7](https://www.bis.org/committees/bcbs/basel-framework/standard/mar/22/inforce/2023-01-01/published/2020-03-27) · [BCBS MAR33.21](https://www.bis.org/committees/bcbs/basel-framework/standard/mar/33/inforce/2023-01-01/published/2020-06-05)

Article 495v permits eligible institutions to use an optional overall multiplier when revised capital after targeted relief exceeds legacy capital on the prescribed comparison.
The comparison uses the CRR versions in force on 8 and 9 July 2024 and the eligibility test uses the position as of 31 March 2027.
Institutions electing the treatment must notify the supervisor, calibrate the ratio quarterly and continue reporting and disclosing the specified legacy figures.
Once an institution exits the election, Article 495v bars it from re-entering.
Firms using solely the simplified approach cannot elect the overall multiplier.
Other provisions address PLA, verifiable prices for new instruments, funds and hedged equity.
Article 495p zeroes the RRAO on specified volatility-linked instruments, options exercisable on a finite set of dates and same-currency CMS spread options when no other residual-risk criterion applies. [EU relief regulation, Articles 495i to 495v](https://eur-lex.europa.eu/eli/reg_del/2026/1221/oj/eng/pdf) · [Commission explanatory Q&A, 4 June 2026](https://finance.ec.europa.eu/publications/questions-and-answers-banking-package-amending-market-risk-requirements-preserve-international-level)

### UK and US rulemaking

In PS1/26, the PRA finalised a transitional permission for continuing legacy IMA during 2027 while allowing firms to adopt ASA across their whole trading book from 1 January 2027.
The PRA's CP9/26 of 19 June 2026 proposes adjustments for the 1 January 2028 FRTB IMA start, including longer PLA monitoring, RFET and NMRF changes and changes to ASA/IMA aggregation.
The consultation closed on 18 September 2026, and the final disposition of the proposed IMA amendments is unconfirmed. [PRA PS1/26 §3](https://www.bankofengland.co.uk/prudential-regulation/publication/2026/january/implementation-of-the-basel-3-1-final-rules-policy-statement) · [PRA CP9/26](https://www.bankofengland.co.uk/prudential-regulation/publication/2026/june/basel-3-1-adjustments-to-the-internal-model-approach-for-market-risk-consultation-paper)

US agencies released the original Basel III endgame proposal on 27 July 2023, proposing a transition beginning on 1 July 2025 and full compliance on 1 July 2028.
The agencies extended that proposal's comment period to 16 January 2024. [Original joint proposal](https://www.federalreserve.gov/newsevents/pressreleases/bcreg20230727a.htm) · [Joint comment extension, 20 October 2023](https://www.federalreserve.gov/newsevents/pressreleases/bcreg20231020a.htm)
The Federal Reserve's 10 September 2024 Barr speech outlined intended re-proposal changes.
The joint agencies released a new proposal on 19 March 2026, published it on 27 March 2026 and set 18 June 2026 as the comment deadline.
The proposed market risk framework applies to covered organisations under the proposed trading-activity scope, introduces a sensitivities-based SA and retains an approval-based desk model route.
Among the US-specific policy choices are a higher, indexed dollar trading threshold and a PLA based on the Kolmogorov-Smirnov statistic alone.
The agencies' proposed broader capital approach replaces the dual stack for the largest covered banks.
The November RCAP entry still records a published draft, and a US final rule and effective date are unconfirmed as of 4 December 2026. [Barr speech](https://www.federalreserve.gov/newsevents/speech/barr20240910a.htm) · [Joint release, 19 March 2026](https://www.federalreserve.gov/newsevents/pressreleases/bcreg20260319a.htm) · [Federal Register, proposed Subpart F](https://www.govinfo.gov/content/pkg/FR-2026-03-27/html/2026-05959.htm) · [Federal Reserve docket](https://www.federalreserve.gov/apps/proposals/FR-2026-0007-01/details) · [RCAP dashboard](https://www.bis.org/committees/bcbs/rcap-dashboard)

## Worked examples

### Dates for a group with EU and UK trading entities

Measure from the EU's original 1 January 2025 application milestone to its binding FRTB start on 1 January 2027.
The two deferrals total 730 elapsed calendar days.
The UK ASA starts on the same date as EU binding FRTB, while its new IMA start on 1 January 2028 comes 365 calendar days later.
For the 2027 runs, the EU entity can have FRTB AIMA capital if approved, while a UK entity with a transitional permission can still have a legacy-model charge.
Schedule distinct model approval and reporting flags rather than routing by the date alone. [Run the calendar checks](code/frtb_23_implementation.py)

### EU targeted and overall multipliers

Take a hypothetical eligible EU firm with ASA sensitivities-based capital of 100 currency units and other covered charges of 20 after any component-specific relief.
Article 495s scales the sensitivities component to 90, so the charge after that relief is 110.
If the comparable legacy requirement is 88 and the Article 495v conditions and notification are satisfied, the overall ratio is $0.80$.
Applying the ratio to 110 returns the illustrative legacy-comparable charge of 88.
This simplified capital comparison assumes that output-floor effects and other adjustments do not change the inputs. [EU relief regulation, Articles 495s and 495v](https://eur-lex.europa.eu/eli/reg_del/2026/1221/oj/eng/pdf) · [Run the capital checks](code/frtb_23_implementation.py)

## Pitfalls

- A reporting-only start can predate the capital rule by years.
- A final published rule can have a future application date.
- A local relief multiplier can apply to specific components before a separate overall multiplier.
- A sovereign default-risk carve-out gives no automatic exemption from interest rate or FX charges.
- An IMA rule and a particular firm's approved trading desks answer different questions.
- A consolidated group can operate several capital and reporting bases for the same reference date.

## Interview questions

> [!question]- frtb-impl-three-dates | Which implementation milestones should a risk system track?
> Track reporting, binding standardised capital and eligibility to use the new IMA separately.

> [!question]- frtb-impl-rcap | What does the RCAP adoption dashboard report?
> It tracks how far each jurisdiction has progressed in adopting the standards and links to domestic materials.

> [!question]- frtb-impl-monitoring | What is the role of the Basel III monitoring reports?
> They estimate capital effects using sample data under the stated implementation assumptions.

> [!question]- frtb-impl-eu-first-act | What did the first EU delegated deferral do?
> It moved the binding own-funds start to 1 January 2026.

> [!question]- frtb-impl-eu-second-act | What did the second EU delegated deferral do?
> It moved the binding own-funds start to 1 January 2027.

> [!question]- frtb-impl-eu-relief | What does the subsequent EU relief regulation change?
> It adds targeted transitional treatments and a separate elective overall multiplier from the existing capital start date.

> [!question]- frtb-impl-eu-sovereign | Which condition governs the EU temporary zero-PD treatment?
> The issuer's exposures must qualify for a zero risk weight under the SA DRC rules.

> [!question]- frtb-impl-uk-transition | Which approaches can drive UK capital during the transition?
> The new standardised approaches and, for firms with the transitional permission, their existing IMA.

> [!question]- frtb-impl-us-scope | What is the US operational baseline during rulemaking?
> Apply current Subpart F and its reporting requirements to covered institutions.

> [!question]- frtb-impl-us-proposed-pla | What PLA statistic does the US reproposal use?
> It uses the Kolmogorov-Smirnov statistic as its PLA metric.

> [!question]- frtb-impl-canada-calendar | Why can Canadian first-quarter dates differ by institution?
> The capital transition is linked to the institution's fiscal-year calendar.

> [!question]- frtb-impl-swiss-method | Which market risk methods does the Swiss ordinance provide?
> It provides SA, a local simplified standardised approach and a model approach subject to authorisation.

> [!question]- frtb-impl-japan-cohort | How does Japan phase applicability?
> It uses separate institution cohorts and permitted early adoption by notification.

> [!question]- frtb-impl-australia-roadmap | What does APRA plan to omit from its simplified FRTB?
> The roadmap excludes NMRFs and a modelled default risk charge.

> [!question]- frtb-impl-hong-kong | When did Hong Kong's revised market risk capital requirement start?
> It became binding on 1 January 2025 after a reporting-only period.

> [!question]- frtb-impl-india-method | Which approach does the RBI's final direction implement?
> It implements the simplified standardised approach for covered commercial banks.

> [!question]- frtb-impl-china-permission | Can a previously approved Chinese market risk model roll directly into the revised regime?
> The transition requires a return to SA, with separate supervisory acceptance for the new model approach.

> [!question]- frtb-impl-brazil-phases | Why is there more than one FRTB milestone in Brazil?
> The BCB published separate phases for the boundary, default risk, standardised sensitivities and future work on IMA.

## Further reading

- Compare the domestic regimes with [BCBS MAR, consolidated standard](https://www.bis.org/committees/bcbs/basel-framework/standard/mar).
- Inspect the domestic links, implementation history and coverage in the [BCBS RCAP dashboard, 30 November 2026](https://www.bis.org/committees/bcbs/rcap-dashboard).
- Use the [section overview](../17-Regulatory-Capital-Basel-and-FRTB/19-Implementation-Status-by-Jurisdiction.md) for the broader Basel III timeline.
- Compare capital dates with public disclosure and prudential return dates in [Regulatory reporting and Pillar 3 disclosure](26-Regulatory-Reporting-and-Pillar-3-Disclosure.md).
