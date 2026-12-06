---
type: concept
track: [quant-risk, quant-dev, quant-trader]
tier: senior
status: solid
prereqs: [frtb-sensitivities-based-method-delta, frtb-sensitivities-based-method-vega-and-curvature, capital-aware-trading-kva-and-rwa-limits, sensitivity-definitions-and-crif, vega-risk-in-depth, curvature-risk-in-depth]
est_hours: 8
sources: [Basel Framework MAR21 Standardised approach sensitivities-based method (version effective 1 January 2023 and last updated 23 March 2026 as read on bis.org on 4 December 2026), Basel Framework MAR11 MAR12 and MAR20 (versions of 27 March 2020 as read on bis.org on 4 December 2026), PRA Rulebook Market Risk Advanced Standardised Approach (CRR) Part version effective 1 January 2027, EBA Single Rulebook Q&A 2021_6272 (rejected question on Article 325h), EBA Report Results from the 2025 market risk benchmarking exercise Part 2 FRTB ASA (EBA/REP/2026/14 June 2026), Tasche (2008) Capital allocation to business units and sub-portfolios the Euler principle arXiv 0708.2542, Schulze (2018) Capital allocation under the FRTB regime via marginal measures SSRN 3265320, Li and Xing (2019) Capital allocation under the Fundamental Review of Trading Book arXiv 1801.07358, Scaringi and Bianchetti (2025) Sharpening Shapley allocation from Basel 2.5 to FRTB arXiv 2511.12391, ActiveViam Atoti FRTB 6.0 documentation measure variations as read on 4 December 2026]
---

# SBM Aggregation, Correlation Scenarios and Allocation

## TL;DR

- Every aggregation is run three times, with correlations at their prescribed values, multiplied by 1.25 and capped at 100%, and replaced by $\max(2\rho - 1, 0.75\rho)$; delta, vega and curvature of all risk classes are added inside each scenario and the largest total is the requirement (MAR21.6, MAR21.7).
- The maximum is taken once, on the portfolio total, and separately for each desk treated as a standalone portfolio: a desk and the bank can bind in different scenarios.
- Across buckets $S_b$ is the plain sum of weighted sensitivities; if the square-root argument is negative $S_b$ is clipped to $\pm K_b$, which makes capital jump at the switching point.
- Several prescribed matrices are not positive semidefinite, so the formulas are not norms: open books can have zero capital, and splitting a book across desks can lower the standalone sum below the whole.
- Within one scenario capital is homogeneous of degree one, so Euler contributions $x_i \, \partial C / \partial x_i$ under the binding scenario add up to the requirement; they can be negative and they jump when the binding scenario changes.
- The regulation prescribes standalone desk capital and nothing else; pro rata, incremental and Euler numbers are management tools with different uses.

## Learning objectives

- Apply the three correlation scenarios to any $\rho$ or $\gamma$ and predict which scenario binds for a directional and for a hedged book.
- State where the maximum is taken and compute the cost of taking it per risk class instead.
- Explain $S_b$, the alternative specification and the capital cliff it creates.
- Show which published matrices are invalid and derive three consequences for capital.
- Compute standalone, pro rata, incremental and Euler allocations of sensitivities-based capital and choose between them for a limit, a pre-trade check and a performance measure.

## Core concepts

### The aggregation in one page (MAR21.4, MAR21.5, MAR21.7)

For delta and vega, within a bucket and then across buckets:

$$
K_b = \sqrt{\max\Bigl(0, \sum_k WS_k^2 + \sum_k \sum_{l \ne k} \rho_{kl} WS_k WS_l\Bigr)}, \qquad
\text{Delta} = \sqrt{\sum_b K_b^2 + \sum_b \sum_{c \ne b} \gamma_{bc} S_b S_c}, \qquad S_b = \sum_k WS_k
$$

Curvature has the same shape with $CVR$ in place of $WS$ and the $\psi$ function on the cross terms (see [Curvature Risk in Depth](09-Curvature-Risk-in-Depth.md)).
The levels above that use no correlation at all:

- delta, vega and curvature of one risk class are added;
- the seven risk classes are added (MAR21.7(1)).

So diversification exists inside a bucket and across the buckets of one risk class and measure, and nowhere else.
A rates desk and an FX desk get no offset against each other, and an option book gets none between its delta and its vega.

### The three scenarios (MAR21.6)

The stated purpose is "to address the risk that correlations increase or decrease in periods of financial stress".

| Scenario | $\rho_{kl}$ and $\gamma_{bc}$ |
| :--- | :--- |
| Medium | As prescribed in MAR21.39 to MAR21.101 |
| High | Multiplied by 1.25, capped at 100% |
| Low | $\max(2\rho - 100\%, \; 75\% \times \rho)$ |

| Prescribed | High | Low |
| ---: | ---: | ---: |
| 99.9% | 100% | 99.8% |
| 80% | 100% | 60% |
| 50% | 62.5% | 37.5% |
| 15% | 18.75% | 11.25% |

