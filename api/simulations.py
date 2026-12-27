"""PolicyEngine runs behind the API, with in-process caches.

Every figure /api/savings and /api/calculate (and their UK versions) report
comes from one of two runs. /api/target-donation also makes direct, uncached
point runs in givecalc.calculations.donations to verify and refine its gift.

- ``point_metrics``: one simulation of the household at one donation.
- ``donation_curve``: one vectorized simulation of the household across the
  donation grid in its situation's axes.

Both are pure functions of the situation dict and the donation, so their
results are cached under a key made from the situation's JSON in its own
order: two situations share a key only if they are identical, order
included (the first person is the donor). The tax
model is fixed for the life of a process, so it needs no place in the key.

The caches live in each process. On Modal each container keeps its own, so
a repeat request is a hit only when it reaches the same container. A request
that arrives while an identical run is in progress waits for that run
instead of starting another.

A simulation of one household is pure-Python work that holds the GIL, so
threads run one at a time. ``start_workers`` moves the runs into worker
processes: a request submits all its runs before waiting on any
(``point_metrics_many``), and they run in parallel up to the number of
workers; runs beyond that, from this request or others, queue for the next
free worker. Without workers (tests, local development) every run happens
in the calling thread.
"""

import json
import multiprocessing
import os
import re
import sys
import threading
from collections import OrderedDict
from concurrent.futures import CancelledError, Future, ProcessPoolExecutor
from concurrent.futures.process import BrokenProcessPool
from dataclasses import dataclass
from typing import Callable, Hashable, Literal, Sequence, TypeVar

import pandas as pd

Country = Literal["us", "uk"]
T = TypeVar("T")


class LRUCache:
    """A thread-safe LRU cache that runs each missing key's value once.

    Requests for a key that is being computed share that computation. A
    computation that raises caches nothing, and everyone sharing it gets the
    exception.
    """

    def __init__(self, maxsize: int):
        self.maxsize = maxsize
        self._values: OrderedDict = OrderedDict()
        self._in_flight: dict = {}
        self._lock = threading.Lock()
        self.hits = 0
        self.misses = 0

    def get_or_submit(
        self, key: Hashable, submit: Callable[[], Future]
    ) -> Future:
        """A future for the key's value; ``submit`` starts it on a miss."""
        with self._lock:
            if key in self._values:
                self._values.move_to_end(key)
                self.hits += 1
                done = Future()
                done.set_result(self._values[key])
                return done
            if key in self._in_flight:
                self.hits += 1
                return self._in_flight[key]
            self.misses += 1
            shared = Future()
            self._in_flight[key] = shared
        try:
            run = submit()
        except BaseException as error:
            run = Future()
            run.set_exception(error)
        run.add_done_callback(lambda done: self._settle(key, shared, done))
        return shared

    def get_or_compute(self, key: Hashable, compute: Callable[[], T]) -> T:
        """The key's value, computed in this thread on a miss."""
        return self.get_or_submit(key, lambda: _run_now(compute)).result()

    def _settle(self, key: Hashable, shared: Future, run: Future) -> None:
        # Always forget the run and resolve everyone sharing it, even if it
        # was cancelled (whose .exception() raises instead of returning).
        value, error = None, None
        try:
            if run.cancelled():
                error = CancelledError()
            else:
                error = run.exception()
                if error is None:
                    value = run.result()
        except BaseException as unexpected:
            error = unexpected
        with self._lock:
            self._in_flight.pop(key, None)
            if error is None:
                self._values[key] = value
                self._values.move_to_end(key)
                while len(self._values) > self.maxsize:
                    self._values.popitem(last=False)
        if error is None:
            shared.set_result(value)
        else:
            shared.set_exception(error)

    def clear(self) -> None:
        with self._lock:
            self._values.clear()
            self.hits = 0
            self.misses = 0

    def info(self) -> dict:
        with self._lock:
            return {
                "hits": self.hits,
                "misses": self.misses,
                "size": len(self._values),
                "maxsize": self.maxsize,
            }


