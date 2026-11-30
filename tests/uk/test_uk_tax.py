"""Tests for UK tax calculations."""

from datetime import date, timedelta
from math import ceil, floor

import numpy as np
import pandas as pd
import pytest
from policyengine_uk.system import system

from givecalc.uk.situation import create_uk_situation
from givecalc.uk.tax import (
    calculate_uk_donation_effects,
    calculate_uk_donation_metrics,
    create_uk_donation_dataframe,
)


class TestCalculateUKDonationMetrics:
    """Tests for calculate_uk_donation_metrics function."""

    def test_returns_dict(self):
        """Should return a dictionary."""
        situation = create_uk_situation(employment_income=50000)
        result = calculate_uk_donation_metrics(situation, 0)

        assert isinstance(result, dict)

    def test_returns_required_keys(self):
        """Should return required metric keys."""
        situation = create_uk_situation(employment_income=50000)
        result = calculate_uk_donation_metrics(situation, 0)

        assert "baseline_income_tax" in result
        assert "baseline_net_income" in result

    def test_zero_donation_returns_baseline(self):
        """Zero donation should return baseline tax."""
        situation = create_uk_situation(employment_income=50000)
        result = calculate_uk_donation_metrics(situation, 0)

        # Should have positive tax for £50k income
        assert result["baseline_income_tax"][0] > 0

    def test_donation_reduces_tax(self):
        """Donations should reduce tax liability."""
        situation = create_uk_situation(employment_income=60000)
        baseline = calculate_uk_donation_metrics(situation, 0)
        with_donation = calculate_uk_donation_metrics(situation, 5000)

        # Tax should be lower with donation
        assert (
            with_donation["baseline_income_tax"][0]
            < baseline["baseline_income_tax"][0]
        )


class TestCalculateUKDonationEffects:
    """Tests for calculate_uk_donation_effects function."""

    def test_returns_dataframe(self):
        """Should return a pandas DataFrame."""
        situation = create_uk_situation(employment_income=50000)
        result = calculate_uk_donation_effects(situation)

        assert isinstance(result, pd.DataFrame)

    def test_has_required_columns(self):
        """Should have required columns."""
        situation = create_uk_situation(employment_income=50000)
        df = calculate_uk_donation_effects(situation)

        required_columns = [
            "gift_aid",
            "income_tax",
            "income_tax_after_donations",
            "marginal_savings",
        ]
        for col in required_columns:
            assert col in df.columns

    def test_shape_matches_axes_count(self):
        """DataFrame should have 1001 rows (matching axes count)."""
        situation = create_uk_situation(employment_income=50000)
        df = calculate_uk_donation_effects(situation)

        assert len(df) == 1001

    def test_donation_range(self):
        """Donations should range from 0 to income."""
        income = 50000
        situation = create_uk_situation(employment_income=income)
        df = calculate_uk_donation_effects(situation)

        assert df["gift_aid"].iloc[0] == 0
        assert df["gift_aid"].iloc[-1] == income

    def test_marginal_savings_positive(self):
        """A higher-rate taxpayer saves 25p per £1 until the band extends."""
        situation = create_uk_situation(employment_income=80000)
        df = calculate_uk_donation_effects(situation)

        # Gifts up to £16,000 (the first 20% of the £0-£80,000 grid) keep
        # the donor in the higher-rate band.
        early = df["marginal_savings"].iloc[1:200]
        assert early.to_numpy() == pytest.approx(0.25, abs=0.01)

    def test_higher_rate_taxpayer_higher_savings(self):
        """Higher rate taxpayer should have higher marginal savings at low donations."""
        # Basic rate taxpayer (under ~£50k)
        basic_situation = create_uk_situation(employment_income=35000)
        basic_df = calculate_uk_donation_effects(basic_situation)

        # Higher rate taxpayer (over ~£50k)
        higher_situation = create_uk_situation(employment_income=80000)
        higher_df = calculate_uk_donation_effects(higher_situation)

        # Compare marginal savings at low donation amounts (first 10%)
        # This ensures we're comparing at points where both are still in
        # their respective tax bands (basic stays basic, higher stays higher)
        basic_early = basic_df["marginal_savings"].iloc[10:50].mean()
        higher_early = higher_df["marginal_savings"].iloc[10:50].mean()

        # Higher rate taxpayer should have higher marginal savings
        # Basic-rate donors get no relief (it goes to the charity);
        # higher-rate donors get 25p per £1.
        assert higher_early > basic_early


