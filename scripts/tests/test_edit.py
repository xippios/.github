"""An edit judges the description alone (step 6 of .github 0.6.0, .github#140).

A run that an edit of the pull request starts reads from its event what the edit changed: the
title, the description or the base, `changes` of the event's file. Where the check's comment gives
a verdict on the very head and the base did not change, the run judges the description alone
against the documents and keeps the findings of that run that the edit did not touch, as it gave
them. Where the title alone changed on a release pull request before and after, the run makes no
model call, the verdict stands and the comment stays. Where no comment gives a verdict on the head,
the base changed, or the title makes or unmakes a release pull request or changes its version, the
run judges as the run of a push does. The Gate skips a merged pull request, so an edit after the
merge no longer takes the range's comment for the pull request's own (.github#140).

The tests run the script's commands on real temporary git repositories, with the stub `gh`
(stub_gh.py) and a fake client; no test needs a key or the network."""

import hashlib
import json
import os
from pathlib import Path

import conventions as fr
import pytest
import stub_gh
from test_built_on import (
    LABELS,
    RELEASE_TITLE,
    REPO,
    answers,
    commit,
    git,
    make_line,
    make_release,
    meta_of,
    pr_body,
    pr_comment,
    prepare,
    pull_request,
    range_body,
    summary_of,
)
from test_conventions_workflow import gate_env, run_step
from test_first_release import first_release_body, make_first_release
from test_range_review import FakeClient, finding, message, submitted

ROOT = Path(__file__).resolve().parents[2]
URL = f"https://github.com/{REPO}/commit/"
DOCUMENT = "sdk-usda-psd: docs/conventions.md#tests"
RULE = "Every change comes with its test."
RANGE = finding(
    file="src/pkg/three.py", line=1, blocking=True, text="Three departs.", document=DOCUMENT
)
DESCRIBED = finding(file="", line=None, blocking=True, text="The description lacks its proof.")
COMMITTED = finding(file="", line=None, blocking=False, text="A commit's subject is long.")
NEW = finding(file="", line=None, blocking=False, text="The description names no test.")


@pytest.fixture(autouse=True)
def scrubbed_git(monkeypatch: pytest.MonkeyPatch) -> None:
    """git exports GIT_DIR, GIT_INDEX_FILE and more to hooks: none may reach a test's git."""
    keep = {
        "GIT_CONFIG_GLOBAL",
        "GIT_CONFIG_NOSYSTEM",
        "GIT_AUTHOR_NAME",
        "GIT_AUTHOR_EMAIL",
        "GIT_COMMITTER_NAME",
        "GIT_COMMITTER_EMAIL",
    }
    for name in list(os.environ):
        if name.startswith("GIT_") and name not in keep:
            monkeypatch.delenv(name)
    for name in ("CONVENTIONS_LINE_CALL_SECONDS", "CONVENTIONS_LINE_SECONDS"):
        monkeypatch.delenv(name, raising=False)


