"""pytest looks for tests in a checkout of MITA and nowhere else.

On 2026-12-23 a shell on the owner's Mac turned the name of a test into ``/``.
pytest walked the whole disk for seven minutes, imported test files it found
inside another program and left compiled files there, which broke that
program's signature. A setting in ``pytest.ini`` cannot prevent this: pytest
reads the ini file next to the path it is given, and next to ``/`` there is
none. So this file is a pytest plugin that lives in the project's own virtual
environments, where every pytest of that Python loads it whatever it is told:

    .venv-api/bin/python scripts/dev/project_tests_only.py
    .venv-mcp/bin/python scripts/dev/project_tests_only.py

Once per environment, again after making a new one. It refuses a run that is
given a path outside a checkout, or is started outside one without a path,
before the first folder is read, and never follows a link out of a checkout.
It writes to that virtual environment only and refuses any other Python;
``pip uninstall mita-project-tests-only`` takes it out.
"""

from __future__ import annotations

import os
import sys
import sysconfig
from pathlib import Path
from typing import Iterable, List, Optional

import pytest

NAME = "mita_project_tests_only"
VERSION = "1"
# What tells a checkout of MITA, of any branch, from another folder.
MARK = Path("app", "main.py")

REFUSED = (
    "tests are only looked for in a checkout of MITA, and {paths} is outside "
    "one, so nothing was read. A path inside a variable may have been cut by "
    'the shell: in zsh "$F[10]" is one letter of F, "${{F}}[10]" is the test.'
)


def checkout_of(path: Path) -> Optional[Path]:
    """The checkout of MITA the path really lies in; None outside of one."""
    path = path.resolve()
    for folder in (path, *path.parents):
        if (folder / MARK).is_file():
            return folder
    return None


def outside(arguments: Iterable[str], started_in: Path) -> List[Path]:
    """Which of pytest's arguments (``path::test[case]``) leave the checkouts.
    One that does not exist is pytest's own mistake to report."""
    paths = [started_in / str(a).partition("[")[0].split("::")[0] for a in arguments]
    return [p.resolve() for p in paths if p.exists() and checkout_of(p) is None]


@pytest.hookimpl(tryfirst=True)
def pytest_collection(session) -> None:
    config = session.config
    found = outside(config.args, config.invocation_params.dir)
    if found:
        paths = ", ".join(str(path) for path in found)
        raise pytest.UsageError(REFUSED.format(paths=paths))


@pytest.hookimpl(tryfirst=True)
def pytest_ignore_collect(collection_path: Path) -> Optional[bool]:
    return True if checkout_of(collection_path) is None else None


def reminder(config) -> Optional[str]:
    """A line above the tests' output while this environment lacks the plugin
    (the conftest files use it as ``pytest_report_header``)."""
    if os.environ.get("CI") or config.pluginmanager.has_plugin(NAME):
        return None
    return (
        "this Python may look for tests outside MITA: run "
        "scripts/dev/project_tests_only.py with it once"
    )


def install(packages: Path) -> None:
    """Puts this file among an environment's packages, with the entry point
    pytest loads its plugins by."""
    files = {
        f"{NAME}.py": Path(__file__).read_text(encoding="utf-8"),
        f"{NAME}-{VERSION}.dist-info/METADATA": (
            f"Metadata-Version: 2.1\nName: {NAME.replace('_', '-')}\n"
            f"Version: {VERSION}\n"
        ),
        f"{NAME}-{VERSION}.dist-info/entry_points.txt": (
            f"[pytest11]\n{NAME} = {NAME}\n"
        ),
        f"{NAME}-{VERSION}.dist-info/INSTALLER": "project_tests_only\n",
    }
    record = f"{NAME}-{VERSION}.dist-info/RECORD"
    files[record] = "".join(f"{name},,\n" for name in (*files, record))
    for name, text in files.items():
        (packages / name).parent.mkdir(exist_ok=True)
        (packages / name).write_text(text, encoding="utf-8")


if __name__ == "__main__":
    if sys.prefix == sys.base_prefix:
        sys.exit("run it with the Python of one of the project's virtual environments")
    install(Path(sysconfig.get_path("purelib")))
    print(f"every pytest of {sys.prefix} now stays inside a checkout of MITA")
