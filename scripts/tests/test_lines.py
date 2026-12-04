"""The mark by lines and the rule on a finding that stops blocking (step 2 of .github 0.6.0).

A new finding is marked by the lines that the judged range changed, no longer by its file since
the head judged before: `prepare` and `range-prepare` read the lines that `diff.patch` adds or
changes, file by file, into `lines.json`, with the files of the head's tree, and the review marks
each finding by them, on a first run too. Where the checkout does not give the head's tree, a
finding on a file that the range did not change is not compared, and the mark and the job summary
name that head, not the head judged before (.github#106). The judge's instructions state the rule
on a finding of the run before that blocked and no longer blocks, which only the script's refusal
held before (.github#105). A comment written before this step carries no mark in its hidden line,
so a run builds on it as on one written after it, and a caller between a run on its range and its
release is not judged again for the change of form.

The tests run the script's commands on real temporary git repositories, with the fake `gh` of
the suite; no test needs a key or the network."""

import json
from pathlib import Path

import conventions as fr
import pytest
import stub_gh
from test_built_on import (
    answers,
    check,
    gh,
    make_line,
    make_release,
    merged_by,
    meta_of,
    pr_comment,
    pull_request,
    range_body,
    range_prepare,
    run_url,
)
from test_built_on import prepare as built_prepare
from test_conventions import (
    BASE_FILES,
    HEAD_CHANGES,
    REPO,
    actions,
    fake_gh,
    git,
    make_checkout,
    prepare,
)
from test_range_review import finding

__all__ = ["actions", "fake_gh", "gh"]


def flat(text: str) -> str:
    return " ".join(text.split())


def lines_of(ws: Path) -> dict:
    return json.loads((ws / ".review" / "lines.json").read_text())


# --- the lines that the judged range changed ------------------------------------------------

AWKWARD_BASE = {
    "src/pkg/lines.py": "A = 1\nB = 2\nC = 3\nD = 4\n",
    "plain.py": "r\n",
    "moved.txt": "m\n",
    "with space.txt": "a\nb\nc\n",
    "café.md": "x\n",
    "tab\tname": "k\n",
    # A removed line that reads `--- x` and an added one that reads `+++ w` are no headers.
    "dash.md": "-- x\n++ y\nz\n",
    "mode.sh": "echo\n",
}
AWKWARD_HEAD = {
    "src/pkg/lines.py": "A = 1\nB = 20\nC = 3\nD = 4\nE = 5\nF = 6\n",
    "with space.txt": "a\nB\nc\nd\n",
    "café.md": "y\n",
    "tab\tname": "kk\n",
    "dash.md": "++ y\nz\n++ w\n",
    "docs/new.md": "n1\nn2\nn3\n",
}


def make_awkward(root: Path) -> tuple[Path, str, str]:
    """A pull request whose range adds, changes, removes and renames files, a binary one, a mode
    and paths that git quotes or ends with a tab, in a checkout whose configuration asks diffs
    without a/ and b/ and in color."""
    ws = root / "ws"
    ws.mkdir()
    git(ws, "init", "-q", "-b", "main")
    for path, content in {**BASE_FILES, **AWKWARD_BASE}.items():
        (ws / path).parent.mkdir(parents=True, exist_ok=True)
        (ws / path).write_text(content)
    (ws / "bin.dat").write_bytes(b"q\0\n")
    git(ws, "add", "-A")
    git(ws, "commit", "-q", "-m", "base")
    base = git(ws, "rev-parse", "HEAD")
    git(ws, "checkout", "-q", "-b", "pr")
    for path, content in AWKWARD_HEAD.items():
        (ws / path).parent.mkdir(parents=True, exist_ok=True)
        (ws / path).write_text(content)
    (ws / "bin.dat").write_bytes(b"q\0z\n")
    (ws / "mode.sh").chmod(0o755)
    git(ws, "rm", "-q", "plain.py")
    git(ws, "mv", "moved.txt", "renamed.txt")
    git(ws, "add", "-A")
    git(ws, "commit", "-q", "-m", "feat: the change")
    head = git(ws, "rev-parse", "HEAD")
    git(ws, "checkout", "-q", "--detach", head)
    git(ws, "config", "diff.noprefix", "true")
    git(ws, "config", "color.ui", "always")
    return ws, base, head


