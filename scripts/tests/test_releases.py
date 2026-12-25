"""What a release of this repository changes, and the changelog it is written from (step 3 of
.github 0.7.0, #222).

A pull request titled `<version> Release` sets the version. The lock carries the manifest's version
in two places, `CHANGELOG.md` gets the section that `release.yml` publishes, and the README's line
for a repository that takes the package names the version's tag. The tests hold the four files to
one version, `0.0.0` until the first release, which has neither a section nor a tag. The versions
of a release that left a file behind are written by hand below.

The next release's entries wait as fragments under `changelog/`, one file a change, in the form of
the coordinate workspaces, whose tool writes the section from them. The test of the fragments holds
them to that form and refuses none that `coordinate pr new` takes (finding 3 of the review of
#229). The bullets that show both are written by hand below."""

import json
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
README = (ROOT / "README.md").read_text()
FRAGMENTS = ROOT / "changelog"
# The version of the manifest before the first release.
UNRELEASED = "0.0.0"
# The tag that the README's line for a consumer names.
TAG = re.compile(r"git\+https://git@github\.com/xippios/\.github\.git#v(\d+\.\d+\.\d+)")
FRAGMENT = re.compile(
    r"(?:added|changed|fixed|removed|security|breaking)-[a-z0-9]+(?:-[a-z0-9]+)*\.md"
)
# A citation in the parentheses that close a bullet, each kind that the form takes: a former entry
# of coordinate-core, a section, a record, by its repository's name where it is another's, a URL.
RECORD = r"ADR-(?:\d{4}|C\d{3})"
CITATION = re.compile(rf"C\d+|§\d+(?:\.\d+)*|(?:\.?[A-Za-z0-9][\w.-]* )?{RECORD}|https://[^\s,()]+")
# A row of this repository, for the bullets below.
ROW = "https://github.com/xippios/.github/issues/222"


def left_behind(version: str, lock: dict, changelog: str, readme: str) -> list[str]:
    """The files that do not stand at `version`, the manifest's. Before the first release that is
    the lock alone, since no section and no tag of `0.0.0` exists."""
    left = []
    if {lock["version"], lock["packages"][""]["version"]} != {version}:
        left.append("package-lock.json")
    if version == UNRELEASED:
        return left
    heading = rf"^## \[{re.escape(version)}\] - \d{{4}}-\d{{2}}-\d{{2}}$"
    if not re.search(heading, changelog, re.M):
        left.append("CHANGELOG.md")
    if set(TAG.findall(readme)) != {version}:
        left.append("README.md")
    return left


def releasing() -> str:
    """The README's section on the changelog and the release, as one line."""
    section = README.split("\n### The changelog and the release\n", 1)[1]
    return " ".join(re.split(r"\n##+ ", section, maxsplit=1)[0].split())


def fragments() -> list[Path]:
    """The files of the folder but its README and a hidden one, which are no fragments."""
    kept = (path for path in FRAGMENTS.iterdir() if not path.name.startswith("."))
    return sorted(path for path in kept if path.name != "README.md")


def faults(name: str, text: str) -> list[str]:
    """Where the fragment `name` leaves its form, [] where it keeps it: one bullet that citations
    close, its notes under it, and no line of more than 120 characters without its URLs."""
    lines = text.strip().splitlines()
    notes = [number for number, line in enumerate(lines) if line.startswith("  - ")]
    bullet = " ".join(lines[: notes[0]] if notes else lines).rstrip()
    closing = re.search(r"\(([^()]*)\)$", bullet)
    cited = closing.group(1).split(",") if closing else [""]
    widths = [len(re.sub(r"https?://[^\s,()]+", "", line).rstrip()) for line in lines]
    kept = {
        "name": FRAGMENT.fullmatch(name),
        "bullet": bullet.startswith("- ") and all(line.startswith("  ") for line in lines[1:]),
        "citations": all(CITATION.fullmatch(item.strip()) for item in cited),
        "width": max(widths, default=0) <= 120,
    }
    return [part for part, holds in kept.items() if not holds]


# --- the files of a release --------------------------------------------------------------------


def test_the_lock_the_changelog_and_the_readme_stand_at_the_manifests_version() -> None:
    version = json.loads((ROOT / "package.json").read_text())["version"]
    lock = json.loads((ROOT / "package-lock.json").read_text())
    changelog = (ROOT / "CHANGELOG.md").read_text()
    assert left_behind(version, lock, changelog, README) == []


