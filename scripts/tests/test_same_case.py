"""The same case gets the same verdict on every pull request (step 3 of .github 0.6.0, #171).

The human decided the mechanism on .github#192: a fixed test on each quoted sentence. For each
finding that quotes a sentence, the judge answers in `quote_test` whether the quote stands whole
with its subject, whether the judged range wrote what breaks the rule, and whether the sentence
names the case, and the script sets `blocking` from the three, where all three hold and only
there, whatever the judge's own `blocking`. Where the finding names a line, the lines of step 2
answer the second and decide it, so a rule broken in a line that the range did not change does
not block (.github#151). The comment shows the answers under the quote of every finding that
quotes a sentence, blocking or not, and the judge is called no second time.

The cases are those of the row .github#171 and of the panel's reading for the question, its
comment of 2026-12-04: each runs on a fixture shaped on it, with the fake client of the suite and
no network, and carries no text of a source beyond what the fixture needs. The hidden last line
carries no answers, so a run builds on a comment of this step's form as on one of step 2's form
and the older one that step 2 still reads.
"""

import itertools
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
from test_conventions import FakeClient, actions, call, fake_gh, message
from test_lines import lines_of, pull_comment_before, range_comment_before
from test_range_review import finding

__all__ = ["actions", "fake_gh", "gh"]

ROOT = Path(__file__).resolve().parents[2]
REPO = "xippios/sdk-example"
BASE = "b" * 40
HEAD = "c" * 40
EARLIER_HEAD = "e" * 40
CORE = "sdk-core: docs/conventions.md"
CORE_URL = "https://github.com/xippios/sdk-core/blob/v0.5.1/docs/conventions.md"
# The rules the fixtures quote, one for each case of the row, in words of the suite's own.
GREEN = "A pull request is done when `ci` is green on its head."
BACKED = "Each line of `## Decisions taken` names the record that backs it."
BUNDLE = "A release that bundles an adoption with feature work says so in its section."
ADAPTER = "A test of an adapter names the refused argument it holds."
PARSE = "Where the upstream publishes files, each module of `parse/` exposes one public function."
# Case 3 of the panel's reading: section 2's sentence on `parse/` without the subject that
# limits it to a source whose upstream publishes files.
TRIMMED = "each module of `parse/` exposes one public function."
CORE_TEXT = (
    f"# conventions of sdk-core\n\n## Done\n\n{GREEN}\n{BACKED}\n\n## Changelog\n\n{BUNDLE}\n\n"
    f"## Tests\n\n{ADAPTER}\n\n## Parse\n\n{PARSE}\n"
)
FILES = {
    ".copier-answers.yml": "_commit: v0.5.1\n_src_path: gh:xippios/sdk-template\nname: example\n",
    "CHANGELOG.md": "# Changelog\n\n## 0.5.0\n\n- Breaking: core 0.5.0, shared 0.1.0.\n",
    "src/pkg/parse/records.py": "def one():\n    return 1\n\n\ndef two():\n    return 2\n",
    "tests/test_tasks.py": "def test_a():\n    assert 1\n\n\ndef test_b():\n    assert 2\n",
}
ANSWERS = ("whole", "written", "named")
TEST = (
    "Test of the quote: whole with its subject, {}. Written by the judged range, {}. Names the "
    "case, {}."
)


def flat(text: str) -> str:
    return " ".join(text.split())


def judged(
    quote: str | None = GREEN,
    *,
    test: tuple[bool, bool, bool] = (True, True, True),
    blocking: bool = True,
    file: str = "",
    line: int | None = None,
    section: str = "done",
    text: str = "A finding.",
) -> dict:
    """A finding as the judge gives it under this step: with a quote, its three answers."""
    return {
        "document": f"{CORE}#{section}",
        "file": file,
        "line": line,
        "blocking": blocking,
        "text": text,
        "quote": quote or "",
        "quote_test": dict(zip(ANSWERS, test, strict=True)) if quote else None,
    }


def submit(*findings: dict, earlier: list[dict] | None = None) -> dict:
    tool_input: dict = {"verdict": "not ready", "findings": list(findings)}
    if earlier is not None:
        tool_input["earlier"] = earlier
    return call("toolu_v", "submit_verdict", tool_input)


def prepared(
    root: Path, changed: dict[str, list[list[int]]], *, ranged: bool = False, tree: bool = True
) -> Path:
    """A prepared review whose `lines.json` names ``changed`` as the lines the range changed."""
    ws = root / "ws"
    review = ws / ".review"
    (review / "documents").mkdir(parents=True)
    (review / "documents" / "1-conventions.md").write_text(CORE_TEXT)
    listed = [{"label": CORE, "source": CORE_URL, "file": "documents/1-conventions.md"}]
    (review / "documents.json").write_text(json.dumps(listed))
    (review / "diff.patch").write_text("")
    (review / "log.txt").write_text(f"commit {HEAD}\n")
    if ranged:
        meta = {"kind": "range", "repo": REPO, "commit": HEAD, "tag": "v0.4.0", "since": BASE}
    else:
        meta = {"repo": REPO, "pr": 70, "base": BASE, "head": HEAD, "main": "origin/main"}
    (review / "meta.json").write_text(json.dumps(meta))
    for path, content in FILES.items():
        (ws / path).parent.mkdir(parents=True, exist_ok=True)
        (ws / path).write_text(content)
    lines = {"head": HEAD, "files": changed, "tree": sorted(FILES) if tree else None}
    (review / "lines.json").write_text(json.dumps(lines))
    return ws


