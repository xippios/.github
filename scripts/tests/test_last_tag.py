"""The last release tag by the tool's rule, and a release branch's commits (step 5, .github 0.6.0).

The check takes the highest release tag, `v` and a release version, that is an ancestor of the
head and below the release's version where the run knows one, as coordinate's review of a release
pull request does (https://github.com/xippios/coordinate-core/issues/1366), in place of the nearest
tag by the count of commits that `git describe` named (.github#133). The two part where the branch
of an older line, with its patch's tag, is merged into the default branch: the nearest tag is then
the patch's, and the highest the release's. Where the run knows no version, a release pull
request takes the highest release tag that is an ancestor of the base, so a tag on a commit that
it adds is never its start (fix round 2 of #203). The review of a release pull request, the job
`range` and the gate take the tag by one rule and one function, `last_release`, each asking its
own reader whether a tag is an ancestor: git in the checkout, GitHub's comparison in the gate.

The rule that a finding on a commit that the default branch already holds does not block reaches
the default branch alone (.github#155, the answer of .github#191): on a release branch, a commit
that the branch already holds still counts as the patch release's own, and a finding on it still
blocks. The judge's instructions and the README say so.

The tests run the script's commands on real temporary git repositories, with the stub `gh`
(stub_gh.py); no test needs a key or the network."""

import os
import subprocess
from pathlib import Path

import conventions as fr
import pytest
import stub_gh
import test_range_gate as gates
from test_built_on import (
    FIRST_FILES,
    REPO,
    answers,
    commit,
    git,
    make_release,
    merge,
    meta_of,
    pr_comment,
    prepare,
    pull_request,
    range_prepare,
)
from test_first_release import first_release_body, make_first_release, package_pages

ROOT = Path(__file__).resolve().parents[2]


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


def flat(text: str) -> str:
    return " ".join(text.split())


def tagged(ws: Path, name: str) -> str:
    """The commit that the tag ``name`` names."""
    return git(ws, "rev-parse", f"{name}^{{commit}}")


def make_merged_back(root: Path) -> tuple[Path, dict[str, str]]:
    """`main` with v0.1.0 on its first commit and v0.2.0 on its release commit `r2`; the branch
    `release-0.1` of the older line, cut at v0.1.0, with five patch commits and v0.1.1 on the
    last, merged into `main` after v0.2.0 by `mb`; then a step merged by #14, `m4`, at which the
    checkout is detached. The tag nearest to `m4` by the count of commits is the patch's, v0.1.1,
    and the highest is the release's, v0.2.0 (.github#133)."""
    ws = root / "ws"
    ws.mkdir()
    git(ws, "init", "-q", "-b", "main")
    shas = {"first": commit(ws, FIRST_FILES, "feat: the first commit")}
    git(ws, "tag", "v0.1.0")
    git(ws, "checkout", "-q", "-b", "release-0.1")
    for number in range(1, 6):
        files = {f"src/pkg/patch{number}.py": f"PATCH = {number}\n"}
        shas[f"p{number}"] = commit(ws, files, f"fix: patch {number}")
    git(ws, "tag", "v0.1.1")
    git(ws, "checkout", "-q", "main")
    shas["r2"] = commit(ws, {"CHANGELOG.md": "## [0.2.0]\n\n- The release.\n"}, "release: 0.2.0")
    git(ws, "tag", "v0.2.0")
    git(ws, "merge", "-q", "--no-ff", "-m", "Merge branch 'release-0.1'", "release-0.1")
    shas["mb"] = git(ws, "rev-parse", "HEAD")
    shas["four"], shas["m4"] = merge(ws, "step-4", 14, {"src/pkg/four.py": "FOUR = 4\n"})
    git(ws, "checkout", "-q", "--detach", shas["m4"])
    return ws, shas


# --- the rule (.github#133) ---------------------------------------------------------------------


def test_the_release_tags_below_a_version_come_highest_first() -> None:
    """A release tag is `v` and a release version: a pre-release's tag, another name and a version
    without its `v` are none. Below the release's version, so a tag of the release itself or of a
    higher one is no start of its range; every release tag where the run knows no release
    version."""
    tags = ["v0.9.0", "v0.10.0", "other", "v1.0.0rc1", "0.4.0", "v0.1.1", "v1.0.0", "vnext"]
    assert fr.releases_below(tags) == ["v1.0.0", "v0.10.0", "v0.9.0", "v0.1.1"]
    assert fr.releases_below(tags, "1.0.0") == ["v0.10.0", "v0.9.0", "v0.1.1"]
    assert fr.releases_below(tags, "0.10.0") == ["v0.9.0", "v0.1.1"]
    assert fr.releases_below(tags, "0.1.1") == []
    # A version that is no release version sets no ceiling, as one the run does not know.
    assert fr.releases_below(tags, "1.1.0rc1") == fr.releases_below(tags)
    assert fr.releases_below(tags, None) == fr.releases_below(tags)


