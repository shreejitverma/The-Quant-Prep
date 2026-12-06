"""Independent-oracle tests for the bucket counting and threshold variants of frtb_engine.ima.rfet.

Oracle: a brute-force RFET that walks every calendar day, written without bisect.
"""

from __future__ import annotations

import sys
import unittest
from datetime import date, timedelta
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from frtb_engine.ima import rfet  # noqa: E402

ASSESS = date(2026, 9, 30)


def random_observations(seed: int, count: int, max_age_days: int, max_tenor: float) -> list[tuple[date, float]]:
    rng = np.random.default_rng(seed)
    ages, tenors = rng.integers(0, max_age_days, count), rng.uniform(0.0, max_tenor, count)
    return [(ASSESS - timedelta(days=int(d)), float(t)) for d, t in zip(ages, tenors, strict=True)]


def brute_force(days: set[date], assessment: date, min_per_year: int = 24) -> tuple[int, int, bool]:
    """(observations in the year, fewest in any 90-day period, modellable) by direct day counting."""
    year = [assessment - timedelta(days=k) for k in range(365)]
    in_year = sum(1 for d in year if d in days)
    fewest = in_year
    for offset in range(365 - 90 + 1):
        window = [assessment - timedelta(days=364 - offset - k) for k in range(90)]
        fewest = min(fewest, sum(1 for d in window if d in days))
    return in_year, fewest, (in_year >= min_per_year and fewest >= 4) or in_year >= 100


class BucketIndexTests(unittest.TestCase):
    def test_matches_regulatory_rows(self) -> None:
        for row, edges in rfet.RFET_BUCKET_EDGES.items():
            top = 0.999 if row == "D" else 60.0
            for value in np.linspace(0.0, top, 400):
                self.assertEqual(rfet.bucket_index(edges, float(value)), rfet.regulatory_bucket(row, float(value)))

    def test_own_edges(self) -> None:
        edges = (0.0, 0.25, 0.5, 1.0, 2.0, 5.0)
        self.assertEqual([rfet.bucket_index(edges, v) for v in (0.0, 0.24, 0.25, 0.99, 1.0, 4.9, 5.0, 30.0)], [1, 1, 2, 3, 4, 5, 6, 6])
        with self.assertRaises(ValueError):
            rfet.bucket_index(edges, -0.1)
        with self.assertRaises(ValueError):
            rfet.bucket_index((0.0, 2.0, 1.0), 0.5)
        with self.assertRaises(ValueError):
            rfet.bucket_index((), 0.5)


class RfetByEdgesTests(unittest.TestCase):
    def test_regulatory_edges_reproduce_rfet_by_bucket(self) -> None:
        observations = random_observations(8, 600, 365, 40.0)
        for row in ("A", "B", "C"):
            by_edges = rfet.rfet_by_edges(rfet.RFET_BUCKET_EDGES[row], observations, ASSESS)
            self.assertEqual(by_edges, rfet.rfet_by_bucket(row, observations, ASSESS))

    def test_each_bucket_against_brute_force(self) -> None:
        edges = (0.0, 1.0, 3.0, 7.0)
        observations = random_observations(21, 260, 400, 12.0)
        results = rfet.rfet_by_edges(edges, observations, ASSESS)
        self.assertEqual(sorted(results), [1, 2, 3, 4])
        for bucket, (lo, hi) in enumerate(zip(edges, (*edges[1:], float("inf")), strict=True), start=1):
            days = {d for d, t in observations if lo <= t < hi}
            in_year, fewest, modellable = brute_force(days, ASSESS)
            got = results[bucket]
            self.assertEqual((got.observation_days, got.min_obs_in_90_days, got.modellable), (in_year, fewest, modellable))

    def test_finer_buckets_cannot_create_modellability(self) -> None:
        # Splitting a bucket partitions its observations, so a sub-bucket never has more observation days than its parent.
        observations = random_observations(34, 150, 365, 10.0)
        coarse = rfet.rfet_by_edges((0.0,), observations, ASSESS)[1]
        fine = rfet.rfet_by_edges((0.0, 2.0, 5.0), observations, ASSESS)
        self.assertTrue(all(r.observation_days <= coarse.observation_days for r in fine.values()))
        self.assertTrue(all(r.min_obs_in_90_days <= coarse.min_obs_in_90_days for r in fine.values()))


class ThresholdVariantTests(unittest.TestCase):
    def test_default_is_the_basel_count(self) -> None:
        days = [ASSESS - timedelta(days=15 * k) for k in range(24)]
        self.assertEqual(rfet.rfet(days, ASSESS), rfet.rfet(days, ASSESS, min_obs_per_year=24))

    def test_sixteen_variant_against_brute_force(self) -> None:
        rng = np.random.default_rng(13)
        start = ASSESS - timedelta(days=364)
        flips = 0
        for _ in range(300):
            # Four observations late in each 90-day block, each dropped with small probability, plus a few random extras.
            base = {start + timedelta(days=86 + 90 * k + j) for k in range(4) for j in range(4) if rng.random() > 0.03}
            extras = {start + timedelta(days=int(d)) for d in rng.integers(0, 365, int(rng.integers(0, 6)))}
            days = base | extras
            basel = rfet.rfet(days, ASSESS)
            variant = rfet.rfet(days, ASSESS, min_obs_per_year=16)
            self.assertEqual(basel.modellable, brute_force(days, ASSESS)[2])
            self.assertEqual(variant.modellable, brute_force(days, ASSESS, 16)[2])
            self.assertTrue(variant.modellable or not basel.modellable)  # a lower count can only add passes
            flips += variant.modellable and not basel.modellable
        self.assertGreater(flips, 0)

    def test_sixteen_observations_pass_only_in_quarterly_fours(self) -> None:
        start = ASSESS - timedelta(days=364)
        # 365 days hold four disjoint 90-day periods, so 16 is the fewest observations that can meet the 90-day condition.
        clustered = [start + timedelta(days=86 + 90 * k + j) for k in range(4) for j in range(4)]
        result = rfet.rfet(clustered, ASSESS, min_obs_per_year=16)
        self.assertEqual((result.observation_days, result.min_obs_in_90_days), (16, 4))
        self.assertTrue(result.modellable)
        self.assertEqual(brute_force(set(clustered), ASSESS, 16), (16, 4, True))
        self.assertFalse(rfet.rfet(clustered, ASSESS).modellable)  # 16 < 24 under the Basel count
        # Sixteen evenly spaced observations (every 22 days) leave a 90-day period with only three.
        even = [ASSESS - timedelta(days=22 * k) for k in range(16)]
        self.assertEqual(brute_force(set(even), ASSESS, 16), (16, 3, False))
        self.assertFalse(rfet.rfet(even, ASSESS, min_obs_per_year=16).modellable)
        with self.assertRaises(ValueError):
            rfet.rfet(even, ASSESS, min_obs_per_year=0)


if __name__ == "__main__":
    unittest.main()
