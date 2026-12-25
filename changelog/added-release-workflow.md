- The workflow `release.yml` tags each release of this repository as `v<version>` once its pull request is merged, and
  publishes the GitHub release from the release's section of `CHANGELOG.md`. A tag whose release is missing gets it
  from the next run. The tag serves the package alone, so a caller of a workflow keeps calling it at `main`.
  (ADR-0002, https://github.com/xippios/.github/issues/222)
