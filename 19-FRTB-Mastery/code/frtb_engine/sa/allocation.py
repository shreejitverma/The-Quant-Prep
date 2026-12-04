"""Allocating sensitivities-based method capital to desks, trades or any other grouping.

The regulation fixes two numbers and no allocation: the capital of the whole portfolio (MAR21.7(2)(a)) and the
capital of each trading desk as a standalone portfolio (MAR21.7(2)(b), MAR11.8(2)). Everything between the two is
a management choice. This module implements the four choices in common use:

standalone     capital of each group on its own, each with its own binding scenario; does not add up to the total;
pro rata       the total split in proportion to standalone capital; adds up, never negative, ignores hedging;
incremental    total minus the total without the group; exact for an exit decision, does not add up;
Euler          the group's positions times the gradient of the total; adds up exactly, can be negative.

Euler under the maximum of three scenarios
==========================================
Within one correlation scenario the SbM total is a sum of square roots of quadratic forms of the positions, so
it is positively homogeneous of degree one: scaling every position by t scales capital by t. Euler's theorem
then gives  C = sum_i x_i dC/dx_i, and x_i dC/dx_i is the contribution of position i.

The capital requirement is the largest of the three scenario totals. Where one scenario is strictly largest the
maximum is differentiable and its gradient is the gradient of that scenario, so the allocation is computed
entirely under the binding scenario. Where two scenarios tie the maximum has a kink: the allocation is not unique
and jumps when the binding scenario changes.

The same treatment is applied to every other decision inside the calculation: the floor at zero, the
alternative specification of MAR21.4(5)(b), the choice of the upward or downward curvature scenario and the psi
indicator of MAR21.5 are evaluated at the actual portfolio and held fixed. Each is locally constant away from
its switching point, so the gradient is exact except on those boundaries.

Gradient of one (risk class, measure) under one scenario
=========================================================
Delta and vega (MAR21.4):  C = sqrt(sum_b K_b^2 + sum_b sum_{c != b} gamma_bc S_b S_c)

    dC/dWS_k = (K_b dK_b/dWS_k + (sum_{c != b} gamma_bc S_c) dS_b/dWS_k) / C     for k in bucket b
    dK_b/dWS_k = (WS_k + sum_{l != k} rho_kl WS_l) / K_b          (sign(WS_k) in a bucket without correlations)
    dS_b/dWS_k = 1, or +-dK_b/dWS_k when the alternative specification has clipped S_b to +-K_b

Curvature (MAR21.5), with x_k the CVR of the selected side of bucket b:

    dC/dx_k = (K_b dK_b/dx_k + sum_{c != b} gamma_bc S_c psi(S_b, S_c)) / C
    dK_b/dx_k = (max(x_k, 0) + sum_{l != k} rho_kl x_l psi(x_k, x_l)) / K_b

The CVR of the side that was not selected has a zero gradient.
"""

from __future__ import annotations

import math
from collections import defaultdict
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass, replace

import numpy as np

from ..core import MeasureResult, RiskClass, RiskMeasure, Scenario, Sensitivity
from . import sbm
from .sbm import DEFAULT_CONFIG, FactorKey, SbmConfig

GroupFn = Callable[[Sensitivity], str]
GradientKey = tuple[RiskClass, RiskMeasure, str, FactorKey]
# (d capital / d net sensitivity, d capital / d net CVR+, d capital / d net CVR-)
Gradient = tuple[float, float, float]


def by_desk(s: Sensitivity) -> str:
    return s.desk


def by_trade(s: Sensitivity) -> str:
    return s.trade_id


@dataclass(frozen=True)
class Allocation:
    """Contributions of each group to SbM capital under one method.

    `total` is the capital of the whole portfolio. For the Euler and pro rata methods the contributions add up
    to it; for standalone and incremental they do not, and `unallocated` reports the gap (total minus the sum).
    `scenario` is the scenario the contributions were computed under, or None when each number has its own.
    """

    method: str
    total: float
    scenario: Scenario | None
    contributions: tuple[tuple[str, float], ...]

    def as_dict(self) -> dict[str, float]:
        return dict(self.contributions)

    def __getitem__(self, group: str) -> float:
        for name, value in self.contributions:
            if name == group:
                return value
        raise KeyError(group)

    @property
    def allocated(self) -> float:
        return math.fsum(v for _, v in self.contributions)

    @property
    def unallocated(self) -> float:
        return self.total - self.allocated


def _groups(sensitivities: Sequence[Sensitivity], key: GroupFn) -> dict[str, list[Sensitivity]]:
    out: dict[str, list[Sensitivity]] = defaultdict(list)
    for s in sensitivities:
        out[key(s)].append(s)
    return dict(sorted(out.items()))


