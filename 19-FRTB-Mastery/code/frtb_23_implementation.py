"""Verify the date comparisons and hypothetical EU transition in the implementation note."""

from calendar import isleap
from datetime import date
from fractions import Fraction


def main() -> None:
    original_eu = date(2025, 1, 1)
    first_eu_deferral = date(2026, 1, 1)
    eu_capital = date(2027, 1, 1)
    uk_asa = date(2027, 1, 1)
    uk_ima = date(2028, 1, 1)
    eu_elapsed = (eu_capital - original_eu).days
    uk_elapsed = (uk_ima - uk_asa).days
    assert eu_elapsed == sum(365 + isleap(year) for year in range(original_eu.year, eu_capital.year)) == 730
    assert uk_elapsed == 365 + isleap(uk_asa.year) == 365
    assert original_eu < first_eu_deferral < eu_capital == uk_asa
    print(f"EU: {original_eu} to {first_eu_deferral} to {eu_capital}, {eu_elapsed} calendar days elapsed")
    print(f"UK: ASA {uk_asa}, IMA {uk_ima}, {uk_elapsed} calendar days apart")

    # Article 495s targets the ASA sensitivities-based component.
    sbm, other, legacy = 100, 20, 88
    sbm_multiplier = Fraction("0.90")
    targeted_sbm = sbm * sbm_multiplier
    targeted_total = targeted_sbm + other
    assert targeted_sbm == sbm - sbm // 10 == 90
    assert targeted_total == 110

    # Article 495v scales the total only for an eligible firm electing the treatment.
    overall_multiplier = Fraction(legacy, targeted_total)
    binding = targeted_total * overall_multiplier
    assert overall_multiplier == Fraction("0.80")
    assert binding == targeted_total - targeted_total // 5 == legacy
    print(f"Inputs: SBM {sbm}, other charges {other}, legacy requirement {legacy}")
    print(f"Targeted multiplier {float(sbm_multiplier):.2f}: SBM {targeted_sbm}, total {targeted_total}")
    print(f"Overall multiplier {float(overall_multiplier):.2f}: capital {binding}")


if __name__ == "__main__":
    main()
