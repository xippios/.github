"""A workflow of this repository tags its release (step 3 of .github 0.7.0, #222, ADR-0002).

`release.yml` runs on a push to `main` that changes `package.json` and on a dispatch, and its one
job alone gets `contents: write`. It reads the version of `package.json` and its section
`## [<version>] - <date>` of `CHANGELOG.md`. Where no tag `v<version>` stands, it sets an annotated
one on the commit that brought the version and pushes it, and where the version has no GitHub
release, it then publishes one with that section as its notes (finding 1 of the review of #229).
Where both stand, or no section does, it does nothing and passes.

The tests read the declaration as text, and run the workflow's own steps on a throwaway `main` with
a bare `origin`, under `bash -e` as the runner does. A step runs where its condition holds on the
outputs of the first. The commits, the `package.json` and the `CHANGELOG.md` of that repository are
written by hand below, and so is the `gh` that stands in for GitHub's, so no test reaches GitHub."""

import json
import os
import re
import stat
import subprocess
import sys
from dataclasses import dataclass
from functools import cache
from pathlib import Path

import pytest
from expressions import holds
from workflow_yaml import parse

ROOT = Path(__file__).resolve().parents[2]
WORKFLOWS = ROOT / ".github" / "workflows"
README = (ROOT / "README.md").read_text()
# The section of the release before, and that of the release under test, dated or not.
FIRST = "## [0.1.0] - 2026-01-01\n\n### Added\n\n- First.\n"
SECOND = "### Added\n\n- Second.\n\n### Fixed\n\n- A fault, with `code` and $HOME."
DATE = " - 2026-12-25"
PYTHON3 = '#!/bin/sh\nexec "$PYTHON" "$@"\n'
# `gh` as the workflow calls it, with the releases of GitHub in the folder $RELEASES. It asks for a
# token, finds a release by its tag, and makes one unless it stands or $RELEASES/refused does. At
# the call that makes one it writes down its arguments and the commit that the tag names in $ORIGIN.
GH = """\
#!/bin/sh
[ -n "$GH_TOKEN" ] || { echo "gh: GH_TOKEN is not set" >&2; exit 4; }
case "$1 $2" in
  "release view")
    [ -e "$RELEASES/$3" ] || { echo "release not found" >&2; exit 1; }
    ;;
  "release create")
    printf '%s\\n' "$@" > "$RELEASES/calls"
    git --git-dir "$ORIGIN" rev-parse -q --verify "$3^{commit}" > "$RELEASES/tagged"
    [ ! -e "$RELEASES/refused" ] || { echo "HTTP 502" >&2; exit 1; }
    [ ! -e "$RELEASES/$3" ] || { echo "the release exists" >&2; exit 1; }
    touch "$RELEASES/$3"
    ;;
  *) echo "gh: $*" >&2; exit 2 ;;
esac
"""
# The one call of `gh` that makes the release of 0.2.0.
PUBLISHED = [
    *("release", "create", "v0.2.0"),
    *("--title", ".github 0.2.0", "--notes-file", "notes.md"),
]


@cache
def workflow() -> str:
    """Read lazily, so a missing workflow fails each test and not the collection."""
    return (WORKFLOWS / "release.yml").read_text()


def job() -> str:
    """The text of the workflow's jobs."""
    return workflow().split("\njobs:\n", 1)[1]


def steps() -> list[str]:
    """The names of the steps after the checkout, in the order of the file."""
    return re.findall(r"^      - name: (.+)$", job(), re.M)


def step(name: str) -> str:
    """The text of the step `name`, from its line `- name:` to the next step."""
    return job().split(f"      - name: {name}\n", 1)[1].split("\n      - ", 1)[0] + "\n"


def script(name: str) -> str:
    """The `run:` script of the step `name`."""
    lines = step(name).split("        run: |\n", 1)[1].splitlines()
    assert all(line.startswith("          ") for line in lines if line), name
    return "\n".join(line[10:] for line in lines) + "\n"


def conditions(text: str) -> list[str]:
    """The condition that `text`, a job without its steps or a step, carries, or none."""
    return re.findall(r"^(?: {4}| {8})if: (.+)$", text, re.M)