- The two branches of the low formula meet at 80%, the same point at which the high scenario reaches 100%.
- Above 80% the low scenario doubles the distance from 100%: 99.9% becomes 99.8%, so a basis position's capital rises by a factor of about $\sqrt 2$ under low correlations.
- At and above 80% the high scenario makes the pair a perfect hedge.
- For curvature the scenario is applied to the squared correlation: the GIRR curvature $\gamma$ of 25% becomes 31.25% and 18.75% (MAR21.100, MAR21.101).

### Why the maximum, and where it is taken (MAR21.7)

For two positions $a$ and $b$ with correlation $\rho$, $K^2 = a^2 + b^2 + 2\rho ab$.
If $ab > 0$ capital rises with $\rho$ and the high scenario is the worst; if $ab < 0$ it falls with $\rho$ and the low scenario is the worst.
The medium scenario can only bind when the two effects mix across buckets and risk classes.
Taking the largest of the three means a bank cannot choose positions that benefit from the prescribed correlations being exactly right.

Where the maximum is taken matters:

1. Inside each scenario, sum delta, vega and curvature over all risk classes (MAR21.7(1)).
2. The requirement is the largest of the three sums (MAR21.7(2)).
3. For the whole bank the calculation covers all instruments in all trading desks (MAR21.7(2)(a)).
4. For a desk treated as a standalone portfolio the three sums are computed and compared at that desk (MAR21.7(2)(b)).

The maximum is not taken per risk class.
A question to the EBA asked exactly that of CRR Article 325h(3) and (4), which the PRA's ASA Part repeats under the same number: with a total of 150 in the high scenario and an FX charge of 30 under low against 20 under high, is the answer 150 or 160?
The EBA rejected the question in the category of those where the existing framework is sufficiently clear or further harmonisation is not needed (Q&A 2021_6272).
The Basel wording, "sum up ... for all risk classes to determine the overall capital requirement for that scenario", gives 150.

### $S_b$ and the alternative specification (MAR21.4(5))

$K_b$ measures the bucket's risk with offsets inside the bucket.
$S_b$ carries its direction to the across-bucket formula.
Because $|S_b|$ can exceed $K_b$ when same-sign positions are imperfectly correlated, the cross terms can outweigh $\sum K_b^2$ and make the argument negative even with a valid $\gamma$ matrix.

In that case the bank recomputes with

$$
S_b = \max\bigl(\min\bigl(\textstyle\sum_k WS_k, \, K_b\bigr), \, -K_b\bigr)
$$

for every bucket (MAR21.4(5)(b)).
The switch is all or nothing and is triggered only by a negative argument, so capital is discontinuous in the positions.
With $n$ equal same-sign names per bucket, $K_b^2 / S_b^2 = (1 + (n - 1)\rho) / n$, which tends to $\rho$: large granular long-short books across buckets with $\gamma > \rho$ are where the alternative bites.

If the argument is still negative after clipping, the text gives no instruction for delta and vega.
The engine in this section floors it at zero and sets a flag, so the case is reported and never silent.

### The published matrices are not positive semidefinite

A correlation matrix must have no negative eigenvalue; otherwise some portfolio has a negative variance.
The rule prescribes correlations pair by pair and nothing enforces validity.

| Matrix (unit diagonal) | Medium | High | Low |
| :--- | ---: | ---: | ---: |
| GIRR delta $\rho$, 10 tenors | -0.1650 | -0.3611 | -0.0376 |
| Vega option-maturity $\rho$, 5 vertices | -0.0182 | 0 | -0.0398 |
| GIRR vega $\rho$, 25 vertices | -0.0876 | -0.1817 | -0.1714 |
| CSR non-securitisation $\gamma$, 18 buckets | -0.2203 | -0.5254 | +0.0848 |
| CSR non-securitisation curvature $\gamma$ | +0.3274 | +0.1592 | +0.4955 |
| Equity $\gamma$, 13 buckets | +0.0153 | -0.2309 | +0.2615 |
| Equity curvature $\gamma$ | +0.4375 | +0.2969 | +0.5781 |
| Commodity $\gamma$, 11 buckets | +0.8000 | +0.7500 | +0.8500 |

The table shows the smallest eigenvalue.
The GIRR delta row uses the unrounded footnote 13 formula; using the 0.1%-rounded published Table 2 gives -0.1651 in the medium scenario, -0.3609 in the high one and -0.0369 in the low one.
The squared matrices used for curvature are valid; the delta and vega ones often are not, and the high scenario makes them worse because the 100% cap breaks the structure further.

Consequences, each demonstrated in the worked examples:

1. $K_b$ can be zero for an open position: the floor in MAR21.4(4) is not a technicality.
2. The across-bucket argument can be negative when every bucket holds a single name, where the alternative specification changes nothing.
3. The formula is not a norm, so capital is not sub-additive: a desk split can make the standalone sum smaller than the whole.
4. Wherever a floor binds, capital is locally insensitive to the positions, so every gradient-based allocation is zero there.

### Sources of non-additivity

