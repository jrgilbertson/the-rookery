- `repo-captain` prefers a clean, reversible root-cause fix over a temporary
  workaround. When that fix is blocked or out of scope and the workaround
  would weaken an existing guard, such as a runtime-version, lint, or review
  check, the Captain asks the operator with a Loop `Decision` instead of
  approving the bypass. Each new unread autonomous call also goes out at once
  as a non-blocking Loop card saying work continues under the recorded choice;
  the card's ID is stored on the `state.md` entry, and keeping or revising the
  call on Loop, or settling it in chat, clears the entry. When Loop can't take
  the card, the entry waits for the next chat check-in as before.