def environment(name: str, outputs: dict[str, str]) -> dict[str, str]:
    """What the step `name` names under `env:`, with the outputs of the first step."""
    given = outputs | {"token": "no-token"}
    reference = r"\$\{\{ (?:steps\.version\.outputs|github)\.(\w+) \}\}"
    block = step(name).split("        run: |\n", 1)[0]
    return {
        key: re.sub(reference, lambda match: given[match.group(1)], value)
        for key, value in re.findall(r"^          ([A-Z_]+): (.+)$", block, re.M)
    }


def manifest(version: str, **more: object) -> str:
    return json.dumps({"name": "x", "version": version, **more}, indent=2) + "\n"


def changelog(date: str) -> str:
    """A changelog with the section of 0.2.0 above that of 0.1.0, dated where `date` is."""
    return f"# Changelog\n\nIts sections.\n\n## [0.2.0]{date}\n\n{SECOND}\n\n{FIRST}"


# The files of the release 0.2.0, its section dated.
RELEASE = {"package.json": manifest("0.2.0"), "CHANGELOG.md": changelog(DATE)}


@dataclass
class Run:
    """What one run of the workflow left: the exit code of its last step, the outputs of its first,
    the arguments of the call of `gh` that makes a release, the commit that the tag named in
    `origin` at that call, the notes it wrote and its log."""

    code: int
    outputs: dict[str, str]
    calls: list[str]
    tagged: str
    notes: str
    log: str


class Repository:
    """A throwaway `main` with a bare `origin`, whose first commit holds the release before."""

    def __init__(self, folder: Path) -> None:
        self.folder, self.origin, self.main = folder, folder / "origin.git", folder / "main"
        self.main.mkdir()
        self.git("init", "-q", "--bare", "-b", "main", str(self.origin))
        self.git("init", "-q", "-b", "main")
        self.git("remote", "add", "origin", str(self.origin))
        self.commit(
            "0.1.0",
            {"package.json": manifest("0.1.0"), "CHANGELOG.md": f"# Changelog\n\n{FIRST}"},
        )
        (folder / "bin").mkdir()
        (folder / "releases").mkdir()
        for name, text in (("python3", PYTHON3), ("gh", GH)):
            path = folder / "bin" / name
            path.write_text(text)
            path.chmod(path.stat().st_mode | stat.S_IXUSR)

    def git(self, *args: str) -> str:
        done = subprocess.run(
            ["git", *args], cwd=self.main, capture_output=True, text=True, check=False
        )
        assert done.returncode == 0, f"{args}\n{done.stdout}{done.stderr}"
        return done.stdout.strip()

    def commit(self, message: str, files: dict[str, str]) -> str:
        """A commit of `files`, by its hash."""
        for name, text in files.items():
            path = self.main / name
            path.parent.mkdir(exist_ok=True)
            path.write_text(text)
        self.git("add", "--all")
        self.git("commit", "-q", "-m", message)
        return self.git("rev-parse", "HEAD")

    def merge(self, branch: str, *changes: dict[str, str]) -> str:
        """A pull request of one commit for each of `changes`, merged into `main` by a merge commit
        as GitHub merges one, and pushed. The merge, by its hash."""
        self.git("checkout", "-q", "-b", branch)
        for files in changes:
            self.commit(branch, files)
        self.git("checkout", "-q", "main")
        self.git("merge", "-q", "--no-ff", "-m", f"Merge {branch}", branch)
        self.git("push", "-q", "origin", "main")
        return self.git("rev-parse", "HEAD")

    def tag(self, version: str = "0.2.0") -> str:
        """The commit that the tag of `version` names in `origin`, or nothing where no run pushed
        it."""
        listed = self.git("ls-remote", "--tags", "origin", f"v{version}^{{}}")
        return listed.split()[0] if listed else ""

    def shell(self, name: str, env: dict[str, str], checkout: Path) -> tuple[int, str]:
        """The step `name` as the runner runs it, whose git has no identity and whose `gh` has no
        token of its own."""
        own = ("GIT_AUTHOR_", "GIT_COMMITTER_", "GH_", "GITHUB_")
        given = {key: value for key, value in os.environ.items() if not key.startswith(own)}
        given |= {
            "PATH": f"{self.folder / 'bin'}{os.pathsep}{os.environ['PATH']}",
            "PYTHON": sys.executable,
            "ORIGIN": str(self.origin),
            "RELEASES": str(self.folder / "releases"),
            "GITHUB_OUTPUT": str(self.folder / "output"),
        }
        done = subprocess.run(
            ["bash", "-e", "-c", script(name)],
            cwd=checkout,
            env=given | env,
            capture_output=True,
            text=True,
            check=False,
        )
        return done.returncode, done.stdout + done.stderr

    def release(self, checkout: Path | None = None) -> Run:
        """One run of the workflow on `main`, or on another checkout of `origin`, which it leaves as
        it found it: each step in the order of the file, where its condition holds, up to the first
        that fails."""
        checkout = checkout or self.main
        kept = {
            name: self.folder / name for name in ("releases/calls", "releases/tagged", "output")
        }
        for path in kept.values():
            path.write_text("")
        code, log, outputs = 0, "", {}
        for name in steps():
            # GitHub reads an output that no step wrote as ''.
            read = {"version": {"outputs": {"tagged": "", "section": ""} | outputs}}
            if not all(holds(each, {"steps": read}) for each in conditions(step(name))):
                continue
            code, more = self.shell(name, environment(name, outputs), checkout)
            log += more
            written = kept["output"].read_text().splitlines()
            outputs = dict(line.split("=", 1) for line in written)
            if code != 0:
                break
        notes = checkout / "notes.md"
        text = notes.read_text() if notes.exists() else ""
        notes.unlink(missing_ok=True)
        calls = kept["releases/calls"].read_text().splitlines()
        return Run(code, outputs, calls, kept["releases/tagged"].read_text().strip(), text, log)

    def refuse(self, refused: bool) -> None:
        """Whether GitHub refuses to make a release from now on."""
        path = self.folder / "releases" / "refused"
        path.touch() if refused else path.unlink()

    def fresh(self) -> Path:
        """A checkout of `origin` as the runner makes one for each run, with its tags."""
        checkout = self.folder / f"checkout-{len(list(self.folder.glob('checkout-*')))}"
        self.git("clone", "-q", str(self.origin), str(checkout))
        return checkout


