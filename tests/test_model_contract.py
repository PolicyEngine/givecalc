"""What GiveCalc sends policyengine-us keeps the meaning GiveCalc gives it.

A policyengine-us release can turn an input into a formula, move a total
onto another input, or count a new program in a household total. These
tests fail when that happens, so a version bump cannot change an answer
silently.
"""

import copy
import json
import re
from operator import attrgetter

import pytest
from policyengine_us import Simulation
from policyengine_us.system import system
from policyengine_us.variables.gov.simulation.behavioral_response_measurements import (
    PRE_RESPONSE_INPUTS,
)

from givecalc.calculations.tax import (
    calculate_donation_effects,
    calculate_donation_metrics,
)
from givecalc.core.household import (
    MOVED_TOTALS,
    RENAMED_INPUTS,
    REPLACED_INPUTS,
    REPLACEMENT_HINTS,
    REPORTED_SOURCES,
    WIZARD_COMPUTED_INPUTS,
    _period_error,
    donation_axes,
)
from givecalc.core.simulation import create_donation_simulation

# Every variable the pinned wizard's V1 adapter can emit, and its entity.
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


@pytest.mark.parametrize("name", sorted(REPORTED_SOURCES))
def test_social_security_sources_default_to_reported(name):
    """A household that sends no source gets the one the API takes."""
    variable = system.variables[name]
    assert variable.is_input_variable()
    assert variable.default_value.name == REPORTED_SOURCES[name]


@pytest.mark.parametrize(
    "name,source",
    [
        (name, source)
        for name in sorted(REPORTED_SOURCES)
        for source in system.variables[name].possible_values._member_names_
        if source != REPORTED_SOURCES[name]
    ],
)
def test_other_social_security_sources_raise(name, source):
    """Why the API refuses them. If this fails, policyengine-us computes a
    benefit from that source without calculator inputs, and the API could
    take it. The benefit itself raises, with the source-selection error:
    the calculator covers only retirement and survivor records, and only
    when ``ss_calculator_source`` (off unless sent) matches the source."""
    component = name.removesuffix("_source")
    if component.removeprefix("social_security_") in (
        "retirement",
        "survivors",
    ):
        error = ValueError
        message = "must match the supported ss_calculator_source"
    else:
        error = NotImplementedError
        message = "supports own retirement and restricted survivor records"
    household = _nevada_single(40_000)
    person = household["people"]["adult-1"]
    person["age"] = {"2026": 67}
    person[component] = {"2026": 20_000}
    person[name] = {"2026": source}
    simulation = Simulation(situation=household)
    with pytest.raises(error, match=message):
        simulation.calculate(component, 2026)


# The replaced inputs that were person variables at policyengine-us 2.49.2;
# the others were tax unit variables.
PERSON_AT_2_49_2 = {"de_additions", "ky_additions", "oh_other_add_backs"}


@pytest.mark.parametrize("old,new", sorted(REPLACED_INPUTS.items()))
def test_a_replaced_input_names_an_input_in_its_place(old, new):
    """The API refuses ``old`` and tells the caller to send ``new``: an
    input on the entity ``old`` was on. Where ``old`` remains, it is a total
    that adds ``new``. Any other input the caller can send must be named
    separately in the hint."""
    replacement = system.variables[new]
    assert replacement.is_input_variable()
    assert _period_error(replacement, "2026") is None
    entity = "person" if old in PERSON_AT_2_49_2 else "tax_unit"
    assert replacement.entity.key == entity
    total = system.variables.get(old)
    if total is not None:
        assert not total.is_input_variable()
        assert old not in WIZARD_COMPUTED_INPUTS
        sources = total.adds
        if isinstance(sources, str):
            # New York's additions now come from a dated parameter.
            sources = attrgetter(sources)(system.parameters("2026-01-01"))
        assert new in sources
        others = {
            name
            for name in sources
            if name != new and system.variables[name].is_input_variable()
        }
        if others:
            assert old == "ok_additions"
            assert others == {"form_4972_lumpsum_distributions"}
            assert "form_4972_lumpsum_distributions" in REPLACEMENT_HINTS[old]


OHIO_MILITARY_PAY = (
    "military_retirement_pay",
    "military_retirement_pay_survivors",
)