@pytest.mark.parametrize(
    ("version", "top", "root", "heading", "tag", "left"),
    [
        ("0.0.0", "0.0.0", "0.0.0", "", "0.7.0", []),
        ("0.7.0", "0.7.0", "0.7.0", "## [0.7.0] - 2026-12-25", "0.7.0", []),
        ("0.7.0", "0.0.0", "0.7.0", "## [0.7.0] - 2026-12-25", "0.7.0", ["package-lock.json"]),
        ("0.7.0", "0.7.0", "0.0.0", "## [0.7.0] - 2026-12-25", "0.7.0", ["package-lock.json"]),
        ("0.7.0", "0.7.0", "0.7.0", "", "0.7.0", ["CHANGELOG.md"]),
        ("0.7.0", "0.7.0", "0.7.0", "## [0.7.0]", "0.7.0", ["CHANGELOG.md"]),
        ("0.8.0", "0.8.0", "0.8.0", "## [0.8.0] - 2027-01-04", "0.7.0", ["README.md"]),
    ],
)
def test_a_file_that_a_release_left_behind_is_named(
    version: str, top: str, root: str, heading: str, tag: str, left: list[str]
) -> None:
    lock = {"version": top, "packages": {"": {"version": root}}}
    changelog = f"# Changelog\n\n{heading}\n\n- A change.\n"
    readme = f'"@xippios/config": "git+https://git@github.com/xippios/.github.git#v{tag}"\n'
    assert left_behind(version, lock, changelog, readme) == left


# --- the changelog -----------------------------------------------------------------------------


def test_the_changelog_names_its_format_and_where_the_next_entries_wait() -> None:
    """The entries of the next release stand under `changelog/` alone, so the changelog keeps no
    `## [Unreleased]`, and each of its sections is a release's, with its date."""
    text = (ROOT / "CHANGELOG.md").read_text()
    assert text.startswith("# Changelog\n\n")
    assert "https://keepachangelog.com/en/1.1.0/" in text
    assert "(changelog/README.md)" in text
    for heading in re.findall(r"^## .*$", text, re.M):
        assert re.fullmatch(r"## \[\d+\.\d+\.\d+\] - \d{4}-\d{2}-\d{2}", heading), heading


def test_the_folders_readme_says_what_a_fragment_is() -> None:
    text = " ".join((FRAGMENTS / "README.md").read_text().split())
    assert "`changelog/<group>-<slug>.md`" in text
    for group in ("added", "changed", "fixed", "removed", "security", "breaking"):
        assert f"`{group}`" in text, group
    assert "`coordinate style record/changelog`" in text


def test_each_fragment_is_one_bullet_that_its_citations_close() -> None:
    """The release refuses a file of another name or another shape. After a release the folder holds
    its README alone."""
    for path in fragments():
        assert faults(path.name, path.read_text()) == [], path.name


@pytest.mark.parametrize(
    "closing",
    [
        f"({ROW})",
        f"(ADR-0002, {ROW})",
        f"(ADR-C040, {ROW})",
        f"(C57, {ROW})",
        f"(§4, §9.2, {ROW})",
        f"(sdk-core ADR-0065, .github ADR-0001, {ROW})",
        f"(C57,\n  {ROW},\n  {ROW})",
        f"({ROW})\n  - Hand-apply: Move the line\n    into `.npmrc` (once).",
        f"({ROW}) \n  - Hand-apply: Move the line.",
    ],
)
def test_a_fragment_closes_with_every_citation_of_the_form(closing: str) -> None:
    """A record of this repository, a former entry of coordinate-core, a section, a record of
    another repository by its name, and a URL. A space after them, over a note, is no fault."""
    assert faults("added-x.md", f"- A change.\n  {closing}\n") == []


@pytest.mark.parametrize(
    ("name", "text", "left"),
    [
        ("new-x.md", f"- A change. ({ROW})\n", ["name"]),
        ("added-x.md", f"A change. ({ROW})\n", ["bullet"]),
        ("added-x.md", f"- A change. ({ROW})\n- Another. ({ROW})\n", ["bullet"]),
        ("added-x.md", "- A change.\n", ["citations"]),
        ("added-x.md", f"- A change. (row 222, {ROW})\n", ["citations"]),
        ("added-x.md", f"- A change. ({ROW}) More.\n", ["citations"]),
        ("added-x.md", f"- {'x' * 119} ({ROW})\n", ["width"]),
    ],
)
def test_a_fragment_out_of_the_form_is_refused(name: str, text: str, left: list[str]) -> None:
    assert faults(name, text) == left


# --- the README --------------------------------------------------------------------------------


def test_the_readme_says_how_this_repository_releases() -> None:
    """It names each file that a release changes, the command that writes the section and the
    workflow that tags."""
    text = releasing()
    assert "titled `<version> Release`" in text
    for name in ("package.json", "package-lock.json", "CHANGELOG.md", "changelog/", "README.md"):
        assert f"`{name}`" in text, name
    assert "`coordinate changelog assemble <version> --worktree <path>`" in text
    assert "`release.yml`" in text


def test_the_readme_says_that_a_pull_request_brings_its_fragment() -> None:
    text = releasing()
    assert "`coordinate pr new` refuses" in text
    assert '`--no-changelog "<reason>"`' in text