class TestCreateUKDonationDataframe:
    """Tests for create_uk_donation_dataframe function."""

    def test_creates_dataframe(self):
        """Should create a DataFrame."""
        donations = np.linspace(0, 50000, 101)
        taxes = 10000 - donations * 0.2
        df = create_uk_donation_dataframe(donations, taxes, "gift_aid")

        assert isinstance(df, pd.DataFrame)

    def test_correct_columns(self):
        """Should have correct columns."""
        donations = np.linspace(0, 50000, 101)
        taxes = 10000 - donations * 0.2
        df = create_uk_donation_dataframe(donations, taxes, "gift_aid")

        assert "gift_aid" in df.columns
        assert "income_tax" in df.columns
        assert "income_tax_after_donations" in df.columns
        assert "marginal_savings" in df.columns

    def test_marginal_savings_calculation(self):
        """Marginal savings should be approximately 0.2 for 20% tax rate."""
        donations = np.linspace(0, 50000, 101)
        taxes = 10000 - donations * 0.2  # 20% tax savings
        df = create_uk_donation_dataframe(donations, taxes, "gift_aid")

        # Middle values should be close to 0.2
        middle_savings = df["marginal_savings"].iloc[10:90]
        assert abs(middle_savings.mean() - 0.2) < 0.01


GIFT = 1_000
BANDS = [
    ("LONDON", 0, "basic"),
    ("LONDON", 1, "higher"),
    ("LONDON", 2, "additional"),
    ("SCOTLAND", 0, "starter"),
    ("SCOTLAND", 1, "basic"),
    ("SCOTLAND", 2, "intermediate"),
    ("SCOTLAND", 3, "higher"),
    ("SCOTLAND", 4, "advanced"),
    ("SCOTLAND", 5, "top"),
]


def gift_aid_saving(income, region, year, num_children=0):
    situation = create_uk_situation(
        employment_income=income,
        region=region,
        year=year,
        num_children=num_children,
    )
    baseline = calculate_uk_donation_metrics(situation, 0)
    donation = calculate_uk_donation_metrics(situation, GIFT)
    return float(baseline["baseline_income_tax"][0]) - float(
        donation["baseline_income_tax"][0]
    )


def mondays_in_tax_year(year):
    """Mondays from 6 April of `year` to 5 April of the next year."""
    start = date(year, 4, 6)
    end = date(year + 1, 4, 5)
    first = start + timedelta(days=(7 - start.weekday()) % 7)
    return (end - first).days // 7 + 1


def earned_income_tax(income, policy, region, gross_gift):
    """Calculate tax from band widths and the allowance at adjusted income."""
    pa = policy.allowances.personal_allowance
    excess = max(0, income - gross_gift - pa.maximum_ANI)
    allowance = max(0, ceil(pa.amount - excess * pa.reduction_rate))
    taxable = max(0, income - allowance)
    scottish = region == "SCOTLAND"
    scale = policy.rates.scotland.rates if scottish else policy.rates.uk
    limits = list(scale.thresholds)
    # The Scottish starter limit stays fixed. The UK extra model bracket
    # is outside the basic and higher rate limits that Gift Aid extends.
    extended = slice(2, None) if scottish else slice(1, 3)
    limits[extended] = [limit + gross_gift for limit in limits[extended]]
    return sum(
        rate * max(0, min(taxable, upper) - lower)
        for lower, upper, rate in zip(
            limits, limits[1:] + [float("inf")], scale.rates
        )
    )


@pytest.fixture
def hmrc(year):
    return system.parameters(f"{year}-01-01").gov.hmrc


