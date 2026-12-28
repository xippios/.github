"""README.md and ci.yml describe this repository by its name, `.github`, never as `sdk-gates`,
its name from 2026-10-27 to the rename back (.github#10).

The repository is public, so the README states nothing of protection: it names no ruleset, lists
none, and says of no repository which check it requires, whose approval a pull request waits for
or who merges (step 2.1 of .github 0.5.0). Neither the README nor a workflow states a known gap of
the gates, a bypass or a cost (coordinate-core#630, coordinate-core#631, .github#44). The README
links no private repository: of the organization's repositories it links this one alone and names
the others in words (proof 1 of .github 0.3.0). It and the comment of `.github/CODEOWNERS` name the
human by role, in words, as the house style names a member (.github#63); the rule line keeps the
login, which is what GitHub reads. That comment and the docstrings of two tests state nothing of
protection either (.github#125).

The entry of each workflow opens with one short paragraph of one form, its parts in one order:
what it checks, with its check, the events it runs on, what the calling file hands over, its
permissions, and the variable that switches it, or that none does (step 2.1 of .github 0.5.0).
The paragraph after the entries names an action only while a workflow uses it (step 1 of
.github 0.7.1).

The entry of `conventions.yml` names the ends of a review without a verdict in two lists, the ends
that fail the check and those that try no other key. The tests read each reason of such an end from
`scripts/conventions.py`, with the one that the step `Verdict` gives where the review wrote no
result, and `ENDS` gives by hand the words of the two lists for it (step 7 of .github 0.7.1,
.github#247).

The section on the forms names both ways a form arrives: as the pull request of the workspace's
adoption run, and as the pull request of a branch whose worktree `coordinate worktree add` made in
this repository's panel (.github#175)."""

import ast
import re
from pathlib import Path

import pytest
from workflow_yaml import parse

ROOT = Path(__file__).resolve().parents[2]
README = (ROOT / "README.md").read_text()
WORKFLOWS = ROOT / ".github" / "workflows"
CI = (WORKFLOWS / "ci.yml").read_text()
CODEOWNERS = (ROOT / ".github" / "CODEOWNERS").read_text()
SCRIPT = ast.parse((ROOT / "scripts" / "conventions.py").read_text())
# The paths a coordinate root's `gates.yml` gives `spelling.yml` at coordinate-core 0.7.6.
ROOT_PATHS = (
    "paths: rules docs/style docs/adr docs/adr.md docs/adr.json docs/reports README.md CLAUDE.md"
    " .claude workspace.toml labels.yml"
)
# The wording of a known gap, a bypass and a cost, as the README and the headers had it.
UNSTATED = ("known limits", "not a boundary", "net is open", "bypass", "cost", "billed", "credits")
# What the README said of protection until step 2.1 of .github 0.5.0: the rulesets by name and
# the command that lists them, the approvals and who gives them, the required checks and statuses,
# and who merges.
PROTECTION = (
    "ruleset",
    "approv",
    "code-owner",
    "code owner",
    "required check `",
    "required status",
    "waits for the human",
    "auto-merge",
)
RULESETS = ("GitHub Main", "Coordinate ", "XIPPIOS ", "sdk-main-protection")
FILES = sorted(path.name for path in WORKFLOWS.iterdir() if path.is_file())
# The events that the first paragraph of each entry names, and the variable that switches each.
EVENTS = {
    "adr-index.yml": "a pull request's opening, push and reopening",
    "ci.yml": "every pull request of this repository and on a push to `main`",
    "conventions-range.yml": "a push to `main` and on a dispatch",
    "conventions.yml": "a pull request's opening, push, reopening and edit",
    "release.yml": "a push to `main` that changes `package.json` and on a dispatch",
    "spelling.yml": "a pull request's opening, push and reopening",
}
SWITCHES = {
    "adr-index.yml": "WORKFLOW_ADR_INDEX",
    "ci.yml": None,
    "conventions-range.yml": "WORKFLOW_CONVENTIONS",
    "conventions.yml": "WORKFLOW_CONVENTIONS",
    "release.yml": None,
    "spelling.yml": "WORKFLOW_SPELLING",
}
# The checks of the workflows that no file calls, which the table of the wiring leaves out.
OWN_CHECKS = {"ci.yml": "ci", "release.yml": "release"}
# Where the two lists of the ends without a verdict stand, what opens each and what closes it.
LISTS = (
    ("No verdict (", ") fails the check"),
    ("Any other end without a verdict (", ") tries no other key"),
)
# What opens the script's line of a review without a verdict, before its reason.
NO_VERDICT = "conventions: no verdict ("
# Each reason of a review without a verdict, a text up to its first value and another expression as
# the script writes it, with what the first list and the second say of it. The second says nothing
# of a refusal of every key and of a missing key, where no other key is left to try, and nothing of
# a review that wrote no result, which the step `Verdict` finds after the review.
API_ERROR = (
    ["an API error"],
    ["a server error or a lost connection once its tries are spent", "any other 400"],
)
UNREAD = "review material that does not read"
UNKNOWN_STOP = "a stop that the script does not know"
TWICE = "a turn that the model ended twice without a call of `submit_verdict`"
INSIDE = "an error inside the script"
ENDS = {
    "api_error(exc)": API_ERROR,
    "api_error(refused.error)": (["an API error"], []),
    "API error on every key: ": (["an API error"], []),
    "no_key()": (["a missing key"], []),
    "the model refused, category ": (["a refusal"], ["a refusal of the model"]),
    "the response reached max_tokens (": (["a `max_tokens` stop"], ["a `max_tokens` stop"]),
    "the response stopped with stop_reason ": ([UNKNOWN_STOP], [UNKNOWN_STOP]),
    "the model ended its turn twice without calling submit_verdict": ([TWICE], [TWICE]),
    "the turn cap of ": (["the turn cap of 160"], ["the turn cap"]),
    "one_line(str(exc))": ([UNREAD], [UNREAD]),
    "meta.json gives no verdict that stands": ([UNREAD], [UNREAD]),
    "internal error: ": ([INSIDE], [INSIDE]),
    "the review wrote no result": (["a review that wrote no result"], []),
}


