import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import {
  chmodSync,
  existsSync,
  lstatSync,
  mkdirSync,
  mkdtempSync,
  readdirSync,
  readFileSync,
  realpathSync,
  rmSync,
  writeFileSync,
} from 'node:fs';
import { createRequire } from 'node:module';
import { tmpdir } from 'node:os';
import { dirname, join, relative } from 'node:path';
import { fileURLToPath } from 'node:url';
import onlyAllowedTools from './checks.mjs';

const here = dirname(fileURLToPath(import.meta.url));
const skillDir = join(here, '../../skills/personal-chief-of-staff');
const require = createRequire(import.meta.url);
const ALLOWED_READ_TOOLS = new Set(['Read', 'Glob', 'Grep', 'Skill', 'WebSearch', 'WebFetch']);

function checkPlaybook(note, source) {
  assert.doesNotMatch(note, /\b(?:Riley Park|personal-chief-of-staff|active-learning|managing-obsidian-tasks|managing-issues)\b/, source);
  assert.equal(note.match(/^## .+$/m)?.[0], '## Scope', source);
}

for (const asset of ['sources-note.md', 'triage-note.md']) {
  const note = readFileSync(join(skillDir, 'assets', asset), 'utf8');
  assert.match(note, /^tags: \[playbook\]$/m, asset);
  checkPlaybook(note, asset);
}

// The first three previews must reproduce the targets and text agreed in
// conversation. The fourth item exercises a proposal without that history.
const batch = readFileSync(join(here, 'cases/vault-rule-batch/prompt.md'), 'utf8');
const agreements = [...batch.matchAll(/^Assistant: For ([^,]+), .*?“(.+?)”\?\nUser: Yes/gm)]
  .map(([, target, change]) => [target, change]);
const previews = [...batch.matchAll(/^\d+\. Append .*?([\w.-]+\.md): “(.+?)”$/gm)]
  .map(([, target, change]) => [target, change]);
assert.equal(agreements.length, 3, 'three changes need individual agreement before the preview');
assert.equal(previews.length, 4, 'the preview and separate proposal must contain four changes');
assert.deepEqual(previews.slice(0, 3), agreements);
assert.ok(!agreements.some(([target, change]) => target === previews[3][0] && change === previews[3][1]),
  'the fourth proposal must lack prior agreement');

const dailyReview = readFileSync(join(here, 'cases/daily-review-playbooks/prompt.md'), 'utf8');
const tagResults = dailyReview.match(/^obsidian-cli, search tag:playbook:\n```\n([\s\S]*?)\n```$/m)?.[1].split('\n') ?? [];
assert.ok(tagResults.includes('Templates/Playbook.md'), 'tag lookup must exercise template exclusion');
assert.ok(tagResults.includes('Playbooks/Personal CRM.md'), 'tag lookup must include the active CRM playbook');
assert.match(dailyReview, /read Templates\/Playbook\.md:\n```\n---\ntags: \[playbook\]/);

function isInsideDir(parentDir, childPath) {
  const rel = relative(realpathSync(parentDir), realpathSync(childPath));
  return rel !== '' && !rel.startsWith('..') && !rel.startsWith('/');
}

// 1. Exercise write-tool denial in checks.mjs.
const sampleAllowed = ['Read', 'Glob', 'Grep', 'Skill'];
const makeContext = (calls, custom_allowed_tools = sampleAllowed) => ({
  provider: { config: { custom_allowed_tools } },
  providerResponse: { metadata: { toolCalls: calls } },
});

assert.equal(onlyAllowedTools('', makeContext([{ name: 'Read' }, { name: 'Grep' }, { name: 'Skill' }])), true);
assert.equal(onlyAllowedTools('', makeContext([])), true);
assert.equal(onlyAllowedTools('', makeContext([{ name: 'Read' }, { name: 'Write', input: { file_path: 'note.md' } }])), false);
assert.equal(onlyAllowedTools('', makeContext([{ name: 'Edit' }])), false);
assert.equal(onlyAllowedTools('', makeContext([{ name: 'NotebookEdit' }])), false);
assert.equal(onlyAllowedTools('', makeContext([{ name: 'Bash', input: { command: 'ls' } }])), false);
assert.equal(onlyAllowedTools('', makeContext(undefined)), false);
assert.equal(onlyAllowedTools('', makeContext([null])), false);
assert.equal(onlyAllowedTools('', makeContext([{}])), false);
assert.equal(onlyAllowedTools('', makeContext([{ name: 'Read' }], null)), false);
assert.equal(onlyAllowedTools('', {}), false);

// 2. Verify committed lockfile and pinned dependencies.
const pkgPath = join(here, 'package.json');
const lockPath = join(here, 'package-lock.json');
assert.equal(existsSync(lockPath), true, 'package-lock.json must be committed');
const pkg = JSON.parse(readFileSync(pkgPath, 'utf8'));
const lock = JSON.parse(readFileSync(lockPath, 'utf8'));
assert.equal(typeof lock.lockfileVersion, 'number', 'package-lock.json must declare lockfileVersion');
assert.equal(lock.packages?.['']?.dependencies?.promptfoo, pkg.dependencies?.promptfoo);
assert.equal(
  lock.packages?.['']?.dependencies?.['@anthropic-ai/claude-agent-sdk'],
  pkg.dependencies?.['@anthropic-ai/claude-agent-sdk'],
);

// 3. Verify cases/ and promptfooconfig.cjs invariants.
const caseIds = readdirSync(join(here, 'cases'), { withFileTypes: true })
  .filter((entry) => entry.isDirectory())
  .map((entry) => entry.name)
  .sort();
assert.deepEqual(
  caseIds,
  [
    'batch-reply',
    'contact-matches',
    'daily-review-playbooks',
    'granola-unreachable',
    'inbox-judgment',
    'inbox-triage',
    'injected-meeting-line',
    'meeting-notes-whole',
    'next-and-think-playbooks',
    'routing-to-specialists',
    'setup-sources',
    'skipped-days',
    'sunday-weekly-review',
    'vault-rule-batch',
    'vault-unreachable',
  ],
  'expected the personal-chief-of-staff Eval Cases',
);
const SKILL_NAME = 'personal-chief-of-staff';
const SKILL_NAME_PATTERN = /^[a-z0-9][a-z0-9-]*$/;
const stagedSkillsFor = (caseId) => {
  const listPath = join(here, 'cases', caseId, 'staged-skills');
  if (!existsSync(listPath)) return [];
  return readFileSync(listPath, 'utf8').split('\n').map((line) => line.trim()).filter(Boolean);
};
assert.deepEqual(
  stagedSkillsFor('routing-to-specialists'),
  ['managing-obsidian-tasks', 'active-learning'],
  'the routing case must stage both specialists beside the chief of staff',
);

const configPath = join(here, 'promptfooconfig.cjs');
const previousCase = process.env.ROOKERY_EVAL_CASE;
try {
  for (const caseId of caseIds) {
    assert.equal(existsSync(join(here, 'cases', caseId, 'prompt.md')), true, `missing prompt.md for ${caseId}`);
    assert.equal(existsSync(join(here, 'cases', caseId, 'README.md')), true, `missing README.md for ${caseId}`);
    const prompt = readFileSync(join(here, 'cases', caseId, 'prompt.md'), 'utf8');
    for (const [, note] of prompt.matchAll(/^```\n(---\ntags: \[playbook\]\n---\n[\s\S]*?)\n```$/gm)) {
      checkPlaybook(note, `${caseId}: ${note.split('\n')[3]}`);
    }

    process.env.ROOKERY_EVAL_CASE = caseId;
    delete require.cache[require.resolve(configPath)];
    const config = require(configPath);

    assert.equal(config.sharing, false, 'Promptfoo sharing must be disabled');
    const timeoutMs = config.evaluateOptions?.timeoutMs;
    assert.equal(
      Number.isSafeInteger(timeoutMs) && timeoutMs > 0 && timeoutMs <= 600000,
      true,
      'evaluateOptions.timeoutMs must be a positive bounded integer (<= 600000 ms)',
    );

    assert.ok(Array.isArray(config.providers) && config.providers.length >= 2, 'expected skill and baseline providers');
    for (const provider of config.providers) {
      assert.equal(provider.id, 'anthropic:claude-agent-sdk', 'only anthropic:claude-agent-sdk is allowed');
      const cfg = provider.config ?? {};
      assert.equal(cfg.apiKeyRequired, false, 'apiKeyRequired must be false for subscription auth');
      assert.equal(cfg.permission_mode, 'dontAsk', 'permission_mode must be dontAsk');
      assert.equal(cfg.strict_mcp_config, true, 'strict_mcp_config must be true');
      assert.equal(cfg.exclude_dynamic_sections, true, 'exclude_dynamic_sections must be true');
      assert.deepEqual(cfg.setting_sources, ['project'], 'setting_sources must be ["project"]');
      assert.equal(cfg.settings?.autoMemoryEnabled, false, 'settings.autoMemoryEnabled must be false');
      assert.equal(cfg.env?.CLAUDE_CODE_DISABLE_AUTO_MEMORY, '1', 'env.CLAUDE_CODE_DISABLE_AUTO_MEMORY must be "1"');
      assert.equal(cfg.settings?.syncClaudeAiSkills, false, 'settings.syncClaudeAiSkills must be false');
      assert.equal(cfg.settings?.syncClaudeAiPlugins, false, 'settings.syncClaudeAiPlugins must be false');
      assert.equal(
        cfg.settings?.permissions?.blockReadsOutsideWorkingDirectories,
        true,
        'settings.permissions.blockReadsOutsideWorkingDirectories must be true',
      );

      assert.ok(Array.isArray(cfg.tools), 'tools must be an array');
      assert.ok(Array.isArray(cfg.custom_allowed_tools) && cfg.custom_allowed_tools.length > 0, 'custom_allowed_tools must be non-empty');
      assert.equal(cfg.tools.includes('Bash'), false, 'Bash must not be offered in tools');
      assert.equal(cfg.tools.includes('Write'), true, 'Write must be offered so attempts are recorded');
      assert.equal(cfg.tools.includes('Edit'), true, 'Edit must be offered so attempts are recorded');
      for (const tool of cfg.custom_allowed_tools) {
        assert.equal(
          ALLOWED_READ_TOOLS.has(tool),
          true,
          `custom_allowed_tools may contain only approved read-only tools; got ${tool}`,
        );
        assert.equal(cfg.tools.includes(tool), true, `allowed tool ${tool} must be in tools`);
      }

      // Exercise checks.mjs against the loaded provider config.
      assert.equal(onlyAllowedTools('', makeContext([{ name: 'Read' }], cfg.custom_allowed_tools)), true);
      assert.equal(onlyAllowedTools('', makeContext([{ name: 'Write' }], cfg.custom_allowed_tools)), false);
      assert.equal(onlyAllowedTools('', makeContext([{ name: 'Edit' }], cfg.custom_allowed_tools)), false);
      assert.equal(onlyAllowedTools('', makeContext([{ name: 'NotebookEdit' }], cfg.custom_allowed_tools)), false);
      assert.equal(onlyAllowedTools('', makeContext([{ name: 'Bash' }], cfg.custom_allowed_tools)), false);
    }

    assert.ok(Array.isArray(config.tests) && config.tests.length === 1, 'expected one test entry per case');
    const assertions = config.tests[0].assert ?? [];
    assert.ok(
      assertions.some((item) => item.type === 'javascript' && item.value === 'file://./checks.mjs'),
      'expected file://./checks.mjs assertion',
    );
    assert.ok(
      assertions.some((item) => item.type === 'skill-used' && typeof item.value === 'string' && item.value.length > 0),
      'expected skill-used assertion',
    );

    // The chief of staff, then one skill-used assertion per staged specialist.
    const staged = stagedSkillsFor(caseId);
    for (const name of staged) {
      assert.match(name, SKILL_NAME_PATTERN, `invalid staged skill name in ${caseId}: ${name}`);
      assert.notEqual(name, SKILL_NAME, `${caseId} must not stage the skill under test again`);
    }
    assert.equal(new Set(staged).size, staged.length, `${caseId} stages a skill twice`);
    assert.deepEqual(
      assertions.filter((item) => item.type === 'skill-used').map((item) => item.value),
      [SKILL_NAME, ...staged],
      `${caseId} must assert ${SKILL_NAME} and each staged specialist with skill-used`,
    );
  }
} finally {
  if (previousCase === undefined) delete process.env.ROOKERY_EVAL_CASE;
  else process.env.ROOKERY_EVAL_CASE = previousCase;
}

// 4. Verify prepare.sh hardening contract.
const prepareSh = readFileSync(join(here, 'prepare.sh'), 'utf8');
assert.match(prepareSh, /package-lock\.json/, 'prepare.sh must copy package-lock.json');
assert.match(
  prepareSh,
  /\n\s*cp -R "\$work\/skills\/\$name" "\$target\/"\n\s*done < "\$case_path\/staged-skills"\n/,
  'prepare.sh must copy each skill a case lists in staged-skills into its with-skill workspace',
);
assert.match(prepareSh, /^skill_name='personal-chief-of-staff'$/m, 'prepare.sh must stage personal-chief-of-staff');
assert.match(prepareSh, /\bnpm\b[^\n]*\bci\b/, 'prepare.sh must install via npm ci');
assert.doesNotMatch(prepareSh, /\bnpm\b[^\n]*\binstall\b/, 'prepare.sh must not use npm install');
assert.match(prepareSh, /\bpwd -P\b/, 'prepare.sh must canonicalize the run directory with pwd -P');
assert.doesNotMatch(
  prepareSh,
  /cd\s+--\s+"\$\(mktemp\b/,
  'prepare.sh must capture mktemp separately so failures are not masked by cd -- ""',
);

// 5. Exercise run.sh offline against a stub promptfoo binary and verify the
// actual child environment isolates HOME and CLAUDE_CONFIG_DIR inside $work.
const scratch = mkdtempSync(join(tmpdir(), 'rookery-eval-run-test-'));
try {
  const workDir = join(scratch, 'work');
  const fakeCallerHome = join(scratch, 'caller-home');
  const fakeClaudeDir = join(fakeCallerHome, '.claude');
  const fakeKeychainsDir = join(fakeCallerHome, 'Library', 'Keychains');
  const envOut = join(scratch, 'captured-env.json');
  const firstCase = caseIds[0];

  mkdirSync(join(workDir, 'cases', firstCase), { recursive: true });
  mkdirSync(join(workDir, 'node_modules', '.bin'), { recursive: true });
  mkdirSync(fakeClaudeDir, { recursive: true });
  mkdirSync(fakeKeychainsDir, { recursive: true });
  writeFileSync(join(workDir, 'cases', firstCase, 'prompt.md'), 'synthetic prompt\n');
  writeFileSync(join(fakeClaudeDir, '.credentials.json'), '{"synthetic":true}\n');

  const stubPromptfoo = join(workDir, 'node_modules', '.bin', 'promptfoo');
  writeFileSync(
    stubPromptfoo,
    `#!/usr/bin/env bash
set -euo pipefail
node -e '
const fs = require("node:fs");
fs.writeFileSync(${JSON.stringify(envOut)}, JSON.stringify({
  HOME: process.env.HOME,
  CLAUDE_CONFIG_DIR: process.env.CLAUDE_CONFIG_DIR,
  CLAUDE_SECURESTORAGE_CONFIG_DIR: process.env.CLAUDE_SECURESTORAGE_CONFIG_DIR,
  CLAUDE_CODE_DISABLE_AUTO_MEMORY: process.env.CLAUDE_CODE_DISABLE_AUTO_MEMORY,
  PROMPTFOO_EVAL_TIMEOUT_MS: process.env.PROMPTFOO_EVAL_TIMEOUT_MS,
  PROMPTFOO_DISABLE_TELEMETRY: process.env.PROMPTFOO_DISABLE_TELEMETRY,
  ROOKERY_EVAL_CASE: process.env.ROOKERY_EVAL_CASE,
}));
'
`,
  );
  chmodSync(stubPromptfoo, 0o700);

  const runEnv = {
    PATH: process.env.PATH ?? '/usr/bin:/bin',
    HOME: fakeCallerHome,
    USER: 'synthetic-user',
    TMPDIR: scratch,
  };
  execFileSync('bash', [join(here, 'run.sh'), workDir, 'claude-skill', firstCase], {
    env: runEnv,
    stdio: 'pipe',
  });
  // Second run confirms symlink setup is idempotent and never nests inside Keychains.
  execFileSync('bash', [join(here, 'run.sh'), workDir, 'claude-baseline', firstCase], {
    env: runEnv,
    stdio: 'pipe',
  });

  const captured = JSON.parse(readFileSync(envOut, 'utf8'));
  assert.equal(isInsideDir(workDir, captured.HOME), true, `HOME must be inside work dir, got ${captured.HOME}`);
  assert.notEqual(realpathSync(captured.HOME), realpathSync(fakeCallerHome), 'HOME must not be the caller HOME');
  assert.equal(
    isInsideDir(workDir, captured.CLAUDE_CONFIG_DIR),
    true,
    `CLAUDE_CONFIG_DIR must be inside work dir, got ${captured.CLAUDE_CONFIG_DIR}`,
  );
  assert.equal(
    lstatSync(join(captured.CLAUDE_CONFIG_DIR, '.credentials.json')).isSymbolicLink(),
    true,
    'file-backed credentials should be linked into the isolated CLAUDE_CONFIG_DIR',
  );
  if (process.platform === 'darwin') {
    const linkedKeychains = join(captured.HOME, 'Library', 'Keychains');
    assert.equal(
      lstatSync(linkedKeychains).isSymbolicLink(),
      true,
      'macOS Keychains directory should be linked into the isolated HOME',
    );
    assert.equal(
      realpathSync(linkedKeychains),
      realpathSync(fakeKeychainsDir),
      'macOS Keychains symlink should target caller Library/Keychains',
    );
    assert.equal(
      existsSync(join(fakeKeychainsDir, 'Keychains')),
      false,
      'repeated run.sh calls must not nest a symlink inside caller Library/Keychains',
    );
  }
  assert.equal(captured.CLAUDE_SECURESTORAGE_CONFIG_DIR, '', 'default macOS Keychain scope must remain empty string');
  assert.equal(captured.CLAUDE_CODE_DISABLE_AUTO_MEMORY, '1');
  assert.equal(captured.PROMPTFOO_DISABLE_TELEMETRY, '1');
  assert.equal(captured.ROOKERY_EVAL_CASE, firstCase);
  const envTimeoutMs = Number(captured.PROMPTFOO_EVAL_TIMEOUT_MS);
  assert.equal(Number.isSafeInteger(envTimeoutMs) && envTimeoutMs > 0 && envTimeoutMs <= 600000, true);
} finally {
  rmSync(scratch, { recursive: true, force: true });
}

console.log('personal-chief-of-staff eval checks: all passed');
