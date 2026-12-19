# Machine setup

This file documents my full personal machine manifest: the global agent
instructions, ~80 skills, plugins, MCP servers, and three-harness
(`claude`, `codex`, and `agy`) verification script I keep in sync across my
machines. If you want a minimal single-harness setup with only the Rookery
skills you need, start with [README.md#install](README.md#install) instead.

The install commands below use each source's current version.

## Global agent instructions

Keep one canonical global instructions file on each machine (for example,
`~/.codex/AGENTS.md`) and point every harness you use to it, so changes stay in
one place instead of drifting across tools. [GLOBAL-AGENTS.md](GLOBAL-AGENTS.md)
is a published reference copy; agents in this repository do not load it
directly. A second machine keeps its own canonical file current from
`git pull`; see [Sync with the published copy](#sync-with-the-published-copy).

| Harness | Global instructions path | How to connect |
|---|---|---|
| Codex | `~/.codex/AGENTS.md` | Canonical file: a regular file, or a symlink to one outside any repository checkout, never a symlink into a clone |
| Claude Code | `~/.claude/CLAUDE.md` | Single `@~/.codex/AGENTS.md` import line; in Orca, also symlink each profile's `CLAUDE.md` to it |
| Antigravity | `~/.gemini/config/AGENTS.md` | Symlink to the canonical file |
| Grok | `~/.grok/AGENTS.md` | Symlink to the canonical file |
| Cursor | `~/.cursor/rules/global-agents.mdc` | `.mdc` rule with `alwaysApply: true` YAML frontmatter (sync or wrap the canonical file) |

Connect Claude Code with the import line, not a symlink. Impeccable writes its
own instruction block into Codex's `~/.codex/AGENTS.md`, but Claude Code gets
those lines from Impeccable's `SessionStart` hook instead, so Impeccable deletes
the block from `CLAUDE.md` whenever it refreshes its settings. Through a symlink,
that deletes the block from the canonical file, and every harness that reads it
loses the block. The import line leaves Impeccable nothing to delete, and Loop
still reports Claude Code as connected. Orca leaves a symlinked profile
`CLAUDE.md` alone.

If `~/.claude/CLAUDE.md` is already a symlink from an earlier setup, remove the
symlink (not its target) before writing the import line; writing through the
link overwrites the canonical file with a self-import. If `~/.claude/CLAUDE.md`
is a regular file with standalone Claude-only instructions, keep them and add
`@~/.codex/AGENTS.md` to the file instead of replacing it:

```bash
if [ -L ~/.claude/CLAUDE.md ]; then rm ~/.claude/CLAUDE.md; fi
printf '%s\n' '@~/.codex/AGENTS.md' >> ~/.claude/CLAUDE.md
```

### Sync with the published copy

[`scripts/sync-global-agents.sh`](scripts/sync-global-agents.sh) keeps
`GLOBAL-AGENTS.md` and each machine's canonical file in step, leaving out
Impeccable's machine-local block (see [Impeccable](#impeccable)). Every machine
opts in the same way, once per clone:

```bash
git config rookery.globalAgentsSource ~/.codex/AGENTS.md
lefthook install
```

On the machine where you edit guidance, run the script with no arguments after
a change and ship `GLOBAL-AGENTS.md` as its own small PR; the pre-push check
fails while the published copy is stale. On every opted-in machine, the
`post-merge` hook runs `scripts/sync-global-agents.sh --install` after each
`git pull`. It writes main's copy (`origin/main`, or `HEAD` on `main` when a
clone has no `origin/main`) into `~/.codex/AGENTS.md` and puts that machine's
own Impeccable block back where the pointer line is. A local file that matches
an older published copy counts as out of date and is updated, so a published
rule you delete only locally can come back if what remains matches an older
copy; publish the deletion to make it stick. When the local
file holds text outside the block that no published copy contains, it prints a
diff and leaves the file alone. Git runs `post-merge` only when a pull merges
or fast-forwards the current branch. After a pull that only fetches (a feature
branch already up to date with its upstream) or a `git pull --rebase`, run
`scripts/sync-global-agents.sh --install` by hand.

To set up a new machine with no `~/.codex/AGENTS.md` yet, copy the published
guidance into place, then opt in as above. `cp -n` never replaces an existing
file; a machine that already has one keeps it, and `--install` then updates it
or prints a diff of the text that was never published:

```bash
mkdir -p "$(dirname ~/.codex/AGENTS.md)" && cp -n GLOBAL-AGENTS.md ~/.codex/AGENTS.md
```

If Impeccable
is installed after that, it adds its block apart from the pointer line, and
the script refuses to sync until you move the block, from its start line
through its end line, onto the pointer line. Impeccable updates the block in
place from then on.

Keep `~/.codex/AGENTS.md` out of the checkout. Through a symlink into the
clone, Impeccable's rewrites would land in the tracked copy, so the script
refuses one. To convert a machine set up that way, replace the link with a
regular copy of its current content. Only after that succeeds, discard
Impeccable's edits to the clone's copy, staged or not, so the pull can update
it. Then pull and install. Each step runs only if the one before it worked:

```bash
tmp=$(mktemp) && cp ~/.codex/AGENTS.md "$tmp" && chmod 644 "$tmp" && mv "$tmp" ~/.codex/AGENTS.md &&
  git restore --source=HEAD --staged --worktree -- GLOBAL-AGENTS.md &&
  git pull &&
  scripts/sync-global-agents.sh --install
```

## Install with the skills CLI

Each line installs the listed skills from one source for the whole machine.

```bash
npx skills add ai-evals-course/evals-skills -g -y --skill build-review-interface error-discovery eval-audit evals-start evaluate-rag generate-synthetic-data validate-evaluator write-code-eval write-judge-prompt
npx skills add cathrynlavery/diagram-design -g -y --skill diagram-design
npx skills add emilkowalski/skills -g -y --skill break-ui mobile-native
npx skills add github/gh-stack -g -y --skill gh-stack
npx skills add GoogleChrome/modern-web-guidance -g -y --skill modern-web-guidance
npx skills add harshaneel/humanize -g -y --skill ai-check
npx skills add https://docs.stripe.com -g -y --skill connect-recommend connect-required-verification-information metronome stripe-apps stripe-best-practices stripe-directory stripe-docs stripe-implementation-planner stripe-pay stripe-projects
npx skills add jrgilbertson/networked-thinking-skills -g -y --skill atomic-note atomic-note-audit
npx skills add jrgilbertson/the-rookery -g -y --skill active-learning checking-skill-portability managing-issues managing-obsidian-tasks personal-chief-of-staff repo-captain storm-research
npx skills add livekit/agent-skills -g -y --skill building-livekit-agents debugging-livekit-agents operating-livekit-agents reading-livekit-docs running-livekit-simulations testing-livekit-agents writing-livekit-scenarios
npx skills add mattpocock/skills -g -y --skill codebase-design domain-modeling grill-me grill-with-docs grilling improve-codebase-architecture setup-matt-pocock-skills wizard writing-for-agents
npx skills add millionco/react-doctor -g -y --skill improve-react improve-threejs performance react-doctor
npx skills add morluto/rea -g -y --skill reverse-engineer-anything
npx skills add mvanhorn/cli-printing-press -g -y --skill printing-press printing-press-amend printing-press-import printing-press-output-review printing-press-polish printing-press-publish printing-press-reprint printing-press-retro printing-press-score
npx skills add mvanhorn/last30days-skill -g -y --skill last30days
npx skills add obsidianmd/obsidian-skills -g -y --skill defuddle json-canvas knap obsidian-bases obsidian-cli obsidian-headless obsidian-markdown
npx skills add tmchow/illo-skill -g -y --skill illo
npx skills add vercel-labs/agent-skills -g -y --skill vercel-composition-patterns vercel-optimize vercel-react-best-practices
npx skills add vercel-labs/skills -g -y --skill find-skills
npx skills add wheresryan22/anatomy -g -y --skill anatomy
```

Modern Web Guidance sends anonymous usage telemetry, including the search
queries agents write. I leave telemetry on. Its only switch,
`DISABLE_TELEMETRY=1`, also turns off Claude Code's feature flags, which
`/skill-doctor` needs.

## Impeccable

[Impeccable](https://github.com/pbakaus/impeccable) has its own installer and
updater:

```bash
npx impeccable install --global
npx impeccable update --global
```

Every machine that runs `npx impeccable install --global` writes its own
instruction block into `~/.codex/AGENTS.md`, between the
`<!-- impeccable start -->` and `<!-- impeccable end -->` lines, and rewrites
it on each update. The published [GLOBAL-AGENTS.md](GLOBAL-AGENTS.md) carries
only a one-line pointer in its place: the sync script leaves the block out when
it publishes or checks the copy, and puts each machine's own block back when it
installs the copy (see [Sync with the published copy](#sync-with-the-published-copy)).

Install Impeccable only this way, never with `npx skills add`. Its installer
writes a separate copy for each harness, with that harness's command syntax
and frontmatter. `npx skills add` instead symlinks every harness folder to
`~/.agents/skills/impeccable`, so Claude Code loads the Codex copy, and
`npx impeccable update` then reports "Linked skills found", suggests
`git submodule update --remote`, and updates only the copied folders. To
repair a machine set up that way, remove each `~/<harness>/skills/impeccable`
symlink that the update lists, run `npx impeccable install --global --yes`,
then `npx impeccable update --global`. The update should then print "Skills
are up to date".

### Loop answers on Linux

On macOS, add each agent under Agents in the Impeccable Loop app. The app wakes
them, and nothing below is needed.

A headless Linux host has no Loop app. There, one user service runs
Impeccable's own `impeccable loop listen` and passes each answer or thread
reply to the Orca chat that asked. It works the same for Claude Code, Codex,
and Antigravity. The host must be signed in to Impeccable.

The chat's ID travels at the end of the card's `question_key`, so the canonical
global instructions need this line:

> When `ORCA_AGENT_SESSION_ID` is set, end every Loop `question_key` with `/`
> and its value: Loop then wakes this chat when the card is answered or gets a
> reply, so end your turn after posting. Keys match without that ending:
> before reposting a card another chat posted, withdraw the old one.

Install and start the service:

```bash
mkdir -p ~/.config/systemd/user
cat > ~/.config/systemd/user/impeccable-loop-listen.service <<'EOF'
[Unit]
Description=Wake Orca chats on Impeccable Loop answers
After=network-online.target

[Service]
ExecStart=%h/.impeccable/bin/mcp loop listen --replay --exec '\
  out=$$(%h/.config/orca/cli/bin/orca agent send --environment local --json \
    "orca_session_id:$${IMPECCABLE_QUESTION_KEY##*/}" \
    "Impeccable Loop: card $$IMPECCABLE_CARD_ID was answered or got a reply. Read it with loop.answer and continue." 2>&1) || \
  case $$out in \
    *agent_unknown*|*agent_invalid_id*|*agent_terminal_unsupported*) ;; \
    *) echo "$$out"; exit 1 ;; \
  esac'
Restart=always
RestartSec=5
StandardOutput=append:%h/.impeccable/loop-listen.log

[Install]
WantedBy=default.target
EOF
systemctl --user daemon-reload
systemctl --user enable --now impeccable-loop-listen
loginctl enable-linger
```

- **Pending wakes replay when the service starts.** `--replay` sends pending
  deliveries (unread answers and thread replies on open cards) once whenever
  the service starts after downtime, a crash, or a reboot, without periodic
  restarts that re-wake chats on open cards with thread replies. If Orca
  transiently reports an existing chat as `agent_unknown` while the service
  stays running, run `systemctl --user restart impeccable-loop-listen` or read
  the card with `loop.answer`.
- **If Orca is down, the listener retries until the send works.** It writes each
  failure to `loop-listen.log` in Impeccable's home folder.
- **Some cards wake nobody.** The service drops a card whose key does not end in
  the ID of a chat on this Orca. That covers Impeccable Studio's artifact cards,
  which set their own key, and agents running in a plain terminal, which
  `orca agent send` refuses. Check those cards with `loop.answer`.

## text-to-cad

[text-to-cad](https://github.com/earthtojake/text-to-cad) has its own
installer. It installs `uv` if it is missing, installs or updates the `cad`
command, and runs `cad plugin install`. That command installs or updates the
plugin in every agent app it finds: `text-to-cad@earthtojake` in Claude Code
and Codex, and `text-to-cad` in Antigravity. The plugin brings text-to-cad's
skills, so they are not in the skills CLI list above. The installer also turns
on the plugin's automatic updates; run it again to update `cad` and the plugin
at once.

```bash
curl -fsSL https://texttocad.dev/install.sh | sh
```

`cad` sends usage stats and crash reports, and the installer sends an anonymous
report when it fails. Set `DO_NOT_TRACK=1` for one run
(`curl -fsSL https://texttocad.dev/install.sh | DO_NOT_TRACK=1 sh`), or run
`cad telemetry off` to turn both off for good.

On Linux, `cad` needs the system OpenGL library, `libGL.so.1`. On Debian and
Ubuntu, install the `libgl1` package.

## Playwright CLI

Agents drive a browser through Microsoft's
[Playwright CLI](https://github.com/microsoft/playwright-cli) and the skill that
ships with it, not through Playwright MCP, so no harness loads browser tool
schemas into every session.

On Linux, install the CLI and its own Chromium. The config file makes Chromium
the default; without it, `playwright-cli open` looks for Google Chrome and
fails. Ubuntu may also need the
[AppArmor profile](#linux-headless-chromium-apparmor).

```bash
npm install -g --prefix ~/.local @playwright/cli@latest
playwright-cli install-browser chromium
mkdir -p ~/.playwright
echo '{"browser": {"browserName": "chromium"}}' > ~/.playwright/cli.config.json
```

On macOS, the CLI uses the installed Google Chrome, so it needs no config file:

```bash
npm install -g @playwright/cli@latest
```

On both, install the skill once for Codex and Antigravity, and link Claude Code
to the same copy. After updating the CLI, run the first command again so the
skill matches it:

```bash
playwright-cli install --skills=agents --global
ln -sfn ../../.agents/skills/playwright-cli ~/.claude/skills/playwright-cli
```

## Claude Code plugins

Add the Compound Engineering marketplace. The official marketplace is built
into Claude Code. These commands install the plugins in user scope.

```bash
claude plugin marketplace add EveryInc/compound-engineering-plugin
claude plugin install compound-engineering@compound-engineering-plugin
claude plugin install pyright-lsp@claude-plugins-official
claude plugin install security-guidance@claude-plugins-official
claude plugin install supabase@claude-plugins-official
claude plugin install typescript-lsp@claude-plugins-official
claude plugin install vercel@claude-plugins-official
```

The two language server plugins only connect Claude Code to a language server.
They do nothing until the servers themselves are on the `PATH`, so install
those too. The prefix puts them in a folder that is already on the `PATH` and
does not change when the Node version does.

```bash
npm install -g --prefix ~/.local typescript-language-server typescript pyright
```

## Codex plugins

PostHog's `posthog@posthog` plugin (`PostHog/ai-plugin`) is left out on purpose.
It bundles a local shell hook whose content hash drifts whenever Codex refreshes
its plugin cache, stalling headless Codex workers on startup for hook review.
Codex connects to PostHog directly through the HTTP MCP server below instead.

```bash
codex plugin marketplace add EveryInc/compound-engineering-plugin
codex plugin add compound-engineering@compound-engineering-plugin
```

## Antigravity plugins

Antigravity (`agy plugin`) has no built-in `update` command or marketplace
auto-update, so a standalone install stays pinned at the version cloned at
install time and can silently drift behind Claude Code.

On machines with Claude Code, symlink Antigravity's Compound Engineering plugin
to Claude Code's auto-updating marketplace checkout, which ships a root-native
`plugin.json` and `skills/` bundle that passes `agy plugin validate`. If you
previously installed a standalone copy, run
`agy plugin uninstall compound-engineering` first so `ln -s` does not place the
symlink inside the existing directory.

```bash
mkdir -p ~/.gemini/config/plugins
ln -s ~/.claude/plugins/marketplaces/compound-engineering-plugin ~/.gemini/config/plugins/compound-engineering
agy plugin validate ~/.gemini/config/plugins/compound-engineering
```

On machines without Claude Code, install the standalone copy directly and
reinstall (`agy plugin uninstall compound-engineering`, then install again)
when you want to update:

```bash
agy plugin install https://github.com/EveryInc/compound-engineering-plugin
```

## Claude Code MCP servers

Run these in addition to installing the plugins, which register their bundled
servers. The stdio commands require `npx` and `uvx`.

Linear and PostHog are left out on purpose. Claude Code gets both from the
claude.ai account's connectors, which sign in once for every machine, so a
Linear plugin or a user-scope PostHog server here would load the same tools a
second time.

```bash
claude mcp add --scope user --transport http ai-elements https://registry.ai-sdk.dev/api/mcp
claude mcp add --scope user --transport http livekit-cloud https://api.livekit.cloud/mcp
claude mcp add --scope user --transport http livekit-docs https://docs.livekit.io/mcp
claude mcp add --scope user --transport stdio shadcn -- npx shadcn@latest mcp
claude mcp add --scope user --transport stdio gemini-docs -- uvx --from git+https://github.com/philschmid/gemini-api-docs-mcp gemini-docs-mcp
claude mcp add --scope user --transport stdio impeccable -- ~/.agents/skills/impeccable/scripts/impeccable mcp
```

Impeccable may already have registered its own server. The last command then
reports that `impeccable` exists and changes nothing.

Each Orca Claude profile has its own configuration and needs these servers too.
Run the same commands with `CLAUDE_CONFIG_DIR` set to the profile's `home`
directory.

## Codex MCP servers

Linear, Supabase, and Vercel are left out on purpose because Codex gets them
from the apps linked to the ChatGPT account, which follow the account to Codex
desktop and the CLI.

```bash
codex mcp add ai-elements --url https://registry.ai-sdk.dev/api/mcp
codex mcp add gemini-docs -- uvx --from git+https://github.com/philschmid/gemini-api-docs-mcp gemini-docs-mcp
codex mcp add livekit-cloud --url https://api.livekit.cloud/mcp
codex mcp add livekit-docs --url https://docs.livekit.io/mcp
codex mcp add posthog --url https://mcp.posthog.com/mcp
codex mcp add shadcn -- npx shadcn@latest mcp
codex mcp add lennysdata --url https://mcp.lennysdata.com/mcp
codex mcp add openaiDeveloperDocs --url https://developers.openai.com/mcp
```

`codex mcp add` has no `--header` flag, so after adding `posthog` (and signing
in via OAuth), add the static consumer header under `[mcp_servers.posthog]` in
`~/.codex/config.toml` so `learn posthog:instrument-product-analytics` works for
[automations/analytics-gap-audit.md](automations/analytics-gap-audit.md):

```toml
[mcp_servers.posthog]
url = "https://mcp.posthog.com/mcp"
http_headers.x-posthog-mcp-consumer = "plugin-learn"
```

## Antigravity MCP servers

Antigravity has no `claude.ai` connectors or ChatGPT linked apps, so Linear and
PostHog are registered directly with `agy mcp add`. The `x-posthog-mcp-consumer`
header keeps `learn posthog:instrument-product-analytics` working for
[automations/analytics-gap-audit.md](automations/analytics-gap-audit.md), giving
Claude Code (connector), Codex (HTTP MCP), and Antigravity (HTTP MCP) consistent
PostHog access across machines. The LiveKit and shadcn servers match the Claude
Code and Codex lists; the `shadcn` stdio command requires `npx`. Extra
Antigravity MCP servers from local configuration are allowed by the check below,
just like Codex MCP servers.

```bash
agy mcp add linear https://mcp.linear.app/mcp
agy mcp add --header "x-posthog-mcp-consumer: plugin-learn" posthog https://mcp.posthog.com/mcp
agy mcp add livekit-cloud https://api.livekit.cloud/mcp
agy mcp add livekit-docs https://docs.livekit.io/mcp
agy mcp add shadcn npx shadcn@latest mcp
```

## GitHub CLI

Install the `gh-stack` extension used for stacked pull requests:

```bash
gh extension install github/gh-stack
```

Set `GH_PROMPT_DISABLED=1` in non-interactive and agent shell environments (for
example, in your shell profile or service environment) so `gh` fails fast
instead of hanging on interactive prompts:

```bash
export GH_PROMPT_DISABLED=1
```

## Check a machine against this list

Run [`scripts/check-machine-setup.py`](scripts/check-machine-setup.py) from the
repository root with Python 3.9 or later, all three harness CLIs (`claude`,
`codex`, and `agy`), and `gh`. It prints nothing and exits with status 0 when
the machine matches this manifest. Any line it prints is drift, and it then
exits with status 1. It checks that:

- Every listed skill is in the skills CLI lock, with no unlisted skills managed by the skills CLI.
- `SKILL.md` exists in the shared `.agents/skills` (Codex and Antigravity) and `.claude/skills` (Claude Code) global skill directories for each listed locked skill, for Impeccable, and for Playwright CLI.
- Every listed Claude Code user plugin is enabled, with no extra enabled Claude Code user plugins (built-in `@builtin` plugins are ignored).
- Every listed Codex plugin and Antigravity's `compound-engineering` plugin are enabled, and Antigravity's `compound-engineering` version matches Claude Code's installed version.
- When the text-to-cad installer is listed, its plugin is enabled in Claude Code, Codex, and Antigravity.
- `typescript-language-server` and `pyright-langserver` are on `PATH`.
- `playwright-cli` is on `PATH` and, on Linux only, `.playwright/cli.config.json` in your home directory sets `browser.browserName` to `chromium`.
- Every listed Claude Code, Codex, and Antigravity MCP server is registered and,
  in Codex and Antigravity, enabled; Codex's PostHog `x-posthog-mcp-consumer`
  header and Antigravity's documented MCP headers (including PostHog's
  `x-posthog-mcp-consumer` header) match the documented settings. Claude Code
  servers are also checked in each registered Orca Claude profile: a directory
  that holds `profile.json` under `.config/orca/claude-profiles` (Linux) or
  `Library/Application Support/orca/claude-profiles` (macOS) in your home
  directory. Orca runs Claude Code with that directory's `home` as its
  configuration directory, so the check reads `home/.claude.json` there and
  names the profile by the first 8 characters of its directory name. The check
  reads the configuration without starting servers.
- Every listed `gh` extension (such as `github/gh-stack`) is installed.

What the script leaves out:

- Global agent instructions and shell environment variables (such as `GH_PROMPT_DISABLED`) are not checked.
- The script does not check that Playwright CLI's Chromium is installed.
- Extra Codex plugins, Codex MCP servers, Antigravity plugins, Antigravity MCP servers, and `gh` extensions are allowed because they can come from the harness or local configuration.

```bash
python3 scripts/check-machine-setup.py
```

## Optional host-specific setup

### Linux headless Chromium (AppArmor)

Playwright browser checks, such as `ce-test-browser` and `impeccable`, launch
Playwright's bundled headless Chromium. On Ubuntu 24.04 and later Linux hosts
where AppArmor restricts unprivileged user namespaces
(`kernel.apparmor_restrict_unprivileged_userns=1`), Chromium's sandbox fails
at startup unless an AppArmor profile grants `userns` to the Playwright
Chromium binaries.

Create `/etc/apparmor.d/playwright-chromium` with a portable user-cache glob:

```text
# Allow Playwright's bundled Chromium to use unprivileged user namespaces on Ubuntu 24.04+
abi <abi/4.0>,
include <tunables/global>

profile playwright-chromium /home/*/.cache/ms-playwright/**/chrome* flags=(unconfined) {
  userns,
}
```

Load the profile with:

```bash
sudo apparmor_parser -r /etc/apparmor.d/playwright-chromium
```

If Playwright browsers live under a custom `PLAYWRIGHT_BROWSERS_PATH` outside
the default user cache directory, adjust the binary path glob in the profile to
match that location.
