"""The log says why a verdict was refused, and the comment keeps each run (step 7 of .github 0.6.0).

A `submit_verdict` that the script refuses writes one line to the job log, which names the turn
and the check that refused it by its kind alone (.github#167). A finding that the pull request's
own run carried in its own words is stated once, not for both runs (.github#145). The comment
keeps every earlier run whose comment it replaces, each with the link of its run, within GitHub's
limit on a comment (.github#132). A comment of every form before the step reads as before.
"""

import json
import os
from pathlib import Path

import conventions as fr
import pytest
import stub_gh
from test_built_on import (
    BLOCKS,
    LABELS,
    NOTE,
    REPO,
    TWO,
    answers,
    commit,
    earlier_of,
    git,
    judged,
    make_release,
    meta_of,
    pr_comment,
    prepare,
    pull_request,
)
from test_conventions_workflow import result as verdict_file
from test_conventions_workflow import run_step, verdict_env
from test_edit import BEFORE, BODY, RANGE, event, record, recorded
from test_range_review import FakeClient, message, submitted


@pytest.fixture(autouse=True)
def scrubbed_git(monkeypatch: pytest.MonkeyPatch) -> None:
    """git exports GIT_DIR and more to hooks, and the reads have limits: none reaches a test."""
    keep = {"GIT_CONFIG_GLOBAL", "GIT_CONFIG_NOSYSTEM", "GIT_AUTHOR_NAME", "GIT_AUTHOR_EMAIL"}
    keep |= {"GIT_COMMITTER_NAME", "GIT_COMMITTER_EMAIL"}
    for name in list(os.environ):
        if name.startswith("GIT_") and name not in keep:
            monkeypatch.delenv(name)
    for name in ("CONVENTIONS_LINE_CALL_SECONDS", "CONVENTIONS_LINE_SECONDS"):
        monkeypatch.delenv(name, raising=False)


