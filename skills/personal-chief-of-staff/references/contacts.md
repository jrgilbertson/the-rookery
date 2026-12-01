# Contacts

Use the sources playbook to identify the contacts account, reader, purpose,
and any limits, whether described in prose or bullets. Contacts is read-only.

## Find the named Contacts source

- **macOS Contacts framework (`CNContactStore`, for example via Swift, JXA, or
  Python PyObjC):** Inspect `CNContactStore.containers(matching: nil)` to find
  the single CardDAV container matching the exact account named in the
  sources playbook. If container names alone are ambiguous, read-only
  `Configuration.plist` files under
  `$HOME/Library/Application Support/AddressBook/Sources/<UUID>/` (for example
  via `plutil` or Python's `plistlib`) may be read to map account metadata
  (`username`, `_accountDescription`, `servername`, or principal identity) to
  the container's source UUID — without opening any SQLite files. If zero
  containers match, or more than one matches, treat Contacts as unread for that
  account — never fall back silently to another account, all containers merged,
  or an "On My Mac" local-only store.
- **Read-only CLI or API reader:** When the playbook names a command-line or API
  reader, confirm it is installed and answers, learn its current commands and
  flags from its own help rather than memory, and confirm it scopes lookups to
  the exact account named in the sources playbook.

If macOS denies Contacts access (or `Configuration.plist` access when
disambiguating a container) or the reader errors, Contacts is not read. Name
the missing access or error in the coverage sentence per
[SKILL.md](../SKILL.md#fail-loudly), say what unblocks it (such as granting
Contacts access to the app running the agent and relaunching it), and leave
affected handles unresolved.

## Read strictly read-only

- **macOS Contacts framework (`CNContactStore`):** Use a read-only
  `CNContactFetchRequest` with `unifyResults = false` and
  `predicate = CNContact.predicateForContactsInContainer(withIdentifier:)`,
  requesting only the identity keys needed and enumerating with
  `enumerateContacts(with:usingBlock:)`. Avoid unified-contact fetch APIs such
  as `unifiedContacts(matching:keysToFetch:)`, which merge linked records from
  other accounts into the returned fields. Never construct a `CNSaveRequest` or
  call `execute(_:)`.
- **CLI or API readers:** Use read-only lookup verbs only. Every verb that
  creates, edits, merges, labels, or deletes a contact stays unused.
- **No raw live SQLite reads or file copies:** Never open live WAL-backed
  `AddressBook-v22.abcddb` SQLite files directly — `mode=ro` can still create a
  `-shm` sidecar in a writable Contacts directory, while `immutable=1` ignores
  committed `-wal` updates and can return stale contact identities. Never copy
  `AddressBook-v22.abcddb` and its `-wal`/`-shm` sidecars as separate files
  from a live Contacts directory either, because a sync checkpoint between
  copies can tear the snapshot and lose committed updates. Only query an
  offline, static SQLite store when a transactionally consistent, zero-write
  snapshot is guaranteed; otherwise treat Contacts as unread and name it in the
  coverage sentence per [SKILL.md](../SKILL.md#fail-loudly).

## Match exactly and fail closed

Look up only the specific identifier in hand. Never dump the whole address book
into context.

- **Phone numbers:** Strip formatting punctuation (spaces, hyphens,
  parentheses, dots) while requiring an explicit leading `+` country code
  followed only by digits (a full E.164-style number, such as `+15550100199`).
  Normalize both the handle in hand and each stored phone number the same way
  and require exact equality. A local number without a country code, a partial
  number, or a suffix or substring match never counts — leave it unresolved.
- **Email addresses:** Trim surrounding whitespace and lowercase both the
  address in hand and each stored email address, and require an exact match on
  the complete address. Never match on a substring, prefix, display name, or
  domain alone.

Bind the handle when it matches exactly one scoped Contacts record and that
record's full name matches exactly one Person note. If either lookup finds
zero or multiple matches, or the record gives only a first name or alias,
leave it unresolved and ask the user. Use their confirmation for this session.

The named contacts source owns phone numbers and email addresses. Never copy
them to Person notes or offer to store them there.
