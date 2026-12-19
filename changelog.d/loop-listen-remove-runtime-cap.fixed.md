- Removed `RuntimeMaxSec=30min` from the Linux `impeccable-loop-listen.service`
  unit in `MACHINE-SETUP.md` so waiting Orca chats stop receiving 30-minute
  replay wakes on open cards with thread replies while keeping `--replay` active
  on service start, crash, and reboot. On existing Linux hosts, delete
  `RuntimeMaxSec=30min` from `impeccable-loop-listen.service`, run
  `systemctl --user daemon-reload`, and restart `impeccable-loop-listen`.
