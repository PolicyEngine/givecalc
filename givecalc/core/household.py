"""Situations built from policyengine-household-wizard's V1 household payload.

The frontend builds the household with the shared wizard
(github.com/PolicyEngine/policyengine-household-wizard) and sends the output
of its ``toV1HouseholdSituation``. That adapter is the one place that maps
answers to policyengine-us variables, and its property tests check the
mapping against policyengine-us's variable graph (for example, that mortgage
interest goes to the ``home_mortgage_interest`` input, never the computed
``mortgage_interest`` total). GiveCalc adds only the donation, on the first
person.

``household_errors`` enforces that boundary without simulating:

- one household, family, tax unit and SPM unit holding everyone, and a
  ``marital_units`` collection (``{}`` gives everyone their own unit) of
  units of one or two people, with no group named after a person;
- a state on the household;
- at most two people who are not dependents, and two only as a couple in one
  marital unit, since GiveCalc models one tax unit (two unmarried adults in
  it would be filed jointly);
- input variables, plus the few computed ones the wizard writes on purpose,
  each on the entity policyengine-us defines it for, read for the request's
  year, and not alongside the input the model moves a reviewed total onto;
- no state unemployment insurance input for a year whose benefits
  policyengine-us takes only as ``unemployment_compensation``;
- values for the request's year only, of each variable's type: finite
  numbers within ``MAX_ABS_VALUE``, booleans, or one of an enum's names;
  no negative Social Security benefit, and no Social Security source but
  the reported amount.
"""

import copy
import math
import re
from enum import Enum

from policyengine_us import Simulation
from policyengine_us.system import system
from policyengine_us.tools.social_security_benefit_levers import (
    SocialSecurityBenefitSource,
)
from policyengine_us.tools.social_security_inputs import (
    SOCIAL_SECURITY_COMPONENTS,
)

# The gift is GiveCalc's to set, on the donor.
DONATION_VARIABLE = "charitable_cash_donations"
DONATION_POINTS = 1001
MAX_PEOPLE = 12
MAX_ABS_VALUE = 1e9

# Group collections and the policyengine-us entity of their variables.
GROUP_ENTITIES = {
    "families": "family",
    "marital_units": "marital_unit",
    "tax_units": "tax_unit",
    "spm_units": "spm_unit",
    "households": "household",
}
# Every person shares one of each of these.
SHARED_GROUPS = ("families", "tax_units", "spm_units", "households")
# Collections a household must have. Without ``marital_units``,
# policyengine-core puts everyone in one marital unit; ``{}`` gives each
# person their own.
REQUIRED_COLLECTIONS = (*SHARED_GROUPS, "marital_units")

# Computed variables the wizard's V1 adapter sends on purpose, as reviewed in
# its tests: policyengine-us's Simulation moves the first three onto inputs;
# reported SSI goes to everyone or no one; dependency comes from each person's
# kind; and the household's state and county are answers. The wizard sends
# Social Security as ``social_security_retirement`` and
# ``social_security_disability``. policyengine-us computes the four benefit
# components, but when a household is loaded it routes a value sent for one
# to the component's ``_reported`` input, which the component's formula
# reads; with every benefit lever at its default of one, the component
# equals the value sent.
WIZARD_COMPUTED_INPUTS = frozenset(
    {
        "employment_income",
        "self_employment_income",
        "long_term_capital_gains",
        "ssi",
        "is_tax_unit_dependent",
        "state_name",
        "county",
        *SOCIAL_SECURITY_COMPONENTS,
    }
)

