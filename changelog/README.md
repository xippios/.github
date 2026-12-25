# The entries of the next release

A fragment is the entry of one change in [CHANGELOG.md](../CHANGELOG.md), and the pull request that
makes the change adds it. It is the file `changelog/<group>-<slug>.md`, whose group is `added`,
`changed`, `fixed`, `removed`, `security` or `breaking`.

- **What it says.** One bullet tells the change as a user of this repository sees it: a repository
  that takes the package, calls a workflow or follows a record. Its first sentence says what
  changed, and at most two more say how it is used or what it replaces.
- **How it ends.** Parentheses close the bullet with its citations, a record as `ADR-NNNN` and an
  issue by its URL.
- **Its lines.** A line holds at most 120 characters, its URLs not counted. A line that continues
  the bullet is indented by two spaces.
- **What a repository does by hand.** A line `  - Hand-apply: <text>` under the bullet says it,
  where a repository that takes the release has something to do.

`coordinate style record/changelog` prints the whole form. The release writes the fragments into its
section, by group in the order above and the newest first, and removes them. This file stays and
keeps the folder.