@pytest.fixture
def api(monkeypatch: pytest.MonkeyPatch):
    """Install a fake client for a script of responses; the secret holds one dummy key."""
    monkeypatch.setenv("ANTHROPIC_API_KEY", "dummy-for-tests")

    def install(*script):
        client = FakeClient(script)
        monkeypatch.setattr(fr, "make_client", lambda *key: client)
        return client

    return install


def review(ws: Path, out_dir: Path) -> tuple[int, dict]:
    out = out_dir / "verdict.json"
    code = fr.main(
        ["review", "--workspace", str(ws), "--review", str(ws / ".review"), "--out", str(out)]
    )
    return code, json.loads(out.read_text())


def comment(result: dict) -> list[str]:
    return fr.verdict_comment(result, REPO, HEAD)[0].splitlines()


# --- the tool and the instructions ---------------------------------------------------------


@pytest.mark.parametrize("tools", [fr.TOOLS, fr.RANGE_TOOLS], ids=["pull request", "range"])
def test_the_tool_asks_each_finding_that_quotes_a_sentence_for_its_test(tools: list) -> None:
    schema = next(tool for tool in tools if tool["name"] == "submit_verdict")["input_schema"]
    item = schema["properties"]["findings"]["items"]
    keys = ["document", "file", "line", "blocking", "text", "quote", "quote_test"]
    assert list(item["properties"]) == keys
    assert item["required"] == keys
    answered, none = item["properties"]["quote_test"]["anyOf"]
    assert none == {"type": "null"}
    assert list(answered["properties"]) == list(ANSWERS)
    assert answered["required"] == list(ANSWERS)
    assert answered["additionalProperties"] is False
    assert {answered["properties"][key]["type"] for key in ANSWERS} == {"boolean"}
    # The test is no mark: the mark of step 2 says what the range changed and keeps its key.
    assert "mark" not in item["properties"]
    assert "mark" not in answered["properties"]


SETS = (
    "The script sets `blocking` from them: the finding blocks where all three hold and only "
    "there, whatever `blocking` you gave."
)
LINES_DECIDE = (
    "Where the finding names a line of a file, the lines that the range added or changed answer "
    "`written`, and they decide it"
)
BUILT_LINES = (
    "The lines that answer `written` of item 2 for a new finding are those of the commits after "
    "that commit, so a line written up to it, which that run judged, is no line that the range "
    "wrote."
)
# Finding 2 of the review of #199: which range a carrier's `written` speaks of.
WHOLE_WRITTEN = (
    "`written` answers for the whole judged range of the pull request or the release, the part "
    "that the run before judged included, and the lines of that whole range decide it: a line "
    "that the release changed anywhere in its range counts. So a finding that blocked on the run "
    "before does not stop blocking by this answer alone."
)


@pytest.mark.parametrize(
    ("text", "alike"),
    [(fr.INSTRUCTIONS, "pull request"), (fr.RANGE_INSTRUCTIONS, "range")],
    ids=["pull request", "range"],
)
def test_the_judges_instructions_hold_the_fixed_test(text: str, alike: str) -> None:
    whole = flat(text)
    item = whole.split(" 2. ", 1)[1].split(" 3. ", 1)[0]
    assert SETS in item
    assert LINES_DECIDE in item
    for answer in ANSWERS:
        assert f"`{answer}`, whether " in item
    assert f"answer a like case alike on every {alike}." in item
    assert "the three answers of item 2 in `quote_test`, null where it quotes none" in whole
    # The test follows the rules it reads, in item 2 after the rule of the quote.
    assert item.index("only where `quote` holds the sentence") < item.index(SETS)


def test_the_instructions_of_a_run_built_on_another_say_which_lines_answer() -> None:
    assert BUILT_LINES in flat(fr.BUILT_INSTRUCTIONS)
    assert BUILT_LINES in flat(fr.RANGE_BUILT_INSTRUCTIONS)
    for text in (fr.INSTRUCTIONS, fr.BUILT_INSTRUCTIONS, fr.RANGE_BUILT_INSTRUCTIONS):
        assert "keeps your `written`" not in flat(text)


