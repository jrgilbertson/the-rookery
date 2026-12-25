# Machine setup

This is my new-machine manifest: the global agent instructions, skills,
plugins, MCP servers, and host tools I set up on every machine for Claude Code,
Codex, and Antigravity. An agent or a person can work through it top to bottom.
For a minimal single-harness setup with only the Rookery skills you need, start
with [README.md#install](README.md#install) instead.

The install commands use each source's current version.

## Global agent instructions

[GLOBAL-AGENTS.md](GLOBAL-AGENTS.md) on main is the canonical source of my global
instructions, and it changes only by pull request. Each machine installs it as
`~/.codex/AGENTS.md`, and every harness connects to that one installed file.
Agents in this repository do not load `GLOBAL-AGENTS.md` directly.

| Harness | Global instructions path | How to connect |
|---|---|---|
| Codex | `~/.codex/AGENTS.md` | Installed file: a regular file, or a symlink to one outside any repository checkout |
| Claude Code | `~/.claude/CLAUDE.md` | Single `@~/.codex/AGENTS.md` import line; in Orca, also symlink each profile's `CLAUDE.md` to it |
| Antigravity | `~/.gemini/config/AGENTS.md` | Symlink to the installed file |
| Grok | `~/.grok/AGENTS.md` | Symlink to the installed file |
| Cursor | `~/.cursor/rules/global-agents.mdc` | `.mdc` rule with `alwaysApply: true` YAML frontmatter (sync or wrap the installed file) |

Connect Claude Code with the import line. Impeccable deletes its instruction
block from `CLAUDE.md` whenever it refreshes its settings, because Claude Code
gets those lines from Impeccable's `SessionStart` hook; through a symlink that
deletion would hit the installed file every other harness reads. Orca leaves a
symlinked profile `CLAUDE.md` alone. Appending keeps any Claude-only
instructions already in the file:

```bash
printf '%s\n' '@~/.codex/AGENTS.md' >> ~/.claude/CLAUDE.md
```

### Install the canonical guidance

[`scripts/sync-global-agents.sh`](scripts/sync-global-agents.sh) copies
`GLOBAL-AGENTS.md` from main into each machine's `~/.codex/AGENTS.md` and leaves
that machine's Impeccable block alone (see [Impeccable](#impeccable)). It never
writes to the repository. On a new machine, copy the guidance into place, then
opt in once per clone. `cp -n` keeps an existing file; `--install` then updates
it or prints a diff of text that main never published.

```bash
mkdir -p "$(dirname ~/.codex/AGENTS.md)" && cp -n GLOBAL-AGENTS.md ~/.codex/AGENTS.md
git config rookery.globalAgentsSource ~/.codex/AGENTS.md
lefthook install
```

- **Changing guidance.** Edit `GLOBAL-AGENTS.md` in its own small pull request,
  from any machine. Keep its one-line Impeccable pointer: installs need it, and
  the fixture check fails without it. After the merge, each machine picks the
  change up on its next `git pull`.
- **Installing.** The `post-merge` hook runs
  `scripts/sync-global-agents.sh --install` after each `git pull` that merges
  or fast-forwards the current branch. It writes main's copy (`origin/main`, or
  `HEAD` on `main` when a clone has no `origin/main`) into the installed file
  and puts that machine's Impeccable block back on the pointer line. After a
  fetch-only pull or a `git pull --rebase`, run it by hand.
- **Checking.** Run `git fetch`, then `scripts/sync-global-agents.sh --check`.
  It changes nothing and exits 0 only when the installed file matches main's
  copy outside the Impeccable block. It fails when the clone has not opted in.
- **Text edited only on one machine.** `--install` prints a diff and leaves the
  file alone when it holds text main never published. Move what you want to keep
  into a pull request, remove it from the installed file, and run `--install`
  again. A failed hook does not fail `git pull`, so watch for the message.
- **Older copies.** An installed file that matches an older copy from main is
  updated, so a rule deleted only locally can come back; delete it in
  `GLOBAL-AGENTS.md` to make it stick.
- **Impeccable installed later.** Impeccable adds its block apart from the
  pointer line, and the script refuses to sync until you move the block, from
  its start line through its end line, onto the pointer line. Impeccable
  updates it in place from then on.
- **Outside the checkout.** The installed file stays outside every repository
  clone; the script refuses a symlink into the clone, where Impeccable's
  rewrites would land in the tracked file.

## Skills

