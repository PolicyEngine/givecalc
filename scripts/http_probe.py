"""Send the same requests to GiveCalc's API and write status, chosen headers and body. Usage: http_probe.py OUT.json"""
import json, sys
from importlib.metadata import version
from fastapi.testclient import TestClient
from api.main import app
J = {"content-type": "application/json"}
US = {"income": {"wages_and_salaries": 75000}, "state_code": "OR", "is_married": False, "year": 2026, "donation_amount": 1000}
UK = {"income": {"employment_income": 70000}, "region": "LONDON", "gift_aid": 1000, "year": 2026}
b = json.dumps(US).encode(); O = {"origin": "https://www.policyengine.org"}
C = {
 "health": ("GET", "/api/health", {}, None), "root": ("GET", "/", {}, None), "states": ("GET", "/api/states", {}, None),
 "programs OR": ("GET", "/api/tax-programs/OR", {}, None), "programs bad": ("GET", "/api/tax-programs/ZZ", {}, None),
 "uk regions": ("GET", "/api/uk/regions", {}, None), "uk programs": ("GET", "/api/uk/tax-programs", {}, None), "openapi": ("GET", "/openapi.json", {}, None),
 "docs": ("GET", "/docs", {}, None), "slash": ("GET", "/api/health/", {}, None), "head": ("HEAD", "/api/health", {}, None),
 "404": ("GET", "/nope", {}, None), "405": ("GET", "/api/savings", {}, None),
 "us json": ("POST", "/api/savings", J, b), "us json charset": ("POST", "/api/savings", {"content-type": "application/json; charset=utf-8"}, b),
 "us no content type": ("POST", "/api/savings", {}, b), "us text/plain": ("POST", "/api/savings", {"content-type": "text/plain"}, b),
 "us form type": ("POST", "/api/savings", {"content-type": "application/x-www-form-urlencoded"}, b), "us +json": ("POST", "/api/savings", {"content-type": "application/vnd.api+json"}, b),
 "us origin": ("POST", "/api/savings", {**J, **O}, b), "us empty": ("POST", "/api/savings", J, b""), "us malformed": ("POST", "/api/savings", J, b"{\"income\":"),
 "us infinity": ("POST", "/api/savings", J, b.replace(b"1000}", b"Infinity}")), "us nan": ("POST", "/api/savings", J, b.replace(b"1000}", b"NaN}")),
 "us surrogate": ("POST", "/api/savings", J, b.replace(b"\"OR\"", b"\"\\ud800\"")), "us huge int": ("POST", "/api/savings", J, b.replace(b"1000}", b"9" * 5000 + b"}")),
 "us deep": ("POST", "/api/savings", J, b.replace(b"\"OR\"", b"[" * 500 + b"]" * 500)), "us not utf8": ("POST", "/api/savings", J, b"\xff\xfe{}"),
 "us list": ("POST", "/api/savings", J, b"[]"), "us extra field": ("POST", "/api/savings", J, b.replace(b"\"year\"", b"\"nope\": 1, \"year\"")),
 "us retired field": ("POST", "/api/savings", J, json.dumps({**US, "deductions": {"tuition_and_fees": 5}}).encode()),
 "uk json": ("POST", "/api/uk/savings", J, json.dumps(UK).encode()), "uk bad": ("POST", "/api/uk/savings", J, b"{}"),
 "us calculate": ("POST", "/api/calculate", J, b), "target": ("POST", "/api/target-donation", J, json.dumps({**{k: v for k, v in US.items() if k != "donation_amount"}, "target_reduction": 1, "is_percentage": True}).encode()),
}
for o in ("https://www.policyengine.org", "https://policyengine.org", "https://givecalc.org", "http://localhost:3000", "https://evil.example"):
    C["preflight " + o] = ("OPTIONS", "/api/savings", {"origin": o, "access-control-request-method": "POST", "access-control-request-headers": "content-type"}, None)
out = {}
with TestClient(app, raise_server_exceptions=False) as c:
    for n, (m, u, h, d) in C.items():
        r = c.request(m, u, headers=h, content=d, follow_redirects=False)
        out[n] = dict(status=r.status_code, headers={k: v for k, v in sorted(r.headers.items()) if k not in ("date", "content-length")}, body=r.text)
json.dump(out, open(sys.argv[1], "w"), indent=1, sort_keys=True)
print(version("fastapi"), version("starlette"), {n: v["status"] for n, v in out.items()})
