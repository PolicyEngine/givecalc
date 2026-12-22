"""The API and the site show the same tax program descriptions.

The site reads frontend/src/lib/taxPrograms.ts and API callers get config.yaml
through /api/tax-programs/{state}, so the two copies must match. The Vitest
file taxPrograms.test.ts checks the site's getter against its state picker.
"""

import json
import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from policyengine_us import Simulation
from policyengine_us.system import system

from api.main import CONFIG, STATE_NAMES, app
from givecalc import create_situation
from givecalc.core.household import DONATION_VARIABLE
from givecalc.core.simulation import create_donation_simulation

SOURCE = (
    Path(__file__).parent.parent
    / "frontend"
    / "src"
    / "lib"
    / "taxPrograms.ts"
).read_text()
STRING = r'("(?:[^"\\\n]|\\.)*")'
PROGRAM = rf"\{{\s*title:\s*{STRING},\s*description:\s*{STRING},?\s*\}}"

client = TestClient(app)


def program(title: str, description: str) -> dict:
    return {"title": json.loads(title), "description": json.loads(description)}


SITE_FEDERAL = [
    program(*found)
    for found in re.findall(rf"const FEDERAL_INFO = {PROGRAM};", SOURCE)
]
SITE_STATES = {
    code: program(title, description)
    for code, title, description in re.findall(
        rf"^  ([A-Z]{{2}}): {PROGRAM},$", SOURCE, re.MULTILINE
    )
}


def test_the_site_describes_every_supported_state():
    """Every entry in the file was parsed, and the sets of states match."""
    assert SOURCE.count("title:") - 1 == len(SITE_STATES) + len(SITE_FEDERAL)
    assert len(SITE_FEDERAL) == 1
    assert set(SITE_STATES) == set(CONFIG["states"])
    assert set(CONFIG["state_programs"]) == set(CONFIG["states"])
    assert set(CONFIG["states"]) == set(STATE_NAMES)
    assert len(CONFIG["states"]) == len(STATE_NAMES) == 51


def test_every_entry_has_its_own_title_and_description():
    """The API supplies a default for a missing key, which would hide it."""
    for entry in [CONFIG["federal_info"], *CONFIG["state_programs"].values()]:
        assert set(entry) == {"title", "description"}


@pytest.mark.parametrize("code", CONFIG["states"])
def test_the_api_serves_the_description_the_site_shows(code):
    response = client.get(f"/api/tax-programs/{code}")
    assert response.status_code == 200
    assert response.json() == {
        "federal": SITE_FEDERAL[0],
        "state": SITE_STATES[code],
    }


def test_arizona_standard_deduction_counts_the_whole_gift():
    text = SITE_STATES["AZ"]["description"]
    assert "without applying the federal 0.5% floor" in text
    p = system.parameters("2026-01-01").gov.states.az.tax.income.deductions
    cap = p.standard.increased.cap
    assert cap.SINGLE == cap.HEAD_OF_HOUSEHOLD == 1_000
    assert cap.JOINT == 2_000
    situation = create_situation(60_000, state_code="AZ", year=2026)
    sim = create_donation_simulation(situation, 600)
    increase = "az_increased_standard_deduction_for_charitable_contributions"
    assert sim.calculate(increase, 2026)[0] == 600
    assert sim.calculate("charitable_deduction", 2026)[0] == 300


def test_alabama_floor_uses_state_agi():
    assert "Alabama adjusted gross income" in SITE_STATES["AL"]["description"]
    situation = create_situation(60_000, state_code="AL", year=2026)
    situation["tax_units"]["tax unit"]["al_other_subtractions"] = {
        2026: 10_000
    }
    sim = create_donation_simulation(situation, 600)
    assert sim.calculate("al_charitable_deduction", 2026)[0] == 350
    assert sim.calculate("charitable_deduction", 2026)[0] == 300


