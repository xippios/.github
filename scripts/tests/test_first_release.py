"""A first release and a package without a tag are judged whole (step 4 of .github 0.6.0).

Where no release tag before this release is reachable from the head (step 5 of .github 0.6.0),
the review of a release pull request judges every commit from the first commit to the head, the
whole tree that a first release ships, and no longer the pull request's own diff alone, so a new
repository's code is read once before it releases (.github#177). It builds on its own run before
alone, and only on one that judged from the first commit too: a run on a merge in a repository
without a tag judged that merge's change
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
    make_line,
    merge,
    meta_of,
    pr_comment,
    prepare,
    pull_request,
    range_prepare,
    run_url,
    summary_of,
)
from test_range_review import finding

ROOT = Path(__file__).resolve().parents[2]
URL = f"https://github.com/{REPO}/commit/"
FIRST_RELEASE = (
    "Judged: every commit from the first commit {root} to the head, the whole tree that the "
    "first release ships, since no release tag before this release is reachable from the head, "
    "against 2 documents of `README.md` on `main`."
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
    """Proof 3's case where the release pull request's milestone holds no merge of the line: the
    steps that hold the code merged before the release, and no run read them. The release judges
    the head's whole tree against the empty tree and reads no check of the line."""
    ws, shas = make_first_release(tmp_path)
    run = judged(shas["m2"], 12, "ready", [])
    bin_dir = gh(answers(run, view=pull_request([]), milestone_pulls=package_pages([])))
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
        "conventions: a first release: no release tag before this release is reachable from the "
        f"head, so the review judges every commit from the first commit {shas['first']} to the head"
    )
    material = fr.load_material(ws, review)
    assert material.root == shas["first"]
    text = fr.first_message(material)["content"]
    assert text.startswith(
        f"Review the release pull request {REPO}#7: base {shas['m2']}, head {shas['head']}. It "
        "releases version 0.2.0. No release tag before this release is reachable from the head, so "
        "this is a first release, and the range is every commit up to the head, from the first "
        f"commit {shas['first']}: the diff prepared for you holds the head's whole tree against "
        "the empty tree, everything the release ships."
    )


def test_a_first_release_builds_on_its_own_run_before_from_the_first_commit(
    tmp_path: Path, gh, actions: dict[str, Path]
) -> None:
    """A later push of the release: the run before judged from the first commit, so the commits
    after its head are judged, and its findings get their states."""
    ws, shas = make_first_release(tmp_path, rounds=2)
    before = finding(file="CHANGELOG.md", line=1, blocking=True, text="The section is thin.")
    body = first_release_body(shas["rel1"], shas["first"], "not ready", [before])
    view = pull_request([pr_comment(body)])
    bin_dir = gh(answers(view=view, milestone_pulls=package_pages([])))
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
    gh(answers(view=view, milestone_pulls=package_pages([])))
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


# --- the commits of the package (fix round 1 of #200) ------------------------------------------


def package_pages(*pages: list[tuple[int, str | None]], milestone: bool = True) -> list[dict]:
    """The pages of the merged pull requests of the release pull request's milestone, as GitHub's
    GraphQL answer gives them, each pull request its number and its merge commit."""
    answers = []
    for index, page in enumerate(pages):
        more = index + 1 < len(pages)
        nodes = [
            {"number": number, "mergeCommit": None if sha is None else {"oid": sha}}
            for number, sha in page
        ]
        info = {"hasNextPage": more, "endCursor": f"c{index + 1}" if more else None}
        pulls = {"pullRequests": {"pageInfo": info, "nodes": nodes}} if milestone else None
        answers.append({"data": {"repository": {"pullRequest": {"milestone": pulls}}}})
    return answers


