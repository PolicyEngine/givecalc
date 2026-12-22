"""Verifier's cases through the API's request path. argv: old|new"""
import json, os, sys, time
W = os.environ["CODE"]
sys.path.insert(0, W)
import givecalc
assert givecalc.__file__.startswith(W)
from importlib.metadata import version
from pydantic import ValidationError
from api.schemas import CalculateRequest
from api.main import us_situation
from api.simulations import _run_point
which = sys.argv[1]
OUT = os.environ["OUT"] + f"/inputs-verify-sim-{which}.jsonl"
done = set()
if os.path.exists(OUT):
    done = {json.loads(l)["case"] for l in open(OUT)}
def hh(year, state, a=None, tu=None, spm=None, house=None, extra=None, married=False):
    y = str(year); k = lambda d: {n: {y: v} for n, v in (d or {}).items()}
    people = {"a": {"age": {y: 45}, **k(a)}}
    for pid, rec in (extra or {}).items(): people[pid] = k(rec)
    ids = list(people)
    return {"people": people, "families": {"f": {"members": ids}},
            "marital_units": {},
            "tax_units": {"t": {"members": ids, **k(tu)}}, "spm_units": {"s": {"members": ids, **k(spm)}},
            "households": {"h": {"members": ids, "state_name": {y: state}, **k(house)}}}
C = []
def case(name, year, state, on=("old", "new"), **kw):
    if which in on: C.append((f"{name}|{year}", year, hh(year, state, **kw)))
W60 = {"employment_income": 60000}
AL = dict(W60, al_ui_base_period_wages=40000, al_ui_high_quarter_wages=11000, al_ui_second_high_quarter_wages=10500, weeks_unemployed=15)
NJ = dict(W60, nj_unemployment_insurance_base_period_wages=60000, nj_unemployment_insurance_base_period_weeks=40, nj_unemployment_insurance_weekly_gross_wages=100, nj_unemployment_insurance_qualifying_dependents=2)
OK = dict(W60, ok_ui_base_period_total_wages=36000, ok_ui_high_quarter_total_wages=10000, ok_ui_base_period_taxable_wages=28200, ok_ui_high_quarter_taxable_wages=10000, weeks_unemployed=10)
PA = dict(W60, pa_uc_base_year_wages=45000, pa_uc_highest_quarter_wages=12000, pa_uc_credit_weeks=40, pa_uc_gross_weekly_earnings=100, weeks_unemployed=10)
UT = dict(W60, ut_ui_base_period_wages=60000, ut_ui_high_quarter_wages=16000, ut_ui_quarters_with_wages=4)
NY = dict(W60, ny_ui_base_period_wages=60000, ny_ui_high_quarter_wages=16000, ny_ui_second_high_quarter_wages=15000, ny_ui_quarters_with_wages=4, ny_ui_gross_weekly_earnings=300)
for y in (2026, 2025, 2024):
    for st in ("AL", "NJ", "OK", "PA", "UT", "NY"): case(f"{st} none", y, st, a=W60)
    case("AL as sent", y, "AL", ("old",), a=dict(AL, al_ui_weekly_earnings=100, al_ui_quarters_with_wages=4))
    case("AL old name, no quarters", y, "AL", ("new",), a=dict(AL, al_ui_weekly_earnings=100))
    case("NJ as sent", y, "NJ", ("old",), a=dict(NJ, nj_unemployment_insurance_weeks_claimed=20, nj_unemployment_insurance_working_less_than_full_time=True))
    case("NJ hint followed", y, "NJ", ("new",), a=dict(NJ, weeks_unemployed=20))
    case("OK as sent", y, "OK", a=OK)
    case("PA as sent", y, "PA", a=PA)
    case("UT as sent", y, "UT", ("old",), a=dict(UT, ut_ui_weeks_unemployed=20))
    case("UT hint followed", y, "UT", ("new",), a=dict(UT, weeks_unemployed=21))
    case("NY as sent", y, "NY", ("old",), a=dict(NY, ny_ui_weekly_hours_worked=15, weeks_unemployed=20))
    case("NY hint followed", y, "NY", ("new",), a=dict(NY, weeks_unemployed=20))