@pytest.mark.parametrize(
    "state, variable, base, agi",
    [
        ("AR", "ar_charitable_deduction_joint", "Arkansas", 75_000),
        ("MA", "ma_charitable_deduction", "federal", 100_000),
    ],
)
def test_state_cash_ceiling(state, variable, base, agi):
    """Arkansas taxes half the gain, so its AGI is below the federal one."""
    text = SITE_STATES[state]["description"]
    assert f"50% of {base} adjusted gross income" in text
    situation = create_situation(
        50_000, long_term_capital_gains=50_000, state_code=state, year=2026
    )
    sim = create_donation_simulation(situation, 60_000)
    assert sim.calculate("adjusted_gross_income", 2026)[0] == 100_000
    assert sim.calculate(variable, 2026)[0] == agi * 0.5


def test_colorado_subtracts_the_federal_deduction_above_500():
    assert "GiveCalc applies both" in SITE_STATES["CO"]["description"]
    situation = create_situation(10_000, state_code="CO", year=2026)
    sim = create_donation_simulation(situation, 8_000)
    assert not sim.calculate("tax_unit_itemizes", 2026)[0]
    deduction = sim.calculate("co_charitable_contribution_subtraction", 2026)
    assert deduction[0] == (0.60 - 0.005) * 10_000 - 500


def test_wisconsin_limits_the_credit_at_high_incomes():
    text = SITE_STATES["WI"]["description"]
    assert "GiveCalc applies the pre-2018 limit" in text
    situation = create_situation(1_000_000, state_code="WI", year=2026)
    sim = create_donation_simulation(situation, 100_000)
    reduction = "wi_itemized_deduction_credit_section_68_reduction"
    assert sim.calculate(reduction, 2026)[0] > 0
    # 5% of the $100,000 gift alone would be $5,000.
    credit = sim.calculate("wi_itemized_deduction_credit_potential", 2026)[0]
    assert credit == pytest.approx(4_407, abs=0.5)


def test_washington_capital_gains_charitable_deduction():
    text = SITE_STATES["WA"]["description"]
    p = system.parameters("2026-01-01").gov.states.wa.tax.income.capital_gains
    charity = p.deductions.charitable
    assert (
        f"above ${charity.exemption:,.0f}, up to ${charity.cap:,.0f}" in text
    )
    situation = create_situation(
        long_term_capital_gains=1_000_000, state_code="WA", year=2026
    )

    def tax(gift):
        sim = create_donation_simulation(situation, gift)
        return sim.calculate("wa_capital_gains_tax", 2026)[0]

    # 7% of the $10,000 above the threshold, then of the $116,000 cap.
    assert tax(0) - tax(300_000) == pytest.approx(700, abs=0.5)
    assert tax(0) - tax(500_000) == pytest.approx(8_120, abs=0.5)


RENTER = {"wages_and_salaries": 75_000}
OWNER = {
    "wages_and_salaries": 200_000,
    "mortgage_interest": 20_000,
    "real_estate_taxes": 8_000,
}
COUPLE = {
    "wages_and_salaries": 150_000,
    "is_married": True,
    "mortgage_interest": 20_000,
    "real_estate_taxes": 10_000,
}
TOP = {"wages_and_salaries": 1_000_000}
TOP_OWNER = {**OWNER, "wages_and_salaries": 1_000_000}
# Gives enough to pass North Carolina's standard deduction but not the
# federal one.
NC_RENTER = {"wages_and_salaries": 60_000}
# Pays less federal tax than Oregon's cap on its federal tax subtraction.
OR_OWNER = {
    "wages_and_salaries": 75_000,
    "mortgage_interest": 12_000,
    "real_estate_taxes": 6_000,
}
VA_OWNER = {**OWNER, "wages_and_salaries": 490_000}

# These states let filers itemize without itemizing on the federal return.
OWN_RETURN = ["CA", "DE", "HI", "KS", "KY", "MS", "NC", "OR"]
FEDERAL_ONLY = ["DC", "MD", "ME", "NM", "OK", "VA"]
FEDERAL_BASE = ["IA", "ID", "MT", "ND"]
REWRITTEN = OWN_RETURN + FEDERAL_ONLY + FEDERAL_BASE + ["SC", "UT"]

