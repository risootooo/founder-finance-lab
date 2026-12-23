"""Pricing and break-even: contribution margin, break-even volume, sensitivity.

Definitions
-----------
- Unit contribution margin = price - variable cost per unit.
- Break-even units = fixed costs / unit contribution margin, rounded up
  (you cannot sell a fraction of a unit/customer). If contribution margin
  is zero or negative there is no break-even volume — selling more loses
  the same or more money — so the result is ``None``, stated plainly
  rather than hidden behind a huge number.
- Break-even revenue = break-even units * price.
- Margin of safety = (actual units - break-even units) / actual units.

For a subscription product, read "unit" as "customer-month": price is
monthly ARPA and variable cost is monthly cost to serve one customer.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

__all__ = [
    "BreakEven",
    "contribution_margin",
    "contribution_margin_ratio",
    "break_even",
    "units_for_target_profit",
    "margin_of_safety",
    "sensitivity_table",
]


def contribution_margin(price: float, variable_cost: float) -> float:
    """Money left per unit after variable cost (negative = sold below cost)."""
    if price < 0 or variable_cost < 0:
        raise ValueError("price and variable_cost cannot be negative")
    return price - variable_cost


def contribution_margin_ratio(price: float, variable_cost: float) -> float:
    """Contribution margin as a fraction of price."""
    if price <= 0:
        raise ValueError("price must be positive")
    return contribution_margin(price, variable_cost) / price


@dataclass(frozen=True)
class BreakEven:
    fixed_costs: float
    price: float
    variable_cost: float
    unit_contribution: float
    units: int | None  # None when contribution <= 0: never breaks even
    revenue: float | None

    @property
    def viable(self) -> bool:
        return self.units is not None


def break_even(fixed_costs: float, price: float, variable_cost: float) -> BreakEven:
    """Break-even volume for one period (month, year — keep units consistent)."""
    if fixed_costs < 0:
        raise ValueError("fixed_costs cannot be negative")
    unit_cm = contribution_margin(price, variable_cost)
    if unit_cm <= 0:
        return BreakEven(fixed_costs, price, variable_cost, unit_cm, None, None)
    units = math.ceil(fixed_costs / unit_cm)
    return BreakEven(fixed_costs, price, variable_cost, unit_cm, units, units * price)


def units_for_target_profit(
    fixed_costs: float, price: float, variable_cost: float, target_profit: float
) -> int | None:
    """Units needed to cover fixed costs plus a target profit (None if CM <= 0)."""
    if fixed_costs < 0:
        raise ValueError("fixed_costs cannot be negative")
    unit_cm = contribution_margin(price, variable_cost)
    if unit_cm <= 0:
        return None
    needed = fixed_costs + target_profit
    if needed <= 0:
        return 0
    return math.ceil(needed / unit_cm)


def margin_of_safety(actual_units: float, break_even_units: int | None) -> float | None:
    """Fraction by which volume can fall before hitting break-even.

    Negative means current volume is already below break-even.
    """
    if actual_units <= 0:
        raise ValueError("actual_units must be positive")
    if break_even_units is None:
        return None
    return (actual_units - break_even_units) / actual_units


def sensitivity_table(
    fixed_costs: float,
    prices: list[float],
    variable_costs: list[float],
) -> list[dict[str, float | int | None]]:
    """Break-even units for every (price, variable cost) combination."""
    rows: list[dict[str, float | int | None]] = []
    for price in prices:
        for vc in variable_costs:
            result = break_even(fixed_costs, price, vc)
            rows.append(
                {
                    "price": price,
                    "variable_cost": vc,
                    "unit_contribution": result.unit_contribution,
                    "break_even_units": result.units,
                    "break_even_revenue": result.revenue,
                }
            )
    return rows