# ---------------------------------------------------------------------------
# Gradient of a scenario total with respect to every net risk factor
# ---------------------------------------------------------------------------


def _delta_vega_gradient(result: MeasureResult, out: dict[GradientKey, Gradient]) -> None:
    rc, measure, scenario = result.risk_class, result.measure, result.scenario
    additive = [b for b in result.buckets if rc is RiskClass.CSR_SEC_NONCTP and sbm.is_other_bucket(rc, b.bucket)]  # MAR21.71
    core = [b for b in result.buckets if b not in additive]
    core_capital = result.capital - sum(b.kb for b in additive)
    gamma = sbm.gamma_matrix(rc, measure, [b.bucket for b in core], scenario)
    s_used = np.array([b.sb for b in core])
    cross = gamma @ s_used if core else np.zeros(0)  # sum_{c != b} gamma_bc S_c (the diagonal of gamma is zero)
    for b in result.buckets:
        ws = np.array([f.weighted for f in b.factors])
        keys = [(f.qualifier, f.label1, f.label2) for f in b.factors]
        if sbm.is_other_bucket(rc, b.bucket):
            d_kb = np.sign(ws)
        elif b.kb > 0.0:
            d_kb = sbm.correlation_matrix(rc, measure, b.bucket, keys, scenario) @ ws / b.kb
        else:
            d_kb = np.zeros(len(ws))  # K_b is floored at zero: locally constant
        if b in additive:
            d_capital = d_kb
        elif core_capital > 0.0:
            raw = float(ws.sum())
            if not result.alternative_sb or abs(raw) <= b.kb:
                d_sb = np.ones(len(ws))
            else:
                d_sb = d_kb if raw > 0.0 else -d_kb  # S_b = +-K_b under MAR21.4(5)(b)
            d_capital = (b.kb * d_kb + cross[core.index(b)] * d_sb) / core_capital
        else:
            d_capital = np.zeros(len(ws))  # the across-bucket argument is floored at zero
        for f, key, g in zip(b.factors, keys, d_capital, strict=True):
            out[(rc, measure, b.bucket, key)] = (float(g) * f.risk_weight, 0.0, 0.0)


def _psi(a: float, b: float) -> float:
    return 0.0 if a < 0.0 and b < 0.0 else 1.0


def _curvature_gradient(result: MeasureResult, out: dict[GradientKey, Gradient]) -> None:
    rc, scenario = result.risk_class, result.scenario
    additive = [b for b in result.buckets if rc is RiskClass.CSR_SEC_NONCTP and sbm.is_other_bucket(rc, b.bucket)]
    core = [b for b in result.buckets if b not in additive]
    core_capital = result.capital - sum(b.kb for b in additive)
    gamma = sbm.gamma_matrix(rc, RiskMeasure.CURVATURE, [b.bucket for b in core], scenario)
    for b in result.buckets:
        up = b.selected == "up"
        x = np.array([f.cvr_up if up else f.cvr_down for f in b.factors])
        keys = [(f.qualifier, f.label1, f.label2) for f in b.factors]
        n = len(x)
        if sbm.is_other_bucket(rc, b.bucket):
            d_kb = (x > 0.0).astype(float)
        elif b.kb > 0.0:
            rho = sbm.correlation_matrix(rc, RiskMeasure.CURVATURE, b.bucket, keys, scenario)
            d_kb = np.array(
                [max(x[k], 0.0) + sum(rho[k, j] * x[j] * _psi(x[k], x[j]) for j in range(n) if j != k) for k in range(n)]
            ) / b.kb  # fmt: skip
        else:
            d_kb = np.zeros(n)
        if b in additive:
            d_capital = d_kb
        elif core_capital > 0.0:
            i = core.index(b)
            cross = sum(gamma[i, j] * c.sb * _psi(b.sb, c.sb) for j, c in enumerate(core) if j != i)
            d_capital = (b.kb * d_kb + cross) / core_capital
        else:
            d_capital = np.zeros(n)
        for key, g in zip(keys, d_capital, strict=True):
            out[(rc, RiskMeasure.CURVATURE, b.bucket, key)] = (0.0, float(g), 0.0) if up else (0.0, 0.0, float(g))


def factor_gradients(
    sensitivities: Iterable[Sensitivity], scenario: Scenario, config: SbmConfig = DEFAULT_CONFIG
) -> dict[GradientKey, Gradient]:
    """Gradient of the scenario total with respect to each net risk factor of the portfolio.

    Keys are (risk class, measure, bucket, normalised factor key); values are the derivatives with respect to the
    net sensitivity s_k, the net CVR+ and the net CVR- (after the FX scalar of MAR21.98).
    """
    net = sbm.net_sensitivities(sensitivities, config)
    out: dict[GradientKey, Gradient] = {}
    for (rc, measure), buckets in net.items():
        result = sbm.measure_capital(rc, measure, buckets, scenario, config)
        if measure is RiskMeasure.CURVATURE:
            _curvature_gradient(result, out)
        else:
            _delta_vega_gradient(result, out)
    return out


