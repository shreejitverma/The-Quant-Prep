"""Feature importance with a numpy random forest: MDI, MDA, drop-column, clustered MDA, SFI and exact Shapley values.

Backs 10-Machine-Learning-for-Finance/07-Feature-Importance-and-Interpretability.md.

Data: y = 0.5 x1 + 0.5 x3 + noise, where x2 is a near copy of x1 (correlation about 0.98), x4 and x6 are continuous
noise and x5 is binary noise. A random forest of regression trees (bootstrap rows, 3 of 6 features tried per split)
is fitted by the code below; no external ML library is used.

1. A two-player Shapley game by hand, and Linear SHAP: for a linear model, exact interventional Shapley values equal
   w_i (x_i - E[x_i]).
2. MDI (impurity decrease), MDA (permutation on a test set), drop-column refits, clustered MDA (x1 and x2 permuted
   together) and single-feature importance, showing the substitution effect.
3. Exact interventional Shapley values for the forest by enumerating all 64 coalitions, with the efficiency check.
4. Importance on a pure-noise target: MDI still sums to one, MDA does not.
5. Cardinality control: four pure-noise features that differ only in their number of distinct values; MDI rises with it.

Controls: the substitution effect is isolated by refitting with x2 deleted (one change, same data and forest seed), and
the cardinality bias by noise features that differ only in their number of distinct values.

Independent routes: the tree builder against a brute-force split search written with plain loops (same splits, same
impurity decreases, same predictions); MDI and permutation importance against exact `fractions.Fraction` hand
computations on tiny datasets; Shapley values against the average over all feature orderings and, for a linear model,
against w_i (x_i - mean_i); the oracle test R^2 and the x1-x2 correlation within four standard errors of their
population values; single-feature R^2 below each feature's population ceiling.

Run: python 10-Machine-Learning-for-Finance/code/ml_07_feature_importance.py
"""

from __future__ import annotations

import itertools
import math
import os
from copy import deepcopy
from dataclasses import dataclass
from fractions import Fraction

for _var in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "VECLIB_MAXIMUM_THREADS"):
    os.environ.setdefault(_var, "1")

import numpy as np  # noqa: E402


def check(label: str, value: float, expected: float, tol: float, fmt: str = ".4f") -> float:
    """Print a result and assert it matches the literal the note quotes, to tolerance and to printed rounding."""
    printed = f"{value:{fmt}}"
    print(f"{label} = {printed}")
    quoted = f"{expected:{fmt}}"
    assert abs(value - expected) <= tol + 1e-12, f"{label}: got {value}, expected {expected} +/- {tol}"
    assert printed == quoted, f"{label}: prints {printed}, note quotes {quoted}"
    return value


def check_below(label: str, value: float, bound: float) -> None:
    print(f"{label} = {value:.2e}")
    print(f"{label} bound = {bound:g}")
    assert value < bound, f"{label}: {value} is not below {bound}"


# ---------------------------------------------------------------------------
# Regression trees and forests in numpy
# ---------------------------------------------------------------------------


@dataclass
class Tree:
    feature: np.ndarray  # -1 for a leaf
    threshold: np.ndarray
    left: np.ndarray
    right: np.ndarray
    value: np.ndarray
    importance: np.ndarray  # total weighted impurity decrease per feature

    def predict(self, x: np.ndarray) -> np.ndarray:
        node = np.zeros(x.shape[0], dtype=np.int64)
        while True:
            feat = self.feature[node]
            active = feat >= 0
            if not active.any():
                return self.value[node]
            rows = np.nonzero(active)[0]
            go_left = x[rows, feat[active]] <= self.threshold[node[active]]
            node[rows] = np.where(go_left, self.left[node[active]], self.right[node[active]])


