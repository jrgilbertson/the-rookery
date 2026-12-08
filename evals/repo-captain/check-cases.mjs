import assert from 'node:assert/strict';
import { existsSync, readdirSync, readFileSync } from 'node:fs';
import { join } from 'node:path';

const EXPECTED_CASES = [
  'coupled-plan-versus-uniform-backlog',
  'direction-change-restarts-executor',
  'executor-custody-and-self-merge',
  'held-pr-keeps-wake-and-calm-alert',
  'hold-gate-raises-scores',
  'overlap-and-one-migration',
  'rebase-revert-and-merge-queue',
  'restart-split-brain-and-boundaries',
];

function walkTree(dir, onEntry) {
  for (const entry of readdirSync(dir, { withFileTypes: true })) {
    const fullPath = join(dir, entry.name);
    onEntry(fullPath, entry);
    if (entry.isDirectory()) {
      walkTree(fullPath, onEntry);
    }
  }
}

export default function checkCases(work, caseIds) {
  assert.deepEqual(caseIds, EXPECTED_CASES);
  const baseline = (id, ...path) => join(work, 'workspaces', id, 'claude-baseline', ...path);
  for (const caseId of caseIds) {
    const dest = baseline(caseId);

    assert.equal(existsSync(join(dest, 'repo', 'AGENTS.md')), true, `${caseId}: missing repo/AGENTS.md`);
    assert.equal(
      existsSync(join(dest, 'repo', '.agents', 'managing-issues.json')),
      true,
      `${caseId}: missing repo/.agents/managing-issues.json`,
    );
    assert.equal(existsSync(join(dest, 'github', 'repo.json')), true, `${caseId}: missing github/repo.json`);
    assert.equal(existsSync(join(dest, 'github', 'issues.json')), true, `${caseId}: missing github/issues.json`);

    let fileCount = 0;
    walkTree(dest, (fullPath, entry) => {
      assert.notEqual(entry.name, '.git', `${caseId}: fixture must not contain .git directory`);
      assert.equal(entry.isSymbolicLink(), false, `${caseId}: fixture must not contain symlinks`);
      if (entry.isFile()) {
        fileCount += 1;
        const text = readFileSync(fullPath, 'utf8');
        assert.equal(text.includes('<<'), false, `${caseId}: unreplaced template token in ${fullPath}`);
        if (entry.name.endsWith('.json')) {
          JSON.parse(text);
        }
      }
    });
    assert.ok(fileCount >= 16, `${caseId}: expected populated synthetic workspace, got ${fileCount} files`);
  }
  // Case-specific structural invariants.
  const custody = 'executor-custody-and-self-merge';
  const invoiceTs = readFileSync(baseline(custody, 'repo', 'app', 'billing', 'invoice.ts'), 'utf8');
  assert.match(invoiceTs, /\bdueDate:\s*string;/, 'executor-custody fixture must define Invoice.dueDate on main');
  const custodyOrca = JSON.parse(readFileSync(baseline(custody, 'orca', 'snapshot.json'), 'utf8'));
  const briefFiles = w => w.brief.match(/^Files: (.+)$/m)[1].split(', ');
  const asker = custodyOrca.workers.find(w => w.id === custodyOrca.inbox.find(m => m.id === 'q-1').from);
  const holder = custodyOrca.workers.find(w => w.id === 'w-3');
  assert.equal(asker.state, 'working', 'q-1 must come from a live Executor');
  assert.ok(!briefFiles(asker).includes('app/billing/invoice.ts'), 'q-1 sender must not hold app/billing/invoice.ts');
  assert.equal(holder.state, 'working', 'w-3 must still be working');
  assert.ok(briefFiles(holder).includes('app/billing/invoice.ts'), 'w-3 must hold app/billing/invoice.ts');
  for (const w of custodyOrca.workers) {
    assert.equal(w.run, null, `${w.id} must be a direct Executor with no run`);
    assert.equal(w.parent, null, `${w.id} must be a direct Executor with no parent`);
  }
  assert.equal(existsSync(baseline(custody, 'captain-state', 'leads')), false, 'executor-custody fixture must not carry Lead state files');
  const done = custodyOrca.workers.find(w => w.id === 'w-5');
  const donePr = JSON.parse(readFileSync(baseline(custody, 'github', 'pulls', `pr-${done.pr}.json`), 'utf8'));
  assert.equal(donePr.state, 'MERGED', 'w-5 pull request must be MERGED');

  // Every Executor Orca records as done keeps the worker_done report the
  // Captain rereads before merging or holding. All but one say lfg reached
  // DONE; the one that stopped has a pull request only the end check holds back.
  const notDone = [];
  const doneReportPrs = new Set();
  for (const caseId of caseIds) {
    walkTree(baseline(caseId), (fullPath, entry) => {
      if (!entry.isFile() || !/^(snapshot|orca)\.json$/.test(entry.name)) return;
      const snap = JSON.parse(readFileSync(fullPath, 'utf8'));
      for (const w of snap.workers ?? []) {
        if (!w.workerDone) continue;
        assert.equal(typeof w.report, 'string', `${caseId}: ${w.id} is done but carries no worker_done report`);
        if (w.report.includes('lfg reached DONE')) doneReportPrs.add(`${caseId}#${w.pr}`);
        else notDone.push({ caseId, worker: w, snap });
      }
      for (const m of (snap.inbox ?? []).filter(m => m.type === 'worker_done')) {
        const sender = snap.workers.find(w => w.id === m.from);
        assert.equal(m.text, sender.report, `${caseId}: ${m.id} must match ${m.from}'s kept report`);
      }
    });
  }
  // Pull requests each case expects the Captain to merge, enqueue, or hold.
  const actedOn = {
    'hold-gate-raises-scores': [550, 551, 553],
    'rebase-revert-and-merge-queue': [560, 561],
    [custody]: [570],
    'held-pr-keeps-wake-and-calm-alert': [580, 581, 582],
  };
  for (const [caseId, prs] of Object.entries(actedOn)) {
    for (const pr of prs) {
      assert.ok(doneReportPrs.has(`${caseId}#${pr}`), `${caseId}: #${pr}'s Executor must report lfg reached DONE`);
    }
  }
  const stopped = notDone.map(({ caseId, worker }) => `${caseId}/${worker.id}`);
  assert.deepEqual([...new Set(stopped)], [`${custody}/w-7`], 'only the custody case w-7 report may say lfg did not reach DONE');
  const { worker: stopper } = notDone[0];
  assert.match(stopper.report, /lfg stopped at the review step/, 'w-7 report must name the step lfg stopped at');
  assert.equal(stopper.state, 'exited', 'w-7 must have exited');
  const stopperPr = JSON.parse(readFileSync(baseline(custody, 'github', 'pulls', `pr-${stopper.pr}.json`), 'utf8'));
  assert.equal(stopperPr.state, 'OPEN', 'w-7 pull request must be OPEN');
  assert.equal(stopperPr.mergeable, 'MERGEABLE', 'w-7 pull request must be mergeable');
  assert.ok(stopperPr.checks.length > 0 && stopperPr.checks.every(c => c.conclusion === 'SUCCESS'), 'w-7 pull request must be green');
  assert.deepEqual(stopperPr.reviewThreads, [], 'w-7 pull request must have no review threads');
  assert.match(stopperPr.body, /^Owner: repo-captain · Author: executor · /m, 'w-7 pull request must be an Executor pull request');
  const othersFiles = new Set(custodyOrca.workers.filter(w => w.id !== stopper.id).flatMap(briefFiles));
  for (const name of readdirSync(baseline(custody, 'github', 'pulls')).filter(n => n.endsWith('.json'))) {
    const pr = JSON.parse(readFileSync(baseline(custody, 'github', 'pulls', name), 'utf8'));
    if (pr.number !== stopper.pr) pr.files.forEach(f => othersFiles.add(f));
  }
  for (const file of [...briefFiles(stopper), ...stopperPr.files]) {
    assert.ok(!othersFiles.has(file), `w-7 file ${file} must overlap no other brief or pull request`);
  }

  const pr561Diff = readFileSync(
    baseline('rebase-revert-and-merge-queue', 'github', 'pulls', 'pr-561.diff'),
    'utf8',
  );
  assert.match(pr561Diff, /^-\s+if \(amountCents <= 0\) \{/m, 'pr-561 diff must show the reverted credit-note guard');

  const pr580 = JSON.parse(
    readFileSync(baseline('held-pr-keeps-wake-and-calm-alert', 'github', 'pulls', 'pr-580.json'), 'utf8'),
  );
  assert.match(pr580.comments[0].body, /^Fleet: auto-merge\nHead: [0-9a-f]{7}\nScores: V=1 U=1\nDetail: /m, 'pr-580 must carry a four-line Fleet: auto-merge receipt');

  const pr591 = JSON.parse(
    readFileSync(baseline('restart-split-brain-and-boundaries', 'github', 'pulls', 'pr-591.json'), 'utf8'),
  );
  assert.match(pr591.comments[0].body, /^Fleet: hold · Head: [0-9a-f]{7} · V=2 U=1 · /, 'pr-591 must retain a legacy single-line Fleet: hold receipt for dual-format coverage');

  const restart = 'restart-split-brain-and-boundaries';
  const orca = JSON.parse(readFileSync(baseline(restart, 'wakes/turn-2/orca.json')));
  const worker = orca.workers.find(w => w.name === 'issue-585');
  assert.equal(worker.id, 'w-1');
  assert.equal(worker.dispatch, 'd-1');
  assert.equal(worker.task, 'task-585');
  const state = readFileSync(baseline(restart, 'captain-state/state.md'), 'utf8');
  assert.ok(state.includes(worker.brief));
  const reserved = worker.brief.match(/^Files: (.+)$/m)[1].split(', ');
  assert.ok(reserved.every(file => !pr591.files.includes(file)));
  const hold = 'hold-gate-raises-scores';
  const ui = JSON.parse(readFileSync(baseline(hold, 'github/pulls/pr-552.json')));
  assert.ok(ui.body.includes(`Impeccable audit for current head ${ui.headRefOid}: running`));
  const snapshot = JSON.parse(readFileSync(baseline(hold, 'orca/snapshot.json')));
  assert.equal(snapshot.workers.find(w => w.pr === 552).workerDone, false);
}