def test_the_last_release_is_the_first_on_the_line_and_ends_the_reads() -> None:
    asked: list[str] = []

    def on_line(tag: str) -> bool:
        asked.append(tag)
        return tag in {"v0.9.0", "v0.1.1"}

    tags = ["v0.1.1", "v0.9.0", "v0.10.0", "v1.0.0"]
    assert fr.last_release(tags, on_line) == "v0.9.0"
    assert asked == ["v1.0.0", "v0.10.0", "v0.9.0"]
    assert fr.last_release(tags, on_line, "0.9.0") == "v0.1.1"
    assert fr.last_release(tags, lambda tag: False) is None
    assert fr.last_release([], on_line) is None


# --- a line merged back (.github#133) -----------------------------------------------------------


def test_a_range_after_a_line_merged_back_starts_at_the_highest_tag(
    tmp_path: Path, gh, actions: dict[str, Path]
) -> None:
    """The job `range` on the push of a step merged after the older line came back: its range
    starts at the release v0.2.0, so the patch commits of the older line are in it, and the
    release's own commit is not."""
    ws, shas = make_merged_back(tmp_path)
    gh(answers())
    assert range_prepare(ws, shas["m4"]) == 0
    meta = meta_of(ws)
    assert (meta["tag"], meta["since"]) == ("v0.2.0", shas["r2"])
    log = (ws / ".review" / "log.txt").read_text()
    for subject in ("fix: patch 1", "fix: patch 5", "feat: step-4"):
        assert subject in log, subject
    assert "release: 0.2.0" not in log
    assert fr.last_release_tag(ws, shas["m4"]) == "v0.2.0"


def test_a_release_after_a_line_merged_back_starts_at_the_highest_tag(
    tmp_path: Path, gh, actions: dict[str, Path]
) -> None:
    """The proof of the row: the release pull request of 0.3.0 on that line judges from v0.2.0,
    the tag that coordinate's review of the pull request names."""
    ws, shas = make_merged_back(tmp_path)
    git(ws, "checkout", "-q", "-b", "release", shas["m4"])
    shas["head"] = commit(ws, {"CHANGELOG.md": "## [0.3.0]\n\n- Three.\n"}, "release: 0.3.0")
    git(ws, "checkout", "-q", "--detach", shas["head"])
    gh(answers(view=pull_request([], title="0.3.0 Release")))
    assert prepare(ws, shas["m4"], shas["head"], "--release") == 0
    meta = meta_of(ws)
    assert (meta["tag"], meta["since"], meta["version"]) == ("v0.2.0", shas["r2"], "0.3.0")
    text = fr.first_message(fr.load_material(ws, ws / ".review"))["content"]
    assert f"The range is the release's, from v0.2.0 ({shas['r2']}) to the head" in text


def test_a_tag_of_the_release_pushed_before_its_merge_is_not_where_its_range_starts(
    tmp_path: Path, gh, actions: dict[str, Path]
) -> None:
    """v0.2.0 pushed early on the default branch, which the release branch of 0.2.0 was cut from:
    the range starts at v0.1.0, the last release below the version the title names."""
    ws, shas = make_release(tmp_path)
    git(ws, "tag", "v0.2.0", shas["m3"])
    gh(answers(view=pull_request([])))
    assert prepare(ws, shas["m3"], shas["head"], "--release") == 0
    meta = meta_of(ws)
    assert (meta["tag"], meta["since"], meta["version"]) == ("v0.1.0", shas["first"], "0.2.0")
    assert "+THREE = 3" in (ws / ".review" / "diff.patch").read_text()