def test_prepare_writes_the_lines_that_the_range_changed(
    tmp_path: Path, fake_gh: Path, actions: dict[str, Path]
) -> None:
    ws, base, head = make_awkward(tmp_path)
    assert prepare(REPO, ws, base, head) == 0
    review = ws / ".review"
    diff = (review / "diff.patch").read_text()
    # The judge's diff, with a/ and b/ and no color whatever the checkout's configuration.
    assert "diff --git a/src/pkg/lines.py b/src/pkg/lines.py\n" in diff
    assert "\x1b" not in diff
    data = lines_of(ws)
    assert data["head"] == head
    assert data["files"] == {
        "bin.dat": [],
        "café.md": [[1, 1]],
        "dash.md": [[3, 3]],
        "docs/new.md": [[1, 3]],
        "mode.sh": [],
        "moved.txt": [],
        "plain.py": [],
        "renamed.txt": [],
        "src/pkg/lines.py": [[2, 2], [5, 6]],
        "tab\tname": [[1, 1]],
        "with space.txt": [[2, 2], [4, 4]],
    }
    tree = {*BASE_FILES, *AWKWARD_BASE, *AWKWARD_HEAD, "bin.dat", "renamed.txt"}
    assert data["tree"] == sorted(tree - {"plain.py", "moved.txt"})
    assert "could not be read" not in actions["summary"].read_text()


def test_the_lines_are_read_from_the_patch_as_git_writes_it() -> None:
    """A hunk's counts tell its lines from the headers; a path in quotes, with an octal escape
    or a quote of its own, and one that ends in git's tab read as the paths they are."""
    patch = (
        b'diff --git "a/q\\"uo\\303\\251.md" "b/q\\"uo\\303\\251.md"\n'
        b"index 1..2 100644\n"
        b'--- "a/q\\"uo\\303\\251.md"\n'
        b'+++ "b/q\\"uo\\303\\251.md"\n'
        b"@@ -1,2 +1,3 @@\n"
        b"--- a/not-a-header\n"
        b"+++ b/not-a-header\n"
        b" kept\n"
        b"+added\n"
        b"\\ No newline at end of file\n"
        b"diff --git a/sp ace.txt b/sp ace.txt\n"
        b"--- a/sp ace.txt\t\n"
        b"+++ b/sp ace.txt\t\n"
        b"@@ -3 +3,2 @@ def context():\n"
        b"-old\n"
        b"+new\n"
        b"+more\n"
    )
    assert fr.range_lines(patch) == {
        'q"uoé.md': [[1, 1], [3, 3]],
        "sp ace.txt": [[3, 4]],
    }
    assert fr.range_lines(b"") == {}


def test_a_range_writes_its_lines_too(tmp_path: Path, gh, actions: dict[str, Path]) -> None:
    ws, shas = make_line(tmp_path)
    gh(answers())
    assert range_prepare(ws, shas["m3"]) == 0
    data = lines_of(ws)
    assert data["head"] == shas["m3"]
    assert data["files"] == {
        "src/pkg/one.py": [[1, 1]],
        "src/pkg/three.py": [[1, 1]],
        "src/pkg/two.py": [[1, 1]],
    }
    assert "src/pkg/three.py" in data["tree"]
    material = fr.load_material(ws, ws / ".review")
    assert material.lines == {
        "src/pkg/one.py": ((1, 1),),
        "src/pkg/three.py": ((1, 1),),
        "src/pkg/two.py": ((1, 1),),
    }


# --- the unread head (.github#106) ----------------------------------------------------------


def test_a_head_whose_tree_cannot_be_read_is_named_as_that_head(
    tmp_path: Path, fake_gh: Path, actions: dict[str, Path], monkeypatch: pytest.MonkeyPatch
) -> None:
    ws, base, head = make_checkout(tmp_path, HEAD_CHANGES)
    read = fr._local_tree
    monkeypatch.setattr(fr, "_local_tree", lambda w, c: None if c == head else read(w, c))
    assert prepare(REPO, ws, base, head) == 0
    data = lines_of(ws)
    assert data["tree"] is None
    assert data["files"]["src/pkg/mod.py"] == [[1, 1]]
    summary = actions["summary"].read_text()
    assert (
        f"conventions: the tree of the judged commit {head} could not be read; a finding on a "
        "file that the judged range did not change is not compared\n"
    ) in summary
    material = fr.load_material(ws, ws / ".review")
    assert material.head_files is None