def test_the_instructions_say_which_range_a_carriers_written_answers_for() -> None:
    """Finding 2 of the review of #199: the whole judged range, the part judged before included."""
    item = flat(fr.INSTRUCTIONS).split(" 2. ", 1)[1].split(" 3. ", 1)[0]
    assert f"For a finding that carries one of the run before as `open`, {WHOLE_WRITTEN}" in item
    assert (
        "For a finding that carries one of that run as `open`, `written` answers for the whole "
        "judged range of the pull request or the release, from where it starts to the head, the "
        "part that run judged included, as item 2 says."
    ) in flat(fr.BUILT_INSTRUCTIONS)
    assert (
        "For a finding that carries one of that run as `open`, `written` answers for the whole "
        "judged range, from where it starts to the commit, the part that run judged included, and "
        "the lines of that whole range decide it: a line that the range changed anywhere in it "
        "counts. So a finding that blocked on that run does not stop blocking by this answer "
        "alone."
    ) in flat(fr.RANGE_BUILT_INSTRUCTIONS)
    for tools in (fr.TOOLS, fr.RANGE_TOOLS):
        schema = next(tool for tool in tools if tool["name"] == "submit_verdict")["input_schema"]
        item = schema["properties"]["findings"]["items"]["properties"]
        written = item["quote_test"]["anyOf"][0]["properties"]["written"]["description"]
        assert written.endswith(
            "For a finding that carries one of the run before as open, it answers for the whole "
            "judged range, the part that run judged included."
        )


# --- the mechanism -------------------------------------------------------------------------


@pytest.mark.parametrize("reading", [True, False], ids=["the judge blocks", "the judge passes"])
@pytest.mark.parametrize(
    "test",
    list(itertools.product((True, False), repeat=3)),
    ids=lambda test: "-".join(
        f"{key} {'yes' if value else 'no'}" for key, value in zip(ANSWERS, test, strict=True)
    ),
)
def test_a_finding_blocks_where_all_three_answers_hold_and_only_there(
    tmp_path: Path, api, test: tuple[bool, bool, bool], reading: bool
) -> None:
    """Whatever the judge's own reading, and with no second call of the judge."""
    ws = prepared(tmp_path, {})
    client = api(message([submit(judged(test=test, blocking=reading))]))
    code, result = review(ws, tmp_path)
    blocks = all(test)
    (item,) = result["findings"]
    assert item["blocking"] is blocks
    assert item["quote_test"] == dict(zip(ANSWERS, test, strict=True))
    assert "lines_written" not in item
    assert result["verdict"] == ("not ready" if blocks else "ready")
    assert code == (1 if blocks else 0)
    assert len(client.messages.requests) == 1


@pytest.mark.parametrize(
    ("changed", "line", "said", "blocks"),
    [
        ({".copier-answers.yml": [[3, 3]]}, 3, False, True),
        ({".copier-answers.yml": [[1, 1]]}, 3, True, False),
        ({}, 3, True, False),
        ({".copier-answers.yml": [[1, 1]]}, None, True, True),
        ({}, None, False, False),
    ],
    ids=[
        "a line the range changed, the judge said no",
        "another line of a file it changed, the judge said yes",
        "a line of a file it left, the judge said yes",
        "no line of a file it changed: the judge's yes",
        "no line of a file it left: the judge's no",
    ],
)
def test_the_lines_answer_written_where_the_finding_names_a_line(
    tmp_path: Path, api, changed: dict, line: int | None, said: bool, blocks: bool
) -> None:
    ws = prepared(tmp_path, changed)
    finding = judged(file=".copier-answers.yml", line=line, test=(True, said, True))
    api(message([submit(finding)]))
    _code, result = review(ws, tmp_path)
    (item,) = result["findings"]
    assert item["blocking"] is blocks
    assert item["quote_test"]["written"] is said
    if line is None:
        assert "lines_written" not in item
    else:
        assert item["lines_written"] is blocks


def test_a_file_that_was_not_compared_keeps_the_judges_answer(tmp_path: Path, api) -> None:
    ws = prepared(tmp_path, {}, tree=False)
    api(message([submit(judged(file="tests/test_tasks.py", line=1))]))
    _code, result = review(ws, tmp_path)
    (item,) = result["findings"]
    assert item["mark"] == "not compared"
    assert "lines_written" not in item
    assert item["blocking"] is True


def with_earlier(ws: Path, findings: list[dict]) -> None:
    """The run before as prepare writes it."""
    numbered = [{"number": n, **f, "file_changed": False} for n, f in enumerate(findings, 1)]
    earlier = {"head": EARLIER_HEAD, "findings": numbered, "decisions": []}
    (ws / ".review" / "earlier.json").write_text(json.dumps(earlier))
    compared = {"head": EARLIER_HEAD, "compared": True, "files": [], "head_files": sorted(FILES)}
    (ws / ".review" / "changed.json").write_text(json.dumps(compared))


BEFORE = {
    "document": f"{CORE}#tests",
    "file": "tests/test_tasks.py",
    "line": 1,
    "blocking": True,
    "text": "The test names no refused argument.",
    "quote": ADAPTER,
}


def earlier_from(ws: Path, result: dict) -> None:
    """The run before as prepare writes it from the hidden line of ``result``'s comment."""
    run = fr.run_state(fr.verdict_comment(result, REPO, EARLIER_HEAD)[0])
    assert run is not None
    with_earlier(ws, run.findings)


