# Changelog

Each release of this repository has its section here, `## [<version>] - <date>`, in the format of
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/). The section is the text of the version's
GitHub release. The entries of the next release wait as fragments under `changelog/`, as its
[README](changelog/README.md) says.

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