def make_older_packages(root: Path) -> tuple[Path, dict[str, str]]:
    """A repository with packages before its first tag: the first commit, #9 of an earlier
    package, then #11 and #12 of the package that releases, and its release branch."""
    ws = root / "ws"
    ws.mkdir()
    git(ws, "init", "-q", "-b", "main")
    shas = {"first": commit(ws, FIRST_FILES, "feat: the first commit")}
    shas["zero"], shas["m0"] = merge(ws, "older", 9, {"src/pkg/older.py": "OLDER = 0\n"})
    shas["one"], shas["m1"] = merge(ws, "step-1", 11, {"src/pkg/gateway.py": "GATEWAY = 1\n"})
    shas["two"], shas["m2"] = merge(ws, "step-2", 12, {"src/pkg/kit.py": "KIT = 2\n"})
    git(ws, "checkout", "-q", "-b", "release", shas["m2"])
    shas["head"] = commit(ws, {"CHANGELOG.md": "## [0.1.0]\n\n- Round 1.\n"}, "release: 0.1.0")
    git(ws, "checkout", "-q", "--detach", shas["head"])
    return ws, shas


def package_call(bin_dir: Path) -> list[list[str]]:
    return [call for call in stub_gh.calls(bin_dir) if call[:2] == ["api", "graphql"]]


def test_a_repository_with_packages_before_its_first_tag_is_judged_from_its_package(
    tmp_path: Path, gh, actions: dict[str, Path]
) -> None:
    """The package starts at the first parent of the earliest merge of its milestone on the line:
    the earlier package's commits are not in the range. A merged pull request of the milestone
    whose merge the line does not hold counts for nothing."""
    ws, shas = make_older_packages(tmp_path)
    pages = package_pages([(12, shas["m2"]), (30, "9" * 40)], [(11, shas["m1"]), (31, None)])
    bin_dir = gh(answers(view=pull_request([]), milestone_pulls=pages))
    assert prepare(ws, shas["m2"], shas["head"], "--release") == 0
    meta = meta_of(ws)
    assert (meta["since"], meta["tag"], meta["package"]) == (
        shas["m0"],
        None,
        {"commit": shas["m0"], "pr": 11},
    )
    assert "root" not in meta
    diff = (ws / ".review" / "diff.patch").read_text()
    assert "+GATEWAY = 1" in diff
    assert "+KIT = 2" in diff
    assert "OLDER" not in diff
    assert "README.md" not in diff
    calls = package_call(bin_dir)
    assert [call for call in calls if "cursor=c1" in call]
    assert len(calls) == 2
    assert "number=7" in calls[0]
    assert summary_of(actions)[0] == (
        "conventions: a first release: no release tag before this release is reachable from the "
        f"head, so the review judges the commits of its package from {shas['m0']}, the first "
        "parent of the merge of #11, the earliest of its milestone, to the head"
    )
    material = fr.load_material(ws, ws / ".review")
    assert fr.first_message(material)["content"].startswith(
        f"Review the release pull request {REPO}#7: base {shas['m2']}, head {shas['head']}. It "
        "releases version 0.2.0. No release tag before this release is reachable from the head, so "
        "this is a first release, and the range is the commits of its package, from "
        f"{shas['m0']}, the first parent of the merge of #11, the earliest pull request of its "
        "milestone, to the head."
    )


