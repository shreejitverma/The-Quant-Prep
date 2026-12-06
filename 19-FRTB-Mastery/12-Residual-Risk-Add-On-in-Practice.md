---
type: concept
track: [quant-risk, quant-trader, quant-dev]
tier: senior
status: solid
prereqs: [frtb-default-risk-charge-and-residual-risk-add-on, frtb-sensitivities-based-method-vega-and-curvature, sensitivity-definitions-and-crif]
est_hours: 4
sources: [Basel Framework MAR23 Standardised approach residual risk add-on (version of 27 March 2020 with FAQs as read on bis.org on 4 December 2026), Regulation (EU) No 575-2013 Article 325u as consolidated on 1 January 2026, Commission Delegated Regulation (EU) 2022-2328 on exotic underlyings and residual risks, Commission Delegated Regulation (EU) 2026-1221 Article 495p, EBA final draft RTS on RRAO hedges EBA-RTS-2024-20 (17 December 2024), PRA PS17-23 and PS1-26 with the PRA Rulebook market risk instrument, US joint proposal 91 FR 14952 (27 March 2026), ECB Annual Report on supervisory activities 2025 section 1.4.3]
---

# Residual Risk Add-On in Practice

## TL;DR

- The residual risk add-on (RRAO) is a notional-based charge for what the sensitivities-based method cannot see: 1.0% of gross notional for an exotic underlying and 0.1% for other residual risks (MAR23.8).
- An exotic underlying is one outside every delta, vega, curvature and DRC risk factor: longevity, weather, natural disasters, future realised volatility (MAR23.3 and its FAQ).
- Other residual risks are options whose payoff cannot be written as a finite sum of single-underlying vanilla options (gap, correlation and behavioural risk), plus CTP positions that are not eligible hedges (MAR23.4, MAR23.5).
- Back-to-back trades are excluded, and listed or clearable instruments are excluded for other residual risks but not for exotic underlyings (MAR23.7); there is no netting and no hedge recognition otherwise.
- Because it ignores hedging, the RRAO can double when a desk hedges an exotic with a near-match, and it pushes desks to restructure, to hedge exactly back-to-back, or to lobby for relief: the EU's 2026 relief removes 1.1 million of the 2.09 million on this note's example book.

## Learning objectives

- Classify a trade as exotic, other residual risk, exempt or out of scope from the MAR23 text, and cite the paragraph.
- Compute the add-on for a book, including the MAR23.7 exclusions.
- Explain the design choice of a gross notional charge and the behaviour it creates.
- State the EU, UK and US departures from MAR23 and quantify the EU one on a book.
- Describe how banks build the RRAO classification and where supervisors have found errors.

## Core concepts

### Why a notional add-on

The sensitivities-based method prices risk through a fixed set of risk factors and a second-order curvature term.
Anything else, such as the jump of a barrier option's delta near the barrier, the correlation inside a basket option or the behaviour of retail borrowers, is invisible to it.
The committee's answer was not more risk factors but a crude, conservative, model-free charge on notional, computed separately and added to the rest of the standardised requirement (MAR23.1, MAR23.8).
The scope of the RRAO does not change the risk factors of the sensitivities-based method or the DRC: an instrument in the RRAO still gets any applicable delta, vega, curvature and DRC charges (MAR23.8(1)).

### Exotic underlyings (MAR23.3)

An instrument with an exotic underlying is a trading book instrument whose underlying exposure is outside the scope of delta, vega or curvature in any risk class and of the DRC.
Footnote 1 gives the examples: longevity risk, weather, natural disasters and future realised volatility as the underlying of a swap.
FAQ1 to MAR23.3 confirms that future realised volatility is an exotic underlying, so a variance or volatility swap takes 1.0%.

### Other residual risks (MAR23.4 to MAR23.6)

An instrument bears other residual risks if either:

1. it is subject to vega or curvature and its payoff cannot be written or perfectly replicated as a finite linear combination of vanilla options with a single underlying equity price, commodity price, exchange rate, bond price, CDS price or interest rate swap (MAR23.4(1)); or
2. it is in the correlation trading portfolio and is not an eligible hedge of CTP risks (MAR23.4(2)).

MAR23.5 gives a non-exhaustive list:

| Risk | Definition in MAR23.5 | Instruments named |
| :--- | :--- | :--- |
| Gap risk | A significant change in vega parameters due to small moves in the underlying, causing hedge slippage | All path-dependent options such as barriers and Asians, all digitals |
| Correlation risk | A change in a correlation parameter needed to value an instrument with several underlyings | Basket options, best-of options, spread options, basis options, Bermudan options, quanto options |
| Behavioural risk | A change in exercise or prepayment outcomes driven by retail clients' non-financial motives | Fixed-rate retail mortgages; a callable bond only if the call lies with a retail client |

