"""The review's read token minted from an app's two secrets (step 6.1 of .github 0.7.1, .github#251,
ADR-0003), in `conventions.yml` and in `conventions-range.yml` alike.

A private caller that passes `DOCUMENTS_READ_APP_CLIENT_ID` and `DOCUMENTS_READ_APP_PRIVATE_KEY` and
no `DOCUMENTS_READ_TOKEN` gets a token that the job of the review mints by GitHub's own action, and
the step that prepares the material reads a private document of another repository with it. A stored
token is read as before, a public caller and a caller that passes one of the two read as one that
passes none, and a mint that fails ends the review before anything is judged.

GitHub's action runs in no test, so the test plays the mint: it takes what the file's `with:` block
hands the action and gives the token of the test, or fails. All around it is the file's own. The job
is played from the mint on with its `env:`, its conditions and its values as `expressions.py`
evaluates them, a step runs only where none before it failed, as GitHub decides, and the step that
prepares runs its own script with the fake `gh` of `test_conventions.py`, which finds the private
repository's document for one token alone. Shaped by hand are the contexts of GitHub, the event with
`repository.private`, the values of the secrets and the token, whose form is that of an installation
token of today, a number and three parts between dots after `ghs_`."""

import json
import os
import re
import shutil
import subprocess
from dataclasses import dataclass, field
from pathlib import Path

import pytest
from expressions import expand, holds
from test_conventions import (
    API_CALL,
    DOCUMENT,
    GUESS,
    HEAD_CHANGES,
    LABELS,
    MISSING_TOKEN,
    OTHER_URL,
    READ_TOKEN,
    REPO,
    WORKFLOW_TOKEN,
    fake_gh,
    git,
    make_checkout,
)
from test_conventions_range_workflow import SECRETS, UV, run_of

__all__ = ["fake_gh"]

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "conventions.py"
WORKFLOWS = ROOT / ".github" / "workflows"
# The job of each workflow that reviews, and its step that prepares the material.
JOBS = {
    "conventions.yml": ("conventions", "Prepare the review material"),
    "conventions-range.yml": ("range", "Prepare the range material"),
}
MINT = "Mint the read token from the caller's app"
ACTION = "actions/create-github-app-token"
STORED = "DOCUMENTS_READ_TOKEN"
CLIENT_ID = "DOCUMENTS_READ_APP_CLIENT_ID"
PRIVATE_KEY = "DOCUMENTS_READ_APP_PRIVATE_KEY"
# What a caller passes: the app's two secrets, the key of several lines, and a stored token.
APP = {CLIENT_ID: "the-client-id-of-the-app", PRIVATE_KEY: "the-key-line-1\nthe-key-line-2\n"}
TOKEN = {STORED: READ_TOKEN}
MINTED = "ghs_" + "123456_" + ".".join(["minted", "for", "the-job"])

both_workflows = pytest.mark.parametrize("name", list(JOBS))


def job(name: str) -> str:
    """The block of the job of the workflow ``name`` that reviews, up to the next job."""
    jobs = (WORKFLOWS / name).read_text().split("\njobs:\n", 1)[1]
    block = f"\n{jobs}".split(f"\n  {JOBS[name][0]}:\n", 1)[1]
    return re.split(r"^  [a-z-]+:\n", block, maxsplit=1, flags=re.M)[0]


def steps(name: str) -> dict[str, str]:
    """The steps of that job in their order, each its name and its block."""
    blocks = re.split(r"^      - name: ", job(name).split("\n    steps:\n", 1)[1], flags=re.M)[1:]
    return dict(block.split("\n", 1) for block in blocks)


def mapping(block: str, key: str, indent: int) -> dict[str, str]:
    """The mapping under ``key``, which stands at ``indent`` in ``block``, its values as written;
    empty where the block has no such key."""
    found = re.search(rf"^ {{{indent}}}{key}:\n((?: {{{indent + 2}}}\S.*\n)+)", block, re.M)
    lines = found.group(1).splitlines() if found else []
    return dict(line.strip().split(": ", 1) for line in lines)


