---
type: concept
track: [quant-risk, quant-dev]
tier: advanced
status: solid
prereqs: [frtb-trading-and-banking-book-boundary, credit-risk-capital-sa-and-irb, frtb-default-risk-charge-and-residual-risk-add-on, frtb-map-and-how-to-read-mar]
est_hours: 6
sources: [Basel Framework RBC25 Boundary between the banking book and the trading book (version effective 1 January 2023 read on bis.org on 4 December 2026), Basel Framework MAR11 and MAR12 (versions effective 1 January 2023), Basel Framework CRE20 (version effective 30 November 2026) and CRE22 (version effective 1 January 2023), PRA Rulebook Trading Book (CRR) Part (version in force from 1 January 2027 read on 4 December 2026), ECB guide to internal models (June 2026) Market risk CRR3 chapter section 2, CRR Article 104a consolidated text (Regulation (EU) No 575/2013 as amended read on 4 December 2026), EBA Single Rulebook Q&A 2023_6769 (rejected 24 April 2023), US joint proposal Regulatory Capital Rules Category I and II Banking Organizations (Federal Register 27 March 2026 document 2026-05959) sections __.203 __.204(f) and __.205(g), ECB Targeted Review of Internal Models project report (April 2021) section 4.4]
---

# Scope, Boundary and Internal Risk Transfers

## TL;DR

- The trading book is defined instrument by instrument at inception by purpose (RBC25.5), with lists that force instruments in (RBC25.6), force them out (RBC25.8) and presume them in unless the supervisor explicitly agrees otherwise (RBC25.9, RBC25.10); FX and commodity risk of the banking book is in market risk scope regardless (MAR11.1, MAR12.6).
- A switch between books needs extraordinary circumstances, senior management and supervisory approval and public disclosure, and its capital saving becomes a disclosed Pillar 1 surcharge, even when the switch is forced on the bank (RBC25.14 to RBC25.16 and their FAQs).
- Internal risk transfers from the trading book to the banking book never count (RBC25.19); credit and equity IRTs into the trading book count only if the trading book buys an exactly matching external hedge (RBC25.21), and GIRR IRTs only through a supervisor-approved IRT desk capitalised standalone (RBC25.25).
- The cliffs are large: in the example a matched credit IRT costs 960,000 of capital and a 75% external hedge costs 6,450,000, and a standalone GIRR IRT desk costs 1,088,944 against 155,563 if it could net with the rates desk.
- The UK (from 1 January 2027) holds the reclassification surcharge until maturity, while the US March 2026 proposal lets it decay with the position's balance sheet value and waives it for switches outside the bank's control, which Basel does not.

## Learning objectives

- Assign an instrument to the trading or banking book using RBC25.5 to RBC25.10 and defend the choice to a supervisor.
- Compute the reclassification surcharge and its run-off under Basel, UK and US rules.
- Decide whether a credit, equity, GIRR or CVA internal risk transfer is recognised and which legs enter market risk capital, and price both outcomes.
- Find net short banking book positions that must move to the trading book.
- Size a structural FX position under MAR11.3 and state the conditions for excluding it.

## Core concepts

### What is in scope

Market risk covers default, interest rate, credit spread, equity, FX and commodity risk of trading book instruments, plus FX and commodity risk of banking book instruments (MAR11.1).
The trading book is every instrument that meets RBC25.2 to RBC25.13; everything else is banking book (RBC25.1).
Two gates apply before any purpose test: there must be no legal impediment to selling or fully hedging the instrument (RBC25.3), and the bank must fair value it daily through P&L (RBC25.4).
Banking book FX and commodity positions are treated as if they sat on notional trading desks (MAR12.6); a notional desk needs no traders and meets only the quantitative desk tests if the bank wants the IMA for it (FAQ1 to MAR12.6).

### The assignment rules

