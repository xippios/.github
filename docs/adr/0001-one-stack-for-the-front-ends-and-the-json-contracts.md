# ADR-0001: One stack for the front ends and the JSON contracts

Status: Accepted · Date: 2026-12-25 · Decided by https://github.com/xippios/coordinate/issues/181 · Amended 2026-12-25 by https://github.com/xippios/.github/issues/214

## Context

No single stack for the organization's front ends and JSON contracts stood on the record. One stack
keeps what is learned in one project usable in the next, and lets a component or a schema move
between projects.

The row https://github.com/xippios/.github/issues/210 lists the stack. The human took it as filed,
with its runtime dated, on https://github.com/xippios/coordinate/issues/181 on 2026-12-22.

## Decision

The stack binds every repository of the organization with a front end or a JSON contract. Every
choice below serves the reason that the context gives, and one with a further reason names it.

- **Runtime.** Node 22 LTS stays until the move to Node 24. Every repository makes that move
  together, at a date before 2027-04-30, when Node 22's support ends
  (https://github.com/nodejs/Release).
- **Packages.** npm, with `package-lock.json` committed and `npm ci` in CI. npm ships with Node, and
  Corepack no longer does from Node 25 on
  (https://nodejs.org/download/release/v25.8.0/docs/api/corepack.html).
- **Language.** TypeScript. Laravel's own starter kits include it with Vue 3
  (https://laravel.com/starter-kits).
- **Build.** Vite 8.
- **CSS.** Tailwind CSS 4, which the same starter kits include. The stack holds no rule on colors,
  whose names and values are each project's. Amended by
  https://github.com/xippios/.github/issues/214: the names of the theme's tokens left this record,
  since the stack is the tool chain alone.
- **Tests.** Vitest.
- **Lint and format.** ESLint and Prettier.
- **Contracts.** Zod 4, emitted as JSON Schema 2020-12. Python's `jsonschema` and PHP's
  `opis/json-schema` both read that version, so a contract written once in TypeScript serves each
  language without Node at run time.
- **Pages that a server writes.** Blade with Alpine.js 3, since Alpine.js serves the pages that
  Blade writes.
- **Single-page apps.** Vue 3 with vue-router. Laravel's own starter kits include Vue 3 with
  TypeScript and Tailwind CSS 4 (https://laravel.com/starter-kits).
- **Shared configuration.** Where a shared configuration serves the stack, it stands in this
  repository beside `ruff.toml`: a base `tsconfig.json`, and the configuration of Prettier and
  ESLint.

## Consequences

- Each repository's move to the stack is tracked in that repository. The first one that follows it
  does so by https://github.com/xippios/ui-core/issues/4.
- This record sets no date for the move to Node 24. It is one date for every repository, before
  2027-04-30.
- This record brings no configuration file. The row https://github.com/xippios/.github/issues/210
  stays open until the base `tsconfig.json` and the configuration of Prettier and ESLint stand
  beside `ruff.toml`.
