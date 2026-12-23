"""Fundraising, dilution, the option-pool shuffle, and exit waterfalls.

Round mechanics
---------------
A round is defined by the amount invested, the pre-money valuation, and the
option pool as a target percentage of the *post-money* fully diluted share
count. The pool is created (or topped up) inside the pre-money — the famous
"option pool shuffle" — so existing holders, not the new investor, bear
the pool's dilution::

    post_money        = pre_money + investment
    investor fraction = investment / post_money
    pool fraction     = target pool % of post-money fully diluted shares
    existing non-pool fraction = 1 - investor fraction - pool fraction

(The existing pool counts toward the target pool fraction; only the
top-up is newly created.)

If the existing pool already exceeds the target after the round, no new
pool shares are created and the pool simply dilutes like everyone else.

Exit waterfall
--------------
Each preferred series holds a 1x (configurable multiple) *non-participating*
liquidation preference: at exit it takes the greater of its preference or
its pro-rata share on conversion to common. Series choose simultaneously;
this module resolves the choices iteratively (a series switches to its
preference whenever doing so pays it more, given the others' current
choices, until no series wants to switch). If the exit value cannot cover
all preferences being taken, preference holders share it pro-rata (pari
passu — real documents may specify seniority instead). Common holders
(founders, employees, issued options) split what remains pro-rata.

Simplifications, stated plainly: no participating preference, no accrued
dividends, no debt, no taxes/fees, unissued pool shares are treated as
common for ownership % but excluded from exit payouts (they are not held
by anyone). This is arithmetic for planning, not legal or financial advice.
"""

from __future__ import annotations

from dataclasses import dataclass, field

__all__ = [
    "Round",
    "RoundOutcome",
    "CapTable",
    "apply_rounds",
    "PreferredSeries",
    "WaterfallResult",
    "exit_waterfall",
]


@dataclass(frozen=True)
class Round:
    name: str
    investment: float
    pre_money: float
    option_pool_target: float = 0.0  # fraction of post-money fully diluted

    def __post_init__(self) -> None:
        if self.investment <= 0:
            raise ValueError("investment must be positive")
        if self.pre_money <= 0:
            raise ValueError("pre_money must be positive")
        if not 0 <= self.option_pool_target < 1:
            raise ValueError("option_pool_target must be a fraction in [0, 1)")

    @property
    def post_money(self) -> float:
        return self.pre_money + self.investment

    @property
    def investor_fraction(self) -> float:
        return self.investment / self.post_money


@dataclass(frozen=True)
class RoundOutcome:
    round: Round
    price_per_share: float
    new_investor_shares: float
    new_pool_shares: float
    total_shares_after: float
    ownership_after: dict[str, float]  # holder -> fraction of fully diluted


@dataclass
class CapTable:
    """Share counts by holder. ``option_pool`` is unissued pool shares."""

    shares: dict[str, float] = field(default_factory=dict)

    @property
    def total_shares(self) -> float:
        return sum(self.shares.values())

    def ownership(self) -> dict[str, float]:
        total = self.total_shares
        if total <= 0:
            raise ValueError("cap table has no shares")
        return {holder: count / total for holder, count in self.shares.items()}


def apply_rounds(
    founder_shares: float, rounds: list[Round]
) -> tuple[CapTable, list[RoundOutcome]]:
    """Apply priced rounds in order starting from founder-only ownership."""
    if founder_shares <= 0:
        raise ValueError("founder_shares must be positive")
    table = CapTable({"founders": float(founder_shares)})
    outcomes: list[RoundOutcome] = []

    for rnd in rounds:
        existing_total = table.total_shares
        existing_pool = table.shares.get("option_pool", 0.0)
        investor_frac = rnd.investor_fraction
        pool_frac = rnd.option_pool_target

        if investor_frac + pool_frac >= 1:
            raise ValueError(
                f"{rnd.name}: investor fraction + pool target must be < 100%"
            )

        # Pool shuffle: existing *non-pool* shares end up as
        # (1 - investor - pool) of the post-round total (the existing pool
        # counts toward the target), provided that creates a non-negative
        # number of new pool shares.
        existing_non_pool = existing_total - existing_pool
        total_after = existing_non_pool / (1 - investor_frac - pool_frac)
        new_pool = pool_frac * total_after - existing_pool
        if new_pool < 0:
            # Pool already above target: create none, it dilutes normally.
            total_after = existing_total / (1 - investor_frac)
            new_pool = 0.0
        new_investor = investor_frac * total_after
        price = rnd.post_money / total_after

        if new_pool > 0:
            table.shares["option_pool"] = existing_pool + new_pool
        table.shares[rnd.name] = table.shares.get(rnd.name, 0.0) + new_investor

        outcomes.append(
            RoundOutcome(
                round=rnd,
                price_per_share=price,
                new_investor_shares=new_investor,
                new_pool_shares=new_pool,
                total_shares_after=table.total_shares,
                ownership_after=table.ownership(),
            )
        )
    return table, outcomes


