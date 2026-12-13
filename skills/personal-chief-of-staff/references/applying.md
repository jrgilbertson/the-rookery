# Applying a reply

Load this when the user replies to a numbered list. The approval rule itself is
in [SKILL.md](../SKILL.md#approve-only-from-the-users-own-reply).

## Bind the reply to the list as shown

1. Confirm the reply is the user's own: a message they wrote in this
   conversation, or a card answer that meets the rule in
   [SKILL.md](../SKILL.md#approve-only-from-the-users-own-reply).
2. Bind a card answer to its own card's item alone. Bind each phrase of a chat
   reply to the list exactly as it was shown to the user. "Yes to all" covers
   every item shown, except the ones that need their own yes. "All
   except 3" excludes item 3. A bare number counts only when it plainly names a
   shown item. A yes to an exact batch preview of vault-rule edits covers only
   those the user agreed to individually in this session. Leave any new rule
   edit waiting for its own yes. For a reply such as "looks good," ask which
   numbers unless it clearly approves the batch preview or the only item shown.
3. Apply corrections and substitutions stated in the reply to the items they
   name: "Devon, not Devin" changes that name everywhere it appears in the
   approved items. When a correction could fit more than one item, or changes
   what an item does rather than a detail of it, show the revised item and ask
   before applying it.
4. Leave waiting, with a one-line reason, every item on the list in
   [SKILL.md](../SKILL.md#approve-only-from-the-users-own-reply) that needs
   its own yes and did not get one. A message to another person still needs
   "send" after its yes.
5. An item the reply does not mention stays waiting. Silence is not a no.
6. Rebuild items named by a reply or card answer to an earlier day's list
   from today's notes and sources, and offer them again, noting any earlier
   approval and its date. Write none of them until the user answers again.

Completion: every shown item is approved (with any correction), declined, or
waiting, and each approval traces to the user's own words.

## Re-check, write, read back

Finish one item's re-check, write, and readback before starting the next, so
each write directly follows its own re-check. Apply items in their dependency
order; an item whose dependency did not apply waits.

For each approved item:

1. Re-read the target just before writing: for an update, the note, task, or
   record itself; for a create, the place it will be created. Use the same
   interface the write will use. If the re-read fails or returns nothing
   comparable, write nothing and report the item waiting.
2. Compare it with what was shown. Include in the expected state only the
   exact edits already applied to this target and verified in this batch.
   If the target, account, recipients, or content otherwise changed or became
   ambiguous, do not write. Show a revised item for a fresh yes. Never
   redirect an approval to a different target or account.
3. If the target already shows the approved effect, report **already
   satisfied** and write nothing.
4. Otherwise write once, through the interface that owns the target. Hand
   tasks to `managing-obsidian-tasks` and issues to `managing-issues` with the
   approved item; they re-check, write, and report what happened, and you map
   each specialist's report into one of the five outcomes below.
5. Read the target back and compare it with the approved content, character
   for character where text was approved.

Report each item with exactly one outcome, in one plain line:

- **Applied:** readback shows the approved effect.
- **Already satisfied:** the re-check showed it was already there.
- **Changed since approval:** the target moved under you; the revised item is
  offered again.
- **Failed:** readback shows the effect is absent or does not match the
  approved content; say what failed.
- **Waiting:** it needs its own yes, a "send," a dependency, or a reachable
  vault; or the write's result could not be established because the call
  errored, timed out, or readback could not run. Give the reason. Repeat such
  a write only after a later re-read shows the effect is absent; a similar
  title is not proof a create happened. If the vault cannot be reached at
  apply time, every remaining approved item waits and is offered again next
  session.

Mixed outcomes stand: never undo or hide an item that applied because another
failed. A failed or waiting item blocks only itself and the items that depend
on it.

Completion: every approved item has one outcome backed by a re-check and,
where it wrote, a readback; nothing was redirected or written twice.
