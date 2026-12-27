- The Sessions audit now checks disk space on each host every night. Its full
  report records percent used, GiB free, and the sizes of common cache and state
  folders. Above 85% used, it reports one finding with the five largest folders
  and how much each has grown. It never deletes anything. Sync live
  `sessions-audit` jobs that hold their own copy of the prompt.
