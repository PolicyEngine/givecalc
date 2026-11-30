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

from api.main import CONFIG, STATE_NAMES, app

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
