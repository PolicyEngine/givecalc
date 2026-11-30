"""Properties of the sampled childless legacy-request households.

Invariants:
- Accounting: net income after the gift equals baseline net income minus
  the gift plus the tax savings.
- Bounds and monotonicity are checked only for this restricted sample of
  states and childless households. They are not universal: childcare-credit
  interactions can make savings negative or larger than the gift (see
  test_savings_wizard.py).
- Monotonicity allows one rise on a Colorado or Minnesota curve, and only
  between two curve points where policyengine-us switches the state's
  itemization choice to itemizing, a choice that ignores the state's
  subtraction for non-itemizers (see ITEMIZATION_CHOICE). The rise can be
  no larger than the state income tax increase across those two points.
  test_known_itemization_cliffs fails once policyengine-us fixes that, so
  the allowance can go.
- Differential: the vectorized curve and a single-point simulation agree at
  every grid point, since both evaluate the same household.
"""

import numpy as np
import pytest
from fastapi.testclient import TestClient
from hypothesis import HealthCheck, example, given, settings
from hypothesis import strategies as st
from policyengine_us import Simulation

from api.main import app, us_situation
from api.schemas import CalculateRequest
from givecalc import create_situation
from givecalc.calculations.tax import calculate_donation_metrics

client = TestClient(app)

# Float32 simulation outputs carry cents of noise at these magnitudes.
TOLERANCE = 1.0

# Net tax jumps up where policyengine-us switches an itemization choice to
# itemizing, because the choice ignores a state subtraction for
# non-itemizers. A taxpayer would elect the cheaper treatment, so the law
# sets no such cliff. A curve in these states may rise once, where its
# choice switches to itemizing.
# - Colorado: tax_unit_itemizes compares federal income tax alone, but
#   itemizing federally forfeits the subtraction for contributions over $500
#   (C.R.S. 39-22-104(4)(m)(I); 2025 DR 0104AD, line 12). Federal itemizing
#   is an election (26 U.S.C. 63(e)).
# - Minnesota: mn_itemizing compares itemized and standard deductions alone,
#   but only non-itemizers subtract half of contributions over $500
#   (Minn. Stat. 290.0132, subd. 7 and subd. 19(b)).
# Upstream: PolicyEngine/policyengine-us#11282.
ITEMIZATION_CHOICE = {"CO": "tax_unit_itemizes", "MN": "mn_itemizing"}

# Federal itemizing saves $0.04 and costs $388 of Colorado tax at a $9,320
# gift.
CO_CLIFF = {
    "wages": 25_532,
    "is_married": False,
    "state_code": "CO",
    "mortgage_interest": 0,
    "real_estate_taxes": 6_000,
    "gift_share": 0.36503,  # $9,320, just past the cliff
    "year": 2025,
}
# Minnesota itemizing costs $136 of Minnesota tax at a $6,188 gift.
MN_CLIFF = {
    "wages": 58_790,
    "is_married": True,
    "state_code": "MN",
    "mortgage_interest": 15_000,
    "real_estate_taxes": 18_000,
    "gift_share": 0.105256,  # $6,188, just past the cliff
    "year": 2026,
}

households = st.fixed_dictionaries(
    {
        "wages": st.integers(min_value=20_000, max_value=600_000),
        "is_married": st.booleans(),
        "state_code": st.sampled_from(["CA", "NY", "TX", "CO", "MN", "VT"]),
        "mortgage_interest": st.sampled_from([0, 15_000, 35_000]),
        "real_estate_taxes": st.sampled_from([0, 6_000, 18_000]),
        "gift_share": st.floats(min_value=0.0, max_value=0.5),
        "year": st.sampled_from([2025, 2026]),
    }
)

SETTINGS = settings(
    max_examples=6,
    deadline=None,
    derandomize=True,
    suppress_health_check=[HealthCheck.too_slow],
)


def request_for(h):
    return {
        "income": {"wages_and_salaries": h["wages"]},
        "state_code": h["state_code"],
        "is_married": h["is_married"],
        "num_children": 0,
        "in_nyc": False,
        "donation_amount": round(h["wages"] * h["gift_share"]),
        "deductions": {
            "mortgage_interest": h["mortgage_interest"],
            "real_estate_taxes": h["real_estate_taxes"],
            "casualty_loss": 0,
        },
        "year": h["year"],
    }


def rises(curve):
    """Each rise in net tax between consecutive curve points, as the index
    of the first point and the size of the rise."""
    taxes = [point["net_tax"] for point in curve]
    return [
        (i, b - a)
        for i, (a, b) in enumerate(zip(taxes, taxes[1:]))
        if b > a + TOLERANCE
    ]