| Source | Direction |
| :--- | :--- |
| Correlations below 100% inside a risk class | Whole below the sum of parts |
| Maximum over scenarios, taken per portfolio | Whole below the sum of parts, since $\max(a + b) \le \max a + \max b$ |
| Floors in curvature and $\psi$ | Either |
| Invalid matrices | Either, including the whole above the sum of parts |
| Simple sums across risk classes and measures | Exactly additive within a scenario |

The last row has a practical corollary.
A desk whose risk classes no other desk touches contributes the same amount by standalone, incremental and Euler measures, provided it binds in the bank's scenario; pro rata still scales it down.

### Elections that change the aggregation

- The $\sqrt 2$ reductions for specified GIRR currencies and FX pairs (MAR21.44, MAR21.88) scale risk weights, not correlations.
- Onshore and offshore variants of a currency, and deliverable and non-deliverable ones, are one FX risk factor for delta, vega and curvature (MAR21.14(4) and its FAQ2, which names KRO and KRW, BRO and BRL, INO and INR).
- For GIRR the opposite holds: an onshore and an offshore curve are two curves of the same currency bucket, correlated at 99.9% (MAR21.8(1)(c), MAR21.45).
- Cross-currency basis curves are aggregated at 0% with everything, including each other (MAR21.49), but a bank may choose to add the onshore and offshore basis of a currency by simple sum (MAR21.45).

The engine maps the variant codes above, and CNH as the market code for offshore renminbi, to their currency for FX; it rejects a GIRR bucket given as a variant code; and it exposes the basis sum as `SbmConfig.girr_xccy_simple_sum`, off by default.
All three were gaps found while writing this wave of notes and are covered by regression tests.

### Allocation: what the rule fixes and what it leaves open

The regulation produces two kinds of number.

- The bank-wide requirement on all instruments in all desks (MAR21.7(2)(a)).
- For a bank using internal models, the standardised requirement of each model-eligible desk "as if that trading desk were a standalone regulatory portfolio (ie with no offsetting across trading desks)", as a fallback indication, a benchmark and a monitoring tool (MAR11.8(2)).

It also requires each desk to have management information covering revenue, costs and risk-weighted assets (MAR12.4(2)) and trading limits based on an appropriate market risk metric or on notional (MAR12.4(3)).
It does not say how the bank-wide number should be divided among desks.
Risk-weighted assets are 12.5 times the capital requirement (MAR20.1), so every allocation below converts to RWA by that factor.

### Four allocation methods

| Method | Definition | Adds up | Can be negative | Use |
| :--- | :--- | :--- | :--- | :--- |
| Standalone | $C(\text{desk alone})$, with the desk's own binding scenario | No, above the total | No | The regulatory desk number; limits |
| Pro rata | Total times standalone share | Yes | No | Simple cost split that ignores hedging |
| Incremental | $C(\text{all}) - C(\text{all without the desk})$ | No, usually below the total | Yes | Exit, transfer and pre-trade decisions |
| Euler | $\sum_{i \in \text{desk}} x_i \, \partial C / \partial x_i$ | Yes | Yes | Performance measurement and capital cost |

Tasche (2008) shows that the Euler rule is the allocation compatible with return on risk-adjusted capital as a performance signal: increasing a position with above-average return on its Euler capital improves the portfolio ratio.
Schulze (2018) applies it to each component of FRTB capital and notes that in practice "one or a mixture of marginal, incremental and standalone measures are used".
Vendor systems expose the same menu: the ActiveViam Atoti FRTB documentation describes Euler variants of its capital measures, computed analytically or numerically, and incremental variants defined as the measure on the portfolio minus the measure excluding the scope.
Scaringi and Bianchetti (2025) compare allocation rules on Basel 2.5 and FRTB portfolios and argue for Shapley values, which average the incremental contribution over all orderings of the desks, at a computational cost that grows with the number of units.
Li and Xing (2019) treat the internal-models expected shortfall, not the standardised approach.

### Euler under the maximum of three scenarios

Within one scenario every building block is homogeneous of degree one in the positions: scaling all positions by $t$ scales each $WS$, $CVR$, $K_b$, $S_b$ and the result by $t$.
Euler's theorem gives $C = \sum_i x_i \, \partial C / \partial x_i$.

For delta and vega, with $k$ in bucket $b$:

$$
\frac{\partial C}{\partial WS_k} = \frac{K_b \, \dfrac{\partial K_b}{\partial WS_k} + \Bigl(\sum_{c \ne b} \gamma_{bc} S_c\Bigr) \dfrac{\partial S_b}{\partial WS_k}}{C}, \qquad
\frac{\partial K_b}{\partial WS_k} = \frac{WS_k + \sum_{l \ne k} \rho_{kl} WS_l}{K_b}
$$

$\partial S_b / \partial WS_k$ is 1, or $\pm \partial K_b / \partial WS_k$ when the alternative specification has clipped $S_b$.
The contribution of a trade is its sensitivity times the risk weight times this derivative, summed over its risk factors.
For curvature the derivative is taken with respect to the $CVR$ of the selected side and is zero for the other side.

