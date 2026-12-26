"""This repository keeps its design decisions as records under `docs/adr/` (step 1 of .github 0.7.0,
#217). The first one states the organization's one stack for front ends and JSON contracts (#210),
and since its amendment it names no token of the theme (#214, step 1.1, #223).

Each record's status line names the question that decided it. The index, `docs/adr.md` and
`docs/adr.json`, is what `scripts/adr_index.py` writes from the records' headers, run here as
`adr-index.yml` runs a caller's, on Python's `-I`. The README's `## Documents` links the index, and
its section on changes names the commands that write a record, an amendment (#227) and the index.
The tests read the checkout alone, with no network and no tool of the coordinate workspace."""

import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
README = (ROOT / "README.md").read_text()
SCRIPT = ROOT / "scripts" / "adr_index.py"
RECORDS = ROOT / "docs" / "adr"
STACK = "https://github.com/xippios/coordinate/issues/181"
COLORS = "https://github.com/xippios/.github/issues/214"
TOKEN = re.compile(r"@theme|\b(?:primary|secondary|success|danger|warning|info)\b", re.IGNORECASE)
ISSUE = r"https://github\.com/xippios/[A-Za-z0-9._-]+/issues/\d+"
STATUS = re.compile(
    rf"Status: [^·]+ · Date: \d{{4}}-\d{{2}}-\d{{2}} · Decided by {ISSUE}(?:, {ISSUE})*(?: · .+)?"
)
DOCUMENT = re.compile(
    r"- \.github: \[([^\]]+)\]\(https://github\.com/xippios/\.github/blob/main/([^)#]+)\) — \S.*"
)


def section(name: str) -> str:
    """The README's section `name`, without its heading."""
    return README.split(f"\n## {name}\n", 1)[1].split("\n## ", 1)[0]


def test_every_record_names_the_question_that_decided_it() -> None:
    """The title carries the file's number, the status line names its question by its URL, and the
    three sections follow in their order."""
    records = sorted(RECORDS.glob("*.md"))
    assert records
    for path in records:
        title, _blank, status, *rest = path.read_text().splitlines()
        assert re.fullmatch(rf"# ADR-{path.name[:4]}: \S.*", title), path.name
        assert STATUS.fullmatch(status), path.name
        headings = [line for line in rest if line.startswith("## ")]
        assert headings == ["## Context", "## Decision", "## Consequences"], path.name


def test_the_first_record_is_the_stacks() -> None:
    [first] = RECORDS.glob("0001-*.md")
    status = first.read_text().splitlines()[2]
    assert f"Decided by {STACK}" in status.split(" · ")


def test_the_stacks_record_carries_its_amendment() -> None:
    """The status line names the question that amended the record, and one sentence of the text,
    which opens with `Amended`, names the same question."""
    [first] = RECORDS.glob("0001-*.md")
    _title, _blank, status, *rest = first.read_text().splitlines()
    assert re.search(rf" · Amended \d{{4}}-\d{{2}}-\d{{2}} by {re.escape(COLORS)}(?: · |$)", status)
    text = " ".join(" ".join(rest).split())
    assert COLORS in re.findall(rf"(?:\. |- )Amended by ({ISSUE})", text)


def test_the_stacks_record_names_no_token_of_the_theme() -> None:
    [first] = RECORDS.glob("0001-*.md")
    assert TOKEN.findall(first.read_text()) == []


def test_the_index_is_what_the_script_writes_from_the_records() -> None:
    done = subprocess.run(
        [sys.executable, "-I", str(SCRIPT), "--check"], capture_output=True, text=True, check=False
    )
    assert done.returncode == 0, done.stdout + done.stderr


def test_the_readme_links_the_index_among_its_documents() -> None:
    """Each item has the form of the coordinate workspaces, `- <repository>: [<path>](<URL>) — <what
    it is>`, and its URL names a file of this checkout."""
    items = [line for line in section("Documents").splitlines() if line.startswith("- ")]
    found = [DOCUMENT.fullmatch(item) for item in items]
    assert found
    assert None not in found, items
    paths = [match.groups() for match in found if match]
    assert ("docs/adr.md", "docs/adr.md") in paths
    for text, path in paths:
        assert text == path
        assert (ROOT / path).is_file(), path


def test_the_readme_names_the_commands_of_a_record_an_amendment_and_the_index() -> None:
    changing = " ".join(section("Changing this repository").split())
    assert "`coordinate adr new --worktree <path> --title " in changing
    assert "`coordinate adr amend ADR-NNNN --worktree <path> --question <ref>`" in changing
    assert "`python3 -I scripts/adr_index.py`" in changing


def test_the_readme_says_what_of_an_amendment_is_written_by_hand() -> None:
    """After the command, which writes the status line and the index, the paragraph names the
    sentence of the record's text by its first word (#227)."""
    paragraphs = section("Changing this repository").split("\n\n")
    [amending] = [text for text in paragraphs if "`coordinate adr amend " in text]
    hand = " ".join(amending.split()).split("--question <ref>`", 1)[1]
    assert "`Amended`" in hand
    assert "by hand" in hand
