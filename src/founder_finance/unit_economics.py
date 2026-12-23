"""SaaS / subscription unit economics: CAC, LTV, payback, retention.

Definitions (all monthly unless stated otherwise)
--------------------------------------------------
- CAC (customer acquisition cost) = sales & marketing spend / new customers.
- Gross margin = (revenue - cost of revenue) / revenue.
- Churn-adjusted LTV = ARPA * gross_margin / (churn + discount_rate).

  This is the present value of a customer's gross profit stream when a
  fraction ``churn`` of customers leaves each month and future months are
  discounted at ``discount_rate`` per month. With zero churn and zero
  discount the value is unbounded (``math.inf``) — that is the honest
  answer, not a bug: cap it with a discount rate or a finite horizon via
  :func:`ltv_finite_horizon`.

- Payback months = CAC / (ARPA * gross_margin): months of gross profit to
  recover acquisition cost. Infinite if monthly contribution is <= 0.
- Net revenue retention (NRR) = (start + expansion - contraction - churned)
  / start, over whatever period the inputs describe.

Verdict thresholds (LTV:CAC >= 3, payback <= 12 months) are widely used
rules of thumb, labelled as such. They are not financial advice.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

__all__ = [
    "UnitEconomics",
    "cac",
    "gross_margin",
    "expected_lifetime_months",
    "ltv",
    "ltv_finite_horizon",
    "payback_months",
    "net_revenue_retention",
    "analyse",
]


def cac(sales_marketing_spend: float, new_customers: float) -> float:
    """Customer acquisition cost per new customer."""
    if sales_marketing_spend < 0:
        raise ValueError("sales_marketing_spend cannot be negative")
    if new_customers <= 0:
        raise ValueError("new_customers must be positive")
    return sales_marketing_spend / new_customers


def gross_margin(revenue: float, cost_of_revenue: float) -> float:
    """Gross margin as a fraction of revenue (negative if sold below cost)."""
    if revenue <= 0:
        raise ValueError("revenue must be positive")
    if cost_of_revenue < 0:
        raise ValueError("cost_of_revenue cannot be negative")
    return (revenue - cost_of_revenue) / revenue


def expected_lifetime_months(monthly_churn: float) -> float:
    """Mean customer lifetime under constant monthly churn (1 / churn)."""
    if not 0 <= monthly_churn <= 1:
        raise ValueError("monthly_churn must be between 0 and 1")
    if monthly_churn == 0:
        return math.inf
    return 1.0 / monthly_churn


def ltv(
    arpa_monthly: float,
    gross_margin_frac: float,
    monthly_churn: float,
    monthly_discount_rate: float = 0.0,
) -> float:
    """Churn-adjusted lifetime gross profit per customer (see module docs)."""
    if arpa_monthly < 0:
        raise ValueError("arpa_monthly cannot be negative")
    if not 0 <= monthly_churn <= 1:
        raise ValueError("monthly_churn must be between 0 and 1")
    if monthly_discount_rate < 0:
        raise ValueError("monthly_discount_rate cannot be negative")
    monthly_contribution = arpa_monthly * gross_margin_frac
    denominator = monthly_churn + monthly_discount_rate
    if denominator == 0:
        if monthly_contribution > 0:
            return math.inf
        if monthly_contribution < 0:
            return -math.inf
        return 0.0
    return monthly_contribution / denominator


def ltv_finite_horizon(
    arpa_monthly: float,
    gross_margin_frac: float,
    monthly_churn: float,
    horizon_months: int,
    monthly_discount_rate: float = 0.0,
) -> float:
    """LTV counting at most ``horizon_months`` of gross profit.

    Useful when churn is near zero and the infinite-horizon formula blows
    up: a 36-month cap is a common, defensible convention.
    """
    if horizon_months < 1:
        raise ValueError("horizon_months must be at least 1")
    if not 0 <= monthly_churn <= 1:
        raise ValueError("monthly_churn must be between 0 and 1")
    monthly_contribution = arpa_monthly * gross_margin_frac
    survival = 1.0
    total = 0.0
    for t in range(horizon_months):
        total += monthly_contribution * survival / (1 + monthly_discount_rate) ** t
        survival *= 1 - monthly_churn
    return total


def payback_months(cac_value: float, arpa_monthly: float, gross_margin_frac: float) -> float:
    """Months of gross profit needed to recover CAC (inf if contribution <= 0)."""
    if cac_value < 0:
        raise ValueError("cac cannot be negative")
    monthly_contribution = arpa_monthly * gross_margin_frac
    if monthly_contribution <= 0:
        return math.inf
    return cac_value / monthly_contribution


def net_revenue_retention(
    starting_revenue: float,
    expansion: float,
    contraction: float,
    churned: float,
) -> float:
    """NRR as a fraction (1.10 = 110%) for one cohort period."""
    if starting_revenue <= 0:
        raise ValueError("starting_revenue must be positive")
    if min(expansion, contraction, churned) < 0:
        raise ValueError("expansion/contraction/churned cannot be negative")
    return (starting_revenue + expansion - contraction - churned) / starting_revenue


@dataclass(frozen=True)
class UnitEconomics:
    cac: float
    arpa_monthly: float
    gross_margin_frac: float
    monthly_churn: float
    ltv: float
    ltv_to_cac: float
    payback_months: float
    expected_lifetime_months: float

    @property
    def verdict(self) -> str:
        """Rule-of-thumb reading — not financial advice."""
        if self.ltv_to_cac < 1:
            return "LOSING MONEY: LTV < CAC — each customer destroys value"
        if self.ltv_to_cac < 3:
            return "MARGINAL: LTV:CAC below the 3x rule of thumb"
        if self.payback_months > 12:
            return "HEALTHY RATIO, SLOW PAYBACK: LTV:CAC >= 3x but CAC recovery > 12 months"
        return "HEALTHY: LTV:CAC >= 3x and payback <= 12 months (rules of thumb)"


def analyse(
    sales_marketing_spend: float,
    new_customers: float,
    arpa_monthly: float,
    gross_margin_frac: float,
    monthly_churn: float,
    monthly_discount_rate: float = 0.0,
) -> UnitEconomics:
    """Bundle CAC / LTV / payback from raw inputs."""
    cac_value = cac(sales_marketing_spend, new_customers)
    ltv_value = ltv(arpa_monthly, gross_margin_frac, monthly_churn, monthly_discount_rate)
    ratio = ltv_value / cac_value if cac_value > 0 else math.inf
    return UnitEconomics(
        cac=cac_value,
        arpa_monthly=arpa_monthly,
        gross_margin_frac=gross_margin_frac,
        monthly_churn=monthly_churn,
        ltv=ltv_value,
        ltv_to_cac=ratio,
        payback_months=payback_months(cac_value, arpa_monthly, gross_margin_frac),
        expected_lifetime_months=expected_lifetime_months(monthly_churn),
    )
