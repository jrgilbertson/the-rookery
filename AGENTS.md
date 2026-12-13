# Repository Agent Guidance

## Private and generated artifacts

This is a public open-source repository. Its working directory holds only this
repository's own source, tests, docs, and configuration.

Put anything generated for the user rather than for the repo, along with its
supporting files (builders, renders, previews, inspection files, dependency
links), in a per-run temporary directory outside the working directory. Write
final artifacts only to an explicitly approved external or private destination;
the root `outputs/` and `tmp/` directories stay ignored strictly as a privacy
safeguard, while approved storage lives outside the working directory.

Before staging or committing, inspect all untracked paths and confirm that no
personal or business artifacts are present.

## Working artifacts

Keep plans, brainstorms, ideation, raw dogfood notes, and point-in-time reports
in the ignored working paths named in `.gitignore`. They may live for the life
of a worktree, but the final pull request and default branch must not contain
or depend on them. Preserve the outcome in its canonical home: code and tests
for behavior, an ADR for a lasting architectural choice, `docs/solutions/` for
a reusable learning, or [RELEASING.md](RELEASING.md) for operating and
shipping procedures.

Research is durable only when the repository will maintain it as a current
source. Keep temporary audits and findings with the issue, pull request, or
other reporting system. When a source issue exists, record material scope
changes and follow-up work there before merge; a routine completion summary or
copy of the plan is unnecessary.

## Documented solutions and vocabulary

Before creating, changing, evaluating, or retiring a skill, read
[SKILLS.md](SKILLS.md) for package requirements and [EVALS.md](EVALS.md) for
evaluation and evidence.

When editing `automations/*.md`, do not edit live Orca jobs from an unmerged
branch or pull request; follow the post-merge sync contract in
[automations/README.md](automations/README.md#set-up-a-scheduled-review).

When implementing or debugging, search `docs/solutions/` for relevant prior
solutions and read matches.

Read [GLOSSARY.md](GLOSSARY.md) for this project's shared vocabulary during
domain terminology or architecture discussions. `CONCEPTS.md` at the
repository root is a compatibility symlink to `GLOSSARY.md` for `ce-compound`.
