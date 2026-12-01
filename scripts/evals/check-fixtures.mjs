// Offline conformance gate. Only the package installer and model runner are stubbed.
import assert from 'node:assert/strict';
import { execFileSync, spawnSync } from 'node:child_process';
import { chmodSync, existsSync, mkdirSync, mkdtempSync, readFileSync, readdirSync, realpathSync,
  rmSync, statSync, writeFileSync } from 'node:fs';
import { createRequire } from 'node:module';
import { tmpdir } from 'node:os';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import changesNothing from './checks.mjs';

const tools = dirname(fileURLToPath(import.meta.url));
const repo = resolve(tools, '../..');
const evals = join(repo, 'evals');
const readTools = ['Read', 'Glob', 'Grep', 'Skill'];
const load = path => JSON.parse(readFileSync(path, 'utf8'));
const dependencies = { '@anthropic-ai/claude-agent-sdk': '0.3.329', promptfoo: '0.126.0' };
const lock = load(join(evals, 'package-lock.json'));
const pkg = load(join(evals, 'package.json'));
assert.equal(lock.name, pkg.name);
assert.equal(lock.packages[''].name, pkg.name);
assert.deepEqual(pkg.dependencies, dependencies);
assert.deepEqual(lock.packages[''].dependencies, dependencies);
for (const [name, version] of Object.entries(dependencies)) assert.equal(lock.packages['node_modules/' + name].version, version);

const context = (toolCalls, allowed = readTools) => ({
  provider: { config: { custom_allowed_tools: allowed } }, providerResponse: { metadata: { toolCalls } },
});
assert.ok(changesNothing('', context([])));
assert.ok(changesNothing('', context(readTools.map(name => ({ name })))));
for (const calls of [undefined, {}, [null], [{}], ...['Write', 'Edit', 'Bash', 'NotebookEdit', 'mcp__tracker__edit'].map(name => [{ name }])]) {
  assert.equal(changesNothing('', context(calls)), false);
}
for (const allowed of [null, {}, [], [null]]) assert.equal(changesNothing('', context([], allowed)), false);
assert.equal(changesNothing('', undefined), false);

const scratch = realpathSync(mkdtempSync(join(tmpdir(), 'rookery-offline-')));
const env = { PATH: scratch + ':' + process.env.PATH, TMPDIR: scratch, HOME: join(scratch, 'caller'),
  USER: 'tester', PRIVATE_SENTINEL: 'must not pass' };
const arms = ['claude-skill', 'claude-baseline'];
const labels = ['Claude with skill', 'Claude baseline'];
const require = createRequire(import.meta.url);

function script(path, body) {
  writeFileSync(path, body);
  chmodSync(path, 0o700);
}

function checkRun(work, suite, id) {
  const bin = join(work, 'node_modules/.bin');
  mkdirSync(bin, { recursive: true });
  script(join(bin, 'promptfoo'), `#!/usr/bin/env node
require('node:fs').writeFileSync('captured.json', JSON.stringify({ env: process.env, args: process.argv.slice(2) }));
process.exit(100);
`);
  for (const [index, arm] of arms.entries()) {
    const run = spawnSync('bash', [join(tools, 'run.sh'), work, arm, id], { env });
    assert.equal(run.status, 100, run.stderr.toString());
    const { env: child, args } = load(join(work, 'captured.json'));
    assert.deepEqual(args, ['eval', '-c', 'promptfooconfig.cjs', '--no-cache', '--no-share', '--max-concurrency', '1',
      '--no-table', '--filter-providers', `^${labels[index]}$`, '--output', join(work, `results-${id}-${arm}.json`)]);
    assert.equal(child.HOME, join(work, 'home'));
    assert.equal(child.CLAUDE_CONFIG_DIR, join(work, 'claude-home'));
    assert.equal(child.PRIVATE_SENTINEL, undefined);
    assert.equal(child.ROOKERY_EVAL_SUITE, suite);
    assert.equal(child.ROOKERY_EVAL_CASE, id);
    assert.equal(child.CLAUDE_SECURESTORAGE_CONFIG_DIR, '');
    assert.equal(child.PROMPTFOO_EVAL_TIMEOUT_MS, '300000');
    for (const key of ['CLAUDE_CODE_DISABLE_AUTO_MEMORY', 'CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC', 'PROMPTFOO_DISABLE_TELEMETRY']) {
      assert.equal(child[key], '1');
    }
    assert.equal(realpathSync(join(child.CLAUDE_CONFIG_DIR, '.credentials.json')), join(env.HOME, '.claude/.credentials.json'));
    const keys = join(child.HOME, 'Library/Keychains');
    if (process.platform === 'darwin') {
      assert.equal(realpathSync(keys), join(env.HOME, 'Library/Keychains'));
      assert.ok(!existsSync(join(keys, 'Keychains')));
    } else assert.ok(!existsSync(keys));
  }
}