# Inputs the API accepted at policyengine-us 2.49.2 that later releases
# replaced, with what to send instead. Sixteen state additions totals became
# sums of a new "other additions" input (policyengine-us#10199 and
# policyengine-us#10302), and five inputs were removed in favour of new ones
# in the same place (policyengine-us#10302 and policyengine-us#10354).
# policyengine-us moves no value sent under an old name, so the API refuses
# each one and its message names the replacement. A caller enters what the
# replacement's documentation describes. Some leave out lines the model
# computes itself.
REPLACED_INPUTS = {
    "az_additions": "az_other_additions",
    "de_additions": "de_other_additions",
    "id_additions": "id_other_additions",
    "ks_additions": "ks_other_additions",
    "ky_additions": "ky_other_additions",
    "md_total_additions": "md_other_additions",
    "me_additions": "me_other_additions",
    "nc_additions": "nc_other_additions",
    "ne_additions": "ne_other_additions",
    "nm_additions": "nm_other_additions",
    "ny_additions": "ny_other_additions",
    "ok_additions": "ok_other_additions",
    "or_additions": "or_other_additions",
    "ut_additions": "ut_other_additions",
    "va_additions": "va_other_additions",
    "wv_additions": "wv_other_additions",
    "il_schedule_m_additions": "il_other_additions",
    "il_schedule_m_subtractions": "il_other_subtractions",
    "in_other_add_backs": "in_other_additions",
    "in_other_deductions": "in_other_subtractions",
    "oh_other_add_backs": "oh_other_additions",
}
# Unemployment insurance inputs the API accepted at policyengine-us 2.156.4
# that later releases renamed. Each new name asks for the same thing.
RENAMED_INPUTS = {
    "al_ui_weekly_earnings": "al_ui_gross_weekly_earnings",
    "nj_unemployment_insurance_base_period_wages": "nj_ui_base_period_wages",
    "nj_unemployment_insurance_base_period_weeks": "nj_ui_base_weeks",
    "nj_unemployment_insurance_qualifying_dependents": "nj_ui_dependent_count",
    "nj_unemployment_insurance_weekly_gross_wages": "nj_ui_gross_weekly_earnings",
    "ok_ui_base_period_total_wages": "ok_ui_base_period_wages",
    "ok_ui_high_quarter_total_wages": "ok_ui_high_quarter_wages",
    "pa_uc_base_year_wages": "pa_ui_base_period_wages",
    "pa_uc_credit_weeks": "pa_ui_credit_weeks",
    "pa_uc_gross_weekly_earnings": "pa_ui_gross_weekly_earnings",
    "pa_uc_highest_quarter_wages": "pa_ui_high_quarter_wages",
}


def _send(*names: str) -> str:
    """Say to send ``names``, each with the collection its record is in."""
    places = {entity: key for key, entity in GROUP_ENTITIES.items()}
    by_place = {}
    for name in names:
        place = places.get(system.variables[name].entity.key, "people")
        by_place.setdefault(place, []).append(name)
    groups = [
        f"{_listed(group)} (in {place})" for place, group in by_place.items()
    ]
    return f"send {_listed(groups)} instead"


def _listed(items: list) -> str:
    return " and ".join(
        part for part in (", ".join(items[:-1]), items[-1]) if part
    )


