"""The image the API runs in must install the versions uv.lock pins.

CI tests the locked environment (``uv sync --locked``), and Modal caches its
image layers, so an image that resolves its own versions deploys an untested
one. modal_app.py therefore builds the API's image with ``Image.uv_sync``,
which runs ``uv sync --frozen`` on this repository's pyproject.toml and
uv.lock, and installs nothing else.

Invariants:
- The image ``fastapi_app`` is decorated with is one module-level name,
  assigned once, built from ``modal.Image.debian_slim`` by a chain of calls
  that only sync the lock, set the environment and add local files.
- That chain has exactly one ``uv_sync``, on the repository root, frozen
  (the default), with no extras or groups and with uv pinned to a release
  (``N.N.N``). No ``env`` step sets a ``UV_`` variable, which could change
  what the sync installs. It installs the lock's runtime dependencies and
  its default ``dev`` group, which the CI syncs also install; it skips the
  dev extra the test job adds.
- No Modal image method in modal_app.py installs packages another way.
- uv.lock pins every package the API imports directly.
"""

import ast
import re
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
    "dockerfile_commands",
    "run_function",
}

# The only steps the API's image may take after ``debian_slim``.
IMAGE_STEPS = {
    "uv_sync",
    "env",
    "workdir",
    "add_local_file",
    "add_local_dir",
    "add_local_python_source",
}


def module() -> ast.Module:
    return ast.parse((ROOT / "modal_app.py").read_text())


def image_calls(tree: ast.Module | None = None) -> list[ast.Call]:
    return [
        node
        for node in ast.walk(tree or module())
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
    ]


def api_image_name(tree: ast.Module) -> str:
    """The name passed as ``image=`` to ``fastapi_app``'s ``app.function``."""
    [function] = [
        node
        for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name == "fastapi_app"
    ]
    images = [
        keyword.value
        for decorator in function.decorator_list
        if isinstance(decorator, ast.Call)
        and isinstance(decorator.func, ast.Attribute)
        and decorator.func.attr == "function"
        for keyword in decorator.keywords
        if keyword.arg == "image"
    ]
    assert len(images) == 1, "fastapi_app must name its image"
    assert isinstance(
        images[0], ast.Name
    ), "fastapi_app's image must be a name"
    return images[0].id


def image_chain(tree: ast.Module) -> tuple[ast.expr, list[ast.Call]]:
    """The API image's root and its build steps, in order."""
    name = api_image_name(tree)
    assignments = [
        node
        for node in ast.walk(tree)
        if isinstance(node, (ast.Assign, ast.AnnAssign, ast.AugAssign))
        and any(
            isinstance(target, ast.Name) and target.id == name
            for target in (
                node.targets if isinstance(node, ast.Assign) else [node.target]
            )
        )
    ]
    assert len(assignments) == 1, f"{name} must be assigned exactly once"
    assert isinstance(assignments[0], ast.Assign)
    node = assignments[0].value
    steps = []
    while (
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr != "debian_slim"
    ):
        steps.append(node)
        node = node.func.value
    return node, steps[::-1]


def test_api_image_is_debian_slim_plus_the_lock():
    root, steps = image_chain(module())
    assert (
        isinstance(root, ast.Call)
        and ast.unparse(root.func) == "modal.Image.debian_slim"
    ), f"the API image must start from modal.Image.debian_slim: {ast.unparse(root)}"
    names = [step.func.attr for step in steps]
    assert set(names) <= IMAGE_STEPS, set(names) - IMAGE_STEPS
    syncs = [step for step in steps if step.func.attr == "uv_sync"]
    assert len(syncs) == 1, "the API image must install uv.lock with uv_sync"
    [sync] = syncs
    assert not sync.args, "uv_sync must use the repository root"
    options = {keyword.arg for keyword in sync.keywords}
    assert options == {"uv_version"}, (
        "uv_sync takes only a pinned uv_version (without it, Modal copies "
        f"uv:latest): {options}"
    )
    [uv_version] = sync.keywords
    assert isinstance(uv_version.value, ast.Constant) and re.fullmatch(
        r"\d+\.\d+\.\d+", str(uv_version.value.value)
    ), f"uv_version must name a release: {ast.unparse(uv_version.value)}"
    for step in steps:
        if step.func.attr != "env":
            continue
        [variables] = step.args
        assert isinstance(variables, ast.Dict), "env takes a literal dict"
        names = [ast.literal_eval(key) for key in variables.keys]
        assert not [n for n in names if n.startswith("UV_")], names


def test_every_function_with_an_image_uses_the_api_image():
    tree = module()
    name = api_image_name(tree)
    for decorator in (
        node for node in ast.walk(tree) if isinstance(node, ast.Call)
    ):
        if not (
            isinstance(decorator.func, ast.Attribute)
            and decorator.func.attr == "function"
        ):
            continue
        for keyword in decorator.keywords:
            if keyword.arg == "image":
                assert ast.unparse(keyword.value) == name


def test_nothing_else_installs_packages():
    others = [c.func.attr for c in image_calls() if c.func.attr in INSTALLERS]
    assert not others, others


def locked_versions() -> dict[str, str]:
    lock = tomllib.loads((ROOT / "uv.lock").read_text())
    return {package["name"]: package["version"] for package in lock["package"]}


def test_lock_pins_what_the_api_imports():
    locked = locked_versions()
    assert REQUIRED <= set(locked), REQUIRED - set(locked)
