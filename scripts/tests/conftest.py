"""Make scripts/ importable and isolate git from the user's configuration."""

import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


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
    monkeypatch.delenv("GITHUB_OUTPUT", raising=False)
    monkeypatch.delenv("GITHUB_STEP_SUMMARY", raising=False)
    # The event of the job (step 6 of .github 0.6.0): a test that plays one sets it.
    monkeypatch.delenv("GITHUB_EVENT_PATH", raising=False)
    # The run of the job, whose link the check's comment names (step 7 of .github 0.6.0): CI's
    # own run would reach the script under test, so a test that wants a link sets them.
    monkeypatch.delenv("GITHUB_RUN_ID", raising=False)
    monkeypatch.delenv("GITHUB_RUN_ATTEMPT", raising=False)
    # The caller's read token (.github#62): a test that wants one sets it.
    monkeypatch.delenv("DOCUMENTS_READ_TOKEN", raising=False)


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