@pytest.mark.parametrize("year", [2025, 2026])
class TestUKGiftAidRelief:
    @pytest.mark.parametrize(
        "region,band,position",
        [
            pytest.param(
                region, band, position, id=f"{region}-{name}-{position}"
            )
            for region, band, name in BANDS
            for position in (
                ("inside", "below", "above") if band else ("inside",)
            )
        ],
    )
    def test_tax_bands(self, year, hmrc, region, band, position):
        policy = hmrc.income_tax
        pa = policy.allowances.personal_allowance
        rates = policy.rates
        scale = rates.scotland.rates if region == "SCOTLAND" else rates.uk
        lower = scale.thresholds[band]
        if position == "inside":
            next_limit = (scale.thresholds + [float("inf")])[band + 1]
            taxable = (lower + min(next_limit, lower + 20_000)) // 2
        else:
            taxable = lower + (-100 if position == "below" else 100)
        # Convert the baseline taxable income to earnings, allowing for
        # the allowance to be full, tapered, or already exhausted.
        full_allowance_income = taxable + pa.amount
        tapered_income = (
            full_allowance_income + pa.reduction_rate * pa.maximum_ANI
        ) / (1 + pa.reduction_rate)
        income = ceil(max(taxable, min(full_allowance_income, tapered_income)))

        gross = GIFT / (1 - rates.uk.rates[0])
        expected = earned_income_tax(income, policy, region, 0)
        expected -= earned_income_tax(income, policy, region, gross)
        assert gift_aid_saving(income, region, year) == pytest.approx(
            expected, abs=0.01
        )

    @pytest.mark.parametrize("region", ["LONDON", "SCOTLAND"])
    def test_personal_allowance_taper(self, year, hmrc, region):
        policy = hmrc.income_tax
        pa = policy.allowances.personal_allowance
        income = pa.maximum_ANI + floor(pa.amount / (2 * pa.reduction_rate))
        gross = GIFT / (1 - policy.rates.uk.rates[0])
        expected = earned_income_tax(income, policy, region, 0)
        expected -= earned_income_tax(income, policy, region, gross)
        assert gift_aid_saving(income, region, year) == pytest.approx(
            expected, abs=0.01
        )

    @pytest.mark.parametrize("region", ["LONDON", "SCOTLAND"])
    @pytest.mark.parametrize("position", ["first_charge", "inside", "above"])
    def test_child_benefit_charge(self, request, year, hmrc, region, position):
        policy = hmrc.income_tax
        hitc = policy.charges.CB_HITC
        width = hitc.phase_out_end - hitc.phase_out_start
        income = {
            "first_charge": ceil(hitc.phase_out_start + width / 100),
            "inside": hitc.phase_out_start + width // 2,
            "above": hitc.phase_out_end + 100,
        }[position]
        gross = GIFT / (1 - policy.rates.uk.rates[0])
        weekly = hmrc.child_benefit.amount.eldest

        def charge(ani, weeks):
            # ITEPA 2003 s.681C: a percentage of the Child Benefit paid in
            # the tax year, one week's rate for each Monday in it.
            points = min(
                100, max(0, floor((ani - hitc.phase_out_start) * 100 / width))
            )
            return points * floor(weeks * weekly) // 100

        def saving(weeks):
            tax = earned_income_tax(income, policy, region, 0)
            tax -= earned_income_tax(income, policy, region, gross)
            return tax + charge(income, weeks) - charge(income - gross, weeks)

        expected = saving(mondays_in_tax_year(year))
        if expected != saving(52):
            request.applymarker(
                pytest.mark.xfail(
                    strict=True,
                    raises=AssertionError,
                    reason=(
                        "PolicyEngine UK counts 52 weeks of Child Benefit;"
                        f" {year}-{(year + 1) % 100:02d} has"
                        f" {mondays_in_tax_year(year)} Mondays"
                    ),
                )
            )
        assert gift_aid_saving(
            income, region, year, num_children=1
        ) == pytest.approx(expected, abs=0.01)


@pytest.mark.xfail(
    strict=True,
    raises=AssertionError,
    reason="PolicyEngine UK omits the donor's Gift Aid tax shortfall charge",
)
@pytest.mark.parametrize("year", [2026])
def test_gift_aid_shortfall_charge(year, hmrc):
    # A donor with no income gives from savings. They pay no tax, so ITA
    # 2007 s.424 charges them the whole reclaim; restricting the allowance
    # (s.423) raises nothing, so only the charge can make this pass.
    basic = hmrc.income_tax.rates.uk.rates[0]
    charity_reclaim = GIFT / (1 - basic) * basic
    assert gift_aid_saving(0, "LONDON", year) == pytest.approx(
        -charity_reclaim, abs=0.01
    )
