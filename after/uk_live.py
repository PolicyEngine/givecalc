"""12 UK households against live /api/uk/savings, 2026, gift 1,000. Usage: uk_live.py out.json"""
import json, sys, time, urllib.request
from concurrent.futures import ThreadPoolExecutor
A = "https://policyengine--givecalc-fastapi-app.modal.run/api/uk/savings"
C = [(r, i, m, n) for r in ("LONDON", "SCOTLAND", "WALES", "NORTHERN_IRELAND") for i, m, n in ((35000, False, 0), (70000, True, 2), (130000, False, 0))]
def one(c):
    r, i, m, n = c; b = {"income": {"employment_income": i}, "region": r, "is_married": m, "num_children": n, "year": 2026, "gift_aid": 1000}
    t = time.time()
    try: a = json.load(urllib.request.urlopen(urllib.request.Request(A, json.dumps(b).encode(), {"content-type": "application/json"}), timeout=120))
    except urllib.error.HTTPError as e: a = {"error": e.code, "body": e.read()[:300].decode()}
    return dict(case=c, seconds=round(time.time() - t, 2), answer=a)
with ThreadPoolExecutor(2) as ex: out = list(ex.map(one, C))
json.dump(out, open(sys.argv[1], "w"), indent=1)
for o in out: print(o["seconds"], o["case"], json.dumps(o["answer"])[:230])