def build_tree(x: np.ndarray, y: np.ndarray, rng: np.random.Generator, max_depth: int, min_leaf: int, max_features: int) -> Tree:
    n, p = x.shape
    feature, threshold, left, right, value = [], [], [], [], []
    importance = np.zeros(p)
    stack = [(np.arange(n), 0, -1, False)]  # (rows, depth, parent, is_left)
    while stack:
        rows, depth, parent, is_left = stack.pop()
        node = len(feature)
        if parent >= 0:
            (left if is_left else right)[parent] = node
        feature.append(-1)
        threshold.append(0.0)
        left.append(-1)
        right.append(-1)
        yr = y[rows]
        value.append(float(yr.mean()))
        if depth >= max_depth or rows.size < 2 * min_leaf:
            continue
        sse_parent = float(((yr - yr.mean()) ** 2).sum())
        best = (0.0, -1, 0.0, None)
        for f in rng.choice(p, size=max_features, replace=False):
            order = np.argsort(x[rows, f], kind="stable")
            xs, ys = x[rows, f][order], yr[order]
            csum, csq = np.cumsum(ys), np.cumsum(ys * ys)
            k = np.arange(min_leaf, rows.size - min_leaf + 1)  # left child holds the first k sorted rows
            valid = xs[k - 1] < xs[k]
            if not valid.any():
                continue
            k = k[valid]
            sl, ql = csum[k - 1], csq[k - 1]
            sr, qr = csum[-1] - sl, csq[-1] - ql
            sse = (ql - sl * sl / k) + (qr - sr * sr / (rows.size - k))
            j = int(np.argmin(sse))
            gain = sse_parent - float(sse[j])
            if gain > best[0]:
                cut = int(k[j])
                best = (gain, int(f), 0.5 * (xs[cut - 1] + xs[cut]), rows[order[:cut]])
        gain, f, thr, rows_left = best
        if f < 0:
            continue
        feature[node], threshold[node] = f, thr
        importance[f] += gain
        rows_right = np.setdiff1d(rows, rows_left, assume_unique=True)
        stack.append((rows_right, depth + 1, node, False))
        stack.append((rows_left, depth + 1, node, True))
    return Tree(np.array(feature), np.array(threshold), np.array(left), np.array(right), np.array(value), importance)


class Forest:
    def __init__(self, x: np.ndarray, y: np.ndarray, seed: int, n_trees: int = 60, max_depth: int = 6, min_leaf: int = 20):
        rng = np.random.default_rng(seed)
        p = x.shape[1]
        max_features = max(1, math.ceil(p / 2))
        self.trees = []
        for _ in range(n_trees):
            boot = rng.integers(0, x.shape[0], size=x.shape[0])
            self.trees.append(build_tree(x[boot], y[boot], rng, max_depth, min_leaf, max_features))

    def predict(self, x: np.ndarray) -> np.ndarray:
        return np.mean([t.predict(x) for t in self.trees], axis=0)

    def mdi(self) -> np.ndarray:
        """Mean decrease impurity: each tree's importances normalised to sum to one, then averaged."""
        per_tree = [t.importance / t.importance.sum() for t in self.trees if t.importance.sum() > 0]
        return np.mean(per_tree, axis=0)


def r2(y: np.ndarray, yhat: np.ndarray) -> float:
    return 1.0 - float(((y - yhat) ** 2).sum() / ((y - y.mean()) ** 2).sum())


def make_data(rng: np.random.Generator, n: int, signal: bool = True) -> tuple[np.ndarray, np.ndarray]:
    x1 = rng.standard_normal(n)
    x2 = x1 + 0.2 * rng.standard_normal(n)
    x3 = rng.standard_normal(n)
    x4 = rng.standard_normal(n)
    x5 = (rng.random(n) < 0.5).astype(float)
    x6 = rng.random(n)
    x = np.column_stack([x1, x2, x3, x4, x5, x6])
    y = (0.5 * x1 + 0.5 * x3 if signal else 0.0) + rng.standard_normal(n)
    return x, y


# ---------------------------------------------------------------------------
# 1. Shapley values: a toy game and Linear SHAP
# ---------------------------------------------------------------------------


def shapley_from_values(v: dict[frozenset, np.ndarray], p: int) -> np.ndarray:
    """Exact Shapley values given the value of every coalition (each value may be a vector over explained points)."""
    phi = [0.0] * p
    for k in range(p):
        others = [j for j in range(p) if j != k]
        for size in range(p):
            weight = math.factorial(size) * math.factorial(p - size - 1) / math.factorial(p)
            for s in itertools.combinations(others, size):
                fs = frozenset(s)
                phi[k] = phi[k] + weight * (v[fs | {k}] - v[fs])
    return np.array(phi)