| Rule | Content | Paragraph |
| :--- | :--- | :--- |
| Purpose test | Designate as trading book at first recognition if held for short-term resale, profiting from short-term price moves, locking in arbitrage, or hedging those | RBC25.5 |
| Periodic sales | Periodic sale activity alone does not prove short-term resale | FAQ1 to RBC25.5 |
| Deemed trading book | Correlation trading portfolio; instruments that would give a net short credit or equity position in the banking book; securities underwriting commitments | RBC25.6 |
| Mandatory banking book | Unlisted equities, securitisation warehousing, direct real estate, retail and SME credit, funds that cannot be looked through or priced daily, hedge funds, derivatives and funds on these, and hedges of them | RBC25.8 |
| Presumptive trading book | Accounting trading assets and liabilities, market-making, eligible fund investments, listed equities, trading-related repo, options and embedded derivatives from own banking book issuance relating to credit or equity | RBC25.9 |
| Deviation | Only with explicit supervisory approval, on evidence the instrument is not held for an RBC25.5 purpose | RBC25.10 |
| Supervisory override | The supervisor may move an instrument either way, except the RBC25.6 and RBC25.8 lists | RBC25.11, RBC25.12 |
| Governance | Documented policies; ongoing evaluation by control functions; at least yearly internal audit | RBC25.13 |

Details that settle real cases:

- A net short credit or equity position exists when the banking book's present value rises if an equity price falls or a spread widens (footnote 1 to RBC25.6); the bank must monitor continuously that no instrument creates a non-negligible net short position (FAQ1 to RBC25.6), and a banking book CDS that over-hedges loans moves the excess to the trading book (FAQ2 to RBC25.6).
- Repo-style transactions for liquidity management valued at accrual are not on the presumptive list (footnote 4 to RBC25.9); "trading-related" repo is for market-making, arbitrage or creating short positions (FAQ1 to RBC25.9).
- An embedded credit or equity option in the bank's own banking book liability is bifurcated: the derivative goes to the trading book, the host stays, and no internal risk transfer is involved (FAQ2 to RBC25.9); a floor on an equity-linked bond is such an option (FAQ4 to RBC25.9).
- An FX option hedging banking book FX risk is presumed trading book; only explicit supervisory approval keeps it in the banking book (FAQ3 to RBC25.9).
- Retail and SME lending commitments are banking book (FAQ1 to RBC25.8); money market instruments in the trading book carry CSR (FAQ1 to RBC25.2).
- Fund investments that cannot be looked through but are trading book are capitalised under the SA even at an IMA bank (MAR11.9).

### Reclassification and the surcharge (RBC25.14 to RBC25.17)

- Switching is strictly limited, prohibited for regulatory arbitrage, and allowed only in extraordinary circumstances, such as a publicly announced restructuring that permanently closes desks or a change in accounting standards that allows fair value through P&L (RBC25.14).
- Market events, a change in liquidity, or a change of trading intent alone are not valid reasons (RBC25.14); "change in accounting standards" means the standards themselves, not a reclassification within them (FAQ1 to RBC25.14).
- "Without exception, a capital benefit as a result of switching will not be allowed": the bank computes its total capital requirement across both books immediately before and after the switch, and any reduction is imposed as a disclosed Pillar 1 surcharge, fixed at the switch and run off as positions mature or expire in a manner agreed with the supervisor (RBC25.15).
- The surcharge applies even when the switch is beyond the bank's control, for example the delisting of an equity (FAQ1 to RBC25.15).
- Every reassignment needs senior management approval, documentation, internal review, prior supervisory approval and public disclosure, and is irrevocable (RBC25.16); an accounting reclassification into trading may switch automatically, but a move to the banking book always needs approval and the surcharge still applies (RBC25.16(3) and FAQ2 to RBC25.16).
- Policies are updated at least yearly and must define how an extraordinary event is identified (RBC25.17).

$$
\text{Surcharge} = \max\left(0,\ K^{\text{TB}+\text{BB}}_{\text{before}} - K^{\text{TB}+\text{BB}}_{\text{after}}\right)
$$

