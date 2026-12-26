"""Giving-season warm container (Max's calls, d1650 on 2026-10-18 and
2026-12-25).

Invariants:
- Exactly one container is warm on every day from 15 November to
  31 December, and none on any other day, in every year. The one
  exception is 1 and 2 January 2027.
- That is 47 warm days a year, which is what the about-$180 estimate
  assumes (47 days x 24 h x $0.158/h for 2 cores and 8 GiB), and 49 in
  2027.
- Days start and end at midnight Eastern Standard Time.
"""

from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from hypothesis import given
from hypothesis import strategies as st

from modal_app import warm_containers, warm_containers_at

EXTRA = {date(2027, 1, 1), date(2027, 1, 2)}


def test_season_edges():
    assert warm_containers(date(2026, 11, 14)) == 0
    assert warm_containers(date(2026, 11, 15)) == 1
    assert warm_containers(date(2026, 12, 1)) == 1  # Giving Tuesday 2026
    assert warm_containers(date(2026, 12, 31)) == 1
    assert warm_containers(date(2027, 1, 1)) == 1
    assert warm_containers(date(2027, 1, 2)) == 1
    assert warm_containers(date(2027, 1, 3)) == 0
    assert warm_containers(date(2027, 12, 31)) == 1
    assert warm_containers(date(2028, 1, 1)) == 0


def test_season_ends_at_midnight_eastern():
    # 05:00 UTC is midnight Eastern Standard Time.
    def at(*when):
        return warm_containers_at(datetime(*when, tzinfo=timezone.utc))

    assert at(2027, 1, 1, 0, 7) == 1  # 7:07 PM on 31 December
    assert at(2027, 1, 3, 4, 59) == 1
    assert at(2027, 1, 3, 5, 0) == 0
    assert at(2027, 1, 3, 5, 7) == 0  # the hourly run that switches it off
    assert at(2027, 11, 15, 4, 59) == 0
    assert at(2027, 11, 15, 5, 0) == 1
    assert at(2028, 1, 1, 4, 59) == 1
    assert at(2028, 1, 1, 5, 0) == 0


def test_the_app_goes_by_the_eastern_date():
    # Both the deploy and the hourly run must use the Eastern date, or the
    # container stops at 7 PM on the last day.
    source = (Path(__file__).parents[1] / "modal_app.py").read_text()
    assert source.count("warm_containers_at(datetime.now(timezone.utc))") == 2
    assert "datetime.now(timezone.utc).date()" not in source


@given(st.dates(min_value=date(2024, 1, 1), max_value=date(2100, 12, 31)))
def test_warm_exactly_in_season(day):
    season = date(day.year, 11, 15) <= day <= date(day.year, 12, 31)
    assert warm_containers(day) == (1 if season or day in EXTRA else 0)


def test_warm_days_every_year():
    for year in range(2024, 2101):
        days = (date(year + 1, 1, 1) - date(year, 1, 1)).days
        warm = sum(
            warm_containers(date(year, 1, 1) + timedelta(d))
            for d in range(days)
        )
        assert warm == (49 if year == 2027 else 47), year