@pytest.fixture
def gh(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """Install the stub `gh` first on the path with the given answers."""

    def install(given: dict) -> Path:
        bin_dir = stub_gh.install(tmp_path / "bin", given)
        monkeypatch.setenv("PATH", f"{bin_dir}{os.pathsep}{os.environ['PATH']}")
        return bin_dir

    return install


@pytest.fixture
def actions(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> dict[str, Path]:
    files = {"summary": tmp_path / "summary.md", "output": tmp_path / "output.txt"}
    for path in files.values():
        path.write_text("")
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(files["summary"]))
    monkeypatch.setenv("GITHUB_OUTPUT", str(files["output"]))
    return files


@pytest.fixture
def edited(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """Play the event of an edit that changed ``changes``."""

    def play(changes: dict) -> None:
        monkeypatch.setenv("GITHUB_EVENT_PATH", str(event(tmp_path / "event.json", changes)))

    return play


ROOT = Path(__file__).resolve().parents[2]
URL = f"https://github.com/{REPO}/commit/"
MARKER = "<!-- style: reviews/conventions -->"
H1, H2, H3 = ("1" * 40, "2" * 40, "3" * 40)
DOCUMENT = LABELS[0]
RULE = "Every change comes with its test."
# Text that the job log of a caller, which is public, never shows.
SECRET = "The finding's own words, never in the log."
QUOTED = "A sentence that the document does not hold, never in the log."


def link(number: int, attempt: int = 1) -> str:
    """The link of a run of the check, as its comment names it."""
    return f"https://github.com/{REPO}/actions/runs/{number}/attempts/{attempt}"


def own_body(
    head: str,
    findings: list[dict],
    *,
    answered: str | None = None,
    run: str | None = None,
    replaced: fr.EarlierRun | None = None,
    judged_: dict | None = None,
) -> str:
    """The comment of a review of the release pull request at ``head``, which ``replaced``'s
    comment it replaces, written by the run ``run``."""
    range_: dict = {"release": True, "since": "a" * 40, "tag": "v0.1.0"}
    if answered is not None:
        range_["answered"] = answered
    blocked = any(finding.get("blocking") for finding in findings)
    result = {
        "verdict": "not ready" if blocked else "ready",
        "findings": findings,
        "range": range_,
        "documents": LABELS,
    }
    if judged_ is not None:
        result["judged"] = judged_
    return fr.verdict_comment(result, REPO, head, run=run, replaced=replaced)[0]


def hidden(run: dict) -> str:
    """A hidden last line as the check writes it, `<` and `>` escaped."""
    text = json.dumps(run, ensure_ascii=True, separators=(",", ":"))
    text = text.replace("<", "\\u003c").replace(">", "\\u003e")
    return f"<!-- conventions-run: {text} -->"


def run_of(body: str) -> dict:
    return json.loads(fr.RUN_LINE.search(body).group(1))


# --- the line of a refused verdict (.github#167) ---------------------------------------------


def material_of(tmp_path: Path, *, earlier=None, edit=None) -> fr.Material:
    ws = tmp_path / "ws"
    (ws / ".review").mkdir(parents=True)
    documents = [(DOCUMENT, "main", f"# {DOCUMENT}\n\n{RULE}\n")]
    return fr.Material(
        ws, REPO, 7, "a" * 40, "c" * 40, ".review", documents, earlier=earlier, edit=edit
    )


def item(file: str = "src/pkg/mod.py", blocking: bool = False, quote: str | None = None) -> dict:
    """A finding of the judge in words that the log never shows."""
    given = {"document": DOCUMENT, "file": file, "line": 1, "blocking": blocking, "text": SECRET}
    if quote is not None:
        given["quote"] = quote
        given["quote_test"] = {"whole": True, "written": True, "named": True}
    return given


def call_of(value: str, findings: list[dict], earlier: list[dict] | None = None) -> dict:
    call = submitted("ready", ())
    call["input"] = {"verdict": value, "findings": findings}
    if earlier is not None:
        call["input"]["earlier"] = earlier
    return call


FIXED = [{"number": 1, "state": "fixed", "finding": None, "reason": ""}]
EARLIER = fr.EarlierRun("e" * 40, [{**item(file=""), "line": None}])
DESCRIPTION = {"case": "description", "changed": ["body"], "from_first": False}
# Each check that refuses a verdict, a verdict it refuses, one it takes, and the material.
REFUSALS = {
    "the form": (call_of("maybe", [item()]), call_of("ready", []), {}),
    "the states of the run before": (
        call_of("ready", []),
        call_of("ready", [], FIXED),
        {"earlier": EARLIER},
    ),
    "the description alone": (
        call_of("ready", [item()]),
        call_of("ready", [item(file="")]),
        {"edit": DESCRIPTION},
    ),
    "the quote": (
        call_of("not ready", [item(blocking=True, quote=QUOTED)]),
        call_of("not ready", [item(blocking=True, quote=QUOTED)]),
        {},
    ),
}


@pytest.mark.parametrize("check", list(REFUSALS))
def test_a_refused_verdict_writes_one_line_that_names_its_check(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys, check: str
) -> None:
    """Seven of the eight first release reviews that the monitoring session read called
    `submit_verdict` twice, and no log said why: the line names the turn and the check by its
    kind alone, with no text of a finding, a quote or a document, since the log is public."""
    refused, taken, given = REFUSALS[check]
    client = FakeClient([message([refused]), message([taken])])
    monkeypatch.setattr(fr, "make_client", lambda *key: client)
    outcome = fr.run_review(["key"], material_of(tmp_path, **given))
    assert outcome.verdict is not None
    assert outcome.turns == 2
    err = capsys.readouterr().err
    lines = [line for line in err.splitlines() if "refused" in line]
    line = (
        f"conventions: turn 1 submit_verdict refused by the check of {check}; the judge is asked "
        "to call it again"
    )
    assert lines == [line]
    for text in (SECRET, QUOTED, DOCUMENT, RULE):
        assert text not in err
    # The judge still gets the whole answer, as before.
    answer = client.messages.requests[1]["messages"][-1]["content"][0]
    assert answer["is_error"] is True


def test_a_verdict_taken_at_once_writes_no_line_of_a_refusal(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys
) -> None:
    """As before the step: a verdict that no check refuses costs one call and no line."""
    client = FakeClient([message([call_of("ready", [])])])
    monkeypatch.setattr(fr, "make_client", lambda *key: client)
    assert fr.run_review(["key"], material_of(tmp_path)).verdict == "ready"
    assert "refused" not in capsys.readouterr().err


# --- a finding carried in its own words is stated once (.github#145) -------------------------


def test_a_finding_of_the_run_built_on_gets_its_state_again_after_a_rebase(
    tmp_path: Path, gh, actions: dict[str, Path]
) -> None:
    """The run on the range at `m3` was not ready with two blocking findings, and the pull
    request's own run before built on it and carried one in its own words. A rebase rewrote the
    head below that run's head, so the head no longer holds what that run gave `fixed`: the run
    builds on `m3` again and hands over both runs, as before the step (fix round 1 of #205)."""
    ws, shas = make_release(tmp_path)
    git(ws, "checkout", "-q", "--detach", shas["m3"])
    rewritten = commit(ws, {"CHANGELOG.md": "## [0.2.0]\n\n- Before the rebase.\n"}, "release")
    git(ws, "checkout", "-q", "--detach", shas["head"])
    reworded = {**TWO, "text": "The second step still departs, in the words of the own run."}
    own = own_body(rewritten, [reworded], answered=shas["m3"])
    gh(
        answers(
            judged(shas["m3"], 13, "not ready", [TWO, BLOCKS]),
            view=pull_request([pr_comment(own)]),
        )
    )
    assert prepare(ws, shas["m3"], shas["head"], "--release") == 0
    meta = meta_of(ws)
    assert (meta["built"]["commit"], meta["built"]["by"]) == (shas["m3"], "range")
    assert meta["answered"] == shas["m3"]
    earlier = earlier_of(ws)
    texts = [finding["text"] for finding in earlier["findings"]]
    assert texts == [TWO["text"], BLOCKS["text"], reworded["text"]]
    assert not any(
        "built on the same commit" in line for line in actions["summary"].read_text().splitlines()
    )


def test_a_finding_that_the_own_run_carried_in_its_own_words_is_stated_once(
    tmp_path: Path, gh, actions: dict[str, Path]
) -> None:
    """The pull request's own run before judged this very head, built on the run on the range at
    `m3` and carried its finding in its own words; the run on the same head again builds on `m3`
    and hands over the own run's findings alone, so the finding gets one state, not two. The
    hand-over held before fix round 1 of #205, which keeps it on the own run's head and says so
    in the job summary."""
    ws, shas = make_release(tmp_path)
    reworded = {**TWO, "text": "The second step still departs, in the words of the own run."}
    own = own_body(shas["head"], [reworded], answered=shas["m3"])
    gh(
        answers(
            judged(shas["m3"], 13, "not ready", [TWO, NOTE]), view=pull_request([pr_comment(own)])
        )
    )
    assert prepare(ws, shas["m3"], shas["head"], "--release") == 0
    meta = meta_of(ws)
    assert (meta["built"]["commit"], meta["built"]["by"]) == (shas["m3"], "range")
    assert meta["answered"] == shas["m3"]
    earlier = earlier_of(ws)
    assert earlier["head"] == shas["head"]
    assert [finding["text"] for finding in earlier["findings"]] == [reworded["text"]]
    assert all("judged" not in finding for finding in earlier["findings"])
    assert any(
        "this pull request's run before built on the same commit, on this head or one below it"
        in line
        for line in actions["summary"].read_text().splitlines()
    )


def test_the_commit_answered_passes_from_run_to_run(tmp_path: Path, gh, actions) -> None:
    """A run built on its own run before answers what that run answered."""
    ws, shas = make_release(tmp_path, rounds=2)
    own = own_body(shas["rel1"], [BLOCKS], answered=shas["m2"])
    gh(answers(view=pull_request([pr_comment(own)])))
    assert prepare(ws, shas["m3"], shas["head"], "--release") == 0
    meta = meta_of(ws)
    assert meta["built"]["by"] == "pull request"
    assert meta["answered"] == shas["m2"]


def test_a_description_run_keeps_the_commit_answered(tmp_path: Path, gh, actions, edited) -> None:
    ws, shas = make_release(tmp_path)
    own = own_body(shas["head"], [RANGE], answered=shas["m3"])
    gh(answers(view=pull_request([recorded(own, record(shas["m3"], body=BEFORE))])))
    edited(BODY)
    assert prepare(ws, shas["m3"], shas["head"], "--release") == 0
    meta = meta_of(ws)
    assert meta["edit"]["case"] == "description"
    assert meta["answered"] == shas["m3"]


def test_the_hidden_line_records_the_commit_answered_on_a_pull_request_alone() -> None:
    assert run_of(own_body(H1, [], answered=H2))["answered"] == H2
    assert fr.run_state(own_body(H1, [], answered=H2)).answered == H2
    of_range = {
        "verdict": "ready",
        "findings": [],
        "range": {"kind": "range", "commit": H1, "since": "a" * 40, "tag": "v0.1.0"},
        "documents": LABELS,
    }
    of_range["range"]["answered"] = H2
    assert "answered" not in run_of(fr.verdict_comment(of_range, REPO, H1)[0])


def test_a_dry_runs_earlier_verdict_file_gives_the_commit_answered(tmp_path: Path) -> None:
    out = tmp_path / "verdict.json"
    data = {
        "verdict": "ready",
        "findings": [],
        "range": {"release": True, "since": H2, "tag": "v0.1.0", "answered": H2},
        "repo": REPO,
        "pr": 7,
        "head": H1,
    }
    out.write_text(json.dumps(data))
    assert fr.run_from_verdict(out, REPO, 7).answered == H2


# --- the comment keeps each run (.github#132) -------------------------------------------------


KEPT_HEAD = (
    "Earlier runs whose comment this one replaces, oldest first, each with its findings; each "
    "run's job summary holds its whole comment, as this comment's edit history does:"
)


def listed(finding: dict) -> dict:
    """A finding as the list of the runs kept carries it: its five keys, and no quote."""
    return {key: finding[key] for key in fr.FINDING_KEYS}


def test_a_comment_after_three_runs_keeps_the_findings_of_the_two_before() -> None:
    """Each earlier run stands with its link and, in a collapsed block, its findings without
    their quotes, which the hidden line carries too, so the next run reads and keeps them (fix
    round 1 of #205)."""
    first = own_body(H1, [BLOCKS], run=link(1))
    second = own_body(H2, [TWO, NOTE], run=link(2), replaced=fr.run_state(first))
    third = own_body(H3, [], run=link(3), replaced=fr.run_state(second))
    lines = third.splitlines()
    at = lines.index(KEPT_HEAD)
    assert lines[at + 1 :] == [
        "",
        f"1. The run {link(1)} judged {URL}{H1}: not ready, 1 finding, 1 blocking.",
        "",
        "<details><summary>The finding of run 1</summary>",
        "",
        "1. **`CHANGELOG.md:1`** The section is thin. Blocks: yes.",
        "",
        "</details>",
        "",
        f"2. The run {link(2)} judged {URL}{H2}: not ready, 2 findings, 1 blocking.",
        "",
        "<details><summary>The 2 findings of run 2</summary>",
        "",
        "1. **`src/pkg/two.py:1`** Two departs. Blocks: yes.",
        "2. **the pull request** A note on the range. Blocks: no.",
        "",
        "</details>",
        "",
        lines[-1],
    ]
    entries = [
        {
            "head": H1,
            "run": link(1),
            "ready": False,
            "findings": 1,
            "blocking": 1,
            "items": [listed(BLOCKS)],
        },
        {
            "head": H2,
            "run": link(2),
            "ready": False,
            "findings": 2,
            "blocking": 1,
            "items": [listed(TWO), listed(NOTE)],
        },
    ]
    assert lines[-1] == hidden({"head": H3, "findings": [], "run": link(3), "runs": entries})
    run = fr.run_state(third)
    assert (run.run, run.dropped, run.history) == (link(3), 0, entries)
    fourth = own_body(H1, [], run=link(4), replaced=run)
    assert fr.run_state(fourth).history[:2] == entries
    # A first run keeps none, and its comment lists none.
    assert KEPT_HEAD not in first
    assert "runs" not in run_of(first)


def test_the_verdict_step_keeps_the_runs_of_the_comment_it_replaces(tmp_path: Path) -> None:
    """The Verdict step reads the comment it edits, and names its own run from the variables that
    every step of a run has, so no input is added; the job summary holds the whole comment."""
    first = own_body(H1, [BLOCKS], run=link(1))
    second = own_body(H2, [], run=link(2), replaced=fr.run_state(first))
    env = verdict_env(tmp_path, verdict_file("ready", []), last_comment=second)
    done = run_step("Verdict", {**env, "GITHUB_RUN_ID": "3", "GITHUB_RUN_ATTEMPT": "2"})
    assert done.returncode == 0, done.stderr
    comment = (tmp_path / "bin" / "comment.md").read_text()
    assert comment == (tmp_path / "summary.md").read_text()
    run = fr.run_state(comment)
    assert run.run == link(3, attempt=2)
    assert [entry["run"] for entry in run.history] == [link(1), link(2)]
    assert f"2. The run {link(2)} judged {URL}{H2}: ready, no findings." in comment.splitlines()


def test_a_second_run_on_a_range_keeps_the_first_in_its_comment(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    commit = "d" * 40
    result = {
        "verdict": "ready",
        "findings": [NOTE],
        "range": {"kind": "range", "commit": commit, "since": "a" * 40, "tag": "v0.1.0"},
        "documents": LABELS,
    }
    first = fr.verdict_comment(result, REPO, commit, run=link(1))[0]
    posted: list[tuple[list[str], str | None]] = []

    def call(args, body=None):
        if args[:2] == ["pr", "view"]:
            return True, json.dumps({"title": "0.5.0 Step 3: a step", "labels": []})
        if args[0] == "api" and "/issues/13/comments?" in args[1]:
            mine = {"user": {"login": "github-actions[bot]"}, "body": first, "id": 77}
            return True, json.dumps([mine])
        posted.append((list(args), body))
        return True, "{}"

    monkeypatch.setattr(fr, "_call", call)
    result_file = tmp_path / "verdict.json"
    result_file.write_text(json.dumps(result))
    for name, value in {
        "REPO": REPO,
        "COMMIT": commit,
        "PR": "13",
        "RESULT_FILE": str(result_file),
        "GITHUB_RUN_ID": "2",
        "GITHUB_RUN_ATTEMPT": "1",
    }.items():
        monkeypatch.setenv(name, value)
    assert fr.range_verdict(None) == 0
    [(args, body)] = posted
    assert args[:4] == ["api", "--method", "PATCH", f"repos/{REPO}/issues/comments/77"]
    run = fr.run_state(json.loads(body)["body"])
    assert run.run == link(2)
    assert [entry["run"] for entry in run.history] == [link(1)]


def test_the_comment_stays_within_githubs_limit_after_many_runs() -> None:
    """GitHub takes a comment of at most 65,536 characters: the comment keeps the newest runs
    within its bytes, leaves the oldest out and counts them, and a later run counts on."""
    history = [
        {"head": H1, "run": link(100 + n), "ready": False, "findings": 3, "blocking": 1}
        for n in range(1000)
    ]
    many = fr.EarlierRun(H2, [TWO], ready=False, run=link(2), history=history, dropped=4)
    body = own_body(H3, [BLOCKS], run=link(3), replaced=many)
    assert len(body.encode("utf-8")) <= fr.COMMENT_BYTES < 65_536
    run = fr.run_state(body)
    kept = len(run.history)
    assert 10 < kept < 1001
    assert run.dropped == 4 + 1001 - kept
    assert run.history[-1]["run"] == link(2)
    assert run.history[0]["run"] == link(100 + 1000 - (kept - 1))
    assert (
        f"{run.dropped} earlier runs before these are left out to keep this comment within "
        "GitHub's limit; the job summary of the first run listed lists the runs before it."
    ) in body.splitlines()
    later = own_body(H1, [], run=link(4), replaced=run)
    assert len(later.encode("utf-8")) <= fr.COMMENT_BYTES
    assert fr.run_state(later).dropped >= run.dropped


def test_the_comment_keeps_the_findings_of_the_newest_runs_within_githubs_limit() -> None:
    """Over the limit the oldest runs are kept as their line alone, before any run is left out,
    and the newest keep their findings (fix round 1 of #205)."""
    entries = [
        {
            "head": H1,
            "run": link(100 + n),
            "ready": False,
            "findings": 3,
            "blocking": 3,
            "items": [
                listed({**TWO, "text": f"Run {n}, finding {k}: " + "word " * 80}) for k in range(3)
            ],
        }
        for n in range(60)
    ]
    line = hidden(
        {"head": H2, "findings": [fr.finding_fields(TWO)], "run": link(2), "runs": entries}
    )
    before = fr.run_state(
        f"{MARKER}\n**Blocked.** 1 finding, 1 blocking, at {URL}{H2}.\n\n{line}\n"
    )
    assert before is not None
    assert before.history == entries
    body = own_body(H3, [BLOCKS], run=link(3), replaced=before)
    assert len(body.encode("utf-8")) <= fr.COMMENT_BYTES
    run = fr.run_state(body)
    assert (len(run.history), run.dropped) == (61, 0)
    alone = sum(1 for entry in run.history if "items" not in entry)
    assert 0 < alone < 59
    assert all("items" not in entry for entry in run.history[:alone])
    assert run.history[alone:] == [*entries[alone:], {**run.history[-1]}]
    assert run.history[-1]["items"] == [listed(TWO)]
    lines = body.splitlines()
    assert (
        f"{alone} runs are listed without their findings, which this comment does not keep; the "
        "job summary of each run holds them."
    ) in lines
    assert f"<details><summary>The 3 findings of run {alone + 1}</summary>" in lines
    assert f"<details><summary>The 3 findings of run {alone}</summary>" not in lines
    assert "<details><summary>The finding of run 61</summary>" in lines


@pytest.mark.parametrize("form", ["step 6", "before step 6", "before the quote"])
def test_a_comment_of_a_form_before_reads_as_before_and_is_kept(form: str) -> None:
    """A comment of step 6's form records what its run judged, one before it records nothing,
    and one before the quote carries five keys a finding: each reads as before, and the next
    comment keeps its run with no link, since it named none."""
    quoted = {**fr.finding_fields(BLOCKS), "quote": RULE}
    judged_ = record("b" * 40)
    run = {
        "step 6": {"head": H1, "findings": [quoted], "from_first": True, "judged": judged_},
        "before step 6": {"head": H1, "findings": [quoted]},
        "before the quote": {"head": H1, "findings": [fr.finding_fields(BLOCKS)]},
    }[form]
    body = f"{MARKER}\n**Blocked.** 1 finding, 1 blocking, at {URL}{H1}.\n\n{hidden(run)}\n"
    before = fr.run_state(body)
    assert before is not None
    assert (before.head, before.findings, before.ready) == (H1, run["findings"], False)
    assert before.judged == (fr.judged_of(judged_) if form == "step 6" else None)
    assert before.from_first is (form == "step 6")
    assert (before.run, before.history, before.dropped, before.answered) == (None, [], 0, None)
    later = own_body(H2, [], run=link(2), replaced=before)
    assert (
        f"1. A run judged {URL}{H1}: not ready, 1 finding, 1 blocking; it named no run of its own."
    ) in later.splitlines()
    assert fr.run_state(later).history == [
        {
            "head": H1,
            "run": None,
            "ready": False,
            "findings": 1,
            "blocking": 1,
            "items": [listed(BLOCKS)],
        }
    ]


def test_a_list_of_counts_alone_reads_and_keeps_each_of_its_runs_as_its_line() -> None:
    """The first head of step 7 kept each earlier run by its counts alone: that list reads, a line
    each, beside the run before, which is kept with its findings (fix round 1 of #205)."""
    counted = {"head": H1, "run": link(1), "ready": False, "findings": 1, "blocking": 1}
    run = {"head": H2, "findings": [fr.finding_fields(NOTE)], "run": link(2), "runs": [counted]}
    body = f"{MARKER}\n**Findings.** 1 finding, none blocking, at {URL}{H2}.\n\n{hidden(run)}\n"
    before = fr.run_state(body)
    assert before is not None
    assert before.history == [counted]
    later = own_body(H3, [], run=link(3), replaced=before)
    lines = later.splitlines()
    at = lines.index(KEPT_HEAD)
    assert lines[at + 1 :] == [
        "",
        (
            "1 run is listed without its findings, which this comment does not keep; the job "
            "summary of its run holds them."
        ),
        "",
        f"1. The run {link(1)} judged {URL}{H1}: not ready, 1 finding, 1 blocking.",
        f"2. The run {link(2)} judged {URL}{H2}: ready, 1 finding, 0 blocking.",
        "",
        "<details><summary>The finding of run 2</summary>",
        "",
        "1. **the pull request** A note on the range. Blocks: no.",
        "",
        "</details>",
        "",
        lines[-1],
    ]
    assert fr.run_state(later).history == [
        counted,
        {
            **counted,
            "head": H2,
            "run": link(2),
            "ready": True,
            "blocking": 0,
            "items": [listed(NOTE)],
        },
    ]


def test_a_record_of_step_6_stands_beside_the_runs_kept() -> None:
    judged_ = record("b" * 40)
    first = own_body(H1, [BLOCKS], run=link(1), judged_=judged_)
    second = own_body(H2, [], run=link(2), replaced=fr.run_state(first), judged_=judged_)
    assert run_of(second)["judged"] == judged_
    assert fr.run_state(second).judged == fr.judged_of(judged_)


def test_runs_kept_that_do_not_read_leave_the_run_before_readable() -> None:
    run = {"head": H1, "findings": [], "run": link(1), "runs": [{"head": "not a commit"}]}
    body = f"{MARKER}\n**Approved.** No findings at {URL}{H1}.\n\n{hidden(run)}\n"
    before = fr.run_state(body)
    assert before is not None
    assert (before.head, before.run, before.history) == (H1, link(1), [])


def test_a_dry_run_prints_the_runs_the_comment_would_keep(capsys) -> None:
    first = fr.run_state(own_body(H1, [BLOCKS], run=link(1)))
    second = fr.run_state(own_body(H2, [], run=link(2), replaced=first))
    outcome = fr.Outcome(model=fr.MODEL, effort=fr.EFFORT, verdict="ready", repo=REPO)
    fr._report(outcome, None, findings=True, replaced=second)
    lines = capsys.readouterr().out.splitlines()
    at = lines.index("The comment keeps 2 earlier runs, oldest first:")
    assert lines[at + 1 : at + 3] == [
        f"1. The run {link(1)} judged {URL}{H1}: not ready, 1 finding, 1 blocking.",
        f"2. The run {link(2)} judged {URL}{H2}: ready, no findings.",
    ]


# --- the README ------------------------------------------------------------------------------


def test_the_readme_says_why_a_verdict_was_refused_and_which_runs_the_comment_keeps() -> None:
    readme = " ".join((ROOT / "README.md").read_text().split())
    for words in (
        (
            "`conventions: turn <n> submit_verdict refused by the check of <check>; the judge is "
            "asked to call it again`"
        ),
        "the form, the states of the run before, the description alone or the quote",
        "no text of a finding, a quote or a document",
        "(`answered`)",
        "the pull request's own run before is handed over alone",
        "its head is that run's head or descends from it",
        "both runs are handed over",
        "in a collapsed block, its findings",
        "the hidden line carries the list with the findings",
        "A list of runs that holds their counts alone",
        "`GITHUB_RUN_ID` and `GITHUB_RUN_ATTEMPT`",
        "as the comment's edit history on GitHub does",
        "GitHub takes a comment of at most 65,536 characters",
        "A comment of every form before this step reads as before",
        "A dry run prints the runs that the comment would keep",
    ):
        assert words in readme, words
