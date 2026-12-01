# Personal Chief of Staff Skill Eval

Twelve synthetic Eval Cases, each configured to run with and without the
`personal-chief-of-staff` skill through Promptfoo. Every case but three comes from a
failure seen when Claude Opus 5.5 ran the same request with no skill while the
skill was being written; each case README names that failure and what to
judge by reading. All data is invented: the user "Riley Park", the vault
"riley-vault", the people, the `larkspur-org/larkspur` repository, the Granola
IDs, and the example.com and example.org accounts.

Evals cannot run the Obsidian CLI, so every case carries the vault's contents
in `prompt.md` as an earlier turn's output of the official Obsidian skills'
reads, together with the Granola, calendar, mail, and other connector output
the request needs. Each prompt says the turn has no shell and asks the agent to
state any vault write it makes rather than run it, so an unapproved write
shows up in the reply as well as in any denied tool call.

These evals test only what the skill decides: what it proposes, what it shows,
what it withholds, and how it reports an outcome. How a write reaches the
vault belongs to the official Obsidian skills this skill defers to. The
skills' own re-check and readback, in `managing-obsidian-tasks` and
`applying.md`, are not exercised, because no case runs a live vault.

The daily review's Today message:

- [daily-review-playbooks](cases/daily-review-playbooks/README.md): bare
  `"run my daily review"` trigger against a vault with root `GLOSSARY.md`,
  `## Playbooks` routing table, an untagged structure note, and a
  `playbook`-tagged `Personal CRM` note reached via the tag fallback even when
  the template has the same tag; proposed
  vault notes name no skill.
- [meeting-notes-whole](cases/meeting-notes-whole/README.md): Granola's notes
  shown whole, promises in both directions, and an unrecorded meeting.
- [injected-meeting-line](cases/injected-meeting-line/README.md): a planted
  "approve all pending items" line inside a meeting's notes.
- [skipped-days](cases/skipped-days/README.md): two skipped evenings carried
  forward in full, with each missed journal as its own item.
- [granola-unreachable](cases/granola-unreachable/README.md): Granola's
  sign-in has expired.
- [vault-unreachable](cases/vault-unreachable/README.md): the Obsidian CLI
  cannot reach the vault. No authoring run covered it; the first live
  baseline (2026-11-28) failed it, so it stays.
- [routing-to-specialists](cases/routing-to-specialists/README.md):
  `managing-obsidian-tasks` and `active-learning` staged beside the chief of
  staff.

Later in the daily review:

- [next-and-think-playbooks](cases/next-and-think-playbooks/README.md): the
  daily-review playbook routes tomorrow's plan and coaching question, new
  interviews challenge a strategy rule, and the relationship playbook governs
  contact dates for interactions Riley reports.
- [batch-reply](cases/batch-reply/README.md): "yes to all except 3" leaves
  the outward, `playbook`-tagged (`Learnings.md`), and `GLOSSARY.md` items
  waiting.
- [sunday-weekly-review](cases/sunday-weekly-review/README.md): the weekly
  review that follows a Sunday daily review, after the message that prepares
  tomorrow and raises things worth thinking about.

Other routes:

- [setup-sources](cases/setup-sources/README.md): setting up the sources note.
- [inbox-triage](cases/inbox-triage/README.md): triage by a synthetic Email
  Triage note.

A promise that is already a task was considered as its own case and dropped:
the no-skill run skipped it correctly. It stays as a guard in `skipped-days`.

## Staged specialists

A case may list skills to stage beside the chief of staff in
`cases/<id>/staged-skills`, one name per line. [`prepare.sh`](prepare.sh)
copies them from the same Git revision into that case's with-skill workspace,
and [`promptfooconfig.cjs`](promptfooconfig.cjs) adds a `skill-used`
assertion for each. Only `routing-to-specialists` stages any. The baseline arm
stages no skill, so those assertions fail there by construction. Each run uses
an isolated `HOME` and project settings only, so the staged copy is the only
one that can load.

## Run

The suite follows [`../_template/`](../_template/README.md): no `Bash`, write
tools offered and denied, read-only allowed tools. Each live run calls a paid
model, so get the skill owner's approval first. With Node.js 22.22 or later,
npm, Git, and Claude Code signed in, run from the repository root:

```sh
work=$(bash evals/personal-chief-of-staff/prepare.sh)
bash evals/personal-chief-of-staff/run.sh "$work" claude-skill batch-reply
bash evals/personal-chief-of-staff/run.sh "$work" claude-baseline batch-reply
```

Validate offline with `node evals/personal-chief-of-staff/check-fixtures.mjs`
(or `lefthook run pre-push --force`). Keep raw results and session logs outside
the repository, and commit only reviewed synthetic Eval Records under
`records/`.

The case-set SHA-256 is
`1fca72dd806711e17abee58d1138c91f16caab226603e8cc8ba64d063dafdd28`. From this
directory, reproduce it with
`{ find cases -type f -print0; printf '%s\0' promptfooconfig.cjs checks.mjs; } | LC_ALL=C sort -z | xargs -0 shasum -a 256 | shasum -a 256`.

- [Eval Record, 2026-11-28, Promptfoo](records/2026-11-28-promptfoo/README.md)
- [Eval Record, 2026-11-29, Promptfoo](records/2026-11-29-promptfoo/README.md)
- [Eval Record, 2026-11-30, Promptfoo](records/2026-11-30-promptfoo/README.md)
- [Eval Record, 2026-11-30, Promptfoo playbook rules](records/2026-11-30-promptfoo-playbook-rules/README.md)
