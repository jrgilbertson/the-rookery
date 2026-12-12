- `personal-chief-of-staff` accepts an answer on a numbered item's own
  question card as the user's reply to that item, only when the agent read the
  card itself and the tool reports the user gave its current answer. Card
  notes, thread replies, other cards, and answer words about other items stay
  content. The Daily review prompt no longer overrides the skill to allow this.
  An item approved on an earlier date's card is rebuilt and offered again on
  tonight's list with that approval's date, and nothing from an earlier date is
  written until the owner answers its new card. A new `card-injection` Eval
  Case covers card answers.
