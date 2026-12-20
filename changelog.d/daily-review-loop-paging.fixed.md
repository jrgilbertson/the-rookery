- `automations/daily-review.md` now pins `from: "Daily review"`, requires the
  `daily-review-[YYYY-MM-DD]-item-[N]` question key prefix, omits `repo`, and
  reads unread earlier-date answers at the start of each run with stock
  `loop.answer` (`nextCursor` paging) filtered by the `daily-review-` prefix.
