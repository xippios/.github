"""A first release and a package without a tag are judged whole (step 4 of .github 0.6.0).

Where no release tag is reachable from the base, the review of a release pull request judges
every commit from the first commit to the head, the whole tree that a first release ships, and no
longer the pull request's own diff alone, so a new repository's code is read once before it
releases (.github#177). It builds on its own run before alone, and only on one that judged from
the first commit too: a run on a merge in a repository without a tag judged that merge's change
against its first parent and not what came before it (.github#138), so a first release does not
narrow its range by it. A run of the form before this step judged the pull request's own diff:
its findings get their states, and its head is not built on.

The comment of a run says which commits it judged, and no longer says "the whole range" where it
judged one pull request's change; a run still reads and builds on a comment of the form before.

The tests run the script's commands on real temporary git repositories, with a fake Messages
client and the stub `gh` (stub_gh.py); no test needs a key or the network."""

import json
import os
from pathlib import Path

import conventions as fr
import pytest
import stub_gh
from test_built_on import (
    FIRST_FILES,
    MARKER,
    REPO,
    answers,
    checked,
    comment_of,
    commit,
    git,
    judged,
    merge,
    meta_of,
    pr_comment,
    prepare,
    pull_request,
    range_prepare,
    summary_of,
)
from test_range_review import finding

ROOT = Path(__file__).resolve().parents[2]
URL = f"https://github.com/{REPO}/commit/"
FIRST_RELEASE = (
    "Judged: every commit from the first commit {root} to the head, the whole tree that the "
    "first release ships, since no release tag is reachable from the base, against 2 documents "
    "of `README.md` on `main`."
)
FIRST_NONE = (
    "Built on: nothing. No run before judged a commit of this range, so every commit from the "
    "first one was judged."
)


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


def make_first_release(root: Path, *, rounds: int = 1) -> tuple[Path, dict[str, str]]:
    """A repository without a release tag: its first commit, two steps merged by #11 and #12,
    and a release branch from the last merge with ``rounds`` commits, checked out at the head."""
    ws = root / "ws"
    ws.mkdir()
    git(ws, "init", "-q", "-b", "main")
    shas = {"first": commit(ws, FIRST_FILES, "feat: the first commit")}
    shas["one"], shas["m1"] = merge(ws, "step-1", 11, {"src/pkg/gateway.py": "GATEWAY = 1\n"})
    shas["two"], shas["m2"] = merge(ws, "step-2", 12, {"src/pkg/kit.py": "KIT = 2\n"})
    git(ws, "checkout", "-q", "-b", "release", shas["m2"])
    for number in range(1, rounds + 1):
        shas[f"rel{number}"] = commit(
            ws, {"CHANGELOG.md": f"## [0.1.0]\n\n- Round {number}.\n"}, f"release: round {number}"
        )
    shas["head"] = shas[f"rel{rounds}"]
    git(ws, "checkout", "-q", "--detach", shas["head"])
    return ws, shas


def first_release_body(head: str, root: str, verdict: str, findings: list[dict]) -> str:
    """The comment of a first release's own review of ``head``, from the first commit ``root``."""
    range_ = {"release": True, "since": None, "tag": None, "root": root, "built": None}
    return comment_of({**range_, "unread": False}, verdict, findings, head=head)


# The comment of a release pull request without a tag as step 3 of .github 0.6.0 wrote it: the
# pull request's own diff, and a hidden line that names no first commit.
def step_three_body(head: str, findings: list[dict]) -> str:
    run = {"head": head, "findings": [fr.finding_fields(f) for f in findings]}
    blob = json.dumps(run, ensure_ascii=True, separators=(",", ":"))
    lead = "**Blocked.** 1 finding, 1 blocking" if findings else "**Approved.** No findings"
    return (
        f"{MARKER}\n{lead} at {URL}{head}.\n\n"
        "Judged: the pull request's own diff, since no release tag is reachable from the base, "
        "against 2 documents of `README.md` on `main`.\n\n"
        "Built on: nothing. No run before judged a commit of this range, so the whole range was "
        "judged.\n\n"
        f"<!-- conventions-run: {blob} -->\n"
    )


# --- a first release (.github#177) -------------------------------------------------------------