# Other inputs the API accepted at policyengine-us 2.156.4 that later releases
# removed or now compute, with what a caller should do instead. A message
# names every input the new calculation reads for the old one's sake, and any
# default or overlap that would give a wrong answer.
RETIRED_INPUTS = {
    "al_ui_quarters_with_wages": _send(
        "al_ui_base_period_wages",
        "al_ui_high_quarter_wages",
        "al_ui_second_high_quarter_wages",
    ),
    "nj_unemployment_insurance_spouse_employed_when_claim_established": (
        _send("nj_ui_dependent_count")
        + ", as 0 if the spouse was employed in the week the claim was filed"
    ),
    "nj_unemployment_insurance_weeks_claimed": _send("weeks_unemployed"),
    "nj_unemployment_insurance_working_less_than_full_time": "leave it out",
    "ny_ui_weekly_hours_worked": (
        _send("ny_ui_gross_weekly_earnings")
        + ", since pay counts and hours do not"
    ),
    "ut_ui_weekly_hours_worked": "leave it out",
    "ut_ui_weeks_unemployed": _send("weeks_unemployed"),
    "average_home_energy_use_in_state": (
        "leave it out, since it comes from the state"
    ),
    "co_ccap_is_in_entry_process": (
        "leave it out; no input replaces it, and the family counts as a new "
        "applicant"
    ),
    "co_ccap_is_in_re_determination_process": (
        "leave it out; no input replaces it, and the family counts as a new "
        "applicant"
    ),
    "ga_investment_in_529_plan_deduction": (
        _send(
            "investment_in_529_plan_indv",
            "count_529_contribution_beneficiaries",
        )
        + ", on the person who contributed; count a beneficiary both spouses "
        "contributed for on one spouse only"
    ),
    "mt_federal_itemized_personal_property_taxes": (
        _send("personal_property_taxes")
        + ", which also counts in the federal deduction for state and local "
        "taxes"
    ),
    "nj_non_refundable_credits": (
        "leave it out; no input replaces it, and the answer does not count "
        "these credits"
    ),
    "ny_pass_through_entity_tax_credit_claimed": (
        _send(
            "ny_pass_through_entity_tax_direct_share",
            "nyc_pass_through_entity_tax_direct_share",
        )
        + ", with business income net of both taxes and neither tax in "
        "ny_other_additions"
    ),
    "offered_aca_disqualifying_esi": (
        _send(
            "offered_esi",
            "esi_self_only_required_contribution",
            "esi_family_coverage_offered",
            "esi_family_required_contribution",
            "esi_provides_minimum_value",
            "esi_family_coverage_eligible",
        )
        + "; the last two are true by default, so send "
        "esi_provides_minimum_value as false on an employee whose plan is "
        "below minimum value, and esi_family_coverage_eligible as false on a "
        "relative no family offer covers"
    ),
    "ok_adjustments": (
        _send(
            "ok_other_adjustments",
            "military_service_income",
            "investment_in_529_plan_indv",
        )
        + "; keep military pay in employment_income as well, and leave it "
        "and 529 plan contributions out of ok_other_adjustments"
    ),
    "pell_grant_dependent_available_income": (
        "leave it out, since it comes from the dependent's income"
    ),
    "pell_grant_dependent_other_allowances": (
        _send("pell_grant_dependent_income_tax_paid")
        + ", as the dependent's federal income tax"
    ),
    "pell_grant_head_allowances": (
        "leave it out, since it comes from taxes, earnings and family size"
    ),
    "pell_grant_primary_income": (
        "leave it out, since it comes from the head's and spouse's income"
    ),
    "sc_tuition_credit": (
        _send(
            "qualified_tuition_expenses",
            "is_full_time_college_student",
            "has_completed_first_four_years_of_postsecondary_education",
            "has_felony_drug_conviction",
        )
        + ", on the student; the last two are false unless sent as true"
    ),
    "sc_tuition_credit_eligible": (
        _send(
            "is_full_time_college_student",
            "has_completed_first_four_years_of_postsecondary_education",
            "has_felony_drug_conviction",
        )
        + ", on the student; the last two are false unless sent as true"
    ),
    "tax_unit_income_ami_ratio": (
        _send("county_fips")
        + ", since the ratio comes from county, income and family size"
    ),
    "tuition_and_fees": (
        "leave it out, since it never changed an answer; "
        "qualified_tuition_expenses (in people) is the input for college "
        "tuition that credits and deductions count"
    ),
}

# What the API's message tells a caller who sends one of these inputs. Ohio's
# uniformed services retirement income deduction is not renamed: since
# policyengine-us#10182 the model computes it from military retired pay,
# which also counts in federal gross income, so the pay replaces both the
# deduction and any pension input that carried it.
REPLACEMENT_HINTS = {
    **{
        old: _send(new)
        for old, new in {**REPLACED_INPUTS, **RENAMED_INPUTS}.items()
    },
    **RETIRED_INPUTS,
    "oh_uniformed_services_retirement_income_deduction": (
        "send the retired pay as military_retirement_pay or "
        "military_retirement_pay_survivors (in people), not as pension "
        "income, and policyengine-us computes the deduction from it"
    ),
}
if "form_4972_lumpsum_distributions" in (
    getattr(system.variables.get("ok_additions"), "adds", None) or ()
):
    REPLACEMENT_HINTS[
        "ok_additions"
    ] += ", with form_4972_lumpsum_distributions reported separately"

# An input to a state's unemployment insurance program, under its current or
# an earlier name, such as ny_ui_base_period_wages or pa_uc_credit_weeks.
UNEMPLOYMENT_INPUT = re.compile(r"([a-z]{2})_(ui|uc|unemployment_insurance)_")
# The one such input that names no state.
BENEFIT_YEAR_START = "unemployment_insurance_benefit_year_start_day"
REPORTED_BENEFITS_HINT = (
    "send the year's benefits as unemployment_compensation instead"
)

