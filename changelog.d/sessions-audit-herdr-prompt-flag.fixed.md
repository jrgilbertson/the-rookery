- The Sessions audit can start its paired-host worker through Herdr when the
  agent is Antigravity. The launch step now passes `agy` its first message with
  `-i`; before, `agy` rejected the message and exited.
