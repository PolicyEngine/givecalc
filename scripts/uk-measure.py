"""Run GiveCalc's own UK functions on the brief's households, resumable.
Usage: python uk-measure.py OUT.json"""
import json, os, sys, time
from importlib.metadata import version
import numpy as np
import givecalc.uk.tax as T
from givecalc.uk import create_uk_situation, calculate_uk_donation_metrics
from policyengine_uk.variables.gov.hmrc.household_tax import HOUSEHOLD_TAX_VARIABLES
from policyengine_uk.variables.household.income.household_benefits import HOUSEHOLD_BENEFIT_VARIABLES

out = sys.argv[1]
G = 1000
# keep the simulation each GiveCalc call builds, to read its components
_make = T.create_uk_donation_simulation
last = {}
def keep(situation, donation_amount):
    last["sim"] = _make(situation, donation_amount)
    return last["sim"]
T.create_uk_donation_simulation = keep

E = dict(region="LONDON")
def core(y):
    c = [(f"England single {i}", y, dict(employment_income=i, **E)) for i in (35_000, 70_000, 105_000, 130_000)]
    for reg in ("SCOTLAND", "WALES", "NORTHERN_IRELAND"):
        c += [(f"{reg} single {i}", y, dict(employment_income=i, region=reg)) for i in (35_000, 70_000)]
    c.append(("England couple 2ch 70000", y, dict(employment_income=70_000, is_married=True, num_children=2, **E)))
    return c
def extra(y):
    c = [(f"{r} couple 2ch 70000", y, dict(employment_income=70_000, region=r, is_married=True, num_children=2)) for r in ("SCOTLAND", "WALES", "NORTHERN_IRELAND")]
    c += [
        ("England couple 0ch 51000", y, dict(employment_income=51_000, is_married=True, **E)),
        ("England couple 2ch 35000", y, dict(employment_income=35_000, is_married=True, num_children=2, **E)),
        ("England couple 2ch 20000", y, dict(employment_income=20_000, is_married=True, num_children=2, **E)),
        ("SCOTLAND couple 2ch 20000", y, dict(employment_income=20_000, is_married=True, num_children=2, region="SCOTLAND")),
        ("WALES single 1ch 20000", y, dict(employment_income=20_000, num_children=1, region="WALES")),
        ("England single 3ch 35000", y, dict(employment_income=35_000, num_children=3, **E)),
        ("England single 12000", y, dict(employment_income=12_000, **E)),
        ("England single SE 70000", y, dict(self_employment_income=70_000, **E)),
        ("England single SE 20000", y, dict(self_employment_income=20_000, **E)),
        ("England single mixed 40000+20000", y, dict(employment_income=40_000, self_employment_income=20_000, **E)),
    ]
    return c
cases = core(2026) + core(2025) + extra(2026) + core(2027) + extra(2025)

vers = {p: version(p) for p in ("policyengine-uk", "policyengine-core")}
res = {"versions": vers, "gift": G, "tax_vars": HOUSEHOLD_TAX_VARIABLES, "benefit_vars": HOUSEHOLD_BENEFIT_VARIABLES, "rows": []}
if os.path.exists(out):
    res = json.load(open(out)); assert res["versions"] == vers
done = {(r["name"], r["year"]) for r in res["rows"]}
def f(x): return float(np.asarray(x).ravel()[0])
def comps(sm, y):
    c = {}
    for v in list(HOUSEHOLD_TAX_VARIABLES) + list(HOUSEHOLD_BENEFIT_VARIABLES) + ["household_market_income", "pension_contributions", "marriage_allowance", "child_benefit_hitc"]:
        try:
            x = f(sm.calculate(v, y, map_to="household"))
        except Exception as e:
            x = "ERR " + repr(e)[:100]
        if x != 0: c[v] = x
    return c
for name, y, kw in cases:
    if (name, y) in done: continue
    t = time.time(); c = time.process_time()
    try:
        s = create_uk_situation(year=y, **kw)
        b = calculate_uk_donation_metrics(s, 0); c0 = comps(last["sim"], y)
        d = calculate_uk_donation_metrics(s, G); c1 = comps(last["sim"], y)
        r = dict(name=name, year=y, net_tax0=f(b["baseline_income_tax"]), net_tax1=f(d["baseline_income_tax"]),
                 net_inc0=f(b["baseline_net_income"]), net_inc1=f(d["baseline_net_income"]) - G, c0=c0, c1=c1)
        r["saving"] = r["net_tax0"] - r["net_tax1"]
    except Exception as e:
        r = dict(name=name, year=y, error=repr(e)[:400])
    r["secs"] = round(time.time() - t, 1); r["cpu"] = round(time.process_time() - c, 1)
    res["rows"].append(r)
    print(name, y, {k: (round(v, 2) if isinstance(v, float) else v) for k, v in r.items() if k in ("net_tax0", "net_inc0", "saving", "error", "secs", "cpu")}, flush=True)
    json.dump(res, open(out, "w"), indent=1)
print("DONE")