def interventional_values(f, x_explain: np.ndarray, background: np.ndarray) -> dict[frozenset, np.ndarray]:
    """v(S) at each explained point: E over background rows of f(x_S, background_{not S})."""
    n_e, p = x_explain.shape
    n_b = background.shape[0]
    values = {}
    for size in range(p + 1):
        for s in itertools.combinations(range(p), size):
            mask = np.zeros(p, dtype=bool)
            mask[list(s)] = True
            hybrid = np.repeat(background[None, :, :], n_e, axis=0)
            hybrid[:, :, mask] = x_explain[:, None, mask]
            values[frozenset(s)] = f(hybrid.reshape(n_e * n_b, p)).reshape(n_e, n_b).mean(axis=1)
    return values


def shapley_by_orderings(f, x: np.ndarray, background: np.ndarray) -> np.ndarray:
    """Interventional Shapley values at one point as the average marginal contribution over every feature ordering."""
    p = x.size
    orders = list(itertools.permutations(range(p)))
    blocks = []
    for order in orders:  # p + 1 nested hybrids per ordering: known set grows one feature at a time
        known = np.zeros(p, dtype=bool)
        for i in (None, *order):
            if i is not None:
                known[i] = True
            hybrid = background.copy()
            hybrid[:, known] = x[known]
            blocks.append(hybrid)
    preds = f(np.concatenate(blocks)).reshape(len(orders), p + 1, background.shape[0]).mean(axis=2)
    phi = np.zeros(p)
    for o, order in enumerate(orders):
        for pos, i in enumerate(order):
            phi[i] += preds[o, pos + 1] - preds[o, pos]
    return phi / len(orders)


def brute_tree(x: list[list[float]], y: list[float], depth: int, max_depth: int, min_leaf: int, imp: list[float]):
    """Exhaustive split search with plain loops: try every feature and every midpoint, keep the largest SSE decrease."""

    def sse(vals: list[float]) -> float:
        m = sum(vals) / len(vals)
        return sum((v - m) ** 2 for v in vals)

    mean = sum(y) / len(y)
    if depth >= max_depth or len(y) < 2 * min_leaf:
        return mean
    best = (0.0, None, None)
    for f in range(len(x[0])):
        values = sorted(set(row[f] for row in x))
        for lo, hi in zip(values, values[1:], strict=False):
            thr = 0.5 * (lo + hi)
            left = [v for row, v in zip(x, y, strict=True) if row[f] <= thr]
            right = [v for row, v in zip(x, y, strict=True) if row[f] > thr]
            if len(left) < min_leaf or len(right) < min_leaf:
                continue
            gain = sse(y) - sse(left) - sse(right)
            if gain > best[0] + 1e-12:
                best = (gain, f, thr)
    gain, f, thr = best
    if f is None:
        return mean
    imp[f] += gain
    li = [i for i, row in enumerate(x) if row[f] <= thr]
    ri = [i for i, row in enumerate(x) if row[f] > thr]
    return (
        f,
        thr,
        brute_tree([x[i] for i in li], [y[i] for i in li], depth + 1, max_depth, min_leaf, imp),
        brute_tree([x[i] for i in ri], [y[i] for i in ri], depth + 1, max_depth, min_leaf, imp),
    )


def brute_predict(node, row: list[float]) -> float:
    while isinstance(node, tuple):
        f, thr, left, right = node
        node = left if row[f] <= thr else right
    return node


