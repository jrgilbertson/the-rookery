- Every automation prompt now asks the owner for decisions on Impeccable Loop,
  one card per recommendation (or per numbered item in the Daily review) with
  the agent's recommendation on it, then stops until Loop wakes the chat on an
  answer. When Loop cannot take a card, the job asks in its chat as before.
  Each card carries a stable question key, and each run starts by recording
  answers to every earlier card whose finding has no decision yet, so an
  answer still lands when no wake comes.