def _record_contribution(s: Sensitivity, gradients: dict[GradientKey, Gradient], config: SbmConfig) -> float:
    g = gradients[(s.risk_class, s.measure, sbm.canonical_bucket(s, config), sbm.factor_key(s, config))]
    up, down = sbm.effective_cvr(s, config)
    return s.amount * g[0] + up * g[1] + down * g[2]


# ---------------------------------------------------------------------------
# The four allocation methods
# ---------------------------------------------------------------------------


def euler_allocation(
    sensitivities: Iterable[Sensitivity],
    key: GroupFn = by_desk,
    scenario: Scenario | None = None,
    config: SbmConfig = DEFAULT_CONFIG,
) -> Allocation:
    """Euler (gradient) contributions under the binding scenario, or under `scenario` if one is given.

    The contributions add up to the scenario total: to the capital requirement when the scenario is the binding one.
    """
    items = list(sensitivities)
    result = sbm.sbm_capital(items, config)
    chosen = result.binding if scenario is None else scenario
    gradients = factor_gradients(items, chosen, config)
    contributions = {
        group: math.fsum(_record_contribution(s, gradients, config) for s in members) for group, members in _groups(items, key).items()
    }
    return Allocation("euler", result.scenario(chosen).total, chosen, tuple(contributions.items()))


def standalone_allocation(sensitivities: Iterable[Sensitivity], key: GroupFn = by_desk, config: SbmConfig = DEFAULT_CONFIG) -> Allocation:
    """Capital of each group as its own portfolio, each with its own binding scenario (MAR21.7(2)(b) for desks)."""
    items = list(sensitivities)
    total = sbm.sbm_capital(items, config).capital
    contributions = {group: sbm.sbm_capital(members, config).capital for group, members in _groups(items, key).items()}
    return Allocation("standalone", total, None, tuple(contributions.items()))


def pro_rata_allocation(sensitivities: Iterable[Sensitivity], key: GroupFn = by_desk, config: SbmConfig = DEFAULT_CONFIG) -> Allocation:
    """The portfolio capital split in proportion to standalone capital."""
    alone = standalone_allocation(sensitivities, key, config)
    denominator = alone.allocated
    if denominator <= 0.0:
        return Allocation("pro_rata", alone.total, None, tuple((g, 0.0) for g, _ in alone.contributions))
    return Allocation("pro_rata", alone.total, None, tuple((g, alone.total * v / denominator) for g, v in alone.contributions))


def incremental_allocation(sensitivities: Iterable[Sensitivity], key: GroupFn = by_desk, config: SbmConfig = DEFAULT_CONFIG) -> Allocation:
    """Capital of the portfolio minus capital of the portfolio without the group, each side with its own binding scenario."""
    items = list(sensitivities)
    total = sbm.sbm_capital(items, config).capital
    contributions = {}
    for group in _groups(items, key):
        rest = [s for s in items if key(s) != group]
        contributions[group] = total - sbm.sbm_capital(rest, config).capital
    return Allocation("incremental", total, None, tuple(contributions.items()))


@dataclass(frozen=True)
class TradeImpact:
    """Pre-trade capital impact of a candidate set of sensitivities on an existing portfolio.

    `marginal` is the first-order estimate from the gradient of the portfolio's binding scenario; `incremental` is
    the exact change in the capital requirement. They differ by the second-order (concentration) effect of the
    trade and by any change of binding scenario, which `scenario_after` reveals.
    """

    marginal: float
    incremental: float
    scenario_before: Scenario
    scenario_after: Scenario


def trade_impact(portfolio: Iterable[Sensitivity], candidate: Iterable[Sensitivity], config: SbmConfig = DEFAULT_CONFIG) -> TradeImpact:
    """Marginal (gradient) and exact incremental capital of adding `candidate` to `portfolio`."""
    book, new = list(portfolio), list(candidate)
    before = sbm.sbm_capital(book, config)
    after = sbm.sbm_capital(book + new, config)
    # Zero-sized copies of the candidate create its risk factors without moving capital, so the gradient exists for them.
    placeholders = [replace(s, amount=0.0, cvr_up=0.0, cvr_down=0.0) for s in new]
    gradients = factor_gradients(book + placeholders, before.binding, config)
    marginal = math.fsum(_record_contribution(s, gradients, config) for s in new)
    return TradeImpact(marginal, after.capital - before.capital, before.binding, after.binding)