def test_a_first_release_judges_every_commit_from_the_first_one(
    tmp_path: Path, gh, actions: dict[str, Path]
) -> None:
    """Proof 3's case: the steps that hold the code merged before the release, and no run read
    them. The release judges the head's whole tree against the empty tree, its log every commit,
    and reads no check of the line, since no run there judged from the first commit."""
    ws, shas = make_first_release(tmp_path)
    bin_dir = gh(answers(judged(shas["m2"], 12, "ready", []), view=pull_request([])))
    assert prepare(ws, shas["m2"], shas["head"], "--release") == 0
    review = ws / ".review"
    diff = (review / "diff.patch").read_text()
    for text in ("+GATEWAY = 1", "+KIT = 2", "b/README.md", "b/docs/conventions.md", "CHANGELOG"):
        assert text in diff, text
    log = (review / "log.txt").read_text()
    for subject in ("feat: the first commit", "feat: step-1", "feat: step-2", "release: round 1"):
        assert subject in log, subject
    meta = meta_of(ws)
    assert (meta["release"], meta["tag"], meta["since"]) == (True, None, None)
    assert meta["root"] == shas["first"]
    assert meta["built"] is None
    assert checked(bin_dir) == []
    assert summary_of(actions)[0] == (
        "conventions: a first release: no release tag is reachable from the base, so the review "
        f"judges every commit from the first commit {shas['first']} to the head"
    )
    material = fr.load_material(ws, review)
    assert material.root == shas["first"]
    text = fr.first_message(material)["content"]
    assert text.startswith(
        f"Review the release pull request {REPO}#7: base {shas['m2']}, head {shas['head']}. It "
        "releases version 0.2.0. No release tag is reachable from the base, so this is a first "
        f"release, and the range is every commit up to the head, from the first commit "
        f"{shas['first']}: the diff prepared for you holds the head's whole tree against the "
        "empty tree, everything the release ships."
    )


def test_a_first_release_builds_on_its_own_run_before_from_the_first_commit(
    tmp_path: Path, gh, actions: dict[str, Path]
) -> None:
    """A later push of the release: the run before judged from the first commit, so the commits
    after its head are judged, and its findings get their states."""
    ws, shas = make_first_release(tmp_path, rounds=2)
    before = finding(file="CHANGELOG.md", line=1, blocking=True, text="The section is thin.")
    body = first_release_body(shas["rel1"], shas["first"], "not ready", [before])
    bin_dir = gh(answers(view=pull_request([pr_comment(body)])))
    assert prepare(ws, shas["m2"], shas["head"], "--release") == 0
    meta = meta_of(ws)
    assert meta["built"] == {
        "commit": shas["rel1"],
        "ready": False,
        "run": None,
        "by": "pull request",
    }
    assert (meta["since"], meta["root"]) == (shas["rel1"], shas["first"])
    assert checked(bin_dir) == []
    diff = (ws / ".review" / "diff.patch").read_text()
    assert "+- Round 2." in diff
    assert "KIT" not in diff
    earlier = json.loads((ws / ".review" / "earlier.json").read_text())
    assert earlier["head"] == shas["rel1"]
    assert [f["text"] for f in earlier["findings"]] == ["The section is thin."]


def test_a_first_release_builds_on_no_run_before_of_the_form_before_this_step(
    tmp_path: Path, gh, actions: dict[str, Path]
) -> None:
    """The run before judged the pull request's own diff, as on sdk-usda-fas#16 before this step:
    the release judges every commit from the first one, and that run's findings get their states,
    so a finding that blocked never leaves the comment unsaid."""
    ws, shas = make_first_release(tmp_path, rounds=2)
    before = finding(file="CHANGELOG.md", line=1, blocking=True, text="The section is thin.")
    view = pull_request([pr_comment(step_three_body(shas["rel1"], [before]))])
    gh(answers(view=view))
    assert prepare(ws, shas["m2"], shas["head"], "--release") == 0
    meta = meta_of(ws)
    assert (meta["built"], meta["since"], meta["root"]) == (None, None, shas["first"])
    assert "+KIT = 2" in (ws / ".review" / "diff.patch").read_text()
    earlier = json.loads((ws / ".review" / "earlier.json").read_text())
    assert earlier["head"] == shas["rel1"]
    assert [f["text"] for f in earlier["findings"]] == ["The section is thin."]


