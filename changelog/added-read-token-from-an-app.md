- The conventions review reads a private repository's documents through a GitHub App, where the caller keeps no read
  token. The caller passes the app's client ID and its private key in its trigger file, as
  `DOCUMENTS_READ_APP_CLIENT_ID` and `DOCUMENTS_READ_APP_PRIVATE_KEY` under each job's `secrets:`, and the job mints a
  token that reads contents alone and is revoked as the job ends. A caller that passes `DOCUMENTS_READ_TOKEN`, or that
  reads no private document, changes nothing.
  (ADR-0003, https://github.com/xippios/.github/issues/251)
