# Contacts

1. Use Contacts read-only. Never create, edit, or delete contacts. Never copy
   or offer to copy phone numbers or email addresses onto Person notes.
2. Use the account named in the sources playbook. A generic label is enough
   if it is the only container of that provider type. Never use a container
   identified as another account. Scope the read-only CLI or API lookup to
   the selected container (with `CNContactStore`, set `unifyResults = false`).
   If access is denied or the reader fails, report what went unread and why.
3. Look up only the handle in hand. For phone numbers, strip spaces, hyphens,
   parentheses, and dots from both numbers. Where either lacks a country code,
   use the default country code in the sources playbook. If none is named,
   ask once. Require exact equality of the full numbers, never a suffix or
   partial match. For email, trim whitespace and lowercase both addresses,
   then compare the full addresses exactly.
4. Bind a handle only when one scoped record matches and its full name
   identifies one Person note. Leave ambiguous or unmatched lookups unresolved,
   including an uncertain account, and ask the user. Use their confirmation
   for this session.

Never open the Contacts database files directly.
