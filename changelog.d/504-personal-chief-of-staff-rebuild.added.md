- `managing-obsidian-tasks` now lives in this repository and installs from
  `jrgilbertson/the-rookery`. It defers to the official `obsidian-cli`,
  `obsidian-markdown`, and `obsidian-bases` skills instead of bundling its own
  CLI scripts, reads task locations from the vault's agent guide, and accepts
  an item `personal-chief-of-staff` already previewed to the user as approved,
  reporting applied, changed since approval, or failed. An offline fixture check
  covers the shipped Base, template, and structure note.
- The Wind-down automation, a thin nightly prompt for
  `personal-chief-of-staff` that runs in a folder workspace on the live vault.
  Permission prompts stay on, and outward tools ask on each call. It is the one
  automation that writes nothing to the shared history repository, and
  Sessions audit reviews its conversations like any other, recording personal
  threads by category only.
