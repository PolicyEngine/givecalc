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
YEARS = (2025, 2026, 2027)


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


def says(state: str, *claims: str) -> None:
    """The description makes these claims in whole sentences, word for word.

    A claim that stopped partway would still match text that says the opposite.
    """
    entry = SITE_FEDERAL[0] if state == "US" else SITE_STATES[state]
    sentences = re.split(r"(?<=\.) (?=[A-Z])", entry["description"])
    for claim in claims:
        for sentence in re.split(r"(?<=\.) (?=[A-Z])", claim):
            assert sentence in sentences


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


def test_the_federal_limits():
    """26 U.S.C. 170(b)(1)(G) and (I) and 170(p), on $50,000 in Texas."""
    says(
        "US",
        "If you itemize, you can deduct cash gifts to qualifying charities up "
        "to 60% of your adjusted gross income (AGI).",
        "From 2026, itemizers deduct only the part of their gifts above 0.5% "
        "of AGI (the 0.5% floor), and filers who take the standard deduction "
        "can deduct up to $1,000 of cash gifts ($2,000 for joint filers).",
    )

    def deducted(variable, year, gift, married=False):
        situation = create_situation(
            50_000, is_married=married, state_code="TX", year=year
        )
        sim = create_donation_simulation(situation, gift)
        return round(float(sim.calculate(variable, year)[0]), 1)

    itemized = "charitable_deduction"
    assert deducted(itemized, 2025, 40_000) == 30_000
    assert deducted(itemized, 2025, 20_000) == 20_000
    standard = "charitable_deduction_for_non_itemizers"
    assert deducted(standard, 2025, 5_000) == 0
    for year in (2026, 2027):
        assert deducted(itemized, year, 40_000) == 29_750
        assert deducted(itemized, year, 20_000) == 19_750
        assert deducted(standard, year, 5_000) == 1_000
        assert deducted(standard, year, 5_000, married=True) == 2_000


def test_arizona_standard_deduction_counts_the_whole_gift():
    says(
        "AZ",
        "GiveCalc counts qualifying gifts in the year paid without applying "
        "the federal 0.5% floor to this increase.",
    )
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
    says(
        "AL",
        "Alabama applies the federal charitable deduction limits, including "
        "the 0.5% floor from 2026, to Alabama adjusted gross income.",
    )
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
    says(
        state,
        f"From 2026, GiveCalc limits cash gifts to 50% of {base} adjusted "
        "gross income (AGI).",
    )
    situation = create_situation(
        50_000, long_term_capital_gains=50_000, state_code=state, year=2026
    )
    sim = create_donation_simulation(situation, 60_000)
    assert sim.calculate("adjusted_gross_income", 2026)[0] == 100_000
    assert sim.calculate(variable, 2026)[0] == agi * 0.5


def test_colorado_subtracts_the_federal_deduction_above_500():
    says(
        "CO",
        "Colorado applies the federal percentage-of-AGI limits and, from "
        "2026, the federal 0.5% floor to that subtraction. GiveCalc applies "
        "both.",
    )
    situation = create_situation(10_000, state_code="CO", year=2026)
    sim = create_donation_simulation(situation, 8_000)
    assert not sim.calculate("tax_unit_itemizes", 2026)[0]
    deduction = sim.calculate("co_charitable_contribution_subtraction", 2026)
    assert deduction[0] == (0.60 - 0.005) * 10_000 - 500


def test_wisconsin_limits_the_credit_at_high_incomes():
    says(
        "WI",
        "GiveCalc applies the pre-2018 limit on itemized deductions that "
        "returns for high incomes in Wisconsin in 2026.",
    )
    situation = create_situation(1_000_000, state_code="WI", year=2026)
    sim = create_donation_simulation(situation, 100_000)
    reduction = "wi_itemized_deduction_credit_section_68_reduction"
    assert sim.calculate(reduction, 2026)[0] > 0
    # 5% of the $100,000 gift alone would be $5,000.
    credit = sim.calculate("wi_itemized_deduction_credit_potential", 2026)[0]
    assert credit == pytest.approx(4_407, abs=0.5)


