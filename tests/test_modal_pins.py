"""The image the API runs in must install the versions uv.lock pins.

CI tests the locked environment (``uv sync --locked``), and Modal caches its
image layers, so an image that resolves its own versions deploys an untested
one. modal_app.py therefore builds the API's image with ``Image.uv_sync``,
which runs ``uv sync --frozen`` on this repository's pyproject.toml and
uv.lock, and installs nothing else.

These checks catch mistakes, such as a pasted ``pip_install`` or a second
image; they do not try to stop code written to get around them.

Invariants:
- The image ``fastapi_app`` is decorated with is one module-level name,
  bound once, built from ``modal.Image.debian_slim`` by a chain of calls
  that only sync the lock, set the environment and add local files.
- That chain has exactly one ``uv_sync``, on the repository root, frozen
  (the default), with no extras or groups and with uv pinned to a release
  (``N.N.N``). No ``env`` step sets ``PATH``, ``VIRTUAL_ENV``,
  ``PYTHONHOME`` or a ``UV_`` variable, which could change what the sync
  installs or which interpreter runs.
- Every ``app.function`` or ``app.cls`` that names an image names that one,
  and none takes ``**`` options, which could pass another.
- None of the installer methods below appears in modal_app.py.
- The sync installs what the API imports and leaves out modal. It installs
  the lock's runtime dependencies and its default ``dev`` group, as CI's
  syncs do, and skips the dev extra that CI's test job adds. modal is in
  that extra: the container imports the client Modal mounts at run time
  (from the deploy job's install), with Modal's own copies of its
  dependencies.
"""

import ast
import re
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

# Packages the API imports, and the models' engine, which the image must
# install from uv.lock.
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

# Environment variables that could change what the sync installs or which
# interpreter runs, besides any ``UV_`` variable.
ENVIRONMENT = {"PATH", "VIRTUAL_ENV", "PYTHONHOME"}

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


def bindings(tree: ast.Module, name: str) -> int:
    """How many times modal_app.py binds ``name``: assignments of any form
    (tuple targets, ``for``, ``with``, ``:=``), imports and definitions."""
    count = 0
    for node in ast.walk(tree):
        if isinstance(node, ast.Name) and node.id == name:
            count += isinstance(node.ctx, (ast.Store, ast.Del))
        elif isinstance(node, ast.alias):
            count += (node.asname or node.name.split(".")[0]) == name
        elif isinstance(
            node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)
        ):
            count += node.name == name
    return count


def image_chain(tree: ast.Module) -> tuple[ast.expr, list[ast.Call]]:
    """The API image's root and its build steps, in order."""
    name = api_image_name(tree)
    assert bindings(tree, name) == 1, f"{name} must be bound exactly once"
    [assignment] = [
        node
        for node in tree.body
        if isinstance(node, ast.Assign)
        and [ast.unparse(target) for target in node.targets] == [name]
    ]
    node = assignment.value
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
        assert not [
            n for n in names if n.startswith("UV_") or n in ENVIRONMENT
        ], names


def test_every_function_with_an_image_uses_the_api_image():
    tree = module()
    name = api_image_name(tree)
    for decorator in (
        node for node in ast.walk(tree) if isinstance(node, ast.Call)
    ):
        if not (
            isinstance(decorator.func, ast.Attribute)
            and decorator.func.attr in ("function", "cls")
        ):
            continue
        for keyword in decorator.keywords:
            assert (
                keyword.arg is not None
            ), f"{ast.unparse(decorator)}: ** options could pass an image"
            if keyword.arg == "image":
                assert ast.unparse(keyword.value) == name


def test_nothing_else_installs_packages():
    others = [c.func.attr for c in image_calls() if c.func.attr in INSTALLERS]
    assert not others, others


def image_packages() -> set[str]:
    """The packages ``uv sync`` installs from uv.lock with no extras: the
    project's dependencies and its ``dev`` group, with everything they need
    (following extras, ignoring markers, so it can only overcount)."""
    lock = tomllib.loads((ROOT / "uv.lock").read_text())
    packages = {package["name"]: package for package in lock["package"]}
    [project] = [
        package
        for package in lock["package"]
        if package.get("source", {}).get("editable") == "."
    ]
    todo = project.get("dependencies", []) + project.get(
        "dev-dependencies", {}
    ).get("dev", [])
    seen = set()
    while todo:
        dependency = todo.pop()
        package = packages[dependency["name"]]
        for extra in dependency.get("extra", []):
            todo += package.get("optional-dependencies", {}).get(extra, [])
        if dependency["name"] not in seen:
            seen.add(dependency["name"])
            todo += package.get("dependencies", [])
    return seen


def test_image_installs_what_the_api_imports_and_not_modal():
    installed = image_packages()
    assert REQUIRED <= installed, REQUIRED - installed
    assert "modal" not in installed, (
        "modal is in the image's sync; keep it in the dev extra so the "
        "container uses the client Modal mounts, with Modal's dependencies"
    )
