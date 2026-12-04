"""Check the reading of UBS Group's 30 June 2026 Pillar 3 report, page 41."""

from decimal import Decimal
from fractions import Fraction


def check_percent(numerator: int, denominator: int, expected: str) -> Decimal:
    percent = Decimal(numerator) * 100 / Decimal(denominator)
    rounded = percent.quantize(Decimal("0.01"))
    assert rounded == Decimal(expected)
    # Cross multiplication checks the rounding interval with exact fractions.
    lower, upper = Fraction(expected) - Fraction(1, 200), Fraction(expected) + Fraction(1, 200)
    assert lower * denominator < 100 * numerator < upper * denominator
    return rounded


def main() -> None:
    # Published UBS Group MR1 RWA in USD million.
    current_total, prior_total, equity = 32_276, 23_756, 7_765
    current_other = (1_786, 431, 3_107, 7_388, 12, 0, 5_148, 198, 0, 5_794, 350, 298)
    prior_rows = (2_218, 4_611, 1_716, 2_703, 2_258, 16, 0, 4_145, 49, 0, 5_780, 259)
    assert sum(current_other) + equity - current_total == 1
    assert prior_total - sum(prior_rows) == 1

    increase = current_total - prior_total
    assert increase == 8_520
    growth = check_percent(increase, prior_total, "35.86")
    equity_share = check_percent(equity, current_total, "24.06")

    # RBC20 minimum total capital ratio and its reciprocal.
    minimum_ratio = Decimal("0.08")
    conversion = 1 / minimum_ratio
    equity_capital = equity / conversion
    assert conversion == Decimal("12.5")
    assert Fraction(equity_capital) == Fraction(equity) * Fraction(2, 25) == Fraction("621.20")

    print(f"MR1 RWA in USD million: prior={prior_total:,}, current={current_total:,}, equity={equity:,}")
    print(f"Total increase={increase:,} ({growth}%), current equity share={equity_share}%")
    print(f"{minimum_ratio:.0%} minimum ratio, {conversion} RWA multiplier, equity charge={equity_capital:,.2f}")


if __name__ == "__main__":
    main()
