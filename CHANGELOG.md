# Changelog

Each release of this repository has its section here, `## [<version>] - <date>`, in the format of
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/). The section is the text of the version's
GitHub release. The entries of the next release wait as fragments under `changelog/`, as its
[README](changelog/README.md) says.

## [0.7.1] - 2026-12-28

### Added

- The conventions review reads a private repository's documents through a GitHub App, where the caller keeps no read
  token. The caller passes the app's client ID and its private key in its trigger file, as
  `DOCUMENTS_READ_APP_CLIENT_ID` and `DOCUMENTS_READ_APP_PRIVATE_KEY` under each job's `secrets:`, and the job mints a
  token that reads contents alone and is revoked as the job ends. A caller that passes `DOCUMENTS_READ_TOKEN`, or that
  reads no private document, changes nothing.
  (ADR-0003, https://github.com/xippios/.github/issues/251)

### Changed

- The conventions review runs on Claude Opus 5.6, `claude-opus-5-6`, in place of Claude Opus 5.5, and keeps the
  effort `xhigh`. A repository whose CI runs the check gets the new judge with its next run, with no change of its
  own, since a caller runs the check at `main`.
  (https://github.com/xippios/.github/issues/211)

### Fixed

- The conventions review replaces a GitHub installation token of the stateless form, `ghs_<app>_<JWT>`, whole in its
  lines, its job summary and its comment, as it replaces a token of the older form. It also replaces the tokens that its
  step holds by their value, and a value of fewer than 8 characters now stays, a line of `ANTHROPIC_API_KEY` included,
  which it replaced at any length before. A repository whose CI runs the check gets this with its next run, with no
  change of its own.
  (https://github.com/xippios/.github/issues/257)
- Where a private repository's README links a document that GitHub does not find and no read token reached the
  conventions review, the line that ends the review names the missing secret, `DOCUMENTS_READ_TOKEN`, beside the
  document's link. A repository whose CI runs the check gets the line with its next run, and fills the secret in its
  trigger file as the README's wiring says. The review still judges nothing where a document was not read.
  (https://github.com/xippios/.github/issues/209)
- A merge that completes a package keeps its conventions review of the range where the gate let the range be judged and
  then could not read the repository's tags. No newer run of another commit cancels that review, and the gate's
  sentence names the read that failed. A repository whose CI runs the check gets this with its next run, with no change
  of its own.
  (https://github.com/xippios/.github/issues/202)
- Where the commit that a pull request's conventions review builds on was judged a second time with other findings, the
  review gives those findings their states too, in place of taking the second run for the first. A repository whose CI
  runs the check gets this with its next run, with no change of its own. On a pull request that is already open, one run
  may state a finding twice, since the comment before it does not tell the two runs apart.
  (https://github.com/xippios/.github/issues/206)
- The conventions review asks for the same checks of a pull request's description after a push and after an edit, so an
  edit no longer blocks a release on a check that the full review never made. Where the run after an edit still judges
  the description otherwise than the run before, its comment says so and why, on the new lines `Not read:`, `New:` and
  `Blocks now:`. A repository whose CI runs the check gets both with its next run, with no change of its own.
  (https://github.com/xippios/.github/issues/207)

### Removed

- The reusable workflow `site-tests.yml` leaves this repository, and no repository of the organization calls it. Each
  site runs its suite by the workflow of the same name in its host's repository.
  (https://github.com/xippios/.github/issues/143)

## [0.7.0] - 2026-12-25

### Added

- The workflow `release.yml` tags each release of this repository as `v<version>` once its pull request is merged, and
  publishes the GitHub release from the release's section of `CHANGELOG.md`. A tag whose release is missing gets it
  from the next run. The tag serves the package alone, so a caller of a workflow keeps calling it at `main`.
  (ADR-0002, https://github.com/xippios/.github/issues/222)
- The npm package `@xippios/config` ships the stack's shared files: a base `tsconfig.json` and the configurations of
  Prettier and ESLint. A repository lists it in its `devDependencies` by the tag of a release, and its own three files
  then point to the package. The README gives the lines, which install it with no SSH key and no token.
  (ADR-0002, https://github.com/xippios/.github/issues/213)
- One stack stands on the record for the organization's front ends and JSON contracts, and it binds every repository
  that has either. The record names the tool of each task, from the runtime and the language to the build, the tests,
  the contracts and the pages. Every repository moves from Node 22 to Node 24 together, at a date before 2027-04-30.
  (ADR-0001, https://github.com/xippios/.github/issues/210)
