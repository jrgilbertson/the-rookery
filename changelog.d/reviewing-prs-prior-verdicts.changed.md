- `reviewing-prs` now carries the operator's earlier verdicts forward. Each
  card shows the operator's newest verdict, the commit it named, when it was
  posted and the note as written. When a reader judges that nothing since has
  acted on that verdict, the card moves to an "Already decided, nothing new
  since" section after the cards that need a decision. Those cards drop out of
  the decisions-left count and out of `Next`, and nothing is copied for them
  unless the operator presses a verdict again. A merge verdict stands only at
  the commit it names. A later hold receipt, an author dispute or a failed
  read sends the card back for a fresh decision. Round files written before
  this change are refused; collect again.
