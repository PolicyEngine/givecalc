"""Compare a live_sweep.py output with what #124 should give (fix/usetax-batch.csv, policyengine-us 2.239.23, 2026).
Usage: python3 after_merge.py <live.jsonl>. Exit 0 only if all 306 cases answered and every saving and net tax is within $1."""
import csv, json, sys
V, TOL, N = "2.239.23", 1.0, 306
want = {(r["state"], r["household"], float(r["gift"])): float(r["net_tax"])
        for r in csv.DictReader(open("fix/usetax-batch.csv")) if r["policyengine_us"] == V and r["year"] == "2026"}
old = {}
for l in open("live-2026-1222.jsonl"):
    r = json.loads(l); old[r["state"], r["household"], float(r["gift"])] = r["tax_savings"]
seen, errors, bad, worst, still_old, tax_bad = set(), [], [], 0, [], []
for l in open(sys.argv[1]):
    r = json.loads(l); s, h, g = k = (r["state"], r["household"], float(r["gift"])); seen.add(k)
    if "error" in r: errors.append((k, r["error"])); continue
    exp = want[s, h, 0.0] - want[k]; d = r["tax_savings"] - exp; worst = max(worst, abs(d))
    if abs(d) > TOL:
        bad.append((*k, round(r["tax_savings"], 2), round(exp, 2)))
        if abs(r["tax_savings"] - old[k]) < .01: still_old.append(k)
    b = r["baseline_net_tax"] - want[s, h, 0.0]
    if abs(b) > TOL: tax_bad.append((*k, round(b, 2)))
missing = set(old) - seen
print(f"answered {len(seen)-len(errors)} of {N}; missing {len(missing)}; errors {len(errors)}; largest saving gap ${worst:.2f}")
print(f"savings off by more than ${TOL:.0f}: {len(bad)} (of these, {len(still_old)} equal the old model's answer: old containers)")
print(f"net tax with no gift off by more than ${TOL:.0f}: {len(tax_bad)}")
for x in errors[:5] + bad[:40] + tax_bad[:20]: print(" ", *x)
ok = len(seen) == N and not (missing or errors or bad or tax_bad)
print("PASS" if ok else "FAIL"); sys.exit(not ok)
