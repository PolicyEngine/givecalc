"""Print the numbers behind the two households that failed."""
import sys

sys.path.insert(0, ".")
from tests.test_tax_programs import MN_STATE_ONLY, RENTER
from givecalc import create_donation_simulation, create_situation

V = ["tax_unit_itemizes", "itemized_taxable_income_deductions", "standard_deduction", "salt_deduction", "state_income_tax"]
for state, inputs, gifts, extra in (
    ("UT", RENTER, (0, 14_700, 15_000, 15_500, 16_000), ["ut_taxpayer_credit"]),
    ("MN", MN_STATE_ONLY, (0, 1_000, 2_000, 3_000), ["mn_itemizing", "mn_charitable_deduction"]),
):
    for gift in gifts:
        sim = create_donation_simulation(create_situation(state_code=state, year=2026, **inputs), gift)
        print("PROBE", state, gift, {v: round(float(sim.calculate(v, 2026)[0]), 1) for v in V + extra}, flush=True)
