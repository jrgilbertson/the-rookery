- The repo-captain wake-loop tests now wait out their startup timeouts at the
  same time instead of one after another, which shortens the slowest part of
  the repository gate. The cases and their assertions are unchanged.