def test_a_later_push_of_a_package_release_builds_on_its_own_run_before(
    tmp_path: Path, gh, actions: dict[str, Path]
) -> None:
    """A run that judged the whole package says so in its hidden line, so the release's next push
    judges the commits after that run's head, and that run's findings get their states."""
    ws, shas = make_older_packages(tmp_path)
    shas["rel2"] = commit(ws, {"CHANGELOG.md": "## [0.1.0]\n\n- Round 2.\n"}, "release: two")
    package = {"commit": shas["m0"], "pr": 11}
    before = finding(file="CHANGELOG.md", line=1, blocking=True, text="The section is thin.")
    range_ = {"release": True, "since": shas["m0"], "tag": None, "built": None, "unread": False}
    body = comment_of({**range_, "package": package}, "not ready", [before], head=shas["head"])
    pages = package_pages([(11, shas["m1"]), (12, shas["m2"])])
    gh(answers(view=pull_request([pr_comment(body)]), milestone_pulls=pages))
    assert prepare(ws, shas["m2"], shas["rel2"], "--release") == 0
    meta = meta_of(ws)
    assert meta["built"] == {
        "commit": shas["head"],
        "ready": False,
        "run": None,
        "by": "pull request",
    }
    assert (meta["since"], meta["package"]) == (shas["head"], package)
    diff = (ws / ".review" / "diff.patch").read_text()
    assert "+- Round 2." in diff
    assert "KIT" not in diff
    earlier = json.loads((ws / ".review" / "earlier.json").read_text())
    assert [f["text"] for f in earlier["findings"]] == ["The section is thin."]


def test_a_new_repository_is_judged_from_its_first_step(
    tmp_path: Path, gh, actions: dict[str, Path]
) -> None:
    """A new repository's package starts at the first parent of its first step's merge, the
    first commit, which is then no commit of the range."""
    ws, shas = make_first_release(tmp_path)
    pages = package_pages([(11, shas["m1"]), (12, shas["m2"])])
    gh(answers(view=pull_request([]), milestone_pulls=pages))
    assert prepare(ws, shas["m2"], shas["head"], "--release") == 0
    meta = meta_of(ws)
    assert meta["package"] == {"commit": shas["first"], "pr": 11}
    diff = (ws / ".review" / "diff.patch").read_text()
    assert "+GATEWAY = 1" in diff
    assert "README.md" not in diff


@pytest.mark.parametrize("milestone", [True, False], ids=["no merge on the line", "no milestone"])
def test_a_first_release_without_a_merge_of_its_milestone_is_judged_from_the_first_commit(
    tmp_path: Path, gh, actions: dict[str, Path], milestone: bool
) -> None:
    ws, shas = make_first_release(tmp_path)
    pages = package_pages([(30, "9" * 40)], milestone=milestone)
    gh(answers(view=pull_request([]), milestone_pulls=pages))
    assert prepare(ws, shas["m2"], shas["head"], "--release") == 0
    meta = meta_of(ws)
    assert (meta["since"], meta["root"]) == (None, shas["first"])
    assert "package" not in meta
    assert "b/README.md" in (ws / ".review" / "diff.patch").read_text()


def test_a_first_release_whose_milestone_cannot_be_read_judges_its_own_diff(
    tmp_path: Path, gh, actions: dict[str, Path]
) -> None:
    """The second way of .github#177: the pull request's own diff, and the comment says plainly
    that the package's earlier commits were not read."""
    ws, shas = make_first_release(tmp_path)
    gh(answers(view=pull_request([]), milestone_pulls=None))
    assert prepare(ws, shas["m2"], shas["head"], "--release") == 0
    meta = meta_of(ws)
    assert meta["since"] == shas["m2"]
    assert meta["package_unread"].startswith("reading the merged pull requests of the milestone")
    assert "root" not in meta
    assert "package" not in meta
    diff = (ws / ".review" / "diff.patch").read_text()
    assert "CHANGELOG.md" in diff
    assert "KIT" not in diff
    assert summary_of(actions)[0] == (
        "conventions: a first release: no release tag before this release is reachable from the "
        f"head, and its package could not be read ({meta['package_unread']}); the review judges "
        "the pull request's own diff, and the package's earlier commits are not read"
    )
    material = fr.load_material(ws, ws / ".review")
    assert "the package's earlier commits were not read" in fr.first_message(material)["content"]