def test_a_merge_in_a_repository_without_a_tag_still_judges_its_own_change(
    tmp_path: Path, gh, actions: dict[str, Path]
) -> None:
    """The answer of .github#138 stands for a merge that leaves a step open as for the last one:
    the merge's change against its first parent, and no check of the line is read, since a run
    there builds on none."""
    ws, shas = make_first_release(tmp_path)
    git(ws, "checkout", "-q", "--detach", shas["m1"])
    bin_dir = gh(answers())
    assert range_prepare(ws, shas["m1"]) == 0
    meta = meta_of(ws)
    assert (meta["since"], meta["tag"], meta["built"]) == (shas["first"], None, None)
    diff = (ws / ".review" / "diff.patch").read_text()
    assert "+GATEWAY = 1" in diff
    assert "README.md" not in diff
    assert checked(bin_dir) == []
    assert fr.NONE_JUDGED not in summary_of(actions)


# --- the comment's words ------------------------------------------------------------------------


def test_the_comment_of_a_first_release_names_the_first_commit_and_carries_it() -> None:
    root = "f" * 40
    body = first_release_body("c" * 40, root, "ready", [])
    assert f"\n\n{FIRST_RELEASE.format(root=URL + root)}\n\n{FIRST_NONE}\n\n" in body
    assert "the whole range" not in body
    run = fr.run_state(body)
    assert run is not None
    assert (run.head, run.from_first) == ("c" * 40, True)


def test_the_comment_of_a_first_release_built_on_its_run_before_still_carries_the_first_commit():
    built = {"commit": "b" * 40, "ready": True, "run": None, "by": "pull request"}
    range_ = {"release": True, "since": "b" * 40, "tag": None, "root": "f" * 40}
    body = comment_of({**range_, "built": built, "unread": False})
    assert f"Judged: the commits from {URL}{'b' * 40} to the head, against 2 documents" in body
    run = fr.run_state(body)
    assert run is not None
    assert run.from_first is True


def test_a_run_of_a_range_without_a_tag_names_the_commits_it_judged() -> None:
    """One pull request's change: the comment names its first parent and says so, and no longer
    says that the whole range was judged."""
    range_ = {"kind": "range", "commit": "c" * 40, "since": "a" * 40, "tag": None}
    body = comment_of({**range_, "built": None, "unread": False})
    assert (
        f"Judged: what this commit changed against its first parent {URL}{'a' * 40}, one pull "
        "request's change where a merge made it, since no release tag is reachable from it, "
        "against 2 documents of `README.md` on `main`.\n\n"
        "Built on: nothing. Without a release tag a run judges one change against its first "
        "parent and builds on no run before.\n\n"
    ) in body
    assert "the whole range" not in body
    run = fr.run_state(body)
    assert run is not None
    assert run.from_first is False


def test_the_comment_of_a_pull_request_says_its_whole_change_was_judged() -> None:
    for unread, why in (
        (False, "No run before judged a commit of this pull request"),
        (True, ("The runs before could not be read")),
    ):
        body = comment_of(
            {"release": False, "since": "a" * 40, "tag": None, "built": None, "unread": unread}
        )
        assert (
            "Judged: the pull request's own diff, against 2 documents of `README.md` on "
            f"`main`.\n\nBuilt on: nothing. {why}, so the pull request's whole change was "
            "judged.\n\n"
        ) in body
        assert "the whole range" not in body


# --- the comment of the form before this step ----------------------------------------------------


def test_a_comment_of_the_form_before_this_step_still_reads() -> None:
    """Step 3's comment, step 2's and the older one carry the same hidden line: the head, the
    findings and the verdict read from it as before, and it names no first commit."""
    blocking = finding(file="src/pkg/kit.py", line=1, blocking=True, text="Kit departs.")
    run = fr.run_state(step_three_body("b" * 40, [blocking]))
    assert run is not None
    assert (run.head, run.ready, run.from_first) == ("b" * 40, False, False)
    assert run.findings == [fr.finding_fields(blocking)]


# --- the README --------------------------------------------------------------------------------


def test_the_readme_says_what_a_first_release_and_a_package_without_a_tag_judge() -> None:
    flat = " ".join((ROOT / "README.md").read_text().split())
    for text in (
        # The review of a release pull request.
        (
            "Without a tag it is a first release, and the review judges every commit from the "
            "first commit to the head, the head's whole tree against the empty tree"
        ),
        "builds on its own run before alone, and only on one that judged from the first commit",
        # The gate.
        (
            "Where no release tag is reachable from the commit, a merge that leaves a step open is "
            "judged too, on its own change"
        ),
        "the tags of the repository and compares them with the commit, the highest first",
        # The range.
        "so every merged step of a package in a repository without a tag is judged by one run",
        # The comment.
        "names the first parent and says that it judged one pull request's change",
    ):
        assert text in flat, text
    assert "is judged by no run until the first tag exists" not in flat
