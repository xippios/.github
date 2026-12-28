"""The spelling check (C79, coordinate-core 0.5.1 step 4, .github#18): `spelling.yml` runs a pinned
codespell with its en-GB_to_en-US dictionary over the paths its caller names, wherever C79 reaches:
hidden directories, possessives and identifiers included. This repository's `ci` calls it over the
README, `.github`, `scripts`, `docs`, the changelog with its fragments and five configuration
files at the root (.github#221), and the README's command for a clone checks the same
(.github#248). The tests run the workflow's own step, with `uvx` replaced by the codespell of the
test environment, which must be the version the workflow pins, over checkouts shaped by hand."""

import os
import re
import shlex
import stat
import subprocess
import sys
from pathlib import Path

import codespell_lib
import pytest

ROOT = Path(__file__).resolve().parents[2]
WORKFLOWS = ROOT / ".github" / "workflows"
SPELLING = (WORKFLOWS / "spelling.yml").read_text()
CI = (WORKFLOWS / "ci.yml").read_text()
# Each path that the job `spelling` of ci.yml names, with a file that a test plants there. The job
# does not name `package-lock.json`, which npm writes.
CI_PATHS = {
    "README.md": "README.md",
    ".github": ".github/workflows/ci.yml",
    "scripts": "scripts/names.py",
    "docs": "docs/adr/0001-one-stack.md",
    "CHANGELOG.md": "CHANGELOG.md",
    "changelog": "changelog/README.md",
    "tsconfig.json": "tsconfig.json",
    "prettier.config.js": "prettier.config.js",
    "eslint.config.js": "eslint.config.js",
    "package.json": "package.json",
    "ruff.toml": "ruff.toml",
}

# The British spellings the tests plant; the inline ignores keep this file out of the check.
ORG_GB = "organisation"  # codespell:ignore
ORGS_GB = "organisations"  # codespell:ignore
LABELED_GB = "labelled"  # codespell:ignore
BEHAVIOR_GB = "behaviour"  # codespell:ignore

UVX = """\
#!/bin/sh
# uvx as the workflow calls it: --no-config, then the pinned codespell.
[ "$1" = "--no-config" ] || { echo "uvx: --no-config missing" >&2; exit 90; }
[ "$2" = "codespell@$CODESPELL_VERSION" ] || { echo "uvx: unpinned $2" >&2; exit 91; }
shift 2
exec "$PYTHON" -m codespell_lib "$@"
"""


def step(name: str) -> str:
    """The `run:` script of the step `name` of spelling.yml."""
    block = SPELLING.split(f"- name: {name}\n", 1)[1]
    lines = block.split("        run: |\n", 1)[1].splitlines()
    script = []
    for line in lines:
        if line.strip() and not line.startswith("          "):
            break
        script.append(line[10:])
    return "\n".join(script) + "\n"


