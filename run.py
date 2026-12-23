#!/usr/bin/env python3
"""Founder dashboard: runway, unit economics, dilution, break-even.

One command, no dependencies (Python 3.10+ standard library only):

    python3 run.py

Runs a clearly-labelled ILLUSTRATIVE example startup end-to-end, prints a
founder dashboard, and writes a CSV export (results/founder_dashboard.csv)
you can open in a spreadsheet. Override the headline inputs with flags,
e.g.:

    python3 run.py --cash 500000 --revenue 30000 --expenses 90000 \
        --revenue-growth 0.06 --expense-growth 0.02

All figures are arithmetic on the inputs supplied. This is a planning
tool, not financial advice.
"""

from __future__ import annotations

import argparse
import csv
import math
import os
import sys
from datetime import date

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "src"))

from founder_finance import fundraising, pricing, runway, unit_economics

# ---------------------------------------------------------------------------
# Illustrative example inputs (fictional company, invented numbers).
# Currency-agnostic: read "$" as your own currency.
# ---------------------------------------------------------------------------
EXAMPLE = dict(
    cash=850_000.0,               # cash in bank
    monthly_revenue=42_000.0,     # current monthly revenue
    monthly_expenses=118_000.0,   # current monthly expenses (all-in)
    revenue_growth=0.08,          # 8%/month, base case
    expense_growth=0.02,          # 2%/month, base case
    start=date(2026, 12, 23),     # "today" for the cash-zero date
    # Unit economics (one month of acquisition)
    sm_spend=54_000.0,            # sales & marketing spend
    new_customers=180,
    arpa=49.0,                    # average revenue per account / month
    gross_margin=0.78,
    monthly_churn=0.045,          # 4.5%/month logo churn
    # Fundraising
    founder_shares=10_000_000,
    seed=dict(investment=1_500_000.0, pre_money=6_000_000.0, pool=0.10),
    series_a=dict(investment=6_000_000.0, pre_money=24_000_000.0, pool=0.12),
    exit_values=[15_000_000.0, 60_000_000.0],
    # Pricing / break-even (fixed costs per month, excl. variable cost)
    fixed_costs=95_000.0,
    price=49.0,
)


def money(x: float) -> str:
    if math.isinf(x):
        return "inf"
    sign = "-" if x < 0 else ""
    return f"{sign}${abs(x):,.0f}"


