"""What GiveCalc sends policyengine-us keeps the meaning GiveCalc gives it.

A policyengine-us release can turn an input into a formula, move a total
onto another input, or count a new program in a household total. These
tests fail when that happens, so a version bump cannot change an answer
silently.
"""

import copy

import pytest
from policyengine_us import Simulation
from policyengine_us.system import system
from policyengine_us.variables.gov.simulation.behavioral_response_measurements import (
    PRE_RESPONSE_INPUTS,
)

from givecalc.calculations.tax import calculate_donation_metrics
from givecalc.core.household import (
    MOVED_TOTALS,
    WIZARD_COMPUTED_INPUTS,
    _period_error,
    donation_axes,
)

# Every variable the vendored wizard's V1 adapter can emit, and its entity.
WIZARD_VARIABLES = {
    "age": "person",
    "is_tax_unit_dependent": "person",
    "is_disabled": "person",
    "is_blind": "person",
    "is_full_time_college_student": "person",
    "is_pregnant": "person",
    "is_incapable_of_self_care": "person",
    "takes_up_ssi_if_eligible": "person",
    "employment_income": "person",
    "tip_income": "person",
    "treasury_tipped_occupation_code": "person",
    "self_employment_income": "person",
    "social_security_retirement": "person",
    "social_security_disability": "person",
    "ssi": "person",
    "taxable_private_pension_income": "person",
    "taxable_public_pension_income": "person",
    "qualified_dividend_income": "person",
    "non_qualified_dividend_income": "person",
    "short_term_capital_gains": "person",
    "long_term_capital_gains": "person",
    "taxable_interest_income": "person",
    "rental_income": "person",
    "unemployment_compensation": "person",
    "child_support_received": "person",
    "miscellaneous_income": "person",
    "home_mortgage_interest": "person",
    "real_estate_taxes": "person",
    "spm_unit_pre_subsidy_childcare_expenses": "spm_unit",
    "state_name": "household",
    "county": "household",
}


@pytest.mark.parametrize("name,entity", sorted(WIZARD_VARIABLES.items()))
@pytest.mark.parametrize("year", ["2026", "2027"])
def test_wizard_variables_stay_inputs(name, entity, year):
    variable = system.variables[name]
    assert variable.entity.key == entity
    assert variable.is_input_variable() or name in WIZARD_COMPUTED_INPUTS
    assert _period_error(variable, year) is None


def test_moved_totals_cover_every_accepted_pre_response_total():
    """policyengine-us moves these totals onto inputs for the whole
    household; GiveCalc must guard each one it accepts."""
    for total, component in PRE_RESPONSE_INPUTS.items():
        variable = system.variables[total]
        if variable.is_input_variable() or total in WIZARD_COMPUTED_INPUTS:
            assert MOVED_TOTALS.get(total) == component, total


def _nevada_single(wages):
    ids = ["adult-1"]
    return {
        "people": {
            "adult-1": {
                "age": {"2026": 40},
                "is_tax_unit_dependent": {"2026": False},
                "employment_income": {"2026": wages},
            }
        },
        "families": {"family": {"members": ids[:]}},
        "marital_units": {},
        "tax_units": {"tax_unit": {"members": ids[:]}},
        "spm_units": {"spm_unit": {"members": ids[:]}},
        "households": {
            "household": {"members": ids[:], "state_name": {"2026": "NV"}}
        },
    }


def test_net_tax_leaves_out_the_premium_tax_credit():
    """A $50,000 Nevada earner qualifies for a premium tax credit in the
    model; GiveCalc's net tax and net income leave it out."""
    household = _nevada_single(50_000)
    simulation = Simulation(situation=copy.deepcopy(household))
    credit = float(
        simulation.calculate("premium_tax_credit_in_force", 2026).sum()
    )
    assert credit > 0
    situation = copy.deepcopy(household)
    situation["axes"] = donation_axes(2026, 1)
    metrics = calculate_donation_metrics(situation, 0)
    household_tax = float(simulation.calculate("household_tax", 2026)[0])
    benefits = float(simulation.calculate("household_benefits", 2026)[0])
    net_income = float(simulation.calculate("household_net_income", 2026)[0])
    assert float(metrics["baseline_income_tax"][0]) == pytest.approx(
        household_tax - benefits + credit, abs=0.01
    )
    assert float(metrics["baseline_net_income"][0]) == pytest.approx(
        net_income - credit, abs=0.01
    )
