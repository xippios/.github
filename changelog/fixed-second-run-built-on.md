- Where the commit that a pull request's conventions review builds on was judged a second time with other findings, the
  review gives those findings their states too, in place of taking the second run for the first. A repository whose CI
  runs the check gets this with its next run, with no change of its own. On a pull request that is already open, one run
  may state a finding twice, since the comment before it does not tell the two runs apart.
  (https://github.com/xippios/.github/issues/206)
