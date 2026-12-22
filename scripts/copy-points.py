"""Point households in every state: state, federal tax and itemizing at given gifts.
Usage: python -I copy-points.py OUT.csv [years]"""
import csv, sys, time
import importlib.metadata as md
from policyengine_us import Simulation
OUT = sys.argv[1]
YEARS = [int(x) for x in (sys.argv[2] if len(sys.argv) > 2 else "2026,2025").split(",")]
ALL = ("AL AK AZ AR CA CO CT DE DC FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY").split()
A = {  # married, wages, mortgage, re tax, ltcg, gifts
 "std_single_75k": (False, 75_000, 0, 0, 0, [0, 1_000, 5_000, 10_000, 14_000, 18_000]),
 "std_joint_150k": (True, 150_000, 0, 0, 0, [0, 2_000, 10_000, 30_000]),
 "item_single_200k": (False, 200_000, 20_000, 8_000, 0, [0, 1_000, 10_000]),
 "top_single_1m": (False, 1_000_000, 0, 0, 0, [0, 1_000, 100_000, 110_000]),
 "single_75k_m12_re4": (False, 75_000, 12_000, 4_000, 0, [0, 1_000, 5_000]),
 "joint_150k_m20_re10": (True, 150_000, 20_000, 10_000, 0, [0, 1_000, 5_000, 10_000]),
 "single_500k_m20_re8": (False, 500_000, 20_000, 8_000, 0, [0, 1_000, 10_000, 50_000]),
 "single_100k_big": (False, 100_000, 0, 0, 0, [0, 50_000, 60_000]),
 "ltcg_1m": (False, 0, 0, 0, 1_000_000, [0, 300_000, 500_000]),
}
ver = md.version("policyengine-us")
with open(OUT, "w", newline="") as f:
    w = csv.writer(f)
    w.writerow("ver year state arch gift state_tax fed local household_tax itemizes fed_char".split())
    for year in YEARS:
        t0 = time.time(); y = year
        sit = {k: {} for k in ("people", "families", "marital_units", "tax_units", "spm_units", "households")}
        keys = []
        for st in ALL:
            for a, (mar, wg, m, re, cg, gifts) in A.items():
                for g in gifts:
                    k = f"{st}|{a}|{g}"
                    sit["people"][k] = {"age": {y: 40}, "employment_income": {y: wg}, "home_mortgage_interest": {y: m},
                        "real_estate_taxes": {y: re}, "long_term_capital_gains": {y: cg}, "charitable_cash_donations": {y: g}}
                    mem = [k]
                    if mar:
                        sit["people"][k + "|sp"] = {"age": {y: 40}, "employment_income": {y: 0}}; mem.append(k + "|sp")
                    for e in ("families", "marital_units", "tax_units", "spm_units"):
                        sit[e][k] = {"members": mem}
                    sit["households"][k] = {"members": mem, "state_code": {y: st},
                        "state_group": {y: st if st in ("AK", "HI") else "CONTIGUOUS_US"}, "in_nyc": {y: False}}
                    keys.append(k)
        sim = Simulation(situation=sit)
        print(ver, year, "built", round(time.time() - t0), flush=True)
        c = [sim.calculate(v, year, map_to="household") for v in ("state_income_tax", "income_tax", "local_income_tax", "household_tax", "tax_unit_itemizes", "charitable_deduction")]
        ids = list(sim.populations["household"].ids); pos = {k: i for i, k in enumerate(ids)}
        for k in keys:
            st, a, g = k.split("|"); i = pos[k]
            w.writerow([ver, year, st, a, g] + [round(float(x[i]), 3) for x in c])
        f.flush()
        print("done", year, round(time.time() - t0), flush=True)
