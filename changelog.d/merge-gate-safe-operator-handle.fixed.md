- `repo-captain`'s `scripts/merge-gate.py` no longer refuses an `--operator`
  login that GitHub's personal-username rules would reject. Enterprise
  Managed User logins with underscores or more than 39 characters, and
  bracketed handles such as `app[bot]`, now pass through unchanged and are
  compared exactly against the login GitHub's GraphQL API reports. The gate
  still refuses, before any GitHub read, a value that is empty, starts with a
  hyphen or other punctuation, or contains whitespace, non-ASCII characters,
  or shell metacharacters. A GitHub App acting as the operator must still be
  named by its GraphQL login, which has no `[bot]` suffix.