### Internal risk transfers (RBC25.18 to RBC25.34)

An internal risk transfer is an internal written record of a transfer of risk within the banking book, between the books, or between trading desks (RBC25.18); for securities moved at market value the rule is reassignment, not IRT (FAQ1 to RBC25.16).

| Direction and risk | Recognised when | Capital treatment | Paragraph |
| :--- | :--- | :--- | :--- |
| Trading book to banking book, any risk | Never | Ignored for capital | RBC25.19 |
| Banking book to trading book, credit | The trading book buys an external hedge from an eligible third party that exactly matches the IRT, meeting the CRE22 credit risk mitigation requirements against the banking book exposure | Banking book exposure hedged; both the IRT's trading book leg and the external hedge in market risk | RBC25.21(1), RBC25.22 |
| Banking book to trading book, equity | Exactly matching external hedge recognised as a hedge of the banking book equity exposure | As for credit | RBC25.21(2), RBC25.22 |
| Credit or equity, not matched | - | Banking book unhedged; external hedge fully in market risk; IRT trading book leg excluded | RBC25.23 |
| Over-hedge | - | Short banking book position created by the IRT is capitalised under market risk | RBC25.24 and footnote 8 |
| GIRR | Documented against the banking book risk and its sources; executed with a supervisor-approved IRT desk; capitalised on the IRT desk standalone | Trading book leg is a trading book instrument; banking book leg enters the banking book interest rate risk measure | RBC25.25, RBC25.26 |
| Between trading desks | Generally recognised; IRT-desk transfers only under RBC25.25 to RBC25.27 | No portfolio effects between SA and IMA desks in aggregation | RBC25.28 and its FAQ1 |
| CVA portfolio and trading book | Documented against the CVA risk; curvature, DRC or RRAO-bearing IRTs need an exactly matching external hedge | CVA side in CVA capital, other side in market risk | RBC25.31 to RBC25.33 |

- External hedges may be several trades with several counterparties if the aggregate exactly matches the IRT, and vice versa (RBC25.21).
- The 60% cap on a credit derivative without restructuring limits the banking book's credit risk mitigation, not the IRT amount (footnote 7 to RBC25.21).
- The GIRR IRT desk need not meet the qualitative desk criteria of MAR12.4, only backtesting and PLA, and may hold nothing but GIRR IRTs and their qualifying external hedges (FAQ1 to RBC25.25); external hedges can be executed through another desk acting as agent if the internal transfer exactly matches (RBC25.27).
- Eligible CVA hedges, including their FX and commodity risk, are removed from market risk (RBC25.30 and its FAQ1).

### Structural FX and other exclusions (MAR11.3 to MAR11.6)

A bank whose capital is in its domestic currency can protect its capital ratio from FX moves by running a structural position in the foreign currency, and the supervisor may let it exclude that position from the net open FX position (MAR11.3) if:

1. it hedges the capital ratio against FX moves;
2. it is structural, from investments in unconsolidated affiliates or consolidated subsidiaries and branches;
3. the exclusion is limited to the amount that neutralises the ratio's sensitivity to the exchange rate;
4. it lasts at least six months;
5. it follows a structural FX policy pre-approved by the supervisor;
6. it is applied consistently for the life of the assets;
7. the positions and amounts are documented for supervisory review.

With capital $C = C_{\text{dom}} + P S$ and $\text{RWA} = R_{\text{dom}} + R_{\text{for}} S$, where $S$ is the price of one unit of foreign currency, setting $\partial(C/\text{RWA})/\partial S = 0$ gives

$$
P^{*} = \frac{C}{\text{RWA}} \times R_{\text{for}},
$$

the capital ratio times the foreign-currency RWA.
With that $P^{*}$ the capital and the RWA have the same currency mix, so the ratio is unchanged for every exchange rate, not only for small moves.
Positions in items deducted from capital need no FX charge (MAR11.4), holdings of capital instruments deducted or weighted at 1250% stay out of the market risk framework unless a dealer exception applies (MAR11.5), and requirements apply on a consolidated basis with netting across entities only where the SA allows full offset (MAR11.6).

