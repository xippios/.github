"""The names of the conventions check (step 8 of .github 0.6.0, .github#169): the job `names` of
conventions.yml refuses the name of a real source in what binds sdk-core and sdk-template, on every
pull request of the two and of no other caller, with no model call. `scripts/names.py` takes the
names from each source repository's recorded template answers, so no list of names stands anywhere,
reads every file that git tracks at the head under what binds, leaves the records, the reports and
the changelogs alone, and carries a rule for each of the row's three traps: a one-letter slug, a
host's slug and a name inside a longer word. A citation of the organization's record passes, as
core's own test of what core names lets it pass.

The tests read an invented organization whose sources are invented too, beside the invented source
`example`, so no real source's name stands here."""

import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import names
import pytest
from expressions import holds

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "names.py"
WORKFLOW = (ROOT / ".github" / "workflows" / "conventions.yml").read_text()
README = (ROOT / "README.md").read_text()
OWNER = "xippios"
CORE = f"{OWNER}/sdk-core"
TEMPLATE = f"{OWNER}/sdk-template"
FOUR = ["opened", "synchronize", "reopened", "edited"]


def answers(**values: str) -> str:
    """Recorded answers of the template, as copier writes them: its two lines, then each key."""
    lines = [
        "# Changes here will be overwritten by Copier; NEVER EDIT MANUALLY",
        "_commit: v0.5.0",
        f"_src_path: https://github.com/{OWNER}/sdk-template.git",
    ]
    lines += [f"{key}: {value}" for key, value in sorted(values.items())]
    return "\n".join(lines) + "\n"


# The repositories of the invented organization, each with its recorded answers or none: a nested
# source, a flat one, one whose slug is one letter, a publisher's shared package in the template's
# general shape, a host in that shape, a repository of another template and one with no answers.
REPOSITORIES: dict[str, str | None] = {
    "sdk-quux-rates": answers(
        shape="source",
        source_slug="quux-rates",
        import_path="quux.rates",
        source_name="Quux Rates Online",
    ),
    "sdk-zorbstat": answers(
        shape="source",
        source_slug="zorbstat",
        import_path="zorbstat",
        source_name="Zorbstat dissemination API",
    ),
    "sdk-q": answers(shape="source", source_slug="q", import_path="q", source_name="Q Feed v2"),
    "sdk-quux-shared": answers(
        shape="general",
        source_slug="quux-shared",
        import_path="quux.shared",
        repository_name="sdk-quux-shared",
        source_name="'Shared code of the Quux sources'",
    ),
    "xippios-kit": answers(
        shape="general",
        source_slug="kit",
        import_path="kit",
        repository_name="xippios-kit",
        source_name="The kit host for the sources",
    ),
    "web-thing": f"_src_path: https://github.com/{OWNER}/web-template.git\nproject_name: thing\n",
    "sdk-core": None,
}
SOURCES = ["sdk-q", "sdk-quux-rates", "sdk-quux-shared", "sdk-zorbstat"]


def page(repositories: dict[str, str | None], *, more: bool = False) -> dict:
    """One page of the query's answer, as GitHub's GraphQL API gives it."""
    nodes = [
        {"name": name, "answers": None if text is None else {"text": text}}
        for name, text in repositories.items()
    ]
    return {
        "data": {
            "repositoryOwner": {
                "repositories": {
                    "pageInfo": {"hasNextPage": more, "endCursor": "Y3Vyc29y" if more else None},
                    "nodes": nodes,
                }
            }
        }
    }


def names_of(repositories: dict[str, str | None] = REPOSITORIES) -> list[names.Name]:
    return names.names_of(names.sources_from(json.dumps(page(repositories))), OWNER)


def found(text: str, path: str = "src/xippios/core/series.py") -> list[tuple[int, str]]:
    """Each name that `text` holds, its line and the text that names it."""
    return [(each.line, each.found) for each in names.findings_in(path, text, names_of(), OWNER)]


# --- the names ---------------------------------------------------------------------------


