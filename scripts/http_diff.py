import json, sys
a, b = (json.load(open(p)) for p in sys.argv[1:3]); assert a.keys() == b.keys(); n = 0
for k in a:
    for f in ("status", "headers", "body"):
        if a[k][f] != b[k][f]:
            n += 1; x, y = str(a[k][f]), str(b[k][f]); i = next((i for i, (p, q) in enumerate(zip(x, y)) if p != q), min(len(x), len(y)))
            print(f"DIFF {k} | {f} | old: {x[max(0,i-80):i+260]!r} | new: {y[max(0,i-80):i+260]!r}")
print(len(a), "requests;", n, "differences")