def keys(block: str, indent: int) -> list[str]:
    """What stands before the first colon of each line at ``indent`` in ``block``, in its order and
    without quotes: the keys there, after an empty line too, and a line without a colon whole."""
    lines = re.findall(rf"^ {{{indent}}}(\S.*)$", block, re.M)
    return [line.split(":", 1)[0].strip(" '\"") for line in lines]


def condition(block: str) -> str:
    """The `if:` of a step without its `${{ }}`, or '' where it has none."""
    found = re.search(r"^        if: (.*)$", block, re.M)
    return found.group(1).removeprefix("${{ ").removesuffix(" }}") if found else ""


@dataclass
class Played:
    """What a job did from its mint on: the steps that ran, what each mint was handed, the
    read token that the step which prepares got, None where it did not run, and the job's log,
    its summary and its checkout."""

    workspace: Path
    ran: list[str] = field(default_factory=list)
    minted_from: list[dict[str, str]] = field(default_factory=list)
    read_token: str | None = None
    failed: bool = False
    log: str = ""
    summary: str = ""
    outputs: str = ""


def play(
    name: str,
    tmp_path: Path,
    gh: Path,
    secrets: dict[str, str],
    *,
    private: bool = True,
    minted: str | None = MINTED,
) -> Played:
    """The job of the workflow ``name`` from its mint on, for a caller that passes ``secrets``
    and is private or not, after a gate that lets it run. The mint gives ``minted``, or fails
    where that is None. Of the steps after the one that prepares, the play says which would run."""
    workspace, base, head = make_checkout(tmp_path, HEAD_CHANGES, tag="v0.0.1")
    git(workspace, "update-ref", "refs/remotes/origin/main", "main")
    script = workspace / ".sdk-gates" / "scripts" / "conventions.py"
    script.parent.mkdir(parents=True)
    shutil.copyfile(SCRIPT, script)
    (gh / "uv").write_text(UV)
    (gh / "uv").chmod(0o755)
    temp = tmp_path / "temp"
    temp.mkdir()
    event = {
        "repository": {"private": private, "default_branch": "main"},
        "pull_request": {"number": 7, "base": {"sha": base}, "head": {"sha": head}},
    }
    files = {
        "GITHUB_EVENT_PATH": tmp_path / "event.json",
        "GITHUB_OUTPUT": tmp_path / "output.txt",
        "GITHUB_STEP_SUMMARY": tmp_path / "summary.md",
    }
    for path in files.values():
        path.write_text("")
    files["GITHUB_EVENT_PATH"].write_text(json.dumps(event))
    runner = {
        **os.environ,
        "GITHUB_WORKSPACE": str(workspace),
        "RUNNER_TEMP": str(temp),
        **{variable: str(path) for variable, path in files.items()},
    }
    context: dict = {
        "github": {
            "event": event,
            "repository": REPO,
            "repository_owner": REPO.split("/")[0],
            "sha": head,
            "token": WORKFLOW_TOKEN,
        },
        "secrets": {STORED: "", CLIENT_ID: "", PRIVATE_KEY: "", **secrets},
        "needs": {"gate": {"outputs": {"run": "true", "release": "false"}}},
        "steps": {
            "read-token": {"outputs": {"token": ""}},
            "prepare": {"outputs": {"review": ""}},
        },
        "cancelled()": False,
    }
    header = job(name).split("\n    steps:\n", 1)[0] + "\n"
    context["env"] = {
        key: expand(value, context) for key, value in mapping(header, "env", 4).items()
    }
    prepare = JOBS[name][1]
    played = Played(workspace)
    names = list(steps(name))
    first = names.index(MINT) if MINT in names else names.index(prepare)
    for step in names[first:]:
        block = steps(name)[step]
        asks = condition(block)
        # A step whose condition calls no status function runs only where none before it failed.
        if played.failed and re.search(r"\b(?:always|cancelled|failure)\(", asks) is None:
            continue
        if asks and not holds(asks, context):
            continue
        played.ran.append(step)
        if step == MINT:
            given = mapping(block, "with", 8)
            played.minted_from.append({key: expand(value, context) for key, value in given.items()})
            # GitHub goes on after a step that fails where the step says so.
            played.failed = minted is None and "\n        continue-on-error: " not in f"\n{block}"
            context["steps"]["read-token"]["outputs"]["token"] = minted or ""
        elif step == prepare:
            env = {key: expand(value, context) for key, value in mapping(block, "env", 8).items()}
            played.read_token = env[STORED]
            done = subprocess.run(
                ["bash", "-e", "-o", "pipefail", "-c", run_of(block)],
                env={**runner, **env},
                cwd=temp,
                capture_output=True,
                text=True,
                check=False,
            )
            played.failed = done.returncode != 0
            played.log = done.stdout + done.stderr
            played.outputs = files["GITHUB_OUTPUT"].read_text()
            review = "true" if "review=true\n" in played.outputs else ""
            context["steps"]["prepare"]["outputs"]["review"] = review
    played.summary = files["GITHUB_STEP_SUMMARY"].read_text()
    return played


