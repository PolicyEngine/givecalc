"""Tracked objects and memory in one worker over many UK (or US) runs.
Usage: python leak.py uk|us RUNS OUT.json"""
import collections, gc, json, os, sys
from importlib.metadata import version


def snap():
    import psutil
    from api.simulations import _worker_census
    return [*_worker_census()[1:], round(psutil.Process().memory_full_info().uss / 2**20, 1)]


def types():
    return collections.Counter(type(o).__module__ + "." + type(o).__qualname__ for o in gc.get_objects())


def sizes():
    """The biggest containers, to see which one grows."""
    out = []
    for o in gc.get_objects():
        if type(o) in (dict, list, set) and len(o) > 200:
            keys = [repr(k)[:60] for k in list(o)[-2:]] if type(o) is not list else [type(k).__name__ for k in o[-2:]]
            out.append((id(o), type(o).__name__, len(o), keys))
    return out


if __name__ == "__main__":
    kind, runs, out = sys.argv[1], int(sys.argv[2]), sys.argv[3]
    from api import simulations as S
    from givecalc import create_situation
    from givecalc.uk import create_uk_situation
    S.start_workers(1)
    def one(i):
        s = create_uk_situation(employment_income=40_000 + 997 * i) if kind == "uk" else create_situation(60_000 + 997 * i, state_code="NY")
        return S._submit(S._run_point, kind, s, 500).result()
    ask = lambda f: S._executor.submit(f).result()
    rows = []
    for i in range(runs + 1):
        one(i)
        if i in (0, 1, 2, 3, 5, 8) or i % 15 == 0:
            rows.append([i, *ask(snap)]); print(rows[-1], flush=True)
        if i in (10, 40):
            if i == 10: t0, s0 = ask(types), ask(sizes)
            else:
                t1, s1 = ask(types), ask(sizes)
                grow = (t1 - t0).most_common(15); print("types grown, run 10 to 40:", grow, flush=True)
                a = {x[0]: x for x in s0}
                big = sorted(((x[2] - a[x[0]][2], x[1], x[2], x[3]) for x in s1 if x[0] in a and x[2] != a[x[0]][2]), key=lambda z: -abs(z[0]))[:12]
                print("containers grown:", *big, sep="\n  ", flush=True)
    json.dump({"kind": kind, "us": version("policyengine-us"), "uk": version("policyengine-uk"), "core": version("policyengine-core"), "rows": rows, "types": grow, "containers": big}, open(out, "w"), indent=1)
    S.stop_workers()