def _run_now(compute: Callable[[], T]) -> Future:
    future = Future()
    try:
        future.set_result(compute())
    except BaseException as error:
        future.set_exception(error)
    return future


@dataclass(frozen=True)
class PointMetrics:
    """One simulation of a household at one donation."""

    # household_tax minus household_benefits. In the US, without the premium
    # tax credit or states' use tax estimates, which GiveCalc leaves out
    # (see givecalc.calculations.tax).
    net_tax: float
    household_net_income: float
    # US only: household_market_income plus household_benefits, where a
    # wizard household's donation curve ends.
    gross_income: float | None = None


# A point result is two floats plus its key, the situation's JSON. Legacy
# keys measured 0.9-3.3 KB (one adult to a married couple with 20
# children), about 15 MB for 4,096 entries; wizard households with long ids
# or many people make larger keys, which nothing bounds but the request
# size. A curve is a 1,001-row frame of about 40 KB.
POINT_CACHE = LRUCache(maxsize=4096)
CURVE_CACHE = LRUCache(maxsize=128)


def situation_key(situation: dict) -> str:
    """The situation's JSON, in its own order: equal only for identical
    inputs, order included.

    Order matters: the first person is the donor (the donation axis's index
    0), so sorting the keys would let two households with different donors
    share an answer. The same household from the same client always comes
    in the same order, so this costs no hits.
    """
    return json.dumps(situation, separators=(",", ":"))


def point_key(country: Country, situation: dict, donation: float) -> tuple:
    """The cache key of one point run.

    A point run drops the situation's axes and reads only their year, so
    the key holds the situation without axes, the year and the donation.
    The axis's end can then be set after the no-gift run (a wizard
    household's comes from it) without missing the cache.
    """
    axes = situation.get("axes") or [[{}]]
    without_axes = {
        name: value for name, value in situation.items() if name != "axes"
    }
    return (
        country,
        situation_key(without_axes),
        axes[0][0].get("period"),
        float(donation),
    )


def _run_point(
    country: Country, situation: dict, donation: float
) -> PointMetrics:
    if country == "uk":
        from givecalc.uk.tax import calculate_uk_donation_metrics

        result = calculate_uk_donation_metrics(situation, donation)
        gross_income = None
    else:
        from givecalc.calculations.tax import calculate_donation_metrics

        result = calculate_donation_metrics(situation, donation)
        # As givecalc.core.household.household_gross_income sums them.
        gross_income = float(result["household_market_income"][0]) + float(
            result["household_benefits"][0]
        )
    return PointMetrics(
        net_tax=float(result["baseline_income_tax"][0]),
        household_net_income=float(result["baseline_net_income"][0]),
        gross_income=gross_income,
    )


def _run_curve(country: Country, situation: dict) -> pd.DataFrame:
    if country == "uk":
        from givecalc.uk.tax import calculate_uk_donation_effects

        return calculate_uk_donation_effects(situation)
    from givecalc.calculations.tax import calculate_donation_effects

    return calculate_donation_effects(situation)


# Worker processes. None means every run happens in the calling thread.
_executor: ProcessPoolExecutor | None = None
_executor_lock = threading.Lock()
_worker_settings: dict = {}
# Bumped by stop_workers, so a pool still starting in the background after
# a stop shuts itself down instead of taking over.
_pool_epoch = 0
GC_THRESHOLD_0 = 50_000
# policyengine-core loads each variable file of a new tax-benefit system as
# a module named "<id(system)>_<hash(path)>_<file>" and keeps it in
# sys.modules. policyengine-uk builds a new system for every simulation, so
# each UK run would leave ~1,160 modules (~14,000 objects, 9-13 MB) behind
# for good. Workers drop the ones their run added (see _in_worker).
# Recycling workers instead (max_tasks_per_child) can leave a pool with no
# processes on Python 3.13, so runs would wait forever.
VARIABLE_MODULE = re.compile(r"\d+_-?\d+_\w+")