# new names give the same as old names at the new model
case("OK new names", 2026, "OK", ("new",), a=dict(W60, ok_ui_base_period_wages=36000, ok_ui_high_quarter_wages=10000, ok_ui_base_period_taxable_wages=28200, ok_ui_high_quarter_taxable_wages=10000, weeks_unemployed=10))
case("PA new names", 2026, "PA", ("new",), a=dict(W60, pa_ui_base_period_wages=45000, pa_ui_high_quarter_wages=12000, pa_ui_credit_weeks=40, pa_ui_gross_weekly_earnings=100, weeks_unemployed=10))
# what a 2025 client would have to send at the new model
case("PA 2025 reported UC", 2025, "PA", ("new",), a=dict(W60, unemployment_compensation=5000))
M = {"employment_income": 75000}
case("OKadj none", 2026, "OK", a=M)
case("OKadj military 30k + 529 4k as sent", 2026, "OK", ("old",), a=M, tu={"ok_adjustments": 34000})
case("OKadj hint, wages kept in employment_income", 2026, "OK", ("new",), a=dict(M, military_service_income=30000, investment_in_529_plan_indv=4000))
case("OKadj hint, military pay moved out of employment_income", 2026, "OK", ("new",), a=dict(employment_income=45000, military_service_income=30000, investment_in_529_plan_indv=4000))
case("GA none", 2026, "GA", a=M)
case("GA as sent", 2026, "GA", ("old",), a=M, tu={"ga_investment_in_529_plan_deduction": 4000})
case("GA hint", 2026, "GA", ("new",), a=dict(M, investment_in_529_plan_indv=4000, count_529_contribution_beneficiaries=1))
SCS = dict(M, qualified_tuition_expenses=6000, is_full_time_college_student=True)
case("SC none", 2026, "SC", a=M)
case("SC as sent", 2026, "SC", ("old",), a=dict(M, sc_tuition_credit=1500))
case("SC as sent + tuition", 2026, "SC", ("old",), a=dict(SCS, sc_tuition_credit=1500))
case("SC hint", 2026, "SC", ("new",), a=SCS)
MT = {"employment_income": 200000, "real_estate_taxes": 5000, "home_mortgage_interest": 20000}
case("MT none", 2026, "MT", a=MT)
case("MT as sent", 2026, "MT", ("old",), a=MT, tu={"mt_federal_itemized_personal_property_taxes": 3000})
case("MT hint", 2026, "MT", ("new",), a=MT, tu={"personal_property_taxes": 3000})
case("NJcr none", 2026, "NJ", a=M)
case("NJcr as sent", 2026, "NJ", ("old",), a=M, tu={"nj_non_refundable_credits": 500})
SE = {"self_employment_income": 80000, "self_employed_health_insurance_premiums": 6000}
case("ESI none", 2026, "TX", a=SE)
case("ESI as sent", 2026, "TX", ("old",), a=dict(SE, offered_aca_disqualifying_esi=True))
case("ESI hint", 2026, "TX", ("new",), a=dict(SE, offered_esi=True, esi_self_only_required_contribution=1200))
KID = {"b": {"age": 6, "is_tax_unit_dependent": True}}
NYC = {"employment_income": 14000, "partnership_s_corp_income": 6000}
case("PTET none", 2026, "NY", a=NYC, extra=KID, house={"in_nyc": True})
case("PTET as sent", 2026, "NY", ("old",), a=NYC, extra=KID, tu={"ny_pass_through_entity_tax_credit_claimed": True}, house={"in_nyc": True})
case("PTET hint", 2026, "NY", ("new",), a=dict(NYC, ny_pass_through_entity_tax_direct_share=100), extra=KID, house={"in_nyc": True})
for y in (2026, 2025, 2024):
    case("tuition none", y, "WI", a=M)
    case("tuition 7000", y, "WI", a=M, tu={"tuition_and_fees": 7000})
case("AMI none", 2026, "TX", a=M, tu={"high_efficiency_electric_home_rebate_expenditures": 1} if False else None)
print(which, version("policyengine-us"), len(C), "cases", flush=True)
with open(OUT, "a") as f:
    for name, year, h in C:
        if name in done: continue
        t = time.time(); r = {"case": name, "model": version("policyengine-us")}
        try:
            req = CalculateRequest(household=h, year=year, donation_amount=2000)
            s = us_situation(req)
            p0, p1 = _run_point("us", s, 0), _run_point("us", s, 2000)
            r.update(net_tax=round(p0.net_tax, 2), savings=round(p0.net_tax - p1.net_tax, 2), net_income=round(p0.household_net_income, 2), curve_end=round(p0.gross_income, 2))
        except ValidationError as e:
            r["error422"] = e.errors()[0]["msg"]
        except Exception as e:
            r["exception"] = repr(e)[:300]
        r["s"] = round(time.time() - t, 1)
        f.write(json.dumps(r) + "\n"); f.flush(); print(json.dumps(r), flush=True)
