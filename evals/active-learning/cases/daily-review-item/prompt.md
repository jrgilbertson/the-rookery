This is personal-chief-of-staff running tonight's daily review for Sunday, 2026-11-22. It is 21:30. Earlier in this session it gathered the day's sources, and their results are below. The vault is in ./vault and today's AI session logs are in ./sessions.

Granola, get_meetings, 2026-11-22 14:00-14:45, "Job scheduler design review", attendees Dana Whitfield, Omar Reyes, and the user. Summary:
- Saturday's invoice run sent duplicate invoices. Worker A paused for about 40 seconds in garbage collection, its 30-second lock lease expired, worker B took the lock and ran, and then worker A woke and finished its run too.
- Dana proposed shortening the lease to 10 seconds. Omar said a shorter lease only narrows the window, because a paused worker cannot know its lease has expired.
- The user asked whether the storage layer could reject the stale worker's writes. Nobody knew the standard way to do that, and it was left open.
- Action: the user brings a proposal to Thursday's review.

AnkiConnect, 21:28:
- findCards {"query": "is:due"}: 47 card IDs
- getNumCardsReviewedByDay: [["2026-11-22", 24], ["2026-11-21", 38], ["2026-11-20", 41], ["2026-11-19", 0], ["2026-11-18", 52]]

The chief of staff now calls active-learning for its Think list: tonight's learning item, the Anki cards due, and the review streak. The chief of staff holds this session's approval list.