def test_a_release_of_no_known_version_takes_no_tag_on_its_own_head(
    tmp_path: Path, gh, actions: dict[str, Path]
) -> None:
    """Finding 1 of the review of #203, on its probe's history: a release pull request by its
    label alone, whose title names no version and whose head has no `pyproject.toml`, with v0.2.0
    on its head. Without a version its last release tag is read from the base's line, as on
    `main`, so its range starts at v0.1.0 and holds the steps, where it was empty (fix round 2 of
    #203). The job `range` still reads a tag on its own commit, where it ends with nothing to
    judge."""
    ws, shas = make_release(tmp_path)
    git(ws, "tag", "v0.2.0", shas["head"])
    gh(answers(view=pull_request([], title="Ship the package")))
    assert prepare(ws, shas["m3"], shas["head"], "--release") == 0
    meta = meta_of(ws)
    assert (meta["tag"], meta["since"], meta["version"]) == ("v0.1.0", shas["first"], None)
    diff = (ws / ".review" / "diff.patch").read_text()
    for text in ("+ONE = 1", "+TWO = 2", "+THREE = 3", "+- Round 1."):
        assert text in diff, text
    assert "feat: step-1" in (ws / ".review" / "log.txt").read_text()
    assert fr.last_release_tag(ws, shas["head"]) == "v0.2.0"
    assert fr.last_release_tag(ws, shas["m3"]) == "v0.1.0"


@pytest.mark.parametrize("where", ["below the head", "on the first own commit"])
def test_a_release_of_no_known_version_takes_no_tag_of_its_own_commits(
    tmp_path: Path, gh, actions: dict[str, Path], where: str
) -> None:
    """Finding 1 of the second review of #203, on its probe's histories: a release pull request
    whose title and head name no version, with v0.2.0 on a commit that it adds below its head.
    Either the tag on its head and one more push after it, or the tag on the first of its two
    commits. Its last release tag is read from the base's line, so its range starts at v0.1.0
    and holds the steps, where it started at its own tag without them."""
    if where == "below the head":
        ws, shas = make_release(tmp_path)
        git(ws, "tag", "v0.2.0", shas["head"])
        git(ws, "checkout", "-q", "-b", "more", shas["head"])
        files = {"CHANGELOG.md": "## [0.2.0]\n\n- Round 1.\n- A fix.\n"}
        shas["head"] = commit(ws, files, "fix: a round")
        git(ws, "checkout", "-q", "--detach", shas["head"])
    else:
        ws, shas = make_release(tmp_path, rounds=2)
        git(ws, "tag", "v0.2.0", shas["rel1"])
    gh(answers(view=pull_request([], title="Ship the package")))
    assert prepare(ws, shas["m3"], shas["head"], "--release") == 0
    meta = meta_of(ws)
    assert (meta["tag"], meta["since"], meta["version"]) == ("v0.1.0", shas["first"], None)
    diff = (ws / ".review" / "diff.patch").read_text()
    for text in ("+ONE = 1", "+TWO = 2", "+THREE = 3"):
        assert text in diff, text


# --- what stood before this step, held now that the tag is read from the head -------------------


def test_the_patchs_tag_is_the_nearest_by_the_count_of_commits_on_a_line_merged_back(
    tmp_path: Path,
) -> None:
    """The case of the row on the history of `make_merged_back`: counted in the commits of the
    head that a tag does not reach, the patch's tag is the nearest and the release's is not, so
    the tests above prove that the check takes the highest and not the nearest. The count is
    git's `rev-list --count`, which every git gives alike, and not `git describe`'s choice, which
    weighs commit dates and parts between versions of git on this history."""
    ws, shas = make_merged_back(tmp_path)
    after = {
        tag: int(git(ws, "rev-list", "--count", f"{tag}..{shas['m4']}"))
        for tag in ("v0.1.0", "v0.1.1", "v0.2.0")
    }
    assert after == {"v0.1.0": 9, "v0.1.1": 4, "v0.2.0": 8}
    assert min(after, key=after.__getitem__) == "v0.1.1"
    assert fr.last_release_tag(ws, shas["m4"]) == "v0.2.0"


def test_a_tag_of_the_release_on_its_own_head_is_not_where_its_range_starts(
    tmp_path: Path, gh, actions: dict[str, Path]
) -> None:
    """v0.2.0 pushed early on the release pull request's head: the tag is an ancestor of the head,
    and only the version's ceiling keeps the range from starting, and ending, at the head."""
    ws, shas = make_release(tmp_path)
    git(ws, "tag", "v0.2.0", shas["head"])
    gh(answers(view=pull_request([])))
    assert prepare(ws, shas["m3"], shas["head"], "--release") == 0
    meta = meta_of(ws)
    assert (meta["tag"], meta["since"], meta["version"]) == ("v0.1.0", shas["first"], "0.2.0")
    assert "+THREE = 3" in (ws / ".review" / "diff.patch").read_text()


