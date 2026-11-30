"""Tests for situation creation."""

import datetime

import pytest
from policyengine_us import Simulation

from api.main import us_situation
from api.schemas import CalculateRequest
from givecalc import CURRENT_YEAR, DEFAULT_AGE, create_situation
from givecalc.calculations.tax import calculate_donation_metrics
from givecalc.uk import UK_CURRENT_YEAR
from givecalc.uk.situation import create_uk_situation
from givecalc.uk.tax import calculate_uk_donation_metrics


def test_create_situation_single():
    """Test creating a situation for a single person."""

    situation = create_situation(wages_and_salaries=100000)

    # Check people
    assert "you" in situation["people"]
    assert situation["people"]["you"]["age"][CURRENT_YEAR] == DEFAULT_AGE
    assert (
        situation["people"]["you"]["employment_income"][CURRENT_YEAR] == 100000
    )

    # Check entities
    assert "your family" in situation["families"]
    assert "you" in situation["families"]["your family"]["members"]

    # Check axes
    assert len(situation["axes"]) == 1
    assert situation["axes"][0][0]["name"] == "charitable_cash_donations"
    assert situation["axes"][0][0]["min"] == 0
    assert situation["axes"][0][0]["max"] == 100000


def test_create_situation_married():
    """Test creating a situation for a married couple."""
    situation = create_situation(wages_and_salaries=150000, is_married=True)

    # Check spouse exists
    assert "your spouse" in situation["people"]
    assert (
        situation["people"]["your spouse"]["age"][CURRENT_YEAR] == DEFAULT_AGE
    )

    # Check spouse in all entities
    members = situation["families"]["your family"]["members"]
    assert "you" in members
    assert "your spouse" in members


def test_create_situation_with_children():
    """Test creating a situation with children."""
    situation = create_situation(wages_and_salaries=100000, num_children=2)

    # Check children exist
    assert "child_0" in situation["people"]
    assert "child_1" in situation["people"]
    assert situation["people"]["child_0"]["age"][CURRENT_YEAR] == 10
    assert situation["people"]["child_1"]["age"][CURRENT_YEAR] == 10

    # Check children in family
    members = situation["families"]["your family"]["members"]
    assert "child_0" in members
    assert "child_1" in members


def test_create_situation_with_state():
    """Test creating a situation with state specification."""
    situation = create_situation(wages_and_salaries=100000, state_code="NY")

    assert (
        situation["households"]["your household"]["state_code"][CURRENT_YEAR]
        == "NY"
    )


def test_create_situation_with_nyc():
    """Test creating a situation with NYC specification."""
    situation = create_situation(
        wages_and_salaries=100000, state_code="NY", in_nyc=True
    )

    assert (
        situation["households"]["your household"]["in_nyc"][CURRENT_YEAR]
        is True
    )


def test_create_situation_with_deductions():
    """Test creating a situation with itemized deductions."""
    situation = create_situation(
        wages_and_salaries=100000,
        mortgage_interest=10000,
        real_estate_taxes=5000,
        casualty_loss=2000,
    )

    person = situation["people"]["you"]
    # home_mortgage_interest is the input the interest deduction reads.
    assert person["home_mortgage_interest"][CURRENT_YEAR] == 10000
    assert "mortgage_interest" not in person
    assert person["real_estate_taxes"][CURRENT_YEAR] == 5000
    assert person["casualty_loss"][CURRENT_YEAR] == 2000


def test_create_situation_axes_count():
    """Test that axes have correct count."""
    situation = create_situation(wages_and_salaries=100000)

    assert situation["axes"][0][0]["count"] == 1001


def test_current_year_matches_system_year():
    """Test that CURRENT_YEAR matches the actual system year."""
    assert CURRENT_YEAR == datetime.date.today().year


def test_create_situation_uses_current_year_by_default():
    """Test that situations default to current year, not a hardcoded value."""
    situation = create_situation(wages_and_salaries=100000)
    expected_year = datetime.date.today().year

    # Axes period should use current year
    assert situation["axes"][0][0]["period"] == expected_year

    # Person data should use current year
    assert expected_year in situation["people"]["you"]["age"]