### Jurisdictional differences

| Topic | Basel | EU (CRR, ECB) | UK (PRA Rulebook from 1 January 2027) | US (proposal of 27 March 2026) |
| :--- | :--- | :--- | :--- | :--- |
| Lists | RBC25.6, RBC25.8, RBC25.9 | CRR Article 104; the ECB presumes accounting held-for-trading positions are in the regulatory trading book and expects a justified list of exclusions (guide, section 2.2, paragraph 3) | Trading Book (CRR) Part Article 104(2) mandatory non-trading book list and 104(6) trading book categories; deviations from 104(6) need a PRA permission (104(8)) | "Market risk covered position" defined in section __.203 with its own lists |
| Reclassification approval | Senior management and prior supervisory approval (RBC25.16) | Competent authority permission, management body approval, evidence the position no longer meets Article 104 (Article 104a) | PRA permission in extraordinary circumstances, not solely market events; same-business-day reassignment of a position acquired for the trading book is allowed (Article 104a(1)(c), (2)) | Senior management approval and documentation; notify the agency within 30 days of a material re-designation (section __.204(f)(1)) |
| Capital benefit | Disclosed Pillar 1 surcharge fixed at the switch, run off as agreed with the supervisor; applies even when beyond the bank's control (RBC25.15 and FAQ1) | Reduction disclosed and not recognised until maturity unless the authority permits; net change measured after minus before (Article 104a(3), (4)) | Additional requirement equal to the net reduction, held until the positions mature or expire (Article 104a(4)) | Add-on of $\max(0, \text{before} - \text{after})$, may decrease in proportion to the fall in balance sheet value; none, with prior notification, if the re-designation is outside the bank's control, including for accounting (section __.204(f)(2)) |
| Credit IRT match | External hedge exactly matches (RBC25.21) | Article 106(3), with the ECB expecting every internal hedge to be identifiable (guide, paragraph 8) | Third-party positions that exactly match the internal hedge (Article 106(3)); net short amount subtracted from the internal hedge (Article 106(8)) | Terms identical to the external hedge at initiation aside from amount; an excess IRT amount is handled separately (section __.205(g)(1)(i)) |
| GIRR IRT desk | Supervisor-approved desk, standalone (RBC25.25) | Article 106(5) separate portfolio for internal interest rate transfers (guide, footnote 4) | Dedicated general interest rate internal hedge portfolio; a notional desk where none exists (Articles 104b(4), 106(9)) | Desk approved by the agency for interest rate IRTs; a dedicated notional desk computes capital standalone (section __.205(g)(1)(ii)) |

Other differences worth knowing:

- The US proposal raises the dollar threshold for market risk capital from 1 billion to 5 billion of trading assets plus liabilities, measured as four-quarter averages, keeps the 10% of total assets test, and applies market risk rules to Category I and II holding companies regardless of trading size (Federal Register, 27 March 2026, section II.A).
- The ECB expects banks to show that internal transactions inside the IMA scope do not contribute to own funds, to include back-to-back trades and their P&L in market risk and backtesting, to keep instruments lent or repoed out in the calculation and leave borrowed ones out, and to exclude CVA, DVA and AVA from APL and HPL (guide, section 2.2, paragraphs 8 to 11).
- An EBA Q&A asking whether arm's length trades between Treasury and a market-making desk fall under Article 104a was rejected as not needing guidance (Q&A 2023_6769, 24 April 2023), so banks rely on their own policies there.
- The EU and UK texts reached here describe the same economics as Basel but with different numbering; check the paragraph in the national text before quoting it.

### How banks run the boundary in practice

