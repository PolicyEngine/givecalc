"""What each retired input did at 2.156.4, and what following its hint does at the new model.

usage: python inputs-effects.py old|new   (cwd and PYTHONPATH = the worktree; resumes from its own JSON)
Runs GiveCalc's request path: request validation, us_situation, then one point run per gift.
old: context, and context + retired input. new: the refusal, and context + what the hint names.
"""
import json, os, sys
os.environ["USE_MODAL"] = "false"
import importlib.metadata as im
import givecalc
from api.main import us_situation
from api.schemas import CalculateRequest
from api.simulations import _run_point
which = sys.argv[1]
OUT = os.environ["OUT"] + f"/inputs-effects-{which}.json"
VER = im.version("policyengine-us")
assert VER == {"old": "2.156.4", "new": "2.239.23"}[which], (VER, givecalc.__file__)
G = {"family": "families", "tax_unit": "tax_units", "spm_unit": "spm_units", "household": "households"}

def hh(state, wages=40000, kids=(), **units):
    ppl = {"a": {"age": 45, "is_tax_unit_dependent": False, "employment_income": wages}}
    for i, k in enumerate(kids):
        ppl[f"k{i}"] = {"is_tax_unit_dependent": True, **k}
    for who, d in units.items():
        if who in ppl: ppl[who].update(d)
    y = lambda d: {k: {"2026": v} for k, v in d.items()}
    ids = list(ppl)
    h = {"people": {k: y(v) for k, v in ppl.items()}, "marital_units": {}}
    for e, c in G.items():
        h[c] = {e: {"members": ids, **y(units.get(e, {}))}}
    h["households"]["household"]["state_name"] = {"2026": state}
    return h

