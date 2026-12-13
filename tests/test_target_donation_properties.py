"""Properties of target donation inversion without PolicyEngine simulations."""

from unittest.mock import patch

import numpy as np
import pandas as pd
import pytest
from hypothesis import given
from hypothesis import strategies as st
from pandas.testing import assert_frame_equal

from givecalc.calculations import donations

BASELINE = 10_000
BASELINE_TAX = 1_000


def solve(gifts, reductions, *targets, baseline=BASELINE, model=None):
    """Encode a reduction curve as taxes and evaluate it at any gift."""
    gifts = np.asarray(gifts, dtype=float)
    reductions = np.asarray(reductions, dtype=float)
    df = pd.DataFrame(
        {
            "charitable_cash_donations": gifts,
            "income_tax_after_donations": BASELINE_TAX - gifts + reductions,
        }
    )
    original = df.copy(deep=True)
    known = np.isfinite(reductions)
    if model is None:

        def model(gift):
            return np.interp(gift, gifts[known], reductions[known])

    def point_metrics(situation, gift):
        return {"baseline_net_income": [baseline + gift - model(gift)]}

    with patch.object(donations, "calculate_donation_metrics", point_metrics):
        results = [
            donations.calculate_target_donation(
                {},
                df,
                {
                    "baseline_net_income": baseline,
                    "baseline_income_tax": BASELINE_TAX,
                },
                amount,
                is_percentage=percentage,
            )
            for amount, percentage in targets
        ]
    assert_frame_equal(df, original)
    return results


@st.composite
def increasing_curves(draw):
    intervals = draw(
        st.lists(
            st.tuples(st.integers(1, 500), st.integers(1, 500)),
            min_size=1,
            max_size=12,
        )
    )
    gift_steps, reduction_steps = zip(*intervals)
    return np.cumsum((0, *gift_steps)), np.cumsum((0, *reduction_steps))


@given(
    increasing_curves(),
    st.integers(0, 100),
    st.integers(0, 100),
    st.integers(1, 100_000),
)
def test_increasing_curve_invariants(curve, first, second, baseline):
    gifts, reductions = curve
    percentages = sorted(
        step * int(reductions[-1]) / baseline for step in (first, second)
    )
    amounts = [pct / 100 * baseline for pct in percentages]
    low, high, by_percentage = solve(
        gifts,
        reductions,
        (amounts[0], False),
        (amounts[1], False),
        (percentages[1], True),
        baseline=baseline,
    )
    assert 0 <= low[0] <= high[0] <= gifts[-1]
    assert high == by_percentage
    # The synthetic point model is piecewise linear, so it has no grid error.
    for result, amount in zip((low, high), amounts):
        gift, net_income, actual, percentage = result
        assert net_income == pytest.approx(baseline - amount, abs=1e-8)
        assert actual == pytest.approx(amount, abs=1e-8)
        assert percentage == actual / baseline * 100


@given(
    increasing_curves(),
    st.integers(-10_000, 10_000),
    st.sampled_from([-2, 0, 0.25, 1, 1.25, 10]),
)
def test_unreachable_exactly_beyond_one_dollar_or_nonpositive_baseline(
    curve, baseline, excess
):
    gifts, reductions = curve
    [result] = solve(
        gifts,
        reductions,
        (float(reductions[-1]) + excess, False),
        baseline=baseline,
    )
    assert (result is None) == (baseline <= 0 or excess > 1)


@given(st.integers(1, 100))
def test_uses_first_crossing_on_declining_stretch(scale):
    gifts = np.array([0, 10, 20, 30]) * scale
    reductions = np.array([0, 8, 4, 12]) * scale
    targets = [amount * scale for amount in (3, 5, 7)]
    results = solve(gifts, reductions, *((t, False) for t in targets))
    for result, target in zip(results, targets):
        assert result[0] == pytest.approx(target / 0.8)
        assert result[2] == pytest.approx(target)


@pytest.mark.parametrize(
    "gifts,reductions,target,expected",
    [
        ([0, 10, 20, 30], [0, 5, 5, 10], 5, (10, 5)),
        ([0, 10, 20], [0, 5, 5], 5, (10, 5)),
        ([0, 10, 20], [0, 10, 5], 11, (10, 10)),
        ([0, 10, 20], [0, 5, np.nan], 5.5, (10, 5)),
        ([0, 10, 20], [0, np.nan, 10], 5, (10, 5)),
        ([0, 10, 20], [0, -5, 10], -2, (0, 0)),
        ([0], [0], 0, (0, 0)),
        ([0], [0], 0.5, (0, 0)),
        ([0], [0], 1.25, None),
    ],
    ids=[
        "flat",
        "flat-maximum",
        "within-one-dollar-of-interior-maximum",
        "trailing-nan",
        "interior-nan",
        "negative-target",
        "one-row-exact",
        "one-row-within-tolerance",
        "one-row-unreachable",
    ],
)
def test_curve_edges(gifts, reductions, target, expected):
    [result] = solve(gifts, reductions, (target, False))
    if expected is None:
        assert result is None
    else:
        assert (result[0], result[2]) == pytest.approx(expected)


def test_curve_without_finite_samples_returns_none():
    assert solve([0], [np.nan], (1, False), model=lambda gift: 0) == [None]


def test_one_nonzero_sample_uses_the_no_gift_baseline():
    [result] = solve([10], [5], (3, False), model=lambda gift: gift / 2)
    assert (result[0], result[2]) == pytest.approx((6, 3))


@pytest.mark.parametrize("target", [15, 19])
def test_refines_first_crossing_of_a_jump(target):
    def reduction(gift):
        return gift if gift < 15 else gift + 20

    [result] = solve(
        [0, 10, 20], [0, 10, 40], (target, False), model=reduction
    )
    gift, _, actual, _ = result
    assert 15 <= gift <= 15.01
    assert actual == pytest.approx(35, abs=0.01)


def test_refining_an_increasing_curve_preserves_target_order():
    def reduction(gift):
        return gift - 0.08 * gift * (1 - gift / 100)

    low, high = solve(
        [0, 100], [0, 100], (85, False), (86, False), model=reduction
    )
    assert low[0] <= high[0]
    assert low[2] == pytest.approx(85, abs=0.02)
    assert high[2] == pytest.approx(86, abs=0.02)