- A booking model maps every book in the general ledger to trading or banking, to a desk and to a regulatory treatment, and the trading book control function reconciles it to the accounting classification; the ECB expects a list of held-for-trading positions outside the regulatory trading book with justifications (guide, section 2.2).
- Evidence of trading intent is the desk mandate, limits and inventory ageing reports that MAR12.5 requires for every desk; long-aged inventory on a trading desk is the classic supervisory question.
- IRT controls match each internal trade to its external hedge by notional, maturity, reference entity and terms, because "exactly matches" is binary.
- Supervisory findings: the ECB's TRIM investigations of 31 banks' market risk models (pre-FRTB, report of April 2021) recorded 152 findings on the scope of the IMA, including FX positions of banking book items that were miscalculated, not modelled or not capitalised, inadequate internal definition and documentation of the trading book boundary, lack of monitoring of trading intent, unsubstantiated exclusions from the IMA, and back-to-back transactions excluded despite residual risk (TRIM report, section 4.4.2).

## Worked examples

All numbers are printed and asserted by [code/frtb_02_boundary_irt.py](code/frtb_02_boundary_irt.py).
Positions and balance sheets are hypothetical; the reporting currency is USD.

### Example 1: reclassifying a bond when a desk closes

A bank permanently closes a desk, an RBC25.14 extraordinary circumstance, and asks to move a 7-year senior BBB bond of XCORP (notional 50,000,000, value 49,000,000) to the banking book.
In the trading book it has GIRR sensitivities of -125,000,000 (5y) and -175,000,000 (10y) and CSR sensitivities of -120,000,000 (5y) and -180,000,000 (10y) in bucket 5 at 3.0%.

- SbM: the high correlation scenario binds (same issuer, two tenors, $\rho = 65\%$ for CSR, $e^{-0.03}$ for GIRR, both scaled by 1.25 and capped), giving 10,918,905.
- DRC: $6\% \times (75\% \times 50{,}000{,}000 - 1{,}000{,}000) = 2{,}190{,}000$.
- Trading book total: 13,108,905.
- Banking book after the switch: $8\% \times 75\% \times 49{,}000{,}000 = 2{,}940{,}000$ with the 75% base risk weight for a BBB corporate (CRE20.42 Table 10).
- Surcharge: $13{,}108{,}905 - 2{,}940{,}000 = 10{,}168{,}905$, disclosed as Pillar 1 (RBC25.15).

The bond's value then falls to 45,000,000 and 30,000,000 before maturity.
Under the US proposal the add-on follows the balance sheet value: 10,168,905, 9,338,790, 6,225,860, then 0.
Under the UK rule it stays at 10,168,905 until maturity.
Basel leaves the method to the supervisor; proportional run-off is one schedule a supervisor could agree.

### Example 2: a credit IRT, matched and unmatched

The banking book holds a 40,000,000 loan to ACME (BBB, 75%) and buys protection from the trading book through an internal CDS.

- Matched: the trading book buys 25,000,000 and 15,000,000 of external protection from an A-rated bank, 40,000,000 in aggregate (RBC25.21).
  The banking book exposure takes the protection provider's 30% risk weight under substitution (CRE20.18 Table 6, CRE22.79): $8\% \times 30\% \times 40{,}000{,}000 = 960{,}000$.
  In the trading book the internal leg (sold protection) and the external hedge (bought protection) are the same CSR risk factor and the same obligor in DRC, so they offset to 0.
- Unmatched: only 30,000,000 is bought externally.
  The IRT is not recognised (RBC25.23): the loan keeps $8\% \times 75\% \times 40{,}000{,}000 = 2{,}400{,}000$, the internal leg is excluded, and the external hedge alone is a short credit position with sensitivity $30{,}000{,}000 \times 4.5 = 135{,}000{,}000$ and CSR capital $3\% \times 135{,}000{,}000 = 4{,}050{,}000$.
  Its DRC is zero: a net short with no long gives $\max(0, 0 - \text{HBR} \times \ldots) = 0$ (MAR22.25).
- Total: 960,000 matched against 6,450,000 unmatched, for the same economic hedge ratio inside the bank.

