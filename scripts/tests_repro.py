"""Repros at one lock through the API code. cwd=worktree. usage: tests_repro.py OUT.json"""
import copy, json, sys, os
from importlib.metadata import version
from fastapi.testclient import TestClient
from api.main import app
from api.simulations import clear_caches
c = TestClient(app)
out = sys.argv[1]
res = {"us": version("policyengine-us"), "uk": version("policyengine-uk"), "core": version("policyengine-core")}
def save(k, v):
    res[k] = v; json.dump(res, open(out, "w"), indent=1); print(k, json.dumps(v)[:400], flush=True)
def hh(state, wages, year=2026, spouse=False, person=None, tax=None, age=40):
    p = {"adult-1": {"age": {str(year): age}, "employment_income": {str(year): wages}, **{k: {str(year): v} for k, v in (person or {}).items()}}}
    if spouse: p["adult-2"] = {"age": {str(year): age}}
    m = list(p)
    return {"people": p, "families": {"family": {"members": m}}, "marital_units": {"mu": {"members": m}},
            "tax_units": {"tax_unit": {"members": m, **{k: {str(year): v} for k, v in (tax or {}).items()}}},
            "spm_units": {"spm_unit": {"members": m}}, "households": {"household": {"members": m, "state_name": {str(year): state}}}}
def sav(h, gift, year=2026):
    clear_caches()
    r = c.post("/api/savings", json={"household": h, "donation_amount": gift, "year": year})
    j = r.json()
    return {"status": r.status_code, **({k: j[k] for k in ("baseline_net_tax", "tax_savings")} if r.status_code == 200 else {"detail": str(j)[:300]})}
# 1. inputs dropped or refused
base = hh("OK", 150_000)
save("OK plain", sav(base, 5_000))
save("OK ok_adjustments 100000", sav(hh("OK", 150_000, tax={"ok_adjustments": 100_000}), 5_000))
save("NJ nj_non_refundable_credits 500", sav(hh("NJ", 150_000, tax={"nj_non_refundable_credits": 500}), 5_000))
save("tuition_and_fees NY 5000", sav(hh("NY", 150_000, tax={"tuition_and_fees": 5_000}), 5_000))
save("NY plain", sav(hh("NY", 150_000), 5_000))
# 2. FAQ cases
F = json.load(open("frontend/src/lib/faqNumbers.json"))
for ctry, path in (("us", "/api/savings"), ("uk", "/api/uk/savings")):
    for name, case in F[ctry].items():
        clear_caches()
        r = c.post(path, json=case["request"]).json(); o = case["response"]
        d = {k: [o[k], r[k]] for k in o if isinstance(o[k], (int, float)) and abs(o[k] - r[k]) > 1e-9}
        if o.get("bunching"): d.update({"b." + k: [o["bunching"][k], r["bunching"][k]] for k in o["bunching"] if abs(o["bunching"][k] - r["bunching"][k]) > 1e-9})
        save("FAQ " + name, {"savings": r["tax_savings"], "changed": d})
# 3. FAQ: "A donor in England, Wales or Northern Ireland"
q = F["uk"]["higherRate"]["request"]
for reg in ("WALES", "NORTHERN_IRELAND", "SCOTLAND"):
    for inc in (70_000, 35_000):
        clear_caches()
        b = copy.deepcopy(q); b["region"] = reg; b["income"]["employment_income"] = inc
        save(f"UK {reg} {inc}", c.post("/api/uk/savings", json=b).json())
# 4. net tax rises outside the invariants test's six states
import numpy as np
from givecalc import create_situation
from givecalc.calculations.tax import calculate_donation_effects
for st in ("UT", "DC", "MT", "CO", "MN"):
    for married, wages in ((True, 150_000), (False, 75_000)):
        s = create_situation(wages, is_married=married, state_code=st, year=2026)
        df = calculate_donation_effects(s)
        t = df["income_tax_after_donations"].values; g = df["charitable_cash_donations"].values
        i = np.where(np.diff(t) > 1.0)[0]
        save(f"rise {st} {'joint' if married else 'single'} {wages}", [[round(float(g[k])), round(float(g[k + 1])), round(float(t[k + 1] - t[k]), 2)] for k in i][:6])
print("DONE")
