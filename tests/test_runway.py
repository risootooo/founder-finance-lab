import math
from datetime import date

import pytest

from founder_finance.runway import (
    Scenario,
    cash_needed_for_runway,
    cash_zero_date,
    make_scenarios,
    simulate_runway,
)


def test_flat_burn_runway_is_cash_over_burn():
    result = simulate_runway(120_000, Scenario("base", 0, 10_000))
    assert result.runway_months == pytest.approx(12.0)
    assert result.rows[-1].cash_end == pytest.approx(0.0)


def test_fractional_final_month():
    result = simulate_runway(125_000, Scenario("base", 0, 10_000))
    assert result.runway_months == pytest.approx(12.5)


def test_revenue_offsets_burn():
    # Net burn 10k/month despite 50k expenses.
    result = simulate_runway(60_000, Scenario("base", 40_000, 50_000))
    assert result.runway_months == pytest.approx(6.0)
    assert result.first_month_net_burn == pytest.approx(10_000)


def test_turning_cash_generative_means_infinite_runway():
    scenario = Scenario("base", 10_000, 15_000, revenue_growth=0.10)
    result = simulate_runway(20_000, scenario)
    assert math.isinf(result.runway_months)
    assert result.survives_horizon
    assert result.cash_generative_from == 6  # revenue passes expenses in month 6
    assert cash_zero_date(date(2026, 12, 23), result.runway_months) is None


def test_growth_shortens_runway_when_expenses_outgrow_revenue():
    flat = simulate_runway(200_000, Scenario("flat", 40_000, 50_000))
    growing = simulate_runway(
        200_000, Scenario("g", 40_000, 50_000, expense_growth=0.05)
    )
    assert growing.runway_months < flat.runway_months


def test_make_scenarios_ordering():
    bear, base, bull = make_scenarios(42_000, 118_000, 0.08, 0.02)
    cash = 850_000
    r_bear = simulate_runway(cash, bear).runway_months
    r_base = simulate_runway(cash, base).runway_months
    r_bull = simulate_runway(cash, bull).runway_months
    assert r_bear < r_base < r_bull
    assert bear.revenue_growth == pytest.approx(0.04)
    assert bull.revenue_growth == pytest.approx(0.12)


def test_cash_zero_date_whole_months():
    assert cash_zero_date(date(2026, 12, 23), 12.0) == date(2027, 12, 23)
    assert cash_zero_date(date(2026, 1, 31), 1.0) == date(2026, 2, 28)


def test_cash_needed_for_runway_flat():
    assert cash_needed_for_runway(Scenario("b", 0, 10_000), 18) == pytest.approx(180_000)


def test_cash_needed_is_deepest_cumulative_burn():
    # Burns: 5000, 4000, 2900, 1690, 359 then cash-generative.
    scenario = Scenario("b", 10_000, 15_000, revenue_growth=0.10)
    assert cash_needed_for_runway(scenario, 24) == pytest.approx(13_949.0, abs=0.1)
    # And that much cash (plus a cent) really does survive.
    assert math.isinf(simulate_runway(13_949.01, scenario).runway_months)


def test_zero_cash_zero_runway():
    result = simulate_runway(0, Scenario("b", 0, 10_000))
    assert result.runway_months == pytest.approx(0.0)


def test_invalid_inputs_raise():
    with pytest.raises(ValueError):
        Scenario("b", -1, 10_000)
    with pytest.raises(ValueError):
        simulate_runway(-5, Scenario("b", 0, 10_000))
    with pytest.raises(ValueError):
        cash_needed_for_runway(Scenario("b", 0, 10_000), 0)
