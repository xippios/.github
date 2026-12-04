#!/usr/bin/env python3
"""The names of the conventions check: no real source's name in what binds (.github#169).

The job ``names`` of conventions.yml runs ``check`` on every pull request of the two repositories
that ``BINDS`` names, on the runner's ``python3 -I`` with the standard library alone, and makes
no model call. It reads what binds at the pull request's head and refuses each name of a real
source that it finds there, naming the file, the line and the repository whose answers gave the
name, and passes where it finds none.

- **The names** come from each source repository's recorded template answers,
  ``.copier-answers.yml`` at the head of its default branch, read for every repository of the
  owner in one query of GitHub's GraphQL API with the workflow's token, which reads the
  owner's public repositories: the slug, the import path, the source's name and the publisher,
  the first part of a nested import path, and the short name after the publisher where the
  source's name vouches for it (``vouched``). No list of names is written anywhere, so a new
  source is held from its first render.
- **What binds**: the trees and the documents that ``BINDS`` names for the repository, every
  file that git tracks at the head under them. The decision records, the dated reports and the
  changelogs tell history and are left alone wherever they stand (``tells_history``).
- **A one-letter slug** (the first trap): a name of one or two characters counts only where
  ``sdk-``, or the owner's name and a hyphen, a dot or a slash, qualifies it, as the
  repository, the distribution, the import path and the package's folder do, since as a word
  it is a variable, an axis or a letter of a list.
- **A host's slug** (the second trap): answers give names only where their repository is named
  ``sdk-`` and the slug that they record, as a source's and a publisher's shared package's are.
  A host that takes the template's general shape records a slug of its own, a word that core
  uses throughout, under a repository named otherwise.
- **A name inside a longer word** (the third trap): a letter or a digit beside it makes it a
  part of another word or of an unrelated identifier, so it counts not; any other character
  joins it to the longer word and it counts, as in a host's name, a URL, a repository's name,
  an import path, a tool's name or a variable. The parts of a name are joined by any one of
  ``-``, ``_``, ``.`` and ``/`` or by white space, so the slug stands for its import path, its
  tool prefix and its words in prose alike.
- **A citation**: the whole URL of a public record of the owner, an issue, a pull request, or a
  record or a report under ``docs/``, is taken out before the names are matched, as core's own
  test of what core names takes it out (sdk-core ADR-0065), so the name in a citation passes.

A read of the answers that fails, or that finds no source, fails the check: it passes nothing
that it did not read.
"""

import argparse
import json
import os
import re
import subprocess
import sys
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from pathlib import Path

BINDS: dict[str, tuple[str, ...]] = {
    # sdk-core ADR-0065, decision 5: the package, its tests and its scripts, the conventions, the
    # README, CLAUDE.md, the review checklist, the definition of done and the handover.
    "sdk-core": (
        "src/",
        "tests/",
        "scripts/",
        "README.md",
        "CLAUDE.md",
        "docs/conventions.md",
        "docs/review-checklist.md",
        "docs/definition-of-done.md",
        "docs/handover.md",
    ),
    # The rendered commands, the scaffolds of what binds a render by the same decision, the
    # package, its tests and its scripts, its README and CLAUDE.md with the rules and the layout
    # that CLAUDE.md loads, and the proofs.
    "sdk-template": (
        "template/.claude/commands/",
        "template/.claude/rules/",
        "template/src/",
        "template/tests/",
        "template/scripts/",
        "template/README.md.jinja",
        "template/CLAUDE.md.jinja",
        "template/docs/layout.md.jinja",
        "scripts/prove.sh",
    ),
}
"""What binds in each repository that the check reads: a path that ends in ``/`` is a tree.

A copy that nothing keeps in step: a change of what binds in either repository reaches it by a
row in this repository (README.md, "Changing this repository").
"""

HISTORY = re.compile(
    r"(?:^|/)(?:docs/adr/|docs/adr\.(?:md|json)$|docs/reports/|changelog/|CHANGELOG\.md(?:\.\w+)?$)"
)
"""The paths that tell history: the records, their index, the dated reports and the changelogs."""

QUERY = """
query($owner: String!, $endCursor: String) {
  repositoryOwner(login: $owner) {
    repositories(first: 100, after: $endCursor, orderBy: {field: NAME, direction: ASC}) {
      pageInfo { hasNextPage endCursor }
      nodes {
        name
        answers: object(expression: "HEAD:.copier-answers.yml") { ... on Blob { text } }
      }
    }
  }
}
"""
"""Every repository of the owner with its recorded answers, null where it records none."""

