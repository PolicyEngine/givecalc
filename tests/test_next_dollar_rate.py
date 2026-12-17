"""The US card shows average net tax savings per extra dollar.

/api/calculate's ``marginal_savings_rate`` is the reduction in net taxes
per dollar over a window above the gift: (net tax at the gift - net tax a
window above it) / the window, from two point runs. The window is
``NEXT_DOLLARS``, wider for a net tax large enough that float32 rounding
would show (``next_dollar_window``).

The rate used to be the donation sweep's central difference at the
nearest grid point, which averages the rates on either side of a kink. A
gift that sits on a kink, such as $1,000 for a single filer who takes the
standard deduction (the 26 U.S.C. 170(p) cap), then showed a rate it gets
on neither side.

The households are those of GiveCalc's Giving Tuesday 2026 posts: a single
30-year-old with $75,000 in wages, built as the wizard builds it, giving
$1,000 in 2026. In Texas the next dollar saves nothing: the 170(p)
deduction is used up, and Texas has no income tax. In Massachusetts it
saves 5%, the Part B charitable deduction. The live site showed 14.7% and
19.7% (2026-12-01).

Invariants:
- A window starting at the non-itemizer cap sees only the rates above the
  cap: TX 0%, MA 5% for a single filer at $1,000 and a joint filer at
  $2,000.
- A window starting at $500 in Texas sees only the 22% federal rate.
- A window that crosses the cap averages the rates on either side, as the
  card and FAQ say: TX at $925 saves 22% on $75 and 0% on $25, 16.5%.
- Identity: the rate equals the change in /api/savings' tax savings from
  the gift to the gift plus ``NEXT_DOLLARS``, divided by ``NEXT_DOLLARS``.
- Rounding: the window is at least ``SPACINGS_PER_WINDOW`` float32 spacings
  of the net tax, so a $100 million earner's 35% (37% less the 2/37
  limit) reads 35%, not the 32% a $100 window gave.
- A step in net tax inside the window counts in full: a $500 step up over
  a $100 window reads -500%.
- Timing: after /api/savings has cached the $0 and gift runs, the run at
  the gift plus ``NEXT_DOLLARS`` overlaps the donation sweep instead of
  delaying it.
"""

import copy
import threading
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import pytest
from fastapi.testclient import TestClient

from api import simulations
from api.main import (
    NEXT_DOLLARS,
    SPACINGS_PER_WINDOW,
    app,
    next_dollar_rate,
    next_dollar_window,
)
from api.simulations import PointMetrics, clear_caches
from givecalc.calculations.tax import create_donation_dataframe

client = TestClient(app)


def wizard_body(state, gift, wages=75_000, married=False, year=2026):
    """The request the wizard sends for a 30-year-old earner (and spouse)."""
    y = str(year)
    members = ["adult-1", "adult-2"] if married else ["adult-1"]
    people = {
        member: {"age": {y: 30}, "is_tax_unit_dependent": {y: False}}
        for member in members
    }
    people["adult-1"]["employment_income"] = {y: wages}
    return {
        "donation_amount": gift,
        "year": year,
        "household": {
            "people": people,
            "families": {"family": {"members": members}},
            "marital_units": (
                {"marital_unit": {"members": members}} if married else {}
            ),
            "tax_units": {"tax_unit": {"members": members}},
            "spm_units": {"spm_unit": {"members": members}},
            "households": {
                "household": {"members": members, "state_name": {y: state}}
            },
        },
    }


def post(path, body):
    response = client.post(path, json=body)
    assert response.status_code == 200, response.text
    return response.json()


def rate(body):
    clear_caches()
    return post("/api/calculate", body)["marginal_savings_rate"]


@pytest.mark.parametrize(
    "state,married,wages,gift,expected",
    [
        # On the 170(p) cap ($1,000 single, $2,000 joint): federal 0%.
        ("TX", False, 75_000, 1_000, 0.0),
        ("MA", False, 75_000, 1_000, 0.05),
        ("TX", True, 120_000, 2_000, 0.0),
        ("MA", True, 120_000, 2_000, 0.05),
        # The Giving Tuesday posts' joint link: $150,000, one earner.
        ("TX", True, 150_000, 2_000, 0.0),
        # Below the cap: the 22% bracket, and no Texas income tax.
        ("TX", False, 75_000, 500, 0.22),
        # A window across the cap: $75 at 22%, $25 at 0%.
        ("TX", False, 75_000, 925, 0.165),
    ],
    ids=[
        "TX single at the $1,000 cap",
        "MA single at the $1,000 cap",
        "TX joint at the $2,000 cap",
        "MA joint at the $2,000 cap",
        "TX joint $150k at the $2,000 cap",
        "TX single below the cap",
        "TX single with the cap inside the window",
    ],
)
def test_next_dollar_rate_averages_the_window_above_the_gift(
    state, married, wages, gift, expected
):
    body = wizard_body(state, gift, wages=wages, married=married)
    assert rate(body) == pytest.approx(expected, abs=0.001)


