"""Tax-year bounds are checked against today's date on every request."""

from datetime import date

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from api.main import app
from api.schemas import (
    CalculateRequest,
    SavingsRequest,
    TargetDonationRequest,
    UKCalculateRequest,
    max_year,
)
from givecalc import constants as us_constants
from givecalc import create_situation
from givecalc.uk import constants as uk_constants
from givecalc.uk import create_uk_situation

US = {
    "income": {"wages_and_salaries": 150_000},
    "state_code": "NY",
    "in_nyc": True,
    "donation_amount": 1_000,
}
UK = {
    "income": {"employment_income": 70_000},
    "region": "LONDON",
    "gift_aid": 1_000,
}


@pytest.fixture
def clock(monkeypatch):
    class Clock(date):
        day = date(2026, 12, 31)

        @classmethod
        def today(cls):
            return cls.day

    monkeypatch.setattr(us_constants, "date", Clock)
    monkeypatch.setattr(uk_constants, "date", Clock)
    return Clock


def us(year):
    return CalculateRequest(
        income={"wages_and_salaries": 50_000},
        state_code="CA",
        donation_amount=1_000,
        year=year,
    )


def test_accepts_this_year_through_two_years_ahead():
    this_year = date.today().year
    assert max_year() == this_year + 2
    for year in (this_year, this_year + 1, this_year + 2):
        assert us(year).year == year


def test_rejects_years_outside_the_range():
    with pytest.raises(ValidationError):
        us(2023)
    with pytest.raises(ValidationError):
        us(date.today().year + 3)


@pytest.mark.parametrize(
    ("day", "us_year", "uk_year"),
    [
        (date(2026, 12, 31), 2026, 2026),
        (date(2027, 1, 1), 2027, 2026),
        (date(2027, 4, 5), 2027, 2026),
        (date(2027, 4, 6), 2027, 2027),
        (date(2027, 12, 31), 2027, 2027),
    ],
)
def test_default_years_across_rollover(clock, day, us_year, uk_year):
    clock.day = day
    assert CalculateRequest(**US).year == us_year
    assert SavingsRequest(**US).year == us_year
    assert TargetDonationRequest(**US, target_reduction=100).year == us_year
    assert UKCalculateRequest(**UK).year == uk_year
    assert create_situation()["axes"][0][0]["period"] == us_year
    assert create_uk_situation()["axes"][0][0]["period"] == uk_year


def test_bound_follows_the_clock(clock):
    """The same process starts accepting 2029 at the January rollover."""
    assert max_year() == 2028
    with pytest.raises(ValidationError):
        us(2029)
    with pytest.raises(ValidationError):
        UKCalculateRequest(**UK, year=2029)

    clock.day = date(2027, 1, 1)
    assert max_year() == 2029
    assert us(2029).year == 2029
    assert UKCalculateRequest(**UK, year=2029).year == 2029


def test_running_api_follows_both_rollovers(clock):
    with TestClient(app) as client:
        for day, us_year, uk_year in (
            (date(2026, 12, 31), 2026, 2026),
            (date(2027, 1, 1), 2027, 2026),
            (date(2027, 4, 6), 2027, 2027),
        ):
            clock.day = day
            assert client.get("/api/health").json()["tax_year"] == us_year
            for path, body, year in (
                ("/api/savings", US, us_year),
                ("/api/uk/savings", UK, uk_year),
            ):
                response = client.post(path, json=body)
                assert response.status_code == 200, response.text
                assert response.json()["year"] == year
