"""Non-finite inputs to the IMA capital functions must raise, not change the answer silently.

Python's max() and min() do not propagate NaN: max(1.0, nan) is 1.0 and max(x, nan) is x.
Before these guards a NaN ES_F,C gave a stress scaling ratio of exactly 1 (MAR33.6), a NaN in the
12-week DRC history or the 60-day IMCC history dropped the average branch of MAR33.22 and MAR33.41,
a NaN SA_all desks removed the cap of MAR33.43, and NaN PLA metrics classified a desk as amber
(MAR32.42); each produced a finite, plausible and wrong capital number.
"""

from __future__ import annotations

import math
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from frtb_engine.ima import capital as cap  # noqa: E402
from frtb_engine.ima import drc_ima, nmrf, pla, stress  # noqa: E402
from frtb_engine.ima.types import BroadRiskClass, Zone  # noqa: E402

NAN, INF = math.nan, math.inf


class StressScalingTests(unittest.TestCase):
    def test_ratio_rejects_non_finite_es(self) -> None:
        # Before the fix max(1, nan / 40) returned 1.0, as if the full set added no risk (MAR33.6).
        for full, reduced in ((NAN, 40.0), (50.0, NAN), (INF, 40.0), (50.0, INF)):
            with self.assertRaises(ValueError):
                stress.stress_scaling_ratio(full, reduced)
        self.assertEqual(stress.stress_scaling_ratio(50.0, 40.0), 1.25)

    def test_calibrated_es_rejects_non_finite_stressed_es(self) -> None:
        with self.assertRaises(ValueError):
            stress.stress_calibrated_es(NAN, 50.0, 40.0)

    def test_coverage_rejects_non_finite_or_negative_reduced_es(self) -> None:
        for reduced in ([NAN, 80.0], [-1.0, 80.0]):
            with self.assertRaises(ValueError):
                stress.reduced_set_coverage(reduced, [100.0, 100.0])


class SesTests(unittest.TestCase):
    def test_aggregate_rejects_non_finite_charges(self) -> None:
        for args in (([NAN], [], [1.0]), ([], [INF], []), ([], [], [1.0, NAN])):
            with self.assertRaises(ValueError):
                nmrf.ses_aggregate_values(*args)

    def test_max_possible_loss_must_be_a_number(self) -> None:
        with self.assertRaises(ValueError):
            nmrf.stress_scenario_capital([-1.0] * 40, 20, max_possible_loss=NAN)


class PlaZoneTests(unittest.TestCase):
    def test_zone_rejects_non_finite_or_out_of_range_metrics(self) -> None:
        # Before the fix pla_zone(nan, 0.01) was AMBER: neither strict inequality holds for NaN (MAR32.42).
        for spearman, ks in ((NAN, 0.01), (0.9, NAN), (1.5, 0.01), (0.9, -0.1), (0.9, 1.2)):
            with self.assertRaises(ValueError):
                pla.pla_zone(spearman, ks)
        self.assertIs(pla.pla_zone(0.9, 0.05), Zone.GREEN)


class DrcCapitalTests(unittest.TestCase):
    def test_nan_in_the_history_raises(self) -> None:
        # Before the fix the NaN average lost the max() and the latest measure, 100, came back (MAR33.22).
        with self.assertRaises(ValueError):
            drc_ima.drc_capital_requirement([200.0] * 5 + [NAN] + [100.0])
        self.assertEqual(drc_ima.drc_capital_requirement([200.0] * 6 + [100.0] * 6), 150.0)


class ImaCapitalTests(unittest.TestCase):
    def test_imcc_rejects_non_finite_components(self) -> None:
        with self.assertRaises(ValueError):
            cap.imcc(NAN, {})
        with self.assertRaises(ValueError):
            cap.imcc(10.0, {BroadRiskClass.EQUITY: INF})

    def test_modelled_capital_rejects_a_nan_in_the_60_days(self) -> None:
        # Before the fix the averaged branch was NaN and max() returned IMCC_{t-1} + SES_{t-1} = 11 (MAR33.41).
        with self.assertRaises(ValueError):
            cap.modelled_capital([NAN] + [10.0] * 59, [1.0] * 60)
        with self.assertRaises(ValueError):
            cap.modelled_capital([10.0] * 60, [1.0] * 59 + [NAN])
        with self.assertRaises(ValueError):
            cap.modelled_capital([10.0] * 60, [1.0] * 60, multiplier=NAN)

    def test_surcharge_rejects_non_finite_amounts(self) -> None:
        zones = {"a": Zone.AMBER, "b": Zone.GREEN}
        with self.assertRaises(ValueError):
            cap.amber_surcharge({"a": NAN, "b": 10.0}, zones, 80.0, 50.0)
        with self.assertRaises(ValueError):
            cap.amber_surcharge({"a": 5.0, "b": 10.0}, zones, NAN, 50.0)

    def test_aggregate_rejects_a_nan_cap(self) -> None:
        # Before the fix min(115, nan) was 115: the all-desk standardised cap of MAR33.43 vanished.
        with self.assertRaises(ValueError):
            cap.aggregate_capital(c_a=50.0, drc=5.0, surcharge=0.0, c_u=60.0, sa_all_desks=NAN, sa_ga=70.0)
        ok = cap.aggregate_capital(c_a=50.0, drc=5.0, surcharge=0.0, c_u=60.0, sa_all_desks=100.0, sa_ga=70.0)
        self.assertEqual(ok.acr_total, 100.0)


if __name__ == "__main__":
    unittest.main()
