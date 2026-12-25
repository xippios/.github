"""The stack's shared files are the npm package `@xippios/config` of this repository, which a
repository installs by its tag (step 2 of .github 0.7.0, #218, ADR-0002).

`package.json` ships three files, the base `tsconfig.json` and the configurations of Prettier and
ESLint, and runs nothing at an install. The three hold what serves every repository alike and leave
out what a repository's runtime or bundler sets.

A sample project then takes the package as a repository does. Its configuration is the code blocks
of the README's section on the shared files, read from there, but its `package.json` names the tag
of a throwaway clone of this checkout, since a test tags nothing on GitHub, and the tools at the
versions of this repository's `package-lock.json`. Its sources and the faults that the tools have to
name are written by hand below. The sample runs on the runner's Node and npm, takes the tools from
the npm registry, and is skipped only where Node or npm is missing."""

import json
import math
import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
README = (ROOT / "README.md").read_text()
SHARED = ("tsconfig.json", "prettier.config.js", "eslint.config.js")
PACKAGE = "@xippios/config"
# What a repository's runtime or bundler sets, which the base `tsconfig.json` leaves to it.
RUNTIME_OPTIONS = {"target", "lib", "types", "jsx", "module", "moduleResolution", "noEmit"}
# The spec whose user name `git` keeps npm's lock on HTTPS: npm writes `git+ssh://` for a repository
# on GitHub where the spec names no user.
SPEC = re.compile(r"git\+https://git@github\.com/xippios/\.github\.git#v\d+\.\d+\.\d+")
# A line of 81 to 100 characters, which Prettier's own default of 80 would break.
GOOD = """\
export function first(names: readonly string[], otherwise: string, separator = ", "): string {
  return names[0] ?? otherwise + separator;
}

export async function later(): Promise<string> {
  return Promise.resolve(first([], "none"));
}
"""


def manifest() -> dict:
    return json.loads((ROOT / "package.json").read_text())


def lock() -> dict:
    return json.loads((ROOT / "package-lock.json").read_text())


def spans(spec: str) -> list[tuple[tuple[float, ...], tuple[float, ...]]]:
    """The versions that a range of npm admits, each span from its first version up to the first one
    that is out. It reads the forms that the lock holds, `^1.2.3`, `>=1.2.3` and `<1.2.3`, joined by
    a space or by `||`, and fails on another."""
    found = []
    for part in spec.split("||"):
        low, high = (0.0,), (math.inf,)
        for comparator in part.split():
            read = re.fullmatch(r"(\^|>=|<)([1-9]\d*)\.(\d+)\.(\d+)", comparator)
            assert read, f"{comparator} of {spec} has a form that this test does not read"
            version = tuple(float(number) for number in read.groups()[1:])
            if read[1] == "<":
                high = version
            else:
                low = version
            if read[1] == "^":
                high = (version[0] + 1,)
        found.append((low, high))
    return found


def section() -> str:
    """The README's section on the shared files, without its heading."""
    return README.split("\n## The shared files\n", 1)[1].split("\n## ", 1)[0]


def blocks() -> dict[str, str]:
    """The code blocks of the README's section by the file they stand for, the last code span of
    the paragraph before each."""
    found = re.findall(r"([^\n]+(?:\n[^\n]+)*)\n\n```\w+\n(.*?\n)```\n", section(), re.S)
    return {re.findall(r"`([^`]+)`", " ".join(lead.split()))[-1]: text for lead, text in found}


def run(*args: str, cwd: Path) -> subprocess.CompletedProcess[str]:
    """One command, with no git or npm configuration of the user: a git identity for the throwaway
    clone, and npm quiet and running no install script of any package."""
    env = {
        **os.environ,
        "GIT_CONFIG_GLOBAL": os.devnull,
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_AUTHOR_NAME": "test",
        "GIT_AUTHOR_EMAIL": "test@example.invalid",
        "GIT_COMMITTER_NAME": "test",
        "GIT_COMMITTER_EMAIL": "test@example.invalid",
        "NPM_CONFIG_USERCONFIG": os.devnull,
        "NPM_CONFIG_IGNORE_SCRIPTS": "true",
        "NPM_CONFIG_AUDIT": "false",
        "NPM_CONFIG_FUND": "false",
        "NPM_CONFIG_UPDATE_NOTIFIER": "false",
    }
    return subprocess.run(
        args, cwd=cwd, env=env, capture_output=True, text=True, check=False, timeout=600
    )