SEPARATOR = r"(?:[-_./]|\s+)"
"""What joins the parts of a name: a hyphen, an underscore, a dot, a slash or white space."""
BEFORE = r"(?<![^\W_])"
"""No letter and no digit before a name, so it is no part of another word (the third trap)."""
AFTER = r"(?![^\W_])"
"""No letter and no digit after a name."""
SHORT = 2
"""A name of at most this many characters counts only where it is qualified (the first trap)."""
TIMEOUT = 120
"""The seconds a call of ``gh`` or ``git`` may take."""


class ReadError(RuntimeError):
    """The answers or the files could not be read, so the check cannot judge."""


@dataclass(frozen=True)
class Source:
    """A source's recorded answers: its repository, slug, import path and name."""

    repository: str
    slug: str
    import_path: str
    name: str


@dataclass(frozen=True)
class Name:
    """One name of a source as the check matches it, with the answers that gave it."""

    parts: tuple[str, ...]
    givers: tuple[str, ...]
    pattern: re.Pattern[str]

    @property
    def text(self) -> str:
        """The name as the answers write it, its parts joined by spaces."""
        return " ".join(self.parts)


@dataclass(frozen=True)
class Finding:
    """A name found in what binds, where it stands."""

    path: str
    line: int
    found: str
    name: Name

    def __str__(self) -> str:
        """The finding as the job log names it."""
        return (
            f"{printable(self.path)}:{self.line}: {printable(self.found)} names a real source, "
            f"{' and '.join(self.name.givers)}"
        )


# --- output ------------------------------------------------------------------------------


def printable(text: str) -> str:
    """``text`` on one line, every character that is not printable as an escape."""
    return "".join(
        char if char.isprintable() else char.encode("unicode_escape").decode() for char in text
    )


def _escape_property(text: str) -> str:
    """``text`` as a property of a workflow command, GitHub's escapes for the five characters."""
    return (
        text.replace("%", "%25")
        .replace("\r", "%0D")
        .replace("\n", "%0A")
        .replace(":", "%3A")
        .replace(",", "%2C")
    )


def count(number: int, noun: str) -> str:
    """``number`` and ``noun``, in the plural but for one."""
    return f"{number} {noun}" if number == 1 else f"{number} {noun}s"


def _say(line: str) -> None:
    """Print ``line`` and append it to the job summary."""
    print(line, flush=True)
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with Path(summary).open("a", encoding="utf-8") as handle:
            handle.write(line + "\n")


# --- the answers -------------------------------------------------------------------------


def answers_of(text: str) -> dict[str, str]:
    """The scalar answers that copier records, one ``key: value`` per line.

    A value in single quotes is read with ``''`` as one quote, one in double quotes as JSON
    reads it, and a plain one as it stands; a line of any other form is left out.
    """
    answers: dict[str, str] = {}
    for line in text.splitlines():
        match = re.fullmatch(r"([A-Za-z_][A-Za-z0-9_]*):(?: +(.*))?", line.rstrip())
        if match is None:
            continue
        key, value = match.group(1), (match.group(2) or "").strip()
        if len(value) >= 2 and value[0] == value[-1] == "'":
            value = value[1:-1].replace("''", "'")
        elif len(value) >= 2 and value[0] == value[-1] == '"':
            try:
                value = str(json.loads(value))
            except ValueError:
                continue
        answers[key] = value
    return answers


def source_of(repository: str, text: str) -> Source | None:
    """The source whose answers ``text`` records, or None where they give no names.

    The answers give names only where they record a slug and their repository is named
    ``sdk-`` and that slug (the second trap): a source's repository and a publisher's shared
    package's are, and a host that records a slug of its own is not.
    """
    answers = answers_of(text)
    slug = answers.get("source_slug", "")
    if not slug or repository != f"sdk-{slug}":
        return None
    import_path = answers.get("import_path") or slug.replace("-", ".")
    return Source(repository, slug, import_path, answers.get("source_name", ""))


def pages_of(output: str) -> list[object]:
    """The JSON documents that ``gh api --paginate`` printed one after another."""
    decoder = json.JSONDecoder()
    pages: list[object] = []
    position = 0
    while output[position:].strip():
        while output[position].isspace():
            position += 1
        page, position = decoder.raw_decode(output, position)
        pages.append(page)
    return pages