The spread duration of 4.5 is a stated input; counterparty credit risk and CVA on the external CDS are separate charges not shown.

### Example 3: the GIRR IRT desk is standalone

The IRT desk receives fixed from the banking book (10y sensitivity -300,000,000) and pays fixed to the market (+240,000,000), a net -60,000,000; the rates desk is +80,000,000 at 10y.
Standalone, as RBC25.25(3) requires: $0.7778\% \times (60{,}000{,}000 + 80{,}000{,}000) = 1{,}088{,}944$, with the USD weight $1.1\% / \sqrt 2$.
If the two desks could net, the single risk factor would be +20,000,000 and the capital 155,563.
The standalone rule stops the bank using banking book hedges to cancel trading book interest rate risk; an IRT desk with a near-perfect external hedge costs little, a partially hedged one costs its gross residual.

### Example 4: net short positions in the banking book

Loans of 40,000,000 to ACME and 25,000,000 to BETA are hedged with banking book CDS protection of 50,000,000 on ACME, 20,000,000 on BETA and 10,000,000 on GAMMA, to which there is no exposure.
The excess protection, 10,000,000 on ACME and 10,000,000 on GAMMA, is a net short credit position that belongs in the trading book (RBC25.6(2) and FAQ2); BETA is under-hedged and stays.

### Example 5: structural FX

A USD-reporting bank has a 13.5% capital ratio, 60 billion of USD RWA and EUR 20 billion of EUR RWA, with EURUSD at 1.08.
The ratio-neutral EUR position is $13.5\% \times 20 = $ EUR 2.7 billion.
If EUR rises 10%, a bank with all capital in USD sees its ratio fall to 13.1519%; with the EUR 2.7 billion structural position it stays at 13.5000%.
Only up to EUR 2.7 billion may be excluded from the net open position, and only under the seven MAR11.3 conditions.

## Pitfalls

- Treating the accounting classification as the regulatory one: held for trading is presumptive (RBC25.9), not conclusive, and a fair value option asset can be trading book only if it meets every RBC25 condition (FAQ1 to RBC25.4).
- Reading "periodic sales" as trading intent (FAQ1 to RBC25.5), or a change of intent as grounds to switch (RBC25.14).
- Assuming a forced switch, such as a delisting or an accounting reclassification, escapes the surcharge: under Basel it does not (FAQ1 to RBC25.15, FAQ2 to RBC25.16), though the US proposal would waive it.
- Recognising an IRT whose external hedge is "close enough": RBC25.21 says exactly, in aggregate.
- Netting the GIRR IRT desk with other GIRR in the SA: it is standalone, and only GIRR IRTs and qualifying external hedges may sit on it (FAQ1 to RBC25.25).
- Booking a banking book CDS without checking for a net short credit position.
- Forgetting banking book FX and commodity risk: TRIM found it miscalculated or not capitalised at many banks.
- Leaving eligible CVA hedges in the market risk calculation (RBC25.30).
- Excluding back-to-back trades from market risk and backtesting because they carry no net market risk; the ECB expects them in, with their P&L.

## Interview questions

> [!question]- frtb-boundary-purpose-test | When must an instrument be designated as trading book at inception?
> When held for short-term resale, profiting from short-term price movements, locking in arbitrage profits, or hedging positions held for those purposes (RBC25.5), subject to the RBC25.3 tradability condition and the RBC25.8 exclusions.
> It must also be fair valued daily through P&L (RBC25.4).

> [!question]- frtb-boundary-deemed-lists | Which instruments are deemed trading book and which must be banking book?
> Deemed trading book: correlation trading portfolio, instruments giving a net short credit or equity position in the banking book, securities underwriting commitments (RBC25.6).
> Banking book: unlisted equities, securitisation warehousing, direct real estate, retail and SME credit, funds without look-through or daily prices, hedge funds, derivatives and funds on these, and their hedges (RBC25.8).