@pytest.mark.parametrize(
    ("line", "blocks"),
    [(1, False), (5, True)],
    ids=["a line the range left", "a line the range wrote"],
)
def test_two_runs_on_the_same_range_give_a_finding_and_its_carrier_one_standing(
    tmp_path: Path, api, line: int, blocks: bool
) -> None:
    """Finding 1 of the review of #199: a run that builds on none holds the whole range in its
    lines, so they answer the carrier's `written` as they answered the finding's, though the
    carrier takes no mark (step 2)."""
    changed = {"tests/test_tasks.py": [[5, 6]]}
    given = judged(ADAPTER, file="tests/test_tasks.py", line=line, section="tests")
    (tmp_path / "one").mkdir()
    ws = prepared(tmp_path / "one", changed)
    api(message([submit(given)]))
    first_code, first = review(ws, tmp_path / "one")
    (tmp_path / "two").mkdir()
    ws = prepared(tmp_path / "two", changed)
    earlier_from(ws, first)
    open_ = [{"number": 1, "state": "open", "finding": 1, "reason": ""}]
    api(message([submit(given, earlier=open_)]))
    second_code, second = review(ws, tmp_path / "two")
    (gave,), (carried,) = first["findings"], second["findings"]
    assert (gave["blocking"], carried["blocking"]) == (blocks, blocks)
    assert gave["lines_written"] is carried["lines_written"] is blocks
    assert "mark" in gave
    assert "mark" not in carried
    assert first_code == second_code == (1 if blocks else 0)
    said = "yes, by its lines" if blocks else "no, by its lines, though the judge answered yes"
    shown = TEST.format("yes", said, "yes")
    assert [line for line in comment(first) if line.strip().startswith("Test of")] == [
        f"   {shown}"
    ]
    assert [line for line in comment(second) if line.strip().startswith("Test of")] == [
        f"   {shown}"
    ]


def built_on(ws: Path, whole: dict[str, list[list[int]]] | None) -> None:
    """``ws`` prepared as a run that builds on the run before, with ``whole`` as the lines of the
    whole judged range where prepare wrote them."""
    meta = json.loads((ws / ".review" / "meta.json").read_text())
    meta["built"] = {"commit": EARLIER_HEAD, "ready": False, "run": None, "by": "pull request"}
    (ws / ".review" / "meta.json").write_text(json.dumps(meta))
    if whole is not None:
        lines = json.loads((ws / ".review" / "lines.json").read_text())
        lines["whole_range"] = whole
        (ws / ".review" / "lines.json").write_text(json.dumps(lines))


@pytest.mark.parametrize(
    ("whole", "written"),
    [({"tests/test_tasks.py": [[1, 2]]}, True), ({}, False), (None, None)],
    ids=[
        "the whole range wrote its line",
        "the whole range left its line",
        "no lines of the whole range: the judge's answer",
    ],
)
def test_a_carrier_on_a_run_built_on_another_answers_by_the_whole_ranges_lines(
    tmp_path: Path, api, whole: dict | None, written: bool | None
) -> None:
    """Finding 1 of the review of #199: the lines after the commit built on, which left line 1,
    answer a new finding on it, and those of the whole range answer the carrier of the run
    before's finding on the same line."""
    ws = prepared(tmp_path, {"tests/test_tasks.py": [[5, 6]]})
    built_on(ws, whole)
    with_earlier(ws, [BEFORE])
    carrier = judged(ADAPTER, file="tests/test_tasks.py", line=1, section="tests")
    new = judged(GREEN, file="tests/test_tasks.py", line=1, test=(True, True, True))
    reason = "" if written is not False else "The range that wrote the line is not this one."
    open_ = [{"number": 1, "state": "open", "finding": 1, "reason": reason}]
    api(message([submit(carrier, new, earlier=open_)]))
    _code, result = review(ws, tmp_path)
    carried, given = result["findings"]
    assert "mark" not in carried
    assert carried.get("lines_written") is written
    assert carried["blocking"] is (written is not False)
    assert given["mark"] == "line unchanged"
    assert given["lines_written"] is False
    assert given["blocking"] is False


def test_a_carrier_that_the_test_takes_from_blocking_needs_the_judges_reason(
    tmp_path: Path, api
) -> None:
    """The rule on a finding that stops blocking (.github#105) reads the blocking that the test
    set: without the reason the answer is refused, with it the comment says why."""
    ws = prepared(tmp_path, {"tests/test_tasks.py": [[5, 6]]})
    with_earlier(ws, [BEFORE])
    open_case = judged(ADAPTER, file="tests/test_tasks.py", line=1, test=(True, True, False))
    bare = [{"number": 1, "state": "open", "finding": 1, "reason": ""}]
    why = [{"number": 1, "state": "open", "finding": 1, "reason": "The sentence names no test."}]
    client = api(
        message([submit(open_case, earlier=bare)]), message([submit(open_case, earlier=why)])
    )
    code, result = review(ws, tmp_path)
    refused = client.messages.requests[1]["messages"][-1]["content"][-1]["content"]
    assert refused == (
        "invalid verdict: an open one that blocked, carried by a finding that does not block, "
        "gives in reason why it no longer blocks; call submit_verdict again"
    )
    assert code == 0
    assert result["findings"][0]["blocking"] is False
    assert result["earlier"]["findings"][0]["unblocked"] is True