def section_tree_checks() -> None:
    print("\n== 0. Tree builder and importance against hand and brute-force computations ==")
    # MDI by hand: x = (1, 2, 3, 4), y = (0, 0, 1, 1); one split at 2.5 removes the whole SSE of 1.
    xs, ys = [Fraction(v) for v in (1, 2, 3, 4)], [Fraction(v) for v in (0, 0, 1, 1)]
    mean = sum(ys) / 4
    gain = sum((v - mean) ** 2 for v in ys)  # both children are pure
    tree = build_tree(np.array([[float(v)] for v in xs]), np.array([float(v) for v in ys]), np.random.default_rng(0), 1, 1, 1)
    assert gain == Fraction(1) and tree.importance[0] == float(gain) and tree.threshold[0] == 2.5
    print("hand MDI: SSE decrease of the split at 2.5 = 1 (tree builder agrees)")
    # Brute-force comparison on random data: full feature set, no bootstrap, so the split search is deterministic.
    rng = np.random.default_rng(31)
    xr = rng.standard_normal((120, 3))
    yr = xr[:, 0] - 0.5 * xr[:, 1] ** 2 + 0.3 * rng.standard_normal(120)
    t = build_tree(xr, yr, np.random.default_rng(1), 3, 10, 3)
    imp = [0.0, 0.0, 0.0]
    bt = brute_tree(xr.tolist(), yr.tolist(), 0, 3, 10, imp)
    check_below("tree builder vs brute force: max |impurity decrease difference|", float(np.max(np.abs(t.importance - imp))), 1e-9)
    xt = rng.standard_normal((500, 3))
    pred_gap = float(np.max(np.abs(t.predict(xt) - np.array([brute_predict(bt, row) for row in xt.tolist()]))))
    check_below("tree builder vs brute force: max |prediction difference|", pred_gap, 1e-12)
    # Permutation importance by hand: model f(x) = x1, four test rows, one known permutation of column 1.

    class Fixed:
        def predict(self, z: np.ndarray) -> np.ndarray:
            return z[:, 0]

    xp = np.array([[1.0, 0.0], [2.0, 0.0], [3.0, 0.0], [4.0, 0.0]])
    yp = np.array([1.0, 2.0, 2.0, 4.0])
    perm = np.random.default_rng(3).permutation(4)
    drop = permutation_drop(Fixed(), xp, yp, [0], np.random.default_rng(3), reps=1)  # type: ignore[arg-type]
    yf = [Fraction(int(v)) for v in yp]
    ybar = sum(yf) / 4
    sst = sum((v - ybar) ** 2 for v in yf)
    base = 1 - sum((v - Fraction(int(p))) ** 2 for v, p in zip(yf, xp[:, 0], strict=True)) / sst
    shuffled = 1 - sum((v - Fraction(int(xp[perm[i], 0]))) ** 2 for i, v in enumerate(yf)) / sst
    print(f"hand permutation importance with permutation {perm.tolist()}: {base} - ({shuffled}) = {base - shuffled}")
    check_below("permutation_drop vs exact fractions", abs(drop - float(base - shuffled)), 1e-12)

    class SumColumns:
        def predict(self, z: np.ndarray) -> np.ndarray:
            return z.sum(axis=1)

    class FixedPermutations:
        def __init__(self) -> None:
            self.permutations = iter(([2, 1, 0], [0, 2, 1]))

        def permutation(self, rows: int) -> list[int]:
            assert rows == 3
            return next(self.permutations)

    x = np.array([[1.0, 1.0], [2.0, 2.0], [3.0, 3.0]])
    y = np.array([2.0, 4.0, 6.0])
    # Perfect base fit, SST 8; joint predictions [6, 4, 2], independent predictions [4, 5, 3].
    for joint, sse in [(True, 32), (False, 14)]:
        drop = permutation_drop(SumColumns(), x, y, [0, 1], FixedPermutations(), reps=1, joint=joint)  # type: ignore[arg-type]
        assert drop == sse / 8


def section_shapley_basics() -> None:
    # Backs: Worked example 1; cards ml-fi-shapley-game, ml-fi-linear-shap.
    print("\n== 1. Shapley values by hand and Linear SHAP ==")
    game = {frozenset(): 0.0, frozenset({0}): 2.0, frozenset({1}): 1.0, frozenset({0, 1}): 5.0}
    phi = shapley_from_values(game, 2)
    check("toy game Shapley value of player 1", float(phi[0]), 3.0, 1e-12, ".1f")
    check("toy game Shapley value of player 2", float(phi[1]), 2.0, 1e-12, ".1f")

    rng = np.random.default_rng(0)
    w, b = np.array([1.5, -2.0, 0.5]), 0.3
    # Correlated background: interventional Linear SHAP needs no independence assumption.
    mix = np.array([[1.0, 0.0, 0.0], [0.9, 0.3, 0.0], [0.2, 0.5, 0.8]])
    background = rng.standard_normal((40, 3)) @ mix.T
    x_explain = rng.standard_normal((5, 3))
    vals = interventional_values(lambda z: z @ w + b, x_explain, background)
    phi = shapley_from_values(vals, 3)
    linear = (w[:, None] * (x_explain - background.mean(axis=0)).T).astype(float)
    check_below("Linear SHAP: max |exact Shapley - w_i (x_i - mean_i)|", float(np.abs(phi - linear).max()), 1e-12)


