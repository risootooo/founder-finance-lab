import math

import pytest

from founder_finance.unit_economics import (
    analyse,
    cac,
    expected_lifetime_months,
    gross_margin,
    ltv,
    ltv_finite_horizon,
    net_revenue_retention,
    payback_months,
)


def test_cac():
    assert cac(54_000, 180) == pytest.approx(300.0)
    with pytest.raises(ValueError):
        cac(54_000, 0)


def test_gross_margin_including_negative():
    assert gross_margin(100, 22) == pytest.approx(0.78)
    assert gross_margin(100, 130) == pytest.approx(-0.30)  # sold below cost


def test_ltv_formula():
    # 49 * 0.78 / 0.045 = 849.333...
    assert ltv(49, 0.78, 0.045) == pytest.approx(849.333, abs=0.001)


def test_ltv_zero_churn_is_infinite_without_discount():
    assert math.isinf(ltv(49, 0.78, 0.0))


def test_ltv_zero_churn_finite_with_discount():
    # Contribution 38.22 / 1% monthly discount = 3822.
    assert ltv(49, 0.78, 0.0, monthly_discount_rate=0.01) == pytest.approx(3822.0)


def test_ltv_negative_margin_is_negative():
    assert ltv(49, -0.20, 0.05) < 0
    assert ltv(49, -0.20, 0.0) == -math.inf
    assert ltv(49, 0.0, 0.0) == 0.0


def test_ltv_finite_horizon_caps_zero_churn():
    # 12 months * 38.22 contribution, nobody churns.
    assert ltv_finite_horizon(49, 0.78, 0.0, 12) == pytest.approx(458.64)
    # Finite-horizon LTV is below the infinite-horizon value with churn.
    assert ltv_finite_horizon(49, 0.78, 0.045, 36) < ltv(49, 0.78, 0.045)


def test_expected_lifetime():
    assert expected_lifetime_months(0.05) == pytest.approx(20.0)
    assert math.isinf(expected_lifetime_months(0.0))
    with pytest.raises(ValueError):
        expected_lifetime_months(1.5)


def test_payback():
    assert payback_months(300, 49, 0.78) == pytest.approx(7.849, abs=0.001)
    assert math.isinf(payback_months(300, 49, 0.0))
    assert math.isinf(payback_months(300, 49, -0.1))  # never pays back


def test_net_revenue_retention():
    assert net_revenue_retention(100, 20, 5, 5) == pytest.approx(1.10)
    assert net_revenue_retention(100, 0, 0, 30) == pytest.approx(0.70)


def test_analyse_example_company():
    ue = analyse(54_000, 180, 49, 0.78, 0.045)
    assert ue.cac == pytest.approx(300.0)
    assert ue.ltv_to_cac == pytest.approx(2.831, abs=0.001)
    assert ue.payback_months == pytest.approx(7.85, abs=0.01)
    assert "MARGINAL" in ue.verdict  # below 3x rule of thumb


def test_verdicts():
    losing = analyse(100_000, 100, 10, 0.5, 0.10)  # CAC 1000, LTV 50
    assert "LOSING" in losing.verdict
    healthy = analyse(10_000, 100, 100, 0.8, 0.02)  # CAC 100, LTV 4000
    assert "HEALTHY" in healthy.verdict