@pytest.fixture
def repository(tmp_path: Path) -> Repository:
    return Repository(tmp_path)


def found(commit: str) -> dict[str, str]:
    """The outputs of the first step where it found `commit` to tag as 0.2.0."""
    return {"version": "0.2.0", "tagged": "no", "section": "yes", "commit": commit}


# --- the declaration ---------------------------------------------------------------------------


def test_a_push_that_changes_the_manifest_and_a_dispatch_start_it_and_no_caller_does() -> None:
    head = parse(workflow().split("\njobs:\n", 1)[0])
    assert head["name"] == "Release"
    assert head["on"] == {
        "push": {"branches": ["main"], "paths": ["package.json"]},
        "workflow_dispatch": None,
    }


def test_the_one_job_alone_is_granted_a_write() -> None:
    """The top of the file grants a read, as every other workflow here does, and the job's own
    grant takes its place."""
    top, jobs = workflow().split("\njobs:\n", 1)
    assert parse(top)["permissions"] == {"contents": "read"}
    assert re.findall(r"^  (\S+):$", jobs, re.M) == ["release"]
    assert "\n    permissions:\n      contents: write\n    steps:\n" in jobs
    assert len(re.findall(r": write\b", workflow())) == 1
    assert "secrets" not in workflow()


@pytest.mark.parametrize(
    ("ref", "started"),
    [
        ("refs/heads/main", True),
        ("refs/heads/step/0.7.0-3", False),
        ("refs/heads/feature/main", False),
        ("refs/tags/main", False),
    ],
)
def test_the_job_runs_on_main_alone(ref: str, started: bool) -> None:
    """A dispatch names a branch or a tag, and one on another ref starts no job."""
    [found] = conditions(job().split("    steps:\n", 1)[0])
    assert holds(found, {"github": {"ref": ref}}) == started


def test_the_job_is_named_for_its_check_and_times_out() -> None:
    assert job().startswith("  release:\n    name: release\n")
    assert "\n    timeout-minutes: 5\n" in job()


def test_the_checkout_is_the_one_spelling_pins_with_the_history_and_the_token() -> None:
    """The first parents are read down to the release's merge, and the push of the tag takes the
    token that the checkout keeps. No other action runs, so the job reads the version with the
    `python3` that the runner holds."""
    pin = re.compile(r"uses: (\S+@\S+ # v[\d.]+)$", re.M)
    [pinned] = [
        each
        for each in pin.findall((WORKFLOWS / "spelling.yml").read_text())
        if each.startswith("actions/checkout@")
    ]
    assert pin.findall(job()) == [pinned]
    assert job().count("uses: ") == 1
    checkout = job().split("    steps:\n", 1)[1].split("\n      - name: ", 1)[0]
    assert "\n          fetch-depth: 0\n" in checkout
    assert checkout.endswith("\n          persist-credentials: true")


