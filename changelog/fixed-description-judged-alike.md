- The conventions review asks for the same checks of a pull request's description after a push and after an edit, so an
  edit no longer blocks a release on a check that the full review never made. Where the run after an edit still judges
  the description otherwise than the run before, its comment says so and why, on the new lines `Not read:`, `New:` and
  `Blocks now:`. A repository whose CI runs the check gets both with its next run, with no change of its own.
  (https://github.com/xippios/.github/issues/207)