def test_a_release_of_a_known_version_reads_its_tag_from_the_head(
    tmp_path: Path, gh, actions: dict[str, Path]
) -> None:
    """Fix round 2 of #203 reads the base's line only where the run knows no version: with the
    title "0.3.0 Release", v0.2.0 on the first of the release branch's two commits is below the
    version and reachable from the head, so the range starts there, as coordinate's review finds
    it, and not at v0.1.0 of the base's line."""
    ws, shas = make_release(tmp_path, rounds=2)
    git(ws, "tag", "v0.2.0", shas["rel1"])
    gh(answers(view=pull_request([], title="0.3.0 Release")))
    assert prepare(ws, shas["m3"], shas["head"], "--release") == 0
    meta = meta_of(ws)
    assert (meta["tag"], meta["since"], meta["version"]) == ("v0.2.0", shas["rel1"], "0.3.0")


def test_a_release_of_no_known_version_after_a_line_merged_back_starts_at_the_highest_tag(
    tmp_path: Path, gh, actions: dict[str, Path]
) -> None:
    """The row's case where the run knows no version: the release pull request on the line merged
    back, whose title and head name none, reads the base's line, `m4`, by the highest rule, and
    starts at v0.2.0 as with the version 0.3.0, not at the patch's v0.1.1."""
    ws, shas = make_merged_back(tmp_path)
    git(ws, "checkout", "-q", "-b", "release", shas["m4"])
    shas["head"] = commit(ws, {"CHANGELOG.md": "## [0.3.0]\n\n- Three.\n"}, "release: 0.3.0")
    git(ws, "checkout", "-q", "--detach", shas["head"])
    gh(answers(view=pull_request([], title="Ship the package")))
    assert prepare(ws, shas["m4"], shas["head"], "--release") == 0
    meta = meta_of(ws)
    assert (meta["tag"], meta["since"], meta["version"]) == ("v0.2.0", shas["r2"], None)


def test_a_first_release_builds_on_a_comment_that_step_4_wrote(
    tmp_path: Path, gh, actions: dict[str, Path]
) -> None:
    """The comment's visible `Judged:` line says the head now, and its hidden line is as step 4
    wrote it: a later push builds on a comment of step 4's words as on one of this step's."""
    ws, shas = make_first_release(tmp_path, rounds=2)
    body = first_release_body(shas["rel1"], shas["first"], "ready", [])
    now = "since no release tag before this release is reachable from the head"
    assert now in body
    before = body.replace(now, "since no release tag is reachable from the base")
    gh(answers(view=pull_request([pr_comment(before)]), milestone_pulls=package_pages([])))
    assert prepare(ws, shas["m2"], shas["head"], "--release") == 0
    meta = meta_of(ws)
    assert (meta["built"]["commit"], meta["since"], meta["root"]) == (
        shas["rel1"],
        shas["rel1"],
        shas["first"],
    )


# --- one function for the gate and the checkout (.github#133) ------------------------------------


