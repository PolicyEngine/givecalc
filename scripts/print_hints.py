"""Print every message the API gives for a replaced input, for reading."""
from givecalc.core import household as h

for year in ("2026", "2025"):
    for old in sorted({**h.REPLACEMENT_HINTS, **h.SUCCESSOR_INPUTS}):
        if year == "2026" or h.UNEMPLOYMENT_INPUT.match(old):
            print(year, old, h._replacement_hint(old, (year,)))