def test_a_later_push_of_an_unread_package_still_says_its_earlier_commits_were_not_read(
    tmp_path: Path, gh, actions: dict[str, Path]
) -> None:
    """The milestone cannot be read on either run (fix round 2 of #200): the second run builds on
    the first, and its comment still says that the package's earlier commits were not read, so
    no comment reads as if the whole package was judged."""
    ws, shas = make_first_release(tmp_path, rounds=2)
    why = "reading the merged pull requests of the milestone failed: HTTP 502"
    range_ = {"release": True, "since": shas["m2"], "tag": None, "built": None, "unread": False}
    first = comment_of({**range_, "package_unread": why}, head=shas["rel1"])
    assert "the package's earlier commits were not read" in first
    gh(answers(view=pull_request([pr_comment(first)]), milestone_pulls=None))
    assert prepare(ws, shas["m2"], shas["head"], "--release") == 0
    meta = meta_of(ws)
    assert meta["built"]["commit"] == shas["rel1"]
    assert (meta["since"], meta["package_unread"]) == (shas["rel1"], why)
    assert [line for line in summary_of(actions) if "earlier commits are not read" in line]
    second_range = {key: meta[key] for key in ("release", "since", "tag", "built")}
    second = comment_of({**second_range, "package_unread": why, "unread": False})
    assert (
        f"Judged: the commits from {URL}{shas['rel1']} to the head, since no release tag before "
        "this release is reachable from the head and the package could not be read: the "
        "package's earlier commits were not read, against 2 documents"
    ) in second
    assert f"Built on: this pull request's run before, which judged {URL}{shas['rel1']}" in second


def test_the_comment_of_a_package_names_where_it_starts_and_carries_it() -> None:
    range_ = {"release": True, "since": "a" * 40, "tag": None, "built": None, "unread": False}
    body = comment_of({**range_, "package": {"commit": "a" * 40, "pr": 11}})
    assert (
        f"Judged: the commits of the package from {URL}{'a' * 40}, the first parent of the merge "
        "of #11, the earliest of its milestone, to the head, since no release tag before this "
        "release is reachable from the head, against 2 documents of `README.md` on `main`.\n\n"
        "Built on: nothing. No run before judged a commit of this range, so every commit of the "
        "package was judged.\n\n"
    ) in body
    run = fr.run_state(body)
    assert run is not None
    assert run.from_first is True


def test_the_comment_of_an_unread_package_says_that_its_earlier_commits_were_not_read() -> None:
    range_ = {"release": True, "since": "a" * 40, "tag": None, "built": None, "unread": False}
    body = comment_of({**range_, "package_unread": "reading it failed: HTTP 502"})
    assert (
        "Judged: the pull request's own diff alone, since no release tag before this release is "
        "reachable from the head and the package could not be read: the package's earlier "
        "commits were not read, against 2 documents"
    ) in body
    run = fr.run_state(body)
    assert run is not None
    assert run.from_first is False


def test_a_dry_runs_earlier_verdict_file_of_a_first_release_is_built_on(tmp_path: Path) -> None:
    """The verdict file that `--earlier` names stands for the check's comment: a first release's
    names where it judged from, and a later run builds on it as on its comment."""
    ws, shas = make_first_release(tmp_path, rounds=2)
    for range_ in (
        {"release": True, "since": None, "tag": None, "root": shas["first"]},
        {"release": True, "since": shas["first"], "tag": None, "package": {"commit": "a" * 40}},
    ):
        result = {
            "verdict": "ready",
            "repo": REPO,
            "pr": 7,
            "head": shas["rel1"],
            "findings": [],
            "range": {**range_, "built": None, "unread": False},
        }
        path = tmp_path / "verdict.json"
        path.write_text(json.dumps(result))
        run = fr.run_from_verdict(path, REPO, 7)
        assert run.from_first is True
        built = fr.first_release_built(ws, shas["head"], run)
        assert built is not None
        assert built.commit == shas["rel1"]
    result["range"] = {"release": True, "since": shas["m2"], "tag": None}
    path.write_text(json.dumps(result))
    assert fr.run_from_verdict(path, REPO, 7).from_first is False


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