def first_paragraph(name: str) -> str:
    """The first paragraph of the README's entry of the workflow `name`, as one line."""
    entry = README.split(f"\n- **`.github/workflows/{name}`**", 1)[1]
    return " ".join(entry.split("\n\n", 1)[0].split())


def head(name: str) -> dict:
    """The title, the events and the permissions of the workflow `name`, before its jobs."""
    return parse((WORKFLOWS / name).read_text().split("\njobs:\n", 1)[0])


def handover(name: str) -> list[str]:
    """What the first paragraph says the calling file hands over, read from the workflow: each
    input and secret it declares, by name, or that it declares none."""
    on = head(name)["on"]
    if "workflow_call" not in on:
        return ["No file calls it"]
    call = on["workflow_call"] or {}
    inputs, secrets = call.get("inputs") or {}, call.get("secrets") or {}
    said = [f"`{key}`" for key in (*inputs, *secrets)]
    if not inputs:
        said.append("no input")
    if not secrets:
        said.append("no secret")
    return said


def check_context(name: str) -> str:
    """The check context of the workflow `name`, from the table of the wiring, or the job of a
    workflow that no file calls."""
    found = re.search(rf"^\| `{re.escape(name)}` \| `[a-z-]+` \| `([^`]+)` \|$", README, re.M)
    return found.group(1) if found else OWN_CHECKS[name]


def named(value: ast.expr) -> str:
    """A reason as `ENDS` names it."""
    if isinstance(value, ast.JoinedStr):
        value = value.values[0]
    if isinstance(value, ast.Constant) and isinstance(value.value, str):
        return value.value
    return ast.unparse(value)


def reasons() -> set[str]:
    """Every reason that a function of the script gives an outcome, by `outcome.reason = …` or by
    `Outcome(reason=…)`. A name stands for what its function assigns to it, and what `+=` adds to a
    reason is no end of its own."""
    found: set[str] = set()
    for function in ast.walk(SCRIPT):
        if not isinstance(function, ast.FunctionDef):
            continue
        given: list[ast.expr] = []
        assigned: dict[str, list[ast.expr]] = {}
        for node in ast.walk(function):
            if isinstance(node, ast.Call):
                given += [keyword.value for keyword in node.keywords if keyword.arg == "reason"]
            if not isinstance(node, ast.Assign):
                continue
            for target in node.targets:
                if isinstance(target, ast.Attribute) and target.attr == "reason":
                    given.append(node.value)
                if isinstance(target, ast.Name):
                    assigned.setdefault(target.id, []).append(node.value)
        for value in given:
            of_name = assigned.get(value.id) if isinstance(value, ast.Name) else None
            found |= {named(each) for each in of_name or [value]}
    return found