def months(x: float) -> str:
    return "beyond horizon" if math.isinf(x) else f"{x:.1f} months"


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--cash", type=float, default=EXAMPLE["cash"])
    p.add_argument("--revenue", type=float, default=EXAMPLE["monthly_revenue"])
    p.add_argument("--expenses", type=float, default=EXAMPLE["monthly_expenses"])
    p.add_argument("--revenue-growth", type=float, default=EXAMPLE["revenue_growth"],
                   help="monthly revenue growth as a fraction, e.g. 0.08")
    p.add_argument("--expense-growth", type=float, default=EXAMPLE["expense_growth"],
                   help="monthly expense growth as a fraction, e.g. 0.02")
    p.add_argument("--out", default=os.path.join(
        os.path.dirname(os.path.abspath(__file__)), "results", "founder_dashboard.csv"))
    args = p.parse_args(argv)
    ex = EXAMPLE
    csv_rows: list[tuple[str, str, str, str]] = []  # section, metric, value, note

    def record(section: str, metric: str, value: str, note: str = "") -> None:
        csv_rows.append((section, metric, value, note))

    print("=" * 72)
    print("FOUNDER FINANCE LAB — founder dashboard")
    print("ILLUSTRATIVE example company; invented inputs, not financial advice.")
    print("=" * 72)

    # --- 1. Runway & burn --------------------------------------------------
    print("\n1) RUNWAY & BURN")
    print(f"   Cash {money(args.cash)} | revenue {money(args.revenue)}/mo "
          f"(+{args.revenue_growth:.0%}/mo base) | expenses "
          f"{money(args.expenses)}/mo (+{args.expense_growth:.0%}/mo base)")
    scenarios = runway.make_scenarios(
        args.revenue, args.expenses, args.revenue_growth, args.expense_growth)
    for scenario in scenarios:
        result = runway.simulate_runway(args.cash, scenario)
        zero = runway.cash_zero_date(ex["start"], result.runway_months)
        zero_str = zero.isoformat() if zero else "—"
        print(f"   {scenario.name:>4}: net burn now {money(result.first_month_net_burn)}/mo"
              f" | runway {months(result.runway_months)} | cash-zero {zero_str}")
        record("runway", f"{scenario.name}_runway_months",
               "inf" if math.isinf(result.runway_months) else f"{result.runway_months:.2f}",
               f"cash-zero {zero_str}")
        record("runway", f"{scenario.name}_net_burn_now",
               f"{result.first_month_net_burn:.0f}")
    base = scenarios[1]
    needed_18 = runway.cash_needed_for_runway(base, 18)
    print(f"   Cash needed for 18 months (base): {money(needed_18)} "
          f"-> raise at least {money(max(0.0, needed_18 - args.cash))} more")
    record("runway", "cash_needed_18mo_base", f"{needed_18:.0f}")

    # --- 2. Unit economics --------------------------------------------------
    ue = unit_economics.analyse(
        ex["sm_spend"], ex["new_customers"], ex["arpa"],
        ex["gross_margin"], ex["monthly_churn"])
    print("\n2) UNIT ECONOMICS (illustrative SaaS inputs)")
    print(f"   CAC {money(ue.cac)} | ARPA {money(ue.arpa_monthly)}/mo | "
          f"gross margin {ue.gross_margin_frac:.0%} | churn {ue.monthly_churn:.1%}/mo")
    print(f"   LTV (churn-adjusted) {money(ue.ltv)} | LTV:CAC {ue.ltv_to_cac:.2f}x | "
          f"payback {ue.payback_months:.1f} months | "
          f"expected lifetime {ue.expected_lifetime_months:.1f} months")
    print(f"   Verdict: {ue.verdict}")
    record("unit_economics", "cac", f"{ue.cac:.2f}")
    record("unit_economics", "ltv", f"{ue.ltv:.2f}", "churn-adjusted, undiscounted")
    record("unit_economics", "ltv_to_cac", f"{ue.ltv_to_cac:.3f}")
    record("unit_economics", "payback_months", f"{ue.payback_months:.2f}")
    record("unit_economics", "verdict", ue.verdict)

    # --- 3. Fundraising & dilution ------------------------------------------
    rounds = [
        fundraising.Round("seed", ex["seed"]["investment"],
                          ex["seed"]["pre_money"], ex["seed"]["pool"]),
        fundraising.Round("series_a", ex["series_a"]["investment"],
                          ex["series_a"]["pre_money"], ex["series_a"]["pool"]),
    ]
    table, outcomes = fundraising.apply_rounds(ex["founder_shares"], rounds)
    print("\n3) FUNDRAISING & DILUTION (option pool created in the pre-money)")
    for outcome in outcomes:
        rnd = outcome.round
        own = outcome.ownership_after
        print(f"   {rnd.name}: raise {money(rnd.investment)} at "
              f"{money(rnd.pre_money)} pre / {money(rnd.post_money)} post, "
              f"pool target {rnd.option_pool_target:.0%}")
        print(f"      price/share ${outcome.price_per_share:.4f} | "
              f"new investor shares {outcome.new_investor_shares:,.0f} | "
              f"new pool shares {outcome.new_pool_shares:,.0f}")
        print("      ownership: " + ", ".join(
            f"{h} {v:.1%}" for h, v in own.items()))
        record("dilution", f"founders_pct_after_{rnd.name}",
               f"{own['founders'] * 100:.2f}", "percent, fully diluted")
        record("dilution", f"{rnd.name}_price_per_share",
               f"{outcome.price_per_share:.4f}")

    # Exit waterfall: common = founder shares (unissued pool excluded).
    series = [
        fundraising.PreferredSeries("seed", ex["seed"]["investment"],
                                    table.shares["seed"]),
        fundraising.PreferredSeries("series_a", ex["series_a"]["investment"],
                                    table.shares["series_a"]),
    ]
    for exit_value in ex["exit_values"]:
        wf = fundraising.exit_waterfall(
            exit_value, table.shares["founders"], series)
        print(f"   Exit at {money(exit_value)} (1x non-participating):")
        for holder, amount in wf.payouts.items():
            tag = ""
            if holder in wf.converted:
                tag = " [converted]" if wf.converted[holder] else " [took preference]"
            print(f"      {holder}: {money(amount)} "
                  f"({amount / exit_value:.1%} of exit){tag}")
            record("waterfall", f"exit_{exit_value:.0f}_{holder}",
                   f"{amount:.0f}", tag.strip(" []"))

    # --- 4. Pricing break-even ----------------------------------------------
    variable_cost = ex["price"] * (1 - ex["gross_margin"])
    be = pricing.break_even(ex["fixed_costs"], ex["price"], variable_cost)
    current_customers = args.revenue / ex["arpa"]
    print("\n4) PRICING BREAK-EVEN")
    print(f"   Price {money(ex['price'])}/mo | variable cost "
          f"{money(variable_cost)}/customer-mo | contribution "
          f"{money(be.unit_contribution)} ({pricing.contribution_margin_ratio(ex['price'], variable_cost):.0%})")
    print(f"   Fixed costs {money(ex['fixed_costs'])}/mo -> break-even "
          f"{be.units:,} customers ({money(be.revenue)}/mo revenue)")
    print(f"   Current ~{current_customers:,.0f} customers "
          f"(revenue/ARPA) | margin of safety "
          f"{pricing.margin_of_safety(current_customers, be.units):.1%}")
    record("break_even", "break_even_customers", str(be.units))
    record("break_even", "break_even_revenue_monthly", f"{be.revenue:.0f}")
    print("   Sensitivity — break-even customers by price (variable cost held):")
    for row in pricing.sensitivity_table(
            ex["fixed_costs"], [39.0, 49.0, 59.0, 79.0], [variable_cost]):
        print(f"      price {money(row['price'])}: "
              f"{row['break_even_units']:,} customers")
        record("break_even", f"be_customers_at_price_{row['price']:.0f}",
               str(row["break_even_units"]))

    # --- CSV export -----------------------------------------------------------
    os.makedirs(os.path.dirname(args.out), exist_ok=True)
    with open(args.out, "w", newline="") as fh:
        writer = csv.writer(fh)
        writer.writerow(["section", "metric", "value", "note"])
        writer.writerows(csv_rows)
    shown = os.path.relpath(args.out, os.path.dirname(os.path.abspath(__file__)))
    print(f"\nCSV export written: {shown} ({len(csv_rows)} metrics)")
    print("Reminder: illustrative inputs, planning arithmetic — not financial advice.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