FAQ1 to MAR23.4 adds that bonds with multiple call dates bear other residual risks because they are path-dependent options.

On their own, these do not bring an instrument into the RRAO (MAR23.6):

- the cheapest-to-deliver option of a bond future;
- smile risk, the risk that implied volatility changes across strikes;
- correlation risk of multi-underlying European or American plain vanilla options, in particular index options, and anything that is a linear combination of them;
- dividend risk of a derivative whose underlying is not solely dividends;
- index instruments and multi-underlying options treated under MAR21.31 and MAR21.32, unless they meet the MAR23 definitions anyway.

A fund treated as an unrated "other sector" equity under MAR21.36(3) is assumed to hold exotic and other residual risks to the maximum extent its mandate allows (MAR23.6(5)).

### Exclusions (MAR23.7)

- A transaction that exactly matches a third-party transaction, a back-to-back, is excluded together with its match.
- An instrument that is listed or eligible for central clearing is excluded from the other-residual-risk charge.
- A listed or clearable instrument with an exotic underlying stays in.
- Hedges are excluded only if they match the trade exactly, so a dividend swap hedging dividend risk stays in (FAQ1 to MAR23.7).
- A total return swap is excluded only against an equal and opposite exposure in the same TRS; otherwise its whole notional is charged (FAQ2 to MAR23.7).

### The charge (MAR23.8)

$$
RRAO = \sum_{i \in \text{exotic}} 1.0\% \times N_i + \sum_{i \in \text{other}} 0.1\% \times N_i
$$

- $N_i$ is the gross notional: no netting, no offsets, no hedge benefit beyond MAR23.7.
- One instrument takes one weight; the engine gives the exotic weight precedence when both definitions are met, which is the prudent reading.
- Where the bank cannot satisfy the supervisor that the add-on is prudent enough, the supervisor may add a Pillar 2 charge (footnote 2 to MAR23.8).

### What "gross notional" means is not defined

MAR23 never defines gross notional, and the convention can change the charge by an order of magnitude.
A variance swap with vega notional 1 million and strike 20 volatility points has variance notional $1{,}000{,}000 / (2 \times 20) = 25{,}000$ per variance point.
Taking the vega notional as "gross notional" gives an add-on of 10,000; taking variance notional times strike squared gives 10 million of notional and 100,000 of add-on.
The US proposal speaks of "gross effective notional amount" and points to the notional reported in the Call Report or FR Y-9C, which at least fixes the convention to a reported number.
The ECB lists the "improper calculation of notional values in residual risk add-ons" among its inspection findings (below), so the convention must be documented per product.

### How banks classify trades

The classification is a product attribute, not a calculation, so it lives in product control or risk methodology and is stored on the trade or product template:

- a product taxonomy (barrier, digital, Asian, Bermudan, basket, quanto, CMS spread, variance swap and so on) with an RRAO class, the paragraph that justifies it and the notional convention;
- flags for listed, clearable, back-to-back with its match, and CTP eligibility;
- a review process for new products, because a new structure gets a classification before it trades.

The engine in this section mirrors that: `RraoTraits` records the facts (exotic underlying, vega or curvature, vanilla replicability, CTP non-hedge, retail behaviour) and `classify` applies MAR23.3 and MAR23.4 to them.
The independent route in the script is a classification table typed from the MAR23 text, row by row.

### Why the RRAO drives exotics decisions

- It ignores hedging: a barrier hedged by a near-matching barrier from another dealer pays twice, 300,000 instead of 150,000 on 150 million; only an exact back-to-back removes both.
- Replacing a digital charged 50,000 on 50 million with a tight call spread removes that add-on and changes the payoff near the strike.
- It is a running cost proportional to notional: at a 10% cost of capital, 0.1% of notional is 1 basis point of notional a year and 1.0% is 10 basis points, which is a large share of the margin on long-dated, high-notional products such as Bermudan swaptions or callable notes.
- It makes listing or clearing valuable for other residual risks but not for exotic underlyings.

These effects are what the EU and UK departures address.

### Jurisdictional differences

EU (CRR Article 325u, Delegated Regulations (EU) 2022/2328 and 2026/1221):