# ---------------------------------------------------------------------------
# 2. MDI, MDA, drop-column, clustered MDA and SFI
# ---------------------------------------------------------------------------


def permutation_drop(
    model: Forest, x: np.ndarray, y: np.ndarray, cols: list[int], rng: np.random.Generator, reps: int = 5, joint: bool = True
) -> float:
    """Mean drop in test R^2 when the columns in cols are permuted.

    joint=True applies one permutation to every column in the group, which keeps their joint distribution;
    joint=False shuffles each column independently, as in Lopez de Prado's clustered MDA code (2020, chapter 6).
    """
    base = r2(y, model.predict(x))
    drops = []
    for _ in range(reps):
        xp = x.copy()
        if joint:
            perm = rng.permutation(x.shape[0])
            xp[:, cols] = x[perm][:, cols]
        else:
            for c in cols:
                xp[:, c] = x[rng.permutation(x.shape[0]), c]
        drops.append(base - r2(y, model.predict(xp)))
    return float(np.mean(drops))


NAMES = ["x1", "x2 (copy of x1)", "x3", "x4 (noise)", "x5 (binary noise)", "x6 (noise)"]


def section_importance() -> None:
    # Backs: Worked example 2; cards ml-fi-mdi-bias, ml-fi-correlated-mda, ml-fi-drop-column, ml-fi-substitution.
    print("\n== 2. MDI, MDA, drop-column, clustered MDA and SFI ==")
    rng = np.random.default_rng(42)
    x_tr, y_tr = make_data(rng, 3000)
    x_te, y_te = make_data(rng, 3000)
    rho12 = float(np.corrcoef(x_tr[:, 0], x_tr[:, 1])[0, 1])
    check("correlation of x1 and x2", rho12, 0.981, 5e-4, ".3f")
    rho_pop = 1 / math.sqrt(1.04)
    print(f"population correlation 1/sqrt(1.04) = {rho_pop:.4f}")
    assert abs(rho12 - rho_pop) < 4 * (1 - rho_pop**2) / math.sqrt(3000), "x1-x2 correlation vs population"
    beta = np.array([0.5, 0.5])  # coefficients on x1 and x3, unit-variance independent regressors and noise
    check("population R^2 of the true model", float(beta @ beta / (beta @ beta + 1.0)), 0.333, 5e-4, ".3f")
    oracle = 0.5 * x_te[:, 0] + 0.5 * x_te[:, 2]
    check("test R^2 of the true conditional mean (oracle)", r2(y_te, oracle), 0.335, 5e-4, ".3f")
    # Delta-method standard error of the R^2 ratio, then the population value 1/3 must lie within four of them.
    a_, b_ = (y_te - oracle) ** 2, (y_te - y_te.mean()) ** 2
    grad = np.array([-1 / b_.mean(), a_.mean() / b_.mean() ** 2])
    se_r2 = math.sqrt(grad @ np.cov(a_, b_) @ grad / y_te.size)
    check("oracle test R^2 standard error (delta method)", se_r2, 0.014, 5e-4, ".3f")
    assert abs(r2(y_te, oracle) - 1 / 3) < 4 * se_r2, "oracle R^2 vs population 1/3"
    forest = Forest(x_tr, y_tr, seed=1)
    base = r2(y_te, forest.predict(x_te))
    check("forest test R^2", base, 0.319, 5e-4, ".3f")
    mdi = forest.mdi()
    perm_rng = np.random.default_rng(7)
    exp_mdi = [0.277, 0.202, 0.458, 0.028, 0.004, 0.031]
    exp_mda = [0.121, 0.051, 0.312, -0.002, 0.000, 0.000]
    for j in range(6):
        check(f"MDI {NAMES[j]}", float(mdi[j]), exp_mdi[j], 5e-4, ".3f")
    check("MDI x1 + x2", float(mdi[0] + mdi[1]), 0.479, 5e-4, ".3f")
    for j in range(6):
        check(f"MDA (test R^2 drop) {NAMES[j]}", permutation_drop(forest, x_te, y_te, [j], perm_rng), exp_mda[j], 5e-4, ".3f")
    for joint, tag, expected in [(True, "permuted together", 0.323), (False, "shuffled independently", 0.234)]:
        reference_rng = deepcopy(perm_rng)
        score = permutation_drop(forest, x_te, y_te, [0, 1], perm_rng, joint=joint)
        baseline_sse = np.square(y_te - forest.predict(x_te)).sum()
        total_sse = np.square(y_te - y_te.mean()).sum()
        reference_drops = []
        for _ in range(5):
            left = reference_rng.permutation(len(x_te))
            right = left if joint else reference_rng.permutation(len(x_te))
            shuffled = np.column_stack((x_te[left, 0], x_te[right, 1], x_te[:, 2:]))
            shuffled_sse = np.square(y_te - forest.predict(shuffled)).sum()
            reference_drops.append((shuffled_sse - baseline_sse) / total_sse)
        assert math.isclose(score, float(np.mean(reference_drops)), abs_tol=1e-12)
        check(f"clustered MDA, x1 and x2 {tag}", score, expected, 5e-4, ".3f")

    # Control for the substitution effect (one change: delete the copy x2, same data, same forest seed).
    # Backs: Worked example 2 control; cards ml-fi-substitution, ml-fi-correlated-mda.
    keep = [0, 2, 3, 4, 5]
    no_copy = Forest(x_tr[:, keep], y_tr, seed=1)
    mdi_nc = no_copy.mdi()
    check("control without x2: MDI x1", float(mdi_nc[0]), 0.438, 5e-4, ".3f")
    check("control without x2: MDI x3", float(mdi_nc[1]), 0.480, 5e-4, ".3f")
    ctrl_rng = np.random.default_rng(7)
    check("control without x2: MDA x1", permutation_drop(no_copy, x_te[:, keep], y_te, [0], ctrl_rng), 0.293, 5e-4, ".3f")
    check("control without x2: MDA x3", permutation_drop(no_copy, x_te[:, keep], y_te, [1], ctrl_rng), 0.323, 5e-4, ".3f")

    exp_drop = [0.005, 0.005, 0.165, 0.003, 0.003, 0.002]
    for j in range(6):
        keep = [k for k in range(6) if k != j]
        refit = Forest(x_tr[:, keep], y_tr, seed=1)
        check(f"drop-column importance {NAMES[j]}", base - r2(y_te, refit.predict(x_te[:, keep])), exp_drop[j], 5e-4, ".3f")
    refit = Forest(x_tr[:, 2:], y_tr, seed=1)
    check("drop-column importance of the x1-x2 cluster", base - r2(y_te, refit.predict(x_te[:, 2:])), 0.161, 5e-4, ".3f")

    exp_sfi = [0.146, 0.146, 0.150, -0.004, -0.002, -0.017]
    # Population ceiling of R^2 from one feature: Cov(y, x_j)^2 / (Var y Var x_j) for these linear-Gaussian features.
    ceilings = [0.25 / 1.5, 0.25 / (1.5 * 1.04), 0.25 / 1.5, 0.0, 0.0, 0.0]
    for j in range(6):
        single = Forest(x_tr[:, [j]], y_tr, seed=1)
        prediction = single.predict(x_te[:, [j]])
        sfi = r2(y_te, prediction)
        check(f"SFI (test R^2 of a forest on {NAMES[j]} alone)", sfi, exp_sfi[j], 5e-4, ".3f")
        # Delta-method influence for 1 - MSE / Var(y), retaining the covariance on the shared test rows.
        residual2 = (y_te - prediction) ** 2
        centred2 = (y_te - y_te.mean()) ** 2
        influence = ((1 - sfi) * centred2 - residual2) / centred2.mean()
        se = float(influence.std(ddof=1)) / math.sqrt(y_te.size)
        print(f"SFI of {NAMES[j]}: population ceiling {ceilings[j]:.4f}, test standard error {se:.4f}")
        assert sfi < ceilings[j] + 4 * se, f"SFI of {NAMES[j]} above its population ceiling"

    # 3. Exact interventional Shapley values for the forest.
    print("\n== 3. Exact Shapley values for the forest ==")
    background = x_tr[:50]
    x_explain = x_te[:100]
    vals = interventional_values(forest.predict, x_explain, background)
    phi = shapley_from_values(vals, 6)
    gap = np.abs(phi.sum(axis=0) - (forest.predict(x_explain) - forest.predict(background).mean())).max()
    check_below("Shapley efficiency: max |sum phi - (f(x) - E f)|", float(gap), 1e-10)
    # Independent route at one point with a 20-row background: average marginal contributions over all 720 feature
    # orderings, calling the forest directly on nested hybrid rows (no coalition table, no factorial weights).
    bg20, x0 = background[:20], x_explain[:1]
    phi_table = shapley_from_values(interventional_values(forest.predict, x0, bg20), 6)[:, 0]
    gap_orders = float(np.abs(shapley_by_orderings(forest.predict, x0[0], bg20) - phi_table).max())
    check_below("forest Shapley: max |coalition formula - average over 720 orderings|", gap_orders, 1e-10)
    exp_shap = [0.233, 0.141, 0.438, 0.014, 0.003, 0.015]
    for j in range(6):
        check(f"mean |SHAP| {NAMES[j]}", float(np.abs(phi[j]).mean()), exp_shap[j], 5e-4, ".3f")
    check("mean |SHAP of x1 + SHAP of x2|", float(np.abs(phi[0] + phi[1]).mean()), 0.372, 5e-4, ".3f")