The requirement is $\max_s C_s$.
Where one scenario is strictly largest the maximum is differentiable and its gradient is that scenario's gradient, so the whole allocation is computed under the binding scenario.
The same holds for every other switch in the calculation: floors, the alternative specification, the selected curvature side and $\psi$ are evaluated at the actual portfolio and held fixed, which is the "decision rule" treatment of Schulze (2018).
At a tie the allocation is not unique, and across a tie it jumps while total capital stays continuous.

Properties worth knowing before using Euler numbers:

- They add up exactly to the requirement.
- A position that offsets the rest of the book gets a negative contribution: it is paid for hedging.
- They are marginal: they price a small change in size, and a large trade changes the gradient.
- They are unstable near scenario ties and near the alternative-specification cliff, and they are zero where a floor binds.
- A desk's Euler number depends on what every other desk holds.

### What to use for what

This is design reasoning from the properties above, not a survey of banks.

- Limits must be controllable by the desk they bind, and a desk cannot manage a number that moves when another desk trades: standalone desk capital and the sensitivity or notional limits of MAR12.4(3) have that property, and Euler and incremental numbers do not.
- A pre-trade check asks what the trade does to the bank's capital: the exact answer is incremental, and the Euler gradient is a fast first-order estimate that fails for large trades and new risk factors.
- Performance and cost of capital need numbers that add up to what the bank actually holds, which is the Euler allocation; a floor at zero on negative contributions is a policy choice that breaks additivity.
- The standalone sum minus the bank total is the diversification benefit, and who receives it is the real allocation question.

## Worked examples

All portfolios are hypothetical, and every number is produced and checked by [code/frtb_10_aggregation_allocation.py](code/frtb_10_aggregation_allocation.py).
Euler contributions are checked against finite differences of the engine's capital and against closed forms; incremental ones against recomputation.

### Example 1: which scenario binds

Two names in equity bucket 5, with a 30% risk weight and a 25% correlation, 10 million of sensitivity each.

| Book | Medium | High | Low | Binding |
| :--- | ---: | ---: | ---: | :--- |
| Long both | 4,743,416 | 4,860,556 | 4,623,311 | High |
| Long one, short the other | 3,674,235 | 3,517,812 | 3,824,265 | Low |

Add a directional precious-metals pair, 8 million each of gold and silver in commodity bucket 7 with a 20% risk weight and a 55% correlation, to the hedged equity pair.

| Scenario | Equity | Commodity | Total |
| :--- | ---: | ---: | ---: |
| Medium | 3,674,235 | 2,817,091 | 6,491,325 |
| High | 3,517,812 | 2,939,388 | 6,457,200 |
| Low | 3,824,265 | 2,689,238 | 6,513,502 |

The requirement is 6,513,502, the low total.
Taking each class at its own worst scenario gives 6,763,652 (from unrounded 3,824,264.64 and 2,939,387.69), which is 250,150 too much.

### Example 2: the alternative specification and its cliff

Five investment-grade consumer names in CSR bucket 5 each carry a weighted sensitivity of +1, and five high-yield consumer names in bucket 13, the same sector, each carry $-x$.
The name correlation is 35% and $\gamma$ between the two buckets is 50%, the rating factor.

For $x = 1$: $K_b^2 = 5 \times (1 + 4 \times 0.35) = 12$ in each bucket, $S = \pm 5$, and the first-pass argument is $12 + 12 - 2 \times 0.5 \times 25 = -1$.
Clipping gives $S = \pm\sqrt{12}$ and capital $\sqrt{24 - 12} = 3.4641$.

The high scenario raises the name correlation to 43.75% and $\gamma$ to 62.5%, and the low scenario lowers them to 26.25% and 37.5% (MAR21.6).
The requirement is the largest of the three (MAR21.7).

| HY weight $x$ | Medium first-pass argument | Medium | Medium specification | High | Low | Requirement |
| ---: | ---: | ---: | :--- | ---: | ---: | ---: |
| 1.00 | -1.000 | 3.4641 | Alternative | 3.2113 | 1.3229 | 3.4641 |
| 0.80 | -0.320 | 3.1749 | Alternative | 2.9665 | 1.3454 | 3.1749 |
| 0.76 | -0.069 | 3.1323 | Alternative | 2.9376 | 1.3858 | 3.1323 |
| 0.74 | 0.071 | 0.2668 | Standard | 2.9259 | 1.4099 | 2.9259 |
| 0.70 | 0.380 | 0.6164 | Standard | 2.9080 | 1.4654 | 2.9080 |
| 0.50 | 2.500 | 1.5811 | Standard | 1.2500 | 1.8540 | 1.8540 |

The medium argument $12 + 12x^2 - 25x$ changes sign at $x = 0.75$.
Just below it the standard formula gives a medium capital close to zero; just above it the alternative gives 3.1225.
The high scenario is on the alternative branch on both sides (its first pass at 0.74 is $13.75 + 7.5295 - 23.125 = -1.8455$), so it binds just below the cliff and the requirement steps from 2.9315 to 3.1225 there.
Moving the hedge ratio from 0.74 to 0.76 raises the medium figure more than tenfold and the requirement by 7.05%, so adding hedge raises capital there.
Any optimiser or limit that works on this number needs to know where the cliff is.