def test_a_finding_that_quotes_a_sentence_without_its_test_is_asked_again(
    tmp_path: Path, api
) -> None:
    ws = prepared(tmp_path, {})
    bare = {**judged(), "quote_test": None}
    client = api(message([submit(bare)]), message([submit(judged())]))
    code, result = review(ws, tmp_path)
    refused = client.messages.requests[1]["messages"][-1]["content"][-1]["content"]
    assert refused == (
        "invalid verdict: a finding that quotes a sentence answers quote_test with whole, written "
        "and named, each true or false; call submit_verdict again"
    )
    assert code == 1
    assert result["tool_calls"] == {"submit_verdict": 2}


# --- the cases of the row (.github#171) -----------------------------------------------------

# A red `ci` that a stacked pull request inherits from a `.copier-answers.yml` that the lower step
# set: it blocked on sdk-faostat#70, whose range does not change the file, and not on sdk-faostat
# #76, sdk-cashctrl#158 and #162; it blocks on the step that set the file.
INHERITED = [
    ("sdk-faostat#70", {}, True),
    ("sdk-faostat#76", {}, False),
    ("sdk-cashctrl#158", {}, False),
    ("sdk-cashctrl#162", {}, False),
    ("the step that set the file", {".copier-answers.yml": [[3, 3]]}, True),
]


@pytest.mark.parametrize(
    ("pull", "changed", "reading"), INHERITED, ids=[pull for pull, _, _ in INHERITED]
)
def test_a_red_ci_inherited_from_the_lower_step_blocks_only_where_the_range_set_its_file(
    tmp_path: Path, api, pull: str, changed: dict, reading: bool
) -> None:
    ws = prepared(tmp_path, changed)
    red = judged(file=".copier-answers.yml", line=3, blocking=reading, text="One test fails.")
    api(message([submit(red)]))
    _code, result = review(ws, tmp_path)
    (item,) = result["findings"]
    assert item["blocking"] is bool(changed), pull
    said = "yes, by its lines" if changed else "no, by its lines, though the judge answered yes"
    assert f"   {TEST.format('yes', said, 'yes')}" in comment(result)


def test_a_red_ci_that_quotes_no_sentence_does_not_block_and_shows_no_test(
    tmp_path: Path, api
) -> None:
    """A finding that quotes no rule records no answers: asked once for its sentence, it stays as
    one that does not block (.github#116)."""
    ws = prepared(tmp_path, {})
    red = judged(None, file=".copier-answers.yml", line=3, text="ci is red.")
    client = api(message([submit(red)]), message([submit(red)]))
    code, result = review(ws, tmp_path)
    (item,) = result["findings"]
    assert item["blocking"] is False
    assert "quote_test" not in item
    assert code == 0
    assert len(client.messages.requests) == 2
    assert not any("Test of the quote" in line for line in comment(result))


@pytest.mark.parametrize(
    "reading", [True, False], ids=["sdk-faostat#76 finding 1", "sdk-cashctrl#157 finding 11"]
)
def test_a_decision_without_its_backing_gets_one_verdict_on_both_pull_requests(
    tmp_path: Path, api, reading: bool
) -> None:
    """The judge's readings differ, its answers do not: both block, and both comments show the
    same answers."""
    ws = prepared(tmp_path, {})
    unbacked = judged(BACKED, blocking=reading, text="A decision names no record.")
    api(message([submit(unbacked)]))
    code, result = review(ws, tmp_path)
    assert code == 1
    assert result["findings"][0]["blocking"] is True
    assert f"   {TEST.format('yes', 'yes', 'yes')}" in comment(result)


def bundled(root: Path, api, reading: bool, test: tuple[bool, bool, bool]) -> dict:
    """The release of a source that bundles its adoption with feature work, its changelog's
    section written by the release."""
    root.mkdir()
    ws = prepared(root, {"CHANGELOG.md": [[3, 5]]})
    section = judged(
        BUNDLE, file="CHANGELOG.md", line=5, blocking=reading, test=test, section="changelog"
    )
    api(message([submit(section)]))
    return review(ws, root)[1]


def test_the_changelog_of_a_bundled_adoption_gets_one_verdict_on_both_releases(
    tmp_path: Path, api
) -> None:
    """sdk-usda-psd#71 blocked on it, sdk-usda-esr#92 left it open: with the same answers, both
    are not ready, whatever the judge's reading."""
    psd = bundled(tmp_path / "psd", api, True, (True, True, True))
    esr = bundled(tmp_path / "esr", api, False, (True, True, True))
    assert psd["verdict"] == esr["verdict"] == "not ready"
    assert comment(psd) == comment(esr)


def test_where_the_answers_differ_the_comment_shows_the_one_that_made_the_difference(
    tmp_path: Path, api
) -> None:
    psd = bundled(tmp_path / "psd", api, True, (True, True, True))
    esr = bundled(tmp_path / "esr", api, True, (True, True, False))
    assert (psd["verdict"], esr["verdict"]) == ("not ready", "ready")
    differ = [pair for pair in zip(comment(psd), comment(esr), strict=True) if pair[0] != pair[1]]
    # The lead, the finding's standing, the one answer and the hidden line's standing: nothing
    # else of the comment differs.
    assert len(differ) == 4
    assert differ[2] == (
        f"   {TEST.format('yes', 'yes, by its lines', 'yes')}",
        f"   {TEST.format('yes', 'yes, by its lines', 'no')}",
    )


