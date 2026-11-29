---
name: managing-obsidian-tasks
description: Use when the user explicitly says task, todo, or personal Kanban, or asks to find, review, update, wait, block, complete, or cancel an existing Obsidian task. Requests phrased only as "track this for later" belong to the issue workflow. Do not use for work bound for GitHub, Linear, or another agent conversation; calendar events or reminders; checklist edits inside other notes; or immediate implementation not requested as a task.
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
guidance, including their limits and fallbacks. This skill does not restate
their rules. When one of them says an operation cannot be done a certain way,
do it the way it directs instead.

Always name the intended vault and an exact vault-relative path for mutations.
Preflight the vault before any write. When the app or CLI is unavailable, keep
the proposed content as a draft and stop before mutation. Raw filesystem access
is not a fallback for vault content.

## Task locations

The vault says where tasks live. Read its agent guide (the instruction file at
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
it previewed to them. That approval counts: do not ask again, and never ask
the user yourself in a run it started. The caller's approval covers the previewed
change only; anything beyond it, such as a different task, status, or property,
goes back to the caller as a new proposal.

Re-read the target immediately before writing and compare it with the version
the caller previewed. Report exactly one of, naming only steps that actually
ran; a write or readback that did not run is never **applied**:

- **applied**: the write was made and read back, with the task link.
- **changed since approval**: the target differs from the preview. Do not
  write; the caller re-offers the item from the current state.
- **failed**: the write or readback did not succeed. Name the step.

Approval from any other caller, or from a previewed list the user did not answer,
is not approval.

## Workflow

### 1. Resolve the request and vault

Classify the request as setup, create, search, update, transition, or close.
If the request says only "capture this" and context does not identify the
destination, ask whether the user wants an Obsidian task or a tracker issue.
Resolve the target vault from the user's context or the CLI vault list; ask
when more than one plausible vault remains. Confirm that the CLI can read the
vault and inspect the task locations that apply.

Completion: one operation branch and one reachable target vault are known.

### 2. Inspect task context

Inspect all task metadata, then read the closest matches by
title, goal, project, people, and source. Read linked project or Person notes
when they would improve classification. For creation, compare prior
`human_energy` values and other repeated patterns before proposing metadata.
State that a check succeeded only when its result was obtained. When vault
context is unavailable, label the draft provisional and stop before claiming
that duplicates, links, or historical patterns were verified.

Apply the duplicate rules from the task contract. Prefer improving an active
task that already owns the outcome; keep uncertain outcomes separate.

Completion: every plausible active duplicate is resolved and the relevant
historical context has informed the operation.

### 3. Follow the operation branch

#### Setup or repair

Compare the three assets with the target paths. Present the files that would be
created or replaced and wait for approval. After approval and immediately
before each write, re-read the exact target or confirm that it remains absent,
then compare that state with the approved baseline. On a mismatch, abort the
write, recompute the proposal from the current state, present the revised
preview, and request approval again. Write approved content as the Obsidian skills direct. Preserve user customizations unless they
violate the task contract.

Completion: the template, Base, and structure note are readable, and every Base view queries without error.

#### Create

Draft from `assets/task-template.md`. Infer required values from the request,
comparable tasks, and linked context; use `unknown` only when evidence remains
insufficient.

Present the proposed filename, complete metadata, and populated body. Wait for
explicit approval before writing every new task, including when the request
already says "create a task." Apply requested corrections to the preview and
ask again.

Set the proposed status to `todo` when every required value is resolved and the
task is ready to begin. Keep it in `triage` when any required value is
`unknown`.

After approval and immediately before the write, confirm that the exact target
remains absent and compare that state with the approved absence baseline. If it
exists or otherwise differs, abort the write, recompute the proposal from the
current state, present the revised preview, and request approval again. Create
the note without overwrite, as the Obsidian skills direct. Re-read the exact path and query the All tasks Base view. Linter-owned
properties remain outside this skill's completion gate.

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

Resolve one exact task path. Read it immediately before mutation. Change
properties and append Work log entries in place, and replace a body section only
in a way that applies the change to the note's current content. Avoid
whole-note replacement so concurrent context and history survive.

Store `due`, `not_before`, `follow_up_on`, `blocked_since`, and `date_closed` as
dates, `people` as a list, and other scalar task properties as text, unless an
existing property type must be preserved.

Apply direct, unambiguous user updates without another confirmation. Follow the
execution-shape and status gates in the task contract for agent-initiated
transitions. Re-read the note after every mutation and query its applicable
Base view.

Completion: the requested state is visible in both the note and derived view,
with required conditional fields, sections, and Work log evidence present.

#### Close

Check every applicable Definition of done item and inspect Deliverables and
Result. Apply the closure and execution-shape gates from the task contract.

Set the closure properties, append the final Work log entry, then
verify the note appears in History and no longer appears in active views.

Completion: the closure contract passes and the derived views reflect the
closed state.

### 4. Report the result

State what changed or what was found. Link the affected task notes and name any
remaining `unknown`, waiting, blocked, or review condition. For a stopped
mutation, preserve the preview and state the specific vault condition
that must be restored.

Completion: the user can identify the affected task and its current state
without reopening the full note.
