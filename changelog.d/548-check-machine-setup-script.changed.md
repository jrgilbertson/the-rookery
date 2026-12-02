- Moved the `MACHINE-SETUP.md` machine check out of its inline Python heredoc
  into `scripts/check-machine-setup.py`, which reads `MACHINE-SETUP.md` from the
  working directory or falls back to the repository root. The offline test now
  runs the script directly instead of scraping it out of the Markdown.
