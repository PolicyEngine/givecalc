"""The API's wizard household path.

``tests/fixtures/wizard_households.json`` holds requests built by
policyengine-household-wizard. The frontend PR (#88) adds their source
(``frontend/src/lib/__fixtures__/forms.ts``) and ``bun run fixtures``, which
rewrites the file.

Invariants:
- Differential: a household both request shapes describe gets the same
  taxes from each, at the endpoint, with and without the gift.
- Accounting, for every fixture: savings equal the change in net tax, and
  net income after the gift is baseline net income minus the gift plus the
  savings. Savings can exceed the gift or be negative: childcare-credit
  interactions in test_savings_wizard.py check both intended exceptions.
- The axis varies the donor: the curve at the gift equals the point run.
- Person order does not change the result, given the donor.
- Target donation: the reduction reported is the one the gift reaches, and
  an unreachable target is a 400, not a clamped answer.
- The payload reaches the model: a mortgage counts, tips count for the tip
  deduction only with a listed occupation, and a county in New York City
  brings in the city's income tax.
- ``household_errors`` returns a list for any JSON and never raises; shape,
  type, group and filer checks reject what the API should not run, without
  simulating.
"""

import copy
import inspect
import json
import os
import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

os.environ.setdefault("USE_MODAL", "false")

from policyengine_us import Simulation  # noqa: E402
from policyengine_us.system import system  # noqa: E402

from api.main import NEXT_DOLLARS, _printable, app  # noqa: E402
from api.schemas import MIN_YEAR, max_year  # noqa: E402
from api.simulations import clear_caches  # noqa: E402
from givecalc import create_situation  # noqa: E402
from givecalc.calculations.tax import calculate_donation_metrics  # noqa: E402
from givecalc.core.household import (  # noqa: E402
    BENEFIT_YEAR_START,
    DONATION_VARIABLE,
    GROUP_ENTITIES,
    MAX_PEOPLE,
    MOVED_TOTALS,
    REPLACED_INPUTS,
    REPLACEMENT_HINTS,
    SUCCESSOR_INPUTS,
    UNEMPLOYMENT_INPUT,
    _period_error,
    household_errors,
    household_gross_income,
    situation_from_household,
)
from givecalc.core.simulation import create_donation_simulation  # noqa: E402

client = TestClient(app)

FIXTURES = json.loads(
    (Path(__file__).parent / "fixtures" / "wizard_households.json").read_text()
)
BY_NAME = {fixture["name"]: fixture for fixture in FIXTURES}
LEGACY = [fixture for fixture in FIXTURES if "legacy" in fixture]

# Float32 simulation outputs carry cents of noise at these magnitudes.
TOLERANCE = 1.0


def household_metrics(request, donation):
    situation = situation_from_household(
        request["household"], request["year"], request["donation_amount"]
    )
    return calculate_donation_metrics(situation, donation)


def legacy_metrics(legacy, donation):
    income = legacy["income"]
    deductions = legacy.get("deductions", {})
    situation = create_situation(
        wages_and_salaries=income.get("wages_and_salaries", 0),
        tips=income.get("tips", 0),
        dividends=income.get("dividends", 0),
        qualified_dividends=income.get("qualified_dividends", 0),
        short_term_capital_gains=income.get("short_term_capital_gains", 0),
        long_term_capital_gains=income.get("long_term_capital_gains", 0),
        interest_income=income.get("interest_income", 0),
        self_employment_income=income.get("self_employment_income", 0),
        is_married=legacy.get("is_married", False),
        state_code=legacy["state_code"],
        num_children=legacy.get("num_children", 0),
        mortgage_interest=deductions.get("mortgage_interest", 0),
        real_estate_taxes=deductions.get("real_estate_taxes", 0),
        in_nyc=legacy.get("in_nyc", False),
        year=legacy["year"],
    )
    return calculate_donation_metrics(situation, donation)


def legacy_body(fixture):
    legacy = dict(fixture["legacy"])
    legacy["donation_amount"] = fixture["request"]["donation_amount"]
    return legacy


def household_value(request, variable, donation=0, period=None):
    situation = situation_from_household(
        request["household"], request["year"], request["donation_amount"]
    )
    sim = create_donation_simulation(situation, donation)
    return float(sim.calculate(variable, period or request["year"]).sum())


@pytest.mark.parametrize(
    "fixture", LEGACY, ids=[fixture["name"] for fixture in LEGACY]
)
def test_both_request_shapes_give_the_same_taxes(fixture):
    request, legacy = fixture["request"], fixture["legacy"]
    for donation in (0, request["donation_amount"]):
        new = household_metrics(request, donation)
        old = legacy_metrics(legacy, donation)
        for key in ("baseline_income_tax", "baseline_net_income"):
            assert float(new[key][0]) == pytest.approx(
                float(old[key][0]), abs=TOLERANCE
            ), (fixture["name"], donation, key)


@pytest.mark.parametrize(
    "fixture", LEGACY, ids=[fixture["name"] for fixture in LEGACY]
)
def test_both_request_shapes_agree_at_the_endpoint(fixture):
    new = client.post("/api/calculate", json=fixture["request"])
    old = client.post("/api/calculate", json=legacy_body(fixture))
    assert new.status_code == old.status_code == 200, (new.text, old.text)
    for key in (
        "baseline_net_tax",
        "net_tax_at_donation",
        "tax_savings",
        "baseline_net_income",
        "net_income_after_donation",
    ):
        assert new.json()[key] == pytest.approx(
            old.json()[key], abs=TOLERANCE
        ), key
    # The next-dollar rate is the difference of two point runs, the gift
    # and NEXT_DOLLARS above it, each within TOLERANCE as above.
    assert new.json()["marginal_savings_rate"] == pytest.approx(
        old.json()["marginal_savings_rate"], abs=2 * TOLERANCE / NEXT_DOLLARS
    )