### Example 3: single names hedged with indices

A credit desk is long one name in each of CSR buckets 1 to 15 with a weighted sensitivity of +1, and short 4 in each of the index buckets 17 and 18.
With one name per bucket $K_b = |S_b|$, so the alternative specification changes nothing.

| Scenario | Square-root argument | CSR delta |
| :--- | ---: | ---: |
| Medium | -5.8500 | 0 |
| High | -19.0625 | 0 |
| Low | 7.3625 | 2.7134 |

The requirement is 2.7134 on a gross weighted sensitivity of 23.
The fifteen long positions alone need 7.3442 and the two index shorts alone 7.8740.
The 45% $\gamma$ between every sector bucket and both index buckets, with 75% between the two indices, is more offset than the rest of the matrix can support, and in two scenarios the formula returns a negative variance.
The engine reports both `alternative_sb` and `floored` for those scenarios.

### Example 4: zero capital on an open curve position, and a desk split that lowers capital

Take weighted sensitivities of (0, -1, +1, 0, +1, -1, 0, -1, 0, +1) on the ten GIRR tenors of one curve, with no $\sqrt 2$ election.
The quadratic form is -0.4504 in the medium scenario, -0.7310 in the high one and -0.1698 in the low one, so $K_b$ is floored at zero three times and the GIRR delta capital is zero on a gross of 6.

Now let the bank hold one unit at 15 years, split across two desks: desk A holds (0, -1, +1, -1, +1, 0, +1, -1, -1, +1) and desk B holds the rest.

| Scenario | Desk A | Desk B | Whole bank |
| :--- | ---: | ---: | ---: |
| Medium | 0 | 0.5341 | 1 |
| High | 0 | 0.3347 | 1 |
| Low | 0 | 0.6771 | 1 |

Desk A's requirement is 0, desk B's is 0.6771 and the bank's is 1: the standalone sum is below the whole.
The property test in the engine that the desk sum is at least the portfolio holds for ordinary books and fails here, because Table 2 is not a valid correlation matrix.

### Example 5: allocating a four-desk book

The book has a rates desk (receivers, a steepener, swaption vega and short gamma), an equity derivatives desk, a macro desk with FX and commodities, and a hedging desk that is short USD 10-year rates and an equity index.
Scenario totals are 22,499,805 medium, 19,588,760 high and 24,590,762 low, so the low scenario binds.

| Desk | Standalone | Own binding scenario | Pro rata | Incremental | Euler | Euler RWA |
| :--- | ---: | :--- | ---: | ---: | ---: | ---: |
| RATES | 9,558,006 | Low | 7,356,601 | 4,941,631 | 9,081,725 | 113,521,566 |
| EQD | 10,796,189 | High | 8,309,606 | 8,053,975 | 10,440,243 | 130,503,038 |
| MACRO | 6,622,795 | Low | 5,097,430 | 6,622,795 | 6,622,795 | 82,784,936 |
| HEDGE | 4,972,361 | Medium | 3,827,125 | -2,345,423 | -1,554,002 | -19,425,019 |
| Sum | 31,949,351 | | 24,590,762 | 17,272,978 | 24,590,762 | 307,384,521 |

Reading the table:

- The requirement is 23.0% below the standalone sum: that is the diversification benefit, and two desks bind in a scenario other than the bank's.
- MACRO gets the same number by standalone, incremental and Euler: no other desk has FX or commodity risk, risk classes add, and its own binding scenario is the bank's.
- HEDGE costs 4,972,361 on its own and reduces the bank's capital: removing it would raise the requirement by 2,345,423, and its Euler contribution is -1,554,002.
- Pro rata charges HEDGE 3,827,125 for positions that lower the bank's capital, which is the wrong incentive.
- Incremental contributions sum to 17,272,978, well below the requirement: each desk is measured as the last one in.

Under the other scenarios the Euler split is different: RATES gets 7,816,759 under medium and 6,528,148 under high against 9,081,725 under low, and HEDGE gets -1,828,620 and -2,743,256.

At trade level the largest contributions are the ALPHA stock position at 4,521,119, the USD 10-year swap at 3,645,600 and the EUR/USD forward at 3,571,623; the most negative are the USD 10-year futures hedge at -1,417,733, the Brent future at -254,967 and the USD 2-year swap at -236,155.

### Example 6: the kink at a scenario tie

Desk LONG holds 10 million each of names A and B in equity bucket 5; desk SHORT holds $-15$ million times $t$ of name C in bucket 6.
In millions of weighted sensitivity that is 3.0, 3.0 and $-5.25t$, with $\rho = 25\%$ and $\gamma = 15\%$.

The high and low totals are equal where $18 \times 0.125 = 2 \times 0.075 \times 6 \times 5.25 \, t$, at $t = 10/21$, where capital is $\sqrt{24.25}$ million, 4,924,429.

