"""Independent-oracle tests for frtb_engine.ima.rfet (MAR31.12 to MAR31.18).

Oracle: a brute-force RFET that walks every calendar day and counts observations with plain loops.
"""

from __future__ import annotations

import random
import sys
import unittest
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from frtb_engine.ima import rfet  # noqa: E402
from frtb_engine.ima.rfet import PriceEvidence, PriceObservation  # noqa: E402

ASSESSMENT = date(2026, 9, 30)


def brute_force(days: list[date], assessment: date) -> tuple[int, int, bool, bool]:
    """(observations in the year, minimum 90-day count, 24-rule, 100-rule) by exhaustive counting."""
    year = [assessment - timedelta(days=k) for k in range(365)]
    observed = set(days)
    in_year = sum(1 for d in year if d in observed)
    minimum = None
    for offset in range(0, 365 - 90 + 1):
        window = [year[-1] + timedelta(days=offset + k) for k in range(90)]
        count = sum(1 for d in window if d in observed)
        minimum = count if minimum is None else min(minimum, count)
    return in_year, minimum, in_year >= 24 and minimum >= 4, in_year >= 100


class RfetTests(unittest.TestCase):
    def test_random_date_sets_match_brute_force(self) -> None:
        rnd = random.Random(31)
        outcomes = set()
        for trial in range(300):
            n = rnd.choice([10, 20, 24, 26, 30, 40, 60, 99, 100, 130])
            span = rnd.choice([120, 250, 365, 420])
            days = [ASSESSMENT - timedelta(days=rnd.randrange(span)) for _ in range(n)]
            result = rfet.rfet(days, ASSESSMENT)
            in_year, minimum, p24, p100 = brute_force(days, ASSESSMENT)
            self.assertEqual(result.observation_days, in_year, trial)
            self.assertEqual(result.min_obs_in_90_days, minimum, trial)
            self.assertEqual(result.passes_24_rule, p24, trial)
            self.assertEqual(result.passes_100_rule, p100, trial)
            outcomes.add((p24, p100))
        # The random design must exercise all four combinations, or the comparison proves little.
        self.assertEqual(outcomes, {(True, True), (True, False), (False, True), (False, False)})

    def test_evenly_spaced_24_passes(self) -> None:
        days = [ASSESSMENT - timedelta(days=15 * k) for k in range(24)]  # every 15 days
        result = rfet.rfet(days, ASSESSMENT)
        self.assertEqual(result.observation_days, 24)
        # Any 90 consecutive days hold exactly 90 / 15 = 6 points of an endless 15-day grid, but the grid
        # stops at 24 points (day offsets 0 to 345), so the oldest windows of the year hold only 5.
        self.assertEqual(result.min_obs_in_90_days, 5)
        self.assertTrue(result.passes_24_rule)
        self.assertFalse(result.passes_100_rule)
        self.assertTrue(result.modellable)

    def test_24_clustered_observations_fail_the_90_day_condition(self) -> None:
        days = [ASSESSMENT - timedelta(days=k) for k in range(24)]  # all in the last 24 days
        result = rfet.rfet(days, ASSESSMENT)
        self.assertEqual(result.observation_days, 24)
        self.assertEqual(result.min_obs_in_90_days, 0)
        self.assertFalse(result.modellable)

    def test_23_observations_fail_even_when_well_spread(self) -> None:
        days = [ASSESSMENT - timedelta(days=15 * k) for k in range(23)]
        result = rfet.rfet(days, ASSESSMENT)
        self.assertGreaterEqual(result.min_obs_in_90_days, 4)
        self.assertFalse(result.passes_24_rule)

    def test_100_rule_ignores_spacing(self) -> None:
        clustered = [ASSESSMENT - timedelta(days=k) for k in range(100)]
        result = rfet.rfet(clustered, ASSESSMENT)
        self.assertFalse(result.passes_24_rule)  # the first 90-day window of the year is empty
        self.assertTrue(result.passes_100_rule)
        self.assertTrue(result.modellable)
        self.assertFalse(rfet.rfet(clustered[:99], ASSESSMENT).modellable)

    def test_one_observation_per_day(self) -> None:
        days = [ASSESSMENT - timedelta(days=k % 50) for k in range(200)]  # 200 prints on 50 distinct days
        self.assertEqual(rfet.rfet(days, ASSESSMENT).observation_days, 50)
        self.assertFalse(rfet.rfet(days, ASSESSMENT).passes_100_rule)

    def test_observations_outside_the_year_do_not_count(self) -> None:
        old = [ASSESSMENT - timedelta(days=365 + k) for k in range(150)]
        future = [ASSESSMENT + timedelta(days=1)]
        result = rfet.rfet(old + future, ASSESSMENT)
        self.assertEqual(result.observation_days, 0)
        self.assertFalse(result.modellable)

    def test_calibration_period_drives_the_24_count(self) -> None:
        # 30 well-spaced observations in a calibration year that ended a month before the assessment
        # (MAR31.13 footnote 2), but only 20 of them fall in the trailing 365 days.
        calibration_end = ASSESSMENT - timedelta(days=30)
        calibration_start = calibration_end - timedelta(days=364)
        days = [calibration_end - timedelta(days=12 * k) for k in range(30)]
        result = rfet.rfet(days, ASSESSMENT, calibration_start, calibration_end)
        self.assertAlmostEqual(result.observations_per_year, 30.0, places=9)
        self.assertEqual(result.observation_days, sum(1 for d in days if d > ASSESSMENT - timedelta(days=365)))
        # The last 30 days have no observation, so some 90-day windows hold only (90 - 30) / 12 = 5 of them.
        self.assertEqual(result.min_obs_in_90_days, 5)
        self.assertTrue(result.passes_24_rule)
        with self.assertRaises(ValueError):
            rfet.rfet(days, ASSESSMENT, calibration_end, calibration_start)


