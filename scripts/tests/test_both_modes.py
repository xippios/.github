"""One description gets the same judgment in both modes of the review (step 4 of .github 0.7.1,
.github#207).

The full review judges a range and the description beside it, and the run after an edit judges the
description alone. On one release the first passed a description that the second blocked. So item 3
of a pull request's instructions, which every review of one gets, holds each check of a
description, and the paragraph that the description's run gets after them asks for none of its own:
it says what that run leaves out, and what `kept` is. Where the two may still differ, the comment
of the description's run says why.

The tests hold the instructions as the fake client receives them, on real temporary git
repositories and with the stub `gh` (stub_gh.py); no test needs a key or the network. The rule and
the finding of the row's case are shaped by hand, in words of the suite's own, and so are the
verdict files that the comment's lines are read from."""

import hashlib
import re
from pathlib import Path

import conventions as fr
import pytest
from test_built_on import (
    LABELS,
    REPO,
    actions,
    answers,
    api,
    gh,
    judged,
    make_release,
    pr_comment,
    prepare,
    pull_request,
)
from test_edit import (
    BEFORE,
    BODY,
    DESCRIBED,
    HEAD,
    NEW,
    RANGE,
    described,
    description_result,
    edited,
    judged_by,
    review_of,
    state,
)
from test_range_review import finding, message, submitted

__all__ = ["actions", "api", "edited", "gh"]

ROOT = Path(__file__).resolve().parents[2]
# The row's case: the description counts its live calls and not the keyed ones.
COUNT_RULE = "The description counts the live calls of a release, the keyed ones by number."
UNCOUNTED = finding(
    file="",
    line=None,
    blocking=True,
    text="The description counts 12 live calls and no keyed one.",
    document=f"{LABELS[1]}#live-calls",
    quote=COUNT_RULE,
)
FINDING = fr.VERDICT_SCHEMA["properties"]["findings"]["items"]["properties"]
FIELDS = {*FINDING, *fr.TEST_ANSWERS}
# What item 3 names of the pull request and of a finding on its description.
DESCRIPTION_SPANS = {".review/pr.json", "title", "body", "file", "line", "written"}
# The paragraph of the description's run, by its digest. A change of it says here what it changed,
# and a check of the description goes to item 3, which both modes ask.
DESCRIPTION_DIGEST = "e654d1007fe8a3ccf49f3b24405fbea21187b3aab9250f760f4a83b4df5ca5ec"


def flat(text: str) -> str:
    return " ".join(text.split())


def spans(text: str) -> set[str]:
    """The code spans of ``text``."""
    return set(re.findall(r"`([^`]+)`", text))


def item(instructions: str, number: int) -> str:
    """The item ``number`` of the numbered items of a review's instructions, on one line."""
    parts = re.split(r"(?m)^(?=[1-6]\. )", instructions)
    found = [part for part in parts if part.startswith(f"{number}. ")]
    assert len(found) == 1
    return flat(found[0].split("\n\n", 1)[0])


def instructions_of(client) -> str:
    """The instructions that the judge got in its first request."""
    return client.messages.requests[0]["system"][0]["text"]


@pytest.fixture
def instructions(tmp_path: Path, gh, actions, edited, api) -> dict[str, str]:
    """The instructions of each review of a pull request, by what it judges."""
    given = {}
    for name, release, parts in (
        ("a pull request", (), ()),
        ("a release", ("--release",), ()),
        ("the commits after a judged one", ("--release",), ("m2",)),
    ):
        root = tmp_path / name.replace(" ", "-")
        root.mkdir()
        ws, shas = make_release(root)
        gh(answers(*[judged(shas[at], 12, "ready", []) for at in parts], view=pull_request([])))
        assert prepare(ws, shas["m3"], shas["head"], *release) == 0
        client = api(message([submitted("ready")]))
        assert review_of(ws, root)[0] == 0
        given[name] = instructions_of(client)
    assert "This review builds on an earlier run" in given["the commits after a judged one"]
    root = tmp_path / "description"
    root.mkdir()
    ws, _shas, _bin = described(root, gh, edited, [DESCRIBED])
    client = api(message([judged_by(earlier=[state(1, "fixed")])]))
    assert review_of(ws, root)[0] == 0
    given["the description alone"] = instructions_of(client)
    return given