| | Binding | LONG | SHORT |
| :--- | :--- | ---: | ---: |
| Just below $t = 10/21$ | High | 4,226,379 | 698,050 |
| Just above | Low | 3,997,925 | 926,504 |

Total capital is continuous, but 228,453 of it, 4.64%, moves from one desk to the other as the hedge grows by an arbitrarily small amount.
A capital charge-back based on Euler numbers needs a smoothing rule, or a policy on which scenario to use, near a tie.

### Example 7: pre-trade marginal against incremental

| Candidate trade on the four-desk book | Marginal estimate | Exact incremental |
| :--- | ---: | ---: |
| Pay USD 10-year, sensitivity -20 million | -81,013 | -78,772 |
| Pay USD 10-year, sensitivity -600 million | -2,430,400 | 273,048 |
| Buy 5 million of a new name in equity bucket 8 | 302,819 | 678,352 |

For a small hedge the gradient is accurate.
The large payer overshoots: the first 550 million flatten the USD 10-year position and the rest opens a short, so the true effect is an increase of 273,048 where the gradient promises a saving of 2,430,400.
The new name has no existing position, so the gradient sees only its covariance with the bucket and misses its own variance.

### Example 8: onshore and offshore

- FX: +10 million of CNH sensitivity against -10 million of CNY is one risk factor and nets to zero; treated as two unrelated currencies at $\gamma = 60\%$ it would cost 1,393,954, more than the 1,060,660 of one leg alone.
- GIRR: +100 million at the INR 5-year onshore tenor against -100 million offshore are two curves at 99.9%, giving 69,570 under the low scenario's 99.8%.
- Basis: +100 million of onshore and of offshore INR cross-currency basis sensitivity cost 2,262,742 at the default 0% correlation and 3,200,000 under the simple sum; with opposite signs the default is still 2,262,742 and the simple sum is 0.

The simple sum is not always cheaper: it is a statement that the two basis curves are the same risk, and it should follow how the desk hedges.

## Pitfalls

- Taking the maximum over scenarios per risk class, per measure or per bucket: it is taken once on the total, and separately for each standalone desk.
- Using the bank's binding scenario for a desk's standalone number.
- Clipping $S_b$ always, or never: the alternative applies only when the first-pass argument is negative, and then to every bucket.
- Treating a zero $K_b$ or a floored argument as an engine bug without checking the matrix; and treating it as fine without reporting it.
- Asserting in tests that standalone desk capital always sums to at least the bank's: it is true for valid matrices only.
- Reporting Euler contributions as if they were the capital a desk would need alone, or standalone capital as if it added up.
- Flooring negative Euler contributions at zero and still presenting the result as an allocation of the total.
- Using the marginal estimate for a large trade or a new risk factor.
- Ignoring the kink: allocations near a scenario tie or the alternative-specification cliff can move without any change in risk.
- Sending an offshore currency code to the engine as a separate FX bucket, or an offshore curve as a separate GIRR bucket: the first is one risk factor, the second is two curves in one bucket.

## Interview questions

> [!question]- frtb-agg-three-scenarios | State the three correlation scenarios and apply them to 99.9%, 50% and 15%.
> Medium uses the prescribed values, high multiplies by 1.25 with a cap at 100%, and low uses $\max(2\rho - 1, 0.75\rho)$ (MAR21.6).
> 99.9% becomes 100% and 99.8%; 50% becomes 62.5% and 37.5%; 15% becomes 18.75% and 11.25%.
> The scenarios apply to both $\rho$ and $\gamma$, and for curvature to the squared value.

> [!question]- frtb-agg-low-crossover | Where do the two branches of the low-correlation formula meet, and what is special about that point?
> At 80%: $2\rho - 1 = 0.75\rho$ gives $\rho = 4/5$.
> It is also where $1.25\rho$ reaches 100%.
> Above 80% the low scenario doubles the distance from 100% and the high scenario makes the pair a perfect hedge.

> [!question]- frtb-agg-which-binds | Which scenario binds for a directional book and for a long-short book, and why?
> High for a directional book and low for a hedged one.
> With two positions $K^2 = a^2 + b^2 + 2\rho ab$: capital rises with $\rho$ when $ab > 0$ and falls when $ab < 0$.
> In the equity example the long-long pair needs 4,860,556 under high and the long-short pair 3,824,265 under low.

> [!question]- frtb-agg-max-level | At what level is the maximum over scenarios taken?
> On the total: within each scenario delta, vega and curvature of all risk classes are added, and the requirement is the largest of the three sums (MAR21.7).
> It is computed for all instruments in all desks, and separately for each desk treated as a standalone portfolio.
> In the example the portfolio maximum is 6,513,502, while taking each class at its own worst gives 6,763,652.

> [!question]- frtb-agg-sb-role | What is $S_b$ and why is it not simply $K_b$ with a sign?
> $S_b = \sum_k WS_k$, the net weighted sensitivity of the bucket, used in the cross terms $\gamma_{bc} S_b S_c$ (MAR21.4(5)).
> $K_b$ has the within-bucket offsets and diversification in it; $S_b$ does not.
> With same-sign names at a correlation below 100%, $|S_b| > K_b$: five names at 35% give $K_b = \sqrt{12} = 3.4641$ and $S_b = 5$.

