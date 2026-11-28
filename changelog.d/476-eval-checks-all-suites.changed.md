- Extend `tests/evals/fixtures/run-eval-checks.py` to register `repo-captain`
  and `reviewing-prs` in `REQUIRED_SUITES`, run negative mutation checks across
  every discovered Skill Eval suite, and enforce `evals/*/package.json`
  `dependencies` parity against `evals/_template/package.json` with mutation
  coverage. Update `tests/evals/README.md` to document full discovered-suite
  coverage and loud failure on non-template config formatting.
