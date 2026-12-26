"""pytest never leaves the project (owner brief 2026-12-23, item 3).

A shell turned the name of a test into ``/``: pytest walked the owner's disk
and left files inside another program. Here the "disk" is a temporary folder
with such a program and a checkout of MITA on it, and pytest is a real one in
a process of its own. The real ``/`` is never given to a pytest here: should
the plugin fail, the test would do what it is meant to prevent.
"""

import os
import subprocess
import sys
from pathlib import Path

import pytest

from scripts.dev.project_tests_only import NAME, checkout_of, install, outside

REPOSITORY = Path(__file__).resolve().parents[2]
TEST = "def test_one():\n    pass\n"


@pytest.fixture
def disk(tmp_path):
    """A disk with a program that ships a test file, and MITA."""
    for name in ("Applications/Chat.app/plugin", "Users/me/mita/app/tests"):
        (tmp_path / "disk" / name).mkdir(parents=True)
    root = tmp_path / "disk"
    (root / "Applications/Chat.app/plugin/test_theirs.py").write_text(TEST)
    mita = root / "Users/me/mita"
    (mita / "app/main.py").touch()
    (mita / "app/tests/test_ours.py").write_text(TEST)
    (mita / "tests_mcp").mkdir()
    (mita / "tests_mcp/pytest.ini").write_text("[pytest]\n")
    (tmp_path / "packages").mkdir()
    return root


def run(disk, *arguments, started_in, protected=True):
    """pytest as somebody types it, in an environment with or without the
    plugin; what it leaves on the disk outside MITA."""
    packages = disk.parent / "packages"
    if protected:
        install(packages)
    else:  # also when the environment these tests run in has it
        arguments = ("-p", f"no:{NAME}", *arguments)
    env = {k: v for k, v in os.environ.items() if not k.startswith(("PYTEST", "COV"))}
    env.pop("CI", None)
    env.update(PYTHONPATH=str(packages), PYTHONDONTWRITEBYTECODE="")
    done = subprocess.run(
        [sys.executable, "-m", "pytest", "-p", "no:cacheprovider", *arguments],
        cwd=started_in,
        env=env,
        capture_output=True,
        text=True,
        timeout=120,
    )
    left = [p for p in (disk / "Applications").rglob("*") if p.suffix == ".pyc"]
    return done.returncode, done.stdout + done.stderr, left


def test_without_it_a_whole_disk_is_read_and_written_to(disk):
    """What happened, on a small disk."""
    code, said, left = run(
        disk, str(disk), started_in=disk / "Users/me/mita", protected=False
    )
    assert code == 0 and "2 passed" in said
    assert len(left) == 1


@pytest.mark.parametrize(
    "arguments, started_in",
    [
        (["{disk}"], "Users/me/mita"),  # the incident
        (["-c", "tests_mcp/pytest.ini", "{disk}"], "Users/me/mita"),
        (["app/tests", "{disk}/Applications"], "Users/me/mita"),
        (["../../.."], "Users/me/mita"),
        ([], "."),  # no path: pytest takes the folder it is started in
        ([], "Users/me"),
        (["{disk}/Applications/Chat.app/plugin/test_theirs.py::test_one"], "."),
    ],
)
def test_a_run_that_leaves_the_project_is_refused(disk, arguments, started_in):
    given = [a.format(disk=disk) for a in arguments]
    code, said, left = run(disk, *given, started_in=disk / started_in)
    assert code == pytest.ExitCode.USAGE_ERROR, said
    assert "outside" in said and "nothing was read" in said
    assert "passed" not in said and "collected" not in said
    assert left == []


@pytest.mark.parametrize(
    "arguments, started_in",
    [
        ([], "Users/me/mita"),
        (["app/tests/test_ours.py::test_one"], "Users/me/mita"),
        (["{disk}/Users/me/mita/app"], "."),  # from anywhere, by its full path
    ],
)
def test_the_projects_tests_run_as_before(disk, arguments, started_in):
    given = [a.format(disk=disk) for a in arguments]
    code, said, left = run(disk, *given, started_in=disk / started_in)
    assert code == 0 and "1 passed" in said, said
    assert left == []


def test_a_link_out_of_the_project_is_not_followed(disk):
    mita = disk / "Users/me/mita"
    (mita / "app/tests/more").symlink_to(disk / "Applications")
    code, said, left = run(disk, "--fixtures", "app", started_in=mita)
    assert code == 0, said
    code, said, left = run(disk, "app", started_in=mita)
    assert code == 0 and "1 passed" in said, said
    assert left == []


def test_an_environment_without_it_says_so(disk):
    mita = disk / "Users/me/mita"
    (mita / "app/tests/conftest.py").write_text(
        "import sys\n"
        f"sys.path.insert(0, {str(REPOSITORY)!r})\n"
        "from scripts.dev.project_tests_only import reminder\n"
        "pytest_report_header = reminder\n"
    )
    arguments = ["app/tests/test_ours.py"]
    for protected in (False, True):
        _code, said, _left = run(disk, *arguments, started_in=mita, protected=protected)
        assert "1 passed" in said
        assert ("may look for tests outside MITA" in said) is not protected


def test_the_root_of_the_disk_is_outside():
    assert outside(["/"], REPOSITORY) == [Path("/")]
    assert outside(["/::test_one", "/[10]"], REPOSITORY) == [Path("/")] * 2
    assert outside([str(Path.home())], REPOSITORY) == [Path.home().resolve()]
    here = ["app/tests", "tests_mcp/test_x.py::test_y[a/b]", str(REPOSITORY)]
    assert outside(here, REPOSITORY) == []
    assert checkout_of(Path(__file__)) == REPOSITORY


def test_it_is_put_into_virtual_environments_only(tmp_path):
    """Never into the system's Python, nor into one of the user's own."""
    script = REPOSITORY / "scripts/dev/project_tests_only.py"

    def put(prefix):
        probe = (
            f"import runpy, sys, sysconfig; sys.prefix = {prefix}; "
            f"sysconfig.get_path = lambda *a, **k: {str(tmp_path)!r}; "
            f"runpy.run_path({str(script)!r}, run_name='__main__')"
        )
        return subprocess.run(
            [sys.executable, "-c", probe], capture_output=True, text=True, timeout=60
        )

    refused = put("sys.base_prefix")
    assert refused.returncode == 1 and "virtual environments" in refused.stderr
    assert not list(tmp_path.iterdir())
    done = put("'/somewhere/.venv'")
    assert done.returncode == 0, done.stderr
    assert len(list(tmp_path.iterdir())) == 2
