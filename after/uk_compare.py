import json, sys
a, b = (json.load(open(p)) for p in sys.argv[1:3])
bad = [(x["case"], x["answer"], y["answer"]) for x, y in zip(a, b) if "error" in y["answer"] or any(isinstance(v, (int, float)) and abs(v - y["answer"][k]) > .5 for k, v in x["answer"].items())]
print("UK cases", len(b), "changed or failed", len(bad)); [print(*z) for z in bad]; sys.exit(bool(bad) or len(b) != 12)
