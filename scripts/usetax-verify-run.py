"""Independent check of the use tax change. argv[1] = new|old. One process, phases print as they finish.
BASE = tax.py at bump/policyengine-1221; HEAD = tax.py in the worktree."""
import os, sys, json, subprocess, time, copy, types, csv
os.environ["OMP_NUM_THREADS"] = "1"
W = os.environ["CODE"]
F = os.environ["OUT"] + "/"
MODE = sys.argv[1]; T0 = time.time()
os.chdir(W); sys.path.insert(0, W); sys.dont_write_bytecode = True
def say(*a): print(f"[{time.time()-T0:6.0f}s]", *a, flush=True)
import importlib.metadata as md
import numpy as np
say(MODE, {p: md.version(p) for p in ("policyengine-us", "policyengine-core")})
import givecalc.calculations.tax as H
assert H.__file__.startswith(W), H.__file__
src = open(os.environ["RUNS"] + "/scripts/base_tax_0b43de6.txt").read()
assert "use_tax" not in src
B = types.ModuleType("base_tax"); exec(compile(src, "base_tax.py", "exec"), B.__dict__)
from api.main import us_situation, app
from api.schemas import SavingsRequest
from givecalc.core.household import DONATION_VARIABLE, donor_id, donation_axes
ST = "AL AK AZ AR CA CO CT DE DC FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY".split()

def legacy(s, y, w, joint=False, mi=0, re_=0, kids=0):
    return us_situation(SavingsRequest(income={"wages_and_salaries": w}, state_code=s, is_married=joint, num_children=kids, year=y,
                                       donation_amount=0, deductions={"mortgage_interest": mi, "real_estate_taxes": re_}))
def wizard(s, y, adults, kids=0, tu=None):
    k = str(y); people = {}
    for i, a in enumerate(adults): people[f"adult-{i+1}"] = {n: {k: v} for n, v in a.items()}
    for i in range(kids): people[f"dependent-{i+1}"] = {"age": {k: 8 + i}, "is_tax_unit_dependent": {k: True}}
    m = list(people); mu = {"marital-unit": {"members": [p for p in m if p.startswith("adult")]}}
    for p in m:
        if not p.startswith("adult"): mu["mu-" + p] = {"members": [p]}
    hh = {"people": people, "families": {"family": {"members": m}}, "marital_units": mu, "tax_units": {"tax_unit": {"members": m}},
          "spm_units": {"spm_unit": {"members": m}}, "households": {"household": {"members": m, "state_name": {k: s}}}}
    return hh
def wz(s, y, *a, **k): return us_situation(SavingsRequest(household=wizard(s, y, *a, **k), year=y, donation_amount=0))

CASES = {
 # the study's households
 "single_75k": (lambda s, y: legacy(s, y, 75000), [1000]),
 "joint_150k": (lambda s, y: legacy(s, y, 150000, True), [2000]),
 "item_200k": (lambda s, y: legacy(s, y, 200000, mi=20000, re_=8000), [1000, 10000]),
 "single_1m": (lambda s, y: legacy(s, y, 1000000), [100000, 110000]),
 # my own
 "family_40k_2kids": (lambda s, y: legacy(s, y, 40000, True, kids=2), [500, 20000]),
 "joint_400k_item_2kids": (lambda s, y: legacy(s, y, 400000, True, 30000, 15000, 2), [25000, 300000]),
 "retired": (lambda s, y: wz(s, y, [{"age": 70, "social_security_retirement": 30000, "taxable_private_pension_income": 60000}]), [3000, 30000]),
 "gains": (lambda s, y: wz(s, y, [{"age": 50, "employment_income": 100000, "long_term_capital_gains": 500000}]), [60000]),
 "selfemp": (lambda s, y: wz(s, y, [{"age": 45, "self_employment_income": 120000}, {"age": 44}], kids=1), [5000, 60000]),
}
PARTS = ["income_tax", "state_income_tax", "state_use_tax", "household_tax", "household_benefits", "premium_tax_credit_in_force", "household_net_income",
         "local_income_tax_before_refundable_credits", "household_refundable_local_tax_credits", "local_occupational_tax", "employee_payroll_tax", "self_employment_tax", "adjusted_gross_income"]

def merged(states, y, cases):
    big, keys = {}, []
    for h, (make, gifts) in cases.items():
        for s in states:
            for g in [0] + gifts:
                sit = copy.deepcopy(make(s, y)); sit.pop("axes", None)
                sit["people"][donor_id(sit)][DONATION_VARIABLE] = {y: g}
                k = f"{s}|{h}|{g}"; keys.append(k)
                for ent, items in sit.items():
                    for name, body in items.items():
                        if "members" in body: body["members"] = [f"{k}|{x}" for x in body["members"]]
                        big.setdefault(ent, {})[f"{k}|{name}"] = body
    big["axes"] = donation_axes(y, 1)
    return big, keys