HOUSEHOLDS = [
    (REWRITTEN, "renter", RENTER, [0, 1_000, 10_000]),
    (REWRITTEN, "owner", OWNER, [0, 1_000, 10_000]),
    (REWRITTEN, "couple", COUPLE, [0, 1_000, 5_000, 10_000]),
    (["CA"], "renter", RENTER, [60_000]),
    (["CA", "DC", "UT"], "top", TOP, [0, 100_000, 110_000]),
    (["NC"], "nc renter", NC_RENTER, [0, 13_800]),
    (["SC"], "renter", RENTER, [14_000]),
    (["OR"], "or owner", OR_OWNER, [0, 5_000]),
    (["VA"], "va owner", VA_OWNER, [0, 50_000]),
    (["VA"], "top", TOP, [0, 50_000]),
    (["VA"], "top owner", TOP_OWNER, [0, 50_000]),
]
CASES = [
    (state, name, inputs, gift)
    for states, name, inputs, gifts in HOUSEHOLDS
    for state in states
    for gift in gifts
]


class Filers:
    """Every case above in one simulation per year, to keep CI fast."""

    def __init__(self, year):
        self.year = year
        self.position = {
            (state, name, gift): n
            for n, (state, name, _, gift) in enumerate(CASES)
        }
        merged = {}
        for n, (state, _, inputs, gift) in enumerate(CASES):
            situation = create_situation(state_code=state, year=year, **inputs)
            del situation["axes"]
            situation["people"]["you"][DONATION_VARIABLE] = {year: gift}
            for entity, groups in situation.items():
                for name, values in groups.items():
                    if "members" in values:
                        members = [f"{n} {m}" for m in values["members"]]
                        values = {**values, "members": members}
                    merged.setdefault(entity, {})[f"{n} {name}"] = values
        self.simulation = Simulation(situation=merged)

    def get(self, variable, state, name, gift):
        values = self.simulation.calculate(
            variable, self.year, map_to="tax_unit"
        )
        return float(values[self.position[state, name, gift]])

    def saved(self, state, name, gift, variable="state_income_tax"):
        """State tax without the gift less state tax with it."""
        return self.get(variable, state, name, 0) - self.get(
            variable, state, name, gift
        )

    def itemizes(self, state, name, gift):
        """Whether the filer itemizes on the federal return."""
        return bool(self.get("tax_unit_itemizes", state, name, gift))


@pytest.fixture(scope="module")
def filers():
    return {year: Filers(year) for year in (2025, 2026)}


def state_income_tax_parameters(state, year=2026):
    states = system.parameters(f"{year}-01-01").gov.states
    return getattr(states, state.lower()).tax.income


@pytest.mark.parametrize("state", OWN_RETURN)
def test_state_itemizers_need_not_itemize_federally(filers, state):
    text = SITE_STATES[state]["description"]
    assert "whether or not they itemize on the federal return" in text
    case = ("nc renter", 13_800) if state == "NC" else ("renter", 10_000)
    assert not filers[2026].itemizes(state, *case)
    # The gain over a $1,000 gift is more than the most a deduction for
    # non-itemizers could add, so it comes from itemizing.
    small = filers[2026].saved(state, "renter", 1_000)
    assert filers[2026].saved(state, *case) > small + 1


@pytest.mark.parametrize("state", FEDERAL_ONLY)
def test_only_federal_itemizers_save(filers, state):
    text = SITE_STATES[state]["description"]
    assert "only if they itemize on the federal return" in text
    # A Maryland renter who gives $10,000 pays less in total by itemizing.
    gift = 1_000 if state == "MD" else 10_000
    for year in (2025, 2026):
        assert not filers[year].itemizes(state, "renter", gift)
        assert filers[year].saved(state, "renter", gift) == 0
        assert filers[year].itemizes(state, "couple", 10_000)
        assert filers[year].saved(state, "couple", 10_000) > 0