@pytest.mark.parametrize(
    "reading", [True, False], ids=["the range of sdk-usda-psd 0.5.0", "that of sdk-usda-gats 0.4.0"]
)
def test_a_test_of_an_adapter_gets_one_verdict_on_both_ranges(
    tmp_path: Path, api, reading: bool
) -> None:
    ws = prepared(tmp_path, {"tests/test_tasks.py": [[1, 6]]}, ranged=True)
    adapter = judged(ADAPTER, file="tests/test_tasks.py", line=5, blocking=reading, section="tests")
    api(message([submit(adapter)]))
    code, result = review(ws, tmp_path)
    assert code == 1
    assert result["findings"][0]["blocking"] is True
    assert f"   {TEST.format('yes', 'yes, by its lines', 'yes')}" in comment(result)


def test_a_test_of_an_adapter_given_with_no_quote_does_not_block(tmp_path: Path, api) -> None:
    """Finding 11 on the range of sdk-usda-gats 0.4.0 gave no reason and no quote: it quotes no
    rule, so it does not block and shows no answers."""
    ws = prepared(tmp_path, {"tests/test_tasks.py": [[1, 6]]}, ranged=True)
    adapter = judged(None, file="tests/test_tasks.py", line=5, blocking=False)
    api(message([submit(adapter)]))
    code, result = review(ws, tmp_path)
    assert code == 0
    assert "quote_test" not in result["findings"][0]


def test_a_quote_cut_from_its_subject_stands_in_its_document_and_does_not_block(
    tmp_path: Path, api
) -> None:
    """sdk-faostat's finding 1 quoted section 2's sentence on `parse/` without the subject that
    limits it: the document holds the words, so only the first answer keeps it from blocking."""
    ws = prepared(tmp_path, {"src/pkg/parse/records.py": [[1, 6]]}, ranged=True)
    where = {"file": "src/pkg/parse/records.py", "line": 5, "section": "parse"}
    cut = judged(TRIMMED, test=(False, True, True), **where)
    whole = judged(PARSE, **where)
    documents = [(CORE, CORE_URL, CORE_TEXT)]
    assert fr.quote_standing(cut, documents) is None
    api(message([submit(cut, whole)]))
    _code, result = review(ws, tmp_path)
    assert [item["blocking"] for item in result["findings"]] == [False, True]
    assert f"   {TEST.format('no', 'yes, by its lines', 'yes')}" in comment(result)


def test_a_line_the_range_only_carried_does_not_block_and_one_it_wrote_does(
    tmp_path: Path, api
) -> None:
    """sdk-usda-wasde's and sdk-usda-esmis's findings 1 and 2: alike, by the lines."""
    ws = prepared(tmp_path, {"tests/test_tasks.py": [[5, 6]]}, ranged=True)
    where = {"file": "tests/test_tasks.py", "section": "tests"}
    carried, wrote = judged(ADAPTER, line=1, **where), judged(ADAPTER, line=5, **where)
    api(message([submit(carried, wrote)]))
    _code, result = review(ws, tmp_path)
    assert [item["blocking"] for item in result["findings"]] == [False, True]
    assert [item["lines_written"] for item in result["findings"]] == [False, True]


def test_like_cases_that_the_judge_reads_both_ways_get_one_standing(tmp_path: Path, api) -> None:
    """sdk-eurostat's findings 2 and 6, an argument that upstream does not take, blocked and left
    open in one run: with the same answers they stand alike."""
    ws = prepared(tmp_path, {"src/pkg/parse/records.py": [[1, 6]]})
    where = {"file": "src/pkg/parse/records.py", "section": "parse"}
    first = judged(PARSE, line=2, blocking=True, **where)
    second = judged(PARSE, line=5, blocking=False, **where)
    api(message([submit(first, second)]))
    _code, result = review(ws, tmp_path)
    assert [item["blocking"] for item in result["findings"]] == [True, True]


# --- the comment ---------------------------------------------------------------------------


def answered_finding(**changes) -> dict:
    item = {
        **judged(GREEN, file=".copier-answers.yml", line=3),
        "quote_test": {"whole": True, "written": True, "named": True},
    }
    return {**item, **changes}


def test_the_comment_shows_the_test_under_every_finding_that_quotes_a_sentence() -> None:
    blocks = answered_finding(lines_written=True, mark="line changed")
    passes = answered_finding(blocking=False, lines_written=False, mark="file unchanged")
    plain = {**judged(None, blocking=False, text="A note.")}
    del plain["quote_test"]
    result = {"verdict": "not ready", "findings": [blocks, passes, plain], "range": {}}
    lines = comment(result)
    first = lines.index(
        f"1. **{CORE}#done** A finding. `.copier-answers.yml:3`. Blocks: yes. The judged range "
        "changed its line."
    )
    assert lines[first + 1 : first + 6] == [
        f"   > {GREEN}",
        f"   {TEST.format('yes', 'yes, by its lines', 'yes')}",
        (
            f"2. **{CORE}#done** A finding. `.copier-answers.yml:3`. Blocks: no. The judged range "
            "left its file as it was."
        ),
        f"   > {GREEN}",
        f"   {TEST.format('yes', 'no, by its lines, though the judge answered yes', 'yes')}",
    ]
    assert lines[first + 6] == f"3. **{CORE}#done** A note. Blocks: no."
    # The hidden last line carries no answers: a finding reads as before this step.
    run = fr.run_state("\n".join(lines))
    assert run is not None
    assert run.findings == [fr.finding_fields(f) for f in (blocks, passes, plain)]
    assert all("quote_test" not in f and "lines_written" not in f for f in run.findings)


