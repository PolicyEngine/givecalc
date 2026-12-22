"""One merged simulation per year behind the state description edits.

Run from the descriptions worktree with the policyengine-us 2.239.23 python:
  PYTHONPATH=<worktree> OMP_NUM_THREADS=1 nice -n 10 <python> descriptions-check.py out.csv
"""

import csv
import sys
from importlib.metadata import version

import givecalc
from givecalc import create_situation
from givecalc.core.household import DONATION_VARIABLE, donor_id
from policyengine_us import Simulation

print("givecalc", givecalc.__file__, "policyengine-us", version("policyengine-us"))
PLURALS = [
    "families",
    "marital_units",
    "tax_units",
    "spm_units",
    "households",
]


def merge(cases):
    """Put every (situation, gift) pair in one situation, in order."""
    merged = {"people": {}, **{plural: {} for plural in PLURALS}}
    for n, (situation, gift, year) in enumerate(cases):
        donor = donor_id(situation)
        for person, values in situation["people"].items():
            values = dict(values)
            if person == donor:
                values[DONATION_VARIABLE] = {year: gift}
            merged["people"][f"{n} {person}"] = values
        for plural in PLURALS:
            for name, values in situation[plural].items():
                values = dict(values)
                values["members"] = [f"{n} {m}" for m in values["members"]]
                merged[plural][f"{n} {name}"] = values
    return merged


ALL = "CA DC DE HI IA ID KS KY MD ME MS MT NC ND NM OK OR SC UT VA".split()
cases = []


def add(state, arch, year, gifts, **kw):
    for gift in gifts:
        cases.append((state, arch, year, gift, kw))


for year in (2025, 2026):
    for s in ALL:
        add(s, "J150_std", year, (0, 2_000, 10_000, 27_000, 40_000),
            wages_and_salaries=150_000, is_married=True)
        add(s, "S75_std", year, (0, 1_000, 10_000, 14_000),
            wages_and_salaries=75_000)
        add(s, "S200_m20_re8", year, (0, 1_000, 10_000),
            wages_and_salaries=200_000, mortgage_interest=20_000,
            real_estate_taxes=8_000)
        add(s, "J150_m20_re10", year, (0, 1_000, 5_000, 10_000),
            wages_and_salaries=150_000, is_married=True,
            mortgage_interest=20_000, real_estate_taxes=10_000)
        add(s, "S1m", year, (0, 50_000, 100_000, 110_000),
            wages_and_salaries=1_000_000)
    add("DC", "J1.2m", year, (0, 100_000, 110_000),
        wages_and_salaries=1_200_000, is_married=True)
    add("DC", "S600_m20_re8", year, (0, 10_000), wages_and_salaries=600_000,
        mortgage_interest=20_000, real_estate_taxes=8_000)
    for agi in (400_000, 490_000, 505_000, 560_000, 700_000, 1_000_000,
                2_000_000):
        for m, re in ((0, 0), (20_000, 8_000), (40_000, 20_000)):
            add("VA", f"S{agi}_m{m}_re{re}", year, (0, 20_000, 50_000),
                wages_and_salaries=agi, mortgage_interest=m,
                real_estate_taxes=re)
    for agi in (95_000, 102_000, 110_000, 140_000, 177_000, 178_000):
        add("ME", f"S{agi}", year, (0, 10_000), wages_and_salaries=agi,
            mortgage_interest=20_000, real_estate_taxes=4_000)
    for agi in (195_000, 204_000, 215_000, 354_000, 355_000):
        add("ME", f"J{agi}", year, (0, 10_000), wages_and_salaries=agi,
            is_married=True, mortgage_interest=30_000,
            real_estate_taxes=4_000)
    add("ME", "S90_cap", year, (0, 10_000), wages_and_salaries=90_000,
        mortgage_interest=34_000, real_estate_taxes=4_000)
    add("CA", "S100_big", year, (0, 40_000, 50_000, 60_000),
        wages_and_salaries=100_000)
    for s in ("UT", "OK"):
        add(s, "S75_m12_re6", year, (0, 5_000), wages_and_salaries=75_000,
            mortgage_interest=12_000, real_estate_taxes=6_000)
    add("OR", "S75_m12_re6", year, (0, 5_000), wages_and_salaries=75_000,
        mortgage_interest=12_000, real_estate_taxes=6_000)
    add("ID", "S75_m12_re6", year, (0, 1_000, 5_000),
        wages_and_salaries=75_000, mortgage_interest=12_000,
        real_estate_taxes=6_000)

VARS = [
    "adjusted_gross_income", "income_tax", "state_income_tax",
    "household_tax", "tax_unit_itemizes", "charitable_deduction",
    "charitable_deduction_for_non_itemizers",
    "state_and_local_sales_or_income_tax", "salt_cap", "salt_deduction",
    "taxable_income",
]
EXTRA = {
    "VA": ["va_itemized_deductions", "va_deductions",
           "va_capped_state_and_local_sales_or_income_tax"],
    "DC": ["dc_itemized_deductions", "itemized_deductions_reduction"],
    "OR": ["or_federal_tax_liability_subtraction", "or_deductions"],
    "ME": ["me_deductions"],
    "MD": ["md_local_income_tax_before_credits"],
    "UT": ["ut_taxpayer_credit"],
    "NM": ["nm_deductions"],
}
rows = []
for year in (2025, 2026):
    mine = [c for c in cases if c[2] == year]
    pairs = [
        (create_situation(state_code=s, year=year, **kw), gift, year)
        for s, _, _, gift, kw in mine
    ]
    sim = Simulation(situation=merge(pairs))
    out = {}
    for v in VARS + sorted({v for vs in EXTRA.values() for v in vs}):
        try:
            out[v] = sim.calculate(v, year, map_to="tax_unit")
        except Exception as error:
            print("skip", v, type(error).__name__, str(error)[:90])
    for n, (s, arch, _, gift, _) in enumerate(mine):
        for v, values in out.items():
            if v in VARS or v in EXTRA.get(s, []):
                rows.append((year, s, arch, gift, v, round(float(values[n]), 2)))
    print("done", year, len(mine), flush=True)
with open(sys.argv[1], "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["year", "state", "arch", "gift", "variable", "value"])
    w.writerows(rows)
