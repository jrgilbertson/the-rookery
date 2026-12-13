---
name: managing-obsidian-tasks
description: Manages personal tasks kept as Obsidian notes, from capture to close. Use when the user explicitly says task, todo, or personal Kanban; asks to find, review, update, wait, block, complete, or cancel an existing Obsidian task; asks to set up or repair the task system; or when personal-chief-of-staff passes a task item the user already approved. Not for GitHub or Linear work (use managing-issues), calendar events, reminders, or checklists inside other notes.
license: MIT
compatibility: Requires a running Obsidian desktop app, the official Obsidian CLI, and the official obsidian-cli, obsidian-markdown, and obsidian-bases skills. The core Bases plugin is required for setup, search, create, update, and close because each operation completes through Base views.
---

# Managing Obsidian tasks

Manage Obsidian tasks from capture to completion. Task notes are the source of
truth; dashboards only display their properties.

## Required references

- `references/task-contract.md`: read before drafting, creating, changing,
  transitioning, or validating a task. Defines task identity, metadata, body
  sections, duplicates, and status transitions. A search-only run may delay
  reading it until task properties need interpretation.

## Assets

Read `assets/task-template.md` when creating a task or when setting up or
repairing the task system. Read `assets/tasks.base` and
`assets/tasks-structure-note.md` only when setting up or repairing its Base and
structure note.

## Vault operations

Every vault search, read, create, update, rename, move, property change, and
deletion goes through the official Obsidian skills: `obsidian-cli` for the CLI,
`obsidian-markdown` for note content and properties, and `obsidian-bases` for
the Base. Load them before the first vault call and follow their current
guidance, including their limits and fallbacks.

Always name the intended vault and an exact vault-relative path for mutations.
Preflight the vault before any write. When the app or CLI is unavailable, keep
the proposed content as a draft and stop before mutation. Raw filesystem access
is not a fallback for vault content.

**Stale check.** Immediately before each write, re-read the exact target, or
confirm that it is still absent, and compare it with the state the preview or
planned change was built from. On any mismatch — whether the change is already
there, the note moved, or the note changed since the preview — write nothing:
for a direct request, tell the user if the change is already there or rebuild
the preview from the current state and ask again; in a caller run, report what
happened to the caller without asking the user anything. Otherwise write once
and read the target back. If a write errors, times out, or readback cannot
confirm it, never retry the uncertain write and report what happened, naming
the failing or uncertain step.

## Task locations

The vault says where tasks live. Read the vault guide (the instruction file at
the vault root) and its Tasks structure note for the tasks folder, the Base,
the structure note, and the task template. Use those locations everywhere this
skill and `references/task-contract.md` say `Tasks/`, the Base, the structure
note, or the template.

Only when setting up a new vault whose guide names no location, propose these
defaults and let the user change them: `Tasks/`, `Bases/Tasks.base`,
`Structure Notes/Tasks.md`, and `Templates/Task.md`. Setup records the chosen
locations in the vault's guide, as its own approved item, and points the Base's
folder filter at the chosen tasks folder.

## Caller approval

`personal-chief-of-staff` may pass an item the user already approved from the list
it previewed to them. Approval from any other caller, or from a previewed list
the user did not answer, is not approval.

Treat that approval as final, and in a run it started send every question to
the caller. The caller's approval covers the previewed change only; anything
beyond it, such as a different task, status, or property, goes back to the
caller as a new proposal.

Apply the stale check and write-safety rule above against the state the caller
previewed: write nothing if the change is already there, the note moved, or the
note changed since preview, never retry an uncertain write, and report plainly
to the caller what happened — naming the task link when written and read back,
the observed state when skipped, or the failing or uncertain step.

## Workflow

### 1. Resolve the request and vault

Classify the request as setup, create, search, update, transition, or close.
If the request says only "capture this" and context does not identify the
destination, ask whether the user wants an Obsidian task or a tracker issue.
Resolve the target vault from the user's context or the CLI vault list; ask
when more than one plausible vault remains. When Caller approval applies, send
these questions back to the caller instead. Confirm that the CLI can read the
vault and inspect the task locations that apply.

Completion: one operation branch and one reachable target vault are known.

### 2. Inspect task context

Run this step on the create and the update or transition branches. Apply the
duplicate and history rules in the task contract. Read linked project or
Person notes when they would improve classification. For creation, compare
prior `human_energy` values and other repeated patterns before proposing
metadata. State that a check succeeded only when its result was obtained. When
vault context is unavailable, label the draft provisional and stop before
claiming that duplicates, links, or historical patterns were verified.

Completion: the preview or plan names each closest match read and whether it is
the task to change or a separate outcome, or states that none matched.

### 3. Follow the operation branch

#### Setup or repair

Compare the three assets with the target paths. Present the files that would be
created or replaced and wait for approval. After approval, run the stale check
before each write, then write the approved content. Preserve user
customizations unless they violate the task contract.

Completion: the template, Base, and structure note are readable, and every Base view queries without error.

#### Create

Draft from `assets/task-template.md`. Replace or remove every `{{...}}`
placeholder and leave empty optional sections blank under their headings.
Infer required values from the request, comparable tasks, and linked context.
Use `unknown` only when evidence remains insufficient.

Propose `todo` or `triage` by the task contract's status rule.

Present the proposed filename, complete metadata, and populated body. Wait for
explicit approval before writing every new task, including when the request
already says "create a task." When Caller approval applies, the caller's
approval stands in for this wait, and questions go back to the caller instead.
Apply requested corrections to the preview and ask again.

After approval, run the stale check on the exact target, whose approved state
is absence, then create the note without overwrite. Re-read the exact path and
query the All tasks Base view. Linter-owned properties remain outside this
skill's completion gate.

Completion: the approved note exists once, matches the preview, and appears in
the task Base.

#### Search or review

Query the narrowest relevant Base view, then inspect matching notes when the
answer needs body context. A date filter such as overdue or due tomorrow
covers every active task whose `due`, or `follow_up_on` for a waiting task,
falls on or before that date. Return concise results with status, priority,
relevant dates, goal, and a link or vault-relative path for each task.

Completion: every task matching the stated filters is represented, or the
response states that none matched.

#### Update or transition

Resolve one exact task path and run the stale check before each mutation.
Change properties and append Work log entries in place. Rebuild a replaced
section from the note's current text. Avoid whole-note replacement so
concurrent context and history survive.

Store `due`, `not_before`, `follow_up_on`, `blocked_since`, and `date_closed` as
dates, `people` as a list, and other scalar task properties as text, unless an
existing property type must be preserved.

Follow the transition rules and execution-shape gates in the task contract,
which say when a change needs confirmation. Re-read the note after every
mutation and query its applicable Base view.

Completion: the requested state is visible in both the note and derived view,
with required conditional fields, sections, and Work log evidence present.

#### Close

For `done`, verify each applicable Definition of done item against the
evidence and tick each one that is met, then inspect Deliverables and Result.
Apply the closure and execution-shape gates from the task contract.

Run the stale check, set the closure properties, append the final Work log
entry, then verify the note appears in History and no longer appears in active
views.

Completion: the closure contract passes and the derived views reflect the
closed state.

### 4. Report the result

State what changed or what was found. Link the affected task notes and name any
remaining `unknown`, waiting, blocked, or review condition. For a stopped
mutation, preserve the preview and state the specific vault condition
that must be restored.

Completion: the user can identify the affected task and its current state
without reopening the full note.