@dataclass(frozen=True)
class PreferredSeries:
    name: str
    investment: float
    shares: float
    multiple: float = 1.0  # liquidation preference multiple

    def __post_init__(self) -> None:
        if self.investment < 0 or self.shares < 0:
            raise ValueError("investment and shares cannot be negative")
        if self.multiple < 0:
            raise ValueError("multiple cannot be negative")

    @property
    def preference(self) -> float:
        return self.multiple * self.investment


@dataclass(frozen=True)
class WaterfallResult:
    exit_value: float
    payouts: dict[str, float]  # holder/series name -> amount
    converted: dict[str, bool]  # series name -> True if it converted

    @property
    def total_paid(self) -> float:
        return sum(self.payouts.values())


def _payouts_for_choices(
    exit_value: float,
    common_shares: float,
    series: list[PreferredSeries],
    taking_preference: list[bool],
) -> list[float]:
    """Payout per series (plus common last) given each series' choice."""
    pref_claims = [
        s.preference if taking else 0.0
        for s, taking in zip(series, taking_preference)
    ]
    total_pref = sum(pref_claims)
    payouts = [0.0] * len(series)

    if total_pref >= exit_value:
        # Preferences alone exhaust the exit: pari passu pro-rata, common 0.
        if total_pref > 0:
            payouts = [
                exit_value * claim / total_pref if taking else 0.0
                for claim, taking in zip(pref_claims, taking_preference)
            ]
        return payouts + [0.0]

    for i, taking in enumerate(taking_preference):
        if taking:
            payouts[i] = pref_claims[i]
    remainder = exit_value - total_pref
    converting_shares = sum(
        s.shares for s, taking in zip(series, taking_preference) if not taking
    )
    denominator = common_shares + converting_shares
    common_payout = 0.0
    if denominator > 0:
        for i, (s, taking) in enumerate(zip(series, taking_preference)):
            if not taking:
                payouts[i] = remainder * s.shares / denominator
        common_payout = remainder * common_shares / denominator
    elif remainder > 0 and series:
        # No common and nobody converting: leftover goes to preference
        # holders pro-rata so payouts still sum to the exit value.
        for i, taking in enumerate(taking_preference):
            if taking and total_pref > 0:
                payouts[i] += remainder * pref_claims[i] / total_pref
    return payouts + [common_payout]


def exit_waterfall(
    exit_value: float,
    common_shares: float,
    series: list[PreferredSeries],
    common_name: str = "common (founders & team)",
) -> WaterfallResult:
    """1x non-participating preference vs conversion, resolved per series."""
    if exit_value < 0:
        raise ValueError("exit_value cannot be negative")
    if common_shares < 0:
        raise ValueError("common_shares cannot be negative")

    # Start from "everyone converts"; switch any series that gains by
    # taking its preference, repeat until stable. Each switch strictly
    # increases that series' payout, and there are finitely many
    # combinations, so this terminates.
    taking = [False] * len(series)
    for _ in range(100):
        current = _payouts_for_choices(exit_value, common_shares, series, taking)
        switched = False
        for i in range(len(series)):
            if taking[i]:
                continue
            trial = taking.copy()
            trial[i] = True
            trial_payouts = _payouts_for_choices(
                exit_value, common_shares, series, trial
            )
            if trial_payouts[i] > current[i] + 1e-9:
                taking = trial
                switched = True
                break
        if not switched:
            break

    final = _payouts_for_choices(exit_value, common_shares, series, taking)
    payouts = {s.name: final[i] for i, s in enumerate(series)}
    payouts[common_name] = final[-1]
    converted = {s.name: not taking[i] for i, s in enumerate(series)}
    return WaterfallResult(exit_value, payouts, converted)
