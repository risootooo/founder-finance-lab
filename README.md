# Founder Finance Lab

A founder finance toolkit in pure Python (standard library only, zero
dependencies): runway & burn, SaaS unit economics, fundraising dilution
with the option-pool shuffle, exit waterfalls, and pricing break-even —
the five calculations every founder ends up rebuilding in a spreadsheet,
done once, tested, and honest about their assumptions.

## Run it (one command)

```bash
python3 run.py
```

That runs a clearly-labelled **illustrative** example company end-to-end,
prints the founder dashboard below, and writes a CSV export
(`results/founder_dashboard.csv`, 28 metrics) you can open in a
spreadsheet. Override the headline inputs with your own numbers:

```bash
python3 run.py --cash 500000 --revenue 30000 --expenses 90000 \
    --revenue-growth 0.06 --expense-growth 0.02
```

(With overrides the CSV export contains your numbers instead of the
example's.)

## Verified example output

Produced by actually running `python3 run.py` on the illustrative inputs
in `run.py` (fictional company: $850k cash, $42k/mo revenue growing
8%/mo base case, $118k/mo expenses growing 2%/mo; SaaS inputs ARPA
$49/mo, 78% gross margin, 4.5%/mo churn, $300 CAC). Full output committed
at [`results/example_output.txt`](results/example_output.txt):

```
1) RUNWAY & BURN
   bear: net burn now $76,000/mo | runway 10.0 months | cash-zero 2027-10-23
   base: net burn now $76,000/mo | runway 13.5 months | cash-zero 2028-02-09
   bull: net burn now $76,000/mo | runway beyond horizon | cash-zero —
   Cash needed for 18 months (base): $953,743 -> raise at least $103,743 more

2) UNIT ECONOMICS (illustrative SaaS inputs)
   CAC $300 | ARPA $49/mo | gross margin 78% | churn 4.5%/mo
   LTV (churn-adjusted) $849 | LTV:CAC 2.83x | payback 7.8 months | expected lifetime 22.2 months
   Verdict: MARGINAL: LTV:CAC below the 3x rule of thumb

3) FUNDRAISING & DILUTION (option pool created in the pre-money)
   seed: raise $1,500,000 at $6,000,000 pre / $7,500,000 post, pool target 10%
      ownership: founders 70.0%, option_pool 10.0%, seed 20.0%
   series_a: raise $6,000,000 at $24,000,000 pre / $30,000,000 post, pool target 12%
      ownership: founders 52.9%, option_pool 12.0%, seed 15.1%, series_a 20.0%
   Exit at $15,000,000 (1x non-participating):
      seed: $2,000,000 (13.3% of exit) [converted]
      series_a: $6,000,000 (40.0% of exit) [took preference]
      common (founders & team): $7,000,000 (46.7% of exit)
   Exit at $60,000,000 (1x non-participating):
      seed: $10,303,030 (17.2% of exit) [converted]
      series_a: $13,636,364 (22.7% of exit) [converted]
      common (founders & team): $36,060,606 (60.1% of exit)

4) PRICING BREAK-EVEN
   Price $49/mo | variable cost $11/customer-mo | contribution $38 (78%)
   Fixed costs $95,000/mo -> break-even 2,486 customers ($121,814/mo revenue)
   Current ~857 customers (revenue/ARPA) | margin of safety -190.0%
   Sensitivity — break-even customers by price (variable cost held):
      price $39: 3,367 customers
      price $49: 2,486 customers
      price $59: 1,971 customers
      price $79: 1,393 customers
```

Two results worth noticing, because founders get both wrong in
spreadsheets:

- **The option-pool shuffle.** The seed investor gets exactly 20.0%
  ($1.5m / $7.5m post) even though a 10% pool is created — because the
  pool comes out of the pre-money, founders land at 70.0%, not 72%.
- **The waterfall interaction at a $15m exit.** Series A takes its $6m
  preference, but seed *converts*: once Series A is out of the pro-rata
  pool, seed's converted share is worth $2.0m, more than its $1.5m
  preference. Series don't decide independently.

## What's inside

| Module | What it does |
|---|---|
| `src/founder_finance/runway.py` | Monthly cash simulation under bear/base/bull growth, fractional runway, cash-zero date, cash needed for a target runway |
| `src/founder_finance/unit_economics.py` | CAC, gross margin, churn-adjusted LTV (incl. zero-churn and finite-horizon handling), LTV:CAC, payback, NRR |
| `src/founder_finance/fundraising.py` | Priced rounds with pool shuffle/top-up, cap table, 1x non-participating exit waterfall resolved per series |
| `src/founder_finance/pricing.py` | Contribution margin, break-even units/customers, target-profit volume, margin of safety, price/cost sensitivity table |

## Tests

```bash
python3 -m pytest -q   # 42 tests
```

Covers runway interpolation, cash-generative (infinite runway) cases,
zero-churn/negative-margin LTV, pool-shuffle arithmetic, waterfall
preference-vs-conversion at small/mid/large exits (payouts always sum to
the exit value), and break-even rounding/never-breaks-even cases.

## Honest limitations

- **Illustrative inputs.** The example company is fictional; its numbers
  demonstrate the arithmetic, nothing more. No traction, revenue, or
  customer claims are made for this tool.
- **Constant growth rates.** Runway assumes revenue/expenses compound at
  fixed monthly rates. Real burn is lumpy (hiring steps, annual bills,
  receivables timing) — treat the cash-zero date as a planning marker,
  not a prediction.
- **Simplified term sheet.** Waterfall models 1x (configurable)
  non-participating preference, pari passu if the exit can't cover all
  preferences, no participating preference, accrued dividends, debt,
  taxes, or fees. Unissued option-pool shares are excluded from exit
  payouts (nobody holds them), which is why exit percentages differ from
  fully-diluted ownership percentages.
- **Rules of thumb are labelled as such.** LTV:CAC ≥ 3x and payback
  ≤ 12 months are conventions, not laws.
- **Not financial, legal, or investment advice.** This is planning
  arithmetic on assumptions you supply. Fundraising documents need a
  lawyer; runway decisions need your actual bank balance.

## Licence

MIT — see [LICENSE](LICENSE).