def fixed_reasons() -> set[str]:
    """The reason of every line without a verdict that the script holds whole, as it holds the one
    of a review that wrote no result: no outcome gives it. The reason ends at the semicolon."""
    texts = [node.value for node in ast.walk(SCRIPT) if isinstance(node, ast.Constant)]
    lines = [text for text in texts if isinstance(text, str) and text.startswith(NO_VERDICT)]
    return {
        re.split(r"[;)]", line.removeprefix(NO_VERDICT), maxsplit=1)[0]
        for line in lines
        if line != NO_VERDICT
    }


def listed_ends(number: int) -> list[str]:
    """The items of the README's list ``number`` of the ends without a verdict."""
    opening, closing = LISTS[number]
    flat = " ".join(README.split())
    assert flat.count(opening) == 1
    return flat.split(opening, 1)[1].split(closing, 1)[0].split(", ")


def test_the_readme_is_titled_by_the_repositorys_name() -> None:
    assert README.splitlines()[0] == "# xippios/.github"
    assert "Renamed from `xippios/.github`" not in README


def test_the_caller_example_names_the_repository_as_it_is() -> None:
    assert "uses: xippios/.github/.github/workflows/spelling.yml@main" in README
    assert "uses: xippios/.github/.github/workflows/conventions.yml@main" in README
    assert "uses: xippios/sdk-gates/.github/workflows/" not in README


def test_the_readme_states_nothing_of_protection() -> None:
    """No heading `Rulesets`, no ruleset by its name and no command that lists them, and no
    sentence on the approvals, the required checks or who merges, of this repository or any
    other. The mechanism stays in general words: a check's context, and that a required check
    leaves its requirement before its file goes."""
    assert "## Rulesets" not in README
    assert "/rulesets" not in README
    flat = " ".join(README.split())
    for text in PROTECTION:
        assert text not in flat.lower(), text
    for name in RULESETS:
        assert name not in README, name
        assert name not in CI, name
    assert "A context joins the caller's job id and the callee's job name" in flat
    assert "Where a repository requires a check, the requirement goes before the file does." in flat


def test_the_callers_paths_are_the_roots() -> None:
    """The caller of the spelling entry and the trigger file `spelling.yml` of the wiring give
    `spelling.yml` the paths of a coordinate root's caller, as the root's `gates.yml` names them
    at coordinate-core 0.7.6 (finding 2 of the review of .github#76)."""
    lines = [line.strip() for line in README.splitlines() if line.strip().startswith("paths: ")]
    assert lines == [ROOT_PATHS, ROOT_PATHS]


def test_the_readme_links_no_repository_of_the_organization_but_this_one() -> None:
    linked = set(re.findall(r"https://github\.com/xippios/([A-Za-z0-9._-]+)", README))
    assert linked <= {".github"}


def test_the_readme_and_codeowners_name_the_human_by_role() -> None:
    comment = "\n".join(line for line in CODEOWNERS.splitlines() if line.startswith("#"))
    rule = next(line.split() for line in CODEOWNERS.splitlines() if line.startswith("*"))
    logins = [owner.removeprefix("@") for owner in rule[1:]]
    for login in logins:
        assert login not in README
        assert login not in comment
    assert "the human's" in comment
    assert "kept by hand" in comment
    # Nothing of protection, as the README says none (.github#125).
    for text in PROTECTION:
        assert text not in comment.lower(), text
    for name in RULESETS:
        assert name not in comment, name


@pytest.mark.parametrize("name", ["test_codeowners.py", "test_retired.py"])
def test_the_docstrings_of_two_tests_state_nothing_of_protection(name: str) -> None:
    """The module docstrings that said how this repository is protected say it no more, as step
    2.1 of .github 0.5.0 reworded the README (.github#125)."""
    tree = ast.parse((ROOT / "scripts" / "tests" / name).read_text())
    flat = " ".join((ast.get_docstring(tree) or "").split()).lower()
    assert flat
    for text in PROTECTION:
        assert text not in flat, text
    assert "coordinate#9" not in flat


def test_the_forms_arrive_by_the_adoption_run_or_by_worktree_add() -> None:
    """The adoption run writes the forms from the release it adopts; `coordinate worktree add`
    writes them into a worktree of this repository from the style of the root's release, where
    they differ below their header, and that branch's pull request carries them (.github#175)."""
    section = " ".join(README.split("\n## The forms\n", 1)[1].split("\n## ", 1)[0].split())
    assert "and arrive in one of two ways." in section
    assert "they arrive as that run's pull request" in section
    assert (
        "`coordinate worktree add` in this repository's panel writes them into the new worktree"
        in section
    )
    assert "they arrive as the pull request of that worktree's branch" in section
    assert "https://github.com/xippios/.github/pull/174" in section


