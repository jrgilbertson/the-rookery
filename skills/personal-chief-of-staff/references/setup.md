# Setup

Load this to set up sources, add, change, or remove one, or check which
sources this harness can reach. Every outside source agents may read is listed
in one plain Markdown **sources playbook** (tagged `playbook`) that the vault's
agent guide links. The playbook holds what each source is, which account, how
an agent reaches it, and what it is for, naming no skill inside the note.

## Contents

- [Find the current sources playbook](#find-the-current-sources-playbook)
- [Ask which sources the user has](#ask-which-sources-the-user-has)
- [Check each source with one harmless read](#check-each-source-with-one-harmless-read)
- [Propose the playbook and the link](#propose-the-playbook-and-the-link)
- [Report](#report)

## Find the current sources playbook

Use the sources playbook named in the agent guide's routing table; if the guide
does not route sources, search for a note tagged `playbook` that lists outside
sources. When neither finds one, ask the user whether they already keep one and
where. An untagged note whose title looks right is a candidate to confirm with
the user, not the sources playbook.

When the vault has no agent guide at the root, setup also proposes creating
one, holding only the section from
[agent-guide-section.md](../assets/agent-guide-section.md) with the sources
playbook's actual note name substituted in place of `[[Sources]]`.

Completion: the current sources playbook is read, or the user has said there is
none.

## Ask which sources the user has

Ask in one message which outside sources agents should read: any kind, such as
email, calendar, meetings, messages, GitHub, Slack, a project board, or
anything else the user names. For a change to an existing playbook, ask only
about the entries being added, changed, or removed.

For each source, gather the fields in
[sources-note.md](../assets/sources-note.md), reusing anything the user
already said:

- **Kind** and a short name.
- **Account:** the exact account, workspace, or identity. Personal and work
  accounts are separate entries; one account never stands in for another.
- **Reach:** how an agent gets to it, in words any harness can follow, such as
  "the email connector signed in as this account" or "the `gh` command line."
- **Used for:** what it is read for, in the user's words, such as meetings,
  calendar, people they were in contact with, or inbox triage.
- **Scope**, when the user limits it: which calendars, channels, labels, or
  repositories.

The tools this harness exposes can suggest sources to ask about. Keep three
facts apart: a tool is exposed, a read through it succeeded, and the user
named it as a source. Only the user's word makes something a source. When the
harness cannot list its tools, say so and rely on what the user names.

When the user wants a source this harness has not connected, connecting it is
a step for the user in their harness: name it as such, and let them defer it.
The source can still go in the playbook.

Completion: every source the user named has a kind, an account, a reach, and
a use, or the user deferred the missing part.

## Check each source with one harmless read

For each source being added or changed, or every listed source when the user
asks for a check, make one harmless read through the harness you are running
in: a read that changes nothing on the source, not even read or seen state,
and returns little. Listing calendars, reading account details, or listing the
single most recent item are good choices. The request carries no vault
content.

Give each source one result:

- **Reachable:** the read returned without error and shows the named account.
- **Unreachable:** no tool in this harness reaches it, sign-in failed, the
  read errored, or it reached a different account than the one named. Say
  which, and what would unblock it.
- **Not checked:** the user declined the check, or the source needs a step
  only the user can take. Say why.

An unreachable source stays in the playbook and in the report. A result holds
only for this harness; a scheduled run elsewhere needs its own check. Results
stay in the conversation, never in the playbook.

Completion: every source in scope has exactly one result with its reason.

## Propose the playbook and the link

Propose, as numbered items per [SKILL.md](../SKILL.md#propose-one-numbered-list):

1. **The sources playbook.** For a new playbook, the complete content, built
   from [sources-note.md](../assets/sources-note.md) (keeping `tags: [playbook]`,
   the playbook shape, and no skill names) with the user's sources in place of
   its example entries and no example left over, in the location the user
   chose. For an existing playbook, the exact entries added, changed, or
   removed, leaving every other line as it is (an edit to a `playbook`-tagged
   note or guide-linked rule note needs its own yes). When the user confirmed
   an existing untagged sources note, offer adding `tags: [playbook]` as its
   own separately approved edit, independent of the guide-link item, leaving
   the note unchanged if declined. Show each source's check result beside its
   entry, outside the proposed text.
2. **The link from the agent guide**, only when the guide does not already
   link the playbook: if the guide already has a playbooks routing table, add a
   row pointing to the sources playbook's actual note name; otherwise add the
   section from [agent-guide-section.md](../assets/agent-guide-section.md)
   with the sources playbook's actual note name substituted in place of
   `[[Sources]]` in both the instruction and the routing row, using the guide's
   own link style. This is an edit to the agent guide, so it is its own item
   and needs its own yes.

Moving the sources playbook is three items in order: create the new note, then
update the guide's link (its own yes, as an agent-guide edit), then remove the
old copy, each depending on the one before. Offer the removal in the same list
so no stale copy is left for a later run to find.

Apply the reply per [applying.md](applying.md). Setup writes only these notes:
never credentials anywhere, and never the harness's own configuration, such as
its connector, server, or permission settings.

Completion: each item has one outcome from [applying.md](applying.md).

## Report

After applying the reply, end with one line per source: its name, account,
and check result, followed by any step left for the user, such as connecting
a source in their harness. A message that only proposes already shows the
results beside each entry.