def check(tmp_path: Path, paths: str, ignore_words: str = "cancelled") -> tuple[int, str]:
    """Run the codespell step in the checkout at `tmp_path/caller`: exit code and output."""
    workspace = tmp_path / "caller"
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir(exist_ok=True)
    uvx = bin_dir / "uvx"
    uvx.write_text(UVX)
    uvx.chmod(uvx.stat().st_mode | stat.S_IXUSR)
    runner_temp = tmp_path / "runner-temp"
    runner_temp.mkdir(exist_ok=True)
    env = {
        "PATH": f"{bin_dir}{os.pathsep}{os.environ['PATH']}",
        "PYTHON": sys.executable,
        "CODESPELL_VERSION": codespell_lib.__version__,
        "PATHS": paths,
        "IGNORE_WORDS": ignore_words,
        "RUNNER_TEMP": str(runner_temp),
        "GITHUB_WORKSPACE": str(workspace),
    }
    done = subprocess.run(
        ["bash", "-e", "-o", "pipefail", "-c", step("codespell")],
        cwd=workspace,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    return done.returncode, done.stdout + done.stderr


@pytest.fixture
def caller(tmp_path: Path) -> Path:
    """A caller's checkout: a hidden .claude, rules and code, all in American English."""
    repo = tmp_path / "caller"
    (repo / ".claude" / "commands").mkdir(parents=True)
    (repo / ".claude" / "commands" / "adopt.md").write_text("A labeled issue.\n")
    (repo / "rules").mkdir()
    (repo / "rules" / "workspace.md").write_text("- G4 the organization's settings.\n")
    (repo / "src").mkdir()
    (repo / "src" / "gate.py").write_text(
        "def test_the_organizations_behavior():\n"
        "    organizationName = 1\n"
        "    return '${{ !cancelled() }}', organizationName\n"
    )
    return repo


def test_spelling_runs_as_a_called_job_only() -> None:
    triggers = SPELLING.split("\non:\n", 1)[1].split("\npermissions:", 1)[0]
    assert "workflow_call:" in triggers
    assert "pull_request" not in triggers
    assert "\npermissions:\n  contents: read\n" in SPELLING


def test_the_inputs_reach_the_script_through_its_environment() -> None:
    for line in SPELLING.splitlines():
        if "${{ inputs." in line:
            assert re.match(r"^ +[A-Z_]+: \$\{\{ inputs\.[a-z-]+ \}\}$", line), line


def test_actions_are_pinned_to_commits_and_the_checkout_keeps_no_token() -> None:
    steps = "\n".join(line for line in SPELLING.splitlines() if not line.startswith("#"))
    uses = re.findall(r"uses: (\S+)( # v[\d.]+)?", steps)
    assert uses
    for ref, version in uses:
        assert re.fullmatch(r"[\w./-]+@[0-9a-f]{40}", ref), ref
        assert version, ref
    assert "persist-credentials: false" in SPELLING


def test_the_workflow_pins_the_codespell_of_the_tests() -> None:
    assert f"codespell@{codespell_lib.__version__} " in SPELLING


def test_american_spelling_and_githubs_cancelled_pass(tmp_path: Path, caller: Path) -> None:
    code, out = check(tmp_path, ".claude rules src")
    assert code == 0, out


@pytest.mark.parametrize(
    ("path", "text", "word"),
    [
        ("rules/workspace.md", f"- G4 the {ORG_GB}.\n", ORG_GB),
        ("rules/workspace.md", f"- G4 the {ORG_GB}'s settings.\n", ORG_GB),
        (".claude/commands/adopt.md", f"A {LABELED_GB} issue.\n", LABELED_GB),
        ("src/gate.py", f"def test_the_{ORGS_GB}():\n    pass\n", ORGS_GB),
        ("src/gate.py", f"{ORG_GB}Name = 1\n", ORG_GB),
        ("src/gate.py", f"# Cancelled by the human's {BEHAVIOR_GB}.\n", BEHAVIOR_GB),
    ],
)
def test_british_spelling_fails_wherever_c79_reaches(
    tmp_path: Path, caller: Path, path: str, text: str, word: str
) -> None:
    (caller / path).write_text(text)
    code, out = check(tmp_path, ".claude rules src")
    assert code != 0, out
    assert f"{path}:" in out
    assert f"{word} ==> " in out


def test_the_callers_codespell_config_is_not_read(tmp_path: Path, caller: Path) -> None:
    rc = f"[codespell]\nskip = *\nignore-words-list = {BEHAVIOR_GB}\n"
    (caller / ".codespellrc").write_text(rc)
    (caller / "setup.cfg").write_text("[codespell]\nskip = *\n")
    (caller / "pyproject.toml").write_text('[tool.codespell]\nskip = "*"\n')
    (caller / "rules" / "workspace.md").write_text(f"The {BEHAVIOR_GB}.\n")
    code, out = check(tmp_path, ".claude rules src")
    assert code != 0, out
    assert f"{BEHAVIOR_GB} ==> " in out


def test_ignore_words_come_from_the_caller(tmp_path: Path, caller: Path) -> None:
    (caller / "rules" / "workspace.md").write_text(f"The {BEHAVIOR_GB}.\n")
    code, out = check(tmp_path, ".claude rules src", ignore_words=f"cancelled,{BEHAVIOR_GB}")
    assert code == 0, out


def test_a_path_that_does_not_exist_fails(tmp_path: Path, caller: Path) -> None:
    code, out = check(tmp_path, "rules docs CLAUDE.md")
    assert code != 0, out
    assert "docs does not exist" in out
    assert "CLAUDE.md does not exist" in out


def test_paths_one_per_line_are_all_checked(tmp_path: Path, caller: Path) -> None:
    (caller / "docs").mkdir()
    (caller / "docs" / "plan.md").write_text(f"The {BEHAVIOR_GB}.\n")
    code, out = check(tmp_path, "rules\ndocs\n")
    assert code != 0, out
    assert f"docs/plan.md:1: {BEHAVIOR_GB} ==> " in out


def test_an_absolute_path_fails_as_missing(tmp_path: Path, caller: Path) -> None:
    code, out = check(tmp_path, f"rules {caller / 'rules'}")
    assert code != 0, out
    assert f"{caller / 'rules'} does not exist" in out


def test_no_path_fails(tmp_path: Path, caller: Path) -> None:
    code, out = check(tmp_path, "  ")
    assert code != 0, out
    assert "names no path" in out


def ci_paths() -> str:
    """The input `paths` that the job `spelling` of ci.yml hands over."""
    job = CI.split("\n  spelling:\n", 1)[1].split("\n  ci:\n", 1)[0]
    assert "uses: ./.github/workflows/spelling.yml" in job
    [paths] = re.findall(r"^ +paths: (.+)$", job, re.M)
    return paths


def test_ci_calls_the_spelling_check_over_this_repository() -> None:
    assert ci_paths().split() == list(CI_PATHS)
    for path in CI_PATHS:
        assert (ROOT / path).exists(), path


@pytest.mark.parametrize("path", CI_PATHS.values())
def test_a_british_spelling_fails_the_job_of_ci_in_each_of_its_paths(
    tmp_path: Path, path: str
) -> None:
    """The workflow's step over the paths that ci.yml names, in a checkout that holds a file under
    each: it passes while all are American and fails on the one file that is not (.github#221)."""
    checkout = tmp_path / "caller"
    for name in CI_PATHS.values():
        (checkout / name).parent.mkdir(parents=True, exist_ok=True)
        (checkout / name).write_text("The behavior.\n")
    code, out = check(tmp_path, ci_paths())
    assert code == 0, out
    (checkout / path).write_text(f"The {BEHAVIOR_GB}.\n")
    code, out = check(tmp_path, ci_paths())
    assert code != 0, out
    assert f"{path}:1: {BEHAVIOR_GB} ==> " in out


def test_the_readme_names_each_path_of_the_job_of_ci() -> None:
    readme = (ROOT / "README.md").read_text()
    entry = readme.split("\n- **`.github/workflows/ci.yml`**", 1)[1]
    entry = entry.split("\n- **`.github/workflows/", 1)[0]
    for path in CI_PATHS:
        assert f"`{path}`" in entry, path


def codespell_call(text: str) -> tuple[list[str], list[str]]:
    """The one call of codespell in ``text`` as a shell reads its words: the command with its flags,
    and after `--` what it checks."""
    [call] = re.findall(r"^ *(uvx .*\bcodespell@.+)$", text.replace("\\\n", " "), re.M)
    words = shlex.split(call)
    end = words.index("--")
    return words[:end], words[end + 1 :]


def test_the_readmes_local_command_is_the_call_of_the_workflow_over_the_paths_of_ci() -> None:
    """`ci.yml` hands no words of its own, so `spelling.yml` lets its default pass
    (.github#248)."""
    readme = (ROOT / "README.md").read_text()
    section = readme.split("\n## Running the checks locally\n", 1)[1].split("\n## ", 1)[0]
    [block] = re.findall(r"^```sh\n(.*?)^```$", section, re.M | re.S)
    flags, paths = codespell_call(block)
    called, _targets = codespell_call(SPELLING)
    assert "ignore-words:" not in CI
    [passed] = re.findall(r"^ +default: (.+)$", SPELLING, re.M)
    assert flags == [passed if word == "$IGNORE_WORDS" else word for word in called]
    assert paths == ci_paths().split()


def test_the_required_ci_fails_when_the_spelling_check_did_not_pass() -> None:
    job = CI.split("\n  ci:\n", 1)[1]
    assert "needs: spelling" in job
    assert "if: ${{ !cancelled() }}" in job
    assert "needs.spelling.result" in job
    assert f"--with codespell=={codespell_lib.__version__}" in job


def test_the_readme_shows_the_caller() -> None:
    readme = (ROOT / "README.md").read_text()
    assert "uses: xippios/.github/.github/workflows/spelling.yml@main" in readme
