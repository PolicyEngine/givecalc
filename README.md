# GiveCalc

Calculate how charitable giving affects your taxes. Powered by [PolicyEngine](https://policyengine.org).

## Overview

GiveCalc helps donors understand the true cost of their charitable contributions by calculating federal and state tax impacts. It uses PolicyEngine-US for accurate microsimulation of the US tax and benefit system.

**Features:**
- Calculate tax savings for any donation amount
- Find the donation needed to achieve a target net income reduction
- Support for all 50 states + DC (including NYC local taxes)
- Interactive charts showing tax impact across donation levels

GiveCalc leaves out state tax credits and deductions that depend on which charity or fund you give to, such as Arizona's and Mississippi's credits. (An API caller can report gifts that earn those two credits as inputs in the `household` payload. The credit then lowers net tax with and without the donation, so it is not part of the savings.) The exception is Washington's capital gains tax deduction, which it includes, assuming the gifts qualify. The site's FAQ lists the main things it leaves out, and some states' descriptions name others.

## Architecture

```
givecalc/
├── givecalc/           # Core Python calculation package
├── api/                # FastAPI backend
├── frontend/           # Next.js + TypeScript frontend
└── modal_app.py        # Modal deployment of the API
```

## Development

### Prerequisites

- Python 3.13
- Node.js 22+ and [bun](https://bun.sh)
- [uv](https://github.com/astral-sh/uv) (recommended for Python)

### Quick Start

```bash
# Install everything
make install-all

# Start the API (terminal 1)
make api

# Start the frontend (terminal 2)
make frontend
```

- API: http://localhost:8000 (docs at /docs)
- Frontend: http://localhost:3000

### Testing

```bash
make test           # Run all tests
make test-cov       # Run with coverage
make perf           # Run performance benchmarks
```

### Formatting

```bash
make format         # Format Python and JS/TS code
```

## Deployment

### Frontend (Vercel)

The frontend is auto-deployed to Vercel on push to main.

- Production: https://givecalc.org

### Backend (Modal)

`.github/workflows/deploy-modal.yml` deploys `modal_app.py` on every push to
main, whether or not CI passed. The Modal image installs the versions `uv.lock`
pins (`Image.uv_sync`), so a deploy only changes the model when a PR changes
`uv.lock`. The image installs the project's dependencies and its `dev` group.
CI's test job also installs the dev extra, which holds the test tools and
modal: the container runs the Modal client that Modal mounts at run time.

`.github/dependabot.yml` asks Dependabot to relock `uv.lock` for new
policyengine-us, policyengine-uk and policyengine-core releases, in one PR.
It picks only releases that uv can resolve within `pyproject.toml`'s ranges
(for core, the models' requirements); `lockfile-only` keeps the ranges as
they are. GitHub's docs say it waits 3 days after a release by default; that
cooldown applies to the three packages, not to what the relock moves with
them. On that PR, the FAQ numbers job uploads `faqNumbers.json` at the new
versions. Commit the artifact from the job's run on the PR's latest commit,
then merge. Untested here: Dependabot's first run; whether it proposes a
core release without a model release; what it does to its PR after someone
pushes that commit, or when a newer release supersedes it; and whether the
image's uv (the `uv_version` pin in `modal_app.py`) reads a lock that
Dependabot's uv writes.

Dependabot targets those three packages, but its relock can also move
packages a new release needs. Nothing else moves the other packages in
`uv.lock` unless someone relocks them by hand. PR #101 relocked the API's
dependencies, apart from ten pinned packages, so that the 85 packages
production's pip layer installed on 2026-11-29 have the same versions in
`uv.lock`. Apart from platformdirs, the packages only CI's test job installs
from the lock (black, hypothesis, pytest-cov, modal and what they need) kept
their versions. Nothing relocks them on a schedule.

Dependabot alerts are on (from 2026-11-29) and flag vulnerable versions in
`uv.lock`. Dependabot security updates are off: GitHub's options reference
says the `allow` list applies to security updates too, so they could only
target the three PolicyEngine packages. To fix an alert on another package, relock just that
package (`uv lock --upgrade-package <name>`) in its own PR.

If a relock adds an environment marker that `tests/test_modal_pins.py` can't
evaluate for the image (a Python patch version, the kernel, an extra), the
test fails and names it. Add the variable to `IMAGE_PLATFORM` only with the
image's real value; otherwise find out why the lock needs the marker.

Manual deployment (from the repo root):
```bash
unset MODAL_TOKEN_ID MODAL_TOKEN_SECRET && modal deploy modal_app.py
```

- Production API: https://policyengine--givecalc-fastapi-app.modal.run

### Environment Variables

**Frontend (build-time):**
- `NEXT_PUBLIC_API_URL`: Backend API URL

## API Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/api/states` | GET | List supported states |
| `/api/tax-programs/{state}` | GET | Get tax program info for a state |
| `/api/savings` | POST | Tax savings at a donation, from two simulations (optionally a bunching comparison, from three more) |
| `/api/calculate` | POST | Tax savings plus the marginal rate and the donation curve |
| `/api/target-donation` | POST | Find donation for target reduction |
| `/api/uk/savings` | POST | UK Gift Aid tax savings, from two simulations |
| `/api/uk/calculate` | POST | UK Gift Aid savings plus the marginal rate and the donation curve |
| `/api/uk/regions` | GET | List UK regions |
| `/api/health` | GET | Health check |

### US households

`/api/savings`, `/api/calculate` and `/api/target-donation` take the household as
`household`: the PolicyEngine US situation that
[policyengine-household-wizard](https://github.com/PolicyEngine/policyengine-household-wizard)'s
`toV1HouseholdSituation` builds, with every value keyed by `year` and the
donor first. The wizard maps each answer to a PolicyEngine US input variable,
or to one of a few reviewed computed ones: wages, self-employment income and
long-term capital gains (which the model's Simulation moves onto inputs),
reported SSI, Social Security benefits (the model routes a value sent for
any of the four components to that component's `_reported` input; the
wizard sends retirement and disability), each person's
`is_tax_unit_dependent`, and the household's
`state_name` and `county`. Its property tests check that mapping against the
model's variable graph. The API adds only the gift, as `charitable_cash_donations` on
the first person, so the household must not set that variable.

The API checks the household's shape before simulating: at most 12 people;
input variables (and those reviewed computed ones) on their own entities,
read for `year`, and no total sent while anyone sends the input it is moved
onto (the model can move it for the whole household);
values of each variable's type for `year` only; one household, family, tax
unit and SPM unit holding everyone, a `marital_units` collection (`{}` gives
everyone their own unit; groups may not reuse a person's id), and a
`state_name` on the household; and at most two people who are not
dependents (the donor one of them), two only as a married couple. The gift
and a target are finite and at most 1e9, as is every other amount in a request (the legacy
`wages_and_salaries` and the UK `employment_income` stop at 1e7). The curve runs from no gift to the household's market
income plus benefits, or to the gift if that is larger. `baseline_net_tax`
is taxes minus benefits, so benefits the household enters (such as Social
Security) count against it.
With `bunching: true`, `/api/savings` runs next year with the household's
values moved to next year and every age sent a year older (a person sent
without an age keeps the model's default).

```json
{
  "household": {
    "people": {"adult-1": {"age": {"2026": 40}, "employment_income": {"2026": 150000}}},
    "families": {"family": {"members": ["adult-1"]}},
    "marital_units": {},
    "tax_units": {"tax_unit": {"members": ["adult-1"]}},
    "spm_units": {"spm_unit": {"members": ["adult-1"]}},
    "households": {"household": {"members": ["adult-1"], "state_name": {"2026": "NY"}}}
  },
  "donation_amount": 15000,
  "year": 2026
}
```

The older fields (`income`, `state_code`, `is_married`, `num_children`,
`in_nyc`, `deductions`) still work in place of `household`.

A value for one of these 22 inputs, which policyengine-us replaced after
2.49.2, gets a 422 that names what to send instead: the additions totals of 16 states, which now add each state's other
additions input (send `ny_other_additions`, not `ny_additions`); five state
inputs it removed for new ones (such as `il_schedule_m_additions`, now
`il_other_additions`); and Ohio's uniformed services retirement income
deduction, which it now computes from `military_retirement_pay` and
`military_retirement_pay_survivors`. Those two inputs now also count in
federal gross income, so send the pay there and not also as pension income.
Enter what each replacement's documentation in policyengine-us describes;
some leave out lines the model computes itself. `REPLACEMENT_HINTS` in
`givecalc/core/household.py` lists them.

35 more inputs, accepted at policyengine-us 2.156.4, have since been renamed,
removed or turned into computed values, such as `pa_uc_credit_weeks` (now
`pa_ui_credit_weeks`) and `ok_adjustments`. Each gets a 422 that names the
inputs to send and the part of the request each goes in, or says to leave the
input out. Don't assume an old amount still fits: check what each new input
counts in policyengine-us. For example, `weeks_unemployed` now includes the
unpaid waiting week in New York, Oklahoma and Pennsylvania.
`SUCCESSOR_INPUTS` in `givecalc/core/household.py` lists them.

policyengine-us counts benefits it works out from a state's unemployment
insurance inputs, such as `ny_ui_base_period_wages`, only from 2026. For 2024
and 2025 those inputs get a 422, unless the value is the input's default (zero
for almost all of them), which says the same as leaving it out. Send the
benefits received in the year as `unemployment_compensation` instead, with
`weeks_unemployed`. A 2025 request to `/api/savings` with `bunching` also
models 2026, so it takes them, and they count in 2026 only. Where a person also
has a nonzero `unemployment_compensation`, policyengine-us uses that amount
instead of working out a state benefit. `bunching` moves that amount to 2026
too, so it is used in both years.

## License

MIT

## Contributing

See [CLAUDE.md](CLAUDE.md) for development guidelines.