def asked_with(gh: Path) -> list[str]:
    """The tokens that the private repository's document was asked for with, in their order."""
    calls = (gh / "calls").read_text().splitlines()
    tokens = (gh / "tokens").read_text().splitlines()
    return [token for call, token in zip(calls, tokens, strict=True) if call == API_CALL]


def said_nowhere(played: Played, gh: Path, *values: str) -> None:
    """No call's arguments, no log, no summary, no output and no file of the material holds one
    of ``values``, and no call of `gh` saw the read token's variable."""
    material = [path for path in (played.workspace / ".review").rglob("*") if path.is_file()]
    texts = [played.log, played.summary, played.outputs, (gh / "calls").read_text()]
    texts += [path.read_text() for path in material]
    assert material
    for value in values:
        assert not any(value in text for text in texts), value
    assert not (gh / "leaked").exists()


def unread(said: str) -> str:
    """The line that ends the review on the private repository's document, ``said`` after the
    token it was read with."""
    return (
        f"conventions: {LABELS[1]} ({OTHER_URL}) could not be read with the workflow's token: "
        f"{said}; the review cannot run"
    )


# --- the cases, by the play --------------------------------------------------------------


@both_workflows
def test_a_private_caller_that_passes_the_two_secrets_reads_with_a_minted_token(
    name: str, tmp_path: Path, fake_gh: Path
) -> None:
    """The document that the workflow's token does not find is read with the minted one, and the
    review and its verdict go on."""
    (fake_gh / "private").write_text(MINTED)
    played = play(name, tmp_path, fake_gh, APP)
    assert played.minted_from == [
        {
            "client-id": APP[CLIENT_ID],
            "private-key": APP[PRIVATE_KEY],
            "owner": "xippios",
            "permission-contents": "read",
        }
    ]
    assert played.read_token == MINTED
    assert not played.failed, played.log
    assert played.ran == [MINT, JOBS[name][1], "Review", "Verdict"]
    assert asked_with(fake_gh) == [WORKFLOW_TOKEN, MINTED]
    document = played.workspace / ".review" / "documents" / "2-conventions.md"
    assert document.read_text() == DOCUMENT
    said_nowhere(played, fake_gh, MINTED, APP[CLIENT_ID], "the-key-line")


@both_workflows
@pytest.mark.parametrize(
    "more",
    [{}, APP, {CLIENT_ID: APP[CLIENT_ID]}],
    ids=["alone", "beside the two", "beside one of the two"],
)
def test_a_private_caller_that_passes_a_stored_token_reads_with_it_and_mints_nothing(
    name: str, tmp_path: Path, fake_gh: Path, more: dict[str, str]
) -> None:
    (fake_gh / "private").write_text(READ_TOKEN)
    played = play(name, tmp_path, fake_gh, {**TOKEN, **more})
    assert played.minted_from == []
    assert played.read_token == READ_TOKEN
    assert not played.failed, played.log
    assert played.ran == [JOBS[name][1], "Review", "Verdict"]
    assert asked_with(fake_gh) == [WORKFLOW_TOKEN, READ_TOKEN]
    said_nowhere(played, fake_gh, READ_TOKEN)