def test_a_value_reaches_a_script_through_its_environment() -> None:
    for name in steps():
        assert "${{" not in script(name), name


# --- what a run does ---------------------------------------------------------------------------


def test_a_version_without_a_section_releases_nothing(repository: Repository) -> None:
    """The manifest stands at `0.0.0` until the first release, and this repository's changelog has
    no section of that version, so the merge that brings the workflow tags nothing and passes."""
    own = (ROOT / "CHANGELOG.md").read_text()
    repository.merge("package", {"package.json": manifest("0.0.0"), "CHANGELOG.md": own})
    run = repository.release()
    assert (run.code, run.calls, run.notes) == (0, [], ""), run.log
    assert run.outputs == {"version": "0.0.0", "tagged": "no", "section": "no"}
    assert repository.git("ls-remote", "--tags", "origin") == ""


def test_the_merge_that_brought_the_version_is_tagged_once(repository: Repository) -> None:
    """The tag names the release's merge and not the commit of its branch that changed the version.
    The notes are its section alone. The tag stands in `origin` before the release is made, since
    `gh` would else make the tag itself, on the head of `main` (finding 2 of the review of #229).
    A second run finds the tag and the release and does nothing."""
    merge = repository.merge(
        "release", {"package.json": manifest("0.2.0")}, {"CHANGELOG.md": changelog(DATE)}
    )
    run = repository.release()
    assert run.code == 0, run.log
    assert run.outputs == found(merge)
    assert (run.calls, run.tagged) == (PUBLISHED, merge)
    assert run.notes == SECOND
    assert repository.tag() == merge
    again = repository.release()
    assert (again.code, again.calls, again.notes) == (0, [], ""), again.log
    assert again.outputs == {"version": "0.2.0", "tagged": "yes"}
    assert repository.tag() == merge


def test_the_tag_is_annotated_by_the_workflows_own_identity(repository: Repository) -> None:
    repository.merge("release", RELEASE)
    assert repository.release().code == 0
    kind = repository.git(
        "for-each-ref", "--format=%(objecttype) %(taggername) %(subject)", "refs/tags/v0.2.0"
    )
    assert kind == "tag github-actions[bot] .github 0.2.0"


# The merges after a release whose section carried no date, each of which leaves the version.
LATER = {
    "fragment": {"changelog/fixed-x.md": "- X.\n"},
    "dependency": {"package.json": manifest("0.2.0", dependencies={"y": "^0.2.0"})},
    "dated": {"CHANGELOG.md": changelog(DATE)},
}


@pytest.mark.parametrize(
    "later", [("fragment", "dependency", "dated"), ("fragment", "dated", "dependency")]
)
def test_a_run_after_later_merges_tags_the_releases_merge(
    repository: Repository, later: tuple[str, ...]
) -> None:
    """A section without a date is none of a release, so its merge tags nothing. The run after the
    section got its date tags the release's merge, neither the head nor the last merge that changed
    `package.json`, so no later merge is in the tag."""
    merge = repository.merge("release", RELEASE | {"CHANGELOG.md": changelog("")})
    undated = repository.release()
    assert (undated.code, undated.outputs.get("section")) == (0, "no"), undated.log
    assert repository.tag() == ""
    heads = [repository.merge(name, LATER[name]) for name in later]
    run = repository.release()
    assert run.code == 0, run.log
    assert run.outputs == found(merge)
    assert run.notes == SECOND
    assert repository.tag() == merge
    assert merge not in heads


def test_another_version_in_the_manifest_moves_no_tag(repository: Repository) -> None:
    """The manifest's own `version` counts, as JSON reads it, and no other line with that text."""
    before = {"package.json": manifest("0.1.0", config={"version": "0.2.0"})}
    repository.merge("before", before)
    merge = repository.merge("release", {"package.json": '{"version":"0.2.0"}'})
    repository.merge("after", {"package.json": manifest("0.2.0", config={"version": "0.2.0"})})
    repository.merge("dated", LATER["dated"])
    run = repository.release()
    assert (run.code, run.outputs) == (0, found(merge)), run.log
    assert repository.tag() == merge


