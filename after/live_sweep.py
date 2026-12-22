"""POST the study's five households for every state to live GiveCalc /api/savings, 2026. Read-only."""
import json, sys, time, urllib.request
from concurrent.futures import ThreadPoolExecutor
A = "https://policyengine--givecalc-fastapi-app.modal.run/api/savings"
ST = "AL AK AZ AR CA CO CT DE DC FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY".split()
H = {  # study's scripts/sweep.py: married, wages, mortgage, property tax, gifts
    "std_single_75k": (False, 75000, 0, 0, [1000]),
    "std_joint_150k": (True, 150000, 0, 0, [2000]),
    "item_single_200k": (False, 200000, 20000, 8000, [1000, 10000]),
    "top_single_1m": (False, 1000000, 0, 0, [100000, 110000]),
}
def one(a):
    st, h, g = a
    m, w, mi, re_, _ = H[h]
    b = {"income": {"wages_and_salaries": w}, "state_code": st, "is_married": m, "year": 2026,
         "donation_amount": g, "deductions": {"mortgage_interest": mi, "real_estate_taxes": re_}}
    for i in range(4):
        try:
            r = urllib.request.Request(A, json.dumps(b).encode(), {"content-type": "application/json"})
            return dict(state=st, household=h, gift=g, **json.load(urllib.request.urlopen(r, timeout=180)))
        except Exception as e:
            err = repr(e); time.sleep(5 * (i + 1))
    return dict(state=st, household=h, gift=g, error=err)
jobs = [(s, h, g) for h in H for g in H[h][4] for s in ST]
with ThreadPoolExecutor(2) as ex, open(sys.argv[1], "w") as f:
    for r in ex.map(one, jobs):
        f.write(json.dumps(r) + "\n"); f.flush()