def test_a_dry_run_prints_the_test_as_the_comment_shows_it(capsys) -> None:
    outcome = fr.Outcome(
        model="m", effort="e", verdict="not ready", findings=[answered_finding(lines_written=True)]
    )
    fr._report(outcome, None, findings=True)
    out = capsys.readouterr().out.splitlines()
    # Under the quote, which the terminal's line shows with its backticks escaped.
    assert out[-2].startswith("   > A pull request is done when ")
    assert out[-1] == f"   {TEST.format('yes', 'yes, by its lines', 'yes')}"


TWO = {
    "document": "",
    "file": "src/pkg/two.py",
    "line": 1,
    "blocking": False,
    "text": "Two is spelled out.",
    "quote": GREEN,
}


def comment_of_form(form: str, sha: str) -> str:
    """The comment of a run on the range up to ``sha`` in the form of each step: the older one,
    which step 2 still reads, step 2's, and this step's with the answers under the quote."""
    if form == "before step 2":
        return range_comment_before(sha, [TWO])
    if form == "step 2":
        return range_body(sha, "ready", [{**TWO, "mark": "line changed"}])
    test = {"quote_test": {"whole": True, "written": True, "named": False}, "lines_written": True}
    return range_body(sha, "ready", [{**TWO, "mark": "line changed", **test}])


@pytest.mark.parametrize("form", ["before step 2", "step 2", "step 3"])
def test_a_range_builds_on_a_comment_of_each_form(
    tmp_path: Path, gh, actions: dict[str, Path], form: str
) -> None:
    """A caller between a run on its range and its release: the run after this step builds on the
    commit that a run before it judged, whatever the form of that run's comment."""
    ws, shas = make_line(tmp_path)
    body = comment_of_form(form, shas["m2"])
    assert ("Test of the quote:" in body) is (form == "step 3")
    run = fr.run_state(body)
    assert run is not None
    assert run.findings == [TWO]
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
    assert lines_of(ws)["files"] == {"src/pkg/three.py": [[1, 1]]}


# The lines that answered `written` on a run that builds on another (fix round 2 of #199).
AFTER_BUILT = "the lines after the commit built on"
WHOLE_LINES = "the lines of the whole range, the part judged before included"


def test_a_finding_given_on_a_run_built_on_another_and_carried_names_the_lines_that_answered(
    tmp_path: Path, api
) -> None:
    """Finding 1 of the review of #199's fix round 1: the run of a range, a run built on it that
    gives a new finding on a line that the part before the commit built on wrote, and a run
    built on that one that carries it. The new finding answers by the lines after the commit
    built on and does not block, its carrier by those of the whole range and blocks, and each
    line under a quote names the lines that answered."""
    path = "tests/test_tasks.py"
    whole = {path: [[1, 2], [5, 6]]}
    note = judged(ADAPTER, file=path, line=2, section="tests", test=(True, True, False))
    given = judged(ADAPTER, file=path, line=1, section="tests", text="A new one.")
    # The run of the range up to the commit that the next run builds on, which wrote lines 1-2.
    (tmp_path / "one").mkdir()
    ws = prepared(tmp_path / "one", {path: [[1, 2]]})
    api(message([submit(note)]))
    runs = [review(ws, tmp_path / "one")]
    # Built on it: the commits after that commit wrote lines 5-6.
    (tmp_path / "two").mkdir()
    ws = prepared(tmp_path / "two", {path: [[5, 6]]})
    built_on(ws, whole)
    earlier_from(ws, runs[0][1])
    carried = [{"number": 1, "state": "open", "finding": 1, "reason": ""}]
    api(message([submit(note, given, earlier=carried)]))
    runs.append(review(ws, tmp_path / "two"))
    # Built on that one: no commit after it changed the file.
    (tmp_path / "three").mkdir()
    ws = prepared(tmp_path / "three", {})
    built_on(ws, whole)
    earlier_from(ws, runs[1][1])
    both = [{"number": n, "state": "open", "finding": n, "reason": ""} for n in (1, 2)]
    api(message([submit(note, given, earlier=both)]))
    runs.append(review(ws, tmp_path / "three"))
    assert [code for code, _result in runs] == [0, 0, 1]
    standing = [[item["blocking"] for item in result["findings"]] for _code, result in runs]
    assert standing == [[False], [False, False], [False, True]]
    shown = [
        [line.strip() for line in comment(result) if line.strip().startswith("Test of")]
        for _code, result in runs
    ]
    assert shown == [
        [TEST.format("yes", "yes, by its lines", "no")],
        [
            TEST.format("yes", f"yes, by {WHOLE_LINES}", "no"),
            TEST.format("yes", f"no, by {AFTER_BUILT}, though the judge answered yes", "yes"),
        ],
        [
            TEST.format("yes", f"yes, by {WHOLE_LINES}", "no"),
            TEST.format("yes", f"yes, by {WHOLE_LINES}", "yes"),
        ],
    ]