def marked_comment(mark: str, kind: dict) -> str:
    item = {**finding(file="src/pkg/new.py", line=None, text="A finding."), "mark": mark}
    result = {"verdict": "ready", "findings": [item], "range": kind}
    return fr.verdict_comment(result, REPO, "c" * 40)[0]


def test_the_comment_names_the_tree_that_could_not_be_read() -> None:
    pulled = marked_comment("not compared", {"release": False})
    assert (
        "1. **`src/pkg/new.py`** A finding. Blocks: no. Its file was not compared: the tree of "
        "the head could not be read.\n"
    ) in pulled
    ranged = marked_comment(
        "not compared", {"kind": "range", "commit": "c" * 40, "since": "a" * 40, "tag": "v0.1.0"}
    )
    assert (
        "1. **`src/pkg/new.py`** A finding. Blocks: no. Its file was not compared: the tree of "
        "the commit could not be read.\n"
    ) in ranged
    for comment in (pulled, ranged):
        assert "judged before" not in comment


def test_the_readme_gives_the_mark_in_the_comments_words() -> None:
    readme = flat((Path(__file__).resolve().parents[2] / "README.md").read_text())
    bullet = readme.split("- **The mark** (https://github.com/xippios/.github/issues/106): ", 1)[1]
    bullet = bullet.split(" - **", 1)[0]
    for words in fr.MARKS.values():
        assert f'"{words}"' in bullet, words
    assert "`.review/lines.json`" in bullet
    assert "a run reads a comment written before the mark by lines as it reads one" in bullet
    # Finding 1 of the review of #196: a carrier is no new finding and takes no mark.
    assert (
        "A finding that carries, as open, one of the run before is no new finding and carries no "
        "mark"
    ) in bullet
    assert 'where the commit\'s tree could not be read it says "the tree of the commit"' in readme
    assert "https://github.com/xippios/.github/issues/105" in readme


@pytest.mark.parametrize("mark", sorted(fr.MARKS))
def test_each_mark_reads_in_the_comment_and_the_hidden_line_carries_none(mark: str) -> None:
    comment = marked_comment(mark, {"release": False})
    assert f"Blocks: no. {fr.MARKS[mark]}\n" in comment
    run = fr.run_state(comment)
    assert run is not None
    assert run.findings == [finding(file="src/pkg/new.py", line=None, text="A finding.")]


# --- the rule on a finding that stops blocking (.github#105) --------------------------------

PULL_RULE = (
    "A finding of the run before that blocked stops blocking only as `fixed`, or with that one "
    "sentence in `reason`: `decided`, or `open` and carried by a finding that does not block, of "
    "which the comment says that it blocked before and no longer blocks, and why. An answer that "
    "lets it stop blocking without that sentence is refused."
)
RANGE_RULE = (
    "A finding of that run that blocked stops blocking only as `fixed`, or `open` and carried by "
    "a finding that does not block with that one sentence in `reason`, of which the comment says "
    "that it blocked before and no longer blocks, and why. An answer that lets it stop blocking "
    "without that sentence is refused."
)


def test_the_judges_instructions_state_when_a_finding_that_blocked_stops_blocking() -> None:
    """The judge meets the rule before the script refuses an answer, not as that refusal."""
    item = flat(fr.INSTRUCTIONS).split(" 5. ", 1)[1].split(" 6. ", 1)[0]
    assert PULL_RULE in item
    # After the sentence that says what `reason` holds, which it narrows.
    assert item.index("why it no longer blocks.") < item.index(PULL_RULE)
    built = flat(fr.RANGE_BUILT_INSTRUCTIONS)
    assert RANGE_RULE in built
    assert "decided" not in RANGE_RULE
    assert built.index("why it no longer blocks.") < built.index(RANGE_RULE)


