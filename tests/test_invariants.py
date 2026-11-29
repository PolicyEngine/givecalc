"""Properties of the sampled childless legacy-request households.

Invariants:
- Accounting: net income after the gift equals baseline net income minus
  the gift plus the tax savings.
- Bounds and monotonicity are checked only for this restricted sample of
  states and childless households. They are not universal: childcare-credit
  interactions can make savings negative or larger than the gift (see
  test_savings_wizard.py).
- Monotonicity allows one rise on a Colorado or Minnesota curve, where
  policyengine-us makes an itemization choice that ignores the state's
  subtraction for non-itemizers (see ITEMIZATION_CHOICE_CLIFF_STATES).
  test_known_itemization_cliffs fails once policyengine-us fixes that, so
  the allowance can go.
- Differential: the vectorized curve and a single-point simulation agree at
  every grid point, since both evaluate the same household.
"""

import pytest
from fastapi.testclient import TestClient
from hypothesis import HealthCheck, example, given, settings
from hypothesis import strategies as st

from api.main import app
from givecalc import create_situation
from givecalc.calculations.tax import calculate_donation_metrics

client = TestClient(app)

# Float32 simulation outputs carry cents of noise at these magnitudes.
TOLERANCE = 1.0

# Net tax jumps up where policyengine-us flips an itemization choice that
# ignores a state subtraction for non-itemizers. A taxpayer would elect the
# cheaper treatment, so the law sets no such cliff. The choice flips at most
# once as the gift rises, so a curve in these states may rise once.
# - Colorado: tax_unit_itemizes compares federal income tax alone, but
#   itemizing federally forfeits the subtraction for contributions over $500
#   (C.R.S. 39-22-104(4)(m)(I); 2025 DR 0104AD, line 12). Federal itemizing
#   is an election (26 U.S.C. 63(e)).
# - Minnesota: mn_itemizing compares itemized and standard deductions alone,
#   but only non-itemizers subtract half of contributions over $500
#   (Minn. Stat. 290.0132, subd. 7 and subd. 19(b)).
# Upstream: PolicyEngine/policyengine-us#11282.
ITEMIZATION_CHOICE_CLIFF_STATES = {"CO", "MN"}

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
    # Monotonicity along the curve, but for one itemization cliff in
    # ITEMIZATION_CHOICE_CLIFF_STATES.
    taxes = [point["net_tax"] for point in r["curve"]]
    rises = [b - a for a, b in zip(taxes, taxes[1:]) if b > a + TOLERANCE]
    allowed = int(h["state_code"] in ITEMIZATION_CHOICE_CLIFF_STATES)
    assert len(rises) <= allowed, rises


@pytest.mark.parametrize(
    "h",
    [
        pytest.param(CO_CLIFF, id="CO-federal-choice"),
        pytest.param(MN_CLIFF, id="MN-state-choice"),
    ],
)
def test_known_itemization_cliffs(h):
    response = client.post("/api/calculate", json=request_for(h))
    assert response.status_code == 200, response.text
    taxes = [point["net_tax"] for point in response.json()["curve"]]
    rises = [b - a for a, b in zip(taxes, taxes[1:]) if b > a + TOLERANCE]
    # Fails once policyengine-us counts the state subtraction in its
    # itemization choice: then drop ITEMIZATION_CHOICE_CLIFF_STATES.
    assert rises, "cliff gone; drop ITEMIZATION_CHOICE_CLIFF_STATES"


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
