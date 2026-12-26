"""Modal app for GiveCalc - serves the entire FastAPI backend.

Deploy with: modal deploy modal_app.py
This serves the full API on Modal, no GCP needed.

The image installs uv.lock's versions of the project's dependencies and its
default ``dev`` group (``Image.uv_sync`` runs ``uv sync --frozen``). modal is
in the dev extra, which the image skips: the container runs the client Modal
mounts at run time, which the deploy job installs and which can differ from
the one uv.lock pins. To move the deployed model, change uv.lock in a PR
(.github/dependabot.yml proposes model bumps).

Before the sync, the image upgrades Debian's ca-certificates, so that it
stops trusting "emSign ECC Root CA - G3": the private keys of intermediate
certificates under that root are recoverable (issue #96). The base's
package, 20230311+deb12u1, trusts the root; Debian LTS's 20250419~deb12u2
(DLA-4845-1) doesn't. ``apt_install`` installs the newest version the
image's APT sources offer, which upgrades the package only if they carry the
fixed one; if they don't, the step still succeeds and the root stays, so
check the built image's store after a deploy. uv is pinned to a release
whose bundled roots (webpki-root-certs 1.0.10 and later) leave it out;
0.11.7 bundled 1.0.6, which included it. certifi follows uv.lock and dropped
the root in 2026.10.18.

Simulations run in SIMULATION_WORKERS processes (api.simulations), so a
request's simulations run at once and concurrent requests do not queue on
one GIL. Modal lets a container use more CPU than it requests and bills
the higher of request and use (modal.com/docs/guide/resources). Measured on
Modal, 2026-10-16: four processes each ran at 85% of one process's speed,
and the container used 6.6-7.5 GiB, flat across 144 UK simulations. Until
the workers are up (about 1.5 minutes after a cold start), simulations run
in the request's thread.

A cold start takes about a minute, so an answer in a few seconds needs a
warm container (``min_containers``). Max's call (d1650, 2026-10-18): keep one
container warm in giving season only, 15 November to 31 December, about $180
at Modal's list price. This season runs two days longer, through 2 January
2027 (Max, 2026-12-25), about $8 more. Days are in Eastern Standard Time, so
the container stays warm until midnight there. Modal resets
``min_containers`` to the decorator's value on every deploy
(``Function.update_autoscaler``), so the decorator reads the season at deploy
time and an hourly schedule re-applies it, which also switches it on and off
at the season's edges.
"""

from datetime import date, datetime, timedelta, timezone

import modal

SIMULATION_WORKERS = 4

# A fixed offset, so it needs no time zone data: the season is in winter.
EASTERN_STANDARD = timezone(timedelta(hours=-5))

# Warm days outside the yearly season. They apply once: 2027 only.
EXTRA_WARM_DAYS = (date(2027, 1, 1), date(2027, 1, 2))


def warm_containers(day: date) -> int:
    """Containers to keep warm on ``day``: 1 from 15 Nov to 31 Dec and on
    EXTRA_WARM_DAYS, else 0."""
    in_season = (day.month == 11 and day.day >= 15) or day.month == 12
    return 1 if in_season or day in EXTRA_WARM_DAYS else 0


def warm_containers_at(moment: datetime) -> int:
    """Containers to keep warm at ``moment``, by its Eastern Standard date."""
    return warm_containers(moment.astimezone(EASTERN_STANDARD).date())


# Create Modal image with all dependencies
image = (
    modal.Image.debian_slim(python_version="3.13")
    # Distrust the compromised emSign root in the system store (see above).
    .apt_install("ca-certificates")
    # The project's locked dependencies, not the project itself
    # (``--no-install-workspace``); the code is added below.
    .uv_sync(uv_version="0.13.12")
    .env(
        {
            "NUMEXPR_MAX_THREADS": "4",
            # One household's arrays are tiny; thread pools only add
            # overhead, and threads must not be running when workers fork.
            "OMP_NUM_THREADS": "1",
            "OPENBLAS_NUM_THREADS": "1",
            "MKL_NUM_THREADS": "1",
            "PYTHONPATH": "/root",
        }
    )
    .workdir("/root")
    .add_local_file("config.yaml", "/root/config.yaml")
    .add_local_dir("givecalc", "/root/givecalc")
    .add_local_dir("api", "/root/api")
)

app = modal.App("givecalc")


@app.function(
    image=image,
    timeout=300,
    cpu=2.0,
    memory=8192,
    # Evaluated at deploy time; set_giving_season_warmth keeps it current.
    min_containers=warm_containers_at(datetime.now(timezone.utc)),
)
# Up to eight requests share the four workers. Eight headlines are 16
# simulations, four rounds on four workers (about 10 s at the 2.3 s per
# simulation measured), against about a minute for a new container, which
# also runs without workers until its own are up.
@modal.concurrent(max_inputs=8)
@modal.asgi_app()
def fastapi_app():
    """Serve the FastAPI app on Modal."""
    import threading

    from api.simulations import start_workers

    threading.Thread(
        target=start_workers, args=(SIMULATION_WORKERS,), daemon=True
    ).start()

    from api.main import app as api

    return api


@app.function(schedule=modal.Cron("7 * * * *"), timeout=60)
def set_giving_season_warmth():
    """Hourly: keep one API container warm in giving season, none otherwise."""
    target = warm_containers_at(datetime.now(timezone.utc))
    api = modal.Function.from_name("givecalc", "fastapi_app")
    api.update_autoscaler(min_containers=target)
    print(f"min_containers={target}")