def done(*args: str, cwd: Path) -> str:
    """The output of a command that has to pass."""
    ended = run(*args, cwd=cwd)
    assert ended.returncode == 0, f"{args}\n{ended.stdout}{ended.stderr}"
    return ended.stdout


# --- the manifest and the files ----------------------------------------------------------------


def test_the_manifest_names_a_private_package_that_runs_nothing_at_an_install() -> None:
    """The version is a release's form and no fixed value, since each release sets it. No Node or
    npm is named, so no version of them refuses the install, and no script stands in the manifest,
    so npm runs none."""
    package = manifest()
    assert package["name"] == PACKAGE
    assert package["private"] is True
    assert re.fullmatch(r"\d+\.\d+\.\d+", package["version"])
    assert not {"scripts", "engines", "devEngines"} & set(package)


def test_the_package_ships_and_exports_the_three_files_alone() -> None:
    package = manifest()
    assert sorted(package["files"]) == sorted(SHARED)
    assert package["exports"] == {f"./{name}": f"./{name}" for name in SHARED}
    for name in SHARED:
        assert (ROOT / name).is_file(), name


def test_eslint_is_a_peer_and_what_its_configuration_adds_is_a_dependency() -> None:
    """ESLint's own rule for a shared configuration. Each package that a shared file imports is
    named, and the peers are the three tools that read the files."""
    package = manifest()
    dependencies, peers = package["dependencies"], package["peerDependencies"]
    assert set(peers) == {"eslint", "prettier", "typescript"}
    assert not set(dependencies) & set(peers)
    imported = set()
    for name in ("prettier.config.js", "eslint.config.js"):
        for source in re.findall(r'^import .+ from "([^"]+)";$', (ROOT / name).read_text(), re.M):
            parts = source.split("/")
            imported.add("/".join(parts[: 2 if source.startswith("@") else 1]))
    assert imported - set(peers) == set(dependencies)


def test_the_lock_is_the_manifests_and_takes_every_package_from_the_registry() -> None:
    """The root entry repeats the manifest's dependencies, so a manifest changed alone fails here.
    Its version is left out: the release sets the manifest's."""
    root = lock()["packages"][""]
    package = manifest()
    for key in ("name", "dependencies", "peerDependencies"):
        assert root[key] == package[key], key
    resolved = {entry["resolved"] for path, entry in lock()["packages"].items() if path}
    assert resolved
    assert all(url.startswith("https://registry.npmjs.org/") for url in resolved)


def test_no_peer_range_admits_a_version_that_a_package_of_the_lock_refuses() -> None:
    """A repository then reads from this package itself which tools it takes. An update of the lock
    that narrows a tool's range fails here until the manifest follows."""
    refused = [
        f"{tool} {mine}, {path} takes {entry['peerDependencies'][tool]}"
        for tool, mine in manifest()["peerDependencies"].items()
        for path, entry in lock()["packages"].items()
        if path and tool in entry.get("peerDependencies", {})
        for low, high in spans(mine)
        if not any(
            first <= low and high <= out for first, out in spans(entry["peerDependencies"][tool])
        )
    ]
    assert refused == []


def test_the_base_tsconfig_sets_the_strictness_and_leaves_the_runtime_out() -> None:
    """A path of a base file is read from the package's folder, so it names none."""
    base = json.loads((ROOT / "tsconfig.json").read_text())
    assert set(base) == {"compilerOptions"}
    options = base["compilerOptions"]
    assert options["strict"] is True
    assert options["noUncheckedIndexedAccess"] is True
    assert not RUNTIME_OPTIONS & set(options)


def test_npm_installs_leave_nothing_to_commit() -> None:
    assert "node_modules/" in (ROOT / ".gitignore").read_text().splitlines()


# --- the README --------------------------------------------------------------------------------


