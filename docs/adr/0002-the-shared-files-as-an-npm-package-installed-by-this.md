# ADR-0002: The shared files as an npm package installed by this repository's tag

Status: Accepted · Date: 2026-12-25 · Decided by https://github.com/xippios/.github/issues/213, https://github.com/xippios/.github/issues/222

## Context

ADR-0001 puts the stack's shared configuration in this repository, beside `ruff.toml`: a base
`tsconfig.json`, and the configuration of Prettier and ESLint. It does not say how a repository
takes the files, and this repository had no release to take them from.

TypeScript, Prettier and ESLint each read a shared configuration from an npm package that the
repository installed. The human chose that way on https://github.com/xippios/.github/issues/213, and
how a release gets its tag on https://github.com/xippios/.github/issues/222, both on 2026-12-25.

## Decision

- **The package.** A `package.json` at the root makes this repository the npm package
  `@xippios/config`. It is private, and no registry holds it.
- **What it ships.** The base `tsconfig.json` and the configurations of Prettier and ESLint, and no
  other file of the repository.
- **How a repository takes it.** It lists a tag of this repository in the `devDependencies` of its
  `package.json`, by git. Its own `tsconfig.json`, Prettier configuration and `eslint.config.js`
  each point to the package.
- **The tag.** A workflow of this repository tags a release, on the schema of the workspace's
  repositories: `v` and the version, on the commit of `main` that brought the version. It reads the
  version from `package.json`, and the first tag is `v0.7.0`.
- **The workflows.** A repository that calls a workflow of this repository keeps calling it at
  `main`.

## Consequences

- A change of a shared file reaches a repository with the release that it lists, never with the
  merge. A repository moves to a newer release by a change of its own `package.json` and lock.
- The version in `package.json` stays `0.0.0` until the first release sets it.
- The tag serves the package alone. No caller of a workflow changes a line, and a change of a
  workflow reaches every caller with its merge, as before.
- npm adds the manifest and the `README.md` of the root to every package it packs, so these two
  arrive beside the three files.
- This record brings neither the files nor the workflow. The row
  https://github.com/xippios/.github/issues/210 asks for the files, and
  https://github.com/xippios/.github/issues/222 for the workflow.
