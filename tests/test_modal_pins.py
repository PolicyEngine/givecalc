"""The Modal image must install exactly the versions uv.lock pins.

CI tests the locked environment (``uv sync --locked``), and Modal caches its
image layers, so an image that resolves its own versions deploys an untested
one. modal_app.py therefore builds the image with ``Image.uv_sync``, which
runs ``uv sync --frozen`` on this repository's pyproject.toml and uv.lock,
and installs nothing else.

Invariants:
- The image is built by exactly one ``uv_sync`` call, frozen (the default),
  with no extras or groups, so it installs what ``uv sync --locked`` installs
  in CI, minus the dev extra.
- No other call installs packages into the image.
- uv.lock pins every package the API imports directly.
"""

import ast
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

# Packages the API imports directly, which uv.lock must pin.
REQUIRED = {
    "policyengine-us",
    "policyengine-uk",
    "policyengine-core",
    "numpy",
    "pandas",
    "scipy",
    "fastapi",
    "pydantic",
    "pyyaml",
}

INSTALLERS = {
    "pip_install",
    "pip_install_from_requirements",
    "pip_install_from_pyproject",
    "pip_install_private_repos",
    "uv_pip_install",
    "poetry_install_from_file",
    "micromamba_install",
    "conda_install",
    "run_commands",
    "apt_install",
}


def image_calls() -> list[ast.Call]:
    tree = ast.parse((ROOT / "modal_app.py").read_text())
    return [
        node
        for node in ast.walk(tree)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
    ]


def locked_versions() -> dict[str, str]:
    lock = tomllib.loads((ROOT / "uv.lock").read_text())
    return {package["name"]: package["version"] for package in lock["package"]}


def test_image_installs_the_lock():
    syncs = [c for c in image_calls() if c.func.attr == "uv_sync"]
    assert len(syncs) == 1, "modal_app.py must build the image with uv_sync"
    assert not syncs[0].args, "uv_sync must use the repository root"
    options = {k.arg for k in syncs[0].keywords}
    assert options <= {"uv_version"}, options - {"uv_version"}


def test_nothing_else_installs_packages():
    others = [c.func.attr for c in image_calls() if c.func.attr in INSTALLERS]
    assert not others, others


def test_lock_pins_what_the_api_imports():
    locked = locked_versions()
    assert REQUIRED <= set(locked), REQUIRED - set(locked)