def test_the_names_come_from_the_recorded_answers_of_each_source() -> None:
    """The slug, the import path, the source's name and the publisher, the first part of a nested
    import path, each once with every answer that gives it, by their parts in lower case."""
    given = {name.text: name.givers for name in names_of()}
    assert given == {
        "q": ("the slug that sdk-q records", "the import path that sdk-q records"),
        "q feed v2": ("the name that sdk-q records",),
        "quux": (
            "the publisher that sdk-quux-rates records",
            "the publisher that sdk-quux-shared records",
        ),
        "quux rates": (
            "the slug that sdk-quux-rates records",
            "the import path that sdk-quux-rates records",
        ),
        "quux rates online": ("the name that sdk-quux-rates records",),
        "quux shared": (
            "the slug that sdk-quux-shared records",
            "the import path that sdk-quux-shared records",
        ),
        "shared code of the quux sources": ("the name that sdk-quux-shared records",),
        "zorbstat": (
            "the slug that sdk-zorbstat records",
            "the import path that sdk-zorbstat records",
        ),
        "zorbstat dissemination api": ("the name that sdk-zorbstat records",),
    }


def test_the_answers_read_as_copier_writes_them() -> None:
    text = "# a comment\n_commit: v0.5.0\nsource_name: 'It''s, quoted'\nempty: ''\nplain: a b\n"
    text += 'double: "two words"\n  indented: no\n- item\n'
    assert names.answers_of(text) == {
        "_commit": "v0.5.0",
        "source_name": "It's, quoted",
        "empty": "",
        "plain": "a b",
        "double": "two words",
    }


def test_a_repository_of_another_template_or_without_answers_gives_no_name() -> None:
    sources = names.sources_from(json.dumps(page(REPOSITORIES)))
    assert [source.repository for source in sources] == [
        "sdk-quux-rates",
        "sdk-zorbstat",
        "sdk-q",
        "sdk-quux-shared",
    ]


def test_a_new_source_is_held_without_a_change_of_the_check() -> None:
    """A thirteenth source's names are held from its first render: they come from its answers."""
    text = '"""Rows of the blorp feed."""\n'
    assert found(text) == []
    more = {**REPOSITORIES, "sdk-blorp": answers(source_slug="blorp", source_name="Blorp")}
    found_now = names.findings_in("src/a.py", text, names_of(more), OWNER)
    assert [(each.line, each.found) for each in found_now] == [(1, "blorp")]


# --- the row's proof ---------------------------------------------------------------------


def test_a_name_in_a_docstring_of_the_package_is_found_with_its_file_line_and_source() -> None:
    text = '"""The series.\n\nRead as quux-rates reads them.\n"""\n'
    [finding] = names.findings_in("src/xippios/core/series.py", text, names_of(), OWNER)
    assert str(finding) == (
        "src/xippios/core/series.py:3: quux-rates names a real source, the slug that "
        "sdk-quux-rates records and the import path that sdk-quux-rates records"
    )


@pytest.mark.parametrize(
    "text",
    [
        "The invented source `example`, slug `example`, import `xippios.example`.",
        "sdk-example and xippios-example at https://api.example.org/v1, tenant `acme`.",
        "EXAMPLE_API_KEY, example_list_regions, Tenants('example', var_prefix='EXAMPLE')",
    ],
)
def test_the_invented_source_example_passes(text: str) -> None:
    assert found(text) == []


@pytest.mark.parametrize(
    "path",
    [
        "docs/adr/0001-a-record.md",
        "docs/adr.md",
        "docs/adr.json",
        "docs/reports/2026-11-24-a-count.md",
        "CHANGELOG.md",
        "changelog/fix-a-change.md",
        "template/CHANGELOG.md.jinja",
        "template/changelog/README.md",
        "template/docs/adr/README.md",
        "template/docs/reports/README.md",
    ],
)
def test_a_record_a_report_and_a_changelog_are_left_alone(path: str) -> None:
    assert names.tells_history(path)
    for bound in names.BINDS.values():
        assert not names.binds(path, bound)


@pytest.mark.parametrize(
    ("repository", "path", "bound"),
    [
        ("sdk-core", "src/xippios/core/series.py", True),
        ("sdk-core", "tests/test_series.py", True),
        ("sdk-core", "scripts/count_surface.py", True),
        ("sdk-core", "README.md", True),
        ("sdk-core", "CLAUDE.md", True),
        ("sdk-core", "docs/conventions.md", True),
        ("sdk-core", "docs/review-checklist.md", True),
        ("sdk-core", "docs/definition-of-done.md", True),
        ("sdk-core", "docs/handover.md", True),
        ("sdk-core", "pyproject.toml", False),
        ("sdk-core", ".github/workflows/ci.yml", False),
        ("sdk-core", "docs/other.md", False),
        ("sdk-template", "template/.claude/commands/add-endpoint.md.jinja", True),
        ("sdk-template", "template/.claude/rules/never.md.jinja", True),
        ("sdk-template", "template/src/xippios/{{ package_dir }}/tasks.py.jinja", True),
        ("sdk-template", "template/tests/test_family.py", True),
        ("sdk-template", "template/scripts/release_prepare.py", True),
        ("sdk-template", "template/README.md.jinja", True),
        ("sdk-template", "template/CLAUDE.md.jinja", True),
        ("sdk-template", "template/docs/layout.md.jinja", True),
        ("sdk-template", "scripts/prove.sh", True),
        ("sdk-template", "template/pyproject.toml.jinja", False),
        ("sdk-template", "template/.github/workflows/ci.yml", False),
        ("sdk-template", "README.md", False),
        ("sdk-template", "copier.yml", False),
        ("sdk-template", "tests/helpers.py", False),
    ],
)
def test_what_binds_each_repository(repository: str, path: str, bound: bool) -> None:
    """In sdk-core the paths of its ADR-0065, decision 5; in sdk-template the rendered commands,
    the scaffolds of the same paths under `template/` and the proofs."""
    assert names.binds(path, names.BINDS[repository]) is bound