# ---------------------------------------------------------------------------
# 4. Cardinality control and pure-noise target
# ---------------------------------------------------------------------------


def section_noise_target() -> None:
    # Backs: Worked example 3; card ml-fi-mdi-noise.
    print("\n== 4. Importance on a pure-noise target ==")
    rng = np.random.default_rng(99)
    x_tr, y_tr = make_data(rng, 3000, signal=False)
    x_te, y_te = make_data(rng, 3000, signal=False)
    forest = Forest(x_tr, y_tr, seed=2)
    mdi = forest.mdi()
    check("noise target: forest test R^2", r2(y_te, forest.predict(x_te)), -0.006, 5e-4, ".3f")
    check("noise target: sum of MDI (1 by construction)", float(mdi.sum()), 1.000, 1e-9, ".3f")
    check("noise target: largest MDI", float(mdi.max()), 0.234, 5e-4, ".3f")
    check("noise target: MDI of the binary feature", float(mdi[4]), 0.012, 5e-4, ".3f")
    perm_rng = np.random.default_rng(8)
    mda = [permutation_drop(forest, x_te, y_te, [j], perm_rng) for j in range(6)]
    check("noise target: largest MDA", max(mda), 0.002, 5e-4, ".3f")

    # Cardinality control (Strobl et al. 2007 design): four noise features that differ only in their number of
    # distinct values (2, 4 and 16 levels of a uniform, and the uniform itself), pure-noise target.
    # Backs: Core concepts MDI bullet; card ml-fi-mdi-bias.
    print("\n== 5. MDI and cardinality on a pure-noise target ==")
    rng = np.random.default_rng(5)
    n = 3000
    u = rng.random((n, 4))
    x_card = np.column_stack([np.floor(u[:, 0] * 2), np.floor(u[:, 1] * 4), np.floor(u[:, 2] * 16), u[:, 3]])
    y_card = rng.standard_normal(n)
    mdi_card = Forest(x_card, y_card, seed=3).mdi()
    card_labels = ["2 levels", "4 levels", "16 levels", "continuous"]
    for j, (label, expected) in enumerate(zip(card_labels, [0.050, 0.134, 0.257, 0.559], strict=True)):
        check(f"cardinality control: MDI of noise with {label}", float(mdi_card[j]), expected, 5e-4, ".3f")
    assert np.all(np.diff(mdi_card) > 0), "MDI should increase with the number of distinct values"


if __name__ == "__main__":
    section_tree_checks()
    section_shapley_basics()
    section_importance()
    section_noise_target()
    print("\nall checks passed")