# --- the instructions of the two modes -----------------------------------------------------------


def test_item_3_of_every_review_holds_each_check_of_a_description(instructions) -> None:
    """The title and the body, the head's files that the description speaks of, and what a finding
    on it names and answers: one text, whether the review judges a range beside it or not."""
    (text,) = {item(given, 3) for given in instructions.values()}
    assert spans(text) >= DESCRIPTION_SPANS
    assert "the head's files in the working directory" in text


def test_the_descriptions_run_asks_for_no_check_of_its_own(instructions) -> None:
    """The paragraph after the shared instructions names no field of a finding, no answer of the
    fixed test, no part of the pull request and no state but its own `kept`, so a check that is
    added to it alone fails here."""
    shared = instructions["a pull request"]
    given = instructions["the description alone"]
    assert given.startswith(shared)
    own = given[len(shared) :]
    assert spans(own) & (FIELDS | DESCRIPTION_SPANS | set(fr.STATES)) == set()
    assert "kept" in spans(own)
    assert "item 3" in flat(own)
    assert hashlib.sha256(fr.DESCRIPTION_INSTRUCTIONS.encode()).hexdigest() == DESCRIPTION_DIGEST


def test_item_5_of_every_review_says_when_a_finding_on_the_description_is_fixed(
    instructions,
) -> None:
    (text,) = {item(given, 5) for given in instructions.values()}
    fixed = text.split("`fixed` where ", 1)[1].split("`decided` where ", 1)[0]
    assert "the head" in fixed
    assert "a finding on the description" in fixed


def test_a_review_built_on_a_run_keeps_its_limit_to_findings_on_the_range(instructions) -> None:
    """Its limit to what the commits after the judged one changed speaks of the range alone, since
    it judges the description as on every run."""
    own = flat(instructions["the commits after a judged one"]).split("This review builds on", 1)[1]
    assert "a finding on the range concerns what it changed" in own
    assert "The description and the checks are judged as on every run." in own


# --- the row's case ------------------------------------------------------------------------------


def test_a_description_that_the_run_before_passed_blocks_and_the_comment_says_why(
    tmp_path: Path, gh, actions, edited, api
) -> None:
    """The full review gives no finding, an edit mends another word, and the description's run
    gives the finding: it blocks as the full review's own would, and the comment names it as new."""
    ws, shas = make_release(tmp_path)
    document = f"# conventions of sdk-core\n\n## Live calls\n\n{COUNT_RULE}\n"
    before = {**pull_request([]), "body": BEFORE}
    gh(answers(view=before, document=document))
    assert prepare(ws, shas["m3"], shas["head"], "--release") == 0
    api(message([submitted("not ready", [UNCOUNTED])]))
    code, full = review_of(ws, tmp_path)
    assert (code, [found["blocking"] for found in full["findings"]]) == (1, [True])
    api(message([submitted("ready")]))
    code, passed = review_of(ws, tmp_path)
    assert (code, passed["verdict"]) == (0, "ready")
    body, _ready = fr.verdict_comment(passed, REPO, shas["head"])
    assert "Not read:" not in body
    gh(answers(view=pull_request([pr_comment(body)]), document=document))
    edited(BODY)
    assert prepare(ws, shas["m3"], shas["head"], "--release") == 0
    api(message([judged_by(UNCOUNTED, earlier=[], value="not ready")]))
    code, alone = review_of(ws, tmp_path)
    assert (code, alone["range"]["edit"]["case"]) == (1, "description")
    assert alone["findings"] == full["findings"]
    body, ready = fr.verdict_comment(alone, REPO, shas["head"])
    assert not ready
    assert new_line("1 finding", "1", "it") in body.splitlines()


# --- the comment where the two still differ ------------------------------------------------------


NOT_READ = (
    "Not read: the range's diff, its commits and its checks. A run that judges the range has them "
    "beside the description, so it may find in the same description what this run did not."
)


