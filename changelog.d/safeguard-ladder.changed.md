- Replaced the two safeguard ladders in `TESTING.md` and `WORKFLOWS.md` with
  one prevention pyramid in `TESTING.md`. From the bottom: code design,
  permissions and sandbox, checks (types, lint rules, and tests, run by Git
  hooks and CI), and instructions (path-scoped rules, skills, and prose). The
  safeguards diagram is redrawn as that pyramid, the glossary defines
  Safeguard, Check, and Instruction, and `TESTING.md` drops its repository
  validation section, which other docs already cover.
