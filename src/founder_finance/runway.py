"""Runway and burn: how long the cash lasts under base / bull / bear cases.

Model
-----
Each month ``t = 1, 2, ...`` revenue and expenses compound from their
starting monthly values at constant growth rates::

    revenue_t  = revenue_0  * (1 + g_rev) ** (t - 1)
    expenses_t = expenses_0 * (1 + g_exp) ** (t - 1)
    net_burn_t = expenses_t - revenue_t          (negative = cash-generative)
    cash_t     = cash_{t-1} - net_burn_t

Runway is the (fractional) month at which cash reaches zero, linearly
interpolated inside the final month. If cash never reaches zero within the
horizon — e.g. the company turns cash-generative and stays there — runway
is ``math.inf`` and there is no cash-zero date.

This is arithmetic on assumptions you supply, not a forecast and not
financial advice.
"""

from __future__ import annotations

import calendar
import math
from dataclasses import dataclass
from datetime import date, timedelta

__all__ = [
    "Scenario",
    "MonthRow",
    "RunwayResult",
    "simulate_runway",
    "make_scenarios",
    "cash_zero_date",
    "cash_needed_for_runway",
]


@dataclass(frozen=True)
class Scenario:
    """One set of monthly starting values and growth rates (fractions)."""

    name: str
    monthly_revenue: float
    monthly_expenses: float
    revenue_growth: float = 0.0  # per month, e.g. 0.08 = 8%/month
    expense_growth: float = 0.0  # per month

    def __post_init__(self) -> None:
        if self.monthly_revenue < 0:
            raise ValueError("monthly_revenue cannot be negative")
        if self.monthly_expenses < 0:
            raise ValueError("monthly_expenses cannot be negative")
        if self.revenue_growth <= -1 or self.expense_growth <= -1:
            raise ValueError("growth rates must be greater than -100%/month")


@dataclass(frozen=True)
class MonthRow:
    month: int  # 1-based
    revenue: float
    expenses: float
    net_burn: float  # expenses - revenue; negative means cash-generative
    cash_end: float  # cash at month end (may be negative in the final row)


@dataclass(frozen=True)
class RunwayResult:
    scenario: Scenario
    starting_cash: float
    rows: tuple[MonthRow, ...]
    runway_months: float  # fractional; math.inf if cash survives the horizon
    horizon_months: int

    @property
    def survives_horizon(self) -> bool:
        return math.isinf(self.runway_months)

    @property
    def first_month_net_burn(self) -> float:
        return self.rows[0].net_burn if self.rows else 0.0

    @property
    def cash_generative_from(self) -> int | None:
        """First month with net_burn <= 0 that stays so to the horizon end."""
        for i, row in enumerate(self.rows):
            if row.net_burn <= 0 and all(r.net_burn <= 0 for r in self.rows[i:]):
                return row.month
        return None


def simulate_runway(
    cash: float, scenario: Scenario, horizon_months: int = 120
) -> RunwayResult:
    """Simulate monthly cash until it hits zero or the horizon ends."""
    if cash < 0:
        raise ValueError("cash cannot be negative")
    if horizon_months < 1:
        raise ValueError("horizon_months must be at least 1")

    rows: list[MonthRow] = []
    balance = float(cash)
    runway = math.inf
    for t in range(1, horizon_months + 1):
        revenue = scenario.monthly_revenue * (1 + scenario.revenue_growth) ** (t - 1)
        expenses = scenario.monthly_expenses * (1 + scenario.expense_growth) ** (t - 1)
        net_burn = expenses - revenue
        cash_end = balance - net_burn
        rows.append(MonthRow(t, revenue, expenses, net_burn, cash_end))
        if cash_end <= 0 < balance and net_burn > 0:
            # Cash runs out part-way through this month.
            runway = (t - 1) + balance / net_burn
            break
        if balance == 0 and net_burn > 0:
            runway = float(t - 1)
            break
        balance = cash_end
    return RunwayResult(scenario, float(cash), tuple(rows), runway, horizon_months)


def make_scenarios(
    monthly_revenue: float,
    monthly_expenses: float,
    base_revenue_growth: float,
    base_expense_growth: float,
) -> tuple[Scenario, Scenario, Scenario]:
    """Build (bear, base, bull) scenarios around the base growth rates.

    Bear: revenue growth halved, expense growth +1pt/month.
    Bull: revenue growth +50% (relative), expense growth halved.
    These are transparent conventions, not predictions — override by
    constructing :class:`Scenario` objects directly.
    """
    bear = Scenario(
        "bear",
        monthly_revenue,
        monthly_expenses,
        revenue_growth=base_revenue_growth / 2,
        expense_growth=base_expense_growth + 0.01,
    )
    base = Scenario(
        "base",
        monthly_revenue,
        monthly_expenses,
        revenue_growth=base_revenue_growth,
        expense_growth=base_expense_growth,
    )
    bull = Scenario(
        "bull",
        monthly_revenue,
        monthly_expenses,
        revenue_growth=base_revenue_growth * 1.5,
        expense_growth=base_expense_growth / 2,
    )
    return bear, base, bull


def cash_zero_date(start: date, runway_months: float) -> date | None:
    """Calendar date cash reaches zero, ``runway_months`` after ``start``.

    Whole months advance on the calendar; the fractional part is scaled by
    the number of days in the month it lands in. Returns ``None`` when
    runway is infinite.
    """
    if math.isinf(runway_months):
        return None
    if runway_months < 0:
        raise ValueError("runway_months cannot be negative")
    whole = int(runway_months)
    frac = runway_months - whole
    year = start.year + (start.month - 1 + whole) // 12
    month = (start.month - 1 + whole) % 12 + 1
    day = min(start.day, calendar.monthrange(year, month)[1])
    anchor = date(year, month, day)
    extra_days = round(frac * calendar.monthrange(year, month)[1])
    return anchor + timedelta(days=extra_days)


def cash_needed_for_runway(scenario: Scenario, target_months: int) -> float:
    """Starting cash required to survive ``target_months`` in this scenario.

    Equals the maximum cumulative net burn over the period (floored at 0):
    you need enough cash to cover the deepest point of the cash curve.
    """
    if target_months < 1:
        raise ValueError("target_months must be at least 1")
    cumulative = 0.0
    deepest = 0.0
    for t in range(1, target_months + 1):
        revenue = scenario.monthly_revenue * (1 + scenario.revenue_growth) ** (t - 1)
        expenses = scenario.monthly_expenses * (1 + scenario.expense_growth) ** (t - 1)
        cumulative += expenses - revenue
        deepest = max(deepest, cumulative)
    return deepest