@pytest.mark.parametrize(
    "fixture", FIXTURES, ids=[fixture["name"] for fixture in FIXTURES]
)
def test_endpoint_accounting(fixture):
    response = client.post("/api/calculate", json=fixture["request"])
    assert response.status_code == 200, response.text
    body = response.json()
    gift = fixture["request"]["donation_amount"]
    assert body["donation_amount"] == gift
    assert body["tax_savings"] == pytest.approx(
        body["baseline_net_tax"] - body["net_tax_at_donation"],
        abs=TOLERANCE,
    )
    assert body["net_income_after_donation"] == pytest.approx(
        body["baseline_net_income"] - gift + body["tax_savings"],
        abs=TOLERANCE,
    )
    # The curve reaches the gift.
    assert body["curve"][-1]["donation"] >= gift


def test_mortgage_interest_reaches_the_interest_deduction():
    request = BY_NAME[
        "married itemizers in Texas with a mortgage, $10,000 gift"
    ]["request"]
    assert household_value(request, "interest_deduction") == pytest.approx(
        30_000
    )
    without = copy.deepcopy(request)
    del without["household"]["people"]["adult-1"]["home_mortgage_interest"]
    assert household_value(without, "interest_deduction") == 0


def test_tips_are_deducted_only_in_a_listed_occupation():
    listed = BY_NAME["server in Nevada with tips as wait staff"]["request"]
    unlisted = BY_NAME[
        "server in Nevada with tips outside a listed occupation"
    ]["request"]
    assert household_value(listed, "tip_income_deduction") == 12_000
    assert household_value(unlisted, "tip_income_deduction") == 0
    assert household_value(listed, "income_tax") < household_value(
        unlisted, "income_tax"
    )
    # Tips count as wages either way.
    assert household_value(listed, "irs_employment_income") == 42_000


def test_new_york_city_county_brings_in_city_tax():
    city = BY_NAME["single New York City resident, $150,000, 10% pledge"][
        "request"
    ]
    upstate = BY_NAME["single New Yorker, $150,000, 10% pledge"]["request"]
    assert household_value(city, "nyc_income_tax") > 0
    assert household_value(upstate, "nyc_income_tax") == 0


def test_capital_loss_reduces_income():
    request = BY_NAME["single filer with a short-term capital loss"]["request"]
    assert household_value(request, "adjusted_gross_income") == 77_000


def test_curve_runs_to_gross_income_or_the_gift():
    request = BY_NAME["single New Yorker, $150,000, 10% pledge"]["request"]
    gross = household_gross_income(request["household"], 2026)
    assert gross >= 150_000
    axis = situation_from_household(request["household"], 2026, 0)["axes"]
    assert axis[0][0]["max"] == pytest.approx(gross)
    bigger = situation_from_household(request["household"], 2026, 400_000)
    assert bigger["axes"][0][0]["max"] == 400_000


