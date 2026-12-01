# Skill Eval conformance checks

Run `python3 -I tests/evals/fixtures/run-eval-checks.py` from the repository
root. The gate stages every suite with the shared manifest and a stub npm
installer, checks both workspaces, and exercises the launcher with a local
Promptfoo stub. It checks the actual child environment and exit status.
The suite checks replay saved answers and inspect case-specific fixture data.

The runner also breaks selected staging, configuration, isolation and grading
rules in a disposable repository and verifies that the offline checks catch
each change. [Record tests](fixtures/check-record.py) use synthetic result and
session files to check identity matching, privacy and hash sensitivity.

For one suite, run `node scripts/evals/check-fixtures.mjs <suite>`.