def test_ohio_hint_names_both_military_pay_inputs():
    """The API's message for the old Ohio deduction input names the two
    person inputs the deduction is computed from."""
    old = "oh_uniformed_services_retirement_income_deduction"
    assert not system.variables[old].is_input_variable()
    for name in OHIO_MILITARY_PAY:
        variable = system.variables[name]
        assert variable.is_input_variable()
        assert variable.entity.key == "person"
        assert _period_error(variable, "2026") is None
    # Whole names, since one is the start of the other.
    hint = REPLACEMENT_HINTS[old]
    assert all(re.search(rf"\b{name}\b", hint) for name in OHIO_MILITARY_PAY)


@pytest.mark.parametrize("name", OHIO_MILITARY_PAY)
def test_ohio_computes_its_uniformed_services_deduction_from_military_pay(
    name,
):
    """Retired pay sent as either input gives an Ohio head the deduction
    the old input used to carry, in full."""
    household = _nevada_single(40_000)
    household["households"]["household"]["state_name"] = {"2026": "OH"}
    household["people"]["adult-1"]["age"] = {"2026": 60}
    household["people"]["adult-1"][name] = {"2026": 20_000}
    simulation = Simulation(situation=household)
    deduction = simulation.calculate(
        "oh_uniformed_services_retirement_income_deduction", 2026
    )
    assert float(deduction.sum()) == pytest.approx(20_000)


# One claim per state whose inputs were renamed, under the old names where
# they changed, and its 2026 benefit: ten paid weeks after a waiting week.
RENAMED_CLAIMS = {
    # (7,500 + 7,000) / 2 / 26 is above the $275 maximum; a third of it is
    # disregarded: 275 - (200 - 91.67), rounded up.
    "AL": (
        1_670,
        {
            "al_ui_base_period_wages": 26_000,
            "al_ui_high_quarter_wages": 7_500,
            "al_ui_second_high_quarter_wages": 7_000,
            "al_ui_weekly_earnings": 200,
        },
    ),
    "NJ": (
        3_278,
        {
            "nj_unemployment_insurance_base_period_wages": 30_000,
            "nj_unemployment_insurance_base_period_weeks": 40,
            "nj_unemployment_insurance_qualifying_dependents": 2,
            "nj_unemployment_insurance_weekly_gross_wages": 300,
        },
    ),
    # 9,000 / 23 a week, rounded down.
    "OK": (
        3_910,
        {
            "ok_ui_base_period_total_wages": 36_000,
            "ok_ui_high_quarter_total_wages": 10_000,
            "ok_ui_base_period_taxable_wages": 28_200,
            "ok_ui_high_quarter_taxable_wages": 9_000,
        },
    ),
    "PA": (
        1_550,
        {
            "pa_uc_base_year_wages": 30_000,
            "pa_uc_highest_quarter_wages": 9_000,
            "pa_uc_credit_weeks": 30,
            "pa_uc_gross_weekly_earnings": 300,
        },
    ),
}


def _unemployment_income(state, year, **inputs):
    household = json.loads(
        json.dumps(_nevada_single(30_000)).replace('"2026"', f'"{year}"')
    )
    household["households"]["household"]["state_name"] = {str(year): state}
    for name, value in {"weeks_unemployed": 11, **inputs}.items():
        household["people"]["adult-1"][name] = {str(year): value}
    simulation = Simulation(situation=household)
    return float(
        simulation.calculate("total_unemployment_compensation", year).sum()
    )


@pytest.mark.parametrize("state", RENAMED_CLAIMS)
def test_a_claim_sent_under_the_new_names_pays_its_benefit(state):
    """A rename that points at another real input changes the benefit, and
    so does leaving out any input here."""
    benefit, old_claim = RENAMED_CLAIMS[state]
    claim = {RENAMED_INPUTS.get(n, n): v for n, v in old_claim.items()}
    assert len(claim) == len(old_claim)
    assert _unemployment_income(state, 2026, **claim) == pytest.approx(benefit)
    for old in old_claim.keys() & RENAMED_INPUTS.keys():
        rest = {n: v for n, v in claim.items() if n != RENAMED_INPUTS[old]}
        assert _unemployment_income(state, 2026, **rest) != pytest.approx(
            benefit, abs=1
        )


