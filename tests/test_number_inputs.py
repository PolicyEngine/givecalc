"""Every declared number in a request must be a number within limits.

Nothing here runs a simulation: request bodies are checked by their schemas
and ``household_errors``, and the endpoint test replaces what comes after
them.

Invariants:
- Every declared number field of every request body refuses text that isn't a
  number, refuses infinity and NaN, written as text or as a JSON number, and
  refuses numbers above its documented limit, which it takes.
- Text passes for a household variable only if the variable holds text, or
  names one of an enum's values.
- Text anywhere a household value goes is refused, whatever its nesting.
- Numbers, and in the typed fields text that writes one, still pass.
- Each calculation endpoint answers 422, naming the field, before it builds a
  situation.
"""

import copy
import json
import math
import os
import typing
from enum import Enum
from pathlib import Path

import pytest
from fastapi.routing import APIRoute
from fastapi.testclient import TestClient
from pydantic import BaseModel, ValidationError

os.environ.setdefault("USE_MODAL", "false")

from policyengine_us.system import system  # noqa: E402

import api.main as main  # noqa: E402
from givecalc.core.household import (  # noqa: E402
    _type_error,
    household_errors,
)

client = TestClient(main.app)

NOT_NUMBERS = ["abc", "12 apples", "1,200", "", " ", "nan", "inf", "-inf"]
NOT_FINITE = [math.inf, -math.inf, math.nan, "Infinity", "1e999"]
TOO_LARGE = [1_000_000_001, 1e40, 1e308, "1e308"]
# The limits the README gives, written out so that a change to one shows here.
LIMIT = 1_000_000_000
LOWER_LIMITS = {
    "wages_and_salaries": 10_000_000,
    "employment_income": 10_000_000,
    "num_children": 20,
}

HOUSEHOLD = json.loads(
    (Path(__file__).parent / "fixtures" / "wizard_households.json").read_text()
)[0]["request"]["household"]
US = {"household": HOUSEHOLD, "year": 2026}
LEGACY = {"income": {}, "state_code": "CA", "year": 2026}
UK = {"income": {}, "gift_aid": 100, "year": 2026}
# A valid body for each endpoint that takes one, and the field that says
# how much is given.
BODIES = {
    "/api/calculate": [
        {**US, "donation_amount": 100},
        {**LEGACY, "deductions": {}, "donation_amount": 100},
    ],
    "/api/savings": [
        {**US, "donation_amount": 100},
        {**LEGACY, "deductions": {}, "donation_amount": 100},
    ],
    "/api/target-donation": [
        {**US, "target_reduction": 100},
        {**LEGACY, "deductions": {}, "target_reduction": 100},
    ],
    "/api/uk/calculate": [UK],
    "/api/uk/savings": [UK],
}


def request_models() -> dict:
    """The body model of each endpoint that takes a body."""
    return {
        route.path: route.body_field.field_info.annotation
        for route in main.app.routes
        if isinstance(route, APIRoute) and route.body_field is not None
    }


def types_in(annotation) -> set:
    """``annotation`` and the types inside it, such as Optional's."""
    inside = typing.get_args(annotation)
    return {annotation}.union(*(types_in(item) for item in inside))


def number_fields(model, path=()) -> list:
    """The path of each int or float field, nested models included."""
    found = []
    for name, field in model.model_fields.items():
        types = types_in(field.annotation)
        if types & {int, float}:
            found.append((*path, name))
        for part in types:
            if isinstance(part, type) and issubclass(part, BaseModel):
                found += number_fields(part, (*path, name))
    return found


def with_field(body: dict, path: tuple, value) -> dict:
    body = copy.deepcopy(body)
    record = body
    for key in path[:-1]:
        record = record[key]
    record[path[-1]] = value
    return body


def body_for(endpoint: str, path: tuple) -> dict:
    """A valid body that may carry the field at ``path``."""
    legacy = path[0] in {"income", "deductions", "num_children"}
    return BODIES[endpoint][-1 if legacy else 0]


FIELDS = [
    (endpoint, path)
    for endpoint, model in request_models().items()
    for path in number_fields(model)
]


def test_covers_every_endpoint_that_takes_a_body():
    assert set(request_models()) == set(BODIES)
    paths = {path for _, path in FIELDS}
    assert {
        ("donation_amount",),
        ("target_reduction",),
        ("gift_aid",),
        ("year",),
        ("num_children",),
        ("income", "tips"),
        ("income", "employment_income"),
        ("deductions", "casualty_loss"),
    } <= paths
    for endpoint, bodies in BODIES.items():
        for body in bodies:
            request_models()[endpoint].model_validate(body)