@pytest.mark.parametrize("state", FEDERAL_BASE + ["HI", "OR"])
def test_the_non_itemizer_deduction_lowers_state_tax_from_2026(filers, state):
    text = SITE_STATES[state]["description"]
    assert "From 2026" in text
    if state in ("HI", "OR"):
        assert "up to $1,000 of cash gifts ($2,000 for joint filers)" in text
    else:
        assert "federal deduction for non-itemizers" in text
    assert not filers[2026].itemizes(state, "renter", 1_000)
    assert filers[2026].saved(state, "renter", 1_000) > 10
    # In 2025, Hawaii's lower standard deduction lets this filer itemize.
    if state != "HI":
        assert filers[2025].saved(state, "renter", 1_000) == 0


@pytest.mark.parametrize(
    "state", ["DE", "HI", "KS", "KY", "MS", "NC", "OK", "OR"]
)
def test_the_floor_reaches_state_itemizers_from_2026(filers, state):
    """A $1,000 gift is 0.5% of this filer's $200,000 income."""
    text = SITE_STATES[state]["description"]
    assert "0.5%" in text and "2026" in text
    assert filers[2025].saved(state, "owner", 1_000) > 10
    assert filers[2026].saved(state, "owner", 1_000) == 0


def test_california_uses_its_own_limits(filers):
    text = SITE_STATES["CA"]["description"]
    assert "does not apply the 2026 federal 0.5% floor" in text
    filer = filers[2026]
    assert filer.get("charitable_deduction", "CA", "owner", 1_000) == 0
    assert filer.saved("CA", "owner", 1_000) > 50
    assert "cash gifts to 50% of federal adjusted gross income" in text
    gift = ("CA", "renter", 60_000)
    assert filer.get("ca_charitable_deduction", *gift) == 37_500
    assert "reduces itemized deductions at higher incomes" in text
    high = ("CA", "top", 100_000)
    assert filer.get("ca_itemized_deductions", *high) < filer.get(
        "ca_itemized_deductions_pre_limitation", *high
    )


def test_dc_leaves_out_the_federal_cut_for_the_top_bracket(filers):
    """When the model adds the cut, drop the warning from the text."""
    text = SITE_STATES["DC"]["description"]
    phase_out = state_income_tax_parameters("DC").deductions.itemized.phase_out
    assert (
        f"by {phase_out.rate:.0%} of DC adjusted gross income (AGI) above "
        f"${phase_out.start.SINGLE:,.0f}" in text
    )
    irs = system.parameters("2026-01-01").gov.irs
    top = irs.income.bracket.thresholds["6"]
    assert irs.income.bracket.rates["7"] == 0.37
    assert (
        f"federal AGI above ${top.SINGLE:,.0f} "
        f"(${top.JOINT:,.0f} for joint filers) in 2026" in text
    )
    assert "GiveCalc does not apply that cut to DC tax" in text
    cut = "itemized_taxable_income_deductions_reduction"

    def added(variable):
        return filers[2026].get(variable, "DC", "top", 110_000) - filers[
            2026
        ].get(variable, "DC", "top", 100_000)

    assert added(cut) == pytest.approx(10_000 * 2 / 37, abs=1)
    assert added("dc_itemized_deductions") == pytest.approx(10_000, abs=1)


def test_hawaii_floor_uses_state_agi_and_high_incomes_lose_deductions(filers):
    text = SITE_STATES["HI"]["description"]
    assert "0.5% of Hawaii adjusted gross income" in text
    situation = create_situation(75_000, state_code="HI", year=2026)
    situation["tax_units"]["tax unit"]["hi_subtractions"] = {2026: 10_000}
    sim = create_donation_simulation(situation, 10_000)
    assert sim.calculate("hi_charitable_deduction", 2026)[0] == 9_675
    assert "Hawaii reduces itemized deductions at higher incomes" in text
    reduction = "hi_itemized_deductions_reduction"
    assert filers[2026].get(reduction, "HI", "owner", 10_000) > 0


