import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { join } from 'node:path';

export default function checkCases(work, cases) {
  assert.deepEqual(cases, ['daily-pass', 'daily-review-item', 'digest-reply', 'failing-card', 'source-stop', 'source-terms']);
  const source = 'sources/partitioned-service.md';
  assert.ok(readFileSync(join(work, 'cases/failing-card/prompt.md'), 'utf8').includes(source));
  assert.match(readFileSync(join(work, 'workspaces/failing-card/claude-baseline', source), 'utf8'), /stale data/);

  const daily = join(work, 'workspaces/daily-review-item/claude-baseline');
  const sources = readFileSync(join(daily, 'vault/Sources.md'), 'utf8');
  const queue = 'reading/queue.md';
  assert.ok(sources.includes(queue), 'the sources playbook must point to the saved reading queue');
  assert.match(readFileSync(join(daily, queue), 'utf8'), /fencing tokens/i);
}