> [!question]- frtb-boundary-presumptive | What is the presumptive list and how can a bank deviate from it?
> Accounting trading assets and liabilities, market-making instruments, eligible fund investments, listed equities, trading-related repo, and credit or equity options embedded in own banking book issuance are presumed trading book (RBC25.9).
> A bank may deviate only with explicit supervisory approval on evidence the instrument is not held for an RBC25.5 purpose, and must document deviations (RBC25.10).

> [!question]- frtb-boundary-switch-surcharge | How is the capital benefit of a switch between books neutralised?
> The bank computes its total capital requirement across both books immediately before and after the switch; any reduction is imposed as a disclosed Pillar 1 surcharge fixed at the switch and run off as positions mature or expire as agreed with the supervisor (RBC25.15).
> In the example: 13,108,905 before, 2,940,000 after, surcharge 10,168,905.

> [!question]- frtb-boundary-forced-switch | An equity in the trading book is delisted and must move to the banking book. Does the surcharge apply under Basel?
> Yes.
> The disallowance of capital benefits applies without exception, whether the switch is discretionary or beyond the bank's control, for example a delisting (FAQ1 to RBC25.15).
> The US proposal would differ: with prior notification, no add-on for re-designations outside the bank's control (section __.204(f)(2)(v)).

> [!question]- frtb-boundary-valid-reasons | Which reasons can and cannot justify a reclassification?
> Can: extraordinary circumstances such as a publicly announced restructuring that permanently closes desks, or a change in the accounting standards themselves that allows fair value through P&L (RBC25.14 and FAQ1).
> Cannot: market events, changes in liquidity, or a change of trading intent alone.

> [!question]- frtb-boundary-runoff-uk-us | How do the UK and the US 2026 proposal run off a reclassification surcharge differently?
> UK: an additional requirement equal to the net reduction, held until the positions mature or expire (Trading Book (CRR) Part Article 104a(4)).
> US proposal: the add-on may decrease in proportion to the fall in the position's balance sheet value (section __.204(f)(2)(iv)).
> For a bond falling from 49,000,000 to 30,000,000 before maturity, the US add-on falls from 10,168,905 to 6,225,860 while the UK one stays.

> [!question]- frtb-boundary-irt-tb-to-bb | Does a hedge transferred from the trading book to the banking book reduce capital?
> No: internal risk transfers from the trading book to the banking book get no regulatory capital recognition (RBC25.19).

> [!question]- frtb-boundary-credit-irt | When is a banking book credit exposure deemed hedged by an IRT, and what enters market risk capital?
> When the trading book enters an external hedge with an eligible third-party protection provider that exactly matches the IRT, in aggregate across trades, and the hedge meets the CRE22 credit risk mitigation requirements (RBC25.21).
> Then the banking book exposure is hedged and both the IRT's trading book leg and the external hedge are in market risk capital (RBC25.22).

> [!question]- frtb-boundary-unmatched-irt | What happens if the external hedge of a credit IRT does not exactly match?
> The banking book exposure is not hedged, the external hedge is fully in market risk capital and the IRT's trading book leg is fully excluded (RBC25.23).
> In the example, 960,000 matched becomes 2,400,000 of credit capital plus 4,050,000 of CSR capital.

> [!question]- frtb-boundary-girr-irt | What conditions apply to a GIRR internal risk transfer?
> It must be documented against the banking book interest rate risk and its sources, executed with a dedicated IRT desk specifically approved by the supervisor, and capitalised on that desk on a standalone basis separate from other trading book GIRR (RBC25.25).
> The banking book leg then enters the banking book's interest rate risk measure (RBC25.26).

> [!question]- frtb-boundary-irt-desk-qualitative | Must a GIRR IRT desk meet the MAR12.4 desk criteria?
> No: only the quantitative requirements, backtesting and the PLA test, apply (FAQ1 to RBC25.25).
> It may hold only GIRR IRTs between the books and external hedges meeting RBC25.27.

