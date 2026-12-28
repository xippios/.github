- The conventions review replaces a GitHub installation token of the stateless form, `ghs_<app>_<JWT>`, whole in its
  lines, its job summary and its comment, as it replaces a token of the older form. It also replaces the tokens that its
  step holds by their value, and a value of fewer than 8 characters now stays, a line of `ANTHROPIC_API_KEY` included,
  which it replaced at any length before. A repository whose CI runs the check gets this with its next run, with no
  change of its own.
  (https://github.com/xippios/.github/issues/257)