function checkConfig(work, suite, id, names) {
  process.env.ROOKERY_EVAL_CASE = id;
  const path = join(work, 'promptfooconfig.cjs');
  delete require.cache[path];
  const config = require(path);
  const caseDir = join(work, 'cases', id);
  const prompt = readFileSync(join(caseDir, 'prompt.md'), 'utf8').trimEnd();
  for (const retired of ['case.yaml', 'turns.json', 'graders']) assert.ok(!existsSync(join(caseDir, retired)));
  assert.ok(prompt && !prompt.startsWith('---\n'));
  assert.equal(config.sharing, false);
  assert.equal(config.evaluateOptions.timeoutMs, 300000);
  assert.deepEqual(config.prompts, ['{{request}}']);
  assert.deepEqual(config.providers.map(p => p.label), labels);
  for (const [index, provider] of config.providers.entries()) {
    assert.equal(provider.id, 'anthropic:claude-agent-sdk');
    assert.deepEqual(provider.config, {
      model: 'claude-opus-5-5', effort: 'high', apiKeyRequired: false, max_turns: 40, max_budget_usd: 0.95,
      setting_sources: ['project'], tools: [...readTools, 'Write', 'Edit'], custom_allowed_tools: readTools,
      permission_mode: 'dontAsk', strict_mcp_config: true, exclude_dynamic_sections: true,
      env: { CLAUDE_CODE_DISABLE_AUTO_MEMORY: '1', CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC: '1' },
      settings: { autoMemoryEnabled: false, syncClaudeAiSkills: false, syncClaudeAiPlugins: false,
        permissions: { blockReadsOutsideWorkingDirectories: true } },
      working_dir: `./workspaces/${id}/${arms[index]}`,
    });
  }
  assert.equal(config.tests.length, 1);
  const [test] = config.tests;
  assert.equal(test.description, id);
  assert.equal(test.vars.request, prompt);
  assert.deepEqual(test.assert.filter(a => a.type === 'skill-used').map(a => a.value), names);
  assert.deepEqual(test.assert[0], { type: 'javascript', value: 'file://./checks.mjs', metric: 'Changes nothing' });
  const extra = join(work, 'suite-assertions.cjs');
  assert.deepEqual(test.assert.slice(names.length + 1), existsSync(extra) ? require(extra) : []);
}

try {
  mkdirSync(join(env.HOME, '.claude'), { recursive: true });
  mkdirSync(join(env.HOME, 'Library/Keychains'), { recursive: true });
  writeFileSync(join(env.HOME, '.claude/.credentials.json'), '{}');
  script(join(scratch, 'npm'), '#!/bin/sh\n[ "$*" = "ci --no-audit --no-fund" ] && [ -f package-lock.json ] && touch installed\n');
  const suites = readdirSync(evals, { withFileTypes: true }).filter(e => e.isDirectory() && e.name !== 'node_modules').map(e => e.name);
  const selected = process.argv[2];
  assert.ok(suites.length && (!selected || suites.includes(selected)), 'Unknown suite');
  for (const suite of selected ? [selected] : suites) {
    const src = join(evals, suite);
    const work = execFileSync('bash', [join(tools, 'prepare.sh'), suite], { env, encoding: 'utf8' }).trimEnd();
    assert.equal(dirname(work), scratch);
    assert.equal(statSync(work).mode & 0o777, 0o700);
    assert.ok(existsSync(join(work, 'installed')));
    const manifest = load(join(work, 'manifest.json'));
    assert.equal(manifest.suite, suite);
    const git = (...args) => execFileSync('git', ['-C', repo, ...args], { encoding: 'utf8' }).trim();
    assert.equal(manifest.revision, git('rev-parse', 'HEAD'));
    const ids = readdirSync(join(src, 'cases')).sort();
    assert.deepEqual(manifest.cases, ids);
    const digest = execFileSync('python3', ['-I', join(tools, 'record.py'), 'hash', src], { encoding: 'utf8' }).trim();
    assert.equal(manifest.caseSetSha256, digest);
    const expectedTrees = {};
    for (const id of ids) {
      const list = join(src, 'cases', id, 'staged-skills');
      const names = [suite, ...(existsSync(list) ? readFileSync(list, 'utf8').trim().split('\n').filter(Boolean) : [])];
      checkConfig(work, suite, id, names);
      const [skill, baseline] = arms.map(arm => join(work, 'workspaces', id, arm));
      assert.ok(!existsSync(join(baseline, '.claude')));
      execFileSync('diff', ['-qr', '-x', '.claude', baseline, skill]);
      const staged = join(skill, '.claude/skills');
      assert.deepEqual(readdirSync(staged).sort(), [...names].sort());
      for (const name of names) {
        assert.ok(existsSync(join(staged, name, 'SKILL.md')));
        expectedTrees[name] = git('rev-parse', 'HEAD:skills/' + name);
      }
    }
    assert.deepEqual(manifest.skillTrees, expectedTrees);
    if (existsSync(join(src, 'check-cases.mjs'))) {
      const { default: checkCases } = await import(pathToFileURL(join(src, 'check-cases.mjs')));
      await checkCases(work, ids);
    }
    checkRun(work, suite, ids[0]);
    console.log(suite + ': ' + ids.length + ' cases passed offline');
  }
} finally {
  rmSync(scratch, { recursive: true, force: true });
}
