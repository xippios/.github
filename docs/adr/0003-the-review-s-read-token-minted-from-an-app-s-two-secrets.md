# ADR-0003: The review's read token minted from an app's two secrets

Status: Accepted · Date: 2026-12-27 · Decided by https://github.com/xippios/.github/issues/252

## Context

The human chose this way for a caller that reads through an app on
https://github.com/xippios/study-template/issues/39. The human placed its build in the package
`.github 0.7.1` on https://github.com/xippios/.github/issues/252. Both answers are of 2026-12-27.

## Decision

- **The two secrets.** `conventions.yml` and `conventions-range.yml` take
  `DOCUMENTS_READ_APP_CLIENT_ID` and `DOCUMENTS_READ_APP_PRIVATE_KEY` beside
  `DOCUMENTS_READ_TOKEN`. Both are optional, and a caller passes them by name and together.
- **The mint.** Where the calling repository is private and the caller passes the two and no stored
  token, the job of the review mints a token from them. It does so by GitHub's own action
  `actions/create-github-app-token`, pinned by its commit.
- **The token's reach.** The token is asked for reading contents alone, in the repositories of the
  caller's owner that the app is installed on. The action revokes it as the job ends.
- **Where each goes.** The two secrets reach only the step that mints. The token reaches only the
  step that the stored token reaches.
- **Which way wins.** A stored token is read as before, with no mint. A public caller's two secrets
  read as none, as its stored token does, and so does one of the two alone.
- **A mint that fails.** The review judges nothing and its check fails. The workflow's token never
  stands in for the minted one.

## Consequences

- A caller that reads through an app stores no further token for the review. It passes the two
  secrets in its trigger file, which is that repository's own change.
- A caller that passes neither of the two changes nothing.
- The app has to be installed on each private repository whose document the caller's README lists,
  with the right to read its contents. Where it is not, the document is not read and the review
  judges nothing.
- A caller hands the app's private key to a workflow that it calls at `main`. A change of that
  workflow runs with the key from its merge on.
