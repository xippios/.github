"""What `conventions.py` replaces in the texts it redacts: the tokens of GitHub by their form, the
stateless form of an installation token among them, and every key and token of its step by its value
(step 7 of .github 0.7.1, .github#257).

GitHub gives an installation token as `ghs_`, the number of its app, an underscore and a JWT, which
is three parts of letters, digits, hyphens and underscores between dots, about 520 characters
together
(https://github.blog/changelog/2026-10-02-stateless-github-app-installation-tokens-rolled-out/).

The lines are the script's own. The steps `Gate` and `Verdict` of `conventions.yml` and the step
`Gate` of `conventions-range.yml` run as the files hold them, and `prepare` runs on a checkout of
its own, whose first call of `gh` fails. Shaped by hand are the tokens, which are made up and built
from parts at run time, so no file holds the whole of one, the verdict file with its finding, the
error that `gh` gives, and the mode, the ref and the milestone that a gate's line names."""

import contextlib
import re
import signal
from collections.abc import Iterator
from pathlib import Path

import conventions as fr
import pytest
import test_range_gate as gates
from test_conventions import (
    FAKE_KEY,
    HEAD_CHANGES,
    REPO,
    actions,
    fake_gh,
    make_checkout,
    prepare,
)
from test_conventions_workflow import finding, gate, result, run_step, verdict_env
from test_minted_token import mapping

__all__ = ["actions", "fake_gh"]

