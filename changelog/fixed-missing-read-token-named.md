- Where a private repository's README links a document that GitHub does not find and no read token reached the
  conventions review, the line that ends the review names the missing secret, `DOCUMENTS_READ_TOKEN`, beside the
  document's link. A repository whose CI runs the check gets the line with its next run, and fills the secret in its
  trigger file as the README's wiring says. The review still judges nothing where a document was not read.
  (https://github.com/xippios/.github/issues/209)
