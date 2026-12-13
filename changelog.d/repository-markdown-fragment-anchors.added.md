- `scripts/checks/repository.py` now validates cross-file and same-file
  relative Markdown `#fragment` anchors against GitHub-style ATX heading slugs
  and explicit HTML `id`/`name` anchors outside YAML frontmatter and fenced
  code blocks, while keeping frozen archived eval records exempt.
