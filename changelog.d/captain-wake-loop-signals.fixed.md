- `repo-captain` checks its wake loop first on every wake. If the loop
  died, the Captain reports why in that reply and restores the timer.
  The loop records TERM, HUP and INT even while sleeping or sending a wake.
  After SIGKILL or host loss, the Captain reports the missing exit record.