ROOT = Path(__file__).resolve().parents[2]
README = (ROOT / "README.md").read_text()
REDACTION = README.split("\n    - **The redaction**", 1)[1].split("\n  - **", 1)[0]
WORKFLOWS = ROOT / ".github" / "workflows"
KEY, WORKFLOW, READ = "ANTHROPIC_API_KEY", "GH_TOKEN", "DOCUMENTS_READ_TOKEN"
# What each of the three parts of the made-up JWT repeats, so a text that holds none of them holds
# no end of the token.
UNITS = ("hB-", "pC_3", "Qz-9_")
STATELESS = "ghs_" + "123456_" + ".".join([UNITS[0] * 12, UNITS[1] * 84, UNITS[2] * 26])
# The five prefixes with the legacy form behind them, letters and digits alone.
LEGACY = [prefix + "A1b2" * 9 for prefix in ("gho_", "ghp_", "ghr_", "ghs_", "ghu_")]
# A value of no form that a pattern knows.
OPAQUE = "opaque/" + "Kc3+" * 8 + "="
LONG = 1_000_000
# Lines of the characters that the pattern takes, each with another place where it can stop.
LINES = {
    "one token": "ghs_" + "1_" + "a." * (LONG // 2),
    "a number that no underscore ends": "ghs_" + "1" * LONG,
    "many starts in one token": ("ghs_" + "1_") * (LONG // 6),
    "many starts without a JWT": ("ghs_" + "1_.") * (LONG // 7),
    "no start": "1_a." * (LONG // 4),
}


def handed(name: str) -> set[str]:
    """The variables that hand a key or a token to a step of the workflow ``name`` which runs the
    script. A value that asks whether a secret is empty hands none."""
    found = set()
    for block in re.split(r"^      - name: ", (WORKFLOWS / name).read_text(), flags=re.M)[1:]:
        if "/scripts/conventions.py" not in block:
            continue
        for variable, value in mapping(block, "env", 8).items():
            given = re.sub(r"\bsecrets\.\w+ != ''", "", value)
            if re.search(r"\bsecrets\.|\bgithub\.token\b|\.outputs\.token\b", given):
                found.add(variable)
    return found


HANDED = sorted(handed("conventions.yml") | handed("conventions-range.yml"))
each_variable = pytest.mark.parametrize("variable", HANDED)


def verdict_texts(
    tmp_path: Path, text: str, *, document: str = "", **variables: str
) -> dict[str, str]:
    """The three texts that the step `Verdict` writes on a finding of ``document`` whose text is
    ``text``."""
    env = verdict_env(tmp_path, result("not ready", [finding(document, text, blocking=True)]))
    done = run_step("Verdict", {**env, **variables})
    assert done.returncode == 1, done.stderr
    return {
        "the log": done.stdout,
        "the job summary": (tmp_path / "summary.md").read_text(),
        "the comment": (tmp_path / "bin" / "comment.md").read_text(),
    }


def failed_read(
    tmp_path: Path, gh: Path, files: dict[str, Path], capsys: pytest.CaptureFixture[str], said: str
) -> dict[str, str]:
    """The two texts that `prepare` writes where `gh` fails with ``said`` as its error."""
    (gh / "error").write_text(said)
    (gh / "gh").write_text('#!/bin/sh\ncat "$(dirname "$0")/error" >&2\nexit 1\n')
    workspace, base, head = make_checkout(tmp_path, HEAD_CHANGES)
    assert prepare(REPO, workspace, base, head) == 2
    return {"the log": capsys.readouterr().out, "the job summary": files["summary"].read_text()}


# --- the forms ---------------------------------------------------------------------------


def test_a_stateless_token_is_replaced_whole_in_the_log_the_summary_and_the_comment(
    tmp_path: Path,
) -> None:
    """The comment's hidden last line, which carries the finding to the next run, is part of it."""
    for name, text in verdict_texts(tmp_path, f"It commits {STATELESS}, and says so.").items():
        assert text.count("It commits [redacted], and says so.") == 2, name
        assert not [unit for unit in UNITS if unit in text], name


def test_a_stateless_token_is_replaced_whole_in_the_line_of_a_failed_read(
    tmp_path: Path, fake_gh: Path, actions: dict[str, Path], capsys: pytest.CaptureFixture[str]
) -> None:
    """The line is cut to its length after the token is replaced, so the words after it stay."""
    texts = failed_read(tmp_path, fake_gh, actions, capsys, f"gh: refused {STATELESS} (HTTP 500)")
    for name, text in texts.items():
        assert "gh: refused [redacted] (HTTP 500)" in text, name
        assert not [unit for unit in UNITS if unit in text], name


@pytest.mark.parametrize(
    ("before", "after"),
    [
        ("", ""),
        ("the token ", " in it"),
        ("the token ", ". The next"),
        ("the token ", ", and"),
        ("(", ")"),
        ('"', '"'),
        ("`", "`"),
        ("https://user:", "@github.com/xippios"),
        ("one\n", "\ntwo"),
    ],
)
def test_the_words_around_a_stateless_token_are_kept(before: str, after: str) -> None:
    assert fr.redact(f"{before}{STATELESS}{after}") == f"{before}[redacted]{after}"


@pytest.mark.parametrize("token", LEGACY, ids=lambda token: token[:4])
def test_a_token_of_a_legacy_form_is_replaced_as_before(token: str) -> None:
    """It ends at the first character that is no letter and no digit, an underscore and a dot
    among them, so what follows it stays."""
    text = f"conf/{token}.txt, ({token}) and {token}_old.b.c"
    assert fr.redact(text) == "conf/[redacted].txt, ([redacted]) and [redacted]_old.b.c"


def test_the_other_forms_are_replaced_as_before() -> None:
    fine_grained = "github_pat_" + "11AB_" + "Cd34" * 9
    text = f"{fine_grained}.txt {FAKE_KEY}.txt"
    assert fr.redact(text) == "[redacted].txt [redacted].txt"


# --- the lines of the gates --------------------------------------------------------------


def test_a_token_in_the_mode_is_replaced_whole_in_the_line_of_the_gate(tmp_path: Path) -> None:
    """The line names a mode that the gate does not know as the caller wrote it, in the log and in
    the job summary."""
    code, out, outputs = gate(tmp_path, mode=STATELESS)
    assert (code, outputs) == (1, {})
    assert out.count("WORKFLOW_CONVENTIONS_MODE is `[redacted]`") == 2, out
    assert not [unit for unit in UNITS if unit in out], out


@pytest.mark.parametrize("token", [STATELESS, OPAQUE], ids=["by its form", "by its value"])
@pytest.mark.parametrize("place", ["the ref", "the milestone"])
def test_a_token_is_replaced_whole_in_the_line_of_the_gate_of_the_range(
    tmp_path: Path, place: str, token: str
) -> None:
    """The step holds the workflow's token. Its line names a ref, or a milestone by its title."""
    more = {WORKFLOW: OPAQUE}
    if place == "the ref":
        ran = gates.run_gate(tmp_path, ref=f"refs/heads/{token}", more=more)
        said = "`refs/heads/[redacted]`"
    else:
        named = gates.pull(milestone={"number": 5, "title": f"next {token}"})
        ran = gates.run_gate(tmp_path, pulls=[gates.ok([named])], more=more)
        said = "`next [redacted]`"
    assert ran.code == 0, ran.out
    assert said in gates.one_sentence(ran)
    assert not [part for part in (*UNITS, OPAQUE) if part in ran.out], ran.out


# --- the values of the step's own keys and tokens ----------------------------------------


def test_the_steps_that_run_the_script_hold_three_variables_with_a_key_or_a_token() -> None:
    """One that a workflow adds fails here, and below until the script replaces its value."""
    assert sorted([KEY, WORKFLOW, READ]) == HANDED


@each_variable
@pytest.mark.parametrize("value", [OPAQUE, f"  {OPAQUE}\n"], ids=["bare", "padded"])
def test_a_key_or_a_token_of_the_step_is_replaced_by_its_value(
    variable: str, value: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv(variable, value)
    assert fr.redact(f"conf/{OPAQUE}.txt holds {OPAQUE}") == "conf/[redacted].txt holds [redacted]"


def test_the_workflows_token_is_replaced_by_its_value_in_what_the_verdict_writes(
    tmp_path: Path,
) -> None:
    texts = verdict_texts(tmp_path, f"It commits {OPAQUE}, and says so.", GH_TOKEN=OPAQUE)
    for name, text in texts.items():
        assert text.count("It commits [redacted], and says so.") == 2, name
        assert OPAQUE not in text, name


@pytest.mark.parametrize("variable", [WORKFLOW, READ])
def test_a_token_is_replaced_by_its_value_in_the_line_of_a_failed_read(
    variable: str,
    tmp_path: Path,
    fake_gh: Path,
    actions: dict[str, Path],
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setenv(variable, OPAQUE)
    texts = failed_read(tmp_path, fake_gh, actions, capsys, f"gh: refused {OPAQUE} (HTTP 500)")
    for name, text in texts.items():
        assert "gh: refused [redacted] (HTTP 500)" in text, name
        assert OPAQUE not in text, name


def test_a_value_that_holds_another_is_replaced_whole(monkeypatch: pytest.MonkeyPatch) -> None:
    """Whichever variable holds the longer one."""
    for shorter, longer in ((WORKFLOW, READ), (READ, WORKFLOW), (KEY, WORKFLOW)):
        monkeypatch.setenv(shorter, OPAQUE)
        monkeypatch.setenv(longer, f"{OPAQUE}and-more")
        assert fr.redact(f"a {OPAQUE}and-more b {OPAQUE} c") == "a [redacted] b [redacted] c"


@each_variable
@pytest.mark.parametrize("start", [*LEGACY, STATELESS, FAKE_KEY], ids=lambda start: start[:4])
def test_a_value_whose_start_a_pattern_knows_is_replaced_whole(
    variable: str, start: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The values go before the pattern, which would take the start and leave the rest."""
    monkeypatch.setenv(variable, f"{start}/{OPAQUE}")
    text = f"It commits {start}/{OPAQUE}, and says so."
    assert fr.redact(text) == "It commits [redacted], and says so."


def test_the_readme_names_each_mark_with_which_a_value_can_stay(tmp_path: Path) -> None:
    """The step's token holds a value for each character of ASCII from 1 on, since no variable holds
    a 0, one for a letter outside ASCII and one for two spaces, and a finding names them all in its
    text and its document. A value stays where the comment or its hidden last line writes it in
    another form: the README gives the marks as code spans and the other characters by the words
    below, and no other value stays.

    Nine control characters are white space. A tab and the character 31 stand within a line, so
    their values stay. The other seven end a line and part a value in two, as the lines of a secret
    are read, and both parts are replaced."""
    marks = [*map(chr, range(1, 128)), "\u00e9", "  "]
    values = {
        f"opaque{number}-{mark}-{number}ending": mark for number, mark in enumerate(marks, 100)
    }
    said = " and ".join(values)
    texts = verdict_texts(tmp_path, said, document=said, GH_TOKEN="\n".join(values))
    written = "\n".join(texts.values())
    stay = {mark for value, mark in values.items() if value[:9] in written or value[-9:] in written}
    controls = {mark for mark in map(chr, (*range(1, 32), 127)) if not mark.isspace()}
    words = {
        "white space": {"  ", "\t", "\x1f"},
        "a control character": controls,
        "a character outside ASCII": {"\u00e9"},
    }
    item = " ".join(REDACTION.split())
    named = set(map("".join, re.findall(r"`` (`) ``|(?<!`)`([^`\s])`(?!`)", item)))
    assert stay == named.union(*(some for word, some in words.items() if word in item))


@each_variable
@pytest.mark.parametrize("value", ["", "  ", "\n \n", "a", "the", " review\n", "a\nthe\n"])
def test_a_blank_and_a_short_value_replace_nothing(
    variable: str, value: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Else each `a` or each `the` of a text would go. A value counts from 8 characters on."""
    monkeypatch.setenv(variable, value)
    text = "the review of a change\nreads  the documents"
    assert fr.redact(text) == text


@each_variable
def test_a_value_counts_from_eight_characters_on(
    variable: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv(variable, "opaque7\nopaque-8\n")
    assert fr.redact("opaque7 opaque-8") == "opaque7 [redacted]"


# --- the time ----------------------------------------------------------------------------


@contextlib.contextmanager
def within(seconds: float) -> Iterator[None]:
    """An error once ``seconds`` passed, inside a regular expression too."""

    def stop(*_: object) -> None:
        raise TimeoutError(f"not done after {seconds} seconds")

    before = signal.signal(signal.SIGALRM, stop)
    signal.setitimer(signal.ITIMER_REAL, seconds)
    try:
        yield
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        signal.signal(signal.SIGALRM, before)


@pytest.mark.parametrize("name", LINES)
def test_a_line_of_a_million_characters_takes_no_time_that_grows_faster_than_it(name: str) -> None:
    """A time that grew with the square of the length would take minutes or more. The time of the
    pattern before grew no faster either, so this passed with it."""
    with within(20):
        redacted = fr.redact(LINES[name])
    assert ("[redacted]" in redacted) == ("ghs_" in LINES[name])


# --- the texts ---------------------------------------------------------------------------


@each_variable
def test_the_readme_and_the_docstring_name_what_is_replaced_by_its_value(variable: str) -> None:
    """Each where it cites the row: the README in its item on the keys, the docstring in one
    paragraph."""
    keys = README.split("\n  - **The keys**", 1)[1].split("\n  - **", 1)[0]
    assert keys.count("(https://github.com/xippios/.github/issues/257)") == 1
    assert f"`{variable}`" in keys
    [said] = [part for part in (fr.__doc__ or "").split("\n\n") if ".github#257" in part]
    assert f"``{variable}``" in said