NJ = dict(nj_unemployment_insurance_base_period_wages=40000, nj_unemployment_insurance_base_period_weeks=40)
W, N = {"nj_unemployment_insurance_weeks_claimed": 10}, {"weeks_unemployed": 10}
UT = dict(ut_ui_base_period_wages=40000, ut_ui_high_quarter_wages=12000, ut_ui_quarters_with_wages=4)
AL = dict(al_ui_base_period_wages=30000, al_ui_high_quarter_wages=9000, al_ui_second_high_quarter_wages=8000, weeks_unemployed=10)
NY = dict(ny_ui_base_period_wages=40000, ny_ui_high_quarter_wages=12000, ny_ui_second_high_quarter_wages=11000, ny_ui_quarters_with_wages=4, weeks_unemployed=10)
KIDS = [{"age": 5}, {"age": 8}]
RETRO = dict(tax_unit={"residential_efficiency_electrification_retrofit_expenditures": 10000, "residential_efficiency_electrification_retrofit_energy_savings": 100})
STUDENT = [{"age": 19, "is_full_time_college_student": True, "cost_of_attending_college": 12000}]
M = lambda *ds: {k: v for d in ds for k, v in d.items()}
# name: (context kwargs, units holding the retired input, units to send per the hint; None = leave it out)
C = {
 "al_ui_quarters_with_wages": (dict(state="AL", a=AL), dict(a={"al_ui_quarters_with_wages": 4}), None),
 "nj_unemployment_insurance_weeks_claimed": (dict(state="NJ", a=NJ), dict(a=W), dict(a=N)),
 "nj_unemployment_insurance_spouse_employed_when_claim_established": (dict(state="NJ", a=M(NJ, W, {"nj_unemployment_insurance_qualifying_dependents": 2})), dict(a={"nj_unemployment_insurance_spouse_employed_when_claim_established": True}), dict(a=M(NJ, N, {"nj_ui_dependent_count": 0}))),
 "nj_unemployment_insurance_working_less_than_full_time": (dict(state="NJ", a=M(NJ, W, {"nj_unemployment_insurance_weekly_gross_wages": 300})), dict(a={"nj_unemployment_insurance_working_less_than_full_time": True}), dict(a=M(NJ, N, {"nj_unemployment_insurance_weekly_gross_wages": 300}))),
 "ny_ui_weekly_hours_worked": (dict(state="NY", a=NY), dict(a={"ny_ui_weekly_hours_worked": 20}), dict(a={"ny_ui_gross_weekly_earnings": 400})),
 "ut_ui_weeks_unemployed": (dict(state="UT", a=UT), dict(a={"ut_ui_weeks_unemployed": 10}), dict(a={"weeks_unemployed": 11})),
 "ut_ui_weekly_hours_worked": (dict(state="UT", a=M(UT, {"ut_ui_weeks_unemployed": 10})), dict(a={"ut_ui_weekly_hours_worked": 40}), dict(a=M(UT, {"weeks_unemployed": 0}))),
 "average_home_energy_use_in_state": (dict(state="IL", household={"current_home_energy_use": 600}, **RETRO), dict(household={"average_home_energy_use_in_state": 900}), None),
 "tax_unit_income_ami_ratio": (dict(state="IL", wages=250000, tax_unit={"heat_pump_expenditures": 5000}), dict(tax_unit={"tax_unit_income_ami_ratio": 2}), dict(household={"county_fips": "17031"})),
 "co_ccap_is_in_entry_process": (dict(state="CO", wages=30000, kids=[{"age": 3, "pre_subsidy_childcare_expenses": 12000}]), dict(spm_unit={"co_ccap_is_in_entry_process": False}), None),
 "co_ccap_is_in_re_determination_process": (dict(state="CO", wages=70000, kids=[{"age": 3, "pre_subsidy_childcare_expenses": 18000}]), dict(spm_unit={"co_ccap_is_in_re_determination_process": True}), None),
 "ga_investment_in_529_plan_deduction": (dict(state="GA", wages=75000), dict(tax_unit={"ga_investment_in_529_plan_deduction": 4000}), dict(a={"investment_in_529_plan_indv": 4000, "count_529_contribution_beneficiaries": 1})),
 "mt_federal_itemized_personal_property_taxes": (dict(state="MT", wages=150000, a={"home_mortgage_interest": 30000, "real_estate_taxes": 4000}), dict(tax_unit={"mt_federal_itemized_personal_property_taxes": 3000}), dict(tax_unit={"personal_property_taxes": 3000})),
 "nj_non_refundable_credits": (dict(state="NJ", wages=75000), dict(tax_unit={"nj_non_refundable_credits": 500}), None),
 "ny_pass_through_entity_tax_credit_claimed": (dict(state="NY", kids=KIDS, household={"county": "NEW_YORK_COUNTY_NY"}), dict(tax_unit={"ny_pass_through_entity_tax_credit_claimed": True}), dict(a={"nyc_pass_through_entity_tax_direct_share": 10})),
 "offered_aca_disqualifying_esi": (dict(state="TX", wages=0, a={"self_employment_income": 90000, "health_insurance_premiums": 8000}), dict(a={"offered_aca_disqualifying_esi": True}), dict(a={"offered_esi": True, "esi_self_only_required_contribution": 1500})),
 "ok_adjustments": (dict(state="OK", wages=75000), dict(tax_unit={"ok_adjustments": 10000}), dict(tax_unit={"ok_other_adjustments": 10000})),
 "pell_grant_primary_income": (dict(state="OH", a={"cost_of_attending_college": 12000, "is_full_time_college_student": True}), dict(tax_unit={"pell_grant_primary_income": 40000}), None),
 "pell_grant_head_allowances": (dict(state="OH", a={"cost_of_attending_college": 12000, "is_full_time_college_student": True}, tax_unit={"pell_grant_primary_income": 40000}), dict(a={"pell_grant_head_allowances": 25000}), None),
 "pell_grant_dependent_available_income": (dict(state="OH", wages=62000, kids=STUDENT), dict(k0={"pell_grant_dependent_available_income": 30000}), None),
 "pell_grant_dependent_other_allowances": (dict(state="OH", wages=62000, kids=STUDENT, k0={"pell_grant_dependent_available_income": 30000}), dict(k0={"pell_grant_dependent_other_allowances": 8000}), None),
 "sc_tuition_credit": (dict(state="SC", wages=75000), dict(a={"sc_tuition_credit": 1500}), dict(a={"qualified_tuition_expenses": 6000, "is_full_time_college_student": True})),
 "sc_tuition_credit_eligible": (dict(state="SC", wages=75000, a={"qualified_tuition_expenses": 6000}), dict(a={"sc_tuition_credit_eligible": True}), dict(a={"is_full_time_college_student": True})),
 "tuition_and_fees": (dict(state="IL", wages=75000, kids=KIDS), dict(tax_unit={"tuition_and_fees": 4000}), None),
 # Claims sent only under old names that the API translates.
 "RENAMED ok claim": (dict(state="OK"), dict(a={"ok_ui_base_period_taxable_wages": 28000, "ok_ui_base_period_total_wages": 36000, "ok_ui_high_quarter_total_wages": 12000, "weeks_unemployed": 10}), None),
 "RENAMED pa claim": (dict(state="PA"), dict(a={"pa_uc_base_year_wages": 40000, "pa_uc_highest_quarter_wages": 12000, "pa_uc_credit_weeks": 30, "pa_uc_gross_weekly_earnings": 100, "weeks_unemployed": 10}), None),
}
OLD_ONLY = ("nj_unemployment_insurance_weeks_claimed", "ut_ui_weeks_unemployed", "pell_grant_primary_income", "pell_grant_dependent_available_income")

def merge(ctx, extra):
    out = dict(ctx)
    for k, d in (extra or {}).items():
        out[k] = {**out.get(k, {}), **d}
    return hh(**out)

def run(h, raw=False):
    try:
        r = CalculateRequest(household=h, donation_amount=2000, year=2026)
    except Exception as e:
        return [x["msg"] for x in e.errors()]
    sit = us_situation(r)
    if raw:  # past the API's own handling, to test the model itself
        sit = {**h, "axes": sit["axes"]}
    p0, p1 = _run_point("us", sit, 0), _run_point("us", sit, 2000)
    return {k: round(v, 2) for k, v in dict(net_tax=p0.net_tax, savings=p0.net_tax - p1.net_tax, net_income=p0.household_net_income, curve_end=p0.gross_income).items()}

try: res = json.load(open(OUT))
except Exception: res = {}
only = sys.argv[2:] or list(C)
for name in only:
    if name in res and not sys.argv[2:]: continue
    ctx, retired, repl = C[name]
    if which == "old":
        row = {"without": run(hh(**ctx)), "with": run(merge(ctx, retired), raw=name == "tuition_and_fees")}
    else:
        clean = {k: ({a: b for a, b in v.items() if a not in OLD_ONLY} if isinstance(v, dict) else v) for k, v in ctx.items()}
        row = {"with": run(merge(ctx, retired)), "hint": run(merge(clean, repl)), "without": run(hh(**clean))}
    row["policyengine-us"] = VER
    res[name] = row
    json.dump(res, open(OUT, "w"), indent=1)
    print(name, row, flush=True)
print("done", flush=True)
