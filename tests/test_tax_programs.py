"""The API and the site show the same tax program descriptions.

The site reads frontend/src/lib/taxPrograms.ts and API callers get config.yaml
through /api/tax-programs/{state}, so the two copies must match. The Vitest
file taxPrograms.test.ts checks the site's getter against its state picker.
"""

import json
import re
from importlib.metadata import version
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from packaging.version import Version
from policyengine_us.system import system

from api.main import CONFIG, STATE_NAMES, app
from givecalc import create_situation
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


def require_us(release):
    """The descriptions anticipate the separate model lock update."""
    if Version(version("policyengine-us")) < Version(release):
        pytest.skip(f"State rule first modeled in policyengine-us {release}")


def test_arizona_standard_deduction_counts_the_whole_gift():
    require_us("2.166.7")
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
    require_us("2.183.1")
    assert "Alabama adjusted gross income" in SITE_STATES["AL"]["description"]
    situation = create_situation(60_000, state_code="AL", year=2026)
    situation["tax_units"]["tax unit"]["al_other_subtractions"] = {
        2026: 10_000
    }
    sim = create_donation_simulation(situation, 600)
    assert sim.calculate("al_charitable_deduction", 2026)[0] == 350
    assert sim.calculate("charitable_deduction", 2026)[0] == 300


@pytest.mark.parametrize(
    "state, variable, base",
    [
        ("AR", "ar_charitable_deduction_joint", "Arkansas"),
        ("MA", "ma_charitable_deduction", "federal"),
    ],
)
def test_state_cash_ceiling(state, variable, base):
    require_us("2.187.3")
    text = SITE_STATES[state]["description"]
    assert f"50% of {base} adjusted gross income" in text
    situation = create_situation(100_000, state_code=state, year=2026)
    sim = create_donation_simulation(situation, 60_000)
    assert sim.calculate(variable, 2026)[0] == 50_000


def test_colorado_subtracts_the_federal_deduction_above_500():
    require_us("2.187.5")
    assert "GiveCalc applies both" in SITE_STATES["CO"]["description"]
    situation = create_situation(10_000, state_code="CO", year=2026)
    sim = create_donation_simulation(situation, 8_000)
    assert not sim.calculate("tax_unit_itemizes", 2026)[0]
    deduction = sim.calculate("co_charitable_contribution_subtraction", 2026)
    assert deduction[0] == (0.60 - 0.005) * 10_000 - 500


def test_wisconsin_limits_the_credit_at_high_incomes():
    require_us("2.187.3")
    text = SITE_STATES["WI"]["description"]
    assert "GiveCalc applies the pre-2018 limit" in text
    situation = create_situation(600_000, state_code="WI", year=2026)
    sim = create_donation_simulation(situation, 50_000)
    reduction = "wi_itemized_deduction_credit_section_68_reduction"
    assert sim.calculate(reduction, 2026)[0] > 0


def test_washington_capital_gains_charitable_deduction():
    require_us("2.222.1")
    text = SITE_STATES["WA"]["description"]
    p = system.parameters("2026-01-01").gov.states.wa.tax.income.capital_gains
    charity = p.deductions.charitable
    assert re.findall(r"\$[\d,]+", text) == [
        f"${charity.exemption:,.0f}",
        f"${charity.cap:,.0f}",
    ]