def sources_from(output: str) -> list[Source]:
    """The sources that the pages of the query hold, in the order of their repositories."""
    sources = []
    for page in pages_of(output):
        if not isinstance(page, dict) or page.get("errors"):
            raise ReadError("the query of the repositories' answers returned errors")
        owner = (page.get("data") or {}).get("repositoryOwner")
        if not isinstance(owner, dict):
            raise ReadError("the query of the repositories' answers found no owner")
        for node in owner["repositories"]["nodes"]:
            answers = node.get("answers") or {}
            text = answers.get("text") if isinstance(answers, dict) else None
            if isinstance(text, str):
                source = source_of(str(node["name"]), text)
                if source is not None:
                    sources.append(source)
    return sources


def read_sources(owner: str) -> list[Source]:
    """Every source of ``owner`` by its recorded answers, read with the workflow's token."""
    args = ["gh", "api", "graphql", "--paginate", "-f", f"owner={owner}", "-f", f"query={QUERY}"]
    try:
        proc = subprocess.run(args, capture_output=True, text=True, check=False, timeout=TIMEOUT)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise ReadError(f"gh api graphql failed: {type(exc).__name__}") from exc
    if proc.returncode != 0:
        detail = printable(" ".join(proc.stderr.split()))[:300]
        raise ReadError(f"gh api graphql failed: {detail}")
    try:
        return sources_from(proc.stdout)
    except (ValueError, KeyError, TypeError) as exc:
        raise ReadError(f"the answer of gh api graphql did not read: {type(exc).__name__}") from exc


# --- the names ---------------------------------------------------------------------------


def parts_of(text: str) -> tuple[str, ...]:
    """The parts of a name, split where a separator stands, in lower case."""
    return tuple(part.lower() for part in re.split(SEPARATOR, text.strip()) if part)


def pattern_of(parts: Sequence[str], owner: str) -> re.Pattern[str]:
    """How the name of ``parts`` stands in a text, without case.

    A name of one or two characters counts only after ``sdk-``, after the owner's name and a
    hyphen, a dot or a slash (the first trap).
    """
    body = SEPARATOR.join(re.escape(part) for part in parts)
    if len("".join(parts)) <= SHORT:
        body = rf"(?:sdk-|{re.escape(owner)}[-./]){body}"
    return re.compile(rf"{BEFORE}{body}{AFTER}", re.IGNORECASE)


def vouched(part: str, name: str) -> bool:
    """Whether a source's recorded ``name`` vouches for ``part`` of its import path as a name.

    The name writes the part in capitals as a word of its own, as an acronym stands, or the
    part's letters are the initials of consecutive words of the name that start with a capital,
    a word in lower case among them, such as ``and``, passed over. A part of one or two
    characters is vouched for by neither, as the first trap holds it.
    """
    if len(part) <= SHORT:
        return False
    words = re.findall(r"[^\W_]+", name)
    if any(word.isupper() and word.lower() == part for word in words):
        return True
    initials = "".join(word[0] for word in words if word[0].isupper()).lower()
    return part in initials


def names_of(sources: Iterable[Source], owner: str) -> list[Name]:
    """The names of ``sources``, each once, with every answer that gives it.

    A part of a nested import path after its publisher counts alone where the source's recorded
    name vouches for it (``vouched``), so an acronym that a source goes by is a name and a part
    that is an ordinary word is none.
    """
    givers: dict[tuple[str, ...], list[str]] = {}
    for source in sources:
        imported = parts_of(source.import_path)
        named = [
            ("slug", parts_of(source.slug)),
            ("import path", imported),
            ("name", parts_of(source.name)),
        ]
        if len(imported) > 1:
            named.append(("publisher", imported[:1]))
            named += [
                ("short name", (part,)) for part in imported[1:] if vouched(part, source.name)
            ]
        for kind, parts in named:
            if not parts:
                continue
            giver = f"the {kind} that {source.repository} records"
            if giver not in givers.setdefault(parts, []):
                givers[parts].append(giver)
    return [
        Name(parts, tuple(given), pattern_of(parts, owner))
        for parts, given in sorted(givers.items())
    ]


# --- what binds --------------------------------------------------------------------------


def tells_history(path: str) -> bool:
    """Whether ``path`` is a record, a record's index, a dated report or a changelog."""
    return HISTORY.search(path) is not None


