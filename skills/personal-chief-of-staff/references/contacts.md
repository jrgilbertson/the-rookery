# Contacts

Load this before looking up an unbound handle or address (such as a phone
number or email address from [messages.md](messages.md)) in the user's local
contacts to bind it to a Person note under
[people.md](people.md#bind-each-source-identity-to-one-person). The sources
playbook's Contacts entry names the account under `Account`, how to reach it
under `Reach`, and any limit under `Scope`; this file holds how to read it
safely. It reads only: never write, create, edit, or delete anything in
Contacts, and no approval in this session reaches Contacts.

## Find the named Contacts source

Read the sources playbook's Contacts entry (`Account`, `Reach`, `Scope`) first.

- **Local macOS Contacts store (CardDAV, such as Google Contacts):** Inspect
  each source directory under
  `$HOME/Library/Application Support/AddressBook/Sources/<UUID>/`. Read each
  source's `Configuration.plist` (for example with `plutil` or Python's
  `plistlib`) for its CardDAV account metadata (`username`,
  `_accountDescription`, `servername`, or principal identity) and pick the
  single source whose account matches the exact `Account` named in the sources
  playbook. If zero sources match, or more than one matches, treat Contacts as
  unread for that account — never fall back silently to another account, the
  merged top-level database, or an "On My Mac" local-only store.
- **Read-only CLI or API reader:** When `Reach` names a command-line or API
  reader, confirm it is installed and answers, learn its current commands and
  flags from its own help rather than memory, and confirm it queries the exact
  `Account` named in the sources playbook.

If macOS denies access to AddressBook files (missing Contacts or Full Disk
Access permission) or the reader errors, Contacts is not read. Name the missing
access or error in the coverage sentence per [SKILL.md](../SKILL.md#fail-loudly),
say what unblocks it (such as granting Contacts or Full Disk Access to the app
running the agent and relaunching it), and leave affected handles unresolved.

## Open strictly read-only

- **CLI or API readers (preferred when `Reach` names one):** Use a WAL-aware
  read-only Contacts API or CLI reader with read-only lookup verbs only. Every
  verb that creates, edits, merges, labels, or deletes a contact stays unused.
- **SQLite (`AddressBook-v22.abcddb` inside the matched source directory):**
  Do not open the live AddressBook path directly if SQLite could create a
  `-shm` sidecar file in the Contacts source directory (which `mode=ro` can do
  when `-wal` exists without `-shm`). Instead, copy `AddressBook-v22.abcddb`
  together with its companion `-wal` (and `-shm` if present) into a private
  temporary directory outside the vault (`mktemp -d`, `chmod 700`), query the
  temporary copy using a URI-encoded `file:` URI (`file:<encoded-path>?mode=ro`,
  encoding spaces such as `Application%20Support`) with `PRAGMA query_only = ON`,
  and delete the temporary directory immediately after. Never pass
  `immutable=1` on a live WAL-backed Contacts database: immutable mode ignores
  committed `-wal` updates and can silently bind a handle to a stale person.
  Never open the live database read-write, never copy it into the vault, and
  never create, edit, or checkpoint `-wal`, `-shm`, or journal files in the
  live Contacts directory. If a no-write WAL-aware read cannot be ensured,
  treat Contacts as unread and name it in the coverage sentence per
  [SKILL.md](../SKILL.md#fail-loudly). Query only the contact identity tables
  (`ZABCDRECORD` joined to `ZABCDPHONENUMBER` and `ZABCDEMAILADDRESS`).

## Match exactly and fail closed

Look up only the specific identifier in hand. Never dump the whole address book
into context.

- **Phone numbers:** Strip formatting punctuation (spaces, hyphens,
  parentheses, dots) while requiring an explicit leading `+` country code
  followed only by digits (a full E.164-style number, such as `+15550100199`).
  Normalize both the handle in hand and each stored `ZFULLNUMBER` the same way
  and require exact equality. A local number without a country code, a partial
  number, or a suffix or substring match never counts — leave it unresolved.
- **Email addresses:** Trim surrounding whitespace and lowercase both the
  address in hand and stored email addresses (`ZADDRESS` /
  `ZADDRESSNORMALIZED`), and require an exact match on the complete address.
  Never match on a substring, prefix, display name, or domain alone.
- **Ambiguity:** If more than one Contacts record matches the identifier, or
  the matched contact's identifiers fit more than one Person note, bind
  nothing: leave the handle visibly unresolved and surface the candidates per
  [people.md](people.md#bind-each-source-identity-to-one-person).
- **Binding to a Person note:** A unique Contacts match binds the handle to a
  Person note only when a stable identifier on that contact (such as its full
  email address or full phone number) matches the Person note, or the user
  confirms the match in this conversation. A name alone from Contacts is still
  a candidate, not a bound identity.

## Keep contact details out of notes

Never copy raw phone numbers, email addresses, or other contact fields from
Contacts into a Person note on your own. Follow
[people.md](people.md#bind-each-source-identity-to-one-person) and
[messages.md](messages.md#keep-message-text-out-of-notes): only after the user
confirms a match, offer recording the handle or address on the Person note as
its own numbered item in the property the Person template defines.