- Article 325u(4) exempts an instrument listed on a recognised exchange, one eligible for central clearing, or one that perfectly offsets the market risk of another trading book position; it has no Basel carve-back for listed exotics and no third-party condition for the offset.
- Article 325u(4a), added by CRR3, removes until 31 December 2032 the add-on on instruments that aim solely to hedge positions generating an RRAO and bear the same type of residual risk, with the competent authority's permission; the EBA's final draft RTS on these hedges (EBA/RTS/2024/20, 17 December 2024) was submitted to the Commission and, as far as could be verified on 4 December 2026, not yet adopted.
- Delegated Regulation (EU) 2022/2328 fixes the list: longevity, weather, natural disasters and future realised volatility are exotic underlyings; its annex names the instruments bearing other residual risks, including options exercisable on a finite set of predetermined dates.
- Article 495p of Delegated Regulation (EU) 2026/1221 applies a multiplier of zero until 31 December 2029 to the add-on for instruments referencing future realised volatility, options exercisable on a finite set of predetermined dates and options on the spread between two same-currency CMS rates, each only when nothing else attracts the add-on.

UK (PRA PS17/23, PS1/26 and the market risk rule instrument):

- the listed or cleared exemption covers other residual risks only, as in Basel, and the back-to-back offset requires the matching position to be with a third party;
- Article 325u(3A) creates a permission to use a different approach where the standard one is inappropriate and the requirement disproportionate, which PS1/26 (paragraphs 3.21 and 3.22) confirms in place of a fixed exemption list;
- PS17/23 (paragraph 3.29) decided not to exclude CMS options from the RRAO.

US (joint proposal, 91 FR 14952, 27 March 2026, not final as of 4 December 2026):

- 1% and 0.1% of gross effective notional, as in Basel;
- excluded, except for exotic exposures: listed positions, positions eligible for clearing by a CCP or QCCP, and simple options; the preamble describes these as options with two or fewer underlyings and no path-dependent payoff, while the proposed rule text reads "without path dependent pay-offs or with two or fewer underlyings", a discrepancy worth tracking;
- also excluded: back-to-back positions and further categories listed in the proposal.

### Supervisory findings

The ECB's 2025 annual report on supervisory activities (section 1.4.3) reports on-site inspections of the alternative standardised approach, two in 2023, one in 2024 and four in 2025, with six planned for 2026.
Among the findings it lists missing curvature on instruments with optionality, incorrect bucketing of risk factors and "the improper calculation of notional values in residual risk add-ons", alongside booking issues, incomplete sign-offs of sensitivities and no internal audit review.

## Worked examples

All numbers are printed and asserted by [code/frtb_12_rrao.py](code/frtb_12_rrao.py).
The book is hypothetical; amounts are USD.

### Example 1: classify and charge an exotics book

| Trade | Notional | Class | Paragraph |
| :--- | ---: | :--- | :--- |
| Longevity swap | 40m | exotic | MAR23.3 footnote 1 |
| Weather swap | 10m | exotic | MAR23.3 footnote 1 |
| Variance swap | 25m | exotic | FAQ1 to MAR23.3 |
| Listed variance future | 5m | exotic, stays in | MAR23.7 |
| Down-and-in equity put | 200m | other | MAR23.5(1) |
| FX digital | 50m | other | MAR23.5(1) |
| Bermudan swaption | 500m | other | MAR23.5(2) |
| CMS spread option | 300m | other | MAR23.4(1): two swap rates |
| Worst-of equity basket | 80m | other | MAR23.5(2) |
| Callable bond with several call dates | 60m | other | FAQ1 to MAR23.4 |
| Bespoke CDO tranche | 100m | other | MAR23.4(2) |
| Barrier sold to a client and its exact dealer match | 150m each | excluded | MAR23.7 back-to-back |
| Listed Asian option | 30m | excluded | MAR23.7 listed |
| European index call, call spread, bond future | | out of scope | MAR23.6, MAR23.4(1) |

Exotic: $1.0\% \times (40 + 10 + 25 + 5) = 800{,}000$.
Other: $0.1\% \times (200 + 50 + 500 + 300 + 80 + 60 + 100) = 1{,}290{,}000$.
RRAO $= 2{,}090{,}000$.
The Bermudan swaption alone is a quarter of the charge, although its vega and curvature are already charged in the sensitivities-based method.

### Example 2: the same book under the EU text

The EU text removes the listed variance future (325u(4) has no listed-exotic carve-back) and, until the end of 2029, the variance swap, the Bermudan swaption and the CMS spread option (Article 495p).
That takes out $50{,}000 + 250{,}000 + 500{,}000 + 300{,}000 = 1{,}100{,}000$ and leaves 990,000.
A bond callable on several fixed dates is arguably also an option exercisable on a finite set of predetermined dates under 495p(b); the script keeps it in, the conservative reading.