def test_the_readme_says_what_each_file_sets_and_how_a_repository_takes_the_package() -> None:
    text = section()
    for name in SHARED:
        assert re.search(rf"^- \*\*`{re.escape(name)}`\*\* ", text, re.M), name
    assert f"`{PACKAGE}`" in text
    assert "ADR-0002" in text
    taken = {"package.json", ".npmrc", "tsconfig.json", ".prettierrc.json", "eslint.config.js"}
    assert set(blocks()) == taken


def test_the_readme_names_the_manifests_range_of_typescript() -> None:
    assert f"`{manifest()['peerDependencies']['typescript']}`" in section()


def test_the_readmes_spec_keeps_the_lock_on_https() -> None:
    assert SPEC.fullmatch(json.loads(blocks()["package.json"])["devDependencies"][PACKAGE])


# --- a sample project that installs the package from a tag ---------------------------------------


@pytest.fixture(scope="module")
def npm() -> None:
    """The runner's Node and npm, without which a test that asks for them is skipped."""
    if not (shutil.which("node") and shutil.which("npm")):
        pytest.skip("the runner has no Node or no npm")


def release(checkout: Path, clone: Path) -> str:
    """Makes `clone` of `checkout`, with the package's files as they stand here, tagged as a
    release is, and returns the commit that the tag names. The clone takes no tag of the checkout,
    which carries the version's own from the release on."""
    done("git", "clone", "--quiet", "--no-tags", str(checkout), str(clone), cwd=clone.parent)
    for name in ("package.json", "package-lock.json", "README.md", *SHARED):
        shutil.copy(ROOT / name, clone / name)
    done("git", "add", "--all", cwd=clone)
    done("git", "commit", "--quiet", "--allow-empty", "-m", "a release", cwd=clone)
    done("git", "tag", f"v{manifest()['version']}", cwd=clone)
    return done("git", "rev-parse", "HEAD", cwd=clone).strip()


@pytest.fixture(scope="module")
def tagged(npm: None, tmp_path_factory: pytest.TempPathFactory) -> tuple[Path, str]:
    """A throwaway clone of this checkout that carries a release, and the release's commit."""
    clone = tmp_path_factory.mktemp("package") / "clone"
    return clone, release(ROOT, clone)


@pytest.fixture(scope="module")
def sample(tagged: tuple[Path, str], tmp_path_factory: pytest.TempPathFactory) -> Path:
    """A project that takes the package by the README's lines, installed as `npm ci` installs it
    from the lock that `npm install` wrote."""
    clone, _commit = tagged
    project = tmp_path_factory.mktemp("sample")
    lines = blocks()
    package = {"name": "sample", "private": True, "type": "module"}
    package |= json.loads(lines.pop("package.json"))
    package["devDependencies"][PACKAGE] = f"git+{clone.as_uri()}#v{manifest()['version']}"
    versions = lock()["packages"]
    for name in manifest()["peerDependencies"]:
        package["devDependencies"][name] = versions[f"node_modules/{name}"]["version"]
    package["overrides"] = {
        name: versions[f"node_modules/{name}"]["version"] for name in manifest()["dependencies"]
    }
    (project / "package.json").write_text(json.dumps(package, indent=2) + "\n")
    for name, text in lines.items():
        (project / name).write_text(text)
    (project / "src").mkdir()
    (project / "src" / "good.ts").write_text(GOOD)
    (project / "src" / "plain.js").write_text("export const names = [];\n")
    cache = f"--cache={project.parent / 'npm-cache'}"
    done("npm", "install", "--package-lock-only", cache, cwd=project)
    done("npm", "ci", cache, cwd=project)
    return project


def tool(sample: Path, name: str, *args: str) -> subprocess.CompletedProcess[str]:
    return run(str(sample / "node_modules" / ".bin" / name), *args, cwd=sample)


def with_fault(sample: Path, source: str, text: str, name: str, *args: str) -> str:
    """The output of a tool on the sample with one more file, which it has to refuse. The file is
    gone after it."""
    path = sample / "src" / source
    path.write_text(text)
    try:
        ended = tool(sample, name, *args)
    finally:
        path.unlink()
    out = ended.stdout + ended.stderr
    assert ended.returncode != 0, out
    assert f"src/{source}" in out, out
    assert not re.search(r"src/(good|plain)\.", out), out
    return out