@pytest.mark.parametrize("state", ["TX", "MA"])
def test_next_dollar_rate_matches_the_savings_endpoint(state):
    body = wizard_body(state, 1_000)
    more = copy.deepcopy(body)
    more["donation_amount"] += NEXT_DOLLARS
    clear_caches()
    savings = post("/api/savings", body)["tax_savings"]
    savings_more = post("/api/savings", more)["tax_savings"]
    assert rate(body) == pytest.approx(
        (savings_more - savings) / NEXT_DOLLARS, abs=1e-6
    )


@pytest.mark.parametrize(
    "net_tax,window",
    [
        (13_187.50, 100),
        (-5_000, 100),
        (524_287, 100),
        (524_288, 125),
        (3_800_000, 500),
        (39_000_000, 8_000),
    ],
)
def test_window_grows_with_the_float32_spacing(net_tax, window):
    assert next_dollar_window(net_tax) == window
    spacing = float(np.spacing(np.float32(abs(net_tax))))
    assert next_dollar_window(net_tax) >= SPACINGS_PER_WINDOW * spacing


def test_a_large_tax_bill_gets_a_wider_window():
    """Net tax near $39 million: float32 spacing is $4, so a $100 window
    read 32%. The top bracket's 37%, less the 2/37 limit on itemized
    deductions, is 35%."""
    body = wizard_body("TX", 1_000_000, wages=100_000_000)
    assert rate(body) == pytest.approx(0.35, abs=0.002)


def test_a_step_in_net_tax_counts_in_full():
    """A step up of $500 inside a $100 window reads -500%. policyengine-us
    2.156.4 makes such steps where a gift tips an itemization election
    (PolicyEngine/policyengine-us#11282)."""
    at_gift = PointMetrics(net_tax=10_000.0, household_net_income=0.0)
    after = PointMetrics(net_tax=10_500.0, household_net_income=0.0)
    assert next_dollar_rate(at_gift, after, NEXT_DOLLARS) == pytest.approx(
        -5.0
    )


def test_the_rate_run_overlaps_the_sweep(monkeypatch):
    """The site calls /api/savings and then /api/calculate. By then the $0
    and gift runs are cached, so the run at the gift plus NEXT_DOLLARS is
    /api/calculate's only new point run, and the sweep must not wait for
    it. Fake runs on a thread pool stand in for the workers: the rate run
    waits up to 5 s for the sweep to start, and records whether it did."""
    gift = 1_000
    sweep_started = threading.Event()
    rate_run_saw_sweep = []

    def net_tax(donation):
        return 13_000.0 - 0.22 * np.minimum(donation, gift)

    def fake_point(country, situation, donation):
        if donation == gift + NEXT_DOLLARS:
            rate_run_saw_sweep.append(sweep_started.wait(timeout=5))
        return PointMetrics(
            net_tax=float(net_tax(donation)),
            household_net_income=60_000.0,
            gross_income=75_000.0,
        )

    def fake_curve(country, situation):
        sweep_started.set()
        donations = np.linspace(0, situation["axes"][0][0]["max"], 1001)
        return create_donation_dataframe(
            donations, net_tax(donations), "charitable_cash_donations"
        )

    pool = ThreadPoolExecutor(max_workers=4)
    monkeypatch.setattr(simulations, "_run_point", fake_point)
    monkeypatch.setattr(simulations, "_run_curve", fake_curve)
    monkeypatch.setattr(simulations, "_in_worker", lambda f, *args: f(*args))
    monkeypatch.setattr(simulations, "_executor", pool)
    clear_caches()
    try:
        body = wizard_body("TX", gift)
        post("/api/savings", body)
        res = post("/api/calculate", body)
        assert res["marginal_savings_rate"] == pytest.approx(0.0)
        assert res["marginal_savings_window"] == 100
    finally:
        clear_caches()
        pool.shutdown(wait=True)
    assert rate_run_saw_sweep == [True]
