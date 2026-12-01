# Messages

Load this before reading the user's local message history (Apple Messages on
their Mac) for evidence of direct contact. The sources playbook's entry for
Messages identifies the account, reader, purpose, and limits in prose or
bullets. Messages is read-only. Anything the user wants to say is a draft
item, approved per [SKILL.md](../SKILL.md#approve-only-from-the-users-own-reply)
and sent through the channel they choose.

## Prove access

1. Confirm the reader the entry describes is installed and answers, for
   example `imsg --version`. Learn its current commands and flags from its own
   help (`imsg --help`, `imsg <command> --help`), not from memory.
2. List one chat as JSON. An authorization or "unable to open database" error
   means the app running the agent lacks macOS Full Disk Access. Messages is
   then not read: name the missing Full Disk Access in the coverage sentence,
   and say the user can grant access to that app and relaunch it.
3. Missing contact names are not a failure. Resolve raw handles through the
   scoped contacts source per [contacts.md](contacts.md). Ask about unresolved
   handles before attributing contact.

Use only commands that read the local history. With `imsg` these are `chats`,
`group`, `history`, and `search`, each with JSON output and an explicit
`--limit`. Every other command sends, reacts, marks read, edits, or changes a
chat, or reaches the network, and stays unused here.

## Read a window

For a daily review's open days:

1. **List the chats** active in the window, with a limit. If the list comes
   back exactly at the limit, raise it or page until it does not; otherwise
   Messages is not read completely.
2. **Read each chat's history** for the window: start at local midnight of the
   first open day and end, exclusive, at the midnight after the last, each
   written as ISO 8601 with the user's UTC offset. A chat whose history returns
   exactly the limit is not fully read until a further page or narrower window
   returns less.
3. **Attribute each message.** An incoming message belongs to its sender's
   handle. An outgoing message counts toward a person only when the chat's
   participants identify them, such as a one-to-one chat. Group chats have
   many speakers: attribute by sender, never by membership.
4. **Judge contact** per person under the contact rules in
   [people.md](people.md#find-who-the-user-was-in-contact-with). Use each
   message's own timestamp.

For one person (a prep, a cleanup, or a single question), find their chat from
the handles in the named contacts source. Verify the match per
[contacts.md](contacts.md) and read only the window that can change the answer.

Use `search` only when a specific phrase matters and no chat can be chosen
first; its hits are candidates until the chat and sender are bound.

Read attachment metadata only when it changes a decision, and never convert or
open an attachment's contents.

## Keep message text out of notes

A proposed Person-note edit carries the durable meaning in the user's or the
agent's plain words. Leave handles and message history in their sources.
