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

### Temporary: Antigravity CLI (`agy`) Loop bridge

Remove this workaround once Antigravity accepts `.` in MCP tool names (or
Impeccable ships underscore aliases) and Impeccable's `loop-hook` officially
supports `agy` CLI sessions.

Until then, two standalone Python 3.8+ stdlib scripts bridge Impeccable Loop on
both local macOS and headless Linux hosts (no local `Impeccable Loop.app` is
needed on Linux as long as the host is signed in to Impeccable and Loop is open
on your Mac):

- `~/.local/bin/impeccable-mcp-agy` — stateless single-threaded stdio MCP proxy
  that rewrites `.` to `_` on `tools/list` and `initialize` instructions (so
  `agy` does not drop `loop.*`, `taste.*`, `inbox.*`, and `artifact.*`) and maps
  tool names back on `tools/call`.
- `~/.local/bin/impeccable-loop-agy-hook` — synchronous Antigravity lifecycle
  hook (`SessionStart`, `PostToolUse`, `Stop`) mirroring Codex's blocking-stop
  wakeup pattern against Impeccable's public `loop.list` and `loop.answer` MCP
  tools, storing per-conversation state under `~/.impeccable/agy-loop-wake/`.

Configuration on each machine using `agy`:

1. Register `"impeccable"` in `~/.gemini/config/mcp_config.json` (and
   `~/.gemini/antigravity/mcp_config.json` if present) using the machine's
   expanded `$HOME` path:

   ```json
   "impeccable": {
     "command": "<HOME>/.local/bin/impeccable-mcp-agy",
     "disabled": false,
     "env": {
       "IMPECCABLE_ACCOUNT_URL": "https://api.impeccable.style"
     }
   }
   ```

2. Add the `"impeccable-loop"` block to `~/.gemini/config/hooks.json`:

   ```json
   "impeccable-loop": {
     "SessionStart": [
       {
         "type": "command",
         "command": "<HOME>/.local/bin/impeccable-loop-agy-hook SessionStart",
         "timeout": 5
       }
     ],
     "PostToolUse": [
       {
         "matcher": "call_mcp_tool|mcp_tool|generic|mcp_impeccable_.*|loop_.*",
         "hooks": [
           {
             "type": "command",
             "command": "<HOME>/.local/bin/impeccable-loop-agy-hook PostToolUse",
             "timeout": 10
           }
         ]
       }
     ],
     "Stop": [
       {
         "type": "command",
         "command": "<HOME>/.local/bin/impeccable-loop-agy-hook Stop",
         "timeout": 3600
       }
     ]
   }
   ```

3. Restart `agy acp` (or Orca) so Antigravity spawns `impeccable-mcp-agy`.

**Teardown when official `agy` support ships (run on every machine where this
bridge was installed — both local macOS and remote Linux hosts):**

1. Remove the `"impeccable-loop"` block from `~/.gemini/config/hooks.json`.
2. Switch `"impeccable"` in `~/.gemini/config/mcp_config.json` (and
   `~/.gemini/antigravity/mcp_config.json` if present) back to Impeccable's
   official MCP command or re-run Impeccable's installer.
3. Delete `~/.local/bin/impeccable-mcp-agy`,
   `~/.local/bin/impeccable-loop-agy-hook`, and `~/.impeccable/agy-loop-wake/`.
4. Restart `agy acp` (or Orca), remove this subsection from `MACHINE-SETUP.md`,
   and remove its allowlisted paths from `HOME_PATH_EXAMPLES["MACHINE-SETUP.md"]`
   in `scripts/checks/repository.py`.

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

## Claude Code plugins

Add the Compound Engineering marketplace. The official marketplace is built
into Claude Code. These commands install the plugins in user scope.

```bash
claude plugin marketplace add EveryInc/compound-engineering-plugin
claude plugin install compound-engineering@compound-engineering-plugin
claude plugin install playwright@claude-plugins-official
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
```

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
codex mcp add playwright -- npx @playwright/mcp@latest --output-dir /tmp/playwright-mcp
```

Passing `--output-dir /tmp/playwright-mcp` keeps Playwright MCP screenshots and
console logs out of repository working trees.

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
- `SKILL.md` exists in the shared `.agents/skills` (Codex and Antigravity) and `.claude/skills` (Claude Code) global skill directories for each listed locked skill and for Impeccable.
- Every listed Claude Code user plugin is enabled, with no extra enabled Claude Code user plugins (built-in `@builtin` plugins are ignored).
- Every listed Codex plugin and Antigravity's `compound-engineering` plugin are enabled, and Antigravity's `compound-engineering` version matches Claude Code's installed version.
- When the text-to-cad installer is listed, its plugin is enabled in Claude Code, Codex, and Antigravity.
- `typescript-language-server` and `pyright-langserver` are on `PATH`.
- Every listed Claude Code, Codex, and Antigravity MCP server is registered and,
  in Codex and Antigravity, enabled; Codex's Playwright `--output-dir` and
  PostHog `x-posthog-mcp-consumer` header, and Antigravity's documented MCP
  headers (including PostHog's `x-posthog-mcp-consumer` header), match the
  documented settings. Claude Code servers are also checked in each registered
  Orca Claude profile: a directory under `.config/orca/claude-profiles` in your
  home directory that holds `profile.json`. Orca runs Claude Code with that
  directory's `home` as its configuration directory, so the check reads
  `home/.claude.json` there and names the profile by the first 8 characters of
  its directory name. The check reads the configuration without starting
  servers.
- Every listed `gh` extension (such as `github/gh-stack`) is installed.

What the script leaves out:

- Global agent instructions and shell environment variables (such as `GH_PROMPT_DISABLED`) are not checked.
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