ONE_TWO_THREE = {
    "src/pkg/one.py": [[1, 1]],
    "src/pkg/two.py": [[1, 1]],
    "src/pkg/three.py": [[1, 1]],
}


def test_a_range_built_on_another_writes_the_lines_of_its_whole_range(
    tmp_path: Path, gh, actions: dict[str, Path]
) -> None:
    """Finding 1 of the review of #199: beside the lines after the commit built on, those from
    the tag to the commit, from the history that the checkout already holds."""
    ws, shas = make_line(tmp_path)
    body = range_body(shas["m2"], "ready", [{**TWO, "mark": "line changed"}])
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
    assert meta_of(ws)["built"]["commit"] == shas["m2"]
    lines = lines_of(ws)
    assert lines["files"] == {"src/pkg/three.py": [[1, 1]]}
    assert lines["whole_range"] == ONE_TWO_THREE


def test_a_range_built_on_none_writes_no_lines_beside_its_own(
    tmp_path: Path, gh, actions: dict[str, Path]
) -> None:
    """Its own lines are the whole range's."""
    ws, shas = make_line(tmp_path)
    gh(answers())
    assert range_prepare(ws, shas["m3"]) == 0
    assert meta_of(ws)["built"] is None
    lines = lines_of(ws)
    assert lines["files"] == ONE_TWO_THREE
    assert "whole_range" not in lines


def test_a_release_built_on_its_own_run_writes_the_lines_of_its_whole_range(
    tmp_path: Path, gh, actions: dict[str, Path]
) -> None:
    """Finding 1 of the review of #199: from the release tag to the head, the part that the run
    before judged included."""
    ws, shas = make_release(tmp_path, rounds=2)
    before = finding(file="CHANGELOG.md", line=1, blocking=True, text="The section is thin.")
    gh(answers(view=pull_request([pr_comment(pull_comment_before(shas["rel1"], [before]))])))
    assert built_prepare(ws, shas["m3"], shas["head"], "--release") == 0
    assert meta_of(ws)["built"]["commit"] == shas["rel1"]
    lines = lines_of(ws)
    assert lines["files"] == {"CHANGELOG.md": [[3, 3]]}
    assert lines["whole_range"] == {"CHANGELOG.md": [[1, 3]], **ONE_TWO_THREE}


# --- the README ----------------------------------------------------------------------------


def test_the_readme_says_the_rule_in_both_entries() -> None:
    readme = flat((ROOT / "README.md").read_text())
    head = (
        "- **The fixed test** (https://github.com/xippios/.github/issues/171, the human's "
        "decision on https://github.com/xippios/.github/issues/192): "
    )
    bullet = readme.split(head, 1)[1].split(" - **", 1)[0]
    for words in (
        (
            "the script sets whether the finding blocks from them, where all three hold and only "
            "there, whatever the judge's own `blocking`."
        ),
        (
            "so a rule broken in a line that the range did not change does not block "
            "(https://github.com/xippios/.github/issues/151)."
        ),
        "makes no second call of the judge.",
        (
            "A run that builds on an earlier one answers `written` of a new finding by the lines "
            "of the commits after the commit it built on."
        ),
        (
            "A finding that carries, as open, one of the run before takes no mark (above), but its "
            "`written` answers for the whole judged range of the pull request or the release, the "
            "part that the run before judged included, and the lines of that whole range decide "
            "it."
        ),
        "`lines.json` holds them under `whole_range` where the run builds on an earlier one",
        "Where both runs build on none, a finding and its carrier on the same line answer alike.",
        (
            "Where the run that gives a finding builds on an earlier one and its line was written "
            "up to the commit it built on, the finding does not block there and blocks once "
            "carried, so the line under the quote names the lines that answered"
        ),
        '"' + TEST.format("yes", f"no, by {AFTER_BUILT}", "yes") + '"',
        '"' + TEST.format("yes", f"yes, by {WHOLE_LINES}", "yes") + '"',
        '"' + TEST.format("yes", "no, by its lines", "yes") + '"',
        "The hidden last line carries no answers",
    ):
        assert words in bullet, words
    assert fr.TEST_LINE.format(whole="yes", written="no, by its lines", named="yes") in bullet
    ranged = readme.split("- **The fixed test** (https://github.com/xippios/.github/issues/171): ")
    assert len(ranged) == 2
    assert "by the same code, and blocks where all three hold and only there." in ranged[1]
    assert (
        "for a finding that carries one of that run, open, those of the whole range from where it "
        "starts to the commit."
    ) in ranged[1].split(" - **", 1)[0]
    assert "stays the judge's" not in readme
    assert "answers alike on every run that gives or carries it" not in readme
    held = "The script holds the first where a finding that quotes a sentence names a line"
    assert readme.count(held) == 2
    assert "the script holds neither by itself" not in readme