def binds(path: str, bound: Sequence[str]) -> bool:
    """Whether ``path`` is a file of what binds: under a tree of ``bound`` or one of its files."""
    if tells_history(path):
        return False
    return any(path.startswith(each) if each.endswith("/") else path == each for each in bound)


def bound_files(workspace: Path, bound: Sequence[str]) -> list[str]:
    """Every file that git tracks at the checkout's head under what binds, in order."""
    try:
        proc = subprocess.run(
            ["git", "-C", str(workspace), "ls-files", "-z"],
            capture_output=True,
            check=False,
            timeout=TIMEOUT,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise ReadError(f"git ls-files failed: {type(exc).__name__}") from exc
    if proc.returncode != 0:
        raise ReadError("git ls-files failed: " + printable(proc.stderr.decode(errors="replace")))
    paths = [path for path in proc.stdout.decode(errors="surrogateescape").split("\0") if path]
    return sorted(path for path in paths if binds(path, bound))


def citations(owner: str) -> re.Pattern[str]:
    """A whole URL of a public record of ``owner``: an issue, a pull request, a record or a report.

    The same form as core's own test of what core names takes out (sdk-core ADR-0065).
    """
    return re.compile(
        rf"https://github\.com/{re.escape(owner)}/[\w.-]+/"
        r"(?:(?:issues|pull)/\d+|blob/[\w.-]+/docs/(?:adr|reports)/[\w.-]+\.md)"
        r"(?:#[\w-]+)?"
    )


def findings_in(path: str, text: str, names: Sequence[Name], owner: str) -> list[Finding]:
    """Each name of ``names`` that ``text`` holds outside a citation, once where names overlap.

    A citation leaves its place to spaces, so the lines after it keep their numbers, and where
    two names cover one place, the longer stands for both.
    """
    bare = citations(owner).sub(lambda match: " " * len(match.group(0)), text)
    spans = [
        (match.start(), -match.end(), name)
        for name in names
        for match in name.pattern.finditer(bare)
    ]
    found: list[Finding] = []
    covered = -1
    for start, negative_end, name in sorted(spans, key=lambda span: span[:2]):
        if -negative_end <= covered:
            continue
        covered = -negative_end
        line = bare.count("\n", 0, start) + 1
        found.append(Finding(path, line, " ".join(bare[start:covered].split()), name))
    return found


def read_text(path: Path) -> str | None:
    """The text of the file at ``path``, or None where it is a link, no file or binary."""
    if path.is_symlink() or not path.is_file():
        return None
    data = path.read_bytes()
    if b"\0" in data[:8000]:
        return None
    return data.decode("utf-8", errors="replace")


# --- the check ---------------------------------------------------------------------------


def check(repo: str, workspace: Path) -> int:
    """Judge the head checked out in ``workspace`` of ``repo``: 0 passes, 1 fails."""
    owner, _, name = repo.partition("/")
    bound = BINDS.get(name)
    if bound is None:
        _say(f"conventions: the names check reads no binding files of {printable(repo)}")
        return 1
    try:
        sources = read_sources(owner)
        files = bound_files(workspace, bound)
    except ReadError as exc:
        _say(f"conventions: the names check cannot judge: {exc}")
        return 1
    if not sources:
        _say(f"conventions: the names check read no source's answers of {printable(owner)}")
        return 1
    names = names_of(sources, owner)
    found: list[Finding] = []
    for path in files:
        text = read_text(workspace / path)
        if text is not None:
            found += findings_in(path, text, names, owner)
    for finding in found:
        print(f"conventions: {finding}", flush=True)
        properties = f"file={_escape_property(finding.path)},line={finding.line}"
        print(f"::error {properties}::{finding.found} names a real source", flush=True)
    read = f"in {count(len(files), 'file')} of what binds, against the names of"
    read += f" {count(len(sources), 'source')}"
    if found:
        _say(f"conventions: {count(len(found), 'name')} of a real source {read}")
        return 1
    _say(f"conventions: no name of a real source {read}")
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    """Run the command that ``argv`` names."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    commands = parser.add_subparsers(dest="command", required=True)
    run = commands.add_parser("check", help="judge the head checked out in --workspace")
    run.add_argument("--repo", default=os.environ.get("REPO", ""))
    run.add_argument("--workspace", type=Path, required=True)
    args = parser.parse_args(argv)
    return check(args.repo, args.workspace)


if __name__ == "__main__":
    sys.exit(main())