def test_curve_reaches_benefit_income():
    """Social Security is not market income but can fund a gift."""
    retiree = copy.deepcopy(SINGLE["household"])
    person = retiree["people"]["adult-1"]
    person["age"] = {"2026": 70}
    del person["employment_income"]
    person["social_security_retirement"] = {"2026": 60_000}
    assert household_gross_income(retiree, 2026) >= 60_000
    response = client.post(
        "/api/target-donation",
        json={"household": retiree, "year": 2026, "target_reduction": 5_000},
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["required_donation"] >= 5_000 - TOLERANCE
    assert body["actual_reduction"] == pytest.approx(5_000, abs=50)


# The wizard sends the first two; API callers may send any of them.
SOCIAL_SECURITY = (
    "social_security_retirement",
    "social_security_disability",
    "social_security_survivors",
    "social_security_dependents",
)


def with_benefit(component):
    """The single New Yorker at 67, with $40,000 of wages and a $30,000
    Social Security benefit."""
    household = copy.deepcopy(SINGLE["household"])
    person = household["people"]["adult-1"]
    person["age"] = {"2026": 67}
    person["employment_income"] = {"2026": 40_000}
    person[component] = {"2026": 30_000}
    return household


@pytest.mark.parametrize("component", SOCIAL_SECURITY)
def test_takes_each_social_security_component(component):
    """policyengine-us computes the four components, but routes a value
    sent for one to its ``_reported`` input, so the API takes them."""
    household = with_benefit(component)
    assert household_errors(household, 2026) == []
    response = client.post(
        "/api/savings",
        json={"household": household, "year": 2026, "donation_amount": 5_000},
    )
    assert response.status_code == 200, response.text


@pytest.mark.parametrize("component", SOCIAL_SECURITY)
def test_social_security_is_taxed_as_sent(component):
    """Provisional income is the $40,000 of wages plus half the benefit,
    $55,000, so 85% of the $21,000 above $34,000 ($17,850) plus $4,500 is
    taxable (IRC 86(a)(2)): $22,350."""
    sim = Simulation(situation=with_benefit(component))
    assert sim.calculate(component, 2026)[0] == pytest.approx(30_000)
    assert sim.calculate("taxable_social_security", 2026)[0] == (
        pytest.approx(22_350)
    )
    assert sim.calculate("adjusted_gross_income", 2026)[0] == (
        pytest.approx(62_350)
    )


OTHER_SOURCES = [
    (component, source)
    for component in SOCIAL_SECURITY
    for source in system.variables[
        f"{component}_source"
    ].possible_values._member_names_
    if source != "reported"
]


@pytest.mark.parametrize("component,source", OTHER_SOURCES)
def test_refuses_a_social_security_source_but_reported(component, source):
    """policyengine-us raises for these sources on a household like the
    wizard's, so the API refuses them instead of failing."""
    household = with_benefit(component)
    household["people"]["adult-1"][f"{component}_source"] = {"2026": source}
    response = client.post(
        "/api/savings",
        json={"household": household, "year": 2026, "donation_amount": 5_000},
    )
    assert response.status_code == 422, response.text
    assert f"{component}_source must be reported" in response.text


@pytest.mark.parametrize(
    "endpoint, field",
    [
        ("/api/calculate", "donation_amount"),
        ("/api/savings", "donation_amount"),
        ("/api/target-donation", "target_reduction"),
    ],
)
def test_every_endpoint_refuses_an_unsupported_source(endpoint, field):
    household = with_benefit("social_security_disability")
    household["people"]["adult-1"]["social_security_disability_source"] = {
        "2026": "history"
    }
    response = client.post(
        endpoint, json={"household": household, "year": 2026, field: 5_000}
    )
    assert response.status_code == 422, response.text
    assert "social_security_disability_source must be reported" in (
        response.text
    )


@pytest.mark.parametrize("component", SOCIAL_SECURITY)
def test_takes_the_reported_social_security_source(component):
    """``reported`` is each source's default, so sending it changes
    nothing."""
    household = with_benefit(component)
    body = {"household": household, "year": 2026, "donation_amount": 5_000}
    without = client.post("/api/savings", json=body)
    household["people"]["adult-1"][f"{component}_source"] = {
        "2026": "reported"
    }
    with_source = client.post("/api/savings", json=body)
    assert with_source.status_code == 200, with_source.text
    assert with_source.json() == without.json()


def test_curve_at_the_gift_equals_the_point_run():
    """A gift above income ends the axis, so the last point is the gift."""
    request = copy.deepcopy(
        BY_NAME["married itemizers in Texas with a mortgage, $10,000 gift"][
            "request"
        ]
    )
    request["donation_amount"] = 300_000
    body = client.post("/api/calculate", json=request).json()
    assert body["curve"][-1]["donation"] == pytest.approx(300_000)
    assert body["curve"][-1]["net_tax"] == pytest.approx(
        body["net_tax_at_donation"], abs=TOLERANCE
    )


def test_person_order_after_the_donor_does_not_matter():
    fixture = BY_NAME[
        "married Californians with two children and investment income"
    ]
    request = fixture["request"]
    people = request["household"]["people"]
    donor, *others = list(people)
    reordered = copy.deepcopy(request)
    reordered["household"]["people"] = {
        person: people[person] for person in [donor, *reversed(others)]
    }
    # Each request runs its own simulations, not the other's cached ones.
    clear_caches()
    new = client.post("/api/calculate", json=reordered).json()
    clear_caches()
    old = client.post("/api/calculate", json=request).json()
    for key in ("baseline_net_tax", "tax_savings"):
        assert new[key] == pytest.approx(old[key], abs=TOLERANCE)


def test_target_reduction_is_reached_or_refused():
    single = {"household": SINGLE["household"], "year": 2026}
    reached = client.post(
        "/api/target-donation", json={**single, "target_reduction": 8_000}
    )
    assert reached.status_code == 200, reached.text
    body = reached.json()
    point = client.post(
        "/api/calculate",
        json={**single, "donation_amount": body["required_donation"]},
    ).json()
    reduction = (
        point["baseline_net_income"] - point["net_income_after_donation"]
    )
    assert reduction == pytest.approx(body["actual_reduction"], abs=1)
    assert reduction == pytest.approx(8_000, abs=50)
    refused = client.post(
        "/api/target-donation", json={**single, "target_reduction": 10**7}
    )
    assert refused.status_code == 400, refused.text


def test_target_share_of_no_income_is_refused():
    """A percentage of zero net income was a division by zero (500)."""
    response = client.post(
        "/api/target-donation",
        json={
            "income": {"wages_and_salaries": 0},
            "state_code": "TX",
            "year": 2026,
            "target_reduction": 10,
            "is_percentage": True,
        },
    )
    assert response.status_code == 400, response.text


def test_donor_is_the_first_person():
    request = BY_NAME[
        "married itemizers in Texas with a mortgage, $10,000 gift"
    ]["request"]
    situation = situation_from_household(request["household"], 2026, 0)
    sim = create_donation_simulation(situation, 5_000)
    by_person = sim.calculate(DONATION_VARIABLE, 2026)
    assert list(by_person) == [5_000, 0]


def test_accepts_a_household_keyed_by_next_year():
    """A household sent for next year passes the checks and runs. The
    bunching check's own move to next year, with birthdays, is tested in
    test_savings_wizard.py."""
    request = copy.deepcopy(
        BY_NAME["single New Yorker, $150,000, 10% pledge"]["request"]
    )
    next_year = json.loads(json.dumps(request).replace('"2026"', '"2027"'))
    next_year["year"] = 2027
    response = client.post("/api/calculate", json=next_year)
    assert response.status_code == 200, response.text


# Shape checks: no simulation runs.

SINGLE = BY_NAME["single New Yorker, $150,000, 10% pledge"]["request"]


def mutated(change):
    household = copy.deepcopy(SINGLE["household"])
    change(household)
    return household


@pytest.mark.parametrize(
    "change, message",
    [
        (
            lambda h: h["people"]["adult-1"].update(
                {"not_a_variable": {"2026": 1}}
            ),
            "not a policyengine-us variable",
        ),
        (
            lambda h: h["people"]["adult-1"].update(
                {"state_name": {"2026": "NY"}}
            ),
            "belongs to household",
        ),
        (
            lambda h: h["people"]["adult-1"].update(
                {"employment_income": {"2025": 1}}
            ),
            "expected 2026",
        ),
        (
            lambda h: h["people"]["adult-1"].update(
                {DONATION_VARIABLE: {"2026": 1}}
            ),
            "set from donation_amount",
        ),
        (
            lambda h: h["people"]["adult-1"].update(
                {"employment_income": {"2026": None}}
            ),
            "must be a number",
        ),
        (
            lambda h: h["people"]["adult-1"].update(
                {"employment_income": {"2026": 1e12}}
            ),
            "out of range",
        ),
        (
            lambda h: h["tax_units"].update({"other": {"members": []}}),
            "must hold one group",
        ),
        (
            lambda h: h["households"]["household"].update({"members": []}),
            "must hold every person",
        ),
        (lambda h: h.pop("families"), "families is required"),
        (lambda h: h.pop("marital_units"), "marital_units is required"),
        (
            lambda h: h["marital_units"].update(
                {"adult-1": {"members": ["adult-1"]}}
            ),
            "has a person's id",
        ),
        (
            lambda h: h["households"]["household"].pop("state_name"),
            "state_name is required",
        ),
        (
            lambda h: h["people"]["adult-1"].update(
                {"employment_income_before_lsr": {"2026": 1}}
            ),
            "is set from employment_income",
        ),
        (
            lambda h: h["people"]["adult-1"].update(
                {
                    "social_security_retirement": {"2026": 1},
                    "social_security_retirement_reported": {"2026": 1},
                }
            ),
            "is set from social_security_retirement",
        ),
        (
            lambda h: h["people"]["adult-1"].update(
                {"social_security_retirement": {"2026": -1}}
            ),
            "must not be negative",
        ),
        (
            lambda h: h["people"]["adult-1"].update(
                {"social_security_disability_reported": {"2026": -1}}
            ),
            "must not be negative",
        ),
        (
            lambda h: h["people"]["adult-1"].update(
                {"social_security_disability_source": {"2026": "history"}}
            ),
            "must be reported",
        ),
        (
            lambda h: h["people"]["adult-1"].update(
                {"employment_income": {"2026": "1e12"}}
            ),
            "must be a number",
        ),
        (
            lambda h: h["people"]["adult-1"].update(
                {"employment_income": {"2026": 10**400}}
            ),
            "out of range",
        ),
        (
            lambda h: h["people"]["adult-1"].update(
                {"is_disabled": {"2026": 1}}
            ),
            "must be true or false",
        ),
        (
            lambda h: h["households"]["household"].update(
                {"state_name": {"2026": "XX"}}
            ),
            "enum's names",
        ),
        (
            lambda h: h["households"]["household"].update(
                {"state_name": {"2026": True}}
            ),
            "enum's names",
        ),
        (
            lambda h: h["households"]["household"].update(
                {"household_tax": {"2026": 0}}
            ),
            "computed by policyengine-us",
        ),
        (
            lambda h: h["families"]["family"].update(
                {"members": [["adult-1"]]}
            ),
            "members must list people",
        ),
        (
            lambda h: h["marital_units"].update({"m": {"members": []}}),
            "one or two people",
        ),
        (
            lambda h: h["marital_units"].update(
                {f"m{n}": {"members": ["adult-1"]} for n in range(3)}
            ),
            "more groups than people",
        ),
        (lambda h: h.update({"axes": []}), "not a PolicyEngine US entity"),
        (
            lambda h: h["people"].update(
                {f"p{n}": {} for n in range(MAX_PEOPLE)}
            ),
            "more than",
        ),
    ],
)
def test_household_errors(change, message):
    errors = household_errors(mutated(change), 2026)
    assert any(message in error for error in errors), errors


def with_adult(household, person_id, age, dependent=False, married=False):
    household = copy.deepcopy(household)
    household["people"][person_id] = {
        "age": {"2026": age},
        "is_tax_unit_dependent": {"2026": dependent},
        "employment_income": {"2026": 80_000},
    }
    for collection in ("families", "tax_units", "spm_units", "households"):
        group = next(iter(household[collection].values()))
        group["members"].append(person_id)
    if married:
        household["marital_units"] = {
            "marital_unit": {"members": ["adult-1", person_id]}
        }
    return household


def test_one_tax_return_one_filer_or_a_couple():
    roommate = with_adult(SINGLE["household"], "roommate", 30)
    assert any("married couple" in e for e in household_errors(roommate, 2026))
    couple = with_adult(SINGLE["household"], "spouse", 30, married=True)
    assert household_errors(couple, 2026) == []
    adult_child = with_adult(couple, "adult-child", 22)
    assert any(
        "more than two" in e for e in household_errors(adult_child, 2026)
    )
    claimed = with_adult(couple, "student", 20, dependent=True)
    assert household_errors(claimed, 2026) == []
    dependent_donor = copy.deepcopy(SINGLE["household"])
    dependent_donor["people"]["adult-1"]["is_tax_unit_dependent"] = {
        "2026": True
    }
    assert any(
        "the donor, must not be a dependent" in e
        for e in household_errors(dependent_donor, 2026)
    )


JSON = st.recursive(
    st.none()
    | st.booleans()
    | st.integers(min_value=-(10**500), max_value=10**500)
    | st.floats()
    | st.text(max_size=8),
    lambda children: st.lists(children, max_size=4)
    | st.dictionaries(st.text(max_size=8), children, max_size=4),
    max_leaves=30,
)


@settings(
    max_examples=300,
    derandomize=True,
    suppress_health_check=[HealthCheck.too_slow],
)
@given(JSON)
def test_household_errors_never_raises_on_any_json(value):
    errors = household_errors(value, 2026)
    assert isinstance(errors, list)
    assert all(isinstance(error, str) for error in errors)


LEAVES = st.none() | st.booleans() | st.integers() | st.text(max_size=6)


@settings(
    max_examples=300,
    derandomize=True,
    suppress_health_check=[HealthCheck.too_slow],
)
@given(st.data())
def test_household_errors_never_raises_on_a_damaged_fixture(data):
    """Swap one value deep inside a real household for arbitrary JSON."""
    household = copy.deepcopy(
        data.draw(st.sampled_from(FIXTURES))["request"]["household"]
    )
    node = household
    while isinstance(node, dict) and node:
        key = data.draw(st.sampled_from(sorted(node)))
        if not isinstance(node[key], dict) or data.draw(st.booleans()):
            node[key] = data.draw(JSON | LEAVES)
            break
        node = node[key]
    assert isinstance(household_errors(household, 2026), list)


class _Variable:
    def __init__(self, **attributes):
        self.is_neutralized = False
        self.end = None
        self.definition_period = "year"
        self.set_input = None
        self.__dict__.update(attributes)


def test_period_error_rejects_values_the_model_would_not_read():
    assert _period_error(_Variable(), "2026") is None
    assert (
        _period_error(_Variable(definition_period="eternity"), "2026") is None
    )
    assert "month values" in _period_error(
        _Variable(definition_period="month"), "2026"
    )
    assert (
        _period_error(
            _Variable(definition_period="month", set_input=print), "2026"
        )
        is None
    )
    assert "ended" in _period_error(_Variable(end="2025-12-31"), "2026")
    assert "switched off" in _period_error(
        _Variable(is_neutralized=True), "2026"
    )


# Inputs policyengine-us replaced after 2.49.2: the API refuses the old name
# and says what to send, and it takes what it says.
OHIO_MILITARY_PAY = (
    "military_retirement_pay",
    "military_retirement_pay_survivors",
)
COLLECTIONS = {entity: key for key, entity in GROUP_ENTITIES.items()}


def with_value(household, name, entity, year="2026", value=None):
    """``household`` with ``name`` on the donor or on the donor's group, at
    ``value`` or a value of its type."""
    record = (
        household["people"]["adult-1"]
        if entity == "person"
        else next(iter(household[COLLECTIONS[entity]].values()))
    )
    variable = system.variables.get(name)
    value_type = float if variable is None else variable.value_type
    if value is None:
        value = {bool: True, str: "01001"}.get(value_type, 1_000)
    record[name] = {year: value}


def entity_of(name):
    return system.variables[name].entity.key


@pytest.mark.parametrize("old", sorted(REPLACEMENT_HINTS))
def test_refuses_a_replaced_input_and_names_what_to_send(old):
    replacements = (
        [REPLACED_INPUTS[old]] if old in REPLACED_INPUTS else OHIO_MILITARY_PAY
    )
    # A removed name has no entity; a caller sent it where its replacement
    # goes (test_model_contract checks that for the names that remain).
    entity = entity_of(replacements[0])
    errors = household_errors(
        mutated(lambda h: with_value(h, old, entity)), 2026
    )
    assert len(errors) == 1, errors
    assert f": {old} is " in errors[0]
    assert f"; {REPLACEMENT_HINTS[old]}" in errors[0]
    # Whole names: military_retirement_pay is also the start of
    # military_retirement_pay_survivors.
    assert all(re.search(rf"\b{name}\b", errors[0]) for name in replacements)


@pytest.mark.parametrize(
    "name", sorted({*REPLACED_INPUTS.values(), *OHIO_MILITARY_PAY})
)
def test_takes_what_a_replaced_input_refusal_names(name):
    household = mutated(lambda h: with_value(h, name, entity_of(name)))
    assert household_errors(household, 2026) == []


# What each message must say to send and where, worked out from the formulas
# and definitions at policyengine-us 2.239.23 rather than from the API's own
# table; empty for an input to leave out.
SEND_INSTEAD = {
    "al_ui_quarters_with_wages": {
        "people": {
            "al_ui_base_period_wages",
            "al_ui_high_quarter_wages",
            "al_ui_second_high_quarter_wages",
        }
    },
    "al_ui_weekly_earnings": {"people": {"al_ui_gross_weekly_earnings"}},
    "average_home_energy_use_in_state": {},
    "co_ccap_is_in_entry_process": {},
    "co_ccap_is_in_re_determination_process": {},
    "ga_investment_in_529_plan_deduction": {
        "people": {
            "investment_in_529_plan_indv",
            "count_529_contribution_beneficiaries",
        }
    },
    "mt_federal_itemized_personal_property_taxes": {
        "tax_units": {"personal_property_taxes"}
    },
    "nj_non_refundable_credits": {},
    "nj_unemployment_insurance_base_period_wages": {
        "people": {"nj_ui_base_period_wages"}
    },
    "nj_unemployment_insurance_base_period_weeks": {
        "people": {"nj_ui_base_weeks"}
    },
    "nj_unemployment_insurance_qualifying_dependents": {
        "people": {"nj_ui_dependent_count"}
    },
    "nj_unemployment_insurance_spouse_employed_when_claim_established": {
        "people": {"nj_ui_dependent_count"}
    },
    "nj_unemployment_insurance_weekly_gross_wages": {
        "people": {"nj_ui_gross_weekly_earnings"}
    },
    "nj_unemployment_insurance_weeks_claimed": {
        "people": {"weeks_unemployed"}
    },
    "nj_unemployment_insurance_working_less_than_full_time": {
        "people": {"weeks_unemployed"}
    },
    "ny_pass_through_entity_tax_credit_claimed": {
        "people": {
            "ny_pass_through_entity_tax_direct_share",
            "nyc_pass_through_entity_tax_direct_share",
        }
    },
    "ny_ui_weekly_hours_worked": {"people": {"ny_ui_gross_weekly_earnings"}},
    "offered_aca_disqualifying_esi": {
        "people": {
            "offered_esi",
            "esi_self_only_required_contribution",
            "esi_provides_minimum_value",
            "esi_family_coverage_offered",
            "esi_family_required_contribution",
            "esi_family_coverage_eligible",
        }
    },
    "ok_adjustments": {
        "tax_units": {"ok_other_adjustments"},
        "people": {
            "military_service_income",
            "csrs_retirement_pay",
            "investment_in_529_plan_indv",
        },
    },
    "ok_ui_base_period_total_wages": {"people": {"ok_ui_base_period_wages"}},
    "ok_ui_high_quarter_total_wages": {"people": {"ok_ui_high_quarter_wages"}},
    "pa_uc_base_year_wages": {"people": {"pa_ui_base_period_wages"}},
    "pa_uc_credit_weeks": {"people": {"pa_ui_credit_weeks"}},
    "pa_uc_gross_weekly_earnings": {"people": {"pa_ui_gross_weekly_earnings"}},
    "pa_uc_highest_quarter_wages": {"people": {"pa_ui_high_quarter_wages"}},
    "pell_grant_dependent_available_income": {},
    "pell_grant_dependent_other_allowances": {
        "people": {"pell_grant_dependent_income_tax_paid"}
    },
    "pell_grant_head_allowances": {},
    "pell_grant_primary_income": {},
    "sc_tuition_credit": {
        "people": {
            "qualified_tuition_expenses",
            "is_full_time_college_student",
            "has_completed_first_four_years_of_postsecondary_education",
            "has_felony_drug_conviction",
        }
    },
    "sc_tuition_credit_eligible": {
        "people": {
            "is_full_time_college_student",
            "has_completed_first_four_years_of_postsecondary_education",
            "has_felony_drug_conviction",
        }
    },
    "tax_unit_income_ami_ratio": {"households": {"county_fips"}},
    "tuition_and_fees": {"people": {"qualified_tuition_expenses"}},
    "ut_ui_weekly_hours_worked": {"people": {"weeks_unemployed"}},
    "ut_ui_weeks_unemployed": {"people": {"weeks_unemployed"}},
}
REPORT_BENEFITS = {"people": {"unemployment_compensation", "weeks_unemployed"}}
YEARS = range(MIN_YEAR, max_year() + 1)
# How callers sent the old inputs the model no longer has, where that was not
# as a number on a person (from policyengine-us 2.156.4).
OLD_SHAPES = {
    "nj_unemployment_insurance_spouse_employed_when_claim_established": (
        "person",
        True,
    ),
    "nj_unemployment_insurance_working_less_than_full_time": ("person", True),
    "tuition_and_fees": ("tax_unit", 3_000),
}


def test_the_expected_messages_cover_every_successor():
    assert SEND_INSTEAD.keys() == SUCCESSOR_INPUTS.keys()


def said_to_send(message):
    """The inputs a message says to send, by the collection it names. Fails
    on a message that says anything else."""
    advice = re.fullmatch(
        r"\w+\.[\w-]+: \w+ (?:is not a policyengine-us variable|is computed by "
        r"policyengine-us|does not count in \d{4}); (.*)",
        message,
    )[1]
    if advice == "leave it out, since no input replaces it":
        return {}
    sent = re.fullmatch(
        r"send instead: (.*)\. The amounts may differ, so check each "
        r"definition in policyengine-us",
        advice,
    )[1]
    by_place = {}
    for part in sent.split("; "):
        names, place = re.fullmatch(
            r"(\w+(?:, \w+)*) \(in (\w+)\)", part
        ).groups()
        assert place not in by_place, message
        names = names.split(", ")
        by_place[place] = set(names)
        assert len(names) == len(by_place[place]), message
    return by_place


def test_said_to_send_fails_on_contradictory_advice():
    where = "people.adult-1: old is not a policyengine-us variable"
    end = ". The amounts may differ, so check each definition in "
    end += "policyengine-us"
    good = f"{where}; send instead: age (in people){end}"
    assert said_to_send(good) == {"people": {"age"}}
    for bad in (
        f"{where}; send other instead; send instead: age (in people){end}",
        f"{where}; leave it out, since no input replaces it; send instead: "
        f"age (in people){end}",
        f"{where}; send instead: age, age (in people){end}",
        f"{where}; send instead: age (in people); sex (in people){end}",
        f"{where}; send instead: {end}",
    ):
        with pytest.raises((AssertionError, AttributeError, TypeError)):
            said_to_send(bad)


def single_in(year):
    return json.loads(
        json.dumps(SINGLE["household"]).replace('"2026"', f'"{year}"')
    )


@pytest.mark.parametrize("year", YEARS)
@pytest.mark.parametrize("old", sorted(SEND_INSTEAD))
def test_refuses_an_old_input_and_takes_what_the_message_names(old, year):
    variable = system.variables.get(old)
    entity = "person" if variable is None else variable.entity.key
    entity, value = OLD_SHAPES.get(old, (entity, None))
    household = single_in(year)
    with_value(household, old, entity, str(year), value)
    errors = household_errors(household, year)
    assert len(errors) == 1, errors
    assert f": {old} is " in errors[0]
    benefit = UNEMPLOYMENT_INPUT.match(old)
    sent = said_to_send(errors[0])
    assert sent == (
        REPORT_BENEFITS if benefit and year < 2026 else SEND_INSTEAD[old]
    )
    household = single_in(year)
    for place, names in sent.items():
        for name in names:
            with_value(
                household, name, GROUP_ENTITIES.get(place, "person"), str(year)
            )
    assert household_errors(household, year) == []


def state_unemployment_inputs():
    """Every input defined in a state's unemployment insurance folder."""
    return sorted(
        name
        for name, variable in system.variables.items()
        if variable.is_input_variable()
        and re.search(
            r"/gov/states/[a-z]{2}/\w+/unemployment_insurance/",
            inspect.getfile(type(variable)),
        )
    )


def test_every_unemployment_program_input_follows_the_year_rule():
    """The names the rule matches are the inputs in the states' folders and
    the shared benefit-year start, which the programs alone read."""
    names = state_unemployment_inputs()
    assert len({name[:2] for name in names}) == 51
    assert names == sorted(
        name
        for name, variable in system.variables.items()
        if variable.is_input_variable() and UNEMPLOYMENT_INPUT.match(name)
    )
    readers, folder = set(), "/unemployment_insurance/"
    root = Path(inspect.getfile(system.__class__)).parent
    for path in (root / "variables").rglob("*.py"):
        if BENEFIT_YEAR_START in path.read_text():
            readers.add(path.as_posix())
    readers = {
        p for p in readers if not p.endswith(f"/{BENEFIT_YEAR_START}.py")
    }
    assert readers and all(folder in p for p in readers)


@pytest.mark.parametrize("year", YEARS)
def test_takes_unemployment_program_inputs_only_from_2026(year):
    """policyengine-us counts no state's program before 2026, so the API
    names the inputs it does count."""
    for name in [*state_unemployment_inputs(), BENEFIT_YEAR_START]:
        household = single_in(year)
        with_value(household, name, "person", str(year))
        errors = household_errors(household, year)
        assert len(errors) == (year < 2026), errors
        for error in errors:
            assert f": {name} does not count in {year}; " in error
            assert said_to_send(error) == REPORT_BENEFITS


def test_takes_an_uncounted_unemployment_input_at_its_default():
    """A default says the same as leaving the input out, so a client that
    always sends one is not refused; its type is still checked."""
    for name in [*state_unemployment_inputs(), BENEFIT_YEAR_START]:
        variable = system.variables[name]
        for year in YEARS:
            household = single_in(year)
            record = household["people"]["adult-1"]
            record[name] = {str(year): variable.default_value}
            assert household_errors(household, year) == []
            record[name] = {str(year): None}
            assert household_errors(household, year)
            record[name] = {str(year + 1): variable.default_value}
            assert household_errors(household, year)
    for name, wrong in {
        "ny_ui_base_period_wages": False,
        "ct_ui_in_loco_parentis_claimant_id": 0,
    }.items():
        household = single_in(2025)
        household["people"]["adult-1"][name] = {"2025": wrong}
        assert household_errors(household, 2025), name


def test_bunching_takes_the_inputs_that_count_next_year():
    """A bunching request also models the next year, so it takes the inputs
    if either year counts them, and names their successors for old ones."""
    for name in [*state_unemployment_inputs(), BENEFIT_YEAR_START]:
        for year in YEARS:
            household = single_in(year)
            with_value(household, name, "person", str(year))
            errors = household_errors(household, year, also_next_year=True)
            assert len(errors) == (year < 2025), errors
    old = "pa_uc_credit_weeks"
    household = single_in(2025)
    with_value(household, old, "person", "2025")
    (error,) = household_errors(household, 2025, also_next_year=True)
    assert said_to_send(error) == SEND_INSTEAD[old]


def test_a_2025_bunching_request_counts_a_state_benefit_in_2026():
    claim = {
        "weeks_unemployed": 11,
        "ok_ui_base_period_wages": 36_000,
        "ok_ui_high_quarter_wages": 10_000,
        "ok_ui_base_period_taxable_wages": 28_200,
        "ok_ui_high_quarter_taxable_wages": 9_000,
    }

    def savings(bunching=True, **inputs):
        household = single_in(2025)
        household["households"]["household"]["state_name"] = {"2025": "OK"}
        household["people"]["adult-1"].update(
            {name: {"2025": value} for name, value in inputs.items()}
        )
        body = {"household": household, "donation_amount": 1_000, "year": 2025}
        return client.post("/api/savings", json=dict(body, bunching=bunching))

    without = savings(weeks_unemployed=11).json()
    response = savings(**claim)
    assert response.status_code == 200, response.text
    with_claim = response.json()
    assert with_claim["baseline_net_tax"] == pytest.approx(
        without["baseline_net_tax"], abs=TOLERANCE
    )
    change = (
        with_claim["bunching"]["next_year_baseline_net_tax"]
        - without["bunching"]["next_year_baseline_net_tax"]
    )
    # The $3,910 benefit, less the tax on it.
    assert -3_910 < change < -2_500

    refused = savings(bunching=False, **claim)
    assert refused.status_code == 422
    message = refused.json()["detail"][0]["msg"]
    assert message.count("does not count in 2025") == 4


@pytest.mark.parametrize(
    "amount", [1e12, float("inf")], ids=["too large", "infinite"]
)
def test_endpoint_rejects_an_unbounded_gift(amount):
    response = client.post(
        "/api/calculate",
        content=json.dumps(
            {
                "household": SINGLE["household"],
                "donation_amount": amount,
                "year": 2026,
            }
        ),
        headers={"content-type": "application/json"},
    )
    assert response.status_code == 422, response.text


MARRIED = BY_NAME[
    "married Californians with two children and investment income"
]["request"]["household"]


def split_total(total, component):
    """The married household with a total on one adult and its component
    on the other."""
    household = copy.deepcopy(MARRIED)
    first, second = (
        household["people"]["adult-1"],
        household["people"]["adult-2"],
    )
    for record in (first, second):
        record.pop(total, None)
        record.pop(component, None)
    first[total] = {"2026": 150_000}
    second[component] = {"2026": 100_000}
    return household


@pytest.mark.parametrize("total,component", sorted(MOVED_TOTALS.items()))
def test_rejects_a_total_and_its_component_on_different_people(
    total, component
):
    errors = household_errors(split_total(total, component), 2026)
    assert any(f"is set from {total}" in e for e in errors), errors


@pytest.mark.parametrize(
    "total,component",
    [
        ("employment_income", "employment_income_before_lsr"),
        ("self_employment_income", "self_employment_income_before_lsr"),
        (
            "long_term_capital_gains",
            "long_term_capital_gains_before_response",
        ),
    ],
)
def test_a_total_and_its_component_combine_by_person(total, component):
    """policyengine-us keeps each person's own amount for these pairs. The
    API still asks for one name, so that every pair follows one rule; the
    Social Security pairs below still lose an amount."""
    sim = Simulation(situation=split_total(total, component))
    assert list(sim.calculate(component, 2026)[:2]) == [150_000, 100_000]


def test_a_benefit_overrides_its_reported_input_on_everyone():
    """Why a component and its ``_reported`` input are refused together:
    sent with that input anywhere, the component stays a final override for
    the whole household, so the second adult's benefit is lost."""
    household = split_total(
        "social_security_retirement", "social_security_retirement_reported"
    )
    sim = Simulation(situation=household)
    benefits = sim.calculate("social_security_retirement", 2026)
    assert list(benefits[:2]) == [150_000, 0]


@pytest.mark.parametrize(
    "body",
    [
        # An escaped lone surrogate, which UTF-8 can't encode.
        b'{"household": {"people": {"\\ud800": {}}}, '
        b'"donation_amount": 1, "year": 2026}',
        b'{"income": {"wages_and_salaries": 1}, "state_code": "TX", '
        b'"donation_amount": "\\ud800", "year": 2026}',
    ],
    ids=["in a person's id", "as the gift"],
)
def test_422_reports_a_lone_surrogate(body):
    response = client.post(
        "/api/calculate",
        content=body,
        headers={"content-type": "application/json"},
    )
    assert response.status_code == 422, response.text
    assert "\\ud800" in response.text


def test_422_echoes_a_deeply_nested_input_without_failing():
    nested = "[" * 3000 + "]" * 3000
    body = (
        '{"household": {"people": {"a": {"age": {"2026": '
        + nested
        + '}}}}, "donation_amount": 1, "year": 2026}'
    )
    response = client.post(
        "/api/calculate",
        content=body,
        headers={"content-type": "application/json"},
    )
    assert response.status_code == 422, response.text[:200]
    assert '"..."' in response.text


def test_printable_carries_anything_as_json():
    class Unprintable:
        def __str__(self):
            raise RuntimeError

    value = {
        "bytes": b"\xff",
        "complex": complex(1, 2),
        "object": Unprintable(),
        "set": {float("nan")},
        "surrogate": "\ud800",
        1: [float("-inf"), (True, None, 10**400)],
        Unprintable(): 10**5000,
    }
    text = json.dumps(_printable(value), allow_nan=False)
    text.encode("utf-8")
    assert json.loads(text)["1"] == ["-inf", [True, None, 10**400]]
    assert json.loads(text)["object"] == "<Unprintable>"
    assert json.loads(text)["<Unprintable>"] == "<class 'int'>"


def test_axis_varies_only_the_donor():
    """Each cell of the axis simulation gives only its first person a gift."""
    request = BY_NAME[
        "married Californians with two children and investment income"
    ]["request"]
    situation = situation_from_household(request["household"], 2026, 10_000)
    sim = Simulation(situation=situation)
    gifts = sim.calculate(DONATION_VARIABLE, 2026).reshape(-1, 4)
    assert (gifts[:, 1:] == 0).all()
    assert gifts[:, 0].max() > 0


def test_single_parent_matches_the_legacy_request():
    """Head of household, where the two shapes lay out marital units most
    differently: legacy puts everyone in one unit, the wizard one each."""
    household = copy.deepcopy(SINGLE["household"])
    for child in ("dependent-1", "dependent-2"):
        household["people"][child] = {
            "age": {"2026": 10},
            "is_tax_unit_dependent": {"2026": True},
        }
        for collection in ("families", "tax_units", "spm_units", "households"):
            next(iter(household[collection].values()))["members"].append(child)
    new = client.post(
        "/api/calculate",
        json={"household": household, "donation_amount": 15_000, "year": 2026},
    ).json()
    old = client.post(
        "/api/calculate",
        json={
            "income": {"wages_and_salaries": 150_000},
            "state_code": "NY",
            "num_children": 2,
            "donation_amount": 15_000,
            "year": 2026,
        },
    ).json()
    for key in ("baseline_net_tax", "tax_savings", "baseline_net_income"):
        assert new[key] == pytest.approx(old[key], abs=TOLERANCE), key


def test_fixtures_have_no_errors():
    for fixture in FIXTURES:
        request = fixture["request"]
        assert household_errors(request["household"], request["year"]) == []


@pytest.mark.parametrize(
    "body",
    [
        {"household": SINGLE["household"], "donation_amount": 1, "year": 2027},
        {
            "household": SINGLE["household"],
            "income": {"wages_and_salaries": 1},
            "state_code": "NY",
            "donation_amount": 1,
            "year": 2026,
        },
        {"donation_amount": 1, "year": 2026},
        {
            "household": SINGLE["household"],
            "is_married": False,
            "donation_amount": 1,
            "year": 2026,
        },
    ],
    ids=["wrong year", "both shapes", "neither shape", "legacy field too"],
)
def test_endpoint_rejects_bad_requests(body):
    response = client.post("/api/calculate", json=body)
    assert response.status_code == 422, response.text


def test_target_donation_accepts_a_household():
    response = client.post(
        "/api/target-donation",
        json={
            "household": SINGLE["household"],
            "year": 2026,
            "target_reduction": 5_000,
        },
    )
    assert response.status_code == 200, response.text
    assert response.json()["required_donation"] > 0
