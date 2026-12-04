"""Verify the hypothetical pricing and workload examples in the FRTB technology note."""

from fractions import Fraction
from itertools import product


def price(x: Fraction, y: Fraction) -> Fraction:
    return 100 + 4 * x - 3 * y + 2 * x**2


def main() -> None:
    x, y = Fraction(1), Fraction(2)
    bump = Fraction(1, 100)
    base = price(x, y)
    up = price(x + bump, y)
    down = price(x - bump, y)
    forward_x = (up - base) / bump
    central_x = (up - down) / (2 * bump)
    finite_y = (price(x, y + bump) - base) / bump

    # Reverse derivatives of the linear terms and of the x*x product.
    adjoint_x = 4 + 2 * (x + x)
    adjoint_y = -3
    residual = up - base - adjoint_x * bump
    assert base == 100
    assert adjoint_x == central_x == 8
    assert adjoint_y == finite_y == -3
    assert forward_x == adjoint_x + 2 * bump == Fraction("8.02")
    assert residual == 2 * bump**2 == Fraction("0.0002")
    print(f"Inputs x={x}, y={y}, bump={float(bump):.2f}, base PV={base}")
    print(f"Adjoints: x={adjoint_x}, y={adjoint_y}")
    print(f"Forward={float(forward_x):.2f}, central={float(central_x):.2f}, residual={float(residual):.4f}")

    positions, scenarios, masks = 2_000, 500, 5
    workload = positions * scenarios * masks
    enumerated = sum(1 for _ in product(range(positions), range(scenarios), range(masks)))
    assert workload == enumerated == 5_000_000
    print(f"{positions:,} positions x {scenarios:,} scenarios x {masks} masks = {workload:,} cells")


if __name__ == "__main__":
    main()