def test_a_checkout_that_carries_the_versions_tag_still_gives_a_release(tmp_path: Path) -> None:
    """Every clone carries it from the release on, until the next one sets another version (finding
    2 of the review of #228). The clone's tag names its own commit, not the checkout's."""
    tag = f"v{manifest()['version']}"
    checkout, clone = tmp_path / "checkout", tmp_path / "clone"
    done("git", "clone", "--quiet", str(ROOT), str(checkout), cwd=tmp_path)
    done("git", "tag", "--force", tag, cwd=checkout)
    commit = release(checkout, clone)
    assert done("git", "tag", "--list", "--format=%(refname:short) %(objectname)", cwd=clone) == (
        f"{tag} {commit}\n"
    )


@pytest.mark.usefixtures("npm")
def test_an_install_runs_no_script(tmp_path: Path) -> None:
    """The lock fixes the tools of the sample and not the packages below them, so a script could
    arrive with a release that no commit here names (finding 3 of the review of #228). The project's
    own script stands for such a one, since one setting of npm holds both."""
    script = "node -e \"require('fs').writeFileSync('ran', '')\""
    package = {"name": "scripted", "private": True, "scripts": {"postinstall": script}}
    (tmp_path / "package.json").write_text(json.dumps(package))
    done("npm", "install", f"--cache={tmp_path / 'npm-cache'}", cwd=tmp_path)
    assert not (tmp_path / "ran").exists()


def test_the_tag_installs_the_three_files_and_no_other_of_the_repository(
    tagged: tuple[Path, str], sample: Path
) -> None:
    """npm packs the manifest and the README of every package. The sample's lock names the commit
    of the tag."""
    installed = sample / "node_modules" / PACKAGE
    found = {str(path.relative_to(installed)) for path in installed.rglob("*") if path.is_file()}
    assert found == {"package.json", "README.md", *SHARED}
    entry = json.loads((sample / "package-lock.json").read_text())["packages"][
        f"node_modules/{PACKAGE}"
    ]
    assert entry["resolved"].endswith(f"#{tagged[1]}")


def test_the_sample_type_checks_formats_and_lints(sample: Path) -> None:
    for name, args in (("tsc", ()), ("prettier", ("--check", ".")), ("eslint", (".",))):
        ended = tool(sample, name, *args)
        assert ended.returncode == 0, f"{name}\n{ended.stdout}{ended.stderr}"


def test_typescript_names_an_index_that_may_be_missing(sample: Path) -> None:
    """`noUncheckedIndexedAccess` is no part of `strict`, so the base file alone brings it."""
    text = "export const head = (names: string[]): string => names[0];\n"
    assert "TS2322" in with_fault(sample, "fault.ts", text, "tsc")


def test_prettier_names_what_its_own_default_breaks_and_the_shared_width_does_not(
    sample: Path,
) -> None:
    """The signature fits in 100 characters and not in 80, so Prettier's default takes this text as
    it stands."""
    text = (
        "export function second(\n"
        "  names: readonly string[],\n"
        "  otherwise: string,\n"
        "  separator: string,\n"
        "): string {\n"
        "  return names[1] ?? otherwise + separator;\n"
        "}\n"
    )
    with_fault(sample, "fault.ts", text, "prettier", "--check", ".")


def test_eslint_names_a_fault_by_types_and_one_in_javascript(sample: Path) -> None:
    text = 'import { later } from "./good.js";\n\nlater();\n'
    out = with_fault(sample, "fault.ts", text, "eslint", ".")
    assert "@typescript-eslint/no-floating-promises" in out
    out = with_fault(sample, "fault.js", "missing();\n", "eslint", ".")
    assert "no-undef" in out


def test_the_shared_files_follow_their_own_format(sample: Path) -> None:
    config = str(sample / ".prettierrc.json")
    files = [str(ROOT / name) for name in ("package.json", *SHARED)]
    ended = tool(sample, "prettier", "--config", config, "--check", *files)
    assert ended.returncode == 0, ended.stdout + ended.stderr
