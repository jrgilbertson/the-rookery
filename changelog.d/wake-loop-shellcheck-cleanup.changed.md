- Quoted the six mid-line empty shell assignments in the `repo-captain` wake
  loop (`skills/repo-captain/scripts/wake-loop.py`) and removed dead ShellCheck
  suppressions from `test_wake_snippets_lint()`, omitting `-e` on `LOOP` and
  keeping `-e SC2154` only on the `wake-timer.md` shell snippets.
