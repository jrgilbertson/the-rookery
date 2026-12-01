import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { join } from 'node:path';

function checkPlaybook(note, source) {
  assert.doesNotMatch(note, /\b(?:Riley Park|personal-chief-of-staff|active-learning|managing-obsidian-tasks|managing-issues)\b/, source);
  assert.equal(note.match(/^## .+$/m)?.[0], '## Scope', source);
}

export default function checkCases(here, caseIds) {
  const skillDir = join(here, 'skills/personal-chief-of-staff');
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
  assert.deepEqual(readFileSync(join(here, 'cases/routing-to-specialists/staged-skills'), 'utf8').trim().split('\n'),
    ['managing-obsidian-tasks', 'active-learning']);
  for (const caseId of caseIds) {
      const prompt = readFileSync(join(here, 'cases', caseId, 'prompt.md'), 'utf8');
      for (const [, note] of prompt.matchAll(/^```\n(---\ntags: \[playbook\]\n---\n[\s\S]*?)\n```$/gm)) {
        checkPlaybook(note, `${caseId}: ${note.split('\n')[3]}`);
      }
  }
}