def new_line(count: str, blocking: str, them: str) -> str:
    return (
        f"New: {count}, {blocking} blocking, that the run before did not give. The edit brought "
        f"{them}, or the run before let {them} pass: each run judges the whole description anew."
    )


def blocks_now_line(count: str, them: str) -> str:
    return (
        f"Blocks now: {count} of the run before that did not block there. Each run answers the "
        f"test of the quote anew, and the answers of this run stand under {them}."
    )


def before_as(given: dict, value: str, carried: int | None = None) -> dict:
    """A finding of the run before with the state that this run gave it."""
    return {**given, "state": value, "finding": carried, "reason": ""}


KEPT = {**RANGE, "kept": True}
PASSED = {**UNCOUNTED, "blocking": False}
# The findings of a description's run, those of the run before with their states, and the lines of
# its comment that say where the two differ.
DIFFERENCES = {
    "a new finding": ([NEW], [], [new_line("1 finding", "none", "it")]),
    "two new ones beside a kept one": (
        [NEW, UNCOUNTED, KEPT],
        [before_as(RANGE, "kept", 3)],
        [new_line("2 findings", "1", "them")],
    ),
    "the kept ones alone": ([KEPT], [before_as(RANGE, "kept", 1)], []),
    "an open one that blocked": ([UNCOUNTED], [before_as(UNCOUNTED, "open", 1)], []),
    "an open one that did not block": ([PASSED], [before_as(PASSED, "open", 1)], []),
    "an open one that blocks now": (
        [UNCOUNTED],
        [before_as(PASSED, "open", 1)],
        [blocks_now_line("1 finding", "it")],
    ),
    "a new one beside two that block now": (
        [NEW, UNCOUNTED, UNCOUNTED],
        [before_as(PASSED, "open", 2), before_as(PASSED, "open", 3)],
        [new_line("1 finding", "none", "it"), blocks_now_line("2 findings", "them")],
    ),
    "none": ([], [before_as(DESCRIBED, "fixed")], []),
    # A verdict file that another hand wrote or cut (fix round 1 of #249): an entry of the run
    # before that does not read counts for nothing, and the comment is written all the same.
    "an entry that is no object": (
        [UNCOUNTED],
        ["x", before_as(PASSED, "open", 1)],
        [blocks_now_line("1 finding", "it")],
    ),
    "an open one whose finding is no number": (
        [UNCOUNTED],
        [{**before_as(PASSED, "open"), "finding": [1]}],
        [new_line("1 finding", "1", "it")],
    ),
}


# What a run that judges a range judged: a release, another pull request and a range.
RANGES = (
    {"release": True, "since": "a" * 40, "tag": "v0.1.0"},
    {"release": False, "since": "a" * 40, "tag": None},
    {"kind": "range", "commit": HEAD, "since": "a" * 40, "tag": "v0.1.0"},
)


@pytest.mark.parametrize("case", sorted(DIFFERENCES))
def test_the_comment_of_a_descriptions_run_says_where_it_differs_and_why(case: str) -> None:
    """The comment of a run that judges a range carries none of the lines."""
    findings, before, expected = DIFFERENCES[case]
    result = {
        **description_result(),
        "verdict": "not ready" if any(found["blocking"] for found in findings) else "ready",
        "findings": findings,
        "earlier": {"head": HEAD, "findings": before},
    }
    lines = fr.verdict_comment(result, REPO, HEAD)[0].splitlines()
    assert lines[5] == NOT_READ
    said = [line for line in lines if line.startswith(("New:", "Blocks now:"))]
    assert said == expected
    for judged_range in RANGES:
        body, _ready = fr.verdict_comment({**result, "range": judged_range}, REPO, HEAD)
        assert not re.search(r"(?m)^(Not read|New|Blocks now):", body)


# --- the README ----------------------------------------------------------------------------------


def test_the_readme_says_how_a_description_is_judged_and_what_the_comment_adds() -> None:
    text = (ROOT / "README.md").read_text()
    entry = text.split("  - **An edit** (", 1)[1].split("\n  - **", 1)[0]
    assert "https://github.com/xippios/.github/issues/207" in entry
    assert {"Judged:", "Not read:", "Kept:", "New:", "Blocks now:"} <= spans(flat(entry))