@both_workflows
@pytest.mark.parametrize(
    "secrets",
    [{}, APP, TOKEN, {**TOKEN, **APP}],
    ids=["none", "the two", "a stored token", "all three"],
)
def test_a_public_caller_reads_as_one_that_passes_none(
    name: str, tmp_path: Path, fake_gh: Path, secrets: dict[str, str]
) -> None:
    """Whatever it passes: nothing is minted, the step that prepares gets the empty string, and
    the line of the private document names no secret."""
    (fake_gh / "private").write_text(MINTED)
    played = play(name, tmp_path, fake_gh, secrets, private=False)
    assert played.minted_from == []
    assert played.read_token == ""
    assert played.failed
    assert played.ran == [JOBS[name][1]]
    assert played.summary.splitlines()[-1] == unread(GUESS)
    assert asked_with(fake_gh) == [WORKFLOW_TOKEN]


@both_workflows
@pytest.mark.parametrize(
    "secrets",
    [{}, {CLIENT_ID: APP[CLIENT_ID]}, {PRIVATE_KEY: APP[PRIVATE_KEY]}],
    ids=["none", "the client ID alone", "the private key alone"],
)
def test_a_private_caller_that_passes_one_of_the_two_reads_as_one_that_passes_none(
    name: str, tmp_path: Path, fake_gh: Path, secrets: dict[str, str]
) -> None:
    """Nothing is minted, and the line names what is missing: the stored token, and the two
    together as the other way."""
    (fake_gh / "private").write_text(MINTED)
    played = play(name, tmp_path, fake_gh, secrets)
    assert played.minted_from == []
    assert played.read_token == ""
    assert played.failed
    assert played.ran == [JOBS[name][1]]
    assert played.summary.splitlines()[-1] == unread(f"{GUESS}; {MISSING_TOKEN}")
    assert asked_with(fake_gh) == [WORKFLOW_TOKEN]


@both_workflows
def test_a_mint_that_fails_ends_the_review_with_nothing_judged(
    name: str, tmp_path: Path, fake_gh: Path
) -> None:
    """The job fails at the mint: no step after it runs, so nothing is read, with the workflow's
    token neither, and no verdict is posted."""
    played = play(name, tmp_path, fake_gh, APP, minted=None)
    assert len(played.minted_from) == 1
    assert played.failed
    assert played.ran == [MINT]
    assert played.read_token is None
    assert not (fake_gh / "calls").exists()
    assert not (played.workspace / ".review").exists()
    assert played.summary == ""


# --- what the files hand over ------------------------------------------------------------


@both_workflows
@pytest.mark.parametrize("secret", [CLIENT_ID, PRIVATE_KEY])
def test_the_two_secrets_reach_the_step_that_mints_alone(name: str, secret: str) -> None:
    """Every other expression that names one asks whether it is empty and hands no value on."""
    text = (WORKFLOWS / name).read_text()
    found = re.findall(rf"\$\{{\{{[^}}]*\bsecrets\.{secret}\b[^}}]*\}}\}}", text)
    value = f"${{{{ secrets.{secret} }}}}"
    assert found.count(value) == 1
    assert value in mapping(steps(name)[MINT], "with", 8).values()
    others = [expression for expression in found if expression != value]
    assert others
    for expression in others:
        assert f"secrets.{secret}" not in expression.replace(f"secrets.{secret} != ''", "")
    assert text.count(f"secrets.{secret}") == len(found)


@both_workflows
def test_a_secret_is_named_by_its_own_name_alone_in_the_whole_file(name: str) -> None:
    """Any other form, such as an index, a filter, `toJSON(secrets)` or `secrets: inherit`, hands a
    value on that the test above does not find. The key that declares the four secrets of the
    call is the one other place of the word."""
    text = (WORKFLOWS / name).read_text()
    declared = "\non:\n  workflow_call:\n    secrets:\n"
    assert text.count(declared) == 1
    named = re.findall(r"\bsecrets\b(?:\.[\w-]+)?", text.replace(declared, "\n"), re.I)
    assert set(named) == {f"secrets.{secret}" for secret in SECRETS}


