- `managing-issues` spends fewer tracker calls and fits capped approval
  channels. A duplicate check searches the tracker for the draft's key terms
  and reads comments only on the matching issues. Linear rereads team metadata
  once per batch, immediately before the first write, while each issue's
  identity is still reread before its write and read back after. When the
  approval channel caps message length, the complete preview goes on a private
  linked page and the message shows one line per effect plus the exact
  approval question.
