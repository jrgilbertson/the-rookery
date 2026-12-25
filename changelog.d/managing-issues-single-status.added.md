- `managing-issues` supports repositories that give each issue one status.
  `.agents/managing-issues.json` version 4 maps `triage`, `backlog`, `todo`,
  `in-progress`, `in-review`, `on-hold`, and `done` to the tracker's names in
  place of readiness labels, and on GitHub names the Project whose `Status`
  field holds them in `status_project`. A Captain's standing instruction covers
  routine status moves, while creating an issue or moving one out of `triage`
  still needs fresh approval. Version 3 configs stay valid and unchanged; new
  setups are offered version 4. Update the skill on every machine before moving
  a repository to version 4, because older copies reject it.
