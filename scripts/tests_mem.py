"""Memory and CPU of one production-style worker. Run with cwd=worktree.
usage: python tests_mem.py OUT.json WORKERS   (PYTHONPATH=<checkout>:<this folder>)
Same steps as modal_app.fastapi_app. Production runs four workers."""
import json, os, subprocess, sys, time
from importlib.metadata import version


def mem(pid):
    """Linux: RSS, plus PSS and USS, which don't count shared pages twice."""
    import psutil
    m = psutil.Process(pid).memory_full_info()
    return {k: round(getattr(m, k) / 2**20, 1) for k in ("rss", "pss", "uss")}


def total():
    """PSS of this process and all its children, in MiB."""
    import psutil
    me = psutil.Process()
    return round(sum(p.memory_full_info().pss for p in [me, *me.children(recursive=True)]) / 2**20, 1)


def self_mem():
    return mem(os.getpid())


def timed(fn, *args):
    t, c = time.time(), time.process_time()
    fn(*args)
    import resource
    return dict(wall=round(time.time() - t, 2), cpu=round(time.process_time() - c, 2),
                maxrss=round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 2**10, 1))


if __name__ == "__main__":
    import psutil
    out = sys.argv[1]
    res = {"versions": {p: version(p) for p in ("policyengine-us", "policyengine-uk", "policyengine-core")}, "steps": []}

    def note(step, **kw):
        res["steps"].append(dict(step=step, load=os.getloadavg()[0], total_pss=total(), **kw))
        json.dump(res, open(out, "w"), indent=1)
        print(step, kw, flush=True)

    t, c = time.time(), time.process_time()
    from api import simulations as S
    import api.main  # noqa: F401
    note("api.main imported", wall=round(time.time() - t, 1), cpu=round(time.process_time() - c, 1), main=mem(os.getpid()))
    t = time.time()
    W = int(sys.argv[2])
    pids = S.start_workers(W)
    kids = [p.pid for p in psutil.Process().children(recursive=True)]
    worker = pids[0]
    servers = [k for k in kids if k not in pids]
    sizes = {k: mem(k) for k in kids}
    server = max(servers, key=lambda k: sizes[k]["rss"])
    st = psutil.Process(server).cpu_times()
    note("workers up", wall=round(time.time() - t, 1), server_cpu=round(st.user + st.system, 1), server=sizes[server], worker=S._executor.submit(self_mem).result())

    from givecalc import create_situation
    from givecalc.uk import create_uk_situation
    states = ["NY", "CA", "CO", "MN", "MA", "WI", "OR", "VT"]
    n = 0
    for rnd in range(3):
        for kind in ("us_point", "us_curve", "uk_point", "uk_curve"):
            runs = []
            for i in range(4 * W):
                n += 1
                if kind.startswith("us"):
                    s = create_situation(60_000 + 7_919 * n, state_code=states[n % 8], year=2025 + n % 3,
                                         is_married=bool(n % 2), num_children=n % 3)
                else:
                    s = create_uk_situation(employment_income=40_000 + 997 * n, year=2025 + n % 3)
                a = (S._run_point, kind[:2], s, 5_000) if kind.endswith("point") else (S._run_curve, kind[:2], s)
                runs.append(S._submit(timed, *a))
            runs = [r.result() for r in runs]
            note(f"round {rnd} {kind}", cpu=[r["cpu"] for r in runs], wall=[r["wall"] for r in runs],
                 maxrss=runs[-1]["maxrss"], worker=S._executor.submit(self_mem).result(), census=S._executor.submit(S._worker_census).result()[1:])
    note("end", main=mem(os.getpid()), server=mem(server), worker=S._executor.submit(self_mem).result())
    S.stop_workers()
    print("DONE", flush=True)