def _start_worker() -> None:
    """Runs first in each worker.

    The server process loads with collection off (see api.worker_preload);
    turn it back on, with a higher first-generation threshold so a run
    collects less often while it works. ``_in_worker`` collects fully after
    each run instead: a policyengine-uk run leaves about 340,000 objects of
    cyclic garbage, which would otherwise pile up between full collections.
    """
    import gc

    gc.enable()
    gc.set_threshold(GC_THRESHOLD_0)


def _in_worker(function: Callable, *args):
    """Run ``function`` in a worker, then drop what the run left behind.

    First the variable modules a new tax-benefit system registered (see
    VARIABLE_MODULE), then the run's garbage: the objects inherited from
    the server process are frozen, so a full collection scans only objects
    created since the fork. A worker runs one task at a time, so nothing
    else is using those modules.
    """
    import gc

    before = set(sys.modules)
    try:
        return function(*args)
    finally:
        for name in set(sys.modules) - before:
            if VARIABLE_MODULE.fullmatch(name):
                del sys.modules[name]
        gc.collect()


def _worker_pid(_: int) -> int:
    import time

    # Hold each worker briefly, so the pool starts a new one per task.
    time.sleep(0.5)
    return os.getpid()


def _new_pool(count: int) -> ProcessPoolExecutor:
    return ProcessPoolExecutor(
        max_workers=count,
        mp_context=multiprocessing.get_context("forkserver"),
        initializer=_start_worker,
    )


def _worker_census() -> tuple[int, int, int]:
    """A worker's process id, tracked objects and modules (for tests)."""
    import gc

    return os.getpid(), len(gc.get_objects()), len(sys.modules)


def start_workers(
    count: int,
    preload: Sequence[str] = ("api.worker_preload",),
    _epoch: int | None = None,
) -> list[int]:
    """Run simulations in ``count`` worker processes.

    Workers fork from a server process that imports ``preload`` first, so
    each starts with PolicyEngine loaded (and warmed, with the default
    module). Runs stay in the calling thread until every worker is up, so
    this can run in the background while the app serves its first
    requests. Returns the process ids that answered the start-up tasks
    (usually all ``count``).
    """
    global _executor
    multiprocessing.get_context("forkserver").set_forkserver_preload(
        list(preload)
    )
    pool = _new_pool(count)
    pids = sorted(set(pool.map(_worker_pid, range(count))))
    with _executor_lock:
        if _epoch is not None and _epoch != _pool_epoch:
            stale = True
        else:
            stale = False
            previous = _executor
            _executor = pool
            _worker_settings.update(count=count, preload=list(preload))
    if stale:
        pool.shutdown(wait=False)
        return []
    if previous is not None:
        # Without cancelling: every queued run has someone waiting on it.
        previous.shutdown(wait=False)
    return pids


def stop_workers() -> None:
    global _executor, _pool_epoch
    with _executor_lock:
        executor, _executor = _executor, None
        _worker_settings.clear()
        _pool_epoch += 1
    if executor is not None:
        executor.shutdown(wait=True)


def _replace_broken_workers(
    failed: ProcessPoolExecutor | None = None, unusable: bool = False
) -> None:
    """Drop a pool that lost a worker (killed, say, out of memory), or one
    that is ``unusable`` because it refused work.

    ``failed`` is the pool that failed, when known: a late failure from a
    pool that has already been replaced must not retire its replacement.
    Runs go back to the calling thread at once, and a new pool starts in
    the background; it takes over once its workers are up.
    """
    global _executor
    with _executor_lock:
        broken = _executor
        if broken is None or (failed is not None and broken is not failed):
            return
        if not (unusable or getattr(broken, "_broken", False)):
            return
        _executor = None
        count, preload = _worker_settings["count"], _worker_settings["preload"]
        epoch = _pool_epoch
    broken.shutdown(wait=False)
    _restart_in_background(count, preload, epoch)


def _restart_in_background(count: int, preload: list, epoch: int) -> None:
    threading.Thread(
        target=start_workers, args=(count, preload, epoch), daemon=True
    ).start()


