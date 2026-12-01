"""The "Saved on the next $1" rate is the forward rate at the gift.

/api/calculate's ``marginal_savings_rate`` is what the next dollars of a
gift save: (net tax at the gift - net tax a window above it) / the window,
from two point runs. The window is ``NEXT_DOLLARS``, wider for a net tax
large enough that float32 rounding would show (``next_dollar_window``).

The rate used to be the donation sweep's central difference at the
nearest grid point, which averages the rates on either side of a kink. A gift that sits on a kink,
such as $1,000 for a single filer who takes the standard deduction (the
26 U.S.C. 170(p) cap), then showed a rate it gets on neither side.

The households are those of GiveCalc's Giving Tuesday 2026 posts: a single
30-year-old with $75,000 in wages, built as the wizard builds it, giving
$1,000 in 2026. In Texas the next dollar saves nothing: the 170(p)
deduction is used up, and Texas has no income tax. In Massachusetts it
saves 5%, the Part B charitable deduction. The live site showed 14.7% and
19.7% (2026-12-01).

Invariants:
- On a kink, the rate is the right-hand rate: TX 0%, MA 5% for a single
  filer at $1,000 and a joint filer at $2,000.
- Off a kink, the rate is the bracket's: 22% federal for the Texan at
  $500, below the cap.
- Identity: the rate equals the change in /api/savings' tax savings from
  the gift to the gift plus ``NEXT_DOLLARS``, divided by ``NEXT_DOLLARS``.
- Rounding: the window is at least ``SPACINGS_PER_WINDOW`` float32 spacings
  of the net tax, so a $100 million earner's 35% (37% less the 2/37
  limit) reads 35%, not the 32% a $100 window gave.
"""

import copy

import numpy as np
import pytest
from fastapi.testclient import TestClient

from api.main import (
    NEXT_DOLLARS,
    SPACINGS_PER_WINDOW,
    app,
    next_dollar_window,
)
from api.simulations import clear_caches

client = TestClient(app)


def wizard_body(state, gift, wages=75_000, married=False, year=2026):
    """The request the wizard sends for a 30-year-old earner (and spouse)."""
    y = str(year)
    members = ["adult-1", "adult-2"] if married else ["adult-1"]
    people = {
        member: {"age": {y: 30}, "is_tax_unit_dependent": {y: False}}
        for member in members
    }
    people["adult-1"]["employment_income"] = {y: wages}
    return {
        "donation_amount": gift,
        "year": year,
        "household": {
            "people": people,
            "families": {"family": {"members": members}},
            "marital_units": (
                {"marital_unit": {"members": members}} if married else {}
            ),
            "tax_units": {"tax_unit": {"members": members}},
            "spm_units": {"spm_unit": {"members": members}},
            "households": {
                "household": {"members": members, "state_name": {y: state}}
            },
        },
    }


def post(path, body):
    response = client.post(path, json=body)
    assert response.status_code == 200, response.text
    return response.json()


def rate(body):
    clear_caches()
    return post("/api/calculate", body)["marginal_savings_rate"]


@pytest.mark.parametrize(
    "state,married,gift,expected",
    [
        # On the 170(p) cap ($1,000 single, $2,000 joint): federal 0%.
        ("TX", False, 1_000, 0.0),
        ("MA", False, 1_000, 0.05),
        ("TX", True, 2_000, 0.0),
        ("MA", True, 2_000, 0.05),
        # Below the cap: the 22% bracket, and no Texas income tax.
        ("TX", False, 500, 0.22),
    ],
    ids=[
        "TX single at the $1,000 cap",
        "MA single at the $1,000 cap",
        "TX joint at the $2,000 cap",
        "MA joint at the $2,000 cap",
        "TX single below the cap",
    ],
)
def test_next_dollar_rate_is_the_forward_rate(state, married, gift, expected):
    wages = 120_000 if married else 75_000
    body = wizard_body(state, gift, wages=wages, married=married)
    assert rate(body) == pytest.approx(expected, abs=0.001)


@pytest.mark.parametrize("state", ["TX", "MA"])
def test_next_dollar_rate_matches_the_savings_endpoint(state):
    body = wizard_body(state, 1_000)
    more = copy.deepcopy(body)
    more["donation_amount"] += NEXT_DOLLARS
    clear_caches()
    savings = post("/api/savings", body)["tax_savings"]
    savings_more = post("/api/savings", more)["tax_savings"]
    assert rate(body) == pytest.approx(
        (savings_more - savings) / NEXT_DOLLARS, abs=1e-6
    )


@pytest.mark.parametrize(
    "net_tax,window",
    [
        (13_187.50, 100),
        (-5_000, 100),
        (524_287, 100),
        (524_288, 125),
        (3_800_000, 500),
        (39_000_000, 8_000),
    ],
)
def test_window_grows_with_the_float32_spacing(net_tax, window):
    assert next_dollar_window(net_tax) == window
    spacing = float(np.spacing(np.float32(abs(net_tax))))
    assert next_dollar_window(net_tax) >= SPACINGS_PER_WINDOW * spacing


def test_a_large_tax_bill_gets_a_wider_window():
    """Net tax near $39 million: float32 spacing is $4, so a $100 window
    read 32%. The top bracket's 37%, less the 2/37 limit on itemized
    deductions, is 35%."""
    body = wizard_body("TX", 1_000_000, wages=100_000_000)
    assert rate(body) == pytest.approx(0.35, abs=0.002)
