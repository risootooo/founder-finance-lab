import pytest

from founder_finance.fundraising import (
    PreferredSeries,
    Round,
    apply_rounds,
    exit_waterfall,
)


def test_simple_round_no_pool():
    table, outcomes = apply_rounds(10_000_000, [Round("seed", 1_500_000, 6_000_000)])
    own = table.ownership()
    assert own["seed"] == pytest.approx(0.20)  # 1.5 / 7.5 post-money
    assert own["founders"] == pytest.approx(0.80)
    assert outcomes[0].price_per_share == pytest.approx(0.60)
    assert outcomes[0].new_investor_shares == pytest.approx(2_500_000)


def test_option_pool_shuffle_founders_bear_it():
    # 10% pool created in the pre-money: investor still gets exactly 20%,
    # founders drop to 70%, not 72% (which is what post-money pool math gives).
    table, outcomes = apply_rounds(
        10_000_000, [Round("seed", 1_500_000, 6_000_000, option_pool_target=0.10)]
    )
    own = table.ownership()
    assert own["seed"] == pytest.approx(0.20)
    assert own["option_pool"] == pytest.approx(0.10)
    assert own["founders"] == pytest.approx(0.70)
    assert outcomes[0].price_per_share == pytest.approx(0.525)


def test_two_rounds_ownership_sums_and_founders_dilute():
    rounds = [
        Round("seed", 1_500_000, 6_000_000, option_pool_target=0.10),
        Round("series_a", 6_000_000, 24_000_000, option_pool_target=0.12),
    ]
    table, outcomes = apply_rounds(10_000_000, rounds)
    for outcome in outcomes:
        assert sum(outcome.ownership_after.values()) == pytest.approx(1.0)
    founders = [o.ownership_after["founders"] for o in outcomes]
    assert founders[0] == pytest.approx(0.70)
    assert founders[1] < founders[0]
    # Series A investor: 6/30 = 20% of post-money fully diluted.
    assert outcomes[1].ownership_after["series_a"] == pytest.approx(0.20)
    assert outcomes[1].ownership_after["option_pool"] == pytest.approx(0.12)


def test_pool_above_target_creates_no_new_pool_shares():
    rounds = [
        Round("seed", 1_000_000, 4_000_000, option_pool_target=0.20),
        Round("series_a", 2_000_000, 18_000_000, option_pool_target=0.10),
    ]
    _, outcomes = apply_rounds(10_000_000, rounds)
    assert outcomes[1].new_pool_shares == 0.0
    assert sum(outcomes[1].ownership_after.values()) == pytest.approx(1.0)


def test_impossible_round_raises():
    # Investor would take 90% and pool another 20%: over 100%.
    with pytest.raises(ValueError):
        apply_rounds(10_000_000, [Round("seed", 9_000_000, 1_000_000, 0.20)])


# --- Exit waterfall ---------------------------------------------------------
# Common 8m shares; Series A invested $5m for 2m shares (20% if converted).
SERIES_A = PreferredSeries("series_a", investment=5_000_000, shares=2_000_000)


def test_waterfall_small_exit_preference_takes_all():
    wf = exit_waterfall(4_000_000, 8_000_000, [SERIES_A])
    assert wf.payouts["series_a"] == pytest.approx(4_000_000)
    assert wf.payouts["common (founders & team)"] == pytest.approx(0.0)
    assert wf.converted["series_a"] is False


def test_waterfall_mid_exit_preference_beats_conversion():
    # Conversion would pay 20% of $10m = $2m < $5m preference.
    wf = exit_waterfall(10_000_000, 8_000_000, [SERIES_A])
    assert wf.payouts["series_a"] == pytest.approx(5_000_000)
    assert wf.payouts["common (founders & team)"] == pytest.approx(5_000_000)
    assert wf.converted["series_a"] is False


def test_waterfall_large_exit_converts():
    # Conversion pays 20% of $100m = $20m > $5m preference.
    wf = exit_waterfall(100_000_000, 8_000_000, [SERIES_A])
    assert wf.payouts["series_a"] == pytest.approx(20_000_000)
    assert wf.payouts["common (founders & team)"] == pytest.approx(80_000_000)
    assert wf.converted["series_a"] is True


def test_waterfall_pari_passu_when_exit_below_total_preference():
    seed = PreferredSeries("seed", investment=2_000_000, shares=1_000_000)
    a = PreferredSeries("series_a", investment=2_000_000, shares=1_000_000)
    wf = exit_waterfall(3_000_000, 8_000_000, [seed, a])
    assert wf.payouts["seed"] == pytest.approx(1_500_000)
    assert wf.payouts["series_a"] == pytest.approx(1_500_000)
    assert wf.payouts["common (founders & team)"] == pytest.approx(0.0)


def test_waterfall_multiple():
    two_x = PreferredSeries("series_a", 5_000_000, 2_000_000, multiple=2.0)
    wf = exit_waterfall(30_000_000, 8_000_000, [two_x])
    # 2x preference = $10m beats 20% conversion = $6m.
    assert wf.payouts["series_a"] == pytest.approx(10_000_000)


def test_waterfall_payouts_always_sum_to_exit():
    seed = PreferredSeries("seed", 1_500_000, 2_857_143)
    a = PreferredSeries("series_a", 6_000_000, 3_571_429)
    for exit_value in [0, 1_000_000, 7_500_000, 15_000_000, 60_000_000, 500_000_000]:
        wf = exit_waterfall(exit_value, 10_000_000, [seed, a])
        assert wf.total_paid == pytest.approx(exit_value)
        assert all(amount >= 0 for amount in wf.payouts.values())
