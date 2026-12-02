- `personal-chief-of-staff` runs every `obsidian` CLI call with stdin closed
  (`</dev/null`) and a 30-second limit, so a stalled call fails fast instead of
  hanging a daily review for minutes.