# policyengine-us's Simulation stores each of these totals on the input
# beside it. For wages, self-employment income and capital gains it now does
# so person by person, and a person's total wins over their own input. A
# Social Security component sent with its ``_reported`` input stays a final
# override for everyone instead, so the ``_reported`` values are lost.
MOVED_TOTALS = {
    "employment_income": "employment_income_before_lsr",
    "self_employment_income": "self_employment_income_before_lsr",
    "long_term_capital_gains": "long_term_capital_gains_before_response",
    **{name: f"{name}_reported" for name in SOCIAL_SECURITY_COMPONENTS},
}

# policyengine-us raises on a negative Social Security benefit ("Reported
# Social Security benefits must be finite and nonnegative"), so the API
# refuses one instead of failing.
NONNEGATIVE = frozenset(
    {
        *SOCIAL_SECURITY_COMPONENTS,
        *(f"{name}_reported" for name in SOCIAL_SECURITY_COMPONENTS),
    }
)

# policyengine-us computes each Social Security component from the source
# its ``_source`` input names, by default the amount reported. Any other
# source raises, except three that run its benefit calculator when
# ``ss_calculator_source`` matches: ``supplied_aime`` or ``supplied_pia``
# for a retirement benefit, and ``supplied_ratio_survivor`` for a
# survivors benefit. The calculator reads a record of ``ss_calculator_*``
# inputs, which the wizard never sends, and raises without one. So the
# API takes only the reported amount.
REPORTED_SOURCES = {
    f"{name}_source": SocialSecurityBenefitSource.reported.name
    for name in SOCIAL_SECURITY_COMPONENTS
}


def donor_id(situation: dict) -> str:
    """The person who gives: the first person, as for an axis's index 0."""
    return next(iter(situation["people"]))


def _type_error(variable, value):
    """Why ``value`` cannot be ``variable``'s value, or None if it can."""
    value_type = variable.value_type
    if value_type is bool:
        return None if isinstance(value, bool) else "must be true or false"
    if value_type in (int, float):
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            return "must be a number"
        try:
            number = float(value)
        except OverflowError:
            return "is out of range"
        if not math.isfinite(number) or abs(number) > MAX_ABS_VALUE:
            return "is out of range"
        return None
    if isinstance(value_type, type) and issubclass(value_type, Enum):
        names = variable.possible_values._member_names_
        if isinstance(value, str) and value in names:
            return None
        return "must be one of its enum's names"
    if value_type is str:
        return None if isinstance(value, str) else "must be a string"
    return "has a type GiveCalc does not accept"


def _values_errors(where: str, name: str, values, year: str) -> list:
    variable = system.variables[name]
    if not isinstance(values, dict) or not values:
        return [f"{where}.{name} must map the year to a value"]
    errors = []
    for period, value in values.items():
        if period != year:
            errors.append(
                f"{where}.{name} has period {period}; expected {year}"
            )
        problem = _type_error(variable, value)
        if problem:
            errors.append(f"{where}.{name} {problem}")
        elif name in NONNEGATIVE and value < 0:
            errors.append(f"{where}.{name} must not be negative")
        elif name in REPORTED_SOURCES and value != REPORTED_SOURCES[name]:
            errors.append(
                f"{where}.{name} must be {REPORTED_SOURCES[name]}: GiveCalc "
                "takes the Social Security benefit as reported"
            )
    return errors


def _record_errors(
    where: str, record: dict, entity: str, year: str, skip=()
) -> list:
    errors = []
    for name, values in record.items():
        if name in skip:
            continue
        variable = system.variables.get(name)
        if variable is None:
            errors.append(
                f"{where}: {name} is not a policyengine-us variable"
                + _replacement_hint(name, year)
            )
        elif name == DONATION_VARIABLE:
            errors.append(f"{where}: {name} is set from donation_amount")
        elif variable.entity.key != entity:
            errors.append(
                f"{where}: {name} belongs to {variable.entity.key}, "
                f"not {entity}"
            )
        elif not (
            variable.is_input_variable() or name in WIZARD_COMPUTED_INPUTS
        ):
            errors.append(
                f"{where}: {name} is computed by policyengine-us"
                + _replacement_hint(name, year)
            )
        elif problem := _period_error(variable, year):
            errors.append(f"{where}: {name} {problem}")
        elif _is_uncounted_benefit_input(name, year):
            errors.append(
                f"{where}: {name} does not count in {year}; "
                + REPORTED_BENEFITS_HINT
            )
        else:
            errors.extend(_values_errors(where, name, values, year))
    return errors