def test_washington_capital_gains_charitable_deduction():
    p = system.parameters("2026-01-01").gov.states.wa.tax.income.capital_gains
    charity = p.deductions.charitable
    says(
        "WA",
        "For 2026, that tax allows a deduction for the part of your total "
        f"qualifying gifts for the year above ${charity.exemption:,.0f}, up "
        f"to ${charity.cap:,.0f}.",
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
# Itemizes on the Oregon return only.
OR_STATE_ONLY = {
    "wages_and_salaries": 75_000,
    "mortgage_interest": 6_000,
    "real_estate_taxes": 3_000,
}
ND_COUPLE = {"wages_and_salaries": 100_000, "is_married": True}
SC_COUPLE = {
    "wages_and_salaries": 150_000,
    "is_married": True,
    "mortgage_interest": 18_000,
    "real_estate_taxes": 3_000,
}
VA_OWNER = {**OWNER, "wages_and_salaries": 490_000}
UT_OWNER = {
    "wages_and_salaries": 100_000,
    "mortgage_interest": 11_000,
    "real_estate_taxes": 6_000,
}
# Itemize on the state return but not on the federal one, gift or no gift.
STATE_ONLY = {
    "KS": {"wages_and_salaries": 50_000, "mortgage_interest": 6_000},
    "NC": {"wages_and_salaries": 50_000, "mortgage_interest": 13_000},
}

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
    (["ND"], "nd couple", ND_COUPLE, [0, 2_000]),
    (["SC"], "renter", RENTER, [14_000, 16_000]),
    (["SC"], "sc couple", SC_COUPLE, [0, 5_000, 10_000]),
    (["OR"], "or owner", OR_OWNER, [0, 5_000]),
    (["OR"], "or state only", OR_STATE_ONLY, [0, 300]),
    (["UT"], "ut owner", UT_OWNER, [0, 1_000, 5_000]),
    (["VA"], "va owner", VA_OWNER, [0, 50_000]),
    (["VA"], "top", TOP, [0, 50_000]),
    (["VA"], "top owner", TOP_OWNER, [0, 50_000]),
    *(
        ([state], "state only", inputs, [0, 1_000, 1_500])
        for state, inputs in STATE_ONLY.items()
    ),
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
    return {year: Filers(year) for year in YEARS}


def state_income_tax_parameters(state, year=2026):
    states = system.parameters(f"{year}-01-01").gov.states
    return getattr(states, state.lower()).tax.income


@pytest.mark.parametrize("state", OWN_RETURN)
def test_state_itemizers_need_not_itemize_federally(filers, state):
    name = STATE_NAMES[state]
    says(
        state,
        f"{name} filers can deduct gifts if they itemize on the {name} "
        "return, whether or not they itemize on the federal return.",
    )
    case = ("nc renter", 13_800) if state == "NC" else ("renter", 10_000)
    assert not filers[2026].itemizes(state, *case)
    # The gain over a $1,000 gift is more than the most a deduction for
    # non-itemizers could add, so it comes from itemizing.
    small = filers[2026].saved(state, "renter", 1_000)
    assert filers[2026].saved(state, *case) > small + 1


# How each state's first sentence goes on after the rule they share.
ALSO = {
    "DC": ", and DC reduces itemized deductions by 5% of DC adjusted gross "
    "income (AGI) above $200,000.",
    "MD": ", and the deduction lowers county tax too.",
    "ME": ", and gifts count toward Maine's cap on itemized deductions other "
    "than medical and dental expenses ($37,100 in 2026).",
    "VA": ", and Virginia reduces itemized deductions at higher incomes.",
}


@pytest.mark.parametrize("state", FEDERAL_ONLY)
def test_only_federal_itemizers_save(filers, state):
    name = "DC" if state == "DC" else STATE_NAMES[state]
    can = "can generally" if state in ("MD", "VA") else "can"
    says(
        state,
        f"{name} filers {can} deduct gifts only if they itemize on the "
        f"federal return{ALSO.get(state, '.')}",
    )
    # A Maryland renter who gives $10,000 pays less in total by itemizing.
    gift = 1_000 if state == "MD" else 10_000
    for year in YEARS:
        assert not filers[year].itemizes(state, "renter", gift)
        assert filers[year].saved(state, "renter", gift) == 0
        assert filers[year].itemizes(state, "couple", 10_000)
        assert filers[year].saved(state, "couple", 10_000) > 0


def test_special_deductions_open_to_non_itemizers_are_named():
    """Md. Code, Tax-Gen. 10-208(z) and Va. Code 58.1-322.03(8).

    GiveCalc has no input for either gift, so the text says it leaves them out.
    """
    says(
        "MD",
        "Whether or not they itemize, filers can also subtract up to $1,000 "
        "of diapers and children's or feminine hygiene products, or cash "
        "designated to buy them, given to qualifying charities. GiveCalc does "
        "not include this subtraction.",
    )
    says(
        "VA",
        "GiveCalc does not include Virginia's separate deduction for gifts to "
        "its public school construction fund, which does not require "
        "itemizing.",
    )


FLOOR = {
    "DE": "GiveCalc applies the federal limits on gifts, including the 0.5% "
    "floor from 2026, which the state has not confirmed for filers who "
    "itemize only on the Delaware return.",
    "HI": "From 2026, GiveCalc counts itemized gifts only above 0.5% of "
    "Hawaii adjusted gross income, and filers who take Hawaii's standard "
    "deduction can deduct up to $1,000 of cash gifts ($2,000 for joint "
    "filers).",
    "KS": "From 2026, GiveCalc counts only the part of their gifts above 0.5% "
    "of federal adjusted gross income.",
    "KY": "Kentucky law follows the federal limits on gifts, including the "
    "0.5% floor from 2026.",
    "MS": "GiveCalc applies the federal limits on gifts, including the 0.5% "
    "floor from 2026, which the state has not confirmed.",
    "NC": "From 2026, GiveCalc counts only the part of their gifts above 0.5% "
    "of federal adjusted gross income.",
    "OK": "Gifts count at the federal amount, after the 0.5% floor from 2026, "
    "and do not count toward Oklahoma's $17,000 limit on itemized "
    "deductions.",
    "OR": "From 2026, the federal 0.5% floor applies to itemized gifts, and "
    "filers who take the standard deduction on both returns can deduct up to "
    "$1,000 of cash gifts ($2,000 for joint filers).",
}


@pytest.mark.parametrize("state", FEDERAL_BASE + ["HI", "OR"])
def test_the_non_itemizer_deduction_lowers_state_tax_from_2026(filers, state):
    claims = {
        "HI": FLOOR["HI"],
        "ID": "From 2026, the federal deduction for non-itemizers lowers "
        "Idaho tax too.",
        "OR": FLOOR["OR"],
    }
    follows = (
        "From 2026, that includes the federal deduction for non-itemizers."
    )
    says(state, claims.get(state, follows))
    if state in ("IA", "MT", "ND"):
        name = STATE_NAMES[state]
        says(
            state,
            f"{name} taxes federal taxable income, so a federal charitable "
            f"deduction generally lowers {name} tax too.",
        )
    for year in (2026, 2027):
        assert not filers[year].itemizes(state, "renter", 1_000)
        assert filers[year].saved(state, "renter", 1_000) > 10
    # In 2025, Hawaii's lower standard deduction lets this filer itemize.
    if state != "HI":
        assert filers[2025].saved(state, "renter", 1_000) == 0


@pytest.mark.parametrize("state", FLOOR)
def test_the_floor_reaches_state_itemizers_from_2026(filers, state):
    """A $1,000 gift is 0.5% of this filer's $200,000 income."""
    says(state, FLOOR[state])
    assert filers[2025].saved(state, "owner", 1_000) > 10
    for year in (2026, 2027):
        assert filers[year].saved(state, "owner", 1_000) == 0


def test_mississippi_leaves_out_its_credits(filers):
    says(
        "MS",
        "It does not include Mississippi's dollar-for-dollar credits, up to "
        "annual caps, for gifts to certain certified charities, such as "
        "foster care organizations.",
    )
    # Mississippi's top rate, far less than a dollar for each dollar given.
    assert 0 < filers[2025].saved("MS", "owner", 1_000) < 50


def test_california_uses_its_own_limits(filers):
    says(
        "CA",
        "California does not apply the 2026 federal 0.5% floor, and it limits "
        "cash gifts to 50% of federal adjusted gross income (AGI). It reduces "
        "itemized deductions at higher incomes.",
    )
    filer = filers[2026]
    assert filer.get("charitable_deduction", "CA", "owner", 1_000) == 0
    assert filer.saved("CA", "owner", 1_000) > 50
    gift = ("CA", "renter", 60_000)
    assert filer.get("ca_charitable_deduction", *gift) == 37_500
    high = ("CA", "top", 100_000)
    assert filer.get("ca_itemized_deductions", *high) < filer.get(
        "ca_itemized_deductions_pre_limitation", *high
    )


def test_dc_leaves_out_the_federal_cut_for_the_top_bracket(filers):
    """When the model adds the cut, drop the warning from the text."""
    phase_out = state_income_tax_parameters("DC").deductions.itemized.phase_out
    assert phase_out.rate == 0.05
    assert phase_out.start.SINGLE == phase_out.start.JOINT == 200_000
    says(
        "DC",
        "From 2026, DC law also follows a federal rule that trims itemized "
        "deductions for filers in the top federal tax bracket.",
    )
    irs = system.parameters("2026-01-01").gov.irs
    top = irs.income.bracket.thresholds["6"]
    assert irs.income.bracket.rates["7"] == 0.37
    says(
        "DC",
        "GiveCalc does not apply that rule to DC tax, so it can overstate DC "
        f"savings for filers with federal AGI above ${top.SINGLE:,.0f} "
        f"(${top.JOINT:,.0f} for joint filers) in 2026.",
    )
    cut = "itemized_taxable_income_deductions_reduction"

    def added(variable):
        return filers[2026].get(variable, "DC", "top", 110_000) - filers[
            2026
        ].get(variable, "DC", "top", 100_000)

    assert added(cut) == pytest.approx(10_000 * 2 / 37, abs=1)
    assert added("dc_itemized_deductions") == pytest.approx(10_000, abs=1)


def test_hawaii_floor_uses_state_agi_and_high_incomes_lose_deductions(filers):
    says(
        "HI",
        FLOOR["HI"],
        "Hawaii reduces itemized deductions at higher incomes.",
    )
    situation = create_situation(75_000, state_code="HI", year=2026)
    situation["tax_units"]["tax unit"]["hi_subtractions"] = {2026: 10_000}
    sim = create_donation_simulation(situation, 10_000)
    assert sim.calculate("hi_charitable_deduction", 2026)[0] == 9_675
    reduction = "hi_itemized_deductions_reduction"
    assert filers[2026].get(reduction, "HI", "owner", 10_000) > 0


@pytest.mark.parametrize("state", STATE_ONLY)
def test_the_state_only_itemizer_warning_holds_both_ways(filers, state):
    """Counting the first $1,000 instead would save more, then less."""
    says(
        state,
        f"The state has not said whether {STATE_NAMES[state]} itemizers who "
        "take the federal standard deduction should instead count their first "
        "$1,000 of gifts ($2,000 for joint filers). If so, GiveCalc "
        "understates their savings on small gifts and overstates them on "
        "larger ones.",
    )
    # 26 U.S.C. 170(p).
    cap = 1_000
    rate = {"KS": 0.0558, "NC": 0.0399}[state]
    filer = filers[2026]
    for gift in (0, 1_000, 1_500):
        assert not filer.itemizes(state, "state only", gift)
    small = filer.saved(state, "state only", 1_000)
    larger = filer.saved(state, "state only", 1_500)
    # The floor takes 0.5% of $50,000 off each gift.
    assert small == pytest.approx(rate * 750, abs=0.1)
    assert larger == pytest.approx(rate * 1_250, abs=0.1)
    assert small < rate * cap < larger


def test_maine_cap_and_phase_out(filers):
    """The amounts are on Maine's 2026 Estimated Tax Worksheet, line 6a.

    maine.gov/revenue/sites/maine.gov.revenue/files/inline-files/
    26_item_stand_%20ded_phaseout_wksht_0.pdf (revised December 2025)
    """
    cap = 37_100
    start = {"SINGLE": 102_250, "HEAD_OF_HOUSEHOLD": 153_400, "JOINT": 204_550}
    width = {"SINGLE": 75_000, "HEAD_OF_HOUSEHOLD": 112_500, "JOINT": 150_000}
    p = state_income_tax_parameters("ME").deductions
    assert p.itemized.cap == cap
    assert f"(${cap:,.0f} in 2026)" in ALSO["ME"]
    for status in start:
        assert p.phase_out.start[status] == start[status]
        assert p.phase_out.width[status] == width[status]
    single, head, joint = (
        (f"${start[status]:,.0f}", f"${start[status] + width[status]:,.0f}")
        for status in start
    )
    says(
        "ME",
        "The deduction also shrinks as income rises.",
        f"In 2026, for single filers, it starts to shrink at {single[0]} of "
        f"Maine adjusted gross income and reaches zero at {single[1]}.",
        f"The range is {head[0]} to {head[1]} for heads of household and "
        f"{joint[0]} to {joint[1]} for joint filers.",
    )
    for year in YEARS:
        assert filers[year].itemizes("ME", "owner", 10_000)
    # The owner earns more than the 2026 end of the range.
    assert OWNER["wages_and_salaries"] > start["SINGLE"] + width["SINGLE"]
    for year in YEARS:
        assert filers[year].saved("ME", "owner", 10_000) == 0
    assert filers[2026].get("me_deductions", "ME", "couple", 10_000) == cap


def test_maryland_phase_out_and_county_tax(filers):
    phase_out = state_income_tax_parameters("MD").deductions.itemized.phase_out
    says(
        "MD",
        "Maryland counts gifts at the federal amount and "
        f"reduces itemized deductions by {phase_out.rate:.1%} of federal "
        f"adjusted gross income above ${phase_out.threshold.SINGLE:,.0f}.",
    )
    assert phase_out.threshold.JOINT == phase_out.threshold.SINGLE
    county = "md_local_income_tax_before_credits"
    assert filers[2026].saved("MD", "owner", 10_000, county) > 0


@pytest.mark.parametrize(
    "state, claim",
    [
        (
            "ID",
            "Idaho filers can deduct gifts as part of their federal itemized "
            "deductions, less state and local income or sales taxes, when that "
            "total exceeds the standard deduction.",
        ),
        (
            "MT",
            "Montana generally does not let itemizers deduct state income "
            "tax, so an itemized gift lowers Montana tax only once the "
            "remaining itemized deductions exceed the federal standard "
            "deduction.",
        ),
        (
            "NM",
            "New Mexico leaves out state and local income or sales taxes, so "
            "a gift lowers New Mexico tax only once the remaining itemized "
            "deductions exceed the federal standard deduction.",
        ),
    ],
)
def test_state_income_tax_does_not_count_toward_itemizing(
    filers, state, claim
):
    """The couple's $30,000 is below the $31,500 standard deduction."""
    says(state, claim)
    assert filers[2025].itemizes(state, "couple", 0)
    assert filers[2025].saved(state, "couple", 1_000) == 0
    assert filers[2025].saved(state, "couple", 5_000) > 0


def test_idaho_counts_the_non_itemizer_amount_for_federal_itemizers(filers):
    says(
        "ID",
        "GiveCalc also counts it for federal itemizers who take Idaho's "
        "standard deduction, which the state has not confirmed.",
    )
    # Idaho takes state income tax off the couple's itemized deductions, which
    # leaves less than its standard deduction.
    assert filers[2026].itemizes("ID", "couple", 1_000)
    assert filers[2025].saved("ID", "couple", 1_000) == 0
    assert filers[2026].saved("ID", "couple", 1_000) == pytest.approx(
        1_000 * 0.053, abs=0.1
    )


def test_oklahoma_limit_leaves_out_gifts(filers):
    limit = state_income_tax_parameters("OK").deductions.itemized.limit
    says(
        "OK",
        "Gifts count at the federal amount, after the 0.5% floor from 2026, "
        f"and do not count toward Oklahoma's ${limit:,.0f} limit on itemized "
        "deductions.",
    )
    # The owner's other deductions already pass the limit.
    assert OWNER["mortgage_interest"] > limit

    def deductions(gift):
        return filers[2026].get("ok_itemized_deductions", "OK", "owner", gift)

    assert deductions(10_000) - deductions(0) == 9_000


def test_north_dakota_does_not_tax_the_first_income(filers):
    rates = state_income_tax_parameters("ND").rates
    single, head, joint = (
        round(scale.thresholds[1], -3)
        for scale in (rates.single, rates.head_of_household, rates.joint)
    )
    says(
        "ND",
        "In 2026, North Dakota does not tax about the first "
        f"${single:,.0f} of taxable income (${head:,.0f} for heads of "
        f"household, ${joint:,.0f} for joint filers), so gifts save no North "
        "Dakota tax for filers below that.",
    )
    amount = "charitable_deduction_for_non_itemizers"
    for year in (2026, 2027):
        assert filers[year].get(amount, "ND", "nd couple", 2_000) == 2_000
        assert filers[year].saved("ND", "nd couple", 2_000) == 0


def test_oregon_federal_tax_subtraction_offsets_savings(filers):
    says(
        "OR",
        "A gift that lowers your federal tax can also shrink Oregon's "
        "subtraction for federal tax, which can reduce the Oregon savings or "
        "even raise your Oregon tax.",
    )
    subtraction = "or_federal_tax_liability_subtraction"
    assert filers[2026].saved("OR", "or owner", 5_000, subtraction) > 0
    assert filers[2026].saved("OR", "or owner", 5_000) > 0
    # The floor leaves nothing of this gift, but federal tax falls by $66.
    saved = filers[2026].saved("OR", "or state only", 300)
    assert saved == pytest.approx(-0.0875 * 66, abs=0.5)


def test_oregon_itemizers_lose_the_non_itemizer_amount(filers):
    says(
        "OR",
        "GiveCalc assumes that filers who itemize only on the Oregon return "
        "cannot claim that amount as well, which the state has not confirmed.",
    )
    case = ("OR", "renter", 10_000)
    assert not filers[2026].itemizes(*case)
    amount = "charitable_deduction_for_non_itemizers"
    assert filers[2026].get(amount, *case) == 1_000
    assert filers[2026].get("or_deductions", *case) == filers[2026].get(
        "or_itemized_deductions", *case
    )


def test_south_carolina_drops_the_deduction_in_2026(filers):
    additions = state_income_tax_parameters("SC", 2025).additions
    standard = additions.obbba.pre_obbba_standard_deduction
    says(
        "SC",
        "In 2025, South Carolina taxes federal taxable income but adds back "
        "state income tax. An itemized gift then lowers South Carolina tax "
        "only once the remaining itemized deductions exceed "
        f"${standard.SINGLE:,.0f} (${standard.HEAD_OF_HOUSEHOLD:,.0f} for "
        f"heads of household, ${standard.JOINT:,.0f} for joint filers).",
        "From 2026, South Carolina starts from federal adjusted gross income "
        "and allows no deduction for gifts.",
        "GiveCalc does not include South Carolina's credits for gifts to "
        "certain organizations.",
    )
    # This renter itemizes only because of the gift and the state income tax,
    # which South Carolina adds back.
    assert filers[2025].itemizes("SC", "renter", 14_000)
    assert filers[2025].saved("SC", "renter", 14_000) == 0
    # The top rate, on the $1,000 above the amount in the text.
    saved = filers[2025].saved("SC", "renter", 16_000)
    assert saved == pytest.approx(0.06 * 1_000, abs=1)
    assert filers[2025].itemizes("SC", "sc couple", 5_000)
    assert filers[2025].saved("SC", "sc couple", 5_000) == 0
    saved = filers[2025].saved("SC", "sc couple", 10_000)
    assert saved == pytest.approx(0.06 * 1_000, abs=1)
    assert filers[2025].saved("SC", "owner", 10_000) > 0
    for year in (2026, 2027):
        assert filers[year].itemizes("SC", "owner", 10_000)
        assert filers[year].saved("SC", "owner", 10_000) == 0


def test_utah_credit_counts_federal_itemized_deductions(filers):
    says(
        "UT",
        "Utah allows no deduction for gifts, but gifts can raise its taxpayer "
        "tax credit if you itemize on the federal return.",
        "Once you itemize, each extra dollar you deduct for gifts on the "
        "federal return adds six cents to the credit, before a reduction that "
        "grows with income.",
        "In 2026, that reduction can wipe out the credit for a single filer "
        "with about $100,000 of income. A small gift may then save no Utah "
        "tax, though a larger one can bring some of the credit back.",
    )
    assert state_income_tax_parameters("UT").credits.taxpayer.rate == 0.06
    filer = filers[2026]
    assert filer.itemizes("UT", "couple", 0)
    # The floor takes $750 off the couple's gift.
    saved = filer.saved("UT", "couple", 5_000)
    assert saved == pytest.approx(0.06 * 4_250, abs=1)
    assert filer.saved("UT", "renter", 10_000) == 0
    for name, gift in (("ut owner", 1_000), ("top", 100_000)):
        assert filer.itemizes("UT", name, gift)
        assert filer.saved("UT", name, gift) == 0
    assert filer.saved("UT", "ut owner", 5_000) == pytest.approx(233, abs=1)


def test_virginia_reduction_uses_the_wrong_federal_cap(filers):
    """When the model uses the reduced cap, drop the warning from the text.

    Virginia's 2026 Schedule A instructions reduce the cap on state and local
    taxes above $505,000, as federal law does. The model uses the full cap.
    """
    says(
        "VA",
        "Above about $500,000 of federal "
        "adjusted gross income, an error in how GiveCalc calculates that "
        "reduction can overstate Virginia savings by hundreds of dollars or "
        "more, or understate them if you also deduct mortgage interest or property "
        "tax.",
    )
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
    assert 200 < overstated("top") < 1_000
    assert -1_000 < overstated("top owner") < -50
