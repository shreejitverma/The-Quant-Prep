"""The internal default risk capital (DRC) model (MAR33.18 to MAR33.39).

Requirements encoded here, each from MAR33:
- a value-at-risk model (MAR33.20) at a one-tail 99.9th percentile over a one-year horizon,
  computed weekly (MAR33.20(5));
- a default simulation model with two types of systematic risk factors (MAR33.20(1)); MAR33.20
  FAQ3 spells it out: each obligor's default variable depends on systematic factors of both types
  (for example region and industry) and on an idiosyncratic factor, with at least one non-zero
  loading per type;
- probabilities of default floored at 0.03% (MAR33.24(2)), and not market-implied (MAR33.24(1));
- constant positions over the one-year horizon (MAR33.23), so there is no rebalancing or
  liquidity-horizon rollover inside the simulation;
- netting of long and short exposures to the same obligor only (MAR33.25, MAR33.26);
- the capital requirement is the greater of the latest measure and the 12-week average (MAR33.22).

Model implemented (a Merton-type threshold model, the example of MAR33.20 FAQ3):

    X_i = b_R,i x Z_region(i) + b_I,i x Z_industry(i) + sqrt(1 - b_R,i^2 - b_I,i^2) x eps_i

with independent standard normal factors; obligor i defaults when X_i < Phi^{-1}(PD_i) and the loss
is its jump-to-default amount.

Simplifications a production model must not make, kept here for clarity: region and industry
factors are mutually independent; the loss given default is fixed inside the jump-to-default amount
rather than dependent on the systematic factors (MAR33.31); defaults are not timed within the year
(MAR33.28); and correlations are inputs rather than calibrated to 10 years of credit spreads or
listed equity prices (MAR33.20(2), MAR33.27).
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from statistics import NormalDist

import numpy as np

from .es import value_at_risk

_STD_NORMAL = NormalDist()

DRC_CONFIDENCE = 0.999  # MAR33.20(5): one-tail, 99.9 percentile
DRC_HORIZON_YEARS = 1.0  # MAR33.20(5): one-year time horizon
DRC_PD_FLOOR = 0.0003  # MAR33.24(2): PDs are subject to a floor of 0.03%
DRC_AVERAGE_WEEKS = 12  # MAR33.22: average over the previous 12 weeks
DRC_EQUITY_MIN_HORIZON_DAYS = 60  # MAR33.20(4), MAR33.23: optional 60-day horizon for equity sub-portfolios
DRC_CORRELATION_YEARS = 10  # MAR33.20(2), MAR33.27(4): correlations calibrated over at least 10 years
DRC_PD_MIN_HISTORY_YEARS = 5  # MAR33.37(2): minimum historical observation period for PDs


@dataclass(frozen=True)
class Obligor:
    """One obligor after netting its positions (MAR33.25).

    `jtd` is the loss the bank takes if the obligor defaults, relative to current valuation
    (MAR33.30, MAR33.33): positive for a net long credit exposure, negative for a net short one
    (a default is then a gain).
    For an equity position the default is modelled as the price dropping to zero (MAR33.21(2)), so
    the jump-to-default amount of a long equity position is its market value.
    `pd` is the one-year probability of default before the floor.
    `region` and `industry` index the systematic factors; the betas are the loadings on them.
    """

    name: str
    jtd: float
    pd: float
    region: int
    industry: int
    beta_region: float
    beta_industry: float

    def __post_init__(self) -> None:
        if not 0.0 <= self.pd <= 1.0:
            raise ValueError("pd must be a probability")
        if self.region < 0 or self.industry < 0:
            raise ValueError("factor indices must be non-negative")
        if self.beta_region == 0.0 or self.beta_industry == 0.0:
            raise ValueError("an obligor needs a non-zero loading on both types of systematic factor (MAR33.20 FAQ3)")
        if self.beta_region**2 + self.beta_industry**2 >= 1.0:
            raise ValueError("systematic loadings must leave a positive idiosyncratic variance")

    @property
    def floored_pd(self) -> float:
        """PD after the 0.03% floor (MAR33.24(2))."""
        return max(self.pd, DRC_PD_FLOOR)

    @property
    def systematic_r_squared(self) -> float:
        """Share of the asset-return variance explained by the two systematic factors."""
        return self.beta_region**2 + self.beta_industry**2


@dataclass(frozen=True, eq=False)
class DrcResult:
    """Output of one DRC model run."""

    var_999: float  # the DRC model measure: 99.9% one-year VaR of the default loss
    expected_loss: float  # simulated mean loss, for reconciliation against sum(PD x JTD)
    n_simulations: int
    losses: np.ndarray  # simulated portfolio losses, one per path


def pairwise_asset_correlation(a: Obligor, b: Obligor) -> float:
    """Asset-return correlation of two different obligors implied by their loadings."""
    rho = 0.0
    if a.region == b.region:
        rho += a.beta_region * b.beta_region
    if a.industry == b.industry:
        rho += a.beta_industry * b.beta_industry
    return rho


def simulate_default_losses(
    obligors: Sequence[Obligor],
    n_simulations: int,
    seed: int,
    *,
    chunk: int = 20_000,
) -> np.ndarray:
    """Simulate one-year portfolio default losses with constant positions (MAR33.23), seeded.

    Returns one loss per path: the sum of the jump-to-default amounts of the obligors that default.
    Paths are generated in chunks to bound memory; the result depends on `seed`, `n_simulations`
    and `chunk` only.
    """
    if not obligors:
        raise ValueError("no obligors")
    if n_simulations < 1 or chunk < 1:
        raise ValueError("n_simulations and chunk must be positive")
    region = np.array([o.region for o in obligors])
    industry = np.array([o.industry for o in obligors])
    b_r = np.array([o.beta_region for o in obligors])
    b_i = np.array([o.beta_industry for o in obligors])
    b_e = np.sqrt(1.0 - b_r**2 - b_i**2)
    threshold = np.array([_STD_NORMAL.inv_cdf(o.floored_pd) if o.floored_pd < 1.0 else math.inf for o in obligors])
    jtd = np.array([o.jtd for o in obligors], dtype=float)
    n_regions, n_industries = int(region.max()) + 1, int(industry.max()) + 1

    rng = np.random.default_rng(seed)
    losses = np.empty(n_simulations)
    done = 0
    while done < n_simulations:
        m = min(chunk, n_simulations - done)
        z_r = rng.standard_normal((m, n_regions))
        z_i = rng.standard_normal((m, n_industries))
        eps = rng.standard_normal((m, len(obligors)))
        asset = z_r[:, region] * b_r + z_i[:, industry] * b_i + eps * b_e
        losses[done : done + m] = (asset < threshold) @ jtd
        done += m
    return losses


def drc_model_measure(obligors: Sequence[Obligor], n_simulations: int = 200_000, seed: int = 0, *, chunk: int = 20_000) -> DrcResult:
    """Run the model and take the 99.9% VaR of the simulated loss distribution (MAR33.20(5)).

    The quantile is the lower empirical quantile of the losses.
    At 99.9% only one path in a thousand lies beyond it, so use at least 100,000 paths and check
    the Monte Carlo error before quoting the number.
    """
    losses = simulate_default_losses(obligors, n_simulations, seed, chunk=chunk)
    return DrcResult(
        var_999=value_at_risk(-losses, DRC_CONFIDENCE),
        expected_loss=float(losses.mean()),
        n_simulations=n_simulations,
        losses=losses,
    )


def drc_capital_requirement(weekly_measures: Sequence[float]) -> float:
    """The greater of the most recent measure and the average over the previous 12 weeks (MAR33.22).

    `weekly_measures` is chronological with the most recent last; the average uses the last 12
    values (all of them if fewer are supplied).
    """
    if len(weekly_measures) == 0:
        raise ValueError("need at least one weekly DRC measure")
    if any(x < 0.0 for x in weekly_measures):
        raise ValueError("DRC measures must be non-negative")
    recent = list(weekly_measures)[-DRC_AVERAGE_WEEKS:]
    return max(float(weekly_measures[-1]), sum(recent) / len(recent))


def conditional_pd(pd: float, rho: float, z: float) -> float:
    """Default probability given the systematic factor z in a one-factor Gaussian model.

    p(z) = Phi( (Phi^{-1}(PD) - sqrt(rho) x z) / sqrt(1 - rho) ); a low z is a bad state.
    """
    if not 0.0 < pd < 1.0 or not 0.0 <= rho < 1.0:
        raise ValueError("need 0 < pd < 1 and 0 <= rho < 1")
    return _STD_NORMAL.cdf((_STD_NORMAL.inv_cdf(pd) - math.sqrt(rho) * z) / math.sqrt(1.0 - rho))


def vasicek_loss_quantile(pd: float, rho: float, alpha: float = DRC_CONFIDENCE) -> float:
    """Large-portfolio limit of the default rate at confidence alpha (Vasicek 2002).

    q = Phi( (Phi^{-1}(PD) + sqrt(rho) x Phi^{-1}(alpha)) / sqrt(1 - rho) )

    This is the analytic check for the simulation: an infinitely granular, homogeneous portfolio
    whose obligors share one region and one industry factor behaves as a one-factor model with
    rho = b_R^2 + b_I^2, and its loss rate at confidence alpha is q times the loss given default.
    The same formula underlies the IRB risk-weight function of the credit risk framework.
    """
    if not 0.0 < pd < 1.0 or not 0.0 <= rho < 1.0 or not 0.0 < alpha < 1.0:
        raise ValueError("need 0 < pd < 1, 0 <= rho < 1 and 0 < alpha < 1")
    return _STD_NORMAL.cdf((_STD_NORMAL.inv_cdf(pd) + math.sqrt(rho) * _STD_NORMAL.inv_cdf(alpha)) / math.sqrt(1.0 - rho))
