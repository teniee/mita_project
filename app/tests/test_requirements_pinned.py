"""What CI audits and tests is what a build installs: every package is pinned.

``requirements.txt`` names the packages MITA uses and the ones they bring in.
A package missing from it would be installed at whatever version is newest on
the day of the build: never audited, never tested. ``greenlet`` showed why it
matters: SQLAlchemy asks for it only below Python 3.13, so on 3.13 the async
engine was missing without a word about it in the file.
"""

import re
from importlib.metadata import PackageNotFoundError, distribution
from pathlib import Path

import pytest
from packaging.requirements import Requirement
from packaging.utils import canonicalize_name

REPOSITORY = Path(__file__).resolve().parents[2]
REQUIREMENTS = REPOSITORY / "requirements.txt"


def _lines() -> list:
    out = []
    for raw in REQUIREMENTS.read_text().splitlines():
        line = re.split(r"(?:^|\s)#", raw)[0].strip()
        if line:
            out.append(Requirement(line))
    return out


def _for_this_python() -> list:
    return [r for r in _lines() if r.marker is None or r.marker.evaluate()]


def test_every_line_is_an_exact_version():
    loose = [
        str(r)
        for r in _lines()
        if len(r.specifier) != 1 or next(iter(r.specifier)).operator != "=="
    ]
    assert not loose, f"not pinned to one version: {loose}"


def test_a_package_has_one_version():
    versions: dict = {}
    for r in _for_this_python():
        versions.setdefault(canonicalize_name(r.name), set()).add(str(r.specifier))
    twice = {name: v for name, v in versions.items() if len(v) > 1}
    assert not twice


def test_everything_that_gets_installed_is_named():
    """Walks from the named packages through what each of them requires."""
    pinned = {canonicalize_name(r.name) for r in _for_this_python()}
    todo = [
        (canonicalize_name(r.name), frozenset(r.extras)) for r in _for_this_python()
    ]
    seen, missing = set(), {}
    while todo:
        name, extras = todo.pop()
        if (name, extras) in seen:
            continue
        seen.add((name, extras))
        for text in distribution(name).requires or []:
            needed = Requirement(text)
            if needed.marker is not None and not any(
                needed.marker.evaluate({"extra": extra}) for extra in extras | {""}
            ):
                continue
            child = canonicalize_name(needed.name)
            if child not in pinned:
                missing.setdefault(child, set()).add(name)
                continue
            todo.append((child, frozenset(needed.extras)))
    assert not missing, f"installed but not pinned (package: needed by): {missing}"


def test_the_tests_run_on_the_pinned_versions():
    """Otherwise a green run says nothing about what is deployed."""
    other = {}
    for r in _for_this_python():
        try:
            installed = distribution(r.name).version
        except PackageNotFoundError:
            # no version to compare: `contains` would refuse the word itself
            other[r.name] = f"missing instead of {r.specifier}"
            continue
        if not r.specifier.contains(installed, prereleases=True):
            other[r.name] = f"{installed} instead of {r.specifier}"
    if other:
        pytest.fail(
            f"run `pip install -r requirements-dev.txt`; this environment has {other}"
        )


def test_every_build_uses_the_python_ci_tests():
    """``runtime.txt`` is what Railpack reads, the Dockerfile names its own."""
    runtime = (REPOSITORY / "runtime.txt").read_text().strip()
    python = re.fullmatch(r"python-(3\.\d+)", runtime).group(1)
    docker = (REPOSITORY / "Dockerfile").read_text()
    assert set(re.findall(r"FROM python:([0-9.]+)", docker)) == {python}
    workflow = (REPOSITORY / ".github/workflows/main-ci.yml").read_text()
    assert set(re.findall(r'python-version: "([0-9.]+)"', workflow)) == {python}
