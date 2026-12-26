"""No `GITHUB_*` and no `RUNNER_*` variable of CI's runner reaches a test (step 2 of .github 0.7.1,
#208).

The scripts read some of the variables that a runner sets for a job. A test that sets none of them
passed on a machine without a runner and failed on CI, so a fixture of `conftest.py` removes them
all by the two prefixes, and a test that needs one sets it.

The first test below holds that on CI, where a real runner sets them. The second runs the first
again, in a process of pytest whose environment has a runner's variables, and so holds it on a
machine without one. The names are those of GitHub's reference,
https://docs.github.com/en/actions/reference/workflows-and-actions/variables, and two that it does
not list. The one value they all have is written by hand, since the fixture goes by the name
alone."""

import os
import subprocess
import sys
from pathlib import Path

import pytest

RUNNER = """
GITHUB_ACTION GITHUB_ACTION_PATH GITHUB_ACTION_REPOSITORY GITHUB_ACTIONS GITHUB_ACTOR
GITHUB_ACTOR_ID GITHUB_API_URL GITHUB_ARTIFACTS GITHUB_ARTIFACTS_LIST GITHUB_BASE_REF GITHUB_ENV
GITHUB_EVENT_NAME GITHUB_EVENT_PATH GITHUB_GRAPHQL_URL GITHUB_HEAD_REF GITHUB_JOB GITHUB_OUTPUT
GITHUB_PATH GITHUB_REF GITHUB_REF_NAME GITHUB_REF_PROTECTED GITHUB_REF_TYPE GITHUB_REPOSITORY
GITHUB_REPOSITORY_ID GITHUB_REPOSITORY_OWNER GITHUB_REPOSITORY_OWNER_ID GITHUB_RETENTION_DAYS
GITHUB_RUN_ATTEMPT GITHUB_RUN_ID GITHUB_RUN_NUMBER GITHUB_SERVER_URL GITHUB_SHA GITHUB_STEP_SUMMARY
GITHUB_TRIGGERING_ACTOR GITHUB_WORKFLOW GITHUB_WORKFLOW_REF GITHUB_WORKFLOW_SHA GITHUB_WORKSPACE
RUNNER_ARCH RUNNER_DEBUG RUNNER_ENVIRONMENT RUNNER_NAME RUNNER_OS RUNNER_TEMP RUNNER_TOOL_CACHE
"""
# One name of each prefix that the reference does not list, so a fixture that removes the listed
# names, and not every name of the two prefixes, fails the test.
UNLISTED = ("GITHUB_STATE", "RUNNER_TRACKING_ID")


def of_a_runner() -> list[str]:
    """The variables in the environment of this process that a runner sets, by their names."""
    return sorted(name for name in os.environ if name.startswith(("GITHUB_", "RUNNER_")))


@pytest.fixture(scope="module")
def seen_by_the_module() -> list[str]:
    """What a fixture of a module finds, which pytest runs before every fixture of a single test."""
    return of_a_runner()


def test_neither_a_test_nor_a_fixture_of_a_module_sees_a_variable_of_a_runner(
    seen_by_the_module: list[str],
) -> None:
    assert seen_by_the_module == []
    assert of_a_runner() == []


def test_that_holds_where_every_variable_of_a_runner_is_set(tmp_path: Path) -> None:
    name = test_neither_a_test_nor_a_fixture_of_a_module_sees_a_variable_of_a_runner.__name__
    done = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", f"{__file__}::{name}"],
        cwd=tmp_path,
        env=os.environ | dict.fromkeys([*RUNNER.split(), *UNLISTED], "1"),
        capture_output=True,
        text=True,
        check=False,
    )
    assert done.returncode == 0, done.stdout + done.stderr