def itemization_switch(body, curve):
    """The state's itemization choice and its income tax at each curve
    point, from a simulation of the API's household over its donation
    axis."""
    year = body["year"]
    simulation = Simulation(situation=us_situation(CalculateRequest(**body)))
    donations = simulation.calculate(
        "charitable_cash_donations", year, map_to="tax_unit"
    )
    choice = simulation.calculate(ITEMIZATION_CHOICE[body["state_code"]], year)
    state_tax = simulation.calculate("state_income_tax", year)
    at = [int(np.abs(donations - p["donation"]).argmin()) for p in curve]
    # The same donations as the curve's points.
    assert [float(donations[i]) for i in at] == pytest.approx(
        [p["donation"] for p in curve], abs=0.01
    )
    return [bool(choice[i]) for i in at], [float(state_tax[i]) for i in at]


def check_net_tax_monotone(body, curve):
    """Net tax may rise once, in a state in ITEMIZATION_CHOICE, between two
    curve points where that choice switches to itemizing, and by no more
    than the state income tax rises there. Returns the rises found."""
    found = rises(curve)
    if not found:
        return found
    state = body["state_code"]
    assert state in ITEMIZATION_CHOICE, f"net tax rises in {state}: {found}"
    assert len(found) == 1, f"net tax rises more than once: {found}"
    [(i, size)] = found
    choice, state_tax = itemization_switch(body, curve)
    where = (
        f"net tax rises {size:.2f} from a gift of "
        f"{curve[i]['donation']:.2f} to {curve[i + 1]['donation']:.2f}"
    )
    assert not choice[i] and choice[i + 1], (
        f"{where}, but {ITEMIZATION_CHOICE[state]} does not switch to "
        "itemizing there"
    )
    state_rise = state_tax[i + 1] - state_tax[i]
    assert (
        size <= state_rise + TOLERANCE
    ), f"{where}, more than state income tax ({state_rise:.2f})"
    return found


@SETTINGS
@given(households)
@example(CO_CLIFF)
@example(MN_CLIFF)
def test_calculate_invariants(h):
    body = request_for(h)
    response = client.post("/api/calculate", json=body)
    assert response.status_code == 200, response.text
    r = response.json()
    gift = body["donation_amount"]

    # Accounting identity.
    assert r["net_income_after_donation"] == pytest.approx(
        r["baseline_net_income"] - gift + r["tax_savings"], abs=TOLERANCE
    )
    # Bounds.
    assert -TOLERANCE <= r["tax_savings"] <= gift + TOLERANCE
    # Monotonicity along the curve, but for one itemization cliff.
    check_net_tax_monotone(body, r["curve"])


# On a $1 grid, net tax jumps $388.00 from a $9,319 to a $9,320 gift in
# CO_CLIFF and $136.30 from $6,187 to $6,188 in MN_CLIFF. The curve's grid
# spreads each jump over one interval in which the gift also cuts tax, so
# the curve rises less.
@pytest.mark.parametrize(
    "h, rise",
    [
        pytest.param(CO_CLIFF, 369.70, id="CO-federal-choice"),
        pytest.param(MN_CLIFF, 54.45, id="MN-state-choice"),
    ],
)
def test_known_itemization_cliffs(h, rise):
    body = request_for(h)
    response = client.post("/api/calculate", json=body)
    assert response.status_code == 200, response.text
    curve = response.json()["curve"]
    found = check_net_tax_monotone(body, curve)
    # Fails once policyengine-us counts the state subtraction in its
    # itemization choice: then drop ITEMIZATION_CHOICE.
    assert found, "cliff gone; drop ITEMIZATION_CHOICE"
    [(i, size)] = found
    # The rise spans the fixture's gift, just past the switch.
    gift = body["donation_amount"]
    assert curve[i]["donation"] < gift <= curve[i + 1]["donation"]
    assert size == pytest.approx(rise, rel=0.05)


@SETTINGS
@given(households, st.integers(min_value=0, max_value=1000))
def test_curve_matches_single_point_simulation(h, grid_index):
    situation = create_situation(
        wages_and_salaries=h["wages"],
        is_married=h["is_married"],
        state_code=h["state_code"],
        mortgage_interest=h["mortgage_interest"],
        real_estate_taxes=h["real_estate_taxes"],
        year=h["year"],
    )
    from givecalc.calculations.tax import calculate_donation_effects

    curve = calculate_donation_effects(situation)
    point = curve.iloc[grid_index]
    single = calculate_donation_metrics(
        situation, float(point["charitable_cash_donations"])
    )
    assert float(single["baseline_income_tax"][0]) == pytest.approx(
        float(point["income_tax_after_donations"]), abs=TOLERANCE
    )


def test_target_donation_refines_the_colorado_cliff():
    body = request_for(CO_CLIFF)
    del body["donation_amount"]
    # This target is reachable just above the cliff. The straight line
    # across the cliff overestimates the gift that achieves it.
    target = 9_325
    response = client.post(
        "/api/target-donation", json={**body, "target_reduction": target}
    )
    assert response.status_code == 200, response.text
    assert response.json()["actual_reduction"] == pytest.approx(target, abs=1)