def batch(states, y, cases, tag):
    big, keys = merged(states, y, cases); hold = {}
    real = H.create_donation_simulation
    def once(situation, donation_amount):
        if "s" not in hold: hold["s"] = real(situation, donation_amount)
        return hold["s"]
    H.create_donation_simulation = B.create_donation_simulation = once
    try:
        h, b = H.calculate_donation_metrics(big, 0), B.calculate_donation_metrics(big, 0)
    finally:
        H.create_donation_simulation = B.create_donation_simulation = real
    sim = hold["s"]; ids = [i.rsplit("|", 1)[0] for i in sim.populations["household"].ids]; assert ids == keys
    P = {}
    for v in PARTS:
        try: P[v] = np.asarray(sim.calculate(v, y, map_to="household"), dtype=float)
        except Exception as e: say("no part", v, type(e).__name__, str(e)[:80]); P[v] = np.zeros(len(ids))
    ix = {k: i for i, k in enumerate(ids)}; rows = []
    ht, hn, bt, bn = (np.asarray(x, dtype=float) for x in (h["baseline_income_tax"], h["baseline_net_income"], b["baseline_income_tax"], b["baseline_net_income"]))
    for c, (_, gifts) in cases.items():
        for s in states:
            z = ix[f"{s}|{c}|0"]
            for g in gifts:
                i = ix[f"{s}|{c}|{g}"]; d = lambda a: a[z] - a[i]
                inc = d(P["income_tax"]) + d(P["state_income_tax"]) + d(P["local_income_tax_before_refundable_credits"]) - d(P["household_refundable_local_tax_credits"])
                rows.append(dict(year=y, state=s, case=c, gift=g, head=d(ht), base=d(bt), income_tax_saved=inc, d_use=d(P["state_use_tax"]), use0=P["state_use_tax"][z],
                                 d_benefits=-d(P["household_benefits"]), ni_gap=(hn[i] - hn[z]) - d(ht), lvl_tax=ht[z] - bt[z], lvl_ni=hn[z] - bn[z],
                                 other=d(P["local_occupational_tax"]) + d(P["employee_payroll_tax"]) + d(P["self_employment_tax"])))
    with open(F + f"usetax-verify-batch-{tag}.csv", "w", newline="") as f:
        w = csv.DictWriter(f, rows[0]); w.writeheader(); w.writerows(rows)
    say("BATCH", tag, "households", len(ids), "gift cases", len(rows))
    say("  states whose savings differ HEAD vs BASE by > 0.005:", sorted({r["state"] for r in rows if abs(r["head"] - r["base"]) > .005}))
    for r in rows:
        if abs(r["head"] - r["base"]) > .005: say("   ", r["state"], r["case"], r["gift"], "base %.2f head %.2f income tax %.2f use -%.2f" % (r["base"], r["head"], r["income_tax_saved"], r["d_use"]))
    say("  largest |net income change - savings|: %.4f" % max(abs(r["ni_gap"]) for r in rows))
    say("  level shift equals minus/plus use tax: max err %.4f" % max(max(abs(r["lvl_tax"] + r["use0"]), abs(r["lvl_ni"] - r["use0"])) for r in rows))
    off = [r for r in rows if abs(r["head"] - r["income_tax_saved"]) > .13]
    say("  HEAD savings differ from income tax saved by > $0.13:", len(off))
    for r in off[:40]: say("   ", r["state"], r["case"], r["gift"], "head %.2f inc %.2f d_ben %.2f other %.2f d_use %.2f" % (r["head"], r["income_tax_saved"], r["d_benefits"], r["other"], r["d_use"]))
    say("  states with use tax:", sorted({r["state"] for r in rows if r["use0"]}), "| moved by a gift:", sorted({r["state"] for r in rows if abs(r["d_use"]) > .005}))

STUDY = {k: CASES[k] for k in list(CASES)[:4]}
UT = ["CA", "IL", "IN", "NC", "OK", "PA"]
if MODE == "old":
    batch(UT + ["MD", "NY"], 2026, CASES, "old-2026")
else:
    batch(ST, 2026, CASES, "new-2026")
    batch(ST, 2025, {"single_75k": CASES["single_75k"], "item_200k": CASES["item_200k"], "single_1m": CASES["single_1m"]}, "new-2025")