### Example 3: decisions

- Hedging the 150 million client barrier with a dealer barrier at a slightly different strike raises the add-on from 150,000 to 300,000; an exact back-to-back takes it to zero.
- A 50 million digital costs 50,000; a replacement vanilla call spread approximates the digital payoff and incurs no RRAO.
- The variance swap convention changes its add-on between 10,000 and 100,000.
- At a 10% cost of capital the add-on costs 1 basis point of notional a year for other residual risks and 10 basis points for exotic underlyings.

## Pitfalls

- Netting long and short notionals: the charge is on gross notional, and only exact back-to-back trades drop out.
- Excluding a listed exotic: MAR23.7 keeps listed and clearable instruments with an exotic underlying in.
- Excluding a hedge that is close but not exact (FAQ1 to MAR23.7).
- Classifying all multi-underlying options as residual risk: European and American vanilla options on several underlyings, index options included, are exempt (MAR23.6(3)).
- Missing bonds with multiple call dates (FAQ1 to MAR23.4) or behavioural options held by retail clients.
- Dropping the instrument's sensitivities once it is in the RRAO: MAR23.8(1) keeps delta, vega, curvature and DRC unchanged.
- Leaving the notional convention undocumented, which is an ECB finding.
- Applying EU relief such as Article 495p outside the EU, or after its end date.

## Interview questions

> [!question]- frtb-rrao-purpose | Why does FRTB-SA have a residual risk add-on at all?
> The sensitivities-based method only sees its prescribed risk factors and a curvature term, so risks such as barrier gap risk, basket correlation and retail behavioural risk are invisible to it.
> Rather than add risk factors, MAR23 charges a simple, conservative percentage of gross notional on instruments that carry such risks, on top of their normal SbM and DRC charges.

> [!question]- frtb-rrao-weights | What are the RRAO risk weights and what are they applied to?
> $1.0\%$ for instruments with an exotic underlying and $0.1\%$ for instruments bearing other residual risks, applied to gross notional and summed with no netting (MAR23.8(2)).

> [!question]- frtb-rrao-exotic-definition | Define an exotic underlying and give the official examples.
> An underlying exposure outside the scope of delta, vega and curvature in every risk class and of the DRC (MAR23.3).
> Footnote 1 lists longevity risk, weather, natural disasters and future realised volatility as the underlying of a swap; FAQ1 confirms realised volatility.

> [!question]- frtb-rrao-other-definition | When does an instrument bear other residual risks?
> When it has a vega or curvature requirement and its payoff cannot be written or perfectly replicated as a finite linear combination of vanilla options on a single equity price, commodity price, exchange rate, bond price, CDS price or interest rate swap (MAR23.4(1)).
> Or when it is a CTP position that is not an eligible CTP hedge (MAR23.4(2)).

> [!question]- frtb-rrao-gap-correlation-behavioural | Name the three types of other residual risk in MAR23.5 with an instrument each.
> Gap risk: barrier options, Asian options and digitals.
> Correlation risk: basket, best-of, spread, basis, Bermudan and quanto options.
> Behavioural risk: fixed-rate retail mortgages, where retail borrowers prepay for non-financial reasons; a callable bond only if a retail client holds the call.

> [!question]- frtb-rrao-exemptions-mar23-6 | Which risks do not by themselves trigger the RRAO?
> Cheapest-to-deliver risk, smile risk, correlation in multi-underlying European or American vanilla options such as index options, dividend risk where the underlying is not solely dividends, and index instruments treated under MAR21.31 and MAR21.32 unless they meet MAR23 anyway (MAR23.6).

> [!question]- frtb-rrao-listed-exotic | A variance future is listed on an exchange. Is it in the RRAO under Basel?
> Yes, at 1.0% of its notional.
> MAR23.7 excludes listed or clearable instruments only from the other-residual-risk charge and states that a listed or clearable instrument with an exotic underlying must be included.

> [!question]- frtb-rrao-back-to-back | What does MAR23.7 mean by back-to-back, and can a close hedge be excluded?
> A transaction that exactly matches a third-party transaction; both legs are excluded.
> A hedge that is not an exact match, such as a dividend swap against dividend risk, stays in (FAQ1 to MAR23.7), and a TRS drops out only against an equal and opposite exposure in the same TRS (FAQ2).

> [!question]- frtb-rrao-callable-bond | Is a bond callable on several dates in the RRAO?
> Yes, as other residual risk at 0.1% of notional: FAQ1 to MAR23.4 treats bonds with multiple call dates as path-dependent options.

