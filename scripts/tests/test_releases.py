"""What a release of this repository changes, and the changelog it is written from (step 3 of
.github 0.7.0, #222).

A pull request titled `<version> Release` sets the version. The lock carries the manifest's version
in two places, `CHANGELOG.md` gets the section that `release.yml` publishes, and the README's line
for a repository that takes the package names the version's tag. The tests hold the four files to
one version, `0.0.0` until the first release, which has neither a section nor a tag. The versions
of a release that left a file behind are written by hand below.

The next release's entries wait as fragments under `changelog/`, one file a change, in the form of
the coordinate workspaces, whose tool writes the section from them."""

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
# The citations that close a bullet, a record of this repository or a URL each.
CLOSING = re.compile(r"\((?:(?:ADR-\d{4}|https://[^\s,()]+)(?:, |(?=\))))+\)")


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
    return sorted(path for path in FRAGMENTS.iterdir() if path.name != "README.md")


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
        assert FRAGMENT.fullmatch(path.name), path.name
        first, *rest = path.read_text().splitlines()
        assert first.startswith("- "), path.name
        assert all(line.startswith("  ") for line in rest), path.name
        bullet = [line for line in (first, *rest) if not line.startswith("  - ")]
        assert CLOSING.search(" ".join(bullet)), path.name
        for line in (first, *rest):
            assert len(re.sub(r"https://[^\s,()]+", "", line)) <= 120, path.name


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