def test_create_situation_accepts_explicit_year():
    """Test that an explicit year parameter overrides the default."""
    situation = create_situation(wages_and_salaries=100000, year=2024)

    assert situation["axes"][0][0]["period"] == 2024
    assert 2024 in situation["people"]["you"]["age"]


def test_dividend_income_and_donation_axis_agree():
    year = 2026
    situation = create_situation(
        dividends=1_000,
        qualified_dividends=200_000,
        state_code="TX",
        year=year,
    )
    top = situation.pop("axes")[0][0]["max"]
    sim = Simulation(situation=situation)
    assert sim.calculate("qualified_dividend_income", year)[0] == 200_000
    assert sim.calculate("non_qualified_dividend_income", year)[0] == 0
    assert top == sim.calculate("adjusted_gross_income", year)[0] == 200_000


@pytest.mark.parametrize("occupation, deduction", [(None, 0), (102, 12_000)])
def test_legacy_api_tips_reach_the_model(occupation, deduction):
    year = 2026
    income = {"wages_and_salaries": 30_000, "tips": 12_000}
    if occupation is not None:
        income["treasury_tipped_occupation_code"] = occupation
    request = CalculateRequest(
        income=income, state_code="NV", year=year, donation_amount=5_000
    )
    situation = us_situation(request)
    del situation["axes"]
    sim = Simulation(situation=situation)
    assert sim.calculate("irs_employment_income", year)[0] == 42_000
    assert sim.calculate("tip_income", year)[0] == 12_000
    assert sim.calculate("tip_income_deduction", year)[0] == deduction


@pytest.mark.parametrize("occupation", [100, 111, 305, 811, 900, 1])
def test_legacy_api_rejects_unlisted_tipped_occupation_codes(occupation):
    with pytest.raises(
        ValueError, match="Use a listed Treasury Tipped Occupation Code"
    ):
        CalculateRequest(
            income={
                "tips": 12_000,
                "treasury_tipped_occupation_code": occupation,
            },
            state_code="NV",
            donation_amount=5_000,
        )


def test_legacy_api_rejects_a_negative_tipped_occupation_code():
    with pytest.raises(ValueError, match="treasury_tipped_occupation_code"):
        CalculateRequest(
            income={"tips": 12_000, "treasury_tipped_occupation_code": -1},
            state_code="NV",
            donation_amount=5_000,
        )


@pytest.mark.parametrize(
    "occupation", [110, 211, 304, 409, 510, 611, 706, 810]
)
def test_legacy_api_accepts_each_category_last_listed_code(occupation):
    request = CalculateRequest(
        income={"tips": 12_000, "treasury_tipped_occupation_code": occupation},
        state_code="NV",
        donation_amount=5_000,
    )
    assert request.income.treasury_tipped_occupation_code == occupation


def test_us_donation_metrics_use_the_situation_year_without_axes():
    situation = create_situation(
        wages_and_salaries=100_000,
        mortgage_interest=30_000,
        state_code="TX",
        year=CURRENT_YEAR - 1,
    )
    expected = calculate_donation_metrics(situation, 5_000)
    del situation["axes"]
    actual = calculate_donation_metrics(situation, 5_000)
    for metric in expected:
        assert actual[metric][0] == pytest.approx(expected[metric][0])


def test_uk_donation_metrics_use_the_situation_year_without_axes():
    # A year other than UK_CURRENT_YEAR, so the default would be wrong.
    situation = create_uk_situation(
        employment_income=70_000, year=UK_CURRENT_YEAR + 1
    )
    expected = calculate_uk_donation_metrics(situation, 5_000)
    del situation["axes"]
    actual = calculate_uk_donation_metrics(situation, 5_000)
    for metric in expected:
        assert actual[metric][0] == pytest.approx(expected[metric][0])