def _is_uncounted_benefit_input(name: str, year: str) -> bool:
    """Whether ``name`` feeds a state unemployment insurance program that
    policyengine-us leaves out of income in ``year``.

    It counts no state's program before 2026, so a value sent for 2024 or
    2025 would change nothing.
    """
    match = UNEMPLOYMENT_INPUT.match(name)
    if match is None and name != BENEFIT_YEAR_START:
        return False
    counted = system.parameters(
        f"{year}-01-01"
    ).gov.states.household.modeled_state_unemployment_compensation
    return f"{match[1]}_ui" not in counted if match else not counted


def _replacement_hint(name: str, year: str) -> str:
    """What to send for ``year`` instead of ``name``, for an input
    policyengine-us replaced; empty for any other name."""
    hint = REPLACEMENT_HINTS.get(name)
    if hint is None:
        return ""
    if _is_uncounted_benefit_input(name, year):
        return f"; {REPORTED_BENEFITS_HINT}"
    if match := UNEMPLOYMENT_INPUT.match(name):
        # States differ on part-time weeks and an unpaid waiting week.
        hint += (
            f"; {match[1]}_ui in policyengine-us says which weeks to count "
            "in weeks_unemployed"
        )
    return f"; {hint}"


def _period_error(variable, year: str):
    """Why the model would not read a yearly value of ``variable``."""
    if variable.is_neutralized:
        return "is switched off in policyengine-us"
    if variable.end is not None and str(variable.end) < f"{year}-01-01":
        return f"ended on {variable.end}"
    if variable.definition_period not in ("year", "eternity") and (
        variable.set_input is None
    ):
        return f"takes {variable.definition_period} values, not a year's"
    return None


def _members(record, people: dict):
    """The group's member ids, or None if they are not people's ids."""
    members = record.get("members") if isinstance(record, dict) else None
    if not isinstance(members, list) or not all(
        isinstance(member, str) and member in people for member in members
    ):
        return None
    return members


def _filer_errors(household: dict) -> list:
    """GiveCalc models one tax unit: one filer, or a married couple.

    The donor, the first person, must be a filer. Runs only on a household
    with no other errors, so every record and group has the shape the checks
    above require.
    """
    filers = sorted(
        person_id
        for person_id, record in household["people"].items()
        if True not in record.get("is_tax_unit_dependent", {}).values()
    )
    if donor_id(household) not in filers:
        return [
            "the first person, the donor, must not be a dependent "
            "(is_tax_unit_dependent true)"
        ]
    if len(filers) > 2:
        return [
            "household has more than two people who are not dependents; "
            "GiveCalc models one tax return"
        ]
    if len(filers) == 2 and not any(
        sorted(unit["members"]) == filers
        for unit in (household.get("marital_units") or {}).values()
    ):
        return [
            "two people who are not dependents must be a married couple "
            "in one marital unit; mark children and other dependents with "
            "is_tax_unit_dependent"
        ]
    return []


