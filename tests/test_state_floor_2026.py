"""2026 state charitable savings in three states whose law has no 0.5% floor.

The federal 0.5%-of-AGI floor on itemized charitable deductions (26 U.S.C.
170(b)(1)(I), from 2026) does not reach Massachusetts, Wisconsin or Arkansas:
each follows an earlier Internal Revenue Code for its charitable deduction
or credit (Massachusetts the January 1, 2024 Code, TIR 26-4; Wisconsin the
Code as of December 31, 2022, Tax Bulletin 234 item 8; Arkansas section 170
as of January 1, 2019, Ark. Code 26-51-419). policyengine-us 2.154.5
stopped applying the floor in all three (policyengine-us#11256, #11257,
#11259). The expected figures are the law audit's in
PolicyEngine/state-charitable-deductions-2026 (results/law-cases.csv); each
is the gift times the state's rate:

- Massachusetts, 5%: $1,000 saves $50 for a $75,000 single filer who takes
  the federal standard deduction, and for a $200,000 single filer who
  itemizes ($20,000 mortgage interest, $8,000 real estate tax).
- Wisconsin, 5% itemized deduction credit: $1,000 saves $50 for the itemizer.
- Arkansas, 3.7% top rate: $1,000 saves $37 for the itemizer.

Under the floor the model gave $31.25 and $0 in Massachusetts and $0 in the
other two.
"""

import pytest
from policyengine_us import Simulation

YEAR = 2026


def situation(state, wages, gift, itemizer):
    person = {
        "age": {YEAR: 40},
        "employment_income": {YEAR: wages},
        "charitable_cash_donations": {YEAR: gift},
    }
    if itemizer:
        person["home_mortgage_interest"] = {YEAR: 20_000}
        person["real_estate_taxes"] = {YEAR: 8_000}
    return {
        "people": {"you": person},
        "tax_units": {"tax_unit": {"members": ["you"]}},
        "spm_units": {"spm_unit": {"members": ["you"]}},
        "families": {"family": {"members": ["you"]}},
        "marital_units": {"marital_unit": {"members": ["you"]}},
        "households": {
            "household": {"members": ["you"], "state_name": {YEAR: state}}
        },
    }


def state_tax(state, wages, gift, itemizer):
    sim = Simulation(situation=situation(state, wages, gift, itemizer))
    return float(sim.calculate("state_income_tax", YEAR).sum())


@pytest.mark.parametrize(
    "state, wages, itemizer, expected",
    [
        ("MA", 75_000, False, 50.00),
        ("MA", 200_000, True, 50.00),
        ("WI", 200_000, True, 50.00),
        ("AR", 200_000, True, 37.00),
    ],
)
def test_no_federal_floor_in_state_charitable_deduction(
    state, wages, itemizer, expected
):
    saving = state_tax(state, wages, 0, itemizer) - state_tax(
        state, wages, 1_000, itemizer
    )
    assert saving == pytest.approx(expected, abs=0.01)


@pytest.mark.parametrize(
    "gift, expected",
    [
        (90_000, 4_500),
        (100_000, 5_000),
        (101_000, 5_000),
        (120_000, 5_000),
    ],
)
def test_wisconsin_counts_cash_gifts_up_to_half_of_agi(gift, expected):
    """Wisconsin's 2026 ceiling is 50% of AGI (Tax Bulletin 234, item 8), and
    the credit is 5% of the gift that counts. At the federal 60% ceiling the
    model gave $5,050 at $101,000 and $6,000 at $120,000
    (policyengine-us#11344)."""
    saving = state_tax("WI", 200_000, 0, False) - state_tax(
        "WI", 200_000, gift, False
    )
    assert saving == pytest.approx(expected, abs=0.01)
