# Daily review

Start the nightly daily review: file the day's meetings and promises, write the
journal, prepare tomorrow, and offer one learning item. The run writes nothing
until you approve the exact numbered items, each on its own Impeccable Loop
card, and the rest of the conversation stays in the scheduler's chat. The
`personal-chief-of-staff` skill owns the procedure; this page sets the job's
workspace and permissions and gives the prompt that starts it. The job [keeps
no run history](README.md#the-daily-review-keeps-no-history).

- **Cadence:** Nightly, at a time you choose.
- **Timezone:** Yours.
- **Requires:** The installed `personal-chief-of-staff` skill, plus the official Obsidian skills (`obsidian-cli`, `obsidian-markdown`, `obsidian-bases`) with the Obsidian app running, and `managing-obsidian-tasks` and `active-learning`, which the skill calls. [Impeccable Loop](../MACHINE-SETUP.md#impeccable) on the host. A folder workspace on the live vault. The connectors and CLIs your vault's sources playbook lists.

## Setup

Create this job once. Select Chat mode and set the nightly schedule. Choose the harness and model in the scheduler.

- **Workspace:** Point the job at the live vault folder (`folder:<id>` or an existing path selector) and set its workspace mode to **existing**. Never use `current`, **new per run**, or any worktree copy, even when the vault is a Git repository: a copy holds stale notes, and approved writes land in it instead of the vault Obsidian shows.
- **Permissions:** Keep permission prompts on. The harness confirmation is the last check before anything leaves the vault.
- **Outward tools ask every time:** Set every tool that reaches another person or system to ask on each call: email or message send and draft, calendar invites, sharing, and issue creation.
- **Connectors:** Choose a harness that has every connector and CLI your vault's sources playbook lists, signed in to the right accounts, and enable them for the job. The skill's setup walkthrough checks each one with a harmless read and writes the playbook when it is missing.

## Prompt

```text
Run tonight's daily review with the `personal-chief-of-staff` skill. If the skill or the official Obsidian skills are missing or cannot load, report it and stop. Do not install or update skills or plugins.

Post one Impeccable Loop card for each numbered item the owner must approve, change, or skip, with your recommendation on it and a question key made from the review date and the item number, then stop; Loop wakes this chat on an answer. Pass `workspace: "-"` on every `loop.post`, `loop.list`, and `loop.answer` call. If Loop cannot take a card, ask for that approval in this chat instead. At the start of each run, before new work, read the answers to cards from earlier review dates. Rebuild each item approved there from tonight's notes and sources and offer it again on tonight's list, noting the earlier approval and its date; write nothing from an earlier date until the owner answers its new card. Keep the rest of the conversation here. Write nothing to any automation history repository.
```

## Verify setup

Before enabling the schedule, run the job once manually and check that:

1. `personal-chief-of-staff` and the official Obsidian skills load without installing or updating anything, and the run starts in the live vault's folder workspace, not a worktree.
2. An outward tool call (for example, drafting an email or creating an issue) stops at the harness confirmation and does not run until you allow that one call. If it runs without asking, fix the permission setting before enabling.
3. The first run either reports no coverage failures or names each source it could not read completely.
4. Each numbered item arrives as its own Loop card, nothing is written until you approve it there, and each approved write reads back in the vault.
5. The run left nothing in the automation history repository.