# --- a comment written before the mark by lines -----------------------------------------------


def hidden(sha: str, findings: list[dict]) -> str:
    run = json.dumps({"head": sha, "findings": findings}, ensure_ascii=True, separators=(",", ":"))
    return "<!-- conventions-run: " + run.replace("<", "\\u003c").replace(">", "\\u003e") + " -->"


def range_comment_before(sha: str, findings: list[dict]) -> str:
    """The comment of a run on the range up to ``sha`` as the Verdict step wrote it before this
    step: its finding marked by its file since the head judged before."""
    return (
        "<!-- style: reviews/conventions -->\n"
        f"**Findings.** 1 finding, none blocking, at https://github.com/{REPO}/commit/{sha}.\n\n"
        "Judged: the commits from `v0.1.0` to this commit, before their release, against 2 "
        "documents of `README.md` on `main`.\n\n"
        "Built on: nothing. No run before judged a commit of this range, so the whole range was "
        "judged.\n\n"
        "1. **`src/pkg/two.py:1`** Two is spelled out. Blocks: no. Its file is unchanged since "
        "the head judged before.\n\n"
        f"{hidden(sha, findings)}\n"
    )


def pull_comment_before(head: str, findings: list[dict]) -> str:
    """The comment of a pull request's own review of ``head`` as written before this step."""
    return (
        "<!-- style: reviews/conventions -->\n"
        f"**Blocked.** 1 finding, 1 blocking, at https://github.com/{REPO}/commit/{head}.\n\n"
        "Judged: the release's range from `v0.1.0` to the head, against 2 documents of "
        "`README.md` on `main`.\n\n"
        "Built on: nothing. No run before judged a commit of this range, so the whole range was "
        "judged.\n\n"
        "1. **`CHANGELOG.md:1`** The section is thin. Blocks: yes. Its file changed since the "
        "head judged before.\n\n"
        f"{hidden(head, findings)}\n"
    )


def test_a_range_builds_on_a_comment_written_before_the_mark_by_lines(
    tmp_path: Path, gh, actions: dict[str, Path]
) -> None:
    """A caller between a run on its range and its release: the run after this step builds on
    the commit that a run before it judged, and does not judge that range again."""
    ws, shas = make_line(tmp_path)
    two = finding(file="src/pkg/two.py", line=1, text="Two is spelled out.")
    body = range_comment_before(shas["m2"], [two])
    # The same run in either form.
    assert fr.run_state(body) == fr.run_state(range_body(shas["m2"], "ready", [two]))
    gh(
        answers(
            {
                "checks": {shas["m2"]: [check("success")]},
                "pulls": merged_by(shas["m2"], 12),
                "pr_comments": {"12": [[stub_gh.comment(102, body)]]},
            }
        )
    )
    assert range_prepare(ws, shas["m3"]) == 0
    assert meta_of(ws)["built"] == {
        "commit": shas["m2"],
        "ready": True,
        "run": run_url(5),
        "by": "range",
    }
    diff = (ws / ".review" / "diff.patch").read_text()
    assert "+THREE = 3" in diff
    assert "TWO" not in diff
    assert lines_of(ws)["files"] == {"src/pkg/three.py": [[1, 1]]}


def test_a_pull_request_builds_on_its_own_comment_written_before_the_mark_by_lines(
    tmp_path: Path, gh, actions: dict[str, Path]
) -> None:
    ws, shas = make_release(tmp_path, rounds=2)
    before = finding(file="CHANGELOG.md", line=1, blocking=True, text="The section is thin.")
    gh(answers(view=pull_request([pr_comment(pull_comment_before(shas["rel1"], [before]))])))
    assert built_prepare(ws, shas["m3"], shas["head"], "--release") == 0
    meta = meta_of(ws)
    assert meta["built"] == {
        "commit": shas["rel1"],
        "ready": False,
        "run": None,
        "by": "pull request",
    }
    earlier = json.loads((ws / ".review" / "earlier.json").read_text())
    assert earlier["findings"] == [{"number": 1, **before, "file_changed": True}]
    assert lines_of(ws)["files"] == {"CHANGELOG.md": [[3, 3]]}
