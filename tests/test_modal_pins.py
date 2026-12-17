"""The image the API runs in must install the versions uv.lock pins.

CI tests the locked environment (``uv sync --locked``), and Modal caches its
image layers, so an image that resolves its own versions deploys an untested
one. modal_app.py therefore builds the API's image with ``Image.uv_sync``,
which runs ``uv sync --frozen`` on this repository's pyproject.toml and
uv.lock. Its only other install is Debian's ca-certificates package, which
the first step asks APT to upgrade.

These checks catch mistakes, such as a pasted ``pip_install`` or a second
image; they do not try to stop code written to get around them.

Invariants:
- ``fastapi_app`` is defined once. The image it is decorated with is one
  module-level name, bound once (in the module's scope, or by a function
  that declares it ``global``), built from ``modal.Image.debian_slim`` for
  the image's Python by a chain of calls that only upgrade the CA store,
  sync the lock, set the environment and add local files.
- The chain's first step, and modal_app.py's only ``apt_install``, is
  ``apt_install("ca-certificates")``, which upgrades the system CA store
  before ``uv_sync`` downloads the dependencies; APT itself fetches its
  indexes and the package first (see modal_app.py's docstring).
- That chain has exactly one ``uv_sync``, on the repository root, frozen
  (the default), with no extras or groups and with uv pinned to a release
  (``N.N.N``) at or after ``UV_WITHOUT_EMSIGN``, the first release whose
  bundled roots leave out "emSign ECC Root CA - G3". No ``env`` step sets
  ``PATH``, ``VIRTUAL_ENV``, ``PYTHONHOME`` or a ``UV_`` variable, which
  could change what the sync installs or which interpreter runs.
- Every ``.function`` or ``.cls`` call that the module's scope evaluates,
  or that is made on a ``modal.App`` or a name for one, is at the top
  level, and if it names an image it names that one. None takes ``**``
  options, which could pass another image, or a ``name=`` other than a
  literal that isn't ``"fastapi_app"``, which could register another
  function in its place. The app sets no default image.
- None of the installer methods below appears in modal_app.py.
- The sync installs what the API imports and leaves out modal, on the
  image's platform (CPython 3.13 on x86-64 Linux); a lock marker the test
  can't evaluate there fails it. It installs the lock's runtime
  dependencies and its default ``dev`` group, as CI's syncs do, and skips
  the dev extra that CI's test job adds. modal is in
  that extra: the container imports the client Modal mounts at run time
  (from the deploy job's install). That client imports the packages the
  image also installs, such as certifi and typing-extensions, from the
  image, and the rest from Modal's own copies.
"""

import ast
import re
import tomllib
from pathlib import Path

from packaging.markers import Marker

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
    "dockerfile_commands",
    "run_function",
}

# Environment variables that could change what the sync installs or which
# interpreter runs, besides any ``UV_`` variable.
ENVIRONMENT = {"PATH", "VIRTUAL_ENV", "PYTHONHOME"}

# The first uv release whose bundled roots leave out "emSign ECC Root CA -
# G3": uv's Cargo.lock locks webpki-root-certs 1.0.9 at 0.13.3 and 1.0.10,
# which dropped the root, at 0.13.4.
UV_WITHOUT_EMSIGN = (0, 13, 4)


def is_ca_store_upgrade(call: ast.Call) -> bool:
    """Whether ``call`` is ``.apt_install("ca-certificates")`` and nothing
    more: the API image's first step, and modal_app.py's only apt_install."""
    arguments = [ast.unparse(argument) for argument in call.args]
    return (
        call.func.attr == "apt_install"
        and arguments == ["'ca-certificates'"]
        and not call.keywords
    )


