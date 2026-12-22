"""Run the description tests and list every sentence that no test checks."""
import re
import sys

import pytest

CHANGED = "US CA DC DE HI IA ID KS KY MD ME MS MT NC ND NM OK OR SC UT VA".split()
seen, texts = {}, {}


def split(text):
    return re.split(r"(?<=\.) (?=[A-Z])", text)


class Record:
    def pytest_collection_modifyitems(self, items):
        module = items[0].module
        original = module.says
        texts.update({k: v["description"] for k, v in module.SITE_STATES.items()})
        texts["US"] = module.SITE_FEDERAL[0]["description"]

        def says(state, *claims):
            original(state, *claims)
            seen.setdefault(state, set()).update(s for c in claims for s in split(c))

        module.says = says


code = pytest.main(["tests/test_tax_programs.py", "-q"], plugins=[Record()])
total = gaps = 0
for state in CHANGED:
    for sentence in split(texts[state]):
        total += 1
        if sentence not in seen.get(state, set()):
            gaps += 1
            print("UNCHECKED", state, "|", sentence)
print(f"COVERAGE {total - gaps} of {total} sentences checked, tests exit {int(code)}")
sys.exit(int(code) or (1 if gaps else 0))