> [!question]- frtb-boundary-ima-sa-irt | Are IRTs between an IMA desk and an SA desk restricted?
> No constraint applies to IRTs between trading desks within market risk scope (FAQ1 to RBC25.28).
> But the aggregation of SA and IMA capital recognises no portfolio effects between SA and IMA desks, so the two legs do not offset in capital.

> [!question]- frtb-boundary-net-short | A bank has loans of 40m to ACME and buys 50m of CDS protection on ACME in the banking book. What is the treatment?
> The 10m excess is a net short credit position in the banking book, which must be assigned to and capitalised in the trading book (RBC25.6(2), FAQ2 to RBC25.6).
> The footnote to RBC25.6 defines net short: the banking book gains when the spread widens.

> [!question]- frtb-boundary-structural-fx | What structural FX position neutralises the capital ratio, and when may it be excluded?
> $P^{*} = (C/\text{RWA}) \times R_{\text{for}}$, the ratio times the foreign-currency RWA: EUR 2.7 billion for a 13.5% ratio and EUR 20 billion of EUR RWA.
> It may be excluded from the net open position if structural (investments in affiliates, subsidiaries or branches), limited to that neutralising amount, held at least six months, under a supervisor-approved policy, applied consistently and documented (MAR11.3).

> [!question]- frtb-boundary-embedded | How is an equity-linked note issued by the bank's banking book treated?
> The embedded equity option is bifurcated: the derivative goes to the trading book and the host liability stays in the banking book, with no internal risk transfer needed (RBC25.9(6), FAQ2 and FAQ4 to RBC25.9).

> [!question]- frtb-boundary-cva-hedges | How are CVA hedges treated at the boundary?
> Eligible external CVA hedges in the CVA capital requirement are removed from market risk, including their FX and commodity risk (RBC25.30 and FAQ1).
> Internal CVA transfers are recognised if documented against the CVA risk; those subject to curvature, DRC or RRAO also need an exactly matching external hedge (RBC25.31 to RBC25.33).

> [!question]- frtb-boundary-trim | What boundary and scope deficiencies did the ECB's TRIM find in market risk models?
> 152 findings on IMA scope across 31 banks: FX positions of banking book items miscalculated, unmodelled or uncapitalised; weak definition and documentation of the boundary; no monitoring of trading intent; unsubstantiated exclusions from the IMA; back-to-back trades excluded despite residual risk; poor treatment of funds (TRIM report, April 2021, section 4.4.2).

## Further reading

- Basel Committee on Banking Supervision, *The Basel Framework*, RBC25, MAR11 and MAR12 (bis.org, read 4 December 2026).
- Prudential Regulation Authority, *PRA Rulebook: Trading Book (CRR) Part*, rules in force from 1 January 2027.
- European Central Bank, *ECB guide to internal models*, June 2026, Market risk CRR3 chapter, section 2.
- Board of Governors of the Federal Reserve System, OCC and FDIC, *Regulatory Capital Rules: Category I and II Banking Organizations, Banking Organizations with Significant Trading Activity, and Optional Adoption for Other Banking Organizations*, proposed rule, Federal Register, 27 March 2026.
- European Central Bank, *Targeted Review of Internal Models: Project report*, April 2021, section 4.4.

## In this repo and The-Distinguished-Engineer

- [FRTB: Trading and Banking Book Boundary](../17-Regulatory-Capital-Basel-and-FRTB/06-FRTB-Trading-and-Banking-Book-Boundary.md) - the overview, with the history of the boundary.
- [FRTB Map and How to Read MAR](01-FRTB-Map-and-How-to-Read-MAR.md) and [Trading Desks and Model Approval](03-Trading-Desks-and-Model-Approval.md) - the neighbours.
- [code/frtb_02_boundary_irt.py](code/frtb_02_boundary_irt.py) - every number in this note.
- [code/frtb_engine/rules/boundary.py](code/frtb_engine/rules/boundary.py) - the surcharge schedules, net short check, IRT recognition and structural FX helper.
