import pytest

from founder_finance.pricing import (
    break_even,
    contribution_margin,
    contribution_margin_ratio,
    margin_of_safety,
    sensitivity_table,
    units_for_target_profit,
)


def test_contribution_margin():
    assert contribution_margin(49, 10.78) == pytest.approx(38.22)
    assert contribution_margin_ratio(49, 10.78) == pytest.approx(0.78)


def test_break_even_rounds_up():
    # 95,000 / 38.22 = 2485.6... -> 2,486 customers.
    be = break_even(95_000, 49, 10.78)
    assert be.viable
    assert be.units == 2486
    assert be.revenue == pytest.approx(2486 * 49)
    # One customer fewer would not cover fixed costs.
    assert 2485 * be.unit_contribution < 95_000 <= 2486 * be.unit_contribution


def test_break_even_exact_division():
    be = break_even(10_000, 50, 25)
    assert be.units == 400


def test_negative_margin_never_breaks_even():
    be = break_even(95_000, 49, 60)  # sold below variable cost
    assert not be.viable
    assert be.units is None
    assert be.revenue is None
    assert units_for_target_profit(95_000, 49, 60, 10_000) is None
    assert margin_of_safety(1000, be.units) is None


def test_zero_margin_never_breaks_even():
    assert break_even(95_000, 49, 49).units is None


def test_units_for_target_profit():
    # (95,000 + 20,000) / 38.22 = 3008.9 -> 3,009.
    assert units_for_target_profit(95_000, 49, 10.78, 20_000) == 3009
    assert units_for_target_profit(0, 49, 10.78, 0) == 0


def test_margin_of_safety():
    assert margin_of_safety(3000, 2486) == pytest.approx(514 / 3000)
    assert margin_of_safety(857, 2486) < 0  # below break-even today


def test_sensitivity_table():
    rows = sensitivity_table(95_000, [39.0, 49.0, 59.0, 79.0], [10.78])
    units = [r["break_even_units"] for r in rows]
    assert units == sorted(units, reverse=True)  # higher price, fewer units
    assert rows[1]["break_even_units"] == 2486
    # A price below variable cost shows up as None, not a fake number.
    bad = sensitivity_table(95_000, [5.0], [10.78])
    assert bad[0]["break_even_units"] is None