# --- the traps ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "text",
    ["q = 1", "def series(q: int) -> int:", "x, y, q", "q_axis", "Q. A list:", "fn(q)[0]"],
)
def test_a_one_letter_slug_as_a_word_is_no_name(text: str) -> None:
    """The first trap: a name of one or two characters is a variable, an axis or a letter."""
    assert found(text) == []


@pytest.mark.parametrize(
    ("text", "name"),
    [
        ("the repository sdk-q", "sdk-q"),
        ("the distribution xippios-q", "xippios-q"),
        ("import xippios.q.tasks", "xippios.q"),
        ("src/xippios/q/__init__.py", "xippios/q"),
        ("SDK-Q", "SDK-Q"),
    ],
)
def test_a_one_letter_slug_counts_where_it_is_qualified(text: str, name: str) -> None:
    assert found(text) == [(1, name)]


@pytest.mark.parametrize("text", ["the kit of core", "kit", "xippios-kit", "xippios.kit", "KIT"])
def test_a_hosts_slug_is_no_name(text: str) -> None:
    """The second trap: a host in the general shape records a slug of its own under a repository
    named otherwise, so its answers give no name."""
    assert found(text) == []


def test_a_publishers_shared_package_gives_its_names() -> None:
    """A shared package takes the general shape too, under its repository `sdk-<slug>`."""
    assert found("import xippios.quux.shared") == [(1, "quux.shared")]


@pytest.mark.parametrize(
    ("text", "name"),
    [
        ("https://data.quux.gov/api/docs", "quux"),
        ("the host api.zorbstat.example.org", "zorbstat"),
        ("QUUX_RATES_API_KEY", "QUUX_RATES"),
        ("the tool quux_rates_get_series", "quux_rates"),
        ("api/get_zorbstat_releases.py", "zorbstat"),
        ("https://github.com/xippios/sdk-quux-rates", "quux-rates"),
        ("https://github.com/xippios/sdk-quux-rates/blob/main/src/a.py", "quux-rates"),
        ("Zorbstat's tables", "Zorbstat"),
    ],
)
def test_a_name_inside_a_longer_word_counts(text: str, name: str) -> None:
    """The third trap, first half: a host's name, a URL, a variable or a tool's name holds it."""
    assert found(text) == [(1, name)]


@pytest.mark.parametrize("text", ["zorbstatistics", "prezorbstat", "zorbstat2", "quuxly", "Requux"])
def test_a_name_as_a_part_of_another_word_or_identifier_is_none(text: str) -> None:
    """The third trap, second half: a letter or a digit beside it makes it a part of another
    word or of an unrelated identifier."""
    assert found(text) == []


@pytest.mark.parametrize(
    "citation",
    [
        "https://github.com/xippios/sdk-quux-rates/issues/12",
        "https://github.com/xippios/sdk-quux-rates/pull/3#issuecomment-41",
        "https://github.com/xippios/sdk-zorbstat/blob/main/docs/adr/0002-a-record.md",
        "https://github.com/xippios/sdk-zorbstat/blob/v0.1.0/docs/reports/2026-11-01-a-run.md",
    ],
)
def test_a_citation_of_the_organizations_record_passes(citation: str) -> None:
    """As core's own test of what core names takes it out, and the lines after it keep their
    numbers."""
    assert found(f"See {citation}.\nThe zorbstat rows.\n") == [(2, "zorbstat")]


def test_a_citation_of_another_owner_is_a_name() -> None:
    assert found("https://github.com/someone/sdk-zorbstat/issues/1") == [(1, "zorbstat")]


