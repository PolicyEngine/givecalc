"""POST the study's households to this checkout's GiveCalc app (TestClient, /api/savings).
Appends one JSON line per answer to numbers-bump.jsonl; skips answers already there."""
import json, os, sys, time, gc
os.environ["OMP_NUM_THREADS"] = "1"
W = os.environ["CODE"]
D = os.environ["OUT"] + "/"
SHARD, SHARDS = (int(x) for x in os.environ.get("SHARD", "0/1").split("/"))
sys.path.insert(0, W); sys.dont_write_bytecode = True
import importlib.metadata as md
V = {p: md.version(p) for p in ("policyengine-us", "policyengine-core")}
import policyengine_us
assert policyengine_us.__file__.startswith(W + "/.venv"), policyengine_us.__file__
import givecalc.calculations.tax as T
assert T.__file__.startswith(W), T.__file__
last = []
orig = T.create_donation_simulation
def keep(**k):
    s = orig(**k); last.append((k["donation_amount"], s)); return s
T.create_donation_simulation = keep          # keeps the simulation so its components can be read afterwards
from fastapi.testclient import TestClient
from api.main import app
c = TestClient(app)
ST = "AL AK AZ AR CA CO CT DE DC FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY".split()
H = {"std_single_75k": (False, 75000, 0, 0, [1000]), "std_joint_150k": (True, 150000, 0, 0, [2000]),
     "item_single_200k": (False, 200000, 20000, 8000, [1000, 10000]), "top_single_1m": (False, 1000000, 0, 0, [100000, 110000])}
OUT = D + f"numbers-api-{SHARD}.jsonl"
done = set()
if os.path.exists(OUT):
    for l in open(OUT):
        r = json.loads(l); 
        if "error" not in r: done.add((r["year"], r["state"], r["household"], r["gift"]))
FIRST = "AZ CO DE ID KY MD MN MS NY OK OR WI DC NE VA".split()
plan = sorted([(2026, h, s) for h in H for s in ST], key=lambda x: x[2] not in FIRST) + [(2025, "std_single_75k", s) for s in ST]
plan = [x for i, x in enumerate(plan) if i % SHARDS == SHARD]
COMP = ["state_income_tax", "income_tax", "local_income_tax", "household_benefits", "household_tax", "premium_tax_credit_in_force"]
comp = {}

# --- Batch first: the same dicts GiveCalc builds (create_situation, then the donor's gift, axes dropped),
# merged into one simulation per year with prefixed ids, and the same net tax formula. The TestClient loop
# below then answers each household through /api/savings itself.
import copy, csv
from policyengine_us import Simulation
from api.main import us_situation
from api.schemas import SavingsRequest
from givecalc.core.household import DONATION_VARIABLE, donor_id
DIAG = ["tax_unit_itemizes", "itemized_taxable_income_deductions", "adjusted_gross_income"]
for y in (2026, 2025) if SHARD == 0 else ():
    F = D + f"numbers-batch-{y}.csv"
    if os.path.exists(F): continue
    t = time.time(); big = {}; keys = []
    for h in (H if y == 2026 else ["std_single_75k"]):
        m, w, mi, re_, gifts = H[h]
        for s in ST:
            for g in [0] + gifts:
                req = SavingsRequest(income={"wages_and_salaries": w}, state_code=s, is_married=m, year=y, donation_amount=g,
                                     deductions={"mortgage_interest": mi, "real_estate_taxes": re_})
                sit = copy.deepcopy(us_situation(req)); sit["people"][donor_id(sit)][DONATION_VARIABLE] = {y: g}; sit.pop("axes")
                k = f"{s}|{h}|{g}"; keys.append(k)
                for ent, items in sit.items():
                    for name, body in items.items():
                        if "members" in body: body["members"] = [f"{k}|{x}" for x in body["members"]]
                        big.setdefault(ent, {})[k if ent != "people" else f"{k}|{name}"] = body
    sim = Simulation(situation=big)
    ids = list(sim.populations["household"].ids)
    cols = {v: sim.calculate(v, y, map_to="household") for v in COMP + ["household_net_income"]}
    for v in DIAG:
        try: cols[v] = sim.calculate(v, y, map_to="household")
        except Exception as e: print("skip", v, repr(e)[:200], flush=True)
    net = cols["household_tax"] - cols["household_benefits"] + cols["premium_tax_credit_in_force"]
    with open(F + ".tmp", "w", newline="") as f:
        wr = csv.writer(f); wr.writerow(["policyengine_us", "year", "state", "household", "gift", "net_tax"] + list(cols))
        for i, k in enumerate(ids):
            wr.writerow([V["policyengine-us"], y, *k.split("|"), float(net[i])] + [float(cols[c_][i]) for c_ in cols])
    os.rename(F + ".tmp", F)
    print("batch", y, len(ids), round(time.time() - t), "s", time.strftime("%FT%TZ", time.gmtime()), flush=True)
    del sim, big; gc.collect()
with open(OUT, "a") as f:
    for y, h, s in plan:
        m, w, mi, re_, gifts = H[h]
        for g in gifts:
            if (y, s, h, g) in done: continue
            t = time.time(); last.clear()
            b = {"income": {"wages_and_salaries": w}, "state_code": s, "is_married": m, "year": y,
                 "donation_amount": g, "deductions": {"mortgage_interest": mi, "real_estate_taxes": re_}}
            r = c.post("/api/savings", json=b)
            row = dict(state=s, household=h, gift=g, year=y)
            if r.status_code != 200: row["error"] = r.text[:500]
            else:
                row.update(r.json())
                for d, sim in last:
                    comp[(y, s, h, d)] = {v: float(sim.calculate(v, y, map_to="household")[0]) for v in COMP}
                row["c0"] = comp.get((y, s, h, 0)); row["cg"] = comp.get((y, s, h, g))
            row["versions"] = V; row["secs"] = round(time.time() - t, 1); row["at"] = time.strftime("%FT%TZ", time.gmtime())
            f.write(json.dumps(row) + "\n"); f.flush()
        last.clear(); gc.collect()
print("done", time.strftime("%FT%TZ", time.gmtime()))