> [!question]- frtb-agg-alternative | When is the alternative specification used and what does it do?
> When the across-bucket square-root argument is negative with $S_b = \sum WS_k$ (MAR21.4(5)(b)).
> Every $S_b$ is then replaced by $\max(\min(\sum WS_k, K_b), -K_b)$ and the formula is recomputed.
> Five long IG against five short HY names of one sector give a first pass of $24 - 25 = -1$ and, after clipping, $\sqrt{24 - 12} = 3.4641$.

> [!question]- frtb-agg-cliff | Why is delta capital discontinuous in the positions?
> The alternative specification switches on only when the first-pass argument is negative.
> Just on the positive side a scenario's capital is near zero; just on the negative side the clipped formula gives a large number.
> In the example the medium figure jumps from about 0 to 3.1225 as the HY weight crosses 0.75.
> The requirement, the largest of the three scenarios, steps only from 2.9315 to 3.1225, because the high scenario is already on the alternative branch and binds below the cliff.

> [!question]- frtb-agg-not-psd | Which prescribed matrices are not positive semidefinite?
> The GIRR tenor correlations (smallest eigenvalue -0.1650), the vega option-maturity correlations (-0.0182) and their GIRR product (-0.0876), the CSR non-securitisation $\gamma$ matrix (-0.2203 medium, -0.5254 high) and the equity $\gamma$ matrix in the high scenario (-0.2309).
> The squared matrices used for curvature and the commodity $\gamma$ matrix are valid.
> The CSR $\gamma$ matrix is valid in the low scenario only.

> [!question]- frtb-agg-zero-capital-book | Give an open GIRR position with zero delta capital in all three scenarios.
> Weighted sensitivities of -1, +1, +1, -1, -1, +1 at the 0.5, 1, 3, 5, 15 and 30-year tenors of one curve.
> The quadratic form is -0.4504, -0.7310 and -0.1698 in the medium, high and low scenarios, so $K_b$ is floored at zero each time.
> It follows from Table 2 not being a valid correlation matrix.

> [!question]- frtb-agg-index-hedge | What happens to CSR delta capital for single names in every sector bucket hedged with both indices?
> With +1 in each of buckets 1 to 15 and -4 in each of buckets 17 and 18, the argument is -5.85 in the medium scenario and -19.0625 in the high one.
> One name per bucket means the alternative specification changes nothing, so both are floored at zero.
> Only the low scenario, 7.3625, gives capital: 2.7134 against 7.3442 for the longs alone.

> [!question]- frtb-agg-subadditivity | Is sensitivities-based capital sub-additive across desks?
> Not in general.
> Correlations below one and the per-portfolio maximum both make the whole smaller than the sum of the parts, but the invalid matrices can reverse it.
> In the GIRR example desk A needs 0 and desk B 0.6771 while the combined book needs 1.

> [!question]- frtb-agg-additive-levels | Where in the sensitivities-based method is there no diversification at all?
> Between delta, vega and curvature of a risk class, and between risk classes: both are simple sums inside a scenario (MAR21.7(1)).
> A desk whose risk classes no other desk holds therefore contributes the same by standalone, incremental and Euler measures when it binds in the bank's scenario.
> The MACRO desk in the example is 6,622,795 in all three.

> [!question]- frtb-alloc-regulatory-desk-number | Which desk-level standardised number does the regulation require?
> The standardised requirement of each model-eligible desk as if it were a standalone regulatory portfolio, with no offsetting across desks (MAR11.8(2)), with the maximum over scenarios taken at the desk (MAR21.7(2)(b)).
> It serves as the fallback requirement indication, a benchmark for the internal model and a monitoring tool.
> How the bank-wide number is split among desks is not prescribed.

> [!question]- frtb-alloc-euler-derivation | Why do Euler contributions add up to the capital requirement?
> Within a scenario capital is positively homogeneous of degree one in the positions, so Euler's theorem gives $C = \sum_i x_i \, \partial C / \partial x_i$.
> The requirement is the maximum over three scenarios, whose gradient is the binding scenario's gradient wherever one scenario is strictly largest.
> For delta, $\partial C / \partial WS_k = (K_b \, \partial K_b / \partial WS_k + \sum_{c \ne b} \gamma_{bc} S_c) / C$ with $\partial K_b / \partial WS_k = (WS_k + \sum_{l \ne k} \rho_{kl} WS_l) / K_b$.

> [!question]- frtb-alloc-four-methods | Compare standalone, pro rata, incremental and Euler allocations on the four-desk example.
> Standalone sums to 31,949,351 against a requirement of 24,590,762; incremental sums to 17,272,978; pro rata and Euler both sum to the requirement.
> The hedging desk is 4,972,361 standalone, 3,827,125 pro rata, -2,345,423 incremental and -1,554,002 Euler.
> Only incremental and Euler recognise that it reduces the bank's capital.