def test_a_name_counts_without_case_and_across_a_line() -> None:
    text = "the QUUX RATES\n    Online feed\n"
    assert found(text) == [(1, "QUUX RATES Online")]


def test_names_that_cover_one_place_are_one_finding() -> None:
    assert found("sdk-quux-rates and quux-shared") == [(1, "quux-rates"), (1, "quux-shared")]


# --- the short name (finding 2 of the review of .github#197) ------------------------------

# Three more nested sources, each with a short name after its publisher that its recorded name
# vouches for: in capitals as a word of its own, as the initials of consecutive words, and as
# initials past a word in lower case; and one whose short name is one letter.
SHORT_NAMED: dict[str, str | None] = {
    "sdk-quux-zdx": answers(source_slug="quux-zdx", import_path="quux.zdx", source_name="Quux ZDX"),
    "sdk-quux-bfr": answers(
        source_slug="quux-bfr", import_path="quux.bfr", source_name="Quux Bulk Freight Reports"
    ),
    "sdk-quux-tcd": answers(
        source_slug="quux-tcd", import_path="quux.tcd", source_name="Quux Trade of Commodity Data"
    ),
    "sdk-quux-k": answers(source_slug="quux-k", import_path="quux.k", source_name="Quux K Feed"),
}


def found_short(text: str) -> list[tuple[int, str]]:
    named = names_of({**REPOSITORIES, **SHORT_NAMED})
    return [(each.line, each.found) for each in names.findings_in("src/a.py", text, named, OWNER)]


@pytest.mark.parametrize(
    ("part", "name", "vouched"),
    [
        ("zdx", "Quux ZDX", True),
        ("bfr", "Quux Bulk Freight Reports", True),
        ("tcd", "Quux Trade of Commodity Data", True),
        ("rates", "Quux Rates Online", False),
        ("shared", "Shared code of the Quux sources", False),
        ("mail", "Quuxmail", False),
        ("api", "Zorbstat dissemination API", True),
        ("k", "Quux K Feed", False),
        ("qb", "Quux Bulk", False),
    ],
)
def test_the_sources_name_vouches_for_a_short_name(part: str, name: str, vouched: bool) -> None:
    """In capitals as a word of its own, or by the initials of consecutive words that start with a
    capital, a word in lower case passed over; never a part of one or two characters."""
    assert names.vouched(part, name) is vouched


def test_a_vouched_short_name_is_given_by_its_source() -> None:
    given = {name.text: name.givers for name in names_of({**REPOSITORIES, **SHORT_NAMED})}
    assert given["zdx"] == ("the short name that sdk-quux-zdx records",)
    assert given["bfr"] == ("the short name that sdk-quux-bfr records",)
    assert given["tcd"] == ("the short name that sdk-quux-tcd records",)
    assert "k" not in given
    assert "rates" not in given
    assert "shared" not in given


@pytest.mark.parametrize(
    ("text", "name"),
    [
        ("the ZDX rows", "ZDX"),
        ("bfr, tcd", "bfr"),
        ("https://api.zdx.example.org/v1", "zdx"),
        ("TCD_API_KEY", "TCD"),
    ],
)
def test_a_short_name_that_its_source_vouches_for_counts_alone(text: str, name: str) -> None:
    assert found_short(text)[:1] == [(1, name)]


@pytest.mark.parametrize(
    "text", ["the rates of a series", "a shared package", "k = 1", "the zdxs", "tcd2"]
)
def test_a_part_that_its_source_does_not_vouch_for_is_no_name_alone(text: str) -> None:
    """An ordinary word passes, as a part of one letter does, and a letter or a digit beside a
    short name makes it a part of another word."""
    assert found_short(text) == []


# --- the check, end to end ---------------------------------------------------------------

STUB = """\
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
with (HERE / "calls").open("a", encoding="utf-8") as log:
    log.write(json.dumps(sys.argv[1:]) + "\\n")
answer = json.loads((HERE / "answer.json").read_text(encoding="utf-8"))
if answer.get("fails"):
    sys.exit("gh: Something went wrong (HTTP 502)")
for each in answer["pages"]:
    print(json.dumps(each))
"""


def stub(tmp_path: Path, answer: dict) -> Path:
    """A stub `gh` that prints the pages of `answer` one after another, or fails."""
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir(exist_ok=True)
    (bin_dir / "answer.json").write_text(json.dumps(answer))
    (bin_dir / "calls").unlink(missing_ok=True)
    (bin_dir / "stub.py").write_text(STUB)
    gh = bin_dir / "gh"
    gh.write_text(f'#!/bin/sh\nexec "{sys.executable}" -I "$(dirname "$0")/stub.py" "$@"\n')
    gh.chmod(0o755)
    return bin_dir


