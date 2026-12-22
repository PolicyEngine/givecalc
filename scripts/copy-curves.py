"""All states x archetypes x gift grid in one simulation per year.
Usage: python -I copy-curves.py OUT.csv.gz [years] [states]"""
import csv, gzip, sys, time
import importlib.metadata as md
import numpy as np
from policyengine_us import Simulation

OUT = sys.argv[1]
YEARS = [int(x) for x in (sys.argv[2] if len(sys.argv) > 2 else "2026,2025").split(",")]
ALL = ("AL AK AZ AR CA CO CT DE DC FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY").split()
STATES = sys.argv[3].split(",") if len(sys.argv) > 3 else ALL
N = 81
# name: married, kids, wages, mortgage, re_tax, extras, age, max gift share
A = {
 "S25k_re6k": (False, 0, 25_532, 0, 6_000, {}, 40, .6),
 "J59k_m15_re18": (True, 0, 58_790, 15_000, 18_000, {}, 40, .6),
 "S75k": (False, 0, 75_000, 0, 0, {}, 40, .6),
 "J150k": (True, 0, 150_000, 0, 0, {}, 40, .6),
 "S200k_m20_re8": (False, 0, 200_000, 20_000, 8_000, {}, 40, .6),
 "S1m": (False, 0, 1_000_000, 0, 0, {}, 40, .6),
 "H60k_2kids": (False, 2, 60_000, 0, 0, {}, 40, .6),
 "J300k_2k_m25_re15": (True, 2, 300_000, 25_000, 15_000, {}, 40, .6),
 "S320k_m8_re10": (False, 0, 320_000, 8_000, 10_000, {}, 40, .6),
 "S45k_ltcg20k": (False, 0, 45_000, 0, 0, {"long_term_capital_gains": 20_000}, 40, .6),
 "J70yo_ss40_pen40": (True, 0, 0, 0, 4_000, {"social_security_retirement": 40_000, "taxable_private_pension_income": 40_000}, 70, .6),
 "J110k_m12_re9": (True, 0, 110_000, 12_000, 9_000, {}, 40, .6),
}
ver = md.version("policyengine-us")
rows = []
for year in YEARS:
    t0 = time.time()
    y = year
    sit = {k: {} for k in ("people", "families", "marital_units", "tax_units", "spm_units", "households")}
    axes, keys, idx = [], [], 0
    for st in STATES:
        for a, (mar, kids, w, m, re, ex, age, share) in A.items():
            k = f"{st}|{a}"
            inc = w + sum(ex.values())
            p = {"age": {y: age}, "employment_income": {y: w}, "home_mortgage_interest": {y: m},
                 "real_estate_taxes": {y: re}, "charitable_cash_donations": {y: 0}}
            p.update({v: {y: x} for v, x in ex.items()})
            sit["people"][k] = p
            axes.append({"name": "charitable_cash_donations", "count": N, "min": 0,
                         "max": round(inc * share), "period": y, "index": idx})
            idx += 1
            mem = [k]
            if mar:
                sit["people"][k + "|sp"] = {"age": {y: age}, "employment_income": {y: 0}}
                mem.append(k + "|sp"); idx += 1
            for c in range(kids):
                sit["people"][k + f"|c{c}"] = {"age": {y: 10}, "employment_income": {y: 0}}
                mem.append(k + f"|c{c}"); idx += 1
            for e in ("families", "marital_units", "tax_units", "spm_units"):
                if e == "marital_units":
                    sit[e][k] = {"members": mem[:2] if mar else [k]}
                    for c in mem[(2 if mar else 1):]:
                        sit[e][c] = {"members": [c]}
                else:
                    sit[e][k] = {"members": mem}
            sit["households"][k] = {"members": mem, "state_code": {y: st},
                "state_group": {y: st if st in ("AK", "HI") else "CONTIGUOUS_US"}, "in_nyc": {y: False}}
            keys.append(k)
    sit["axes"] = [axes]
    sim = Simulation(situation=sit)
    print(ver, year, "built", round(time.time() - t0), flush=True)
    def hh(v): return np.asarray(sim.calculate(v, year, map_to="household"), dtype=float)
    net = hh("household_tax") - hh("household_benefits") + hh("premium_tax_credit_in_force")
    gift = hh("charitable_cash_donations")
    cols = {"net": net, "gift": gift, "state_tax": hh("state_income_tax"), "fed": hh("income_tax"),
            "itemizes": hh("tax_unit_itemizes"), "fed_char": hh("charitable_deduction")}
    print("calc", round(time.time() - t0), flush=True)
    H = len(keys)
    assert len(net) == H * N, (len(net), H, N)
    # axes tile the whole situation N times: household h, copy c -> h + c*H
    for h, k in enumerate(keys):
        st, a = k.split("|")
        for c in range(N):
            j = h + c * H
            rows.append([ver, year, st, a] + [round(float(cols[x][j]), 3) for x in cols])
    assert abs(rows[-1][5] - gift.reshape(N, H)[N - 1, H - 1]) < 1
    del sim
with gzip.open(OUT, "wt", newline="") as f:
    wr = csv.writer(f)
    wr.writerow(["ver", "year", "state", "arch", "net", "gift", "state_tax", "fed", "itemizes", "fed_char"])
    wr.writerows(rows)
print("wrote", len(rows), flush=True)
