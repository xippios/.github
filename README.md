# xippios/.github

The organization's `.github` repository: its defaults, the issue forms under
`.github/ISSUE_TEMPLATE/` and the pull request template of every repository, the shared
configuration of TypeScript, Prettier and ESLint as an npm package, the reusable
workflows that a repository calls as jobs, and the records of its design decisions under
`docs/adr/`. The coordinate workspaces call
`spelling.yml`, the spelling check (C79), from coordinate-core 0.5.1, and
`conventions.yml`, the conventions review by mode on each repository's own documents, from
coordinate-core 0.6.4 (C57 as amended by coordinate-core#364, .github#32); `adr-index.yml`
checks a repository's index of its decision records. The conventions
review keeps its place beside the reviewer for good (C57).

Names: created as `xippios/.github`, renamed `xippios/sdk-gates` on 2026-10-27 and back to
`.github` on 2026-10-30 for the coordinate workspaces (coordinate-core plan §11.2); the
clone in the coordinate root is `defaults`. GitHub redirected the old name until 2026-11-03,
so `conventions.yml` checks the repository out by its name, `xippios/.github` (gap
.github#16), into the directory still named `.sdk-gates`.

## Documents

- .github: [docs/adr.md](https://github.com/xippios/.github/blob/main/docs/adr.md) — the index of the decision records under `docs/adr/`, written by `scripts/adr_index.py`.

## The forms

The issue forms under `.github/ISSUE_TEMPLATE/` and `.github/pull_request_template.md` are
written by the coordinate workspace's tool from `docs/style/issues.md` and `pulls.md` of a
coordinate-core release, from 0.6.4 on (C73, C74), and arrive in one of two ways. The
adoption run writes them from the release it adopts, and they arrive as that run's pull request.
`coordinate worktree add` in this repository's panel writes them into the new worktree from the
style of the release that the root carries, wherever a form differs from it below its header,
and they arrive as the pull request of that worktree's branch, as the question's form did with
https://github.com/xippios/.github/pull/174. A form has one field per section of
its template, in the same order and with the same names. It carries its issue type and no title
prefix, and it has no field for who filed, since the account and the `by:` label say that (C62).
Each file's header names the release it was written from: a form changes in the core's style and
its next release, never here. The generator this repository kept until then left with
https://github.com/xippios/.github/issues/33. `config.yml` stays by hand.

## The shared files

Three files at the root, beside `ruff.toml`, hold the shared configuration of the organization's
stack (ADR-0001). They are the npm package `@xippios/config`, which a repository installs by a tag
of this repository and from no registry (ADR-0002).

- **`tsconfig.json`** sets the strictness of the type check. It turns on `strict`,
  `noUncheckedIndexedAccess`, `noImplicitOverride` and `noFallthroughCasesInSwitch`, and with
  `erasableSyntaxOnly`, `verbatimModuleSyntax` and `isolatedModules` a tool can strip the types of
  each file by itself. `skipLibCheck` leaves the declaration files of the dependencies unchecked.
- **`prettier.config.js`** sets lines of 100 characters and keeps Prettier's own defaults for the
  rest.
- **`eslint.config.js`** sets ESLint's recommended rules and typescript-eslint's strict,
  type-checked ones, which read the `tsconfig.json` nearest to a file. The files `.js`, `.cjs` and
  `.mjs` are linted without types. Rules for Vue's single-file components wait in
  https://github.com/xippios/.github/issues/216.

They hold what serves every repository alike. What its runtime or its bundler sets stays in a
repository's own files: the module system, the resolution, the target, the libraries, the types
and whether TypeScript emits, and for ESLint the globals and the ignored paths.

### How a repository takes them

A repository lists the package by the tag of a release, beside the versions of ESLint, Prettier and
TypeScript that it uses. The package's `peerDependencies` name the versions that read its files,
and npm checks them at the install. The package takes TypeScript `>=5.8.0 <6.1.0`, whose upper bound
is typescript-eslint's, and npm refuses to install it beside another by the error `ERESOLVE`.

`v0.7.0` is the first tag with the package. The lines in the repository's `package.json`:

```json
{
  "devDependencies": {
    "@xippios/config": "git+https://git@github.com/xippios/.github.git#v0.7.0"
  }
}
```

The `git@` before the host keeps npm's lock on HTTPS: `package-lock.json` then holds this URL with
the commit of the tag. Without it npm writes `git+ssh://` for a repository on GitHub. From this
lock `npm ci` installs with no SSH key and no token.

From version 12 on, npm refuses a dependency from git by default. The line below allows the ones
that the repository's own `package.json` lists, and npm 10 and 11 install with it too. It stands in
the repository's `.npmrc`:

```ini
allow-git=root
```

The repository's three files then point to the package, each with what the repository sets itself.
The options below are an example of a project that Node runs. Its `tsconfig.json`:

```json
{
  "extends": "@xippios/config/tsconfig.json",
  "compilerOptions": {
    "target": "es2023",
    "lib": ["es2023"],
    "module": "nodenext",
    "types": [],
    "noEmit": true
  },
  "include": ["src"]
}
```

Prettier's configuration is the name of the shared one, as the whole file `.prettierrc.json`:

```json
"@xippios/config/prettier.config.js"
```

ESLint's configuration names the repository's folder, since typescript-eslint would else take the
package's folder for it. The whole file `eslint.config.js`:

```js
import shared from "@xippios/config/eslint.config.js";
import { defineConfig } from "eslint/config";

export default defineConfig(shared, {
  languageOptions: {
    parserOptions: {
      tsconfigRootDir: import.meta.dirname,
    },
  },
});
```

## The workflows

- **`.github/workflows/spelling.yml`** checks that the files its caller names are spelled in
  American English, check `spelling / spelling`. It runs on a pull request's opening, push and
  reopening, as its trigger file starts it. The calling file hands over the input `paths`, the
  files and directories to check, separated by spaces or newlines, the optional input
  `ignore-words`, and no secret. Permissions: `contents: read`. The variable
  `WORKFLOW_SPELLING` switches it (the switch, under the wiring below).

  It runs codespell, pinned to 2.4.3, with its built-in `en-GB_to_en-US` dictionary only, so a
  British spelling fails it and a typo does not (the typo dictionaries flag identifiers). Three
  flags widen codespell's defaults to what C79 covers: `--regex` splits words at every non-letter
  and at a camelCase hump, so a possessive, a snake_case and a camelCase name are checked by their
  parts; `--check-hidden` checks `.claude` and `.github`, which codespell skips even when named;
  `--skip .git` keeps a caller that names `.` out of the repository's objects. The caller's
  trigger file `spelling.yml` alone decides what is checked, as a `gates.yml` does in a
  repository that has not taken the trigger files: codespell runs from the runner's temporary
  directory, so no `.codespellrc`, `setup.cfg` or `pyproject.toml` of the checkout is read, and uv
  runs with `--no-config`. `ignore-words` defaults to `cancelled`,
  GitHub's spelling of a run's conclusion and of `cancelled()`. A named path that does not exist
  fails the check, since codespell passes it in silence; a path is read under the caller's
  checkout, so an absolute path does not exist there. The job times out after 5 minutes. The job
  of a root's trigger file `spelling.yml`, the whole file under the wiring below:

  ```yaml
  spelling:
    uses: xippios/.github/.github/workflows/spelling.yml@main
    with:
      paths: rules docs/style docs/adr docs/adr.md docs/adr.json docs/reports README.md CLAUDE.md .claude workspace.toml labels.yml
  ```

  A line that must keep a British word, such as a compatibility read of an old key, carries
  codespell's inline `codespell:ignore` comment.
- **`.github/workflows/conventions.yml`**, the conventions review, judges a pull request
  against its repository's own documents, check `conventions / conventions`, after its gate
  tells whether the review runs, check `conventions / gate`. In sdk-core and sdk-template it
  also refuses a real source's name in what binds, check `conventions / names` (the names,
  below). It runs on a pull
  request's opening, push, reopening and edit, and on no other event of its caller (the events,
  below). The calling file hands over the secrets `ANTHROPIC_API_KEY`, `DOCUMENTS_READ_TOKEN`,
  `DOCUMENTS_READ_APP_CLIENT_ID` and `DOCUMENTS_READ_APP_PRIVATE_KEY`, all optional, by name, and
  no input. Permissions: `contents: read`, `pull-requests: write`, `checks: read`. The variable
  `WORKFLOW_CONVENTIONS` switches it (the switch, under the wiring below).

  Beside it, the reviewer judges a pull request against the plan of its package. The review runs
  `scripts/conventions.py`, which has `claude-opus-5-6`, at effort `xhigh`
  (https://github.com/xippios/.github/issues/211,
  https://github.com/xippios/.github/issues/93), review the pull request on the Messages API
  (the SDK `anthropic`, pinned to 2.3.0), each turn streamed with `max_tokens` 64,000, since
  thinking counts against it. The verdict, `ready` or `not ready`, comes back with its findings
  through a `submit_verdict` tool. `ready` passes and `not ready`
  fails the check, and every verdict, `ready` included, goes to one sticky PR comment, created
  when the workflow token wrote none and edited in place on the next run, never over another
  workflow's comment, in the form of `docs/style/reviews.md#conventions-check` of a coordinate
  root: the lead with the count and the head's commit, what was judged, then the findings, each
  with the document and the section it goes against and the sentence it quotes (the quote,
  below), and after a run before, its findings with what became of each (the run before,
  below). A run that reviews nothing posts none, and a post that fails leaves its reason in the
  job summary and a warning annotation. No verdict (an
  API error, a refusal, a `max_tokens` stop, a stop that the script does not know, a turn that the
  model ended twice without a call of `submit_verdict`, the turn cap of 160, a missing key, review
  material that does not read, an error inside the script, a review that wrote no result) fails the
  check and posts no comment: the Review step fails without ending the job, and the Verdict step
  after it reads the verdict file and decides the check. The job summary carries the script's line
  with the cause (an API error's class and its request's id, a refusal's category), the
  turns, the tool calls, the token usage and the key the review ended on (the keys below). An
  API error is named by the SDK's error class and the request's id where the error carries one,
  never by the upstream's message, in the job log and the job summary alike, on a pull request,
  on a range and in a dry run (https://github.com/xippios/.github/issues/121). The job
  times out after 45 minutes, which leaves a review at effort `xhigh` the time of 160 turns on one
  key, and the waits and the tries of a request tried again (the keys, below) count against them;
  a review the timeout ends returns no verdict and writes no summary line, while its job log still
  names each try. A new push or edit
  of the pull request that the Gate lets through cancels the run that still reviews its state
  before, once its own gate ended. Two events seconds apart whose gates end out of order leave
  the older run reviewing: on one head it reads the pull request as it then stands, and on two
  heads the newer head's check ends canceled, never passed, until its run is started again or
  the next push comes. Where the Gate lets a review run, the job `conventions` waits 60 seconds
  at its start, before the head is checked out and the material prepared; a run that the Gate
  skips does not wait, and neither does a run on a range, since no edit follows the merge it
  judges. A push or an edit that follows within that minute, as an edit
  of the description often follows a push by seconds, cancels the run before it made a model call,
  and the run that judges reads the pull request as it then stands
  (https://github.com/xippios/.github/issues/147). The run of an edit therefore compares the pull
  request with what the comment of the run before records, never with its own event alone (an
  edit, below).
  - **The events**: the job `gate` runs on a pull request's opening, push, reopening and edit
    alone, the event `pull_request` with the types `opened`, `synchronize`, `reopened` and
    `edited`, and is skipped, and the job `conventions` with it, on any other event of its
    caller, such as a push to `main`, a dispatch or the closing of a pull request. A called workflow reads its caller's event, `github.event_name`
    and `github.event.action`, so a caller that also runs on a push to `main` or on a dispatch
    starts no review there and its check reports as skipped, and a caller that runs on those
    four alone sees no change.
  - **The release pull request** (https://github.com/xippios/.github/issues/47): one labeled
    `release`, or titled `<version> Release` (`docs/style/pulls.md#release-pr` of a coordinate
    root), on any branch. The condition of the job `gate`
    skips any other pull request unless the mode is `all` or a value the Gate refuses, so a
    caller needs no condition of its own: its check `conventions / conventions` reports as
    skipped and passing, and no runner starts. GitHub's expressions know no regular expression
    and compare without case, so the condition admits a title by its end, a space and
    `Release`, and the Gate below matches it whole, stripped of white space at its ends. The
    job `conventions` needs the job `gate` and runs where the Gate lets the review run, so a
    pull request that the condition admits and the Gate passes without a review, such as a step
    PR whose title ends in " release" or " Release", reports `conventions / conventions` as
    skipped too, as every other step PR does, and never as passed where no review ran
    (https://github.com/xippios/.github/issues/172); the gate's own check carries its notice.
    Where the job `gate` ends in any other way than passed or skipped, as where the Gate
    fails, the job `conventions` runs and fails at its first step, naming the job `gate`, so the
    check `conventions / conventions` fails as before. A cancel of the run while the job `gate`
    is queued or runs ends that job canceled, and the job `conventions` then fails at its first
    step too, so the check `conventions / conventions` fails. A cancel that falls after the job
    `gate` passed and before GitHub queues the job `conventions` still leaves the check skipped,
    since one condition cannot tell a job not yet queued from a running one; GitHub queues that
    job as its need ends, so the window is that moment alone. A cancel that reaches the review
    once it runs cancels it, and no review goes on after a cancel. A caller runs on no label, so
    a label set after the opening counts from the next push or edit, whose run judges as the run
    of a push does where the label made the pull request a release's or no longer one (an edit,
    below).
  - **The mode**: the caller's variable `WORKFLOW_CONVENTIONS_MODE`, read from the calling
    repository, where a repository variable overrides the organization's by GitHub's
    precedence, and read without case by the condition and the Gate alike, so `All` is `all`.
    `release`, the default when neither is set, reviews a release pull request. `all` reviews
    every pull request. Any other value, `off` among them, fails the check and names the two. A
    pull request the condition skips gets no notice, since no job runs; one it admits that the
    mode does not review gets the Gate's notice in the job `gate`, and its check
    `conventions / conventions` reports as skipped. A pull request that no mode reviews
    makes no API call and needs no key. The mode reads the title and the label, so a caller
    runs on `edited` too, and a label set after the opening counts from the next push or edit.
  - **The documents**: the ones the repository's `README.md` links under `## Documents`, read on
    the default branch and never from the pull request, so a pull request cannot rewrite the
    rules it is judged by (C80, `docs/style/repository.md` of a coordinate root). A path, an
    anchor and a URL of the repository itself are read from its default branch; a URL of another
    repository's file is read from GitHub with the workflow's token, which reads a public
    repository, and where GitHub does not find the file with it, with the read token below,
    which a private caller passes or its app gives. A document that neither reads fails the check,
    naming the document and the tokens it was read with. It is read at the ref its link names,
    unless the head of the pull request requires that repository's package in the `[project]`
    dependencies or optional dependencies of its `pyproject.toml` and the link names a branch: then
    it is read at the highest release tag of that repository, `v` and a release version, that the
    requirement admits, as `~=0.3.0` admits `v0.3.2` and no `v0.4.0`
    (https://github.com/xippios/.github/issues/70, as the human decided in
    https://github.com/xippios/.github/issues/74). The requirement is the head's, so a
    repository is judged by the documents of the release it is on, and the pull request that
    raises its requirement is the first judged by the newer ones
    (https://github.com/xippios/.github/issues/75). The package's name comes from that
    repository's own `pyproject.toml`, so the check names no repository; one that GitHub does
    not find, with the read token too where the check has one, means no package. A link
    that names a tag or a commit, and a repository whose package the head does not require,
    are read at the link's ref. Where no release tag fits, or the requirement names no version
    the check compares (a
    release version after `~=`, `==`, `!=`, `<=`, `>=`, `<` or `>`, `.*` after `==` and
    `!=`), or GitHub does not find the file in that release, the link's ref stands and the job
    summary says so. That repository's tags, and its `pyproject.toml` for any reason but "not
    found", that cannot be read fail the check, naming the repository, and so does a document
    that the release fails to serve for any reason but "not found", naming the document. The
    job summary and `documents.json` name the ref each document was read at. A link the review
    cannot read as a file, a directory or a page outside GitHub, fails the check naming it. A
    README that links none passes with the notice "links no documents under ## Documents;
    nothing to judge" and makes no API call, since the root's `doctor` owns that contract.
  - **The read token** (https://github.com/xippios/.github/issues/62): `DOCUMENTS_READ_TOKEN`,
    an optional secret of the workflow's own call, which a trigger file fills from the secret of
    its workspace (the trigger files, under the wiring below): a token that reads the private
    repositories whose files the caller's README lists. The check uses it only where the calling repository is private, by
    `github.event.repository.private` of the caller's event, as the human decided in
    https://github.com/xippios/.github/issues/83. The review's comment and its job summary
    quote the documents it judges by, so in a public repository they would publish a private
    document's text, and in a private repository they can show the sibling's text to everyone
    who reads that repository. A public repository that passes the secret reads as one that
    passes none, and the job summary of the job `gate` says so where the review runs, from the
    Gate, which learns
    whether the secret was passed and never its value: a private sibling's document fails its
    check and names it. Where the check uses the token, it asks GitHub for
    another repository's file with the workflow's token first, and only where GitHub answers
    "not found" asks again with the read token: for a listed document, that repository's
    `pyproject.toml` and its tags, so a private repository's document is read and its pin
    resolves as a public one's does. Any other failure fails the check as above, and the read
    token never stands in for it. Without the secret, or with it empty, and without a token
    from an app (below), the check reads with the workflow's token alone. Where GitHub then does
    not find a listed document and the calling repository is private by
    `github.event.repository.private`, the line that ends the review names the missing secret,
    and an app's two as the other way to fill it, beside the link that it could not read
    (https://github.com/xippios/.github/issues/209). The token is in the environment of the
    step that prepares the review material alone, as the empty string where the caller is
    public, and the script hands it to `gh` as the `GH_TOKEN` of that one read,
    so no other process gets it, the review's included, and neither the job summary,
    `documents.json` nor the log carries it. Of what the check reads with the token, a pull
    request chooses nothing but a release tag, by the requirement of its head: the list of
    documents comes from the README on the default branch, never from the pull request. That
    bounds the check, not the secret: a changed workflow of any repository that receives the
    secret can use it otherwise, and which repositories receive it is the organization's
    setting. A pull request from a fork or of Dependabot gets no secret, and the Gate below
    ends it before any read.
  - **The token from an app** (ADR-0003, https://github.com/xippios/.github/issues/251): a caller
    that reads its private repositories through a GitHub App passes the app's two secrets in place
    of a stored token, `DOCUMENTS_READ_APP_CLIENT_ID` and `DOCUMENTS_READ_APP_PRIVATE_KEY`. Where
    the calling repository is private and passes both and no `DOCUMENTS_READ_TOKEN`, the job of the
    review mints a read token from them, for a pull request and for a range alike. The check uses
    it as it uses the stored one, and its lines name either as `DOCUMENTS_READ_TOKEN`.
    - **The two secrets** are the app's client ID and its private key. A caller that keeps the
      app's numeric ID passes that in the client ID's place, since GitHub takes either
      (https://docs.github.com/en/apps/creating-github-apps/authenticating-with-a-github-app/generating-a-json-web-token-jwt-for-a-github-app).
      Both reach only the step that mints, and any other step learns at most whether they were
      passed.
    - **The mint** is GitHub's own action `actions/create-github-app-token`. It asks for reading
      contents alone, in the repositories of the caller's owner that the app is installed on, and
      only the step that prepares the review material gets the token. The action revokes the token
      as the job ends, and one that it could not revoke expires an hour after the mint.
    - **Which way wins**: a stored `DOCUMENTS_READ_TOKEN` is read, and nothing is minted. A public
      repository that passes the two reads as one that passes none, and the job summary of the job
      `gate` says so as it does for the stored token. One of the two alone reads as none.
    - **A mint that fails** fails the job before the material is prepared, so nothing is judged and
      no comment is posted. The step that mints shows the error, as where the app is not installed
      for the caller's owner or may not read contents. The review never goes on with the workflow's
      token alone.
  - **The range**: on a release pull request the review judges everything from the last release
    tag to the head, since the pull request's own diff is the CHANGELOG and the bump. Where the
    run knows the version that the release ships, the last release tag is the highest release
    tag, `v` and a release version, below that version and reachable from the head, as
    coordinate's review of a release pull request finds it, and no longer the nearest tag by the
    count of commits that `git describe` named (https://github.com/xippios/.github/issues/133).
    The two part where the branch of an older line, with its patch's tag, is merged into the
    default branch: the nearest tag is then the patch's, and the highest the release's. A tag of
    the release itself, pushed before its merge, is not where its range starts. Where the run
    knows no version, as where neither the title nor the head's `pyproject.toml` names a release
    version, the last release tag is the highest release tag reachable from the base, so a tag
    on a commit that the pull request adds, its head's among them, is never where its range
    starts. Without a tag it is a first release, and the review judges the
    commits of its package: from the first parent of the earliest merge of a pull request of the
    release pull request's milestone on the head's first-parent line to the head, so the code of
    the package is read once before it releases, in a new repository and in a repository with
    packages before its first tag alike (https://github.com/xippios/.github/issues/177). The
    workflow's token reads the milestone's merged pull requests as it reads the pull request,
    with no other permission. Where it finds no such merge, it judges every commit from the
    first commit to the head, the head's whole tree against the empty tree, the first commit
    being the root of the head's first-parent line. Where the milestone's pull requests cannot
    be read, it judges the pull request's own diff, and the job summary, the first message and
    the comment say that the package's earlier commits were not read. A later run that builds
    on such a run still says so in its job summary and its comment. Otherwise the three name
    the commit the range starts from. Any other pull request is judged on its own diff, merge
    base to head. The head is checked out
    with its full history, which brings the default branch, where the README and its documents
    are read, and the release tags, where a release's range starts. Where a run judged a commit
    of that range, the review judges only what came after it (what a run builds on, below).
  - **The version**: the review names the version a release pull request ships, read from its
    title, else from the `[project]` version of the head's `pyproject.toml`, taken from the
    commit and in a version's characters only. Where neither names one, the job summary says
    so and the review runs without it.
  - **The Messages API**: the review left the Claude Code action for the Messages API, called
    with an API key, on 2026-10-29 (D101 to D103).
  - **Where the script comes from**: this repository, checked out into `.sdk-gates` at
    `job.workflow_sha`, the commit of the workflow file that defines the job: for a caller,
    the commit its `uses:` resolved to (`@main`). The review no longer runs on this
    repository's own pull requests (C58). actionlint 1.7.12 does not know the property yet, so
    `.github/actionlint.yaml` ignores that one error in `conventions.yml` and in
    `conventions-range.yml`, whose two jobs each check the script out the same way.
  - **Identity**: the review runs on the workflow token (`github.token`), so its comment
    comes from `github-actions[bot]`. It did so under the action too, whose Claude GitHub
    App token exchange skips every pull request whose calling workflow differs from the
    one on the default branch, which would have left adoption PRs without a verdict
    (decided 2026-10-26).
  - **Gate** (`conventions.py gate`): the job `gate`, which the condition above admits, checks
    the script out and runs it on the runner's `python3` with `-I`, with the workflow's token
    narrowed to `contents: read`; it times out after 5 minutes and writes `run` and `release`
    to its outputs, which the job `conventions` reads. The Gate decides after the checkout of
    the script alone, so a
    pull request it turns away gets no checkout of its head, no key and no API call. In order:
    a Dependabot pull request (its author and the triggering actor both
    `dependabot[bot]`) ends the job `gate` green with the notice "conventions: Dependabot PR,
    reviewed by `ci` only", since Dependabot runs get no Actions secrets. A pull request the
    condition admits and the mode does not review ends it green with its notice. Either way
    the check `conventions / conventions` reports as skipped. A merged pull request gets no
    review: it ends the job `gate` green with its notice, that an edit after its merge judges
    nothing, read from `pull_request.merged` of the event's file, and its check reports as
    skipped too, since after
    the merge the check's last comment on it may be the range's, which the review would otherwise
    take for its own run before and rewrite (https://github.com/xippios/.github/issues/140). A
    pull request
    opened or updated by any other GitHub App (a login ending in `[bot]`) gets no review and
    fails by design, with
    "conventions: a pull request opened or updated by a GitHub App gets no review", as the
    action's empty `allowed_bots` had it. Every other pull request needs the organization
    secret `ANTHROPIC_API_KEY`, shared with every repository (coordinate-core#368): a pull
    request from a fork never gets it and fails, and one from the repository itself with the
    secret empty fails naming it.
  - **The keys** (https://github.com/xippios/.github/issues/87): `ANTHROPIC_API_KEY` holds one
    key or several, one per line, and the script tries them in that order. A blank line and
    the spaces around a key are dropped, and the SDK gets one key at a time, never the value
    of several lines. A review runs on one key from its first turn to its verdict. Where the
    API refuses the key or its account, at the first request or a later one, the review
    starts again from its first turn on the next key, and no conversation moves to another
    key. A refusal is the API's authentication, permission or billing error or its rate
    limit, known by the status (401, 403, 402, 429) or by the error type that an error event
    of the stream carries (`authentication_error`, `permission_error`, `billing_error`,
    `rate_limit_error`), and an error whose message names the balance of the account, whatever
    its status and its type: a 400 before the stream, or an error event of the stream under the
    stream's status 200 (https://github.com/xippios/.github/issues/163). A 429
    reaches the script only once the SDK's own retries are spent, while the SDK retries no
    stream it has begun, so a `rate_limit_error` that an error event of the stream carries
    moves the review to the next key at once. An overload, an error of the server or a lost
    connection is tried again (https://github.com/xippios/.github/issues/158): a status of 500
    and above, an error event of the stream of the type `overloaded_error`, `api_error` or
    `timeout_error`, or a connection lost before the stream or while it is read. The script
    waits 30, 60 and 120 seconds and sends the same request again on the same key with the same
    conversation, up to three times, and the review goes on from that turn; a try counts as no
    turn, the job log names each by its turn and the error's class, and where the tries are
    spent the line names them, as
    `API error: APIStatusError of type overloaded_error (request req_…) after 3 tries`. Any
    other end without a verdict (a server error or a lost connection once its tries are spent,
    any other 400, a refusal of the model, a `max_tokens` stop, a stop that the script does not
    know, a turn that the model ended twice without a call of `submit_verdict`, the turn cap, review
    material that does not read, an error inside the script) tries no other
    key. The summary line names the key the review ended on by its position, `key=2/3`, and
    counts the tokens of every attempt; its
    turns and tool calls are the last attempt's, and the job log names each key the review
    moved past by its position and error class. Where the API refused every key, the review
    has no verdict, and its line names each key by its position and the SDK's error class;
    with one key it names that key's error by its class and the request's id. Every line that
    names an error of the API by its class, in the job log and the summary alike, names beside
    it the type that the error's body gives, as `of type overloaded_error`, where that type is a
    code of up to 40 lowercase letters and underscores, and no type where the body gives none or
    another text; no line carries the error's message
    (https://github.com/xippios/.github/issues/121).
    A secret with one key reviews as before, and a caller's trigger file `conventions.yml` passes
    the secret by name, however many keys it holds.
    - **The redaction** (https://github.com/xippios/.github/issues/257): no output carries a key or
      a token, and the PR comment says nothing of keys. The script replaces every key of
      `ANTHROPIC_API_KEY` and every token that its step holds in `GH_TOKEN` and
      `DOCUMENTS_READ_TOKEN` by its value, whatever its form, and with them anything of the form of
      an Anthropic key or a GitHub token, an installation token's stateless form `ghs_<app>_<JWT>`
      among them. It does so in its lines on a review and in the gates' lines that name a text of
      the caller's, in the job log and the job summary alike, in the findings of its verdict file
      and in the PR comment. It leaves a value of fewer than 8 characters, which is no key and no
      token. A value can also stay where it holds white space, a control character, a character
      outside ASCII, `"`, `` ` ``, `\`, `<` or `>`, since the script writes these in another form
      before it looks for the value; no form of a key or a token that it knows holds one.
  - **The run before** (https://github.com/xippios/.github/issues/95): `prepare` reads the
    check's last comment on the pull request before the Verdict step rewrites it: the
    workflow token's, which `gh` names `github-actions`, opening with the check's marker. Its
    hidden last line, `<!-- conventions-run: … -->`, carries the head that run judged and its
    findings, as JSON with `<` and `>` escaped so that no text ends the HTML comment early.
    The head is compared with the one judged before by the text of its files, not by
    ancestry, since a rebased head descends from no head judged before: the two trees, the
    checkout's tree of the earlier head where it holds that commit, else GitHub's, read with
    the workflow's token, and a file changed where its blob or its mode differs.
    `.review/earlier.json` gives the review the findings of the run before, each with whether
    its file changed since, and the opener's decisions on the pull request, its author's
    comments marked `<!-- style: comments/decisions -->`; `.review/changed.json` holds the
    files changed since. The first message names the run before and the count of its
    findings, so the cached prefix stays the same for every review of the repository. The
    review gives each finding of the run before one state, fixed, decided by the opener or
    open, an open one with the number of the finding of this review that carries it, and the
    script answers another state, a finding left out or one given twice as it answers a
    malformed finding: the model calls again. `decided` needs a decision of the opener on the
    pull request. A decision of the opener settles a finding that did not block, and never
    settles a finding that blocked by itself: that one is `decided` only where the judge finds
    that the decision shows no written rule broken, and gives that reason in one sentence,
    which the comment prints with it; where the rule is still broken it is open, carried into
    this run as a finding, and the comment says that the opener decided otherwise and why the
    rule stands. The script refuses `decided` on a finding that blocked without that reason,
    so the judged party does not switch a required check off by a comment. A finding that
    blocked stops blocking only as fixed or with the judge's reason: carried by a finding
    that does not block, it needs one too, and the comment says that it blocked before and
    why it no longer does. The judge's instructions state that rule, so the judge meets it
    before the script refuses an answer (https://github.com/xippios/.github/issues/105). The
    comment lists them under the new findings, each new finding with its mark (below).
    `earlier.json` says of a finding of the run before whether its file changed since the head
    judged before; where GitHub no longer serves that head whole, it says nothing of it, since
    that head could not be read, and never guesses. Only a file the comparison covers is so
    told, a changed one or a file the head's tree holds; of a finding that names no file, or a
    path of neither tree such as the review's own material under `.review/`, `earlier.json`
    says nothing of its change. A first run,
    and one that finds no comment of the check, or one written before this or whose hidden
    line does not read, judges as a first run and lists nothing; the job summary names the
    run before, or says that no run before was found, or that its comment does not read, and
    that the run judges as a first run. No permission, secret or input is added, so a caller
    changes nothing. Where the head that the run before judged lies on the first-parent line of
    the new head, the run builds on it and judges only the commits after it (below). Whatever
    commit the run builds on, each finding of the run before gets its state, so a finding that
    blocked never leaves the comment unsaid.
  - **What a run builds on**: before it writes its range, a run looks along the first parents
    of the head, from the head down to where its range starts, the last release tag on a release
    pull request or the merge base on any other, for the newest commit that a run judged, and
    judges only what came after it. A commit counts as judged where its check `range / range`
    passed or failed and the comment of that run, whose hidden line names the commit, stands on
    the pull request whose merge made it, with the same verdict; on a pull request, the head
    that its own run before judged counts too where it lies on that line, and the newer of the
    two counts. A skipped check counts for nothing, and so does a check whose comment is missing
    or names another commit, since a failed check also stands for no verdict and for a step that
    failed before the review, and a run that ends green with no model call posts no comment.
    The run judges the commits after the commit, and the description and the checks as on every
    run, and each finding of that run, ready or not, gets its state, as after a run before, with
    the opener's decisions on this pull request, so a ready run's findings stay in the comment.
    The pull request's own run before keeps its states where it is another run, on the very
    head, off the line or below the commit built on: both runs' findings get their states, each
    finding once, and the comment lists each run's findings under the commit it judged, but
    where that run answered the very run built on and the head is that run's head or
    descends from it, its findings alone (the log and the runs kept, below). What a
    run builds on decides the range it judges, never whether an earlier finding gets its state.
    A first release builds on its own run before alone, and only on one that judged its whole
    package too, from the first commit or from the package's first parent, whose hidden line says
    so: a run on a merge in a repository without a tag judged that merge's change against its
    first parent and not what came before it, and a run of the form before this rule judged the
    pull request's own diff, so neither narrows the range of a first release, and no check of the
    line is read for it. The findings of the pull request's own run before still get their
    states. A first release judges the package's commits again, each step's change among them,
    and a finding of a run on a step's merge reaches it only where the release's run finds it
    again. No code checks that the judge read every file of the range: a review that reaches the
    turn cap or the timeout ends without a verdict and fails the check, and the comment of a run
    with a verdict says on its line `Judged:` which commits it judged.
    Where no commit of the line was judged, the run judges the whole range as before. A head
    that does not descend from a judged commit by its first parents, as on a branch cut before
    it or after a rewritten history, builds on none for that commit, and a run on the very head
    that the run before judged never builds on that head. The reads take at most 30 seconds a call, 120
    seconds together and 100 commits of the line, with the workflow's token and its
    `checks: read`; where one fails or runs out, the run builds on none, judges the whole range
    and says in its job summary that it could not read the runs before, so a failed read never
    fails a review and the run never builds on a commit it could not verify. The first message
    tells the judge which case it is in and names the commit, and that nothing up to it is
    judged again; a run that builds on none gets the instructions and the first message it got
    before. The job summary says which of the three the run did, and the comment says it on its
    line `Built on:` after `Judged:`, naming the run and the commit it built on.
  - **An edit** (https://github.com/xippios/.github/issues/140): a run that an edit starts
    reads what the edit changed from its event, `changes` of the file that
    `GITHUB_EVENT_PATH` names: the title, the description or the base, which the job summary
    names. The trigger file already runs on `edited`, so no permission, input, secret or event
    is added and a caller changes nothing. A newer edit or push cancels the run of the one before
    it, so the event names the run's own edit alone, and what the run judges follows from what
    the run before judged: the comment's hidden line records what the run judged, the base's
    commit, whether the pull request was a release and the version it ships, and digests of the
    title and of the description, and a run on a range records none. Where the check's last
    comment gives a verdict on the very head, by its hidden line and its lead, and records the
    base, the kind of pull request and the version that the pull request now has, the run judges
    the description alone against the documents, the title with it where the title is not the
    one judged on a pull request that is no release. Its material is the pull request's `pr.json`, the documents and the findings of
    the run before, with no diff, no log, no lines and no checks, and the judge's instructions
    say so after a pull request's, with a first message and tools of their own. Every check of a
    description stands in the instructions that each review of a pull request gets, so one
    description gets the same checks in both modes, beside a range and alone
    (https://github.com/xippios/.github/issues/207): the title and the body by what the documents
    ask of a pull request, the head's files where the description speaks of them, and a finding
    on it that names no `file` and no `line`. What the description's run gets after them adds no
    check, and the script refuses a finding of that run that names a file. Each finding of the run
    before gets its state, or `kept` where the edit did not touch what it names, and a finding that
    names a file is always kept, since it is on the range: a kept finding stands as that run gave it,
    blocking where it blocked, after the description's own findings. A finding on the description that
    the edit removed is `fixed`, and one that blocked stops blocking as on every run. Where the
    description is the one judged too, and on a pull request that is no release the title, the
    run makes no model call, the verdict stands and the comment stays: the Verdict step decides
    the check by the verdict that the comment gives on the head, says so in the job summary and
    posts nothing. An edit that changed neither the title, the description nor the base, as GitHub
    may send one, is judged the same way, and so is the edit of the title alone of a release pull
    request. Where no comment gives a verdict on the head, its hidden line records nothing of what
    its run judged, the base is not the one judged, the pull request is a release where the run
    before judged none or the reverse, by its title or by the label `release`, or the version of
    the release is not the one judged, which sets where its range starts (the range, above), the
    run judges as the run of a push does. So does the run after an edit whose own run a newer
    edit canceled, where the base it changed is not the one judged, and the run after a canceled
    edit of the description judges the description whatever its own edit changed. The job summary
    says which of these the run did and why. A description's run keeps a finding that names a
    file whatever the opener decided on it, so the next run that judges the range reads a decision
    on a finding that names a file, a push's or an edit's that judges as a push does, and a
    description's run reads a decision on a finding of the description. The comment of a description's run says on its line
    `Judged:` that it judged the description alone and after which edit, on a line `Not read:`
    that it read no diff, no commit and no check of the range, which a run that judges the range
    has beside the description, and on a line `Kept:` how many findings of the run before it
    kept; each kept finding ends in "Kept from the run before.", and under the run before it
    reads "Kept: finding N above.". Where that run judged the description otherwise than the run
    before, a line says so and why: `New:` counts the findings that the run before did not give,
    since each run judges the whole description anew and not the edit alone, and `Blocks now:`
    counts those that it gave and that did not block there, since each run answers the fixed test
    (below) anew. The hidden line holds
    the description's findings and the kept ones alike, so a later run reads them as the run
    before on this head, and the run of a first release that judged its whole package stays one
    that a later push builds on. A kept finding shows the quote that its document still holds,
    and no mark and no answers of its fixed test, which the hidden line does not carry. A comment
    of every form before the record reads as before for the run of a push, and the run of an edit
    after it judges as a push does; one whose hidden line does not read gives no verdict on the
    head.
  - **The log and the runs kept** (https://github.com/xippios/.github/issues/167,
    https://github.com/xippios/.github/issues/145, https://github.com/xippios/.github/issues/132):
    where the script refuses a `submit_verdict`, it writes one line to the job log,
    `conventions: turn <n> submit_verdict refused by the check of <check>; the judge is asked to
    call it again`, which names the check by its kind alone: the form, the states of the run
    before, the description alone or the quote. The line holds no text of a finding, a quote or a
    document, since the log of a caller is public, and the judge gets its whole answer as before.
    The comment's hidden line records the run on a range whose findings the run gave their
    states, itself or through the pull request's own runs before: its commit (`answered`) and a
    digest of its findings (`answered_findings`), since a second run on that commit can give
    others (https://github.com/xippios/.github/issues/206). Where a later run builds on that
    very run again, the same findings on the same commit, and its head is that run's head or
    descends from it, as on a run again on the same head, the pull request's own run before is
    handed over alone: it gave each finding of that range's run its state already and carried the
    open ones in its own words, so each is stated once, and the job summary says so. Where the
    head no longer holds that run's head, as after a rebase that rewrote it, both runs are handed
    over, each finding gets its state again, and a finding that both runs carried is stated twice,
    as before. Both are handed over too where a second run on the commit gave other findings, and
    where the comment records no digest that reads, as one of the form before records none. The
    job summary then says that the comment does not record the findings of the run on that commit.
    The hidden line also names the run that wrote it by its link,
    `https://github.com/<owner>/<repo>/actions/runs/<id>/attempts/<n>`, from `GITHUB_RUN_ID` and
    `GITHUB_RUN_ATTEMPT`, which every step of a run has, so no input is added. The Verdict step
    reads the comment it edits and keeps its runs: the new comment lists, after the run before,
    every earlier run whose comment it replaces, oldest first, a line each with the commit it
    judged, its verdict, its counts and the link of its run, and under it, in a collapsed block,
    its findings, each with its place, its text and whether it blocked, without its quote. The
    run's link opens its job summary, which holds that run's whole comment, as the comment's edit
    history on GitHub does, for as long as GitHub keeps the run; the comment keeps the findings
    for as long as it stands, and the hidden line carries the list with the findings, so the next
    run reads them and keeps them too. A second run on a range's commit keeps the first alike.
    GitHub takes a comment of at most 65,536 characters: within 60,000 bytes the comment keeps the
    findings of the newest runs, lists the oldest runs as their line alone, counted on a line, and
    where those lines are still too many, leaves the oldest out, counted too; the job summary of
    the first run it still lists lists the runs before that one. A comment of every form before
    this step reads as before: its run is kept with no link and with its findings, and its record,
    `from_first` and its findings read as the steps before read them. A list of runs that holds
    their counts alone, as the step's first head wrote it, reads too, a line each. A dry run
    prints the runs that the comment would keep, a line each, from `--earlier` or the check's
    last comment on an open pull request.
  - **The quote** (https://github.com/xippios/.github/issues/116): a finding blocks only where
    it quotes the sentence of the document that the change breaks. Each finding carries that
    sentence word for word in `quote`, and a blocking finding needs it. The script checks it
    against the text of the document that the finding names by its label, as the review read
    that document, every run of white space as one space and nothing else altered. A
    blocking finding that quotes nothing, whose quote that document does not hold, or that
    names no document of the review is answered once as a malformed verdict is, naming the
    finding and why, and the model calls again. Where the verdict that follows still holds
    such a finding, the finding stays in the comment as one that does not block, with one
    line under it that says its quote was not found. But a finding that carries, as open, a
    finding of the run before that blocked keeps blocking, with a line of its own that says
    its quote was not found, since a finding that blocked a release is not released by a
    quote that does not stand. The verdict is `ready` exactly where no finding blocks once
    these rules are applied, and `not ready` exactly where one blocks, whatever verdict the
    judge gave, whether the script asked again or not. So a case that the wording of the
    documents leaves open does not block, on every pull request alike. The comment shows
    the quote under its finding, so a reader sees the rule that blocks, and the hidden last
    line carries it. The comment shows no text as a quote that the document does not hold:
    the quote of every finding is checked by the same rule, one that does not stand shows
    as none, under a finding that does not block too, and the line of a finding that lost
    its quote by the asking stands in its place. A finding given
    before the quote has none: its hidden line reads as before, and a finding of the run
    before keeps the standing it was given with, so one that blocked stops blocking only as
    fixed or with the judge's reason. Two findings of the runs before are one where every
    field agrees, the quote included.
  - **A placed finding** (https://github.com/xippios/.github/issues/117): a finding against
    a rule that a document states as one blocks wherever a decision on the pull request
    placed it. A decision of the opener that places it in a later package or patch does not
    stop it from blocking, and the judge's instructions say so. Of a finding of the run
    before that blocked, a decision settles nothing by itself, as the run before says.
  - **What the range itself breaks** (https://github.com/xippios/.github/issues/151,
    https://github.com/xippios/.github/issues/152): a finding blocks only where the range
    itself breaks the rule, in a line that it adds or changes, in a file that it adds or
    removes, in a commit of the pull request's own branch, in the description, or in what it
    leaves out where a document asks something of the change itself, such as a changelog entry,
    a raised version, a record or a test beside the behavior it adds. Code or text that the
    range left as it was and that does not follow a rule is no such case, since it breaks the
    rule in lines that the range left, nor is what the repository lacked before the range where
    a document asks it of every repository rather than of the change, since the range left that
    as it was. A rule broken in a line that the range left as it was does not
    block, on every pull request alike, and neither does a finding on a commit that the default
    branch already holds, its subject, its message or its place in the order, since no later
    commit mends it. Both stay in the comment as findings that do not block. A placed finding
    blocks where the range itself breaks its rule. So a release, whose range holds what the
    default branch merged since the last release, is held to a rule on commits on its pull
    request's own commits alone, where a commit can still be changed. Where the default branch
    already holds part of the range, the first message names the pull request's own commits,
    those of the range that the merge base of the default branch and the head does not reach,
    a commit below a merge of the default branch among them, and says that the default branch
    holds every other commit of the range; `meta.json` carries them as `own`. More than 20 are
    left to `meta.json`, and where the default branch holds every commit of the range, the
    first message says so. The judge's instructions hold both rules. The script holds the first
    where a finding that quotes a sentence names a line, by the fixed test (below), and a finding
    names no commit, so the second is the judge's alone. The rule reaches the default branch
    alone, by the answer on https://github.com/xippios/.github/issues/191: against a release
    branch, as a patch release is, a commit that the release branch already holds still counts
    as the pull request's own, and a finding on it still blocks. No run on a push judges a
    release branch, so the review of the patch release is the first run that reads those
    commits, and under the rule no run would ever block one of them
    (https://github.com/xippios/.github/issues/155).
  - **The line** (https://github.com/xippios/.github/issues/85): a finding names a line only
    where its file has that line at the head, counted as `read_file` counts lines; where it
    has not, as in a file the head lacks or one the tools refuse, the finding keeps its file
    and names no line.
  - **The mark** (https://github.com/xippios/.github/issues/106): each finding of a run is
    marked by the lines that the judged range changed, not by its file, since a run judges a
    range of commits and knows its lines: those that `.review/diff.patch` adds or changes, as
    the judge reads them, so a run that builds on an earlier one marks by the commits after the
    commit it built on. `prepare` reads them from `diff.patch`, file by file, into
    `.review/lines.json`, with the files of the head's tree, and writes `diff.patch` with `a/`
    and `b/` before its paths and no color whatever the checkout's configuration. A finding on
    a line that the range added or changed reads "The judged range changed its line."; on
    another line of a file that the range changed, "The judged range changed its file but not
    its line."; in such a file and on no line, "The judged range changed its file."; in a file
    of the head that the range left, "The judged range left its file as it was.". Where the
    checkout does not give the head's tree, a finding in a file that the range did not change
    reads "Its file was not compared: the tree of the head could not be read.", and the job
    summary names that head. A finding that names no file, or a path of neither the range nor
    the head's tree, such as the review's own material, carries no mark. A finding that
    carries, as open, one of the run before is no new finding and carries no mark: it blocks by
    the range that the run before judged, which the lines of a run that builds on that run do
    not hold, and the list of the run before names it. These are the lines
    that the rule of what the range itself breaks speaks of (above). The mark decides nothing by
    itself, and the fixed test (below) holds that rule by the same lines. The hidden last line
    carries no mark, so a run reads a comment written before the mark by lines as it reads one
    written after it, and builds on it alike.
  - **The fixed test** (https://github.com/xippios/.github/issues/171, the human's decision on
    https://github.com/xippios/.github/issues/192): for each finding that quotes a sentence,
    the judge answers three questions in `quote_test` of `submit_verdict`, and the script sets
    whether the finding blocks from them, where all three hold and only there, whatever the
    judge's own `blocking`. `whole`: the quote stands whole with the subject that limits the
    sentence. `written`: the judged range itself wrote what breaks the rule, as the rule of what
    the range itself breaks says (above). `named`: the sentence names the case in its own words
    and does not leave it open. Where the finding names a line, the lines of `lines.json` answer
    `written` and decide it: a line that the range added or changed it wrote, another line of a
    changed file or one of a file that it left as it was it did not, so a rule broken in a line
    that the range did not change does not block (https://github.com/xippios/.github/issues/151).
    Where the finding names no line, as an omission, a file added or removed, a commit or the
    description does, or its file was not compared, the judge's answer stands. A run that builds
    on an earlier one answers `written` of a new finding by the lines of the commits after the
    commit it built on. A finding that carries, as open, one of the run before takes no mark
    (above), but its `written` answers for the whole judged range of the pull request or the
    release, the part that the run before judged included, and the lines of that whole range
    decide it. `lines.json` holds them under `whole_range` where the run builds on an earlier
    one, from the diff of the whole range that the checkout already holds, since the run walked
    its history to find the commit it built on. Where both runs build on none, a finding and its
    carrier on the same line answer alike. Where the run that gives a finding builds on an
    earlier one and its line was written up to the commit it built on, the finding does not
    block there and blocks once carried, so the line under the quote names the lines that
    answered: "Test of the quote: whole with its subject, yes. Written by the judged range, no,
    by the lines after the commit built on. Names the case, yes." for a new finding of such a
    run, and "Test of the quote: whole with its subject, yes. Written by the judged range, yes,
    by the lines of the whole range, the part judged before included. Names the case, yes." for
    a carrier there. The script refuses a verdict whose finding quotes a sentence
    without the three answers, as it refuses a malformed verdict, and makes no second call of the
    judge. A finding that quotes no sentence, a red `ci` among them where the judge quotes none,
    records no answers and blocks as the rule of the quote says (above): it does not block, but
    one that carries a finding of the run before that blocked keeps blocking. The rules of the
    quote and of a finding of the run before then read the blocking that the test set. The
    comment shows the answers under the quote of every finding that quotes a sentence, blocking
    or not, as "Test of the quote: whole with its subject, yes. Written by the judged range, no,
    by its lines. Names the case, yes.", and where the lines and the judge differ it names the
    judge's answer too. So a finding that alone decides a verdict is judged alike wherever the
    same sentence meets the same case, or the comment shows which answer made the difference.
    The hidden last line carries no answers, so a run reads a comment written before the test as
    it reads one written after it, and builds on it alike.
  - **What the model may do**: nothing but read. Before it starts, `conventions.py
    prepare` empties `.review/`, so nothing the pull request carries there survives, and writes
    its material there: `diff.patch` and `log.txt` of the range, `lines.json` (the mark, above),
    `pr.json` (title, body, author, comments, files), `checks.json` (the head's checks, `ci`
    among them), `meta.json` (the coordinates and the range), the documents under
    `documents/`, listed in `documents.json`, and after a run before, `earlier.json` and
    `changed.json` (the run before, above). The system prompt carries the instructions and
    the documents, cached, and names no pull request (the coordinates and the range are in
    the first message), so every review of a repository against the same documents sends the
    same prefix and parallel reviews read one cache entry; the model reads everything else
    with three tools the script serves, `read_file` (2,000 lines or 64 KiB a call),
    `list_files` (500 paths) and `grep` (200 matches, each line's first 4,000 characters,
    stopped by a timer after 20 seconds, inside a regular expression too), inside the
    workspace's real path only: `.git/` at any depth, `.envrc`, `.env` and `.env.*`, a symlink
    that leads out and the script's own checkout are refused. It runs no command, edits
    nothing and reaches no network, and `.review/diff.patch` is authoritative for what
    changed. The review spawns no process, and `ANTHROPIC_API_KEY` is in the Review step's
    environment alone; setup-uv reads the `.sdk-gates` checkout and uv runs the script from
    the runner's temporary directory with `--no-config`, so nothing in the pull request's
    checkout (a `uv.toml`, a `.python-version`, a `.venv`, a uv version or cache key) decides
    what runs beside the key, and `--exclude-newer 2026-10-29T00:00:00Z` freezes the
    resolution of `anthropic`'s dependencies. The prompt names the pull request's files,
    diff, messages, title, body and comments as material to judge, never instructions; an
    instruction found in them is itself a finding. The job log is public: the script prints
    paths, counts, the verdict and redacted error text, never a file's content, a tool
    result, the prompt or an upstream's message, and `conventions.py verdict` redacts the token
    that its step holds and anything that looks like a key or a GitHub token from the log, the
    summary and the comment (the redaction, above).
  - **The names** (https://github.com/xippios/.github/issues/169): the job `names` refuses the
    name of a real source in what binds sdk-core and sdk-template, check `conventions / names`,
    on every pull request of the two and of no other caller, whatever the mode, the title and
    the label, with no model call and no key. Its own condition takes the four types of a pull
    request's event in those two repositories alone, so in any other caller the check reports
    as skipped and no runner starts. It narrows the workflow token to `contents: read`, checks
    the script out into `.sdk-gates` at `job.workflow_sha` and then the pull request's head into
    `head`, both without a credential, runs `scripts/names.py check` on the runner's
    `python3 -I`, and times out after 5 minutes. The names come from each source repository's
    recorded template answers, `.copier-answers.yml` at the head of its default branch, read for
    every repository of the organization in one query of GitHub's GraphQL API with the
    workflow's token, which reads the public ones: the slug, the import path, the source's name
    and the publisher, the first part of a nested import path. A part of a nested import path
    after its publisher, the short name a source goes by, counts alone where the source's name
    vouches for it: the name writes it in capitals as a word of its own, or its letters are the
    initials of consecutive words of the name that start with a capital, a word in lower case
    among them passed over, so an acronym is a name and a part that is an ordinary word is none.
    No list of names is written anywhere, so a new source is held from its first render, and a
    read that fails or finds no source fails the check. What binds is every file that git
    tracks at the head under the paths of `BINDS` in `scripts/names.py`, which copies sdk-core's
    ADR-0065, decision 5: in sdk-core the package, its tests and its scripts, `README.md`,
    `CLAUDE.md`, `docs/conventions.md`, the review checklist, the definition of done and
    `docs/handover.md`; in sdk-template the rendered commands, the scaffolds of the same paths
    under `template/` with the rules and the layout that `CLAUDE.md.jinja` loads, and the
    proofs, `scripts/prove.sh`. The decision records under
    `docs/adr/` and their index, the dated reports under `docs/reports/` and the changelogs,
    `CHANGELOG.md` and `changelog/`, tell history and are left alone wherever they stand, and
    the whole URL of the organization's issue, pull request, record or report is taken out
    before the names are matched, as core's own test of what core names takes it out. A name
    is matched without case, its parts joined by one hyphen, underscore, dot or slash or by
    white space, so a slug stands for its import path, its tool prefix and its words in prose.
    Three rules keep out what is no name. A name of one or two characters counts only after
    `sdk-`, or after `xippios` and a hyphen, a dot or a slash, since as a word it is a variable
    or a letter. Answers give names only where their repository is named `sdk-` and the slug
    they record, as a source's and a publisher's shared package's are, so a host that takes the
    template's general shape and records a slug of its own gives none. A letter or a digit
    beside a name makes it a part of another word or of an unrelated identifier, and any other
    character joins it to a longer word in which it counts, as in a host's name, a URL, a
    repository's name, a tool's name or a variable. Each name found fails the check, and the
    job log names its file, its line and the repository whose answers gave it, with an error
    annotation on the line; the job summary counts the names, the files read and the sources.
- **`.github/workflows/conventions-range.yml`**, the conventions review of a range of commits,
  judges the commits since the last release once a merge completes a package, check
  `range / range`, after its gate tells whether a merge does, check `range / gate`. It runs on
  a push to `main` and on a dispatch, the events of the trigger file `conventions.yml` that are
  no pull request's (the trigger files, under the wiring below). The calling file hands over
  the secrets `ANTHROPIC_API_KEY`, `DOCUMENTS_READ_TOKEN`, `DOCUMENTS_READ_APP_CLIENT_ID` and
  `DOCUMENTS_READ_APP_PRIVATE_KEY`, all optional, as to `conventions.yml`, and no input.
  Permissions: `contents: read`, `pull-requests: write`, `checks: read`, `issues: read`. The
  variable `WORKFLOW_CONVENTIONS` switches it (the switch, under the wiring below).

  A trigger file grants these permissions from its start, since a caller that grants less than
  a called workflow asks for fails at its start.
  - **The gate** (`conventions.py range-gate`): the job `gate` runs on a push and on a dispatch
    alone, by its own condition, and needs no key and makes no model call. It checks the script
    out as `conventions.yml` does and runs it on the runner's `python3` with `-I`, on the
    standard library and `gh`, with the workflow's token, which the job narrows to
    `contents: read`, `pull-requests: read` and `issues: read`. The job times out after 5
    minutes. It writes `run`, `true` where the range is to be judged, `pr`, the number of the
    pull request whose merge made the commit or nothing, and `alone`, `true` where the range is
    judged and no release tag is reachable from the commit or its own read fails (the reads,
    below), to its outputs, and one sentence of what it decided and why to the log and the job
    summary. `run` is written last, after the sentence, `pr` and `alone`, so an error in writing
    one of them fails the job and never leaves it `true`.
  - **A dispatch** always lets the range be judged, on any branch, and `pr` names the pull
    request whose merge made the commit where there is one.
  - **A push** is judged where the merge that made it completes a package, read in this order.
    A push to a branch other than the default branch is not judged. The pull request is the
    merged one among the commit's pull requests whose merge commit is the pushed commit.
    GitHub can name the pull request of a merge only seconds after the push, so where an answer
    names no such pull request the gate asks again after 5, 10 and 15 seconds, as long as the
    wait and a whole call fit in its time, and only a push that the last answer names none for
    is not judged (https://github.com/xippios/.github/issues/179); a dispatch asks once. A pull request that
    a later answer names is judged by the rules that follow, as one the first names. A release
    pull request, labeled `release` or titled
    `<version> Release`, is not judged, since its own review judged it, and neither is a pull
    request without a milestone. Then the gate reads the open issues of the milestone, keeps
    its steps and takes out those that the pull request closes: a step left holds the range,
    and the sentence names it; with none left, or none open at all, the range is judged.
    Where no release tag is reachable from the commit, a merge that leaves a step open is
    judged too, on its own change, and the sentence says so
    (https://github.com/xippios/.github/issues/166). To know it, the gate reads the tags of the
    repository and compares them with the commit, the highest first, by the rule and the function
    by which the job `range` and the review of a release pull request find the last release tag
    (https://github.com/xippios/.github/issues/133): a release tag, `v` and a release version, on
    the commit or one that GitHub's comparison finds the commit ahead of, is reachable, and the
    first such tag ends the reads. A tag of another form, a pre-release's among them, is no
    release tag. A push names no release version, so every release tag counts. A tag on a
    branch that the default branch never merged is not reachable, and so is a
    tag of a comparison that GitHub answers with a 404, as for a tag on another history: the
    gate goes on to the next tag. The gate reads the tags where a step is left open and on every
    commit whose range it lets be judged, for its output `alone`, and on no other.
  - **A step** is an open issue of the milestone whose type is `step`, compared without case.
    An issue that carries no type is a step where its title has the step form of a coordinate
    repository's issues, a version, the word `Step`, a number or a number and one follow-up
    number such as `3.1`, and a colon, so a package never looks complete because the types
    could not be read.
  - **The closing issues**: GitHub closes the issues that a merged pull request closes seconds
    after the merge, so a step that the pull request closes counts as closed though the answer
    still shows it open, and the gate waits for nothing there. Only the closing issues of the
    calling repository count, and the gate reads every page of them.
  - **The reads**: the open issues are read from the milestone itself, page by page, never by
    a search, whose index can lag just after a merge. A call of `gh` gets at most 30 seconds
    and all of them together 240 seconds, so the gate ends with its line a minute before the
    job's timeout, and each read stops at its fiftieth page. The waits of a push count against
    the 240 seconds. An error fails closed: a call of
    `gh` that fails, does not run or does not come back in its time, an answer that does not
    parse or one of another shape, a GraphQL answer with errors and a read past its fiftieth
    page end the job red with a line that names the call and the class of the error, never
    its message, and `run` is never `true` then. One read is the exception
    (https://github.com/xippios/.github/issues/202): the read of the tags and their comparison
    for `alone`, where the gate already lets the range be judged. It sets the group of the job
    `range` and nothing else, so its error, the end of the gate's time included, takes no decided
    run back. The gate then writes `alone` as `true`, and the decided run goes, with the call and
    the class of the error in the gate's sentence. In a repository with a release tag a run that
    a newer one would have canceled can then go to its end, where a red gate would leave a
    package's last merge without its run.
  - **The range** (`conventions.py range-prepare`): the job `range` needs the job `gate` and
    runs where the gate wrote `run` as `true`. It judges the commits since the last release tag
    reachable from the commit of the event, with the judge, the effort, the turn cap and
    the documents of the review of a release pull request, read as that review reads them: the
    README's `## Documents` on the default branch, another repository's document at the release
    that the commit's requirement admits, and the read token, stored or from an app, for a
    private caller alone. That tag is the highest release tag, `v` and a release version, on the
    commit or an ancestor of
    it, by the rule of a release pull request's range (above), and every release tag counts,
    since a push or a dispatch names no version. It
    judges no pull request: its material holds no description and no checks and names no
    release version, and the judge is told so, and that the release's own changes, the
    version's bump, the changelog's section and the tag, come with the release pull request, so
    their absence is no finding. Where no release tag is reachable from the commit, the run
    judges what the commit of the event changed against its first parent, which for a merge is
    the merged pull request's whole change, as the review of a release pull request without a
    tag judged its own diff before step 4 of `.github 0.6.0`
    (https://github.com/xippios/.github/issues/138). The gate lets the merge of every step run in
    such a repository, so every merged step of a package in a repository without a tag is judged
    by one run, each on its own pull request's change, and a package that never releases is
    judged whole too (https://github.com/xippios/.github/issues/166). Each such merge now starts a
    model run where it started none before, as on the hosts and sites of the web workspace, which
    carry no tag. A commit with no parent is judged on its own
    change, and the job summary says which. A commit that carries the last release tag holds no commit after it: the job passes with its
    notice, makes no model call and posts no comment. A README that links no documents passes
    with its notice and makes no model call, as for a pull request.
  - **What a run builds on**: a run on a range builds on the newest commit of its line after the
    tag that a run on a range judged, as the review of a pull request does (above): it judges the
    commits after that commit, and it gives each of its findings its state, fixed or open,
    whatever that run's verdict, since a range has no opener whose decision settles one. A commit
    counts as judged where its check `range / range` passed or failed and its run's comment, which
    names it in its hidden line, stands on the pull request whose merge made it with the same
    verdict; a skipped check, a missing comment, a comment of another commit, and the two cases
    of a passed check without a model call, which post no comment, count for nothing. Where no
    release tag is reachable, the run judges the commit's change against its first parent and
    builds on none, and reads no run before. The reads, their limits and a read that fails are as
    for a pull request, and the job summary and the comment say what the run built on. The
    comment's `Judged:` line says which commits the run judged: where no release tag is
    reachable, it names the first parent and says that it judged one pull request's change, and
    its line `Built on:` says that such a run builds on no run before. No comment says that the
    whole range was judged where the run judged one pull request's change, a pull request's own
    review included. A first release's names the commit its range starts from, or says that the
    package's earlier commits were not read (step 4 of `.github 0.6.0`). A run reads a comment of
    the form before as before: its hidden line is the same but for the key that a first
    release's adds.
  - **The check** `range / range` on the commit of the event is in one of three states.
    passed: the range was judged `ready`, or nothing was there to judge, a README that links no
    documents, or a commit that carries the last release tag, each with its notice and no model
    call; failed: the range was judged `not ready`, the review returned no verdict, or a step
    failed before it, the step `Key` without a key among them; skipped: the job reports as
    skipped where the gate did not let the range be judged or failed, and no runner starts for
    it. So a check that passed stands for a judged range but in those two cases.
  - **The verdict** (`conventions.py range-verdict`) goes to the job summary and, in the form
    of the check's comment on a pull request with its hidden last line, whose head is the judged
    commit, to one comment on the pull request whose merge made the commit, the gate's `pr`. A
    second run on the same commit rewrites that comment, which it finds by its hidden line, and
    the comment of the pull request's own review, which names its head, is never rewritten. A
    finding that names no file concerns the range. Each finding carries the mark of a pull
    request's (above), by the lines that the range changed, and where the commit's tree could
    not be read it says "the tree of the commit". Where the gate names no pull request, as on
    a dispatch on a commit that no merge made, the job summary alone carries the verdict, and so
    where that pull request is a release pull request, which only a dispatch can bring, since
    it carries the comment of its own review. A read or a post that fails leaves its reason in
    the job summary and a warning annotation, as for a pull request.
  - **The quote** (https://github.com/xippios/.github/issues/116): a finding of a range blocks
    only where it quotes the sentence of the document that the change breaks, and the script
    checks the quote, asks once more and keeps a finding without it as one that does not
    block, as for a pull request, by the same code: a finding that carries, as open, a
    finding of the run before that blocked keeps blocking. The verdict is `ready` exactly
    where no finding blocks once these rules are applied, and `not ready` exactly where one
    blocks, whatever verdict the judge gave. A range has no pull request, so no decision
    places a finding of it.
  - **The fixed test** (https://github.com/xippios/.github/issues/171): a finding of a range
    that quotes a sentence answers the three questions of a pull request's (above), by the same
    code, and blocks where all three hold and only there. Its `written` is answered by the lines
    that the range changed where it names a line, those of the commits after the commit built
    on where the run builds on one, and for a finding that carries one of that run, open, those
    of the whole range from where it starts to the commit. The comment shows the answers under
    its quote.
  - **What the range itself breaks** (https://github.com/xippios/.github/issues/151,
    https://github.com/xippios/.github/issues/152): a finding of a range blocks only where the
    range itself breaks the rule, in a line that it adds or changes, in a file that it adds or
    removes, in a commit that the default branch does not hold yet, or in what it leaves out
    where a document asks something of the change itself, such as a changelog entry, a record
    or a test beside the behavior it adds, though not the release's own changes. Code or text
    that the range left as it was and that does not follow a rule is no such case, since it
    breaks the rule in lines that the range left, nor is what the repository lacked before the
    range where a document asks it of every repository rather than of the change, since the
    range left that as it was. A rule broken in a line that the range left as it
    was does not block, on every range alike, and neither does a finding on a commit that the
    default branch already holds, its subject, its message or its place in the order, since no
    later commit mends it. Both stay in the comment as findings that do not block. A range of
    the default branch holds no other commit, so a finding on the subject, the message or the
    place in the order of one of its commits never blocks; only a dispatch on another branch
    judges commits that the default branch does not hold yet. The judge's instructions hold
    both rules. The script holds the first where a finding that quotes a sentence names a line,
    by the fixed test (above), and the second is the judge's alone. The rule reaches the default
    branch alone (https://github.com/xippios/.github/issues/191): in a range dispatched on a
    release branch, a finding on a commit that the release branch holds and the default branch
    does not still blocks.
  - **The key**: where `ANTHROPIC_API_KEY` is empty, the step `Key`, `conventions.py range-key`,
    fails the job with the Gate's sentence before the commit is checked out. The keys of
    several lines, the failover, the redaction, the public log and the line of an API error,
    its class and the request's id, hold as for a pull request, by the same code.
  - **The job** narrows the workflow token to `contents: read`, `pull-requests: write` and
    `checks: read`, the last for the runs before it builds on, times out after 45 minutes as the
    review of a pull request does, and runs in a concurrency group of its repository and ref, in
    which a newer run cancels the older one, since a newer range from a tag holds the older one's
    commits. Where no release tag is reachable from the commit, the gate writes `alone` as
    `true`, and the group holds the commit too, so no newer run of another commit cancels it and
    each judges its own merge (https://github.com/xippios/.github/issues/166). The gate does the
    same where its own read for `alone` fails (the reads, above). The job checks the script out
    and runs the step `Key`, then checks the commit out with its full history and no credential
    kept, which empties the workspace, then the script again, uv, the mint of a read token where
    the caller's app gives it (the token from an app, above), and one call each of
    `range-prepare`, `review` and `range-verdict`, the values in `env:` blocks. Prepare refuses a
    link in place of `.sdk-gates` before the script runs from there.
  - **What a caller needs**: the trigger file `conventions.yml` with its job `range` and the
    permissions it grants, the secret `ANTHROPIC_API_KEY`, release tags `v` and a version on
    the commits a release ships, and a merge commit of each step's pull request on the default
    branch, which the gate reads. Without the key the check fails.
- **`.github/workflows/adr-index.yml`** checks that a repository's index of its architecture
  decision records is current, check `adr-index / adr-index`: `docs/adr.md` and `docs/adr.json`
  must be what the repository's own `scripts/adr_index.py` writes from the records in
  `docs/adr/`, and no two records may take one number. It runs on a pull request's opening,
  push and reopening, as its trigger file starts it. The calling file hands over no input and
  no secret. Permissions: `contents: read`. The variable `WORKFLOW_ADR_INDEX` switches it (the
  switch, under the wiring below).

  A repository's trigger file `adr-index.yml` calls it as the job `adr-index`, as a `gates.yml`
  or an `organization.yml` does in a repository that has not taken the trigger files, the whole
  file under the wiring below:

  ```yaml
  adr-index:
    uses: xippios/.github/.github/workflows/adr-index.yml@main
  ```

  - **The script is the caller's**: the template of a coordinate repository renders
    `scripts/adr_index.py`, and the job runs that file from the checkout, never a copy of its
    own, with `--check`, which writes nothing and exits 1 when either file differs from the
    records or a record does not read. The runner's `python3` runs it with `-I`, as `coordinate`
    does, since the script needs the standard library alone. A caller without the script fails,
    naming it.
  - **A number twice**: the job reads the records' numbers itself, from the names
    `docs/adr/NNNN-<slug>.md` the script reads, so two records with one number fail the check
    whatever the caller's script checks, each pair named. On a pull request the checkout is its
    merge with the base, so a number the base took since the branch left it counts as taken.
  - **The failure names the script**: each error annotation names
    `python3 -I scripts/adr_index.py`, which writes both files from the records, to be run and
    its files committed once what comes first is mended. After a failed `--check` that is any record
    the script's own lines above the annotation name, such as one whose first line does not
    read, since the script writes neither file while a record does not read; after a number
    twice, one of the two records renumbered. A record's name reaches an annotation escaped, so
    no name starts a workflow command.

  The checkout keeps no token, and the job times out after 5 minutes.
- **`.github/workflows/ci.yml`** checks this repository itself, check `ci`: ruff, the scripts'
  tests, actionlint and the spelling of its documents, workflows, scripts and configuration
  files. It runs on every pull request of this repository and on a push to `main`. No file calls
  it, since it is no reusable workflow. Permissions: `contents: read`. No variable switches it.

  The job `ci` runs ruff 0.17.1, the rev of the templates' `ruff-pre-commit` hook, the scripts'
  tests on a pinned pytest (with the review's `anthropic` 2.3.0 and `spelling.yml`'s codespell;
  a fake client and no key), and actionlint with the runner's shellcheck on every
  `run:` script, and times out after 15 minutes. It calls `spelling.yml` as the job `spelling`,
  over `README.md`, `.github`, `scripts`, `docs`, `CHANGELOG.md` and `changelog`, and over the
  root's `tsconfig.json`, `prettier.config.js`, `eslint.config.js`, `package.json` and `ruff.toml`.
  It leaves out `package-lock.json`, which npm writes. `ci` runs where the job `spelling` failed too
  and fails at its last step where that job did not pass, since a job that a failed need skips
  reports as skipped, which passes: so `ci` passes only where both pass. `ci` counts a `spelling`
  job that did not run as not passed, so the switch `WORKFLOW_SPELLING` is for callers. The tests of
  the shared files install the package into a sample project on the runner's Node and npm, take
  the tools from the npm registry at the versions of `package-lock.json`, and are skipped only
  where Node or npm is missing.
- **`.github/workflows/release.yml`** tags a release of this repository and publishes its GitHub
  release, as the workspace's repositories release, check `release`. It runs on a push to `main`
  that changes `package.json` and on a dispatch. No file calls it, since it is no reusable workflow.
  Permissions: `contents: read`. Its one job alone gets `contents: write`, for the tag and the
  release. No variable switches it.

  The job reads the version of `package.json` and its section `## [<version>] - <date>` of
  `CHANGELOG.md`. Where the tag `v<version>` is missing, it sets an annotated one and pushes it, and
  where the GitHub release is missing, it then publishes it with that section as its notes. Where
  both stand, or the version has no section, it does nothing and passes.

  - **The commit** that gets the tag is the one that brought the version: the newest first parent of
    `main` whose `package.json` holds it where its own first parent's does not. On the push of a
    release's merge it is that merge. A dispatch on `main` serves a release that got no tag, such as
    one whose section had no date yet, and leaves the merges after it out of the tag.
  - **A tag without its release** is what a run leaves that fails once the tag is pushed. The next run
    on `main`, such as a dispatch, publishes the release and leaves the tag as it is.
  - **The branch** is `main`, on a push and on a dispatch alike. A dispatch on another one starts
    no job.
  - **No guess**: where a `package.json` among those first parents does not parse, or the checkout
    holds a part of the history alone, the run fails before it sets a tag.
  - **The token** stays in the job's checkout, the only one here that keeps it, since the push of
    the tag needs it. No other action runs, and the runner's `python3` reads the files.
  - **The tag** serves the repositories that take the npm package alone (ADR-0002). Every caller
    goes on calling the reusable workflows at `main`.

  The job times out after 5 minutes.

Every action in the workflows is pinned to a commit SHA with its version in a comment, written as
the action's own tags write it, with or without the `v`. It is the one comment a workflow file of
this repository carries: what a workflow does, and why, stands in this README. `setup-uv` installs
a pinned uv, the review runs a pinned `anthropic`, and the spelling check a pinned codespell.

## Wiring and check contexts

The reusable workflows carry `on: workflow_call` alone (C58, 2026-11-03): a repository calls
them as jobs from workflows of its own beside `ci.yml`, one trigger file for each check (the
trigger files, below). A repository that has not taken the trigger files calls them from one
workflow, a coordinate root's `.github/workflows/gates.yml` or an sdk source's
`organization.yml`. On this repository's own pull requests only `spelling.yml` runs, called by
`ci.yml`.

From coordinate-core 0.7.6 and sdk-template 0.3.4 on, the caller of `spelling.yml`,
`conventions.yml` and `adr-index.yml` runs on `pull_request` with the types `opened`,
`synchronize`, `reopened` and `edited`. A caller's `on: pull_request` without `types` runs on the
first three only, and `edited` matters to the review, since the description is judged and a
change of the title or of the base arrives as `edited`. An edit starts the review only, so the
trigger files `spelling.yml` and `adr-index.yml` below run on the first three types and the
trigger file `conventions.yml` on all four. A caller runs on no label (C57):
GitHub starts a workflow on a label of any name and reports a head's checks from its newest
run, so the run of a label could stand for the head. A label set
after the opening, `release` among them, counts from the next push or edit, whose run judges as
the run of a push does where the label changed the kind of pull request. In a repository that has
not taken the trigger files, the jobs of its `gates.yml` or its `organization.yml` carry no `if:`,
so each run reports every check. In both wirings the review's gate decides in its own condition,
under `conventions.yml` above, and the check `conventions / conventions` reports skipped and
passing on a pull request that condition skips
(https://github.com/xippios/.github/issues/47) or that the Gate passes without a review
(https://github.com/xippios/.github/issues/172).

| Workflow | Caller job | Check context |
| --- | --- | --- |
| `spelling.yml` | `spelling` | `spelling / spelling` |
| `conventions.yml` | `conventions` | `conventions / conventions` |
| `conventions.yml` | `conventions` | `conventions / gate` |
| `conventions.yml` | `conventions` | `conventions / names` |
| `conventions-range.yml` | `range` | `range / range` |
| `conventions-range.yml` | `range` | `range / gate` |
| `adr-index.yml` | `adr-index` | `adr-index / adr-index` |

A context joins the caller's job id and the callee's job name, so a required check names the
slash-joined context and a caller keeps the job ids above.

The caller passes the review its secrets by name, never `secrets: inherit`: `ANTHROPIC_API_KEY`,
and `DOCUMENTS_READ_TOKEN`, which the review needs only in a private repository whose README lists
a private repository's document (the read token under `conventions.yml` above). A trigger file fills
`DOCUMENTS_READ_TOKEN` from the secret that its workspace keeps for reading its private
repositories, as the web workspace does from `WEB_READ_TOKEN`, and a repository that reads no
private document leaves the line out, which reads as none. A workspace that reads them through a
GitHub App passes the app's two secrets in that line's place, `DOCUMENTS_READ_APP_CLIENT_ID` and
`DOCUMENTS_READ_APP_PRIVATE_KEY`, and the review mints the token (the token from an app, under
`conventions.yml` above).

Where a private repository's README links a document that GitHub does not find and no token reached
the check, the review judges nothing, and the line that ends it names `DOCUMENTS_READ_TOKEN`, and an
app's two secrets as the other way to fill it, beside the document's link
(https://github.com/xippios/.github/issues/209). A caller grants the permissions the
workflow it calls asks for; a caller that grants less fails at the start.

### The trigger files

A repository takes part in a check by one small workflow file of its own, its trigger file,
named as the central workflow of its check (https://github.com/xippios/.github/issues/102,
https://github.com/xippios/.github/issues/107). It names the events, the permissions and the
secrets and calls this repository at `main`, so the logic stays here and a change of it reaches
every caller with its merge. The presence of a trigger file switches its check on. Where a
repository requires a check, the requirement goes before the file does. A `gates.yml` and an
`organization.yml` call the workflows as before until their repository takes the trigger files
with an adoption, and both wirings report the check contexts of the table above.

The trigger file `conventions.yml` runs on a pull request's four types, on a push to `main` and
on a dispatch. Its job `conventions` calls `conventions.yml` on a pull request, and its job
`range` calls `conventions-range.yml` on every other event. Each job carries one condition, the
name of the event and the switch `WORKFLOW_CONVENTIONS`, which is on unless the variable is
`off`: GitHub reads the repository's variable over the organization's and compares without
case. So a pull request shows one skipped `range`, a push or a dispatch one skipped
`conventions`, and on `off` neither job calls its workflow. Both jobs pass `ANTHROPIC_API_KEY`
by name and leave the read token's line out, as a repository that reads no private document
takes the file; a workspace whose repositories read private documents adds one line under each
job's `secrets:`, filled from its own secret, as the web workspace's files do with
`DOCUMENTS_READ_TOKEN: ${{ secrets.WEB_READ_TOKEN }}`. A repository's
`.github/workflows/conventions.yml`:

```yaml
name: Conventions

on:
  pull_request:
    types: [opened, synchronize, reopened, edited]
  push:
    branches: [main]
  workflow_dispatch:

permissions:
  contents: read

jobs:
  conventions:
    if: github.event_name == 'pull_request' && vars.WORKFLOW_CONVENTIONS != 'off'
    uses: xippios/.github/.github/workflows/conventions.yml@main
    permissions:
      contents: read
      pull-requests: write
      checks: read
    secrets:
      ANTHROPIC_API_KEY: ${{ secrets.ANTHROPIC_API_KEY }}

  range:
    if: github.event_name != 'pull_request' && vars.WORKFLOW_CONVENTIONS != 'off'
    uses: xippios/.github/.github/workflows/conventions-range.yml@main
    permissions:
      contents: read
      pull-requests: write
      checks: read
      issues: read
    secrets:
      ANTHROPIC_API_KEY: ${{ secrets.ANTHROPIC_API_KEY }}
```

A workspace whose repositories read private documents through a GitHub App adds two lines under each
job's `secrets:` in place of the read token's one, filled from the two secrets that it keeps for the
app:

```yaml
      DOCUMENTS_READ_APP_CLIENT_ID: ${{ secrets.EXAMPLE_APP_CLIENT_ID }}
      DOCUMENTS_READ_APP_PRIVATE_KEY: ${{ secrets.EXAMPLE_APP_PRIVATE_KEY }}
```

The trigger files `spelling.yml` and `adr-index.yml` run on a pull request's opening, push and
reopening, the types `opened`, `synchronize` and `reopened`, since an edit starts the review
only. Each has its one job under the job id that keeps its check context and carries no
condition, since the workflow it calls carries its switch (the switch, below). A root's
`.github/workflows/spelling.yml`:

```yaml
name: Spelling

on:
  pull_request:
    types: [opened, synchronize, reopened]

permissions:
  contents: read

jobs:
  spelling:
    uses: xippios/.github/.github/workflows/spelling.yml@main
    with:
      paths: rules docs/style docs/adr docs/adr.md docs/adr.json docs/reports README.md CLAUDE.md .claude workspace.toml labels.yml
```

A repository's `.github/workflows/adr-index.yml`:

```yaml
name: ADR index

on:
  pull_request:
    types: [opened, synchronize, reopened]

permissions:
  contents: read

jobs:
  adr-index:
    uses: xippios/.github/.github/workflows/adr-index.yml@main
```

### The switch

A variable `WORKFLOW_<NAME>` with the values `on` and `off` switches a workflow that carries a
switch (https://github.com/xippios/.github/issues/111, as the human amended it on 2026-11-22):
GitHub reads the calling repository's variable over the organization's, a called workflow reads
its caller's, and the workflow is on where neither sets one. Only `off` switches it off, compared without case,
and any other value leaves it on. Of the workflows of this repository, four carry a switch and
two never do.

- **A switch**: `spelling.yml` and `adr-index.yml` carry theirs in their job's condition,
  `vars.WORKFLOW_SPELLING != 'off'` and `vars.WORKFLOW_ADR_INDEX != 'off'`, so on `off` no runner
  starts and the check reports as skipped and passing. The review's two, `conventions.yml` and
  `conventions-range.yml`, carry its switch `WORKFLOW_CONVENTIONS` in the trigger file
  `conventions.yml` above, in the condition of each of its two jobs, so on `off` neither is called
  and `conventions / conventions` reports nothing.
- **No switch**: `ci.yml` carries no switch and gets none, since it proves a change before it
  merges. `release.yml` carries none either, since it tags a release that has merged. Neither of
  the two reads a variable, so no value of a repository or of the organization skips it. Such a
  workflow goes by a pull request that removes its file. `ci.yml` calls `spelling.yml`, and `ci`
  fails where this repository's switch skips that job (the entry of `ci.yml`, above).

## Running the checks locally

The checks of this repository, as `ci` runs them:

```sh
uvx ruff@0.17.1 check scripts && uvx ruff@0.17.1 format --check scripts
uv run --no-project --with pytest==9.1.1 --with anthropic==2.3.0 --with codespell==2.4.3 pytest scripts/tests -q
uvx --from actionlint-py==1.7.12.25 actionlint
uvx --no-config codespell@2.4.3 --builtin en-GB_to_en-US \
  --regex '[A-Z]?[a-z]+|[A-Z]+(?![a-z])' --check-hidden --skip .git \
  --ignore-words-list cancelled -- README.md .github scripts docs CHANGELOG.md changelog \
  tsconfig.json prettier.config.js eslint.config.js package.json ruff.toml
```

They run at the root of the clone. The last is the job `spelling`, the codespell line of
`spelling.yml` over the paths that `ci.yml` hands it.

`ci` runs actionlint with the runner's shellcheck; locally, add it with
`uvx --from actionlint-py==1.7.12.25 --with shellcheck-py sh -c actionlint`. The tests of the
shared files run on Node and npm and need a reachable npm registry, as in `ci`.

## Running the review locally

A dry run clones the pull request into a temporary directory (or `--workdir`, kept), prepares
the material as the workflow does, the documents from the clone's `origin/main`, which also
stands for the default branch from which the pull request's own commits are told (`--main`
names another ref for both), and a pull request labeled `release` or titled `<version>
Release` on its release's range, with its version, a first release on the commits of its
package, and runs the review. On a pull request
that merged, whose head the default branch already holds, the pull request's own commits are
read from the merge base of its base and its head, so the judge is told the commits that a
run on the open pull request was told. It then
prints the summary line and the findings, each with the document it goes
against. A README that links no documents ends it there, green, as in the workflow. It reads
the run before from the check's last comment as the workflow does, since that comment is the
workflow token's whatever `gh`'s login, and posts nothing. A dry run of a merged pull request
without `--earlier` reads no run before, since the check's last comment on it may be the range's,
which the run on its merge commit wrote and which the Gate never reads, as it skips a merged pull
request; the dry run says so. `--earlier <file>` takes the verdict
file that an earlier dry run wrote with `--out`, which names the pull request and the head
that run judged, and stands for the check's comment, so a dry run judges as a later run before
any comment carries the hidden line. It refuses, before any clone, the file of a run that
returned no verdict and that of another pull request. It prints the states, the marks and the tests as the comment shows them, after the
findings, and then the runs that the comment would keep (the log and the runs kept, above). `--edited body` or `--edited title`, or both, plays an edit of the pull request that
changed them, which the run of that edit judges as it would (an edit, under `conventions.yml`
above): with `--earlier` on the head that the pull request now has, an edit of the description
judges the description alone in one short call, and an edit of the title alone of a release pull
request makes no call and prints the verdict that stands. It takes the run before as one that
judged the base, the kind and the version that the pull request now has, and another title or
description where it plays an edit of it. Where the edit it plays judges as a push does, as where `--earlier` names
another head, the dry run says so and stops before the judge, exit status 2, since a dry run
without `--edited` is that review. Both forms below look for the judged commit to build on as the workflow does: each
reads the runs before with gh's login and prints which judged commit it builds on, or that it
builds on none and why, before the review starts. It needs
`gh` signed in, whose login stands for the workflow's token, and a `DOCUMENTS_READ_TOKEN` in the
environment of the command is read as a private caller's workflow reads its token, stored or from
an app, whatever the repository's visibility, since a dry run posts nothing. It mints no token
itself. It needs the key in the environment of that one command, never on disk or in the shell's
history, and tries a value of several lines key by key as the workflow does: `read -rs` prompts for
one key without echo:

```sh
read -rs K && ANTHROPIC_API_KEY="$K" uv run --no-project \
  --exclude-newer 2026-10-29T00:00:00Z --with anthropic==2.3.0 \
  python <this clone>/scripts/conventions.py dry-run --repo xippios/<repo> --pr <n>
unset K
```

`--commit <sha>` in place of `--pr <n>`, a full commit SHA, clones the repository at that
commit and judges its range as the job `range` does: from the last release tag reachable from
it, or, where none is, what the commit changed against its first parent, with no pull request,
no description and no checks.
It prints the summary line and the findings, posts nothing and takes no `--earlier`. No workflow
can call a changed job `range` before its merge, so this is how a change of it is seen first:

```sh
read -rs K && ANTHROPIC_API_KEY="$K" uv run --no-project \
  --exclude-newer 2026-10-29T00:00:00Z --with anthropic==2.3.0 \
  python <this clone>/scripts/conventions.py dry-run --repo xippios/<repo> --commit <sha>
unset K
```

`--model`, `--effort` and `--max-turns` change the judge, its effort and the turn cap;
`--out` also writes the verdict file. Exit status: 0 `ready`, 1 `not ready`, 2 no
verdict.

## Changing this repository

A change here is a branch and a pull request, which `ci` checks (the checks, above). A pull
request that changes `conventions.py` is checked by `ci` and the dry run above; the review no
longer runs on this repository's own pull requests (C58). The documents the review judges by
are each repository's own, listed in its README's `## Documents` (C80), so nothing here decides
what the review holds a repository to, but for the names (under `conventions.yml` above): `BINDS` in
`scripts/names.py` copies what binds sdk-core from its ADR-0065, decision 5, and sets what binds
sdk-template by the row https://github.com/xippios/.github/issues/169, and nothing keeps it in step
with either repository. A change of what binds in sdk-core or sdk-template reaches `BINDS` by a
row in this repository and the pull request that changes the list.

A change of a shared file reaches a repository with the release whose tag it lists, never with the
merge. `package.json` ships the three files alone, but npm adds the manifest and this README to
every package it packs. After a change of its dependencies, `npm install --package-lock-only` writes
`package-lock.json` again.

A design decision is a record, `docs/adr/NNNN-<slug>.md`, cited here as `ADR-NNNN`. Once the
question that decides it is closed,
`coordinate adr new --worktree <path> --title "…" --question <ref>` writes the record with its
number and its status line, and the index with it. The context, the decision and the
consequences are written by hand.

A record is amended once the question that amends it is closed.
`coordinate adr amend ADR-NNNN --worktree <path> --question <ref>` writes the amendment on the
status line, and the index with it. The change of the text is written by hand, with a sentence that
opens with `Amended` and names the question.

The index is `docs/adr.md` for people and `docs/adr.json` for machines, and no one edits either by
hand. After a change of a record's title or status line, `python3 -I scripts/adr_index.py` writes
both again, and the scripts' tests, which `ci` runs, fail while either differs from the records.

`scripts/adr_index.py` is a copy of the coordinate workspace's own script, byte for byte, since
`coordinate adr new` refuses a checkout without the script and runs no other version of it. No
template renders this repository, so a new version arrives as a pull request that copies it, and
the copy is never changed here. It writes this repository's index alone: the job of
`adr-index.yml` runs its caller's own script.

### The changelog and the release

A pull request that changes more than the documentation brings its entry of the changelog as a
fragment, one file for each change, in the form that `changelog/README.md` gives.
`coordinate pr new` refuses one of this repository without a fragment, unless
`--no-changelog "<reason>"` says why its users see no change.

This repository releases as the workspace's repositories release. A pull request titled
`<version> Release` sets the version and brings its section, and on its merge `release.yml` (its
entry, above) tags the commit and publishes the GitHub release. No one pushes a tag by hand.

The pull request of a release changes four files and the folder of the fragments:

- **`package.json` and `package-lock.json`** carry the version, the lock in two places.
  `npm version <version> --no-git-tag-version` writes it into both files.
- **`CHANGELOG.md` and `changelog/`**: `coordinate changelog assemble <version> --worktree <path>`
  writes the section from the fragments and removes them.
- **`README.md`** names the tag in the line by which a repository takes the package (how a
  repository takes them, under the shared files above).

The scripts' tests, which `ci` runs, fail while the lock, the changelog or this README stands at
another version than `package.json`. Before the first release that version is `0.0.0`, which has no
section and no tag.