def head(tmp_path: Path, files: dict[str, str | bytes]) -> Path:
    """A checkout of a head: a git repository whose index holds `files`."""
    workspace = tmp_path / "head"
    workspace.mkdir()
    subprocess.run(["git", "init", "-q", str(workspace)], check=True)
    for path, text in files.items():
        target = workspace / path
        target.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(text, bytes):
            target.write_bytes(text)
        else:
            target.write_text(text)
    subprocess.run(["git", "-C", str(workspace), "add", "-A"], check=True)
    return workspace


def check(
    tmp_path: Path, files: dict[str, str | bytes], answer: dict | None = None, repo: str = CORE
) -> tuple[int, str, str]:
    """Run the script's `check` as the step runs it: the exit code, the log and the summary."""
    workspace = head(tmp_path, files)
    bin_dir = stub(tmp_path, answer or {"pages": [page(REPOSITORIES)]})
    summary = tmp_path / "summary.md"
    summary.write_text("")
    env = {
        "PATH": f"{bin_dir}{os.pathsep}{os.environ['PATH']}",
        "GITHUB_STEP_SUMMARY": str(summary),
        "REPO": repo,
        **{key: value for key, value in os.environ.items() if key.startswith("GIT_")},
    }
    done = subprocess.run(
        [sys.executable, "-I", str(SCRIPT), "check", "--workspace", str(workspace)],
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    return done.returncode, done.stdout + done.stderr, summary.read_text()


def gh_calls(tmp_path: Path) -> list[list[str]]:
    calls = tmp_path / "bin" / "calls"
    return [json.loads(line) for line in calls.read_text().splitlines()] if calls.exists() else []


CLEAN = {
    "src/xippios/core/series.py": '"""The series of `example`."""\n',
    "README.md": "# xippios-core\n\nThe invented source `example`.\n",
}


def test_a_head_with_a_name_fails_and_the_log_names_file_line_and_source(tmp_path: Path) -> None:
    files = {**CLEAN, "src/xippios/core/series.py": '"""The series.\n\nOf quux-rates.\n"""\n'}
    code, log, summary = check(tmp_path, files)
    assert code == 1
    assert (
        "conventions: src/xippios/core/series.py:3: quux-rates names a real source, the slug "
        "that sdk-quux-rates records and the import path that sdk-quux-rates records\n" in log
    )
    assert "::error file=src/xippios/core/series.py,line=3::quux-rates names a real source\n" in log
    line = (
        "conventions: 1 name of a real source in 2 files of what binds, against the names of "
        "4 sources\n"
    )
    assert summary == line
    assert log.endswith(line)


def test_a_head_without_a_name_passes_with_what_it_read(tmp_path: Path) -> None:
    code, log, summary = check(tmp_path, CLEAN)
    assert code == 0
    line = (
        "conventions: no name of a real source in 2 files of what binds, against the names of "
        "4 sources\n"
    )
    assert (log, summary) == (line, line)


def test_the_same_name_in_a_record_and_a_changelog_passes(tmp_path: Path) -> None:
    text = "The quux-rates source, sdk-zorbstat and Quux Rates Online.\n"
    files = {
        **CLEAN,
        "docs/adr/0065-a-record.md": text,
        "CHANGELOG.md": text,
        "changelog/fix-a-change.md": text,
        "docs/reports/2026-11-24-a-count.md": text,
        "pyproject.toml": text,
    }
    code, _log, summary = check(tmp_path, files)
    assert code == 0
    assert "in 2 files of what binds" in summary


def test_the_template_is_read_by_its_own_paths(tmp_path: Path) -> None:
    files = {
        "template/.claude/commands/add-endpoint.md.jinja": "Add an endpoint, as zorbstat's.\n",
        "template/pyproject.toml.jinja": "The quux-rates manifest.\n",
        "copier.yml": "placeholder: quux-rates\n",
        "scripts/prove.sh": "#!/bin/sh\n# prove a source\n",
    }
    code, log, _summary = check(tmp_path, files, repo=TEMPLATE)
    assert code == 1
    assert "conventions: template/.claude/commands/add-endpoint.md.jinja:1: zorbstat " in log
    assert "quux-rates" not in log.replace("sdk-quux-rates", "")
    assert "in 2 files of what binds" in log


def test_the_query_reads_the_answers_of_every_repository_of_the_owner(tmp_path: Path) -> None:
    check(tmp_path, CLEAN)
    [call] = gh_calls(tmp_path)
    assert call[:4] == ["api", "graphql", "--paginate", "-f"]
    assert call[4] == f"owner={OWNER}"
    query = call[6].removeprefix("query=")
    assert call[5] == "-f"
    assert "repositoryOwner(login: $owner)" in query
    assert "after: $endCursor" in query
    assert "pageInfo { hasNextPage endCursor }" in query
    assert 'object(expression: "HEAD:.copier-answers.yml")' in query


def test_every_page_is_read(tmp_path: Path) -> None:
    first = dict(list(REPOSITORIES.items())[:3])
    second = dict(list(REPOSITORIES.items())[3:])
    pages = [page(first, more=True), page(second)]
    code, _log, summary = check(tmp_path, CLEAN, {"pages": pages})
    assert code == 0
    assert summary.endswith("against the names of 4 sources\n")


@pytest.mark.parametrize(
    ("answer", "says"),
    [
        ({"fails": True}, "cannot judge: gh api graphql failed: gh: Something went wrong"),
        ({"pages": [{"errors": [{"message": "x"}]}]}, "cannot judge: the query of the repositor"),
        ({"pages": [{"data": {"repositoryOwner": None}}]}, "cannot judge: the query of the rep"),
        ({"pages": ["not json"]}, "cannot judge: the query of the repositories' answers retur"),
        ({"pages": [page({"web-thing": REPOSITORIES["web-thing"]})]}, "read no source's answers"),
    ],
    ids=["a failed call", "errors", "no owner", "no page", "no source"],
)
def test_a_read_that_fails_or_finds_no_source_fails_the_check(
    tmp_path: Path, answer: dict, says: str
) -> None:
    """The check passes nothing that it did not read."""
    code, log, summary = check(tmp_path, CLEAN, answer)
    assert code == 1
    assert summary.startswith("conventions: the names check ")
    assert says in summary
    assert summary in log


def test_a_repository_whose_binding_files_the_check_does_not_know_fails(tmp_path: Path) -> None:
    code, _log, summary = check(tmp_path, CLEAN, repo=f"{OWNER}/sdk-zorbstat")
    assert code == 1
    said = "conventions: the names check reads no binding files of xippios/sdk-zorbstat\n"
    assert summary == said


def test_a_link_a_binary_file_and_an_untracked_file_are_not_read(tmp_path: Path) -> None:
    files = {**CLEAN, "src/xippios/core/data.bin": b"\0zorbstat\n"}
    workspace_files = dict(files)
    code, _log, summary = check(tmp_path, workspace_files)
    assert code == 0
    assert "in 3 files of what binds" in summary
    workspace = tmp_path / "head"
    (workspace / "src" / "untracked.py").write_text("zorbstat\n")
    outside = tmp_path / "outside.md"
    outside.write_text("zorbstat\n")
    (workspace / "docs").mkdir()
    (workspace / "docs" / "conventions.md").symlink_to(outside)
    subprocess.run(["git", "-C", str(workspace), "add", "docs/conventions.md"], check=True)
    env = {
        "PATH": f"{tmp_path / 'bin'}{os.pathsep}{os.environ['PATH']}",
        "REPO": CORE,
        **{key: value for key, value in os.environ.items() if key.startswith("GIT_")},
    }
    done = subprocess.run(
        [sys.executable, "-I", str(SCRIPT), "check", "--workspace", str(workspace)],
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert done.returncode == 0, done.stdout


def test_the_annotation_escapes_the_path(tmp_path: Path) -> None:
    code, log, _summary = check(tmp_path, {"src/a,b:c%.py": "zorbstat\n"})
    assert code == 1
    assert "::error file=src/a%2Cb%3Ac%25.py,line=1::zorbstat names a real source\n" in log


# --- the workflow ------------------------------------------------------------------------


def job(name: str) -> str:
    """The block of the job `name` of conventions.yml, up to the next job."""
    jobs = "\n" + WORKFLOW.split("\njobs:\n", 1)[1]
    block = jobs.split(f"\n  {name}:\n", 1)[1]
    return re.split(r"^  [a-z-]+:\n", block, maxsplit=1, flags=re.M)[0]


def condition() -> str:
    """The folded `if:` of the job `names`, joined as YAML folds it."""
    header = job("names").split("\n    steps:\n", 1)[0]
    folded = header.split("\n    if: >-\n", 1)[1].split("\n    runs-on:", 1)[0]
    return " ".join(line.strip() for line in folded.splitlines())


def admitted(repository: str, event: str = "pull_request", action: str = "opened", **more) -> bool:
    context = {
        "github": {
            "event_name": event,
            "repository": repository,
            "event": {"action": action, "pull_request": {"title": "a title", "labels": []}},
        },
        "vars": more,
    }
    return holds(condition(), context)


def steps() -> list[tuple[str, str]]:
    """The steps of the job `names`, each its name and its block."""
    blocks = re.split(r"^      - name: ", job("names").split("\n    steps:\n", 1)[1], flags=re.M)
    return [(block.split("\n", 1)[0], block) for block in blocks[1:]]


def test_the_job_runs_beside_the_review_and_needs_nothing_of_it() -> None:
    jobs = WORKFLOW.split("\njobs:\n", 1)[1]
    assert re.findall(r"^  ([a-z-]+):\n    name: ([a-z-]+)$", jobs, re.M)[-1] == ("names", "names")
    block = job("names")
    assert "needs:" not in block
    assert "\n    timeout-minutes: 5\n" in block
    assert "\n    permissions:\n      contents: read\n    steps:\n" in block
    assert "secrets." not in block
    assert "vars." not in block
    assert "concurrency:" not in block


@pytest.mark.parametrize("action", FOUR)
@pytest.mark.parametrize("repository", [CORE, TEMPLATE, "XIPPIOS/SDK-CORE"])
def test_the_job_runs_on_every_pull_request_of_the_two_repositories(
    repository: str, action: str
) -> None:
    """Whatever the mode, the title and the label: the condition reads none of them."""
    assert admitted(repository, action=action)
    assert admitted(repository, action=action, WORKFLOW_CONVENTIONS_MODE="off")


@pytest.mark.parametrize(
    "repository", [f"{OWNER}/sdk-example", f"{OWNER}/coordinate", "someone/sdk-core", "sdk-core"]
)
def test_the_job_skips_every_other_caller(repository: str) -> None:
    for action in FOUR:
        assert not admitted(repository, action=action)


@pytest.mark.parametrize(
    ("event", "action"),
    [
        ("push", ""),
        ("workflow_dispatch", ""),
        ("pull_request", "closed"),
        ("pull_request", "labeled"),
        ("pull_request_target", "opened"),
    ],
)
def test_the_job_skips_every_other_event(event: str, action: str) -> None:
    assert not admitted(CORE, event=event, action=action)


def test_the_condition_names_the_repositories_whose_binding_files_the_script_knows() -> None:
    match = re.search(r"contains\(fromJSON\('(\[[^']*\])'\), github\.repository\)", condition())
    assert match, condition()
    assert sorted(json.loads(match.group(1))) == sorted(f"{OWNER}/{name}" for name in names.BINDS)
    types = re.search(r"contains\(fromJSON\('(\[[^']*\])'\), github\.event\.action\)", condition())
    assert types
    assert json.loads(types.group(1)) == FOUR


def test_the_script_is_checked_out_first_then_the_head_beside_it() -> None:
    """The head goes into its own folder after the script, so nothing that the pull request
    carries stands where the script is checked out."""
    [(script, script_block), (head_step, head_block), (run, run_block)] = steps()
    assert script == "Check out the script for the names from xippios/.github"
    for setting in (
        "repository: xippios/.github",
        "ref: ${{ job.workflow_sha }}",
        "path: .sdk-gates",
        "persist-credentials: false",
    ):
        assert f"\n          {setting}\n" in script_block + "\n"
    assert head_step == "Check out the pull request head for the names"
    for setting in (
        "ref: ${{ github.event.pull_request.head.sha }}",
        "path: head",
        "persist-credentials: false",
    ):
        assert f"\n          {setting}\n" in head_block + "\n"
    assert "if:" not in script_block + head_block + run_block
    assert run == "Names"
    assert "\n          GH_TOKEN: ${{ github.token }}\n" in run_block
    assert "\n          REPO: ${{ github.repository }}\n" in run_block
    assert run_block.rstrip().endswith(
        '\n        run: python3 -I "$GITHUB_WORKSPACE/.sdk-gates/scripts/names.py" check '
        '--workspace "$GITHUB_WORKSPACE/head"'
    )


@pytest.mark.parametrize(("text", "code"), [("the zorbstat rows\n", 1), ("`example`\n", 0)])
def test_the_step_runs_as_the_runner_runs_it(tmp_path: Path, text: str, code: int) -> None:
    workspace = tmp_path / "workspace"
    script = workspace / ".sdk-gates" / "scripts" / "names.py"
    script.parent.mkdir(parents=True)
    shutil.copyfile(SCRIPT, script)
    subprocess.run(["git", "init", "-q", str(workspace / "head")], check=True)
    (workspace / "head" / "README.md").write_text(text)
    subprocess.run(["git", "-C", str(workspace / "head"), "add", "-A"], check=True)
    bin_dir = stub(tmp_path, {"pages": [page(REPOSITORIES)]})
    run = steps()[-1][1].split("\n        run: ", 1)[1].strip()
    env = {
        "PATH": f"{bin_dir}{os.pathsep}{os.environ['PATH']}",
        "GITHUB_WORKSPACE": str(workspace),
        "GH_TOKEN": "a token",
        "REPO": CORE,
        **{key: value for key, value in os.environ.items() if key.startswith("GIT_")},
    }
    done = subprocess.run(
        ["bash", "-e", "-o", "pipefail", "-c", run],
        env=env,
        cwd=workspace,
        capture_output=True,
        text=True,
        check=False,
    )
    assert done.returncode == code, done.stdout + done.stderr


# --- the README --------------------------------------------------------------------------


def test_the_readme_gives_the_names_their_paragraph_and_the_table_its_row() -> None:
    wiring = README.split("\n## Wiring and check contexts\n", 1)[1].split("\n## ", 1)[0]
    assert "| `conventions.yml` | `conventions` | `conventions / names` |" in wiring
    entry = README.split("\n- **`.github/workflows/conventions.yml`**", 1)[1]
    first = " ".join(entry.split("\n\n", 1)[0].split())
    assert (
        "In sdk-core and sdk-template it also refuses a real source's name in what binds, check "
        "`conventions / names` (the names, below)." in first
    )
    entry = entry.split("\n- **`.github/workflows/", 1)[0]
    paragraph = entry.split("\n  - **The names** (https://github.com/xippios/.github/issues/169):")
    assert len(paragraph) == 2
    flat = " ".join(paragraph[1].split("\n  - **", 1)[0].split())
    for text in (
        "check `conventions / names`, on every pull request of the two and of no other caller",
        "with no model call and no key",
        "in any other caller the check reports as skipped and no runner starts",
        "`.copier-answers.yml` at the head of its default branch",
        "one query of GitHub's GraphQL API with the workflow's token",
        "the slug, the import path, the source's name and the publisher",
        "No list of names is written anywhere, so a new source is held from its first render",
        "a read that fails or finds no source fails the check",
        "sdk-core's ADR-0065, decision 5",
        "tell history and are left alone wherever they stand",
        "as core's own test of what core names takes it out",
        "A name of one or two characters counts only after `sdk-`",
        "Answers give names only where their repository is named `sdk-` and the slug",
        "A letter or a digit beside a name makes it a part of another word",
        "the job log names its file, its line and the repository whose answers gave it",
    ):
        assert text in flat, text


def test_the_readme_says_where_the_list_of_what_binds_comes_from() -> None:
    """Finding 3 of the review of .github#197: `BINDS` is a copy, and a change of what binds in
    either repository reaches it by a row here."""
    changing = README.split("\n## Changing this repository\n", 1)[1]
    flat = " ".join(changing.split())
    assert (
        "so nothing here decides what the review holds a repository to, but for the names (under "
        "`conventions.yml` above): `BINDS` in `scripts/names.py` copies what binds sdk-core from "
        "its ADR-0065, decision 5, and sets what binds sdk-template by the row "
        "https://github.com/xippios/.github/issues/169, and nothing keeps it in step with either "
        "repository. A change of what binds in sdk-core or sdk-template reaches `BINDS` by a row "
        "in this repository and the pull request that changes the list." in flat
    )
    entry = README.split("\n  - **The names** (", 1)[1].split("\n- **`.github/workflows/", 1)[0]
    flat = " ".join(entry.split())
    assert "under the paths of `BINDS` in `scripts/names.py`, which copies sdk-core's" in flat
    assert (
        "the short name a source goes by, counts alone where the source's name vouches for it"
        in flat
    )
    assert "so an acronym is a name and a part that is an ordinary word is none" in flat


def test_the_script_names_no_source_and_the_readme_no_slug_of_one() -> None:
    """No list of names: the script and the README name the two repositories it reads and the
    invented `example`, and no repository of a source."""
    for text in (SCRIPT.read_text(), README):
        named = set(re.findall(r"\bsdk-([a-z0-9]+(?:-[a-z0-9]+)*)", text))
        assert named <= {"core", "template", "gates"}, named