@pytest.fixture
def gh(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """Install the stub `gh` first on the path with the given answers; returns its directory."""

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
def api(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "dummy-for-tests")

    def install(*script):
        client = FakeClient(script)
        monkeypatch.setattr(fr, "make_client", lambda *key: client)
        return client

    return install


def event(
    path: Path,
    changes: dict,
    *,
    title: str = "0.2.0 Release",
    labels: tuple[str, ...] = (),
    merged: bool = False,
    action: str = "edited",
) -> Path:
    """The event's file as GitHub writes it for a pull request's ``action``."""
    pull = {"title": title, "labels": [{"name": name} for name in labels], "merged": merged}
    path.write_text(json.dumps({"action": action, "changes": changes, "pull_request": pull}))
    return path


@pytest.fixture
def edited(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """Play the event of an edit that changed ``changes``, as the job's environment names it."""

    def play(changes: dict, **more) -> Path:
        path = event(tmp_path / "event.json", changes, **more)
        monkeypatch.setenv("GITHUB_EVENT_PATH", str(path))
        return path

    return play


BEFORE = "The description before."
BODY = {"body": {"from": BEFORE}}
REVIEW_FILES = {
    "documents",
    "documents.json",
    "earlier.json",
    "changed.json",
    "meta.json",
    "pr.json",
}


def digest(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def record(
    base: str,
    *,
    title: str = RELEASE_TITLE,
    body: str = "Body.",
    release: bool = True,
    version: str | None = "0.2.0",
) -> dict:
    """What a run of the pull request judged, as its comment's hidden line records it (fix round
    1 of #204); the title and the description of `pull_request` by default."""
    return {
        "base": base,
        "release": release,
        "version": version,
        "title": digest(title),
        "description": digest(body),
    }


def recorded(body: str, judged: dict) -> dict:
    """The check's comment ``body``, its hidden line recording ``judged``, as `gh` gives it."""
    lines = body.rstrip("\n").split("\n")
    run = json.loads(fr.RUN_LINE.fullmatch(lines[-1]).group(1))
    text = json.dumps({**run, "judged": judged}, ensure_ascii=True, separators=(",", ":"))
    text = text.replace("<", "\\u003c").replace(">", "\\u003e")
    return pr_comment("\n".join([*lines[:-1], f"<!-- conventions-run: {text} -->"]) + "\n")


def run_of(body: str) -> dict:
    """The run that the hidden line of the check's comment ``body`` carries."""
    return json.loads(fr.RUN_LINE.search(body).group(1))


def described(tmp_path: Path, gh, edited, findings: list[dict], verdict: str = "not ready"):
    """A release pull request whose check's comment judged its head and the description before,
    and an edit of its body."""
    ws, shas = make_release(tmp_path)
    comment = recorded(pr_body(shas["head"], verdict, findings), record(shas["m3"], body=BEFORE))
    bin_dir = gh(answers(view=pull_request([comment])))
    edited(BODY)
    assert prepare(ws, shas["m3"], shas["head"], "--release") == 0
    return ws, shas, bin_dir


def judged_by(*findings: dict, earlier: list[dict], value: str = "ready") -> dict:
    """The judge's `submit_verdict` with the states of the findings of the run before."""
    call = submitted(value, findings)
    call["input"]["earlier"] = earlier
    return call


def state(number: int, value: str, carried: int | None = None, reason: str = "") -> dict:
    return {"number": number, "state": value, "finding": carried, "reason": reason}


def review_of(ws: Path, tmp_path: Path) -> tuple[int, dict]:
    out = tmp_path / "verdict.json"
    review = ws / ".review"
    code = fr.main(["review", "--workspace", str(ws), "--review", str(review), "--out", str(out)])
    return code, json.loads(out.read_text())


# --- the four cases ------------------------------------------------------------------------------


def test_an_edit_of_the_description_at_a_judged_head_judges_the_description_alone(
    tmp_path: Path, gh, actions, edited
) -> None:
    """The material holds the description, the documents and the findings of the run before,
    and no diff, no log, no lines and no checks: nothing of the range is judged again."""
    ws, shas, bin_dir = described(tmp_path, gh, edited, [RANGE, DESCRIBED])
    review = ws / ".review"
    assert {path.name for path in review.iterdir()} == REVIEW_FILES
    meta = meta_of(ws)
    assert meta["edit"] == {"case": "description", "changed": ["body"], "from_first": False}
    assert (meta["head"], meta["release"], meta["version"]) == (shas["head"], True, "0.2.0")
    earlier = json.loads((review / "earlier.json").read_text())
    assert earlier["head"] == shas["head"]
    assert [item["text"] for item in earlier["findings"]] == ["Three departs.", DESCRIBED["text"]]
    summary = " ".join(summary_of(actions))
    assert (
        "conventions: an edit of the description at the head that the run before judged, with the "
        "base and the kind that it judged: the review judges the description alone, since the "
        "description is not what that run judged, and the findings of that run that the edit did "
        "not touch stand as it gave them"
    ) in summary
    # No run of the line is read: the range is not judged again.
    assert not [call for call in stub_gh.calls(bin_dir) if "check-runs" in " ".join(call)]
    assert "review=true" in actions["output"].read_text().splitlines()


@pytest.mark.parametrize(
    ("title", "before", "labels", "version"),
    [
        ("0.2.0 Release", " 0.2.0 Release ", (), "0.2.0"),
        ("Ship the next version", "Ship it", ("release",), None),
    ],
)
def test_an_edit_of_the_title_alone_on_a_release_pr_lets_the_verdict_stand(
    tmp_path: Path,
    gh,
    actions,
    edited,
    api,
    monkeypatch: pytest.MonkeyPatch,
    title: str,
    before: str,
    labels: tuple[str, ...],
    version: str | None,
) -> None:
    """No model call: the review gives the verdict and the findings that the comment gives on
    this head, and the Verdict step decides the check by them and posts nothing."""
    ws, shas = make_release(tmp_path)
    judged = record(shas["m3"], title=before, version=version)
    comment = recorded(pr_body(shas["head"], "not ready", [RANGE, DESCRIBED]), judged)
    bin_dir = gh(answers(view=pull_request([comment], title=title)))
    edited({"title": {"from": before}}, title=title, labels=labels)
    assert prepare(ws, shas["m3"], shas["head"], "--release") == 0
    assert meta_of(ws)["edit"]["case"] == "stands"
    assert not (ws / ".review" / "diff.patch").exists()
    assert (
        "conventions: an edit of the title at the head that the run before judged, with the base, "
        "the kind and the description that it judged: no review, and that run's verdict, not "
        "ready, stands"
    ) in " ".join(summary_of(actions))
    client = api()
    code, verdict = review_of(ws, tmp_path)
    assert client.messages.requests == []
    assert (code, verdict["verdict"]) == (1, "not ready")
    assert [item["text"] for item in verdict["findings"]] == ["Three departs.", DESCRIBED["text"]]
    assert verdict["range"]["edit"]["case"] == "stands"
    assert verdict["turns"] == 0
    stub_gh.install(bin_dir, answers(view=pull_request([comment], title=title)))
    for name, value in (("PR", "7"), ("REPO", REPO), ("HEAD_SHA", shas["head"])):
        monkeypatch.setenv(name, value)
    monkeypatch.setenv("RESULT_FILE", str(tmp_path / "verdict.json"))
    assert fr.main(["verdict"]) == 1
    assert stub_gh.calls(bin_dir) == []
    assert (
        "conventions: the verdict of the run before on this head, not ready, stands after an edit "
        "of the title, and its comment stays"
    ) in " ".join(summary_of(actions))


PUSH = "which the review judges as a push does"
# What changed, the run before's record where it is not the pull request's now, and why (fix round
# 1 of #204): an earlier base is an edit of the base whose run an edit of the description canceled.
PUSHES = {
    "base": (
        {"base": {"ref": {"from": "release-0.1"}, "sha": {"from": "a" * 40}}},
        {},
        f"an edit of the base, {PUSH}: the base is not the one that the run before judged",
    ),
    "an earlier base": (
        BODY,
        {"base": "m2", "body": BEFORE},
        f"an edit of the description, {PUSH}: the base is not the one that the run before judged",
    ),
    "release": (
        {"title": {"from": "feat: the next version"}},
        {"title": "feat: the next version", "release": False, "version": None},
        (
            f"an edit of the title, {PUSH}: the pull request is a release where the run before "
            "judged none, or none where it judged one"
        ),
    ),
    "version": (
        {"title": {"from": "0.1.9 Release"}},
        {"title": "0.1.9 Release", "version": "0.1.9"},
        (
            f"an edit of the title, {PUSH}: the version of the release is not the one that the "
            "run before judged, and it sets where the range starts"
        ),
    ),
}


@pytest.mark.parametrize("case", sorted(PUSHES))
def test_an_edit_of_the_base_or_of_what_a_release_is_judges_as_a_push(
    tmp_path: Path, gh, actions, edited, case: str
) -> None:
    changes, given, why = PUSHES[case]
    ws, shas = make_release(tmp_path)
    fields = {key: value for key, value in given.items() if key != "base"}
    judged = record(shas[given.get("base", "m3")], **fields)
    gh(answers(view=pull_request([recorded(pr_body(shas["head"], "not ready", [RANGE]), judged)])))
    edited(changes)
    assert prepare(ws, shas["m3"], shas["head"], "--release") == 0
    assert "edit" not in meta_of(ws)
    assert (ws / ".review" / "diff.patch").exists()
    assert f"conventions: {why}" in " ".join(summary_of(actions))


def test_an_edit_of_the_title_after_a_description_that_no_run_judged_judges_it(
    tmp_path: Path, gh, actions, edited
) -> None:
    """The run of an edit of the description was canceled by the edit of the title after it: the
    comment records the description before both, so this run judges the description, though its
    own event names the title alone."""
    ws, shas = make_release(tmp_path)
    comment = recorded(pr_body(shas["head"], "ready", []), record(shas["m3"], body=BEFORE))
    gh(answers(view=pull_request([comment])))
    edited({"title": {"from": " 0.2.0 Release"}})
    assert prepare(ws, shas["m3"], shas["head"], "--release") == 0
    assert meta_of(ws)["edit"] == {"case": "description", "changed": ["body"], "from_first": False}
    assert (
        "conventions: an edit of the title at the head that the run before judged, with the base "
        "and the kind that it judged: the review judges the description alone, since the "
        "description is not what that run judged"
    ) in " ".join(summary_of(actions))


def test_the_label_release_set_after_a_plain_run_judges_as_a_push(
    tmp_path: Path, gh, actions, edited
) -> None:
    """Under the mode `all` a plain run judged the head, and the label `release` came after it,
    which starts no run. The Gate makes the run of the edit after it a release's, which judges as
    a push does, from the last release tag."""
    title = "feat: a change"
    gate = tmp_path / "gate"
    gate.mkdir()
    done = run_step("Gate", gate_env(gate, mode="all", title=title, labels=("release",)))
    outputs = dict(line.split("=", 1) for line in (gate / "output.txt").read_text().split())
    assert (done.returncode, outputs["run"], outputs["release"]) == (0, "true", "true")
    ws, shas = make_release(tmp_path)
    judged = record(shas["m3"], title=title, release=False, version=None)
    comment = recorded(pr_body(shas["head"], "ready", []), judged)
    gh(answers(view=pull_request([comment], title=title)))
    edited(BODY, title=title, labels=("release",))
    assert prepare(ws, shas["m3"], shas["head"], "--release") == 0
    meta = meta_of(ws)
    assert "edit" not in meta
    assert (meta["release"], meta["tag"]) == (True, "v0.1.0")
    assert (
        f"conventions: an edit of the description, {PUSH}: the pull request is a release where "
        "the run before judged none, or none where it judged one"
    ) in " ".join(summary_of(actions))


PYPROJECT = '[project]\nname = "pkg"\nversion = "0.2.0"\n'


def test_a_release_pr_whose_title_names_no_version_reads_it_from_the_head(
    tmp_path: Path, gh, actions, edited
) -> None:
    """The run of an edit reads the version as the run of a push does, by one function: from the
    title, else from the head's `pyproject.toml`."""
    ws, shas = make_release(tmp_path)
    head = commit(ws, {"pyproject.toml": PYPROJECT}, "release: the version")
    assert fr.shipped_version("Ship it", ws, head) == ("0.2.0", "the head's pyproject.toml")
    assert fr.shipped_version("0.2.1 Release", ws, head) == ("0.2.1", "the title")
    judged = record(shas["m3"], title="Ship it", body=BEFORE)
    gh(answers(view=pull_request([recorded(pr_body(head, "ready", []), judged)], title="Ship it")))
    edited(BODY, title="Ship it", labels=("release",))
    assert prepare(ws, shas["m3"], head, "--release") == 0
    meta = meta_of(ws)
    assert (meta["edit"]["case"], meta["version"]) == ("description", "0.2.0")
    assert meta["judged"] == record(shas["m3"], title="Ship it")


def test_an_edit_that_changed_none_of_the_three_lets_the_verdict_stand(
    tmp_path: Path, gh, actions, edited
) -> None:
    """GitHub's event of an edit may name nothing the check reads: where the title, the
    description and the base are the ones judged, the verdict stands, on a plain pull request
    too."""
    title = "feat: a change"
    ws, shas = make_release(tmp_path)
    judged = record(shas["m3"], title=title, release=False, version=None)
    gh(
        answers(
            view=pull_request([recorded(pr_body(shas["head"], "ready", []), judged)], title=title)
        )
    )
    edited({}, title=title)
    assert prepare(ws, shas["m3"], shas["head"]) == 0
    assert meta_of(ws)["edit"]["case"] == "stands"
    assert (
        "conventions: an edit that changed neither the title, the description nor the base at the "
        "head that the run before judged, with the base, the kind and the description that it "
        "judged: no review, and that run's verdict, ready, stands"
    ) in " ".join(summary_of(actions))


@pytest.mark.parametrize("comments", ["none", "another head"])
def test_an_edit_at_a_head_without_a_verdict_judges_as_a_push(
    tmp_path: Path, gh, actions, edited, comments: str
) -> None:
    ws, shas = make_release(tmp_path)
    given = [] if comments == "none" else [pr_comment(pr_body(shas["m3"], "ready", []))]
    gh(answers(view=pull_request(given)))
    edited(BODY)
    assert prepare(ws, shas["m3"], shas["head"], "--release") == 0
    assert "edit" not in meta_of(ws)
    assert (ws / ".review" / "diff.patch").exists()
    assert (
        "conventions: an edit of the description, which the review judges as a push does: no "
        "comment of the check gives a verdict on this head"
    ) in " ".join(summary_of(actions))


# --- the description's review --------------------------------------------------------------------


def test_the_judge_of_a_description_is_told_what_it_judges_and_keeps_the_range(
    tmp_path: Path, gh, actions, edited, api
) -> None:
    """Its instructions are a pull request's with a paragraph after them, its first message its
    own, and its states take `kept`: a kept finding stands as the run before gave it, after the
    description's own findings, and blocks where it blocked."""
    ws, shas, _bin = described(tmp_path, gh, edited, [RANGE, DESCRIBED, COMMITTED])
    earlier = [state(1, "kept"), state(2, "fixed"), state(3, "kept")]
    client = api(message([judged_by(NEW, earlier=earlier)]))
    code, verdict = review_of(ws, tmp_path)
    request = client.messages.requests[0]
    system = request["system"][0]["text"]
    assert system.startswith(fr.INSTRUCTIONS.format(review=".review", max_turns=fr.MAX_TURNS))
    assert "This review judges the description alone" in system
    first = request["messages"][0]["content"]
    assert first.startswith(
        f"Review the description of the release pull request {REPO}#7: base {shas['m3']}, head "
        f"{shas['head']}. It releases version 0.2.0. An edit changed the description at the head "
        "that the run before judged, and the range up to it is not judged again."
    )
    assert "The run before gave 3 findings: `.review/earlier.json` holds them" in first
    tool = request["tools"][-1]["input_schema"]["properties"]["earlier"]["items"]
    assert tool["properties"]["state"]["enum"] == ["fixed", "decided", "open", "kept"]
    assert fr.TOOLS[-1]["input_schema"]["properties"]["earlier"]["items"]["properties"]["state"][
        "enum"
    ] == ["fixed", "decided", "open"]
    assert (code, verdict["verdict"]) == (1, "not ready")
    texts = [(item["text"], item["blocking"], item.get("kept")) for item in verdict["findings"]]
    assert texts == [
        (NEW["text"], False, None),
        ("Three departs.", True, True),
        (COMMITTED["text"], False, True),
    ]
    states = [(item["state"], item["finding"]) for item in verdict["earlier"]["findings"]]
    assert states == [("kept", 2), ("fixed", None), ("kept", 3)]
    assert verdict["range"]["edit"] == {
        "case": "description",
        "changed": ["body"],
        "from_first": False,
    }
    assert "built" not in verdict["range"]
    # What it judged, which its comment records (fix round 1 of #204).
    assert verdict["judged"] == meta_of(ws)["judged"] == record(shas["m3"])


def test_a_description_whose_edit_fixed_its_finding_is_ready(
    tmp_path: Path, gh, actions, edited, api
) -> None:
    ws, _shas, _bin = described(tmp_path, gh, edited, [DESCRIBED])
    api(message([judged_by(earlier=[state(1, "fixed")])]))
    code, verdict = review_of(ws, tmp_path)
    assert (code, verdict["verdict"], verdict["findings"]) == (0, "ready", [])
    assert verdict["range"]["edit"]["case"] == "description"
    assert [item["state"] for item in verdict["earlier"]["findings"]] == ["fixed"]


@pytest.mark.parametrize(
    ("given", "answer"),
    [
        (
            judged_by(finding(file="README.md", line=None), earlier=[state(1, "kept")]),
            "a finding of the description names no file",
        ),
        (
            judged_by(earlier=[state(1, "fixed")]),
            "a finding of the run before that names a file is on the range: its state is kept",
        ),
        (
            judged_by(earlier=[state(1, "kept", 1)]),
            "finding must be null unless the state is open",
        ),
    ],
)
def test_a_verdict_that_judges_the_range_again_is_refused(
    tmp_path: Path, gh, actions, edited, api, given: dict, answer: str
) -> None:
    ws, _shas, _bin = described(tmp_path, gh, edited, [RANGE])
    client = api(message([given]), message([judged_by(earlier=[state(1, "kept")])]))
    code, verdict = review_of(ws, tmp_path)
    result = client.messages.requests[1]["messages"][-1]["content"][0]
    assert result["is_error"] is True
    assert result["content"] == f"invalid verdict: {answer}; call submit_verdict again"
    assert (code, verdict["verdict"]) == (1, "not ready")


# --- the comment ----------------------------------------------------------------------------------


HEAD = "c" * 40


def description_result(*, from_first: bool = False) -> dict:
    kept = {**RANGE, "quote": RULE, "kept": True}
    return {
        "verdict": "not ready",
        "findings": [NEW, kept],
        "range": {
            "release": True,
            "since": None,
            "tag": None,
            "edit": {"case": "description", "changed": ["body"], "from_first": from_first},
        },
        "documents": LABELS,
        "earlier": {
            "head": HEAD,
            "findings": [
                {**RANGE, "quote": RULE, "state": "kept", "finding": 2, "reason": ""},
                {**DESCRIBED, "state": "fixed", "finding": None, "reason": ""},
            ],
        },
    }


def test_the_comment_says_it_judged_the_description_and_what_it_kept() -> None:
    body, ready = fr.verdict_comment(description_result(), REPO, HEAD)
    assert not ready
    lines = body.splitlines()
    assert lines[1] == f"**Blocked.** 2 findings, 1 blocking, at {URL}{HEAD}."
    assert lines[3] == (
        "Judged: the description alone, after an edit of the description, against 2 documents of "
        "`README.md` on `main`."
    )
    # Where it may judge otherwise than the run before (.github#207, test_both_modes.py).
    assert lines[5].startswith("Not read:")
    assert lines[7] == (
        "Kept: 1 finding of the run before on this head, which the edit did not touch, as that "
        "run gave it."
    )
    assert lines[9].startswith("New: 1 finding, none blocking,")
    assert f"1. **the pull request** {NEW['text']} Blocks: no." in lines
    assert (
        f"2. **{DOCUMENT}** Three departs. `src/pkg/three.py:1`. Blocks: yes. Kept from the run "
        "before."
    ) in lines
    assert f"   > {RULE}" in lines
    assert f"The run before judged {URL}{HEAD} and gave 2 findings:" in lines
    assert f"1. **{DOCUMENT}** Three departs. `src/pkg/three.py:1`. Kept: finding 2 above." in lines
    assert f"2. **the pull request** {DESCRIBED['text']} Fixed." in lines
    run = fr.run_state(body)
    assert run is not None
    assert (run.head, [item["text"] for item in run.findings]) == (
        HEAD,
        [NEW["text"], "Three departs."],
    )
    assert (run.ready, run.from_first) == (False, False)
    assert "Built on:" not in body


def test_the_comment_records_what_its_run_judged() -> None:
    """A run of the pull request records it (fix round 1 of #204), a run of the range and a
    verdict file of the form before record nothing."""
    judged = record("b" * 40)
    own = {**description_result(), "range": {"release": True, "since": "a" * 40, "tag": "v0.1.0"}}
    for result in (description_result(), own):
        body, _ready = fr.verdict_comment({**result, "judged": judged}, REPO, HEAD)
        assert run_of(body)["judged"] == judged
    body, _ready = fr.verdict_comment(description_result(), REPO, HEAD)
    assert "judged" not in run_of(body)
    of_range = {
        "verdict": "ready",
        "findings": [],
        "range": {"kind": "range", "commit": HEAD, "since": "a" * 40, "tag": "v0.1.0"},
        "documents": LABELS,
        "judged": judged,
    }
    body, _ready = fr.verdict_comment(of_range, REPO, HEAD)
    assert "judged" not in run_of(body)


def test_the_comment_of_a_first_releases_description_keeps_its_whole_package() -> None:
    """A later push of a first release builds on a run that judged its whole package alone: the
    description's run judged the head that such a run judged, and its hidden line says so too."""
    body, _ready = fr.verdict_comment(description_result(from_first=True), REPO, HEAD)
    run = fr.run_state(body)
    assert run is not None
    assert run.from_first is True


def test_the_comment_of_an_edit_of_the_title_and_the_description_names_both() -> None:
    result = description_result()
    result["range"]["edit"]["changed"] = ["title", "body"]
    body, _ready = fr.verdict_comment(result, REPO, HEAD)
    assert "Judged: the description alone, after an edit of the title and the description, " in body


# --- a comment of every earlier form --------------------------------------------------------------


MARKED = {
    **RANGE,
    "quote": RULE,
    "quote_test": {"whole": True, "written": True, "named": True},
    "mark": "line changed",
}
UNQUOTED = finding(file="src/pkg/three.py", line=1, blocking=False, text="Three departs.")


def before_quotes(head: str) -> str:
    """A comment of the form before step 6 of .github 0.5.0: findings without a quote."""
    return pr_body(head, "ready", [UNQUOTED])


def before_the_run_line(head: str) -> str:
    """A comment of the form before .github#95: no hidden line, no run this one reads."""
    return (
        f"<!-- style: reviews/conventions -->\n**Findings.** 1 finding, none blocking, at {head}.\n"
    )


UNRECORDED = "the comment of the run before records nothing of what it judged"
# Each form's comment, how the run of an edit of the description after it judges, and why. A
# comment before fix round 1 of #204 records nothing of what its run judged.
FORMS = {
    "fix round 1 of #204": (
        lambda shas: recorded(
            pr_body(shas["head"], "not ready", [MARKED]), record(shas["m3"], body=BEFORE)
        ),
        "description",
        "the review judges the description alone",
    ),
    "steps 2 to 5": (
        lambda shas: pr_comment(pr_body(shas["head"], "not ready", [MARKED])),
        None,
        UNRECORDED,
    ),
    "before the quote": (lambda shas: pr_comment(before_quotes(shas["head"])), None, UNRECORDED),
    "before the run line": (
        lambda shas: pr_comment(before_the_run_line(shas["head"])),
        None,
        "no comment of the check gives a verdict on this head",
    ),
}


@pytest.mark.parametrize("form", sorted(FORMS))
def test_an_edit_after_a_comment_of_each_earlier_form(
    tmp_path: Path, gh, actions, edited, form: str
) -> None:
    write, case, why = FORMS[form]
    ws, shas = make_release(tmp_path)
    gh(answers(view=pull_request([write(shas)])))
    edited(BODY)
    assert prepare(ws, shas["m3"], shas["head"], "--release") == 0
    assert meta_of(ws).get("edit", {}).get("case") == case
    assert why in " ".join(summary_of(actions))
    if case is None:
        assert (ws / ".review" / "diff.patch").exists()
        return
    earlier = json.loads((ws / ".review" / "earlier.json").read_text())
    assert [(item["file"], item["text"]) for item in earlier["findings"]] == [
        ("src/pkg/three.py", "Three departs.")
    ]


def test_an_edit_after_a_first_releases_comment_of_step_4_keeps_its_whole_package(
    tmp_path: Path, gh, actions, edited
) -> None:
    ws, shas = make_first_release(tmp_path, rounds=2)
    body = first_release_body(shas["head"], shas["first"], "ready", [])
    now = "since no release tag before this release is reachable from the head"
    before = body.replace(now, "since no release tag is reachable from the base")
    judged = record(shas["m2"], title="0.1.0 Release", body=BEFORE, version="0.1.0")
    for comment in (body, before):
        gh(answers(view=pull_request([recorded(comment, judged)], title="0.1.0 Release")))
        edited(BODY, title="0.1.0 Release")
        assert prepare(ws, shas["m2"], shas["head"], "--release") == 0
        assert meta_of(ws)["edit"] == {
            "case": "description",
            "changed": ["body"],
            "from_first": True,
        }


# --- the edit of a merged pull request (.github#140) ----------------------------------------------


@pytest.mark.parametrize("title", ["feat: a change", "0.7.4 Release"])
def test_the_gate_skips_a_merged_pull_request(tmp_path: Path, title: str) -> None:
    """An edit after the merge starts no review, so it never takes the comment of the range, the
    last that the check wrote on the merged pull request, for the pull request's own."""
    env = gate_env(tmp_path, mode="all", title=title)
    env["GITHUB_EVENT_PATH"] = str(event(tmp_path / "event.json", BODY, title=title, merged=True))
    done = run_step("Gate", env)
    assert done.returncode == 0
    outputs = dict(line.split("=", 1) for line in (tmp_path / "output.txt").read_text().split())
    assert outputs["run"] == "false"
    assert (
        "conventions: a merged pull request gets no review: an edit after its merge judges "
        "nothing (.github#140)"
    ) in (tmp_path / "summary.md").read_text()
    env["GITHUB_EVENT_PATH"] = str(event(tmp_path / "event.json", BODY, title=title))
    done = run_step("Gate", env)
    outputs = dict(line.split("=", 1) for line in (tmp_path / "output.txt").read_text().split())
    assert (done.returncode, outputs["run"]) == (0, "true")


# --- the dry run ----------------------------------------------------------------------------------


def dry_run(tmp_path: Path, gh, monkeypatch: pytest.MonkeyPatch, findings: list[dict]):
    """A dry run's clone of the release pull request, and the verdict file of a run before."""
    source, shas = make_release(tmp_path)

    def clone(repo: str, pr: int, sha: str, workdir: Path) -> None:
        git(tmp_path, "clone", "-q", str(source), str(workdir))
        git(workdir, "checkout", "-q", "--detach", sha)

    monkeypatch.setattr(fr, "clone_pull_request", clone)
    view = {**pull_request([]), "baseRefOid": shas["m3"], "headRefOid": shas["head"], "labels": []}
    bin_dir = gh(answers(view=view))
    earlier = tmp_path / "earlier.json"
    earlier.write_text(
        json.dumps(
            {
                "verdict": "not ready",
                "findings": findings,
                "repo": REPO,
                "pr": 7,
                "head": shas["head"],
                "range": {"release": True, "since": "a" * 40, "tag": "v0.1.0"},
            }
        )
    )
    return shas, bin_dir, earlier


def test_a_dry_run_plays_an_edit_of_the_description(
    tmp_path: Path, gh, api, monkeypatch: pytest.MonkeyPatch, capsys
) -> None:
    _shas, bin_dir, earlier = dry_run(tmp_path, gh, monkeypatch, [RANGE, DESCRIBED])
    client = api(message([judged_by(NEW, earlier=[state(1, "kept"), state(2, "fixed")])]))
    args = ["dry-run", "--repo", REPO, "--pr", "7", "--earlier", str(earlier), "--edited", "body"]
    assert fr.main(args) == 1
    assert len(client.messages.requests) == 1
    first = client.messages.requests[0]["messages"][0]["content"]
    assert first.startswith(f"Review the description of the release pull request {REPO}#7: ")
    out = capsys.readouterr().out
    assert "src/pkg/three.py:1 [blocking]" in out
    assert "Kept: finding 2 above." in out
    assert stub_gh.written(bin_dir) == []


def test_a_dry_run_plays_an_edit_of_the_title_with_no_model_call(
    tmp_path: Path, gh, api, monkeypatch: pytest.MonkeyPatch, capsys
) -> None:
    _shas, _bin, earlier = dry_run(tmp_path, gh, monkeypatch, [RANGE])
    client = api()
    args = ["dry-run", "--repo", REPO, "--pr", "7", "--earlier", str(earlier), "--edited", "title"]
    assert fr.main(args) == 1
    assert client.messages.requests == []
    assert "conventions: verdict=not ready findings=1 blocking=1 turns=0" in capsys.readouterr().out


def test_a_dry_run_that_plays_an_edit_judged_as_a_push_stops_before_the_judge(
    tmp_path: Path, gh, api, monkeypatch: pytest.MonkeyPatch, capsys
) -> None:
    """Where the run before judged another head, the edit judges as a push does: a dry run
    without `--edited` is that review, so this one makes no call."""
    shas, _bin, earlier = dry_run(tmp_path, gh, monkeypatch, [RANGE])
    data = json.loads(earlier.read_text())
    earlier.write_text(json.dumps({**data, "head": shas["m3"]}))
    client = api()
    args = ["dry-run", "--repo", REPO, "--pr", "7", "--earlier", str(earlier), "--edited", "body"]
    assert fr.main(args) == 2
    assert client.messages.requests == []
    assert (
        "conventions: the edit that --edited plays judges as a push does, as a dry run without "
        "--edited does; no review"
    ) in capsys.readouterr().out


def test_a_dry_run_of_a_merged_pull_request_reads_no_run_before(
    tmp_path: Path, gh, api, monkeypatch: pytest.MonkeyPatch, capsys
) -> None:
    """The check's last comment on a merged pull request may be the range's, which the run on the
    merge commit wrote, as the Gate skips the pull request: a dry run without `--earlier` reads no
    run before from the comments and says so (fix round 1 of #204)."""
    source, shas = make_line(tmp_path)

    def clone(repo: str, pr: int, sha: str, workdir: Path) -> None:
        git(tmp_path, "clone", "-q", str(source), str(workdir))
        git(workdir, "checkout", "-q", "--detach", sha)

    monkeypatch.setattr(fr, "clone_pull_request", clone)
    own = pr_comment(pr_body(shas["three"], "ready", []))
    of_range = pr_comment(range_body(shas["m3"], "not ready", [RANGE]))
    view = {
        **pull_request([own, of_range], title="0.5.0 Step 13: a step"),
        "baseRefOid": shas["m2"],
        "headRefOid": shas["three"],
        "labels": [],
        "state": "MERGED",
    }
    gh(answers(view=view))
    client = api(message([submitted("ready")]))
    workdir = tmp_path / "clone"
    args = ["dry-run", "--repo", REPO, "--pr", "13", "--workdir", str(workdir), "--main", "main"]
    assert fr.main(args) == 0
    out = capsys.readouterr().out
    assert (
        "conventions: the pull request is merged, and the check's last comment on it may be the "
        "range's, so the dry run reads no run before from its comments (.github#140)"
    ) in out
    assert f"the run before judged {shas['m3']}" not in out
    assert not (workdir / ".review" / "earlier.json").exists()
    assert "The run before" not in client.messages.requests[0]["messages"][0]["content"]


def test_a_dry_run_of_a_range_plays_no_edit(capsys) -> None:
    with pytest.raises(SystemExit):
        fr.main(["dry-run", "--repo", REPO, "--commit", HEAD, "--edited", "body"])
    assert "--edited plays an edit of a pull request, not --commit" in capsys.readouterr().err


# --- the README -----------------------------------------------------------------------------------


def test_the_readme_says_what_an_edit_judges() -> None:
    text = " ".join((ROOT / "README.md").read_text().split())
    for sentence in (
        (
            "**An edit** (https://github.com/xippios/.github/issues/140): a run that an edit "
            "starts reads what the edit changed from its event,"
        ),
        "the run judges the description alone against the documents",
        "the run makes no model call, the verdict stands and the comment stays",
        "the run judges as the run of a push does",
        "A merged pull request gets no review",
        "`--edited body` or `--edited title`",
        # Fix round 1 of #204.
        "the comment's hidden line records what the run judged",
        "An edit that changed neither the title, the description nor the base",
        "the next run that judges the range reads a decision on a finding that names a file",
        "A dry run of a merged pull request without `--earlier` reads no run before",
    ):
        assert sentence in text, sentence


# --- what stands for any other run ----------------------------------------------------------------


def test_any_other_event_is_judged_as_before(tmp_path: Path, gh, actions, edited) -> None:
    """A push, an opening or a reopening carries no edit: the run is the one before the step."""
    ws, shas = make_release(tmp_path)
    gh(answers(view=pull_request([pr_comment(pr_body(shas["head"], "not ready", [RANGE]))])))
    edited({}, action="synchronize")
    assert prepare(ws, shas["m3"], shas["head"], "--release") == 0
    assert "edit" not in meta_of(ws)
    # What it judges, which its comment records for the run of an edit (fix round 1 of #204).
    assert meta_of(ws)["judged"] == record(shas["m3"])
    assert not [line for line in summary_of(actions) if "an edit" in line]


def test_the_event_of_an_edit_reads_as_github_writes_it() -> None:
    """The keys of the event `pull_request` of the type `edited` as GitHub's schema names them,
    the base's `ref` and `sha` among them: the event names what the edit changed, and the event
    of any other type no edit (the review's probe of #204)."""
    payload = {
        "action": "edited",
        "number": 7,
        "changes": {
            "title": {"from": "0.1.9 Release"},
            "body": {"from": "Before."},
            "base": {"ref": {"from": "release-0.1"}, "sha": {"from": "a" * 40}},
        },
        "pull_request": {
            "title": "0.2.0 Release",
            "body": "Now.",
            "merged": False,
            "labels": [{"id": 1, "name": "Release", "color": "ffffff"}],
        },
    }
    assert fr.edit_of(payload).changed == ("title", "body", "base")
    assert fr.edit_of({**payload, "changes": {}}).changed == ()
    assert fr.edit_of({**payload, "action": "synchronize"}) is None


def test_kept_is_no_state_of_a_review_that_judges_the_range(
    tmp_path: Path, gh, actions, api
) -> None:
    ws, shas = make_release(tmp_path)
    gh(answers(view=pull_request([pr_comment(pr_body(shas["m3"], "ready", [COMMITTED]))])))
    assert prepare(ws, shas["m3"], shas["head"], "--release") == 0
    client = api(
        message([judged_by(earlier=[state(1, "kept")])]),
        message([judged_by(earlier=[state(1, "fixed")])]),
    )
    code, _verdict = review_of(ws, tmp_path)
    result = client.messages.requests[1]["messages"][-1]["content"][0]
    assert result["content"].startswith("invalid verdict: state must be fixed, decided or open")
    assert code == 0