@pytest.mark.parametrize("state", ["KS", "NC"])
def test_the_non_itemizer_cap_does_not_limit_state_itemizers(filers, state):
    """A capped gift would leave these filers on the standard deduction."""
    text = SITE_STATES[state]["description"]
    assert "but not the federal $1,000 cap for non-itemizers" in text
    case = ("nc renter", 13_800) if state == "NC" else ("renter", 10_000)
    standard = state_income_tax_parameters(state).deductions.standard
    amount = standard.base_amount if state == "KS" else standard.amount
    assert amount.SINGLE > 1_000
    assert filers[2026].saved(state, *case) > 0


def test_maine_cap_and_phase_out(filers):
    text = SITE_STATES["ME"]["description"]
    cap = state_income_tax_parameters("ME", 2025).deductions.itemized.cap
    assert f"(${cap:,.0f} in 2025)" in text
    assert filers[2025].get("me_deductions", "ME", "couple", 10_000) == cap
    phase_out = state_income_tax_parameters("ME").deductions.phase_out
    start, width = phase_out.start, phase_out.width
    assert (
        f"above ${start.SINGLE:,.0f} of Maine adjusted gross income for "
        f"single filers (${start.HEAD_OF_HOUSEHOLD:,.0f} for heads of "
        f"household, ${start.JOINT:,.0f} for joint filers)" in text
    )
    head_end = start.HEAD_OF_HOUSEHOLD + width.HEAD_OF_HOUSEHOLD
    assert (
        f"ends at ${start.SINGLE + width.SINGLE:,.0f} (${head_end:,.0f} for "
        f"heads of household, ${start.JOINT + width.JOINT:,.0f} for joint "
        "filers)" in text
    )
    for year in (2025, 2026):
        assert filers[year].itemizes("ME", "owner", 10_000)
        assert filers[year].saved("ME", "owner", 10_000) == 0


def test_maryland_phase_out_and_county_tax(filers):
    text = SITE_STATES["MD"]["description"]
    phase_out = state_income_tax_parameters("MD").deductions.itemized.phase_out
    assert (
        f"by {phase_out.rate:.1%} of federal adjusted gross income above "
        f"${phase_out.threshold.SINGLE:,.0f}" in text
    )
    assert phase_out.threshold.JOINT == phase_out.threshold.SINGLE
    assert "lowers county tax too" in text
    county = "md_local_income_tax_before_credits"
    assert filers[2026].saved("MD", "owner", 10_000, county) > 0


@pytest.mark.parametrize("state", ["ID", "MT", "NM"])
def test_state_income_tax_does_not_count_toward_itemizing(filers, state):
    """The couple's $30,000 is below the $31,500 standard deduction."""
    assert "standard deduction" in SITE_STATES[state]["description"]
    assert filers[2025].itemizes(state, "couple", 0)
    assert filers[2025].saved(state, "couple", 1_000) == 0
    assert filers[2025].saved(state, "couple", 5_000) > 0


def test_idaho_counts_the_non_itemizer_amount_for_federal_itemizers(filers):
    text = SITE_STATES["ID"]["description"]
    assert "federal itemizers who take Idaho's standard deduction" in text
    assert "which the state has not confirmed" in text
    # Idaho takes state income tax off the couple's itemized deductions, which
    # leaves less than its standard deduction.
    assert filers[2026].itemizes("ID", "couple", 1_000)
    assert filers[2025].saved("ID", "couple", 1_000) == 0
    assert filers[2026].saved("ID", "couple", 1_000) == pytest.approx(
        1_000 * 0.053, abs=0.1
    )


def test_oklahoma_limit_leaves_out_gifts(filers):
    text = SITE_STATES["OK"]["description"]
    limit = state_income_tax_parameters("OK").deductions.itemized.limit
    assert f"fall outside Oklahoma's ${limit:,.0f} limit" in text
    # The owner's other deductions already pass the limit.
    assert OWNER["mortgage_interest"] > limit

    def deductions(gift):
        return filers[2026].get("ok_itemized_deductions", "OK", "owner", gift)

    assert deductions(10_000) - deductions(0) == 9_000