def household_errors(household, year: int) -> list:
    """Problems with a V1 household for ``year``; empty when it is usable.

    The first person is the donor. Returns a list of messages for any JSON
    value and never raises.
    """
    if not isinstance(household, dict):
        return ["household must be an object"]
    year_key = str(year)
    allowed = {"people", *GROUP_ENTITIES}
    errors = [
        f"household.{key} is not a PolicyEngine US entity collection"
        for key in household
        if key not in allowed
    ]
    people = household.get("people")
    if not isinstance(people, dict) or not people:
        return errors + ["household.people must list at least one person"]
    if len(people) > MAX_PEOPLE:
        return errors + [f"household.people has more than {MAX_PEOPLE}"]
    for person_id, record in people.items():
        if not isinstance(record, dict):
            errors.append(f"people.{person_id} must be an object")
            continue
        errors.extend(
            _record_errors(f"people.{person_id}", record, "person", year_key)
        )
    records = [r for r in people.values() if isinstance(r, dict)]
    for total, component in MOVED_TOTALS.items():
        if any(total in r for r in records) and any(
            component in r for r in records
        ):
            errors.append(
                f"people: {component} is set from {total} for everyone; "
                "send one of them for the whole household"
            )

    everyone = sorted(people)
    for collection, entity in GROUP_ENTITIES.items():
        named_after_people = (
            sorted(set(household.get(collection) or {}) & set(people))
            if isinstance(household.get(collection), dict)
            else []
        )
        for group_id in named_after_people:
            errors.append(
                f"{collection}.{group_id} has a person's id; name groups "
                "differently"
            )
        groups = household.get(collection, {})
        if not isinstance(groups, dict):
            errors.append(f"household.{collection} must be an object")
            continue
        if collection in SHARED_GROUPS and len(groups) != 1:
            errors.append(f"household.{collection} must hold one group")
        if len(groups) > len(people):
            errors.append(
                f"household.{collection} has more groups than people"
            )
            continue
        seen = []
        for group_id, record in groups.items():
            where = f"{collection}.{group_id}"
            members = _members(record, people)
            if members is None:
                errors.append(f"{where}.members must list people")
                continue
            seen.extend(members)
            if collection in SHARED_GROUPS and sorted(members) != everyone:
                errors.append(f"{where} must hold every person")
            if collection == "marital_units" and not 1 <= len(members) <= 2:
                errors.append(f"{where} must hold one or two people")
            errors.extend(
                _record_errors(
                    where, record, entity, year_key, skip=("members",)
                )
            )
        if len(seen) != len(set(seen)):
            errors.append(f"household.{collection} repeats a person")
    for collection in REQUIRED_COLLECTIONS:
        if collection not in household:
            errors.append(f"household.{collection} is required")
    households = household.get("households")
    for group_id, record in (
        households.items() if isinstance(households, dict) else ()
    ):
        if isinstance(record, dict) and "state_name" not in record:
            errors.append(f"households.{group_id}.state_name is required")
    if not errors:
        errors.extend(_filer_errors(household))
    return errors


def household_gross_income(household: dict, year: int) -> float:
    """Market income plus benefits, which ends the donation curve.

    Benefits count so that a household living on Social Security or
    unemployment compensation still gets a curve that can reach its gift.
    """
    simulation = Simulation(situation=copy.deepcopy(household))

    def total(variable):
        return float(
            simulation.calculate(variable, year, map_to="household")[0]
        )

    return total("household_market_income") + total("household_benefits")


def curve_top(gross_income: float, donation_amount: float) -> float:
    """Where the donation curve ends: the household's gross income, or the
    gift if that is larger, so the curve always reaches the gift."""
    return max(gross_income, donation_amount, 1)


def donation_axes(year: int, top: float) -> list:
    """GiveCalc's donation axis on the donor (the first person)."""
    return [
        [
            {
                "name": DONATION_VARIABLE,
                "count": DONATION_POINTS,
                "min": 0,
                "max": top,
                "period": year,
            }
        ]
    ]


def household_for_year(household: dict, from_year: int, to_year: int) -> dict:
    """A copy of ``household`` with its values moved to ``to_year``.

    Every value keyed by ``from_year`` is keyed by ``to_year`` instead, and
    everyone is ``to_year - from_year`` years older, so next year's run sees
    birthdays that matter (65 for the additional standard deduction and the
    senior deduction, 17 for the child tax credit). Other values are carried
    as they are.
    """
    shift = to_year - from_year
    old_key, new_key = str(from_year), str(to_year)
    moved = copy.deepcopy(household)
    for collection in ("people", *GROUP_ENTITIES):
        for record in (moved.get(collection) or {}).values():
            for name, values in record.items():
                if name == "members" or not isinstance(values, dict):
                    continue
                if old_key in values:
                    value = values.pop(old_key)
                    if name == "age":
                        value = value + shift
                    values[new_key] = value
    return moved


def situation_from_household(
    household: dict, year: int, donation_amount: float = 0
) -> dict:
    """A copy of ``household`` with GiveCalc's donation axis on the donor.

    The axis runs from no gift to ``curve_top``. This runs a simulation for
    the household's gross income; the API takes it from its no-gift run
    instead.
    """
    situation = copy.deepcopy(household)
    top = curve_top(household_gross_income(household, year), donation_amount)
    situation["axes"] = donation_axes(year, top)
    return situation
