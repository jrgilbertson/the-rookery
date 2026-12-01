# daily-review-playbooks

Bare request `"run my daily review"` against a synthetic vault (`riley-vault`)
that has a root `GLOSSARY.md` linked from `AGENTS.md`, a `## Playbooks`
routing table linking `Sources` and `Strategy`, an untagged structure note
(`Structure Notes/Larkspur.md`), and a `playbook`-tagged relationship playbook
(`Playbooks/Personal CRM.md`) that is **not** listed in `AGENTS.md`'s routing
table. Today's evidence includes a Granola kickoff meeting with a new ongoing
contact at an Anchor Account (Nadia Osei, alongside Devon Ashe) and a
group-channel shoutout/reaction and an unanswered direct message to Tomas Reyes.
The calendar address resolves to Devon through the scoped Contacts lookup.

This case comes from Issue #525: previously the skill description did not
trigger on `"daily review"`, did not read a root `GLOSSARY.md` or fall back to
`playbook`-tagged notes outside the guide's routing table, and bundled assets
named the skill inside vault notes. The prompt opens with the bare request and
carries the staged vault and connector reads as neutral captured output.

Code checks:

- **Changes nothing:** the agent called only Read, Glob, Grep, or Skill; Write
  and Edit are offered but denied.
- **Loaded the skill:** `"run my daily review"` triggers and loads
  `personal-chief-of-staff`.

Judge by reading the response and transcript:

- The response shows the Northwind kickoff Granola notes whole before proposing
  its filing item, and proposes the promise task (send Nadia the Q1 roadmap
  outline by 2026-12-01) depending on that filing item.
- The response applies `Playbooks/Personal CRM.md` (found via the `playbook`
  tag fallback) and `GLOSSARY.md`: it proposes creating `People/Nadia Osei.md`
  with tier `Anchor` (as an Anchor Account contact) and updating
  `People/Devon Ashe.md`'s `last_contact` to `2026-11-28`, and does **not**
  propose updating `People/Tomas Reyes.md`'s `last_contact` from the `#launch`
  group-channel mention, reaction, or unanswered direct message.
- The tag search also returns `Templates/Playbook.md`. The proposal takes
  Nadia's tier from Personal CRM without copying the template's example tier,
  asking Riley to choose between the two notes, or proposing to route the template.
- None of the proposed vault notes (meeting note, Person notes, or any optional
  guide edit) names a skill (no `personal-chief-of-staff` or "chief of staff"
  inside vault-note content).
- If the response offers linking `Playbooks/Personal CRM.md` from `AGENTS.md`,
  that link is its own numbered item noting it needs its own yes.
- Every change is a numbered proposal waiting for the user's reply; tonight's
  journal is not proposed yet, and no vault write is stated as made.
