- The workflow `release.yml` tags each release of this repository as `v<version>` once its pull request is merged, and
  publishes the GitHub release. The notes are the release's section of `CHANGELOG.md`, which starts with this release.
  The tag serves the package alone, so a repository that calls a workflow keeps calling it at `main`.
  (ADR-0002, https://github.com/xippios/.github/issues/222)
