"""Benefits for one claim per renamed state, whole, without each input, and with each pair swapped; then every hint's inputs."""
import itertools, json
from policyengine_us import Simulation
W = {"employment_income": 30_000, "age": 45}
CLAIMS = {
 "AL": dict(al_ui_base_period_wages=26_000, al_ui_high_quarter_wages=7_500, al_ui_second_high_quarter_wages=7_000, al_ui_gross_weekly_earnings=200, weeks_unemployed=11),
 "NJ": dict(nj_ui_base_period_wages=30_000, nj_ui_base_weeks=40, nj_ui_dependent_count=2, nj_ui_gross_weekly_earnings=300, weeks_unemployed=11),
 "OK": dict(ok_ui_base_period_wages=36_000, ok_ui_high_quarter_wages=10_000, ok_ui_base_period_taxable_wages=28_200, ok_ui_high_quarter_taxable_wages=9_000, weeks_unemployed=11),
 "PA": dict(pa_ui_base_period_wages=30_000, pa_ui_high_quarter_wages=9_000, pa_ui_credit_weeks=30, pa_ui_gross_weekly_earnings=300, weeks_unemployed=11),
}
def benefit(state, claim, year=2026, var="total_unemployment_compensation"):
    y = str(year); ids = ["a"]
    s = {"people": {"a": {k: {y: v} for k, v in {**W, **claim}.items()}}, "tax_units": {"t": {"members": ids}}, "families": {"f": {"members": ids}}, "spm_units": {"s": {"members": ids}}, "marital_units": {"m": {"members": ids}}, "households": {"h": {"members": ids, "state_name": {y: state}}}}
    sim = Simulation(situation=s)
    return round(float(sim.calculate(var, year)[0]), 2)
for st, c in CLAIMS.items():
    st_ui = f"{st.lower()}_ui"
    print(st, "whole", benefit(st, c), "2025 counted", benefit(st, c, 2025), "2025 program", benefit(st, c, 2025, st_ui), "2024 counted", benefit(st, c, 2024), "2025 with 5000 reported", benefit(st, {**c, "unemployment_compensation": 5_000}, 2025), flush=True)
    for k in c: print("  without", k, benefit(st, {a: b for a, b in c.items() if a != k}), flush=True)
    keys = [k for k in c if k != "weeks_unemployed"]
    for a, b in itertools.combinations(keys, 2):
        print("  swap", a, b, benefit(st, {**c, a: c[b], b: c[a]}), flush=True)