def test_ci_describes_this_repository() -> None:
    """ci.yml opens with its title, and the README's entry says what it runs."""
    assert CI.startswith("name: CI\n")
    # the proof job fails on a protected path, not on every pull request (the sdk-gates rule)
    assert "is human (rule 3)" not in CI
    assert "sdk-gates" not in CI


def test_the_readme_says_every_verdict_posts_the_conventions_comment() -> None:
    """Every verdict, `ready` included, goes to the one sticky comment (#36, #39)."""
    flat = " ".join(README.split())
    assert "every verdict, `ready` included, goes to one sticky PR comment" in flat
    assert "`not ready` fails the check and puts the findings in one sticky PR comment" not in flat


@pytest.mark.parametrize("text", UNSTATED)
def test_the_readme_states_no_known_gap_no_bypass_and_no_cost(text: str) -> None:
    assert text not in " ".join(README.split()).lower()


def test_the_readme_names_no_price() -> None:
    assert "USD" not in README


@pytest.mark.parametrize("name", FILES)
def test_no_workflow_states_a_known_gap_a_bypass_or_a_cost(name: str) -> None:
    flat = " ".join((WORKFLOWS / name).read_text().split()).lower()
    for text in UNSTATED:
        assert text not in flat, text


def test_the_readme_names_only_the_setup_actions_that_a_workflow_uses() -> None:
    """An action whose last workflow left stands in the README no more, as `setup-php` did
    (.github#143)."""
    used = {
        action
        for name in FILES
        for action in re.findall(r"uses: [\w.-]+/(setup-[a-z]+)@", (WORKFLOWS / name).read_text())
    }
    named = set(re.findall(r"`(setup-[a-z]+)`", README))
    assert named
    assert named <= used


# --- the entries of the workflows --------------------------------------------------------


def test_each_workflow_file_has_its_entry_and_its_expectations() -> None:
    """A new workflow file fails here until its entry and what its paragraph names are added."""
    assert set(EVENTS) == set(SWITCHES) == set(FILES)
    listed = re.findall(r"^- \*\*`\.github/workflows/([a-z-]+\.yml)`\*\*", README, re.M)
    assert sorted(listed) == FILES


@pytest.mark.parametrize("name", FILES)
def test_each_entry_opens_with_one_paragraph_of_one_form(name: str) -> None:
    """What it checks, with its check, then the events, what the calling file hands over, the
    permissions and the switch, in that order and each once."""
    text = first_paragraph(name)
    parts = [f"check `{check_context(name)}`", f"It runs on {EVENTS[name]}"]
    parts.append("The calling file hands over" if handover(name)[0] != "No file calls it" else "")
    permissions = ", ".join(f"`{key}: {value}`" for key, value in head(name)["permissions"].items())
    parts.append(f"Permissions: {permissions}.")
    switch = SWITCHES[name]
    parts.append(
        f"The variable `{switch}` switches it (the switch, under the wiring below)."
        if switch
        else "No variable switches it."
    )
    positions = [text.find(part) for part in parts if part]
    assert -1 not in positions, (parts, text)
    assert positions == sorted(positions), text
    for part in handover(name):
        assert part in text, part
    assert text.count("Permissions:") == 1
    assert text.count("switches it") == 1
    assert len(text.split()) <= 110, len(text.split())


@pytest.mark.parametrize("name", FILES)
def test_the_rest_of_an_entry_repeats_neither_the_permissions_nor_the_switch(name: str) -> None:
    entry = README.split(f"\n- **`.github/workflows/{name}`**", 1)[1]
    entry = " ".join(entry.split("\n- **`.github/workflows/", 1)[0].split("\n## ", 1)[0].split())
    assert entry.count("Permissions:") == 1
    assert entry.count("switches it") == 1


# --- the ends of a review without a verdict ----------------------------------------------


def test_each_reason_of_the_script_has_its_words() -> None:
    """A reason that the script gains fails here until `ENDS` says the README's words for it."""
    assert fixed_reasons()
    assert reasons() | fixed_reasons() == set(ENDS)


@pytest.mark.parametrize("reason", ENDS)
def test_both_lists_of_the_readme_name_each_end_without_a_verdict(reason: str) -> None:
    left_out = [
        (LISTS[number][0], word)
        for number, words in enumerate(ENDS[reason])
        for word in words
        if word not in listed_ends(number)
    ]
    assert left_out == []


@pytest.mark.parametrize("number", range(len(LISTS)))
def test_the_two_lists_name_no_end_that_the_script_does_not_have(number: int) -> None:
    listed = listed_ends(number)
    assert set(listed) <= {word for words in ENDS.values() for word in words[number]}
    assert len(listed) == len(set(listed))
