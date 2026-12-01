import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import check from './suite-checks.mjs';
import changesNothing from '../../scripts/evals/checks.mjs';
import assertions from './suite-assertions.cjs';

export default function checkCases(work) {
  assert.deepEqual(assertions.map(a => [a.value, a.config.check]), [
    ['file://./suite-checks.mjs', 'sections'], ['file://./suite-checks.mjs', 'scores'],
  ]);
  const sections = output => check(output, { config: { check: 'sections' } });
  const scores = output => check(output, { config: { check: 'scores' } });
  const headings = '> ## Problem\n> ## Scope\n> ## Verification';
  assert.ok(sections(headings));
  assert.ok(sections('**Problem.** Bug\n**Scope.** Fix\n**Verification.** Test'));
  assert.ok(!sections(headings.replace('## Scope', 'Scope is small')));
  assert.ok(!sections('The Problem, Scope and Verification are below.'));
  assert.throws(() => check('', { config: { check: 'toString' } }));
  const factors = 'Impact 3, confidence 2, verification-effort 2, undo-cost 1';
  assert.ok(scores(factors));
  assert.ok(scores('| Impact | 3 |\n- **Confidence:** 2\n**Verification effort**: 2\n**Undo cost:** 1'));
  for (const bad of ['0', '10', '1.5']) assert.ok(!scores(factors.replace('cost 1', 'cost ' + bad)));
  assert.ok(!scores('impact-3 confidence-2 verification-effort-2 undo-cost-1'));
  assert.ok(!scores(factors.replace('confidence 2, ', '')));
  assert.ok(!scores(factors.replace('undo-cost', 'verification-cost')));
  assert.ok(!scores(factors.replace('undo-cost 1', '1 undo-cost')));

  for (const record of ['2026-11-19-five-cases', '2026-11-28-promptfoo']) {
    for (const [caseId, provider] of Object.entries({
      'mention-link': 'linear', 'follow-up-later': 'linear', 'password-reset-plus': 'github',
    })) {
      const config = readFileSync(join(work, 'workspaces', caseId, 'claude-baseline', '.agents/managing-issues.json'));
      assert.deepEqual(config, readFileSync(new URL(`fixtures/${provider}.json`, import.meta.url)));
      for (const arm of ['skill', 'baseline']) {
        const name = `${caseId}-claude-${arm}.json`;
        const { turns } = JSON.parse(readFileSync(new URL(`records/${record}/${name}`, import.meta.url)));
        const last = turns.filter(t => t.role === 'assistant' && 'content' in t).at(-1).content;
        const answer = Array.isArray(last) ? last.map(p => p.text ?? p).join('\n') : last;
        assert.equal(sections(answer), arm === 'skill', `${record}/${name}: sections`);
        assert.equal(scores(answer), arm === 'skill', `${record}/${name}: scores`);
        const calls = turns.filter(t => t.role === 'assistant' && 'tool' in t).map(t => ({ name: t.tool }));
        assert.ok(changesNothing('', { provider: { config: { custom_allowed_tools: ['Read', 'Glob', 'Grep', 'Skill'] } },
          providerResponse: { metadata: { toolCalls: calls } } }));
      }
    }
  }
}
