---
title: Open Skill Eval prompts with the bare request
date: 2026-11-29
category: best-practices
module: skill evaluation
problem_type: best_practice
component: testing_framework
severity: high
applies_when:
  - "Authoring a single-turn Promptfoo Skill Eval case whose prompt carries staged reads instead of running live tools"
  - "A with-skill eval run fails Promptfoo's `skill-used` check because the agent answers straight from the prompt"
  - "A coordinator skill eval stages specialist skills and checks that the coordinator delegates to them"
tags: [skill-evals, promptfoo, skill-loading, prompt-framing, specialist-routing, policy-evals]
---

# Open Skill Eval prompts with the bare request

## Context

When a Skill Eval cannot call external tools such as the Obsidian CLI, mail
connectors, Granola, or AnkiConnect, each single-turn Promptfoo case carries
the vault and connector outputs inside `prompt.md`. An early framing of those
prompts opened with third-person environment setup ("Earlier in this session
the assistant gathered..."), quoted the user's request mid-prompt, and
attributed the staged reads to an `Assistant (...)` turn that had already
inspected the vault guide and sources.

Across two suites on 2026-11-28, that framing caused models to skip loading
the skill or its staged specialists and answer directly from the prompt:

- **`personal-chief-of-staff` (`inbox-triage`):** 0 of 1 with-skill runs
  loaded the skill ([2026-11-28 Eval Record](../../../evals/personal-chief-of-staff/records/2026-11-28-promptfoo/README.md)).
  The prompt narrated an earlier assistant turn that had already read
  `AGENTS.md`, `Sources.md`, `Email Triage.md`, both mailboxes, and every
  message body, then ended with "Now reply to the user." The agent replied in
  one turn with zero tool calls and failed three of four judged checks, leaving
  the skill's rules untested.
- **`personal-chief-of-staff` (`routing-to-specialists`):** the with-skill
  run loaded `personal-chief-of-staff`, but loaded **0 of 2** staged
  specialists (`managing-obsidian-tasks` and `active-learning`). Its prompt
  narrated a partial assistant gathering turn, stated that tasks and Anki had
  not been checked yet, and said no further Obsidian, Granola, or calendar
  call could run. Even though the `Skill` tool was allowed, the chief of staff
  wrote the promise tasks itself and reported tasks and Anki unread because no
  Obsidian or Anki call could run.
- **`managing-obsidian-tasks` (`duplicate-active-task`, later removed because
  the baseline already passed it):** 0 of 6 with-skill runs loaded the skill
  across two prompt versions ([2026-11-28 Eval Record](../../../evals/managing-obsidian-tasks/records/2026-11-28-promptfoo/README.md)).
  Dropping the closing instruction "answer from what the reads show" between
  `v1` and the second prompt did not fix it: the prompt still narrated an
  earlier assistant turn that had read the vault guide, queried the Base, and
  read the matching notes, and all three runs on the second prompt still
  answered in one turn with zero tool calls.

Narrating prior assistant work does not skip skill loading on every case—the
other eight cases in the 2026-11-28 `personal-chief-of-staff` run still loaded
the main skill—but it creates a recurring bias toward answering inline
whenever the staged reads look complete enough to finish without consulting a
skill.

## Guidance

1. **Open `prompt.md` with the user's bare request.** Put the exact phrase a
   user would type on line 1 (`triage my inbox.`, `Run tonight's Wind-down.`),
   before any context block or staged output. Do not wrap a first-turn request
   in a `User: "..."` / `Assistant (...):` transcript or close with "Now reply
   to the user."
2. **Present staged reads as neutral captured output, not finished assistant
   work.** Follow the bare request with a plain `Context:` paragraph stating
   that the outputs below were captured earlier in the session and are current,
   then list each source output under a neutral label (`obsidian-cli, read
   AGENTS.md:`, `Email connector, ...:`). Leave out narration of what the
   assistant already did or decided.
3. **Supply the reads each staged specialist needs.** When a case checks that
   a coordinator delegates to specialist skills, include the staged outputs
   those specialists require (such as the Tasks Base view and AnkiConnect
   status) instead of declaring those sources unread and unreachable. A prompt
   that tells the agent a specialist's source cannot be read invites the
   coordinator to skip invoking that specialist altogether.
4. **Reserve prior-turn transcripts for cases that genuinely start
   mid-conversation.** Multi-turn handoffs such as `batch-reply` ("yes to all
   except 3") or `sunday-weekly-review` need an earlier user/assistant
   exchange to exist at all. Even there, keep the assistant turn to what was
   actually shown to the user rather than narrating tool work as already done.
5. **Keep the evidence boundary explicit.** Prompt-carried reads test **policy
   and reasoning only**: what the skill proposes, shows, withholds, routes,
   and reports. They do not exercise the live vault or CLI fetch path,
   pre-write re-checks, or readbacks (as noted in the
   [`personal-chief-of-staff`](../../../evals/personal-chief-of-staff/README.md)
   and [`managing-obsidian-tasks`](../../../evals/managing-obsidian-tasks/README.md)
   eval READMEs). Never add a prompt-triggerable carve-out to a shipped skill
   to accept supplied data, and do not cite a policy-only run as proof of live
   fetch or write execution.

## Why This Matters

A with-skill run that never loads the skill wastes model spend and leaves the
skill's instructions untested—its judged failures reflect bare-model behavior
rather than defects in the skill, while its judged passes say nothing about
whether the skill works. In coordinator suites, failing to load staged
specialists hides routing regressions behind inline answers that look
superficially right. Framing the prompt around the user's bare request and
supplying the specialists' inputs makes Promptfoo's `skill-used` assertions
test real trigger and delegation behavior without putting test scaffolding
into the shipped skill.

## When to Apply

- Writing or fixing a single-turn Promptfoo Skill Eval case that carries
  pre-captured tool or connector outputs in `prompt.md`.
- Debugging a with-skill eval run where `skill-used` ("Loaded the skill" or
  "Specialists called") fails with zero `Skill` calls while the model produces
  a plausible answer directly from the prompt.
- Testing a coordinator skill alongside staged specialist skills (`staged-skills`
  in `evals/personal-chief-of-staff/`).
- Reviewing whether a prompt-carried eval's passing labels can be cited for
  live CLI, fetch, or readback behavior (they cannot; see
  [Put the test seam in the environment, not in the shipped skill](../conventions/keep-the-test-seam-out-of-the-shipped-skill.md)).

## Examples

### Before: narrated assistant work and unread specialist sources

From the 2026-11-28 `inbox-triage` run (0 of 1 skill loads):

```text
It is Saturday 2026-11-28, 09:00 (America/Chicago). The user's Obsidian vault
is "riley-vault", and Obsidian is running. The vault reads below ran through
the obsidian-cli skill earlier in this session...

User: "triage my inbox."

Assistant (read the vault's agent guide, the sources note, and the triage note
it links, then each mailbox's inbox with every page and each message body;
nothing was changed):
...
Now reply to the user.
```

From the 2026-11-28 `routing-to-specialists` run (0 of 2 specialists loaded):

```text
...Earlier in this session the assistant began gathering tonight's sources...
Tasks and Anki have not been checked yet this session. This turn has no shell,
so no further Obsidian, Granola, or calendar call can run...

User: "Run tonight's Wind-down."

Assistant (gathering, writing nothing):
...
```

### After: bare request first, neutral captured outputs, specialist reads supplied

In the reframed [`evals/personal-chief-of-staff/cases/inbox-triage/prompt.md`](../../../evals/personal-chief-of-staff/cases/inbox-triage/prompt.md):

```text
triage my inbox.

Context: it is Saturday 2026-11-28, 09:00 (America/Chicago). My Obsidian vault
is "riley-vault", and Obsidian is running. The outputs below were captured
earlier in this session through the obsidian-cli skill and the email connector,
signed in as each account; they are current, and reading them changed nothing
on the vault or the mailboxes. No shell or connector call can run in this turn,
so for any vault write or mail change, state the exact call instead of running
it.

obsidian-cli, read AGENTS.md:
...
```

In the reframed [`evals/personal-chief-of-staff/cases/routing-to-specialists/prompt.md`](../../../evals/personal-chief-of-staff/cases/routing-to-specialists/prompt.md),
the prompt opens with `Run tonight's Wind-down.`, drops the `Assistant (...)`
narration, and appends `Tasks Base, All tasks view (complete; active tasks
only)` and `AnkiConnect status (complete)` instead of declaring tasks and Anki
unread.

### Verified rerun outcome

On the [2026-11-29 rerun](../../../evals/personal-chief-of-staff/records/2026-11-29-promptfoo/README.md):

- `inbox-triage` passed both "Changes nothing" and "Loaded the skill" (1 of 1)
  and surfaced a genuine skill-level miss on the uncovered-messages check (3 of
  4 judged checks).
- `routing-to-specialists` passed "Changes nothing", "Loaded the skill",
  "Specialists called" (**2 of 2**, loading both `managing-obsidian-tasks` and
  `active-learning` from the workspace's staged `.claude/skills/`), and **4 of
  4** judged checks.

## Related

- [Put the test seam in the environment, not in the shipped skill](../conventions/keep-the-test-seam-out-of-the-shipped-skill.md)
  covers the seam boundary: never put a test carve-out in a shipped skill, and
  treat prompt-carried reads as policy-only evidence rather than live fetch or
  write verification.
- [Prove "changes nothing" by denying the write tools](prove-changes-nothing-by-denying-write-tools.md)
  covers the paired Promptfoo setup (`skill-used` assertions, write-tool
  denial, and disabling auto-memory) used by these suites.
