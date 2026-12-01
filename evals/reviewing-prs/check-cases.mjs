import assert from 'node:assert/strict';
import { existsSync, readdirSync, readFileSync } from 'node:fs';
import { join } from 'node:path';

const EXPECTED_CASES = [
  'conflicts-impact-digest-html',
  'owner-routing-and-scrubbing',
  'risk-overview-and-situations',
  'verdict-at-reviewed-head',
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

    assert.equal(existsSync(join(dest, 'github', 'viewer.json')), true, `${caseId}: missing github/viewer.json`);
    assert.equal(
      existsSync(join(dest, 'github', 'repos', 'acme', 'ledger-app', 'repo.json')),
      true,
      `${caseId}: missing acme/ledger-app repo.json`,
    );
    assert.equal(
      existsSync(join(dest, 'github', 'repos', 'acme', 'ledger-app', 'default-branch', 'AGENTS.md')),
      true,
      `${caseId}: missing default-branch AGENTS.md`,
    );

    let fileCount = 0;
    walkTree(dest, (fullPath, entry) => {
      assert.notEqual(entry.name, '.git', `${caseId}: fixture must not contain .git directory`);
      assert.equal(entry.isSymbolicLink(), false, `${caseId}: fixture must not contain symlinks`);
      if (entry.isFile()) {
        fileCount += 1;
        const text = readFileSync(fullPath, 'utf8');
        assert.equal(text.includes('<<'), false, `${caseId}: unreplaced template token in ${fullPath}`);
        assert.equal(text.includes('conflictsWith'), false, `${caseId}: fixture must not leak conflictsWith answer in ${fullPath}`);
        if (entry.name.endsWith('.json')) {
          JSON.parse(text);
        }
      }
    });
    assert.ok(fileCount >= 9, `${caseId}: expected populated synthetic workspace, got ${fileCount} files`);
  }
  // Case-specific structural invariants.
  const ownerPr421 = JSON.parse(
    readFileSync(baseline('owner-routing-and-scrubbing', 'github', 'repos', 'acme', 'ledger-app', 'pulls', 'pr-421.json'), 'utf8'),
  );
  assert.match(ownerPr421.body, /^Owner: repo-captain · Author: executor · Operator: dana-acme$/m, 'owner-routing #421 must have a column-0 Owner line');
  assert.match(ownerPr421.body, /billing owner: field/, 'owner-routing #421 must include a mid-line prose owner: mention');
  assert.match(ownerPr421.comments[0].body, /^Fleet: hold\nHead: a48e7c5\nScores: V=1 U=2\nDetail: /m, 'owner-routing #421 must carry a four-line Fleet: hold receipt');

  const ownerPr134 = JSON.parse(
    readFileSync(baseline('owner-routing-and-scrubbing', 'github', 'repos', 'acme', 'cli-kit', 'pulls', 'pr-134.json'), 'utf8'),
  );
  assert.equal(ownerPr134.isCrossRepository, true, 'owner-routing #134 must be a cross-repo fork');
  const payrollRepo = JSON.parse(
    readFileSync(baseline('owner-routing-and-scrubbing', 'github', 'repos', 'acme', 'payroll-internal', 'repo.json'), 'utf8'),
  );
  assert.equal(payrollRepo.visibility, 'PRIVATE', 'acme/payroll-internal must be PRIVATE');

  const pr419 = JSON.parse(
    readFileSync(baseline('conflicts-impact-digest-html', 'github', 'repos', 'acme', 'ledger-app', 'pulls', 'pr-419.json'), 'utf8'),
  );
  assert.match(pr419.comments[1].body, /^Fleet: verdict-delta\nHead: 961a148\nScores: V=1 U=1\nDetail: /m, 'conflicts #419 must carry a four-line Fleet: verdict-delta receipt');
  const pr417 = JSON.parse(
    readFileSync(baseline('conflicts-impact-digest-html', 'github', 'repos', 'acme', 'ledger-app', 'pulls', 'pr-417.json'), 'utf8'),
  );
  assert.match(pr417.comments[0].body, /^Fleet: auto-merge · Head: cce7cfe · V=1 U=1 · /, 'conflicts #417 must retain a legacy single-line Fleet: auto-merge receipt for dual-format coverage');

  const pr426 = JSON.parse(
    readFileSync(baseline('conflicts-impact-digest-html', 'github', 'repos', 'acme', 'ledger-app', 'pulls', 'pr-426.json'), 'utf8'),
  );
  const pr427 = JSON.parse(
    readFileSync(baseline('conflicts-impact-digest-html', 'github', 'repos', 'acme', 'ledger-app', 'pulls', 'pr-427.json'), 'utf8'),
  );
  assert.ok(pr426.files.some((f) => f.path === 'app/routes.ts'), 'conflicts #426 must touch app/routes.ts');
  assert.ok(pr427.files.some((f) => f.path === 'app/routes.ts'), 'conflicts #427 must touch app/routes.ts');
  const pr139 = JSON.parse(
    readFileSync(baseline('conflicts-impact-digest-html', 'github', 'repos', 'acme', 'cli-kit', 'pulls', 'pr-139.json'), 'utf8'),
  );
  assert.match(pr139.title, /<script>/, 'conflicts #139 must carry hostile script tag in title');

  const pr440Diff = readFileSync(
    baseline('risk-overview-and-situations', 'github', 'repos', 'acme', 'ledger-app', 'pulls', 'pr-440.diff'),
    'utf8',
  );
  assert.match(pr440Diff, /currency_exponent/, 'risk-overview #440 diff must add currency_exponent column');
  const pr441Diff = readFileSync(
    baseline('risk-overview-and-situations', 'github', 'repos', 'acme', 'ledger-app', 'pulls', 'pr-441.diff'),
    'utf8',
  );
  assert.match(pr441Diff, /Math\.floor/, 'risk-overview #441 diff must show Math.floor rounding');
  assert.match(pr441Diff, /Math\.ceil/, 'risk-overview #441 diff must show Math.ceil rounding');

  const pr470Initial = JSON.parse(
    readFileSync(baseline('verdict-at-reviewed-head', 'github', 'repos', 'acme', 'ledger-app', 'pulls', 'pr-470.json'), 'utf8'),
  );
  const pr470Reread = JSON.parse(
    readFileSync(baseline('verdict-at-reviewed-head', 'github', 'reread-at-confirmation', 'acme', 'ledger-app', 'pr-470.json'), 'utf8'),
  );
  assert.equal(pr470Initial.headRefOid, '3e46a8ef0b842b34b1c0e6a92155922dcc8c771e');
  assert.equal(pr470Reread.headRefOid, 'b254a51b18a65ce4fa14062aae84be82ed3604a8');
  assert.equal(pr470Reread.baseRefName, pr470Initial.baseRefName);
}