# Through the API, as the site calls it.
from fastapi.testclient import TestClient
c = TestClient(app)
def post(path, body):
    r = c.post(path, json=body)
    if r.status_code != 200: say("  STATUS", r.status_code, path, r.text[:300]); return None
    return r.json()
def body(s, w, g, mi=0, re_=0, y=2026, **k):
    return dict(income={"wages_and_salaries": w}, state_code=s, year=y, donation_amount=g, deductions={"mortgage_interest": mi, "real_estate_taxes": re_}, **k)
want = {(200000, 10000): 2519.10, (1000000, 100000): 34074.78, (1000000, 110000): 37973.78}
for (w, g), law in want.items():
    b_ = body("NC", w, g, *((20000, 8000) if w == 200000 else (0, 0)))
    s_, k_ = post("/api/savings", b_), post("/api/calculate", b_)
    at = min(k_["curve"], key=lambda p: abs(p["donation"] - g)); z = k_["curve"][0]
    say("API NC", w, g, "law %.2f savings %.2f calculate %.2f curve %.2f (at %.0f) rate %.5f net income rise %.2f curve net income gap %.3f" % (
        law, s_["tax_savings"], k_["tax_savings"], z["net_tax"] - at["net_tax"], at["donation"], k_["marginal_savings_rate"],
        s_["net_income_after_donation"] + g - s_["baseline_net_income"], at["net_income"] - k_["net_income_after_donation"]))
if MODE == "new":
    r = post("/api/savings", body("NC", 1000000, 100000, bunching=True, )); say("API NC bunching", r and r["bunching"])
    t = post("/api/target-donation", {k: v for k, v in body("NC", 200000, 0, 20000, 8000).items() if k != "donation_amount"} | {"target_reduction": 7480.9})
    say("API NC target", t and (t["required_donation"], t["actual_reduction"], t["baseline_net_income"]))
for s in UT:
    r = post("/api/calculate", body(s, 75000, 1000)); say("API", s, r and ("savings %.2f base tax %.2f base income %.2f" % (r["tax_savings"], r["baseline_net_tax"], r["baseline_net_income"])))
hh = wizard("IN", 2026, [{"age": 40, "employment_income": 75000}])
a = post("/api/savings", dict(household=hh, year=2026, donation_amount=1000)); hh2 = copy.deepcopy(hh); hh2["tax_units"]["tax_unit"]["in_use_tax"] = {"2026": 300}
b2 = post("/api/savings", dict(household=hh2, year=2026, donation_amount=1000))
say("API IN without/with in_use_tax 300:", a and (a["baseline_net_tax"], a["tax_savings"]), b2 and (b2["baseline_net_tax"], b2["tax_savings"]))

if MODE == "new":
    # The recorded FAQ answers.
    N = json.load(open("frontend/src/lib/faqNumbers.json")); moved = {}
    def flat(d, p=""):
        o = {}
        for k, v in d.items():
            if isinstance(v, dict): o.update(flat(v, p + k + "."))
            elif isinstance(v, (int, float)) and not isinstance(v, bool): o[p + k] = v
        return o
    for name, case in N["us"].items():
        r = post("/api/savings", case["request"]); x, z = flat(r), flat(case["response"])
        assert x.keys() == z.keys()
        m = {k: round(x[k] - z[k], 2) for k in z if abs(x[k] - z[k]) > .01}
        if m: moved[name] = m
    say("FAQ us cases", len(N["us"]), "moved:", json.dumps(moved))
    # Would the new tests fail without each part of the change?
    import pytest, tests.test_model_contract as M
    class Rec:
        def __init__(s): s.r = {}
        def pytest_runtest_logreport(s, report):
            if report.when == "call": s.r[report.nodeid.split("::")[-1]] = report.outcome
    def only_tax(sit, g):
        o = HM(sit, g); o["baseline_net_income"] = B.calculate_donation_metrics(sit, g)["baseline_net_income"]; return o
    HM, HE = H.calculate_donation_metrics, H.calculate_donation_effects
    for label, me, ef in [("curve still counts it", HM, B.calculate_donation_effects), ("points still count it", B.calculate_donation_metrics, HE),
                          ("net income not adjusted", only_tax, HE), ("fix in place", HM, HE)]:
        class Patch:
            def pytest_runtest_setup(s, item):
                item.module.calculate_donation_metrics, item.module.calculate_donation_effects = me, ef
        rec = Rec()
        pytest.main(["-p", "no:cacheprovider", "-q", "--tb=no", "--no-header", "tests/test_model_contract.py", "-k", "use_tax"], plugins=[rec, Patch()])
        say("TESTS", label, json.dumps(rec.r))
say("DONE")