> [!question]- frtb-rrao-book-number | A book holds 80 million of exotic-underlying notional and 1,290 million of other residual risk after exclusions. What is the RRAO?
> $2{,}090{,}000$.
> $1.0\% \times 80{,}000{,}000 + 0.1\% \times 1{,}290{,}000{,}000 = 800{,}000 + 1{,}290{,}000$.

> [!question]- frtb-rrao-hedging-doubles | Why can hedging an exotic increase the RRAO?
> Because the charge is on gross notional and only an exact back-to-back is excluded.
> Hedging a 150 million barrier with a near-matching barrier from another dealer puts both in the add-on: 300,000 instead of 150,000.

> [!question]- frtb-rrao-replication | How can a desk legitimately reduce the RRAO on a digital option?
> Replacing it with a vanilla call spread removes the charge under MAR23.4(1) at the cost of changing the payoff near the strike.
> Adding the spread as a hedge leaves the digital subject to its gross-notional charge (MAR23.7, MAR23.8).
> Or hedge it exactly back-to-back with a third party, which removes both legs (MAR23.7).

> [!question]- frtb-rrao-notional-convention | Why is the notional convention for a variance swap material?
> MAR23 does not define gross notional, and for a vega notional of 1 million at a strike of 20 the vega notional gives an add-on of 10,000 while variance notional times strike squared (10 million) gives 100,000.
> The convention must be fixed per product and documented; the ECB lists improper notional calculation among its findings.

> [!question]- frtb-rrao-eu-differences | How does the EU RRAO differ from MAR23?
> CRR Article 325u(4) exempts listed or clearable instruments without the Basel carve-back for exotics, and perfect offsets within the trading book without a third-party condition.
> Article 325u(4a) allows, with permission and until 2032, no add-on on instruments that solely hedge RRAO positions with the same type of residual risk.
> Delegated Regulation (EU) 2026/1221 Article 495p zeroes the add-on until 2029 for realised-volatility instruments, options exercisable on a finite set of dates and same-currency CMS spread options.

> [!question]- frtb-rrao-uk-us | What did the UK and the US proposal do differently on the RRAO?
> UK: kept the Basel exemptions, required a third party for back-to-back offsets, created a permission for cases where the standard charge is disproportionate (Article 325u(3A), confirmed in PS1/26) and declined to exempt CMS options (PS17/23).
> US proposal of March 2026: same 1% and 0.1% weights on gross effective notional, but also excludes simple options with few underlyings and no path dependence, plus other listed categories; it is not final.

> [!question]- frtb-rrao-cost-of-capital | What does the RRAO cost a long-dated exotic trade per year?
> At a 10% cost of capital, 0.1% of notional is 1 basis point of notional a year and 1.0% is 10 basis points.
> On high-notional, long-dated trades such as Bermudan swaptions that can be a large share of the margin, which is why the RRAO drives product and hedging choices.

> [!question]- frtb-rrao-sbm-interaction | Does putting an instrument in the RRAO change its SbM or DRC treatment?
> No.
> MAR23.8(1) says the RRAO scope must not increase or decrease the risk factors subject to delta, vega, curvature or DRC; the add-on is purely additional.

## Further reading

- Basel Committee on Banking Supervision, Basel Framework, MAR23 (version of 27 March 2020 with FAQs), bis.org.
- Regulation (EU) No 575/2013, Article 325u, consolidated text; Commission Delegated Regulation (EU) 2022/2328; Commission Delegated Regulation (EU) 2026/1221.
- EBA, Final draft RTS on hedges of instruments subject to the residual risk add-on, EBA/RTS/2024/20, 17 December 2024.
- Prudential Regulation Authority, PS17/23 and PS1/26, bankofengland.co.uk.
- Federal Register, Volume 91, pages 14952 to 15329, 27 March 2026.
- European Central Bank, Annual Report on supervisory activities 2025, section 1.4.3.

## In this repo and The-Distinguished-Engineer

- [FRTB: Default Risk Charge and Residual Risk Add-On](../17-Regulatory-Capital-Basel-and-FRTB/09-FRTB-Default-Risk-Charge-and-Residual-Risk-Add-On.md) - the overview layer.
- [code/frtb_12_rrao.py](code/frtb_12_rrao.py) - every number in this note.
- [code/frtb_engine/sa/rrao.py](code/frtb_engine/sa/rrao.py) - the add-on and the classifier.
- [FRTB Engine Capstone](28-FRTB-Engine-Capstone.md) - the RRAO inside the full standardised approach.