def test_the_renamed_claims_cover_every_rename():
    sent = {name for _, claim in RENAMED_CLAIMS.values() for name in claim}
    assert RENAMED_INPUTS.keys() <= sent
    assert not RENAMED_INPUTS.keys() & system.variables.keys()


@pytest.mark.parametrize("year", [2024, 2025])
def test_state_unemployment_programs_count_only_from_2026(year):
    """Why the API refuses their inputs for earlier years. When the model
    counts a program for one of these years, the API takes its inputs."""
    benefit, old_claim = RENAMED_CLAIMS["OK"]
    claim = {RENAMED_INPUTS.get(n, n): v for n, v in old_claim.items()}
    assert _unemployment_income("OK", year, **claim) == 0
    assert _unemployment_income(
        "OK", year, **claim, unemployment_compensation=5_000
    ) == pytest.approx(5_000)


def _oklahoma_income_tax(**inputs):
    household = _nevada_single(75_000)
    household["households"]["household"]["state_name"] = {"2026": "OK"}
    for name, value in inputs.items():
        household["people"]["adult-1"][name] = {"2026": value}
    simulation = Simulation(situation=household)
    return float(simulation.calculate("state_income_tax", 2026).sum())


def test_oklahoma_military_pay_stays_in_employment_income():
    """The ok_adjustments message says to send military pay as both: the
    exclusion then takes it out of Oklahoma income once."""
    tax = _oklahoma_income_tax()
    excluded = _oklahoma_income_tax(military_service_income=30_000)
    # Oklahoma's top 2026 rate applies to all of the excluded pay.
    assert tax - excluded == pytest.approx(0.045 * 30_000, abs=1)


def test_the_form_sends_no_replaced_input():
    assert not WIZARD_VARIABLES.keys() & REPLACEMENT_HINTS.keys()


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


def _premium_tax_credit(household):
    simulation = Simulation(situation=copy.deepcopy(household))
    return float(
        simulation.calculate("premium_tax_credit_in_force", 2026).sum()
    )


def _givecalc_figures(household):
    """GiveCalc's net tax and net income with no gift and a $5,000 gift
    (calculate_donation_metrics), and its net tax at each point of the
    donation curve (calculate_donation_effects)."""
    point = copy.deepcopy(household)
    point["axes"] = donation_axes(2026, 1)
    figures = {}
    for gift in (0, 5_000):
        metrics = calculate_donation_metrics(point, gift)
        figures[f"net tax, ${gift:,} gift"] = float(
            metrics["baseline_income_tax"][0]
        )
        figures[f"net income, ${gift:,} gift"] = float(
            metrics["baseline_net_income"][0]
        )
    curve = copy.deepcopy(household)
    curve["axes"] = donation_axes(2026, 50_000)
    figures["net tax along the curve"] = calculate_donation_effects(curve)[
        "income_tax"
    ].to_numpy()
    return figures


def _declines_marketplace_coverage(household):
    household = copy.deepcopy(household)
    household["tax_units"]["tax_unit"]["takes_up_aca_if_eligible"] = {
        "2026": False
    }
    return household


def _offered_employer_coverage(household):
    household = copy.deepcopy(household)
    household["people"]["adult-1"]["offered_aca_disqualifying_esi"] = {
        "2026": True
    }
    return household


@pytest.fixture(scope="module")
def marketplace_enrollee():
    """A $50,000 Nevada earner, whom policyengine-us enrolls in Marketplace
    coverage by default, and GiveCalc's figures for them."""
    household = _nevada_single(50_000)
    return household, _givecalc_figures(household)


@pytest.mark.parametrize(
    "without_credit",
    [_declines_marketplace_coverage, _offered_employer_coverage],
    ids=["declines Marketplace coverage", "offered employer coverage"],
)
def test_net_tax_leaves_out_the_premium_tax_credit(
    marketplace_enrollee, without_credit
):
    """policyengine-us gives the earner a premium tax credit because it
    assumes they enroll in Marketplace coverage and have no offer of
    employer coverage. GiveCalc asks about neither, so its net tax and net
    income must be the same as for the same earner without the credit:
    one who declines Marketplace coverage, or one whose employer offers
    coverage that bars the credit."""
    household, figures = marketplace_enrollee
    twin = without_credit(household)
    assert _premium_tax_credit(household) > 0
    assert _premium_tax_credit(twin) == 0
    twin_figures = _givecalc_figures(twin)
    for name, value in figures.items():
        assert value == pytest.approx(twin_figures[name], abs=0.01), name


