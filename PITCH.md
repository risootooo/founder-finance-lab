# Pitch — Founder Finance Lab

## The problem

Every founder rebuilds the same five calculations in a spreadsheet —
runway, LTV:CAC, dilution with the option-pool shuffle, exit waterfall,
break-even — usually the night before a board meeting or a term-sheet
call, and usually with at least one silent error. The two classic ones:
creating the option pool *after* the money (founders think they own 72%,
they own 70%) and modelling each investor's exit preference independently
(they interact — when one series takes its preference, another's
conversion value changes). Spreadsheet templates for this circulate
widely but are rarely tested; a formula error looks exactly like a
correct answer.

## The product

A tested, zero-dependency Python toolkit (plus CSV export for the
spreadsheet-inclined) that does those five calculations correctly and
states its assumptions in plain language:

- Bear/base/bull runway with cash-zero date and "raise at least $X for
  18 months" — the number founders actually need before a fundraise.
- Churn-adjusted LTV:CAC and payback with honest edge cases (zero churn
  doesn't silently produce a fantasy LTV; negative margin says so).
- Dilution across rounds with pool shuffle/top-up, and a 1x
  non-participating waterfall that resolves preference-vs-conversion
  per series, correctly, including the interaction between series.
- Break-even customers and price sensitivity ("at $59 you need 1,971
  customers, not 2,486").

42 tests pin the arithmetic, including invariants like "waterfall payouts
always sum to the exit value."

## Who pays

- **Founders** (pre-seed to Series A) who want board-ready numbers
  without hiring a CFO: one-time digital-product purchase.
- **Accelerators and founder communities** licensing it for a cohort, so
  every team in the batch models runway and dilution the same correct way.
- **Fractional CFOs / finance consultants** who reuse it across clients
  instead of rebuilding (and re-debugging) a model each engagement.

## Pricing idea (digital product)

- **$49** — toolkit + CSV dashboard + worked examples (one-time).
- **$149 Pro** — adds scenario packs (hiring-plan burn steps, cohort
  retention curves, participating-preference and SAFE-conversion
  modules) and updates for a year.
- **$999 / cohort** — accelerator licence with a 60-minute walkthrough
  session for the batch.

These are proposed prices for a productised version; this repository is
the open-source core and makes no revenue or traction claims.

## Why this wins / honest limits

Templates are free and everywhere; *tested* arithmetic with stated
assumptions is not. The wedge is correctness on the two calculations
founders reliably get wrong (pool shuffle, waterfall interaction),
delivered in one command with a spreadsheet export. Limits, stated
plainly: constant growth rates, simplified term sheet (no participating
preference, dividends, debt, or taxes yet), and it is planning
arithmetic — not financial or legal advice. The Pro roadmap above is
exactly the list of simplifications to remove first.
