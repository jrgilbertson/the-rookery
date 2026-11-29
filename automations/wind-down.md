# Wind-down

Start the nightly Wind-down: file the day's meetings and promises, write the
journal, prepare tomorrow, and offer one learning item. The run writes
nothing until you reply and approve the exact numbered items, and the whole
conversation stays in the scheduler's chat. The `personal-chief-of-staff`
skill owns the procedure; this page only starts it safely.

- **Cadence:** Nightly, at a time you choose.
- **Timezone:** Yours.
- **Requires:** The installed `personal-chief-of-staff` skill, plus the official Obsidian skills (`obsidian-cli`, `obsidian-markdown`, `obsidian-bases`) with the Obsidian app running, and `managing-obsidian-tasks` and `active-learning`, which the skill calls. A folder workspace on the live vault. The connectors and CLIs your vault's sources note lists. No clone of the private automation-state repository: this job does not use it.

## Setup

Create this job once. Select Chat mode and set the nightly schedule. Choose the harness and model in the scheduler; the skill and this page name neither, so change them in Orca without touching the prompt.

- **Workspace:** Point the job at a folder workspace on the live vault (`folder:<id>` or an existing path selector), never `current` or a worktree copy. A copy would hold stale notes and send approved writes to the wrong place.
- **Permissions:** Never run the job with permission prompts bypassed. The harness confirmation is the last check before anything leaves the vault.
- **Outward tools ask every time:** Set every tool that reaches another person or system to ask on each call: email or message send and draft, calendar invites, sharing, and issue creation. Do not allow any of them for the session or the job.
- **Network:** The X reader needs network access. Grant it to the Grok CLI only, through the harness's own permission setting; the skill carries no workaround for a sandbox that blocks it. Grant no wider network access.
- **Connectors:** Enable every connector and CLI your vault's sources note lists. The skill's setup walkthrough checks each one with a harmless read and writes the note when it is missing.

### No shared history

Unlike every other automation here, the Wind-down writes nothing to the
shared automation history repository, and it reads nothing from it. Its
conversation holds private journal, people, and promise content that must stay
out of that repository; the vault is the only record. The skill stores no run
state of its own either: what is still waiting is rebuilt from the notes each
night. [Sessions audit](sessions-audit.md) excludes these conversations so
their content cannot reach the history through that route. See
[Shared run state](README.md#shared-run-state).

## Prompt

```text
Run tonight's Wind-down with the `personal-chief-of-staff` skill. If the skill or the official Obsidian skills are missing or cannot load, report it and stop. Do not install or update skills or plugins.

Keep the conversation here. Follow the skill for what to present, how I approve items, and how to handle my replies. Write nothing to any automation history repository.
```

## Verify setup

Before enabling the schedule, run the job once manually and check that:

1. `personal-chief-of-staff` and the official Obsidian skills load without installing or updating anything, and the run starts in the live vault's folder workspace, not a worktree.
2. An outward tool call (for example, drafting an email or creating an issue) stops at the harness confirmation and does not run until you allow that one call. If it runs without asking, fix the permission setting before enabling.
3. The first run either reports no coverage failures or names each source it could not read completely, including the X read if the Grok CLI could not reach the network.
4. Nothing is written until you approve numbered items in the chat, and each approved write reads back in the vault.
5. The run left nothing in the automation history repository.