def _single(state, wages, **person):
    """A single earner in ``state``, with any other person inputs."""
    household = _nevada_single(wages)
    household["households"]["household"]["state_name"] = {"2026": state}
    for name, value in person.items():
        household["people"]["adult-1"][name] = {"2026": value}
    return household


USE_TAX_ESTIMATES = system.parameters(
    "2026-01-01"
).gov.states.household.state_use_tax


@pytest.mark.parametrize("estimate", USE_TAX_ESTIMATES)
def test_net_tax_leaves_out_each_states_use_tax_estimate(estimate):
    """GiveCalc's net tax and net income do not depend on the use tax a
    state estimates. If a release stops counting an estimate in
    household_tax, or counts it twice, they do."""
    state = estimate.removesuffix("_use_tax").upper()
    net_tax, net_income = [], []
    for amount in (0, 500):
        household = _single(state, 75_000)
        household["tax_units"]["tax_unit"][estimate] = {"2026": amount}
        household["axes"] = donation_axes(2026, 1)
        metrics = calculate_donation_metrics(household, 0)
        net_tax.append(float(metrics["baseline_income_tax"][0]))
        net_income.append(float(metrics["baseline_net_income"][0]))
    assert net_tax[1] == pytest.approx(net_tax[0], abs=0.01)
    assert net_income[1] == pytest.approx(net_income[0], abs=0.01)


# North Carolina estimates use tax from taxable income, which a gift
# lowers, and California from AGI, which it does not.
@pytest.mark.parametrize(
    "state,wages,home_costs,gifts,gift_lowers_estimate",
    [
        pytest.param("NC", 200_000, True, [10_000], True, id="NC-200k"),
        pytest.param(
            "NC", 1_000_000, False, [100_000, 110_000], True, id="NC-1m"
        ),
        pytest.param("CA", 200_000, True, [10_000], False, id="CA-200k"),
    ],
)
def test_a_gift_saves_income_tax_but_no_use_tax(
    state, wages, home_costs, gifts, gift_lowers_estimate
):
    """The savings GiveCalc reports are the federal and state income tax
    the gift saves, from single runs and along the donation curve, and net
    income rises by the same amount."""
    costs = (
        {"home_mortgage_interest": 20_000, "real_estate_taxes": 8_000}
        if home_costs
        else {}
    )
    household = _single(state, wages, **costs)
    household["axes"] = donation_axes(2026, wages)

    def model(gift):
        simulation = create_donation_simulation(household, gift)

        def total(name):
            values = simulation.calculate(name, 2026, map_to="household")
            return float(values[0])

        income_tax = total("income_tax") + total("state_income_tax")
        return income_tax, total("state_use_tax"), total("household_tax")

    def givecalc(gift):
        metrics = calculate_donation_metrics(household, gift)
        return (
            float(metrics["baseline_income_tax"][0]),
            float(metrics["baseline_net_income"][0]),
        )

    income_tax, use_tax, household_tax = model(0)
    net_tax, net_income = givecalc(0)
    curve = calculate_donation_effects(household)
    assert use_tax > 0
    for gift in gifts:
        income_tax_after, use_tax_after, household_tax_after = model(gift)
        saved = income_tax - income_tax_after
        if gift_lowers_estimate:
            assert use_tax_after < use_tax - 1
        else:
            # Leaving the estimate out changes no savings here.
            assert use_tax_after == use_tax
            assert household_tax - household_tax_after == pytest.approx(
                saved, abs=0.1
            )
        net_tax_after, net_income_after = givecalc(gift)
        assert net_tax - net_tax_after == pytest.approx(saved, abs=0.1)
        assert net_income_after - net_income == pytest.approx(saved, abs=0.1)
        point = curve.iloc[gift * (len(curve) - 1) // wages]
        assert point["charitable_cash_donations"] == pytest.approx(gift)
        assert curve["income_tax"][0] - point["income_tax"] == pytest.approx(
            saved, abs=0.1
        )
