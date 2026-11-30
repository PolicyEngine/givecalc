"""The fast paths for a wizard household (policyengine-household-wizard).

Invariants:
- Differential: /api/savings equals /api/calculate exactly on the headline
  for every wizard fixture, each endpoint running its own simulations.
- Differential: /api/calculate's curve, whose end comes from the no-gift
  run, is exactly the curve of ``situation_from_household``, which runs a
  separate simulation for the household's gross income.
- Next year: ``household_for_year`` moves every value to the new year and
  ages everyone by the years moved, without touching its input; moving
  back restores the household.
- Bunching for a wizard household runs next year with everyone a year
  older: a 64-year-old's next year is a 65-year-old's.
"""

import copy
import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from api.main import app
from api.schemas import CalculateRequest
from api.simulations import clear_caches
from givecalc.calculations.tax import calculate_donation_effects
from givecalc.core.household import (
    household_for_year,
    situation_from_household,
)

client = TestClient(app)

FIXTURES = json.loads(
    (Path(__file__).parent / "fixtures" / "wizard_households.json").read_text()
)
HEADLINE_FIELDS = [
    "baseline_net_tax",
    "net_tax_at_donation",
    "tax_savings",
    "baseline_net_income",
    "net_income_after_donation",
]


def fresh(path, body):
    clear_caches()
    response = client.post(path, json=body)
    assert response.status_code == 200, response.text
    return response.json()


@pytest.mark.parametrize(
    "name,savings,after_gift_change",
    [
        (
            "Iowa parent with childcare crossing the state credit cutoff",
            182.58,
            172.59,
        ),
        (
            "Kansas parent whose gift reduces the childcare credit",
            -5.00,
            -105.00,
        ),
    ],
)
def test_childcare_credit_interactions(name, savings, after_gift_change):
    """Wizard-built childcare reaches the real model (US 2.155.7, as at
    2.154.3 and 2.49.2)."""
    body = next(f["request"] for f in FIXTURES if f["name"] == name)
    result = fresh("/api/savings", body)
    assert result["tax_savings"] == pytest.approx(savings, abs=0.02)
    assert (
        result["net_income_after_donation"] - result["baseline_net_income"]
    ) == pytest.approx(after_gift_change, abs=0.02)


@pytest.mark.parametrize(
    "fixture", FIXTURES, ids=[fixture["name"] for fixture in FIXTURES]
)
def test_wizard_savings_matches_calculate_exactly(fixture):
    body = fixture["request"]
    light = fresh("/api/savings", body)
    full = fresh("/api/calculate", body)
    for field in HEADLINE_FIELDS:
        assert light[field] == full[field], field