def test_a_version_brought_again_after_a_revert_tags_the_second_merge(
    repository: Repository,
) -> None:
    first = repository.merge("release", {"package.json": manifest("0.2.0")})
    repository.merge("revert", {"package.json": manifest("0.1.0")})
    second = repository.merge("again", RELEASE)
    repository.merge("fragment", LATER["fragment"])
    run = repository.release()
    assert (run.code, run.outputs) == (0, found(second)), run.log
    assert repository.tag() == second != first


def test_a_commit_whose_first_parent_has_no_manifest_brought_its_version(
    repository: Repository,
) -> None:
    """A root commit has no first parent, and a merge may bring the file where none was."""
    root = repository.git("rev-parse", "HEAD")
    run = repository.release()
    assert (run.code, run.outputs.get("commit")) == (0, root), run.log
    assert repository.tag("0.1.0") == root
    repository.git("rm", "-q", "package.json")
    repository.merge("drop", {})
    merge = repository.merge("release", RELEASE)
    run = repository.release()
    assert (run.code, run.outputs) == (0, found(merge)), run.log
    assert repository.tag() == merge


def test_a_manifest_on_the_way_that_does_not_parse_fails_the_run(repository: Repository) -> None:
    """Nobody can read which version such a file holds, so the run tags nothing by a guess."""
    repository.merge("release", {"package.json": manifest("0.2.0")})
    repository.merge("broken", {"package.json": manifest("0.2.0") + "}"})
    repository.merge("mended", RELEASE)
    run = repository.release()
    assert run.code != 0, run.log
    assert "does not parse" in run.log
    assert any(line.startswith("::error::release: ") for line in run.log.splitlines()), run.log
    assert (run.calls, repository.tag()) == ([], "")


def test_a_shallow_checkout_fails_the_run(repository: Repository) -> None:
    """A checkout of the head alone would read the head as a root that brought the version."""
    repository.merge("release", RELEASE)
    repository.merge("fragment", LATER["fragment"])
    shallow = repository.folder / "shallow"
    repository.git("clone", "-q", "--depth", "1", repository.origin.as_uri(), str(shallow))
    run = repository.release(shallow)
    assert run.code != 0, run.log
    assert "shallow" in run.log
    assert (run.calls, repository.tag()) == ([], "")


def test_a_release_that_a_failed_run_left_out_is_published_by_the_next(
    repository: Repository,
) -> None:
    """The tag is pushed first, so a run that fails at the release leaves a tag without one. The
    next run, whose checkout holds the tag and a later merge, publishes the release with the section
    and leaves the tag as it is. The run after it finds both and does nothing."""
    merge = repository.merge("release", RELEASE)
    repository.refuse(True)
    failed = repository.release()
    assert (failed.code != 0, failed.calls) == (True, PUBLISHED), failed.log
    assert repository.tag() == merge
    tags = repository.git("ls-remote", "--tags", "origin")
    repository.refuse(False)
    repository.merge("fragment", LATER["fragment"])
    run = repository.release(repository.fresh())
    assert (run.code, run.calls, run.notes) == (0, PUBLISHED, SECOND), run.log
    assert run.outputs == {"version": "0.2.0", "tagged": "yes", "section": "yes"}
    assert repository.git("ls-remote", "--tags", "origin") == tags
    again = repository.release(repository.fresh())
    assert (again.code, again.calls, again.notes) == (0, [], ""), again.log


def test_a_tag_whose_version_has_no_section_gets_no_release(repository: Repository) -> None:
    """The release has no text to publish, so the run does nothing and passes."""
    repository.merge("release", RELEASE | {"CHANGELOG.md": changelog("")})
    repository.git("tag", "-a", "v0.2.0", "-m", "by hand")
    repository.git("push", "-q", "origin", "v0.2.0")
    run = repository.release(repository.fresh())
    assert (run.code, run.calls, run.notes) == (0, [], ""), run.log
    assert run.outputs == {"version": "0.2.0", "tagged": "yes", "section": "no"}


# --- the README --------------------------------------------------------------------------------


def test_the_readmes_entry_says_what_a_run_does_and_what_the_tag_serves() -> None:
    entry = README.split("\n- **`.github/workflows/release.yml`**", 1)[1]
    entry = " ".join(entry.split("\n\nEvery action in the workflows", 1)[0].split())
    assert "Its one job alone gets `contents: write`" in entry
    assert "`## [<version>] - <date>`" in entry
    assert "`v<version>`" in entry
    assert "ADR-0002" in entry
    assert "calling the reusable workflows at `main`" in entry