@both_workflows
def test_the_minted_token_reaches_the_step_that_prepares_alone(name: str) -> None:
    """One value of the file reads it, and the job hands no output to another."""
    text = (WORKFLOWS / name).read_text()
    assert text.count("steps.read-token.") == 1
    assert "steps.read-token.outputs.token" in mapping(steps(name)[JOBS[name][1]], "env", 8)[STORED]
    assert "        id: read-token\n" in steps(name)[MINT]
    assert "\n    outputs:\n" not in job(name)


@both_workflows
def test_a_steps_output_is_named_by_its_own_name_alone_in_the_whole_file(name: str) -> None:
    """Any other form, such as an index, a filter or `toJSON(steps)`, hands the minted token on
    where the test above does not find it. The key under which a job lists its steps is the one
    other place of the word, and one expression alone names an output of the mint."""
    text = re.sub(r"^    steps:$", "", (WORKFLOWS / name).read_text(), flags=re.M)
    named = re.findall(r"\bsteps\b(?:\.[\w-]+\.outputs\.[\w-]+)?", text, re.I)
    assert [each for each in named if "." not in each] == []
    minted = [each for each in named if each.lower().startswith("steps.read-token.")]
    assert minted == ["steps.read-token.outputs.token"]


@both_workflows
def test_the_mint_asks_for_reading_contents_alone_and_keeps_the_revocation(name: str) -> None:
    """A mint without a `permission-` input gets every permission of the installation, one
    without `owner` reads the caller's own repository alone, and one with `skip-token-revoke`
    leaves the token after the job, by the README of the action."""
    block = steps(name)[MINT]
    assert re.search(rf"^        uses: {ACTION}@[0-9a-f]{{40}} # v[0-9.]+$", block, re.M)
    given = mapping(block, "with", 8)
    assert set(given) == {"client-id", "private-key", "owner", "permission-contents"}
    assert given["permission-contents"] == "read"
    assert given["owner"] == "${{ github.repository_owner }}"
    assert (WORKFLOWS / name).read_text().count(f"uses: {ACTION}@") == 1


@both_workflows
def test_no_variable_but_the_steps_inputs_reaches_the_mint(name: str) -> None:
    """The action takes a permission from every variable of its process that begins with
    `INPUT_PERMISSION-`, by its source at the pinned commit. The step has its inputs and no `env:`,
    the file has none at its top, and the one of the job names no such variable. Nor does any other
    line of the file, and neither it nor the script writes a variable for a later step."""
    text = (WORKFLOWS / name).read_text()
    block = steps(name)[MINT]
    assert keys(block, 8) == ["id", "if", "uses", "with"]
    assert keys(block, 10) == ["client-id", "private-key", "owner", "permission-contents"]
    assert "env" not in keys(text, 0)
    environment = re.search(r"^    env:\n((?:(?: {6}.*)?\n)+)", job(name), re.M)
    assert environment is not None
    assert keys(environment.group(1), 6) == ["MINT_READ_TOKEN"]
    assert re.search(r"\bINPUT_", text, re.I) is None
    assert "GITHUB_ENV" not in text + SCRIPT.read_text()


def test_both_workflows_mint_alike_and_right_before_they_prepare() -> None:
    """The same step but for its condition, and the same value that decides it, so the token
    lives no longer than the reads need before the job ends."""
    blocks, decided = [], []
    for name, (_job, prepare) in JOBS.items():
        names = list(steps(name))
        assert names.index(prepare) == names.index(MINT) + 1
        blocks.append(re.sub(r"^        if: .*\n", "", steps(name)[MINT], flags=re.M))
        decided.append(mapping(job(name), "env", 4))
        assert condition(steps(name)[MINT]).endswith("env.MINT_READ_TOKEN == 'true'")
    assert blocks[0] == blocks[1]
    assert decided[0] == decided[1]
    assert list(decided[0]) == ["MINT_READ_TOKEN"]