# The only steps the API's image may take after ``debian_slim``.
IMAGE_STEPS = {
    "apt_install",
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
    functions = [
        node
        for node in tree.body
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
        and node.name == "fastapi_app"
    ]
    assert (
        len(functions) == 1 and bindings(tree, "fastapi_app") == 1
    ), "modal_app.py must define fastapi_app once, at the top level"
    [function] = functions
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


SCOPES = (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Lambda)


def evaluated_outside(node: ast.AST) -> list[ast.AST]:
    """The parts of a function, class or lambda that Python evaluates in
    the enclosing scope: decorators, bases and keywords, defaults, and
    (before Python 3.14) annotations."""
    parts = [
        *getattr(node, "decorator_list", []),
        *getattr(node, "bases", []),
        *getattr(node, "keywords", []),
    ]
    if not isinstance(node, ast.ClassDef):
        arguments = node.args
        parts += arguments.defaults
        parts += [default for default in arguments.kw_defaults if default]
        if not isinstance(node, ast.Lambda):
            every = [
                *arguments.posonlyargs,
                *arguments.args,
                *arguments.kwonlyargs,
                arguments.vararg,
                arguments.kwarg,
            ]
            parts += [a.annotation for a in every if a and a.annotation]
            parts += [node.returns] if node.returns else []
    return parts


def scope(root: ast.AST) -> tuple[list[ast.AST], list[ast.AST]]:
    """The nodes Python evaluates in ``root``'s own scope (the module, or a
    function's or class's body), and the functions and classes nested in
    it, whose bodies are scopes of their own. A comprehension's loop
    variables are its own, so they are left out."""
    nodes, nested = [], []

    def visit(node: ast.AST) -> None:
        nodes.append(node)
        if isinstance(node, SCOPES):
            nested.append(node)
            for part in evaluated_outside(node):
                visit(part)
        elif isinstance(node, ast.comprehension):
            for child in (node.iter, *node.ifs):
                visit(child)
        else:
            for child in ast.iter_child_nodes(node):
                visit(child)

    body = root.body if isinstance(root, SCOPES) else [root]
    for child in [body] if isinstance(body, ast.expr) else body:
        visit(child)
    return nodes, nested


def binds(node: ast.AST, name: str) -> bool:
    if isinstance(node, ast.Name):
        return node.id == name and not isinstance(node.ctx, ast.Load)
    if isinstance(node, ast.alias):
        return (node.asname or node.name.split(".")[0]) == name
    if isinstance(node, (ast.MatchAs, ast.MatchStar, ast.ExceptHandler)):
        return node.name == name
    if isinstance(node, ast.MatchMapping):
        return node.rest == name
    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
        return node.name == name
    return False


def bindings(tree: ast.Module, name: str) -> int:
    """How many times modal_app.py binds the module-level ``name``:
    assignments of any form (tuple targets, ``for``, ``with``, ``:=``,
    ``except ... as``, ``match`` captures, ``del``), imports and
    definitions, in the module's scope or in a function or class that
    declares ``global name``. Names local to a function, class, lambda or
    comprehension don't count."""
    count, todo = 0, [tree]
    while todo:
        root = todo.pop()
        nodes, nested = scope(root)
        if root is tree or any(
            isinstance(node, ast.Global) and name in node.names
            for node in nodes
        ):
            count += sum(binds(node, name) for node in nodes)
        todo += [node for node in nested if not isinstance(node, ast.Lambda)]
    return count


def image_chain(tree: ast.Module) -> tuple[ast.expr, list[ast.Call]]:
    """The API image's root and its build steps, in order."""
    name = api_image_name(tree)
    assert bindings(tree, name) == 1, f"{name} must be bound exactly once"
    assignments = [
        node
        for node in tree.body
        if isinstance(node, ast.Assign)
        and [ast.unparse(target) for target in node.targets] == [name]
        or isinstance(node, ast.AnnAssign)
        and ast.unparse(node.target) == name
        and node.value
    ]
    assert (
        len(assignments) == 1
    ), f"{name} must be assigned once, at the top level"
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
    python = [k.value for k in root.keywords if k.arg == "python_version"]
    assert [ast.unparse(v) for v in python] == [
        repr(IMAGE_PLATFORM["python_version"])
    ], "debian_slim's python_version must match IMAGE_PLATFORM"
    names = [step.func.attr for step in steps]
    assert set(names) <= IMAGE_STEPS, set(names) - IMAGE_STEPS
    syncs = [step for step in steps if step.func.attr == "uv_sync"]
    assert len(syncs) == 1, "the API image must install uv.lock with uv_sync"
    [sync] = syncs
    assert not sync.args, "uv_sync must use the repository root"
    options = {keyword.arg: keyword.value for keyword in sync.keywords}
    assert set(options) - {"frozen"} == {"uv_version"}, (
        "uv_sync takes only a pinned uv_version (without it, Modal copies "
        f"uv:latest): {set(options)}"
    )
    assert (
        ast.unparse(options.get("frozen", ast.Constant(True))) == "True"
    ), "uv_sync must install the lock as it is (frozen)"
    uv_version = options["uv_version"]
    assert isinstance(uv_version, ast.Constant) and re.fullmatch(
        r"\d+\.\d+\.\d+", str(uv_version.value)
    ), f"uv_version must name a release: {ast.unparse(uv_version)}"
    release = tuple(int(part) for part in uv_version.value.split("."))
    assert release >= UV_WITHOUT_EMSIGN, (
        f"uv {uv_version.value} bundles roots that trust the compromised "
        "emSign ECC Root CA - G3"
    )
    assert steps and is_ca_store_upgrade(steps[0]), (
        'the API image must start with apt_install("ca-certificates"), '
        "so the CA store is upgraded before uv_sync downloads dependencies"
    )
    for step in steps:
        if step.func.attr != "env":
            continue
        [variables] = step.args
        assert isinstance(variables, ast.Dict), "env takes a literal dict"
        names = [ast.literal_eval(key) for key in variables.keys]
        assert not [
            n for n in names if n.startswith("UV_") or n in ENVIRONMENT
        ], names


def is_app(node: ast.AST, apps: set[str]) -> bool:
    return (
        isinstance(node, ast.Call)
        and ast.unparse(node.func) == "modal.App"
        or isinstance(node, ast.Name)
        and node.id in apps
    )


def app_names(tree: ast.Module) -> set[str]:
    """The names the module's scope assigns a ``modal.App``, or another
    such name."""
    assignments = [
        (node.targets if isinstance(node, ast.Assign) else [node.target], node)
        for node in scope(tree)[0]
        if isinstance(node, (ast.Assign, ast.AnnAssign)) and node.value
    ]
    apps: set[str] = set()
    while True:
        more = {
            target.id
            for targets, node in assignments
            if is_app(node.value, apps)
            for target in targets
            if isinstance(target, ast.Name)
        }
        if more <= apps:
            return apps
        apps |= more


def registrations(tree: ast.Module) -> list[tuple[ast.Call, bool]]:
    """``.function`` and ``.cls`` calls that may register a function on the
    app, each with whether the module's scope evaluates it: every one it
    does, and any other on a ``modal.App`` or a name for one."""
    apps = app_names(tree)
    in_module = {id(node) for node in scope(tree)[0]}
    return [
        (node, id(node) in in_module)
        for node in ast.walk(tree)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr in ("function", "cls")
        and (id(node) in in_module or is_app(node.func.value, apps))
    ]


def test_every_function_with_an_image_uses_the_api_image():
    tree = module()
    name = api_image_name(tree)
    apps = app_names(tree)
    for call, at_top_level in registrations(tree):
        assert at_top_level, (
            f"{ast.unparse(call)}: register Modal functions at the top "
            "level, where image names the API image"
        )
        for keyword in call.keywords:
            assert (
                keyword.arg is not None
            ), f"{ast.unparse(call)}: ** options could pass an image"
            if keyword.arg == "name":
                assert (
                    isinstance(keyword.value, ast.Constant)
                    and isinstance(keyword.value.value, str)
                    and keyword.value.value != "fastapi_app"
                ), (
                    f"{ast.unparse(call)}: name= could register another "
                    "function as fastapi_app"
                )
            if keyword.arg == "image":
                assert (
                    ast.unparse(keyword.value) == name
                ), f"{ast.unparse(call)}: must use the API image, {name}"
    called = {
        id(node.func) for node in ast.walk(tree) if isinstance(node, ast.Call)
    }
    for node in ast.walk(tree):
        if (
            isinstance(node, ast.Call)
            and ast.unparse(node.func) == "modal.App"
        ):
            # A default image would apply to functions that name none.
            assert all(
                keyword.arg not in (None, "image") for keyword in node.keywords
            ), f"{ast.unparse(node)}: the app must not set a default image"
        if isinstance(node, ast.Attribute) and is_app(node.value, apps):
            assert not (
                node.attr == "image" and not isinstance(node.ctx, ast.Load)
            ), f"{ast.unparse(node)}: the app must not set a default image"
            assert (
                node.attr not in ("function", "cls") or id(node) in called
            ), (
                f"{ast.unparse(node)}: call it where it registers a function, "
                "so this test can read its options"
            )


def test_nothing_else_installs_packages():
    others = [c.func.attr for c in image_calls() if c.func.attr in INSTALLERS]
    assert not others, others
    apt = [c for c in image_calls() if c.func.attr == "apt_install"]
    assert len(apt) == 1 and is_ca_store_upgrade(apt[0]), (
        "modal_app.py's only apt_install must be the API image's "
        "ca-certificates upgrade: "
        f"{[ast.unparse(c.func) + '(...)' for c in apt]}"
    )


# The image's platform, for the lock's environment markers: Modal's
# debian_slim with CPython 3.13 on x86-64 Linux. A marker on any other
# variable (the patch version, the kernel, an extra) fails the test, since
# packaging would fill it in from the machine running the test.
IMAGE_PLATFORM = {
    "implementation_name": "cpython",
    "platform_python_implementation": "CPython",
    "os_name": "posix",
    "sys_platform": "linux",
    "platform_system": "Linux",
    "platform_machine": "x86_64",
    "python_version": "3.13",
}


OPERATORS = {"and", "or", "not", "in"}


def on_image(marker: str) -> bool:
    """Whether ``marker`` holds on the image's platform."""
    unquoted = re.sub(r"'[^']*'|\"[^\"]*\"", "", marker)
    variables = set(re.findall(r"[a-z_]+", unquoted)) - OPERATORS
    assert variables <= set(IMAGE_PLATFORM), (
        f"uv.lock has the marker {marker!r}; add "
        f"{sorted(variables - set(IMAGE_PLATFORM))} to IMAGE_PLATFORM"
    )
    return Marker(marker).evaluate(IMAGE_PLATFORM)


def test_the_default_groups_are_just_dev():
    # image_packages() follows the ``dev`` group, uv's default.
    pyproject = tomllib.loads((ROOT / "pyproject.toml").read_text())
    groups = pyproject.get("tool", {}).get("uv", {}).get("default-groups")
    assert groups in (None, ["dev"]), (
        "pyproject.toml sets [tool.uv] default-groups; image_packages() "
        "must follow them"
    )


def image_packages() -> set[str]:
    """The packages ``uv sync`` installs from uv.lock with no extras on the
    image's platform: the project's dependencies and its ``dev`` group,
    with everything they need, following extras and markers."""
    lock = tomllib.loads((ROOT / "uv.lock").read_text())
    names = [package["name"] for package in lock["package"]]
    assert len(names) == len(set(names)), (
        "uv.lock locks a package at two versions; image_packages() would "
        "need to tell them apart"
    )
    packages = {package["name"]: package for package in lock["package"]}
    [project] = [
        package
        for package in lock["package"]
        if package.get("source", {}).get("editable") == "."
    ]
    todo = project.get("dependencies", []) + project.get(
        "dev-dependencies", {}
    ).get("dev", [])
    seen, extras = set(), set()
    while todo:
        dependency = todo.pop()
        if "marker" in dependency and not on_image(dependency["marker"]):
            continue
        name = dependency["name"]
        package = packages[name]
        for extra in dependency.get("extra", []):
            if (name, extra) not in extras:
                extras.add((name, extra))
                todo += package.get("optional-dependencies", {}).get(extra, [])
        if name not in seen:
            seen.add(name)
            todo += package.get("dependencies", [])
    return seen


def test_image_installs_what_the_api_imports_and_not_modal():
    installed = image_packages()
    assert REQUIRED <= installed, REQUIRED - installed
    assert "modal" not in installed, (
        "modal is in the image's sync; keep it in the dev extra so the "
        "container uses the client Modal mounts"
    )
