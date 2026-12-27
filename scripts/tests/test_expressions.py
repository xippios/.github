"""The evaluator of `expressions.py` reads a condition as GitHub does in the subset it knows, and
refuses what it does not know, so a test of a workflow's condition evaluates the condition the
file holds, not a model of it (step 2.1 of .github 0.5.0)."""

import pytest
from expressions import OutsideError, expand, holds, runs

EVENT = {
    "event_name": "pull_request",
    "event": {
        "action": "opened",
        "pull_request": {
            "title": "0.7.4 Release",
            "labels": [{"name": "bug"}, {"name": "Release"}],
        },
    },
}


def context(**variables: str) -> dict:
    return {"github": EVENT, "vars": variables}


@pytest.mark.parametrize(
    ("condition", "expected"),
    [
        ("github.event_name == 'PULL_REQUEST'", True),
        ("github.event_name != 'pull_request'", False),
        ("vars.UNSET == ''", True),
        ("vars.MODE == 'all'", True),
        ("vars.MODE != 'ALL'", False),
        ("contains(github.event.pull_request.labels.*.name, 'release')", True),
        ("contains(github.event.pull_request.labels.*.name, 'feature')", False),
        ('contains(fromJSON(\'["opened", "edited"]\'), github.event.action)', True),
        ("contains(github.event.pull_request.title, 'release')", True),
        ("endsWith(github.event.pull_request.title, ' release')", True),
        ("startsWith(github.event.pull_request.title, 'release: ')", False),
        ("startsWith(github.event.pull_request.title, '0.7')", True),
        ("github.event_name == 'push' || vars.MODE == 'all'", True),
        ("github.event_name == 'push' && vars.MODE == 'all'", False),
        ("(github.event_name == 'push' || vars.MODE == 'all') && vars.UNSET != ''", False),
        ("github.event_name == 'push' || (vars.MODE == 'all' && vars.UNSET == '')", True),
        ("'it''s' == 'IT''S'", True),
        ("fromJSON('false')", False),
        ("fromJSON('[]')", True),
        ("vars.UNSET", False),
        ("fromJSON('true') == true", True),
        ("fromJSON('false') != true", True),
        ("case(vars.MODE == 'all', vars.UNSET, 'x')", False),
        ("case(false, '', vars.MODE == 'all', 'x', '')", True),
        ("case(false, 'x', '')", False),
    ],
)
def test_the_evaluator_reads_the_subset_as_github_does(condition: str, expected: bool) -> None:
    assert holds(condition, context(MODE="All")) is expected


@pytest.mark.parametrize(
    "condition",
    [
        "github.event.number == '7'",
        "!cancelled()",
        "success()",
        "format('{0}', vars.MODE)",
        'vars.MODE == "all"',
        "vars.MODE === 'all'",
        "vars.MODE == 'all' &&",
        "(vars.MODE == 'all'",
        "fromJSON('1') == 'a'",
        "contains(vars.MODE)",
        "github.event.pull_request.labels.*.name.*.x == 'a'",
        "vars.MODE == true",
        "case(vars.MODE, 'x', '')",
        "case(true, 'x')",
        "case(true, 'x', false, 'y')",
    ],
)
def test_the_evaluator_refuses_what_it_does_not_know(condition: str) -> None:
    with pytest.raises(OutsideError):
        holds(condition, context(MODE="all"))


@pytest.mark.parametrize(
    ("condition", "cancelled", "expected"),
    [
        ("!cancelled()", False, True),
        ("!cancelled()", True, False),
        ("cancelled()", True, True),
        ("!vars.UNSET", False, True),
        ("!vars.MODE", False, False),
        ("!(vars.MODE == 'all')", False, False),
        ("!vars.UNSET == fromJSON('true')", False, True),
        ("vars.MODE == 'all' && !cancelled()", False, True),
        ("vars.MODE == 'all' && !cancelled()", True, False),
        ("vars.MODE != 'all' || !cancelled() && vars.UNSET == ''", False, True),
        ("always()", True, True),
        ("always() && vars.MODE == 'all'", False, True),
        ("always() && vars.MODE != 'all'", True, False),
        ("!always()", False, False),
    ],
)
def test_the_evaluator_reads_a_negation_and_whether_the_run_was_cancelled(
    condition: str, cancelled: bool, expected: bool
) -> None:
    """`!` binds tighter than a comparison, as GitHub's does, and `cancelled()` reads the run's
    state that the test gives (step 1 of .github 0.6.0)."""
    assert holds(condition, {**context(MODE="all"), "cancelled()": cancelled}) is expected


@pytest.mark.parametrize(
    "condition",
    ["cancelled", "cancelled(vars.MODE)", "always", "always(vars.MODE)", "!", "vars.MODE !"],
)
def test_the_evaluator_refuses_a_status_function_out_of_its_form(condition: str) -> None:
    with pytest.raises(OutsideError):
        holds(condition, {**context(MODE="all"), "cancelled()": False})


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("${{ vars.MODE }}", "all"),
        ("origin/${{ vars.MODE }}", "origin/all"),
        ("${{ vars.MODE == 'all' }}", "true"),
        ("${{ vars.MODE != 'all' }}", "false"),
        ("${{ vars.UNSET || fromJSON('null') }}", ""),
        ("${{ vars.UNSET || vars.MODE }}", "all"),
        ("${{ fromJSON('7') }}", "7"),
        ("${{ vars.MODE }}-${{ vars.MODE }}", "all-all"),
        ("read", "read"),
    ],
)
def test_expand_writes_a_value_as_the_runner_hands_it_to_a_step(value: str, expected: str) -> None:
    assert expand(value, context(MODE="all")) == expected


def test_expand_refuses_what_it_does_not_know() -> None:
    for value in ("${{ secrets.KEY }}", "${{ fromJSON('[]') }}", "${{ hashFiles('a') }}"):
        with pytest.raises(OutsideError):
            expand(value, context(MODE="all"))


def test_runs_gives_the_event_name_and_the_variables_alone() -> None:
    assert runs("github.event_name == 'push' && vars.X != 'off'", "push", {})
    assert not runs("github.event_name == 'push' && vars.X != 'off'", "push", {"X": "OFF"})
    with pytest.raises(OutsideError):
        runs("github.event.action == 'opened'", "pull_request", {})