Each line installs the listed skills from one source for the whole machine.
Impeccable, Playwright CLI, and text-to-cad install their own skills; see
their sections below.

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

## Plugins

| Plugin | Claude Code | Codex | Antigravity |
|---|---|---|---|
| Compound Engineering | `compound-engineering@compound-engineering-plugin` | `compound-engineering@compound-engineering-plugin` | `compound-engineering`, linked to Claude Code's copy |
| Pyright LSP | `pyright-lsp@claude-plugins-official` | | |
| Security guidance | `security-guidance@claude-plugins-official` | | |
| Supabase | `supabase@claude-plugins-official` | | |
| TypeScript LSP | `typescript-lsp@claude-plugins-official` | | |
| Vercel | `vercel@claude-plugins-official` | | |
| text-to-cad | `text-to-cad@earthtojake` | `text-to-cad@earthtojake` | `text-to-cad` |

The [text-to-cad installer](#text-to-cad) installs its plugin in all three
harnesses. Install the rest per harness.

Claude Code has the official marketplace built in; add Compound Engineering's
and install in user scope:

```bash
claude plugin marketplace add EveryInc/compound-engineering-plugin
claude plugin install compound-engineering@compound-engineering-plugin
claude plugin install pyright-lsp@claude-plugins-official
claude plugin install security-guidance@claude-plugins-official
claude plugin install supabase@claude-plugins-official
claude plugin install typescript-lsp@claude-plugins-official
claude plugin install vercel@claude-plugins-official
```

The two LSP plugins only connect Claude Code to a language server, so install
the servers too. The prefix puts them on a `PATH` folder that survives Node
version changes:

```bash
npm install -g --prefix ~/.local typescript-language-server typescript pyright
```

Codex leaves out PostHog's `posthog@posthog` plugin (`PostHog/ai-plugin`). It
bundles a local shell hook whose content hash drifts whenever Codex refreshes
its plugin cache, stalling headless Codex workers on startup for hook review.
Codex reaches PostHog through the [MCP server](#mcp-servers) instead.

```bash
codex plugin marketplace add EveryInc/compound-engineering-plugin
codex plugin add compound-engineering@compound-engineering-plugin
```

Antigravity (`agy plugin`) has no update command or marketplace auto-update.
On machines with Claude Code, link its plugin to Claude Code's auto-updating
marketplace checkout:

```bash
mkdir -p ~/.gemini/config/plugins
ln -s ~/.claude/plugins/marketplaces/compound-engineering-plugin ~/.gemini/config/plugins/compound-engineering
agy plugin validate ~/.gemini/config/plugins/compound-engineering
```

On machines without Claude Code, install a standalone copy, and to update it
run `agy plugin uninstall compound-engineering` and install again:

```bash
agy plugin install https://github.com/EveryInc/compound-engineering-plugin
```

## MCP servers

| Server | URL or command | Claude Code | Codex | Antigravity |
|---|---|---|---|---|
| `ai-elements` | `https://registry.ai-sdk.dev/api/mcp` | Added | Added | |
| `gemini-docs` | `uvx --from git+https://github.com/philschmid/gemini-api-docs-mcp gemini-docs-mcp` | Added | Added | |
| `impeccable` | `~/.agents/skills/impeccable/scripts/impeccable mcp` | Added | | |
| `lennysdata` | `https://mcp.lennysdata.com/mcp` | | Added | |
| `linear` | `https://mcp.linear.app/mcp` | claude.ai connector | ChatGPT linked app | Added |
| `livekit-cloud` | `https://api.livekit.cloud/mcp` | Added | Added | Added |
| `livekit-docs` | `https://docs.livekit.io/mcp` | Added | Added | Added |
| `openaiDeveloperDocs` | `https://developers.openai.com/mcp` | | Added | |
| `posthog` | `https://mcp.posthog.com/mcp` | claude.ai connector | Added, with header | Added, with header |
| `shadcn` | `npx shadcn@latest mcp` | Added | Added | Added |
| `supabase` | Bundled | Supabase plugin | ChatGPT linked app | |
| `vercel` | Bundled | Vercel plugin | ChatGPT linked app | |

The stdio commands need `npx` and `uvx`. Account connectors (claude.ai
connectors for Claude Code, ChatGPT linked apps for Codex) sign in once and
follow the account to every machine, so a server a connector supplies is not
added again. Antigravity has neither, so it adds Linear and PostHog directly.

PostHog's `x-posthog-mcp-consumer: plugin-learn` header lets
`learn posthog:instrument-product-analytics` work for
[automations/analytics-gap-audit.md](automations/analytics-gap-audit.md).

Claude Code:

```bash
claude mcp add --scope user --transport http ai-elements https://registry.ai-sdk.dev/api/mcp
claude mcp add --scope user --transport http livekit-cloud https://api.livekit.cloud/mcp
claude mcp add --scope user --transport http livekit-docs https://docs.livekit.io/mcp
claude mcp add --scope user --transport stdio shadcn -- npx shadcn@latest mcp
claude mcp add --scope user --transport stdio gemini-docs -- uvx --from git+https://github.com/philschmid/gemini-api-docs-mcp gemini-docs-mcp
claude mcp add --scope user --transport stdio impeccable -- ~/.agents/skills/impeccable/scripts/impeccable mcp
```

If Impeccable already registered its own server, the last command reports that
`impeccable` exists and changes nothing. Each Orca Claude profile has its own
configuration and needs these servers too: run the same commands with
`CLAUDE_CONFIG_DIR` set to the profile's `home` directory, under
`.config/orca/claude-profiles/*/home` (Linux) or
`Library/Application Support/orca/claude-profiles/*/home` (macOS) in your home
directory.

Codex:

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

`codex mcp add` has no `--header` flag, so after adding `posthog` and signing
in with OAuth, set the header in `~/.codex/config.toml`:

```toml
[mcp_servers.posthog]
url = "https://mcp.posthog.com/mcp"
http_headers.x-posthog-mcp-consumer = "plugin-learn"
```

Antigravity:

```bash
agy mcp add linear https://mcp.linear.app/mcp
agy mcp add --header "x-posthog-mcp-consumer: plugin-learn" posthog https://mcp.posthog.com/mcp
agy mcp add livekit-cloud https://api.livekit.cloud/mcp
agy mcp add livekit-docs https://docs.livekit.io/mcp
agy mcp add shadcn npx shadcn@latest mcp
```

## Impeccable

[Impeccable](https://github.com/pbakaus/impeccable) has its own installer and
updater. Use them, not `npx skills add`: the installer writes a separate copy
for each harness with that harness's command syntax and frontmatter, and
`npx impeccable update` updates only those copies.

```bash
npx impeccable install --global
npx impeccable update --global
```

Each machine's install writes its own instruction block into
`~/.codex/AGENTS.md`, between the `<!-- impeccable start -->` and
`<!-- impeccable end -->` lines, and rewrites it on each update. The canonical
[GLOBAL-AGENTS.md](GLOBAL-AGENTS.md) carries a one-line pointer in its place, and
the [sync script](#install-the-canonical-guidance) puts each machine's own block
back there when it installs.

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
installer. It installs `uv` if missing, installs or updates the `cad` command,
and runs `cad plugin install`, which installs or updates the plugin (and its
skills) in every agent app it finds. It also turns on the plugin's automatic
updates; run it again to update `cad` and the plugin at once.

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

## GitHub CLI

Install the `gh-stack` extension for stacked pull requests, and set
`GH_PROMPT_DISABLED=1` in non-interactive and agent shell environments (your
shell profile or service environment) so `gh` fails fast instead of waiting on
a prompt:

```bash
gh extension install github/gh-stack
export GH_PROMPT_DISABLED=1
```

## Optional host-specific setup

### Linux headless Chromium (AppArmor)

Playwright browser checks, such as `ce-test-browser` and `impeccable`, launch
Playwright's bundled headless Chromium. On Ubuntu 24.04 and later, where
AppArmor restricts unprivileged user namespaces
(`kernel.apparmor_restrict_unprivileged_userns=1`), Chromium's sandbox fails at
startup unless an AppArmor profile grants `userns` to the Playwright Chromium
binaries. Create `/etc/apparmor.d/playwright-chromium`:

```text
# Allow Playwright's bundled Chromium to use unprivileged user namespaces on Ubuntu 24.04+
abi <abi/4.0>,
include <tunables/global>

profile playwright-chromium /home/*/.cache/ms-playwright/**/chrome* flags=(unconfined) {
  userns,
}
```

Load it:

```bash
sudo apparmor_parser -r /etc/apparmor.d/playwright-chromium
```

If `PLAYWRIGHT_BROWSERS_PATH` puts the browsers outside the default user
cache, change the profile's binary path glob to match.