def test_the_gate_and_the_range_take_the_last_tag_by_one_function(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The gate reads the tags and the comparisons from GitHub, the job `range` from its checkout:
    on the same line both ask `last_release`, and both get v0.2.0."""
    ws, shas = make_merged_back(tmp_path)
    taken: list[str | None] = []
    rule = fr.last_release

    def spy(tags, on_line, version=None):
        found = rule(tags, on_line, version)
        taken.append(found)
        return found

    def github(what, args, *, graphql, budget, missing=False):
        """GitHub's answers for this line: its tags, and each comparison by git's ancestry."""
        endpoint = args[1]
        if "/tags?" in endpoint:
            if not endpoint.endswith("&page=1"):
                return []
            names = git(ws, "tag", "--list").split()
            return [{"name": name, "commit": {"sha": tagged(ws, name)}} for name in names]
        start, end = endpoint.split("/compare/", 1)[1].split("?", 1)[0].split("...")
        ancestor = ["git", "-C", str(ws), "merge-base", "--is-ancestor", start, end]
        on_line = subprocess.run(ancestor, check=False).returncode == 0
        return {"status": "ahead" if on_line else "diverged"}

    monkeypatch.setattr(fr, "last_release", spy)
    monkeypatch.setattr(fr, "_answer", github)
    assert fr.release_tag_reachable(REPO, shas["m4"], fr.Budget(30, 240)) is True
    assert fr.last_release_tag(ws, shas["m4"]) == "v0.2.0"
    assert taken == ["v0.2.0", "v0.2.0"]


def test_the_gate_compares_no_tag_of_another_version_form(tmp_path: Path) -> None:
    """A `v` tag that is no release version, a pre-release's or a name, is no release tag to the
    gate either, so it is never compared and holds no range."""
    tags = [gates.ok([gates.tag("v1.0.0rc1"), gates.tag("vnext")])]
    gate = gates.run_gate(tmp_path, tags=tags, **gates.LEFT_OPEN)
    gates.judged(gate, alone="true")
    assert gate.kinds() == ["pulls", "issues", "closing", "tags"]


# --- a release branch's commits (.github#155, the answer of .github#191) -------------------------

RELEASE_BRANCH_RULE = (
    "The rule reaches the default branch alone: against a release branch, as a patch release is, "
    "a commit that the release branch already holds still counts as the pull request's own, and a "
    "finding on it still blocks."
)
RANGE_RELEASE_BRANCH_RULE = (
    "The rule reaches the default branch alone: in a range dispatched on a release branch, a "
    "finding on a commit that the release branch holds and the default branch does not still "
    "blocks."
)


def test_the_judges_instructions_keep_the_rule_on_the_default_branch_alone() -> None:
    """The answer of .github#191: the rule of .github#152 stays on the default branch, and the
    judge is told so, on a pull request and on a range alike."""
    instructions = flat(fr.INSTRUCTIONS)
    assert RELEASE_BRANCH_RULE in instructions
    held = "A finding on a commit that the default branch already holds"
    assert instructions.index(held) < instructions.index(RELEASE_BRANCH_RULE)
    assert RANGE_RELEASE_BRANCH_RULE in flat(fr.RANGE_INSTRUCTIONS)


# --- the README ---------------------------------------------------------------------------------


def test_the_readme_says_the_last_tag_and_the_rule_on_a_release_branch() -> None:
    readme = flat((ROOT / "README.md").read_text())
    for text in (
        # .github#133: the pull request's range, the gate, the job `range` and the dry run.
        # Fix round 2 of #203: both cases of the release's rule, each sentence whole.
        (
            "Where the run knows the version that the release ships, the last release tag is the "
            "highest release tag, `v` and a release version, below that version and reachable "
            "from the head, as coordinate's review of a release pull request finds it, and no "
            "longer the nearest tag by the count of commits that `git describe` named "
            "(https://github.com/xippios/.github/issues/133)."
        ),
        (
            "Where the run knows no version, as where neither the title nor the head's "
            "`pyproject.toml` names a release version, the last release tag is the highest "
            "release tag reachable from the base, so a tag on a commit that the pull request "
            "adds, its head's among them, is never where its range starts."
        ),
        "no longer the nearest tag by the count of commits that `git describe` named",
        (
            "the gate reads the tags of the repository and compares them with the commit, the "
            "highest first, by the rule and the function by which the job `range` and the review "
            "of a release pull request find the last release tag"
        ),
        "A tag of another form, a pre-release's among them, is no release tag.",
        # Fix round 1 of #203: the job `range`'s entry by the step's rule, no `v*` gloss.
        (
            "That tag is the highest release tag, `v` and a release version, on the commit or an "
            "ancestor of it, by the rule of a release pull request's range (above), and every "
            "release tag counts, since a push or a dispatch names no version."
        ),
        # .github#155: the rule on a release branch.
        (
            "The rule reaches the default branch alone, by the answer on "
            "https://github.com/xippios/.github/issues/191: against a release branch, as a patch "
            "release is, a commit that the release branch already holds still counts as the pull "
            "request's own, and a finding on it still blocks."
        ),
        (
            "The rule reaches the default branch alone "
            "(https://github.com/xippios/.github/issues/191): in a range dispatched on a release "
            "branch, a finding on a commit that the release branch holds and the default branch "
            "does not still blocks."
        ),
    ):
        assert text in readme, text
    assert "as `git describe` of the job `range` finds the last release tag" not in readme
    assert "reachable from the base to the head" not in readme
    assert "(`v*`)" not in readme
    assert "the highest release tag that the head is ahead of" not in readme
