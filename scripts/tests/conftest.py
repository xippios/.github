"""Make scripts/ importable, and isolate the tests from CI's runner and git from the user's
configuration."""

import os
import sys
from collections.abc import Iterator
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


@pytest.fixture(scope="session", autouse=True)
def no_runner() -> Iterator[None]:
    """No `GITHUB_*` and no `RUNNER_*` variable of CI's runner reaches a test. A script that read
    one passed its test on a machine without a runner and failed it on CI (step 2 of .github 0.7.1,
    #208). A test that needs one sets it. The fixture is the session's, since a fixture of a module
    runs before every fixture of a single test."""
    with pytest.MonkeyPatch.context() as patch:
        for name in list(os.environ):
            if name.startswith(("GITHUB_", "RUNNER_")):
                patch.delenv(name)
        yield


@pytest.fixture(autouse=True)
def isolated_git(monkeypatch: pytest.MonkeyPatch) -> None:
    """Every git call in a test ignores the user's git setup."""
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", os.devnull)
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    # git's default excludes file lives under XDG_CONFIG_HOME; a user's could hide test files.
    monkeypatch.setenv("XDG_CONFIG_HOME", os.devnull)
    monkeypatch.setenv("GIT_AUTHOR_NAME", "test")
    monkeypatch.setenv("GIT_AUTHOR_EMAIL", "test@example.invalid")
    monkeypatch.setenv("GIT_COMMITTER_NAME", "test")
    monkeypatch.setenv("GIT_COMMITTER_EMAIL", "test@example.invalid")
    # The caller's read token (.github#62), the workflow's and the review's keys, which the script
    # replaces by their value in its texts (.github#257): a test that wants one sets it.
    for name in ("DOCUMENTS_READ_TOKEN", "GH_TOKEN", "ANTHROPIC_API_KEY"):
        monkeypatch.delenv(name, raising=False)


@pytest.fixture(autouse=True)
def waits(monkeypatch: pytest.MonkeyPatch) -> list[float]:
    """The seconds the review waits before it tries a request again (.github#158), and those the
    gate of the range waits before it asks again for a pushed commit's pull requests, a fraction
    of a second where a test shortens them (.github#179), recorded in place of the sleep, so no
    test run in this process sleeps; a test that reads them asks for this fixture."""
    import conventions

    seen: list[float] = []
    monkeypatch.setattr(conventions, "wait", seen.append, raising=False)
    return seen