def test_oregon_federal_tax_subtraction_offsets_savings(filers):
    text = SITE_STATES["OR"]["description"]
    assert "shrink Oregon's subtraction for federal tax" in text
    subtraction = "or_federal_tax_liability_subtraction"
    assert filers[2026].saved("OR", "or owner", 5_000, subtraction) > 0


def test_south_carolina_drops_the_deduction_in_2026(filers):
    text = SITE_STATES["SC"]["description"]
    assert "In 2025, South Carolina taxes federal taxable income" in text
    assert "generally lowers South Carolina tax too" in text
    # This renter itemizes only because of the gift and the state income tax,
    # which South Carolina adds back.
    assert filers[2025].itemizes("SC", "renter", 14_000)
    assert filers[2025].saved("SC", "renter", 14_000) == 0
    assert "allows no deduction for gifts" in text
    assert filers[2025].saved("SC", "owner", 10_000) > 0
    assert filers[2026].itemizes("SC", "owner", 10_000)
    assert filers[2026].saved("SC", "owner", 10_000) == 0


def test_utah_credit_counts_federal_itemized_deductions(filers):
    text = SITE_STATES["UT"]["description"]
    rate = state_income_tax_parameters("UT").credits.taxpayer.rate
    assert f"equals {rate:.0%} of federal itemized deductions" in text
    # The floor takes $750 off the couple's gift.
    saved = filers[2026].saved("UT", "couple", 5_000)
    assert saved == pytest.approx(rate * 4_250, abs=1)
    assert filers[2026].saved("UT", "renter", 10_000) == 0
    assert "higher-income filers may save nothing" in text
    assert filers[2026].itemizes("UT", "top", 100_000)
    assert filers[2026].saved("UT", "top", 100_000) == 0


def test_virginia_reduction_uses_the_wrong_federal_cap(filers):
    """When the model uses the reduced cap, drop the warning from the text.

    Virginia's 2026 Schedule A instructions reduce the cap on state and local
    taxes above $505,000, as federal law does. The model uses the full cap.
    """
    text = SITE_STATES["VA"]["description"]
    assert "misapplies the federal cap on state and local taxes" in text
    assert "Above about $500,000" in text
    p = system.parameters("2026-01-01").gov.irs.deductions.itemized
    assert p.salt_and_real_estate.phase_out.threshold.SINGLE == 505_000
    limit = state_income_tax_parameters("VA").deductions.itemized
    filer = filers[2026]

    def by_the_form(name, gift):
        """The limited itemized deduction worksheet, for a single filer."""
        case = ("VA", name, gift)
        if not filer.itemizes(*case):
            return filer.get("va_deductions", *case)
        tax = min(
            filer.get("state_and_local_sales_or_income_tax", *case),
            filer.get("salt_cap", *case),
        )
        subject = (
            tax
            + filer.get("charitable_deduction", *case)
            + filer.get("home_mortgage_interest", *case)
            + filer.get("real_estate_taxes", *case)
        )
        excess = (
            filer.get("adjusted_gross_income", *case)
            - limit.applicable_amount.SINGLE
        )
        reduction = min(0.8 * subject, 0.03 * excess)
        return subject - reduction - tax * (1 - reduction / subject)

    def overstated(name):
        """The error in the savings from a $50,000 gift."""
        added = by_the_form(name, 50_000) - by_the_form(name, 0)
        saved = filer.saved("VA", name, 50_000)
        return saved - 0.0575 * added

    assert overstated("va owner") == pytest.approx(0, abs=5)
    assert "overstate Virginia savings there by hundreds of dollars" in text
    assert 200 < overstated("top") < 1_000
    assert "understate them if you also deduct mortgage interest" in text
    assert -1_000 < overstated("top owner") < -50