@pytest.mark.parametrize(
    "fixture", FIXTURES[:4], ids=[fixture["name"] for fixture in FIXTURES[:4]]
)
def test_wizard_curve_matches_the_separate_gross_income_run(fixture):
    body = fixture["request"]
    from api.main import us_situation, with_curve_top
    from api.simulations import _run_point

    request = CalculateRequest(**body)
    situation = us_situation(request)
    baseline = _run_point("us", situation, 0)
    ours = with_curve_top(
        request, situation, baseline, request.donation_amount
    )
    reference = situation_from_household(
        body["household"], body["year"], body["donation_amount"]
    )
    assert ours == reference

    curve = fresh("/api/calculate", body)["curve"]
    expected = calculate_donation_effects(reference)
    step = max(1, len(expected) // 100)
    for point, i in zip(curve, range(0, len(expected), step)):
        assert point["donation"] == float(
            expected["charitable_cash_donations"].iloc[i]
        )
        assert point["net_tax"] == float(
            expected["income_tax_after_donations"].iloc[i]
        )


def single_texan(age, year=2026, wages=150_000):
    key = str(year)
    return {
        "people": {
            "adult-1": {
                "age": {key: age},
                "is_tax_unit_dependent": {key: False},
                "employment_income": {key: wages},
            }
        },
        "families": {"family": {"members": ["adult-1"]}},
        "marital_units": {},
        "tax_units": {"tax_unit": {"members": ["adult-1"]}},
        "spm_units": {"spm_unit": {"members": ["adult-1"]}},
        "households": {
            "household": {
                "members": ["adult-1"],
                "state_name": {key: "TX"},
            }
        },
    }


def test_household_for_year_moves_and_ages_without_mutating():
    household = FIXTURES[3]["request"]["household"]  # couple, two children
    before = copy.deepcopy(household)
    moved = household_for_year(household, 2026, 2027)
    assert household == before

    for collection, records in moved.items():
        for record in records.values():
            for name, values in record.items():
                if name == "members":
                    continue
                assert set(values) == {"2027"}, (collection, name)
    for person_id, record in moved["people"].items():
        assert (
            record["age"]["2027"]
            == before["people"][person_id]["age"]["2026"] + 1
        )
    assert household_for_year(moved, 2027, 2026) == before
    assert household_for_year(household, 2026, 2026) == before


def test_wizard_bunching_runs_next_year_a_year_older():
    # The gift makes the donor itemize at 64 and at 65, but the standard
    # deduction it replaces is larger at 65: 2027 savings are $900.94 at
    # 64 and $396.94 at 65 (policyengine-us 2.155.7, as at 2.154.3; $965.56 and $461.56
    # at 2.49.2, before the 2027 standard deduction rose to $16,600 and
    # Texas's local sales tax left the SALT deduction for want of
    # locality rates).
    gift = 20_000
    body = {
        "household": single_texan(64),
        "donation_amount": gift,
        "year": 2026,
        "bunching": True,
    }
    bunching = fresh("/api/savings", body)["bunching"]

    older = fresh(
        "/api/calculate",
        {
            "household": single_texan(65, year=2027),
            "donation_amount": gift,
            "year": 2027,
        },
    )
    assert bunching["next_year_tax_savings"] == older["tax_savings"]
    assert bunching["next_year_baseline_net_tax"] == older["baseline_net_tax"]

    # The birthday matters here: at 64 next year would save a different
    # amount, so a run that kept this year's age would be wrong.
    same_age = fresh(
        "/api/calculate",
        {
            "household": single_texan(64, year=2027),
            "donation_amount": gift,
            "year": 2027,
        },
    )
    assert same_age["tax_savings"] != older["tax_savings"], (
        same_age["tax_savings"],
        older["tax_savings"],
    )


def couple(state, first):
    """Two earners; whoever is listed first gives (the review's case)."""
    year = "2026"
    people = {
        "adult-1": {
            "age": {year: 45},
            "is_tax_unit_dependent": {year: False},
            "employment_income": {year: 150_000},
            "home_mortgage_interest": {year: 18_000},
            "real_estate_taxes": {year: 6_000},
        },
        "adult-2": {
            "age": {year: 45},
            "is_tax_unit_dependent": {year: False},
            "employment_income": {year: 20_000},
        },
    }
    order = ["adult-1", "adult-2"]
    if first == "adult-2":
        order.reverse()
    members = ["adult-1", "adult-2"]
    return {
        "household": {
            "people": {person: people[person] for person in order},
            "families": {"family": {"members": members}},
            "marital_units": {"marital_unit": {"members": members}},
            "tax_units": {"tax_unit": {"members": members}},
            "spm_units": {"spm_unit": {"members": members}},
            "households": {
                "household": {
                    "members": members,
                    "state_name": {year: state},
                }
            },
        },
        "donation_amount": 15_000,
        "year": 2026,
    }


def test_a_warm_cache_never_answers_for_another_donor():
    """In Delaware the donor changes the savings ($4,046.90 if the first
    earner gives, $3,744.00 if the second does, policyengine-us 2.155.7,
    as at 2.154.3 and 2.49.2).
    One donor's cached runs must not answer for the other."""
    second_gives = fresh("/api/savings", couple("DE", "adult-2"))
    first_gives = fresh("/api/savings", couple("DE", "adult-1"))
    assert first_gives["tax_savings"] != second_gives["tax_savings"]

    # The cache now holds the first earner's runs.
    warm = client.post("/api/savings", json=couple("DE", "adult-2")).json()
    for field in HEADLINE_FIELDS:
        assert warm[field] == second_gives[field], field