@pytest.mark.parametrize("endpoint,path", FIELDS)
def test_number_fields_take_only_numbers_within_limits(endpoint, path):
    model = request_models()[endpoint]
    body = body_for(endpoint, path)
    for value in NOT_NUMBERS + NOT_FINITE + TOO_LARGE:
        with pytest.raises(ValidationError) as refusal:
            model.model_validate(with_field(body, path, value))
        assert {error["loc"] for error in refusal.value.errors()} == {path}

    number = 2026 if path == ("year",) else 12
    for value in (number, float(number), str(number)):
        request = model.model_validate(with_field(body, path, value))
        for key in path:
            request = getattr(request, key)
        assert request == number and not isinstance(request, str)

    if path != ("year",):
        limit = LOWER_LIMITS.get(path[-1], LIMIT)
        model.model_validate(with_field(body, path, limit))
        with pytest.raises(ValidationError) as refusal:
            model.model_validate(with_field(body, path, limit + 1))
        assert {error["loc"] for error in refusal.value.errors()} == {path}


@pytest.mark.parametrize("text", NOT_NUMBERS)
def test_only_text_variables_take_text(text):
    takes_text = {
        name
        for name, variable in system.variables.items()
        if _type_error(variable, text) is None
    }
    for name in takes_text:
        variable = system.variables[name]
        if issubclass(variable.value_type, Enum):
            assert text in variable.possible_values.__members__, name
        else:
            assert variable.value_type is str, name


@pytest.mark.parametrize("text", NOT_NUMBERS)
@pytest.mark.parametrize(
    "place",
    [
        lambda text: {"2026": text},
        lambda text: {"2026": [text]},
        lambda text: {"2026": {"2026": text}},
        lambda text: {"2026": 1, "2025": text},
        lambda text: [text],
        lambda text: text,
    ],
    ids=["value", "list", "nested", "other year", "bare list", "bare"],
)
def test_household_refuses_text_for_a_number(place, text):
    household = copy.deepcopy(HOUSEHOLD)
    donor = next(iter(household["people"].values()))
    donor["age"] = place(text)
    assert household_errors(household, 2026)

    donor["age"] = {"2026": 40}
    assert household_errors(household, 2026) == []


def test_household_amounts_have_the_same_limit():
    household = copy.deepcopy(HOUSEHOLD)
    donor = next(iter(household["people"].values()))
    donor["employment_income"] = {"2026": LIMIT}
    assert household_errors(household, 2026) == []

    donor["employment_income"] = {"2026": LIMIT + 1}
    assert household_errors(household, 2026)


@pytest.mark.parametrize(
    "endpoint,path",
    [
        ("/api/calculate", ("income", "tips")),
        ("/api/savings", ("deductions", "casualty_loss")),
        ("/api/target-donation", ("income", "interest_income")),
        ("/api/uk/calculate", ("income", "self_employment_income")),
        ("/api/uk/savings", ("gift_aid",)),
        ("/api/calculate", ("household", "people")),
        ("/api/savings", ("household", "people")),
        ("/api/target-donation", ("household", "people")),
    ],
)
@pytest.mark.parametrize("value", ["abc", "nan", "inf", math.inf, 1e308])
def test_endpoints_answer_422_before_a_situation(
    endpoint, path, value, monkeypatch
):
    def reached(*args, **kwargs):
        raise AssertionError("an invalid number got past the schema")

    monkeypatch.setattr(main, "us_situation", reached)
    monkeypatch.setattr(main, "uk_situation", reached)
    if path == ("household", "people"):
        path = (*path, next(iter(HOUSEHOLD["people"])), "age", "2026")
    body = with_field(body_for(endpoint, path), path, value)

    # json.dumps writes infinity, which the client's own encoder refuses.
    response = client.post(
        endpoint,
        content=json.dumps(body),
        headers={"content-type": "application/json"},
    )

    assert response.status_code == 422, response.text
    (error,) = response.json()["detail"]
    if path[0] == "household":
        assert error["loc"] == ["body"]
        assert ".".join(path[1:-1]) in error["msg"]
    else:
        assert error["loc"] == ["body", *path]