class EvidenceAndBucketTests(unittest.TestCase):
    def test_only_real_prices_count(self) -> None:
        self.assertTrue(rfet.is_real_price(PriceEvidence.OWN_TRANSACTION))
        self.assertTrue(rfet.is_real_price(PriceEvidence.COMMITTED_QUOTE))
        self.assertFalse(rfet.is_real_price(PriceEvidence.COLLATERAL_VALUATION))  # MAR31.12
        self.assertFalse(rfet.is_real_price(PriceEvidence.INDICATIVE_QUOTE))
        observations = [PriceObservation(ASSESSMENT - timedelta(days=k), PriceEvidence.COLLATERAL_VALUATION) for k in range(200)]
        observations += [PriceObservation(ASSESSMENT - timedelta(days=15 * k), PriceEvidence.OWN_TRANSACTION) for k in range(24)]
        result = rfet.rfet_from_observations(observations, ASSESSMENT)
        self.assertEqual(result.observation_days, 24)
        self.assertTrue(result.passes_24_rule)
        self.assertFalse(result.passes_100_rule)

    def test_bucket_edges_are_left_closed(self) -> None:
        self.assertEqual(rfet.regulatory_bucket("A", 0.0), 1)
        self.assertEqual(rfet.regulatory_bucket("A", 0.7499), 1)
        self.assertEqual(rfet.regulatory_bucket("A", 0.75), 2)
        self.assertEqual(rfet.regulatory_bucket("A", 40.0), 9)
        self.assertEqual(rfet.regulatory_bucket("B", 10.0), 4)
        self.assertEqual(rfet.regulatory_bucket("D", 0.5), 3)
        self.assertEqual(rfet.regulatory_bucket("D", 0.95), 5)
        with self.assertRaises(ValueError):
            rfet.regulatory_bucket("D", 1.0)
        with self.assertRaises(KeyError):
            rfet.regulatory_bucket("E", 1.0)
        self.assertEqual([len(v) for v in rfet.RFET_BUCKET_EDGES.values()], [9, 6, 5, 5])

    def test_footnote_7_bond_example(self) -> None:
        # MAR31.18 footnote 7: a four-year bond observed at issuance eight months ago belongs to the
        # 3.5 to 7.5 year bucket and may be re-allocated to the adjacent 1.5 to 3.5 year bucket.
        self.assertEqual(rfet.regulatory_bucket("C", 4.0), 3)
        self.assertEqual(rfet.regulatory_bucket("C", 4.0 - 8.0 / 12.0), 2)

    def test_rfet_by_bucket(self) -> None:
        # Thirty well-spaced 5-year and 6-year trades make every point of row A bucket 4 (4 to 7 years) pass,
        # while a single 10-year trade leaves bucket 5 non-modellable.
        observations = [(ASSESSMENT - timedelta(days=12 * k), 5.0 if k % 2 else 6.0) for k in range(30)]
        observations.append((ASSESSMENT - timedelta(days=3), 10.0))
        results = rfet.rfet_by_bucket("A", observations, ASSESSMENT)
        self.assertEqual(sorted(results), list(range(1, 10)))
        self.assertTrue(results[4].modellable)
        self.assertEqual(results[4].observation_days, 30)
        self.assertEqual(results[5].observation_days, 1)
        self.assertFalse(results[5].modellable)
        self.assertEqual(results[1].observation_days, 0)


if __name__ == "__main__":
    unittest.main()
