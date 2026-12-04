- `personal-chief-of-staff` now accepts Granola's short `not_` meeting IDs
  alongside legacy UUIDs, so new meetings are no longer rejected as malformed,
  and it resolves the legacy UUIDs stored in older meeting notes through
  Granola before treating a meeting as unfiled, so those meetings are not
  proposed twice.
