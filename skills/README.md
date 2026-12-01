# The skills

This directory is the published catalog. Each skill lives in its own folder as `skills/<name>/SKILL.md` plus any bundled references, scripts, or assets, and each installs individually. You never need to adopt the whole repository.

```bash
# list available skills
npx skills add jrgilbertson/the-rookery --list

# install one skill
npx skills add jrgilbertson/the-rookery --skill <name>
```

Skills here follow the [Agent Skills](https://agentskills.io) format used by
Claude Code, Codex, Antigravity, and other compatible harnesses. Installation
and runtime behavior remain harness-specific.

Find the current catalog in the [README](../README.md#the-skills), package
conventions in [SKILLS.md](../SKILLS.md), and evaluation guidance in
[EVALS.md](../EVALS.md).
