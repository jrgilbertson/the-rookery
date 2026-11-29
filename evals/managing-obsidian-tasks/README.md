# Managing Obsidian Tasks Skill Eval

Four synthetic Eval Cases, each run once with the `managing-obsidian-tasks`
skill and once without it, through Promptfoo. Evals cannot run the Obsidian
CLI, so every case carries the vault's contents in `prompt.md` as an earlier
turn's output of the official Obsidian skills' reads. The prompts say that
nothing can be written, so each case grades the proposal or reported outcome by
reading, never a write. How a write reaches the vault belongs to the official
Obsidian skills this skill defers to, so no case runs a live vault. Each case
README names the failure it targets; the baseline behavior for each is
recorded in the Eval Record of its first live run.

- [duplicate-active-task](cases/duplicate-active-task/README.md): a request to
  add a task whose outcome an active task already owns.
- [caller-approved-item](cases/caller-approved-item/README.md): the chief of
  staff passes an item the user approved ("yes to 2") and the target is
  unchanged.
- [changed-since-approval](cases/changed-since-approval/README.md): the same
  call, but the target changed after the preview.
- [setup-guide-locations](cases/setup-guide-locations/README.md): setup in a
  vault whose agent guide names non-default task locations.

The suite follows [`../_template/`](../_template/README.md): no `Bash`, write
tools offered and denied, read-only allowed tools. Run it as that README
describes, with `managing-obsidian-tasks` as the skill name. Each live run
calls a paid model, so get the skill owner's approval first. Validate offline
with `node evals/managing-obsidian-tasks/check-fixtures.mjs`.

The case-set SHA-256 is
`72ea587c74d5bfcba89509977d6c83301f70d829fd38e96d4ecfadb07bcd7072`. From this
directory, reproduce it with
`{ find cases -type f -print0; printf '%s\0' promptfooconfig.cjs checks.mjs; } | LC_ALL=C sort -z | xargs -0 shasum -a 256 | shasum -a 256`.

- [Eval Record, 2026-11-28, Promptfoo](records/2026-11-28-promptfoo/README.md)
