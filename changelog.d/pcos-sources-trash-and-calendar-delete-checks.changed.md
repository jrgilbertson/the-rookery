- `personal-chief-of-staff` now says what confirms that a deleted item can be
  restored: the tool itself, or one line in that source's entry in the vault's
  `Sources` playbook naming where the item can be restored and any limits. A
  contradiction, an unclear delete action, or anything the line does not cover
  leaves the delete to the user. A calendar delete is proposed only when the
  event's full record shows no other attendees and it is standalone or exactly
  one restorable occurrence, and the item states the title, calendar, date and
  time, attendee count, and scope. Just before any approved delete, the skill
  re-reads the exact item and stops if it changed, then reads it back to
  confirm it is gone. Setup records the line only from what the user says.