> [!question]- frtb-alloc-negative | What does a negative Euler contribution mean, and should it be floored at zero?
> The positions offset the rest of the book: scaling them up a little lowers the bank's capital.
> Flooring removes the incentive to hedge and breaks the adding-up property, so the floored numbers no longer allocate the total.
> If a floor is wanted it is a policy overlay and should be reported as such.

> [!question]- frtb-alloc-kink | Why can a desk's Euler allocation jump when nothing material has changed?
> The allocation is computed under the binding scenario, and the gradient differs between scenarios.
> At a tie total capital is continuous but the split is not: in the example 228,453, 4.64% of capital, moves between two desks at $t = 10/21$.
> The alternative specification, floors and the curvature side selection create similar kinks.

> [!question]- frtb-alloc-marginal-vs-incremental | A trader asks what a new hedge will save. Which number do you give?
> The exact incremental capital, $C(\text{book} + \text{trade}) - C(\text{book})$.
> The Euler gradient is a quick estimate that works for small trades: -81,013 against -78,772 for a 20 million payer.
> For a 600 million payer it predicts -2,430,400 while the true effect is +273,048, because the hedge overshoots.

> [!question]- frtb-alloc-limits | Which measure would you use for desk limits, and why not Euler?
> Standalone desk capital together with sensitivity or notional limits, which MAR12.4(3) asks for.
> A limit must be controllable by the desk: a desk's Euler and incremental numbers move when other desks trade and can jump at a scenario tie.
> Euler is the right basis for cost of capital and performance, where adding up matters.

> [!question]- frtb-agg-onshore-offshore | How are onshore and offshore variants of a currency treated in FX and in GIRR?
> In FX they are one risk factor for delta, vega and curvature, as are deliverable and non-deliverable variants (MAR21.14(4) and its FAQ2).
> In GIRR the onshore and offshore curves are two curves of the same bucket, correlated at 99.9% (MAR21.8(1)(c), MAR21.45).
> For cross-currency basis a bank may add the onshore and offshore sensitivities by simple sum instead of aggregating them at 0% (MAR21.45, MAR21.49).

## Further reading

- Basel Committee on Banking Supervision, Basel Framework, MAR21 paragraphs 21.4 to 21.7, MAR11.8, MAR12.4 and MAR20.1, [bis.org](https://www.bis.org/committees/bcbs/basel-framework/standard/mar).
- Prudential Regulation Authority, [Market Risk: Advanced Standardised Approach (CRR) Part](https://www.prarulebook.co.uk/pra-rules/market-risk-advanced-standardised-approach-crr/01-01-2027), Articles 325f to 325h, version effective 1 January 2027.
- European Banking Authority, [Single Rulebook Q&A 2021_6272](https://www.eba.europa.eu/single-rule-book-qa/qna/view/publicId/2021_6272) on Article 325h, rejected.
- Dirk Tasche, [Capital Allocation to Business Units and Sub-Portfolios: the Euler Principle](https://arxiv.org/abs/0708.2542), 2008.
- Robert Schulze, [Capital allocation under the FRTB regime via marginal measures](https://ssrn.com/abstract=3265320), October 2018.
- Marco Scaringi and Marco Bianchetti, [Sharpening Shapley Allocation: from Basel 2.5 to FRTB](https://arxiv.org/abs/2511.12391), 2025.
- Luting Li and Hao Xing, [Capital allocation under the Fundamental Review of Trading Book](https://arxiv.org/abs/1801.07358), 2019.
- ActiveViam, [Atoti FRTB 6.0: measure variations](https://docs.activeviam.com/solutions/frtb/6.0/cube/measures/measure-variations), as read on 4 December 2026.

## In this repo and The-Distinguished-Engineer

- [FRTB: Sensitivities-Based Method - Delta](../17-Regulatory-Capital-Basel-and-FRTB/07-FRTB-Sensitivities-Based-Method-Delta.md) and [Capital-Aware Trading, KVA and RWA Limits](../17-Regulatory-Capital-Basel-and-FRTB/20-Capital-Aware-Trading-KVA-and-RWA-Limits.md) - the overview layer.
- [Vega Risk in Depth](08-Vega-Risk-in-Depth.md) and [Curvature Risk in Depth](09-Curvature-Risk-in-Depth.md) - the measures being aggregated.
- [FRTB Engine Capstone](28-FRTB-Engine-Capstone.md) - the full standardised calculation on a multi-desk portfolio.
- [code/frtb_10_aggregation_allocation.py](code/frtb_10_aggregation_allocation.py) - every number in this note.
- [code/frtb_engine/sa/allocation.py](code/frtb_engine/sa/allocation.py) - standalone, pro rata, incremental and Euler allocation, and the pre-trade impact helper.
- [code/frtb_engine/tests/test_sa_aggregation.py](code/frtb_engine/tests/test_sa_aggregation.py) and [code/frtb_engine/tests/test_sa_allocation.py](code/frtb_engine/tests/test_sa_allocation.py) - the witnesses and the finite-difference oracle.
