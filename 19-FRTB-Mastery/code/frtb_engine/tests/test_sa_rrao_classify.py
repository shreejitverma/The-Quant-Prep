"""Tests of the MAR23.3 to MAR23.6 classification against the examples the text itself gives.

Run: python 19-FRTB-Mastery/code/frtb_engine/tests/test_sa_rrao_classify.py
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from frtb_engine.sa.rrao import EXOTIC, OTHER, RraoTraits, classify  # noqa: E402

OPTION = {"has_vega_or_curvature": True}


class Classification(unittest.TestCase):
    def test_official_examples(self) -> None:
        cases = {
            # MAR23.3 footnote 1 and FAQ1 to MAR23.3
            "longevity swap": (RraoTraits(exotic_underlying=True), EXOTIC),
            "weather derivative": (RraoTraits(exotic_underlying=True), EXOTIC),
            "variance swap (future realised volatility)": (RraoTraits(exotic_underlying=True, **OPTION, vanilla_replicable=False), EXOTIC),
            # MAR23.5(1) gap risk, MAR23.5(2) correlation risk, FAQ1 to MAR23.4
            "barrier option": (RraoTraits(**OPTION, vanilla_replicable=False), OTHER),
            "digital option": (RraoTraits(**OPTION, vanilla_replicable=False), OTHER),
            "Bermudan swaption": (RraoTraits(**OPTION, vanilla_replicable=False), OTHER),
            "quanto option": (RraoTraits(**OPTION, vanilla_replicable=False), OTHER),
            "bond with multiple call dates": (RraoTraits(**OPTION, vanilla_replicable=False), OTHER),
            # MAR23.5(3): callable only with a retail call right
            "retail-prepayable mortgage": (RraoTraits(**OPTION, retail_behavioural=True), OTHER),
            # MAR23.4(2): CTP instrument that is not an eligible hedge
            "bespoke CDO tranche": (RraoTraits(ctp_non_hedge=True), OTHER),
            # MAR23.6 exemptions and plain instruments
            "European equity call": (RraoTraits(**OPTION), ""),
            "call spread (two vanillas)": (RraoTraits(**OPTION), ""),
            "index option (multi-underlying vanilla)": (RraoTraits(**OPTION), ""),
            "bond future (cheapest to deliver)": (RraoTraits(), ""),
            "interest rate swap": (RraoTraits(), ""),
            # a non-replicable payoff with no vega or curvature requirement does not meet MAR23.4(1)
            "linear non-vanilla with no option": (RraoTraits(vanilla_replicable=False), ""),
        }
        for name, (traits, expected) in cases.items():
            with self.subTest(name=name):
                self.assertEqual(classify(traits), expected)

    def test_exotic_takes_precedence(self) -> None:
        self.assertEqual(classify(RraoTraits(exotic_underlying=True, ctp_non_hedge=True)), EXOTIC)

    def test_behavioural_needs_optionality(self) -> None:
        self.assertEqual(classify(RraoTraits(retail_behavioural=True)), "")


if __name__ == "__main__":
    unittest.main(verbosity=1)