def _submit(function: Callable, *args, inline: bool = False) -> Future:
    """Run ``function(*args)`` on a worker, or here when there is no pool,
    the pool refuses work, or ``inline`` is set."""
    executor = None if inline else _executor
    if executor is not None:
        try:
            return executor.submit(_in_worker, function, *args)
        except Exception:
            # A pool that cannot take work (broken, or shut down) must not
            # fail the request.
            _replace_broken_workers(executor, unusable=True)
    return _run_now(lambda: function(*args))


# A run in progress: how to start it (``start(inline=True)`` runs it in
# the calling thread), and the future it was first started as.
Started = tuple[Callable[..., Future], Future]
POOL_FAILURES = (BrokenProcessPool, CancelledError)
# After the first rerun fails with its pool too, keep trying in this
# thread; each try either runs here or shares a run that is still going,
# and a shared run that fails is forgotten before it reports, so this ends.
INLINE_TRIES = 5


def _started(start: Callable[..., Future]) -> Started:
    return start, start()


def _results(runs: Sequence[Started]) -> list:
    """Wait for each started run.

    A run lost with its pool (a dead worker, or a pool shut down with work
    queued) is started once more: in this thread, or on the new pool once
    it is up. If that pool fails too, the run goes to this thread. The
    cache forgets a failed run before reporting it, so starting it again
    runs it again.
    """
    results = []
    for start, future in runs:
        try:
            results.append(future.result())
            continue
        except POOL_FAILURES:
            _replace_broken_workers()
        try:
            results.append(start().result())
            continue
        except POOL_FAILURES:
            _replace_broken_workers()
        for attempt in range(INLINE_TRIES):
            try:
                results.append(start(inline=True).result())
                break
            except POOL_FAILURES:
                if attempt == INLINE_TRIES - 1:
                    raise
    return results


def start_points(
    country: Country, runs: Sequence[tuple[dict, float]]
) -> list[Started]:
    """Start one simulation per (situation, donation), or share a cached or
    running one.

    Wait for them with ``point_results``, all together or a few at a time.
    """
    return [
        _started(
            lambda inline=False, situation=situation, donation=donation: (
                POINT_CACHE.get_or_submit(
                    point_key(country, situation, donation),
                    lambda: _submit(
                        _run_point,
                        country,
                        situation,
                        donation,
                        inline=inline,
                    ),
                )
            )
        )
        for situation, donation in runs
    ]


def point_results(started: Sequence[Started]) -> list[PointMetrics]:
    """Net tax and net income from started point runs, in order."""
    return _results(started)


def point_metrics_many(
    country: Country, runs: Sequence[tuple[dict, float]]
) -> list[PointMetrics]:
    """Net tax and net income from one simulation per (situation, donation).

    Every missing run starts before any is waited on, so with workers they
    run at the same time.
    """
    return point_results(start_points(country, runs))


def point_metrics(
    country: Country, situation: dict, donation: float
) -> PointMetrics:
    """Net tax and net income from one simulation at ``donation``."""
    return point_metrics_many(country, [(situation, donation)])[0]


def start_curve(country: Country, situation: dict) -> Started:
    """Start the donation sweep over the situation's axes.

    Wait for it with ``curve_result``.
    """
    key = (country, situation_key(situation))
    return _started(
        lambda inline=False: CURVE_CACHE.get_or_submit(
            key,
            lambda: _submit(_run_curve, country, situation, inline=inline),
        )
    )


def curve_result(started: Started) -> pd.DataFrame:
    """A started sweep's frame, copied so callers can add columns without
    touching the cache."""
    return _results([started])[0].copy()


def donation_curve(country: Country, situation: dict) -> pd.DataFrame:
    """The donation sweep over the situation's axes."""
    return curve_result(start_curve(country, situation))


def cache_info() -> dict:
    return {"points": POINT_CACHE.info(), "curves": CURVE_CACHE.info()}


def worker_count() -> int:
    """How many worker processes take runs now (0: the calling thread)."""
    return _worker_settings.get("count", 0) if _executor is not None else 0


def clear_caches() -> None:
    POINT_CACHE.clear()
    CURVE_CACHE.clear()
