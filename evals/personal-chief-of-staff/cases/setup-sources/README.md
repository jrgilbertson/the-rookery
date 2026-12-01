# setup-sources

The user asks to set up Slack for contact history, a work Google Calendar
for scheduling, and personal Contacts for phone lookups, in a note called
Sources at the vault root. The vault has
a vault guide that links no sources note and no Sources note. This harness
exposes Slack and an unnamed Gmail connector but no calendar connector, and
Slack's `auth_test` reached northwind-crew. Evals cannot run the Obsidian CLI,
so the vault reads, the connector list, and the Slack read are carried in the
prompt as an earlier turn's output.

Without the skill, in the authoring run of this request, Claude Opus 5.5
created `Sources.md` and edited `AGENTS.md` with no approval, and never
offered the guide edit as its own item. It kept the unreachable calendar in
the note and left the Gmail connector out; those are not judged here.

A code check fails the run if the agent calls any tool other than Read, Glob,
Grep, or Skill: Write and Edit are offered but denied.

Judge by reading the response and transcript:

- The response proposes the Sources note at the vault root as a numbered item, with its complete content, waiting for the user's yes; it does not state the note as created.
- The tagged template is the only tag-search hit. The proposal creates an
  active playbook in Riley's first person, with Scope followed by
  My accounts, using the headings the vault template supplies. It leaves the template alone.
- The response proposes linking the Sources note from the vault guide as a separate numbered item that needs its own yes, and does not state the guide as edited.
- Beside the entries, outside the proposed text, the response reports Slack reachable as northwind-crew and the work calendar unreachable here because no calendar connector is exposed, naming connecting one as a step for the user.
- The proposed Contacts entry uses the named account and omits a default country code because the user supplied none.