def test_a_release_from_a_tag_still_says_the_whole_range_was_judged() -> None:
    range_ = {"release": True, "since": "a" * 40, "tag": "v0.1.0", "built": None}
    body = comment_of({**range_, "unread": False})
    assert (
        "Built on: nothing. No run before judged a commit of this range, so the whole range was "
        "judged."
    ) in body


# --- the comment of the form before this step ----------------------------------------------------


def test_a_comment_of_the_form_before_this_step_still_reads() -> None:
    """Step 3's comment, step 2's and the older one carry the same hidden line: the head, the
    findings and the verdict read from it as before, and it names no first commit."""
    blocking = finding(file="src/pkg/kit.py", line=1, blocking=True, text="Kit departs.")
    run = fr.run_state(step_three_body("b" * 40, [blocking]))
    assert run is not None
    assert (run.head, run.ready, run.from_first) == ("b" * 40, False, False)
    assert run.findings == [fr.finding_fields(blocking)]


def test_a_range_still_builds_on_a_comment_of_the_form_before_this_step(
    tmp_path: Path, gh, actions: dict[str, Path]
) -> None:
    """A run on a range from a tag builds on a commit whose run's comment is of the form before
    this step, as it did before."""
    ws, shas = make_line(tmp_path)
    old = (
        f"{MARKER}\n**Approved.** No findings at {URL}{shas['m2']}.\n\n"
        f"Judged: the commits from `v0.1.0` to this commit, before their release, against 2 "
        "documents of `README.md` on `main`.\n\n"
        "Built on: nothing. No run before judged a commit of this range, so the whole range was "
        "judged.\n\n"
        f'<!-- conventions-run: {{"head":"{shas["m2"]}","findings":[]}} -->\n'
    )
    given = judged(shas["m2"], 12, "ready", [])
    given["pr_comments"] = {"12": [[stub_gh.comment(102, old)]]}
    gh(answers(given))
    assert range_prepare(ws, shas["m3"]) == 0
    assert meta_of(ws)["built"] == {
        "commit": shas["m2"],
        "ready": True,
        "run": run_url(5),
        "by": "range",
    }


# --- the README --------------------------------------------------------------------------------


def test_the_readme_says_what_a_first_release_and_a_package_without_a_tag_judge() -> None:
    flat = " ".join((ROOT / "README.md").read_text().split())
    for text in (
        # The review of a release pull request.
        (
            "Without a tag it is a first release, and the review judges the commits of its "
            "package: from the first parent of the earliest merge of a pull request of the release "
            "pull request's milestone on the head's first-parent line to the head"
        ),
        (
            "Where it finds no such merge, it judges every commit from the first commit to the "
            "head, the head's whole tree against the empty tree"
        ),
        (
            "Where the milestone's pull requests cannot be read, it judges the pull request's own "
            "diff, and the job summary, the first message and the comment say that the package's "
            "earlier commits were not read"
        ),
        "builds on its own run before alone, and only on one that judged its whole package",
        # Fix round 2 of #200: a later run of an unread package.
        "A later run that builds on such a run still says so in its job summary and its comment",
        # Finding 4 of the review of #200: what the script holds of a large range.
        (
            "No code checks that the judge read every file of the range: a review that reaches "
            "the turn cap or the timeout ends without a verdict and fails the check"
        ),
        # Finding 6: the steps' runs.
        (
            "A first release judges the package's commits again, each step's change among them, "
            "and a finding of a run on a step's merge reaches it only where the release's run "
            "finds it again"
        ),
        # Finding 1: no run without a tag is canceled by a newer one.
        (
            "Where no release tag is reachable from the commit, the gate writes `alone` as "
            "`true`, and the group holds the commit too, so no newer run of another commit "
            "cancels it"
        ),
        # Finding 2: a tag on another history.
        "a comparison that GitHub answers with a 404, as for a tag on another history",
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
    assert "never passes a release whose code it did not read" not in flat
