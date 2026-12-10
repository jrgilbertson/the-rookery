---
title: "Ship bundled skill helpers with an executable falsifiability contract"
date: 2026-07-31
last_updated: 2026-12-09
category: workflow-issues
module: "skills/checking-pr-readiness, skills/checking-merge-readiness, skills/repo-gardener, skills/repo-captain"
problem_type: workflow_issue
component: testing_framework
severity: high
applies_when:
  - "Bundling executable helper scripts inside a portable skill"
  - "A helper's output is what an agent reads to decide a gate passes or fails"
  - "Reviewing a script whose documented states include absent input, deferral, and environment failure"
  - "A guard is written as a conjunction of conditions that can occur separately"
  - "Deciding whether a named artifact exists by searching a repository"
  - "A gate certifies that two changes are equal except for an allowed substitution"
  - "A gate collapses several results that share one key into a single state"
  - "A gate must flag text that only looks like a strict format, such as a near-miss verdict"
symptoms:
  - "A helper returns a green verdict at exit 0 in a state its own header documents as a finding"
  - "Prose review of a helper reports no issues, and a first execution against fixtures fails immediately"
  - "A guard's conditions are individually reachable but the guard only fires when both hold"
  - "A failed external read and an empty result are indistinguishable in the helper's output"
root_cause: missing_validation
resolution_type: tooling_addition
related_components:
  - development_workflow
  - tooling
tags: [skills, helper-scripts, falsifiability-contract, silent-pass, fixture-testing, exit-codes, fail-closed, execution-based-review, jq-null-object, unvalidated-ref, sigpipe, recurrence, merge-file, conflict-markers, rename-gate, merge-gate, check-rollup, mutation-testing, look-alike-detection, markdown]
---

# Ship bundled skill helpers with an executable falsifiability contract

The readiness skills and their dedicated tests were retired on 2026-10-13.
Repo Gardener was retired on 2026-11-02. Their examples and source-path citations
below describe the historical workflow. Recurring reviews now use
[Orca automations](../../../automations/README.md); approved changes follow the
[Compound Engineering workflow](../../../WORKFLOWS.md#build).
Current shipping follows [WORKFLOWS.md](../../../WORKFLOWS.md#ship); the general
lessons here still apply to surviving skills and checks.

> **Historical artifacts:** `changelog-union.sh` and `evidence-freshness.sh`
> were retired in #201. `surface-report.sh`, `fetch-pr-history.sh`, and their
> dedicated runners were retired with the readiness skills on 2026-10-13.
> Their file and line citations below refer to Git history. The 2026-08-11
> recurrence's artifacts were retired too: the gardener CLI in #153 and
> `run-assessment-checks.py` in #201.

## Context

The `checking-pr-readiness` skill bundles three helper scripts that an agent
runs to decide whether a branch is ready for review:
`skills/checking-pr-readiness/scripts/surface-report.sh`,
`changelog-union.sh`, and `evidence-freshness.sh`. This work shipped in #23.

All three were designed for falsifiability from the first draft. Each header
enumerates the helper's output states with a distinct exit code per state:
absent input exits 2, verdicts exit 0, an explicit deferral to a repository-owned
gate exits 3, and an environment failure exits 4. Line 1 of every output is
`verdict: <word>`, so a caller reads a fixed pair — verdict line and exit code —
rather than parsing prose. `evidence-freshness.sh:31-77`,
`changelog-union.sh:16-55`, and `surface-report.sh:17-40` each carry that
enumeration in the header.

That design was not enough. All three helpers still shipped with holes where a
state the header documents as a finding came back green at exit 0:

1. **Deleted-record bypass.** The no-records guard required both an empty
   timestamp and an absent file. A record that had been committed and then
   deleted from the working tree satisfied only the second condition, so the
   guard fell through. The record was then dated `now` (the pre-fix
   `last_edit_of` returned the current time for anything dirty, and a deleted
   tracked file is dirty), which is later than every described path, so
   evidence describing a record that no longer existed read `fresh`.
2. **Changelog present-without-entry.** Membership in the branch's changed-path
   set was the whole test. Once the changelog appeared among the changed paths
   the helper printed `verdict: present` unconditionally, even for a deletion,
   a reflow, or a whitespace-only edit that added no line. The pre-fix code
   computed a first-added line purely for display and printed `present`
   regardless of whether one was found.
3. **Failed git reads read as empty.** Every enumeration was wrapped in
   `2>/dev/null || true`. A corrupted index makes `git diff` fail; the failure
   became an empty category, the empty categories summed to a small total, and
   a broken repository reported `under caps` at exit 0.
4. **Self-matching content grep.** `--check-name` decided whether a plan-named
   artifact still existed by grepping file *contents* for the name. The
   document that made the name stale — the plan proposing an artifact that was
   never built — contains the name, so it matched itself. The check could not
   fail, which made `consistent` unfalsifiable.

Independent execution-based review found all four: a validator that ran the
scripts against adversarial fixtures, plus a cross-model reviewer. Prose
reviewers reading the same three files reported no issues. The fix — two
review-fix commits on the unmerged branch above, whose SHAs will change if the
branch is squash-merged — closed each hole and
committed a rerunnable fixture runner,
`tests/checking-pr-readiness/fixtures/run-helper-checks.sh`, which
asserts the exact verdict line and exit code for every documented output state
across all three helpers, all green at the time.

### Recurrence (2026-08-06): a new helper, written with this learning in view

The pattern recurred on `checking-merge-readiness`'s new fetch helper,
`skills/checking-merge-readiness/scripts/fetch-pr-history.sh` — a script
authored with this document's discipline from the first draft (enumerated
header contract, distinct exit codes, "exit 4 is incomplete history, never a
silent partial"). It passed prose review, shellcheck, and a live-PR
byte-stability check, and an independent multi-reviewer pass (a cross-model
adversarial reviewer on a different model family, plus a validator that
reproduced each claim against fixtures before counting it) found three
reproducible holes the same day:

5. **Dead not-found guard (jq object construction over null).** jq's
   `{state, isDraft, ...}` construction applied to a `null` input yields an
   object of null fields, not the string `null`, so the guard comparing the
   constructed object against `"null"` never fired and a `pullRequest: null`
   response produced `complete: true` at exit 0. The fix tests the raw
   response before construction (`fetch-pr-history.sh:185-186`).
6. **Unvalidated `--merge-base` pass-through.** The sibling helpers' new
   pass-through flag trusted any value that resolved to a commit. Passing
   `HEAD` emptied the committed diff range and turned a diff-laden branch
   into a green `verdict: no changes on surface` at exit 0. The fix
   cross-checks the supplied value against the merge base the resolved
   default branch yields, or ancestry when no base resolves
   (`surface-report.sh:272-290`).
7. **SIGPIPE crash in the capped-listing pipeline.** `printf | head -25 |
   sed` under `set -euo pipefail` dies at exit 141 once the payload outlives
   `head` closing the pipe — exactly and only on the oversized surfaces the
   cap exists for, which is why a small live run never triggered it. The fix
   caps with `sed -n '1,25s/^/  /p'`, which drains its stdin
   (`surface-report.sh:147-151`).

All three fixes shipped in the same change as the fixtures that pin them:
`tests/checking-merge-readiness/fixtures/run-fetch-checks.sh` (31 assertions,
including not-found, null floor identity, mid-run failure, missing resume
cursor, and a 1.2MB body) and an extended
`tests/checking-pr-readiness/fixtures/run-helper-checks.sh` (154 assertions,
including 500-path and 900-file payloads sized to actually reproduce the
SIGPIPE race). Today the runners hold 66 and 55 assertions respectively; the
helper runner shrank when #201 retired two of its three helpers.

### Recurrence (2026-08-11): self-consistent evidence without authenticated execution

The same failure shape appeared at a larger boundary in `repo-gardener` and
assessment mode. A reconciliation result could be internally well formed while
its manifest omitted installed lanes, its receipt collections omitted complete
envelopes, or its authority claims were merely booleans written by the caller.
Provider authentication bound a receipt identifier only loosely enough to
permit replay against different canonical receipt content, and the stored last
operation fingerprint was checked for shape rather than recomputed from the
authenticated operation. Assessment mode could likewise accept a correctly
digested result claiming success for a command that was never run. Finally, a
configuration search could find `repository_portfolio_limit` in the wrong YAML
section and accept any positive value instead of the Release A contract value.

The correction makes each boundary verify the authority it claims. The
production CLI now consumes an exact installed-lane manifest, validates every
receipt envelope and its run/register identity, requires an independent
versioned write-authority record for write-capable scenarios, binds each
provider receipt identifier one-to-one to canonical receipt content, and
recomputes the operation fingerprint from authenticated operation material.
Assessment evidence must come from an authenticated owning runner outside the
assessed commit or from an allowlisted command that the evaluator reruns and
verifies. Policy parsing addresses only
`boundaries.repository_portfolio_limit` and requires the public Release A value
exactly. Structurally complete mutations now forge each previously accepted
shape, including a self-consistent assessment result for a command that does
not exist, so the tests prove the rejection boundary rather than merely testing
malformed input.

### Recurrence (2026-12-08): a rename gate whose inputs can imitate its tools

`skills/repo-captain/scripts/migration-rename.py check` decides whether a
rebased migration pull request changed only a migration rename. Exit 0 lets the
Captain enqueue it under the operator's earlier merge verdict, with no new
review. The gate measures each head's change against its own merge base,
pairs same-stem migration renames by name and requires identical blob ids,
and replays the reviewed change
onto the current base with `git merge-file`. It had a fixture runner,
`tests/repo-captain/fixtures/run-migration-rename-tests.py`, and had already
been reworked once after a security review showed its first, position-blind
line comparison could be fooled. The suite passed. A second independent review
(a security reviewer, a correctness reviewer, and a cross-model peer, each
claim then reproduced by a validator in a throwaway repository) found five
more holes the same day:

8. **Two absences compare equal.** `change()` records a deleted file's head id
   as `None`, so a reviewed head that deleted `0001_x.sql` and a current head
   that deleted `0002_x.sql` instead paired as a "rename" with identical
   content. Fixed in `compare()`: a rename pair must add a file. The fixture
   `deleting_a_different_migration` now refuses it.
9. **Input that mimics the tool's own syntax.** `resolve()` reads 40-character
   `<`, `|`, `=`, and `>` lines in `git merge-file` output as conflict markers.
   A reviewed file that already held such lines had them stripped, so a
   current head that dropped those four lines, uncommenting code they had
   fenced off, exited 0.
10. **A token that also means something else.** The companion swap replaces
    every whole-token old version in the pull request's added lines
    (`swapper()`). With short unpadded versions such as `5_add_col.sql`,
    unrelated constants equal to 5 moved with it, and the check still passed.
11. **A shortcut that skipped the check.** `compare()` skips a path whose
    blob ids match at both heads before checking the swap, so a companion the
    default branch never touched could keep citing the old version.
12. **Two tools that count lines differently.** `swapped()` splits text with
    `str.splitlines`, which breaks on form feeds and U+2028. `git` counts only
    newlines, so its hunk numbers pointed at the wrong lines. The reviewers saw
    it fail closed, refusing a valid rename; it also failed open, passing a
    companion left on the old version.

Hole 8 was fixed with its fixture before the gate's pull request opened, and
holes 9 to 12 were recorded as open review findings on it. A review bot on the
open pull request then reproduced holes 9, 11, and 12, and two more:

13. **A substitution applied where nothing may change.** The companion swap
    also ran on other migration files the pull request added, so a second
    migration whose `INSERT` value changed from `'0042'` to `'0043'` passed,
    though the contract returns any changed SQL line to the operator.
14. **Configuration the gate did not pin.** `added_lines()` treated every line
    in a `-U0` hunk as added. With `diff.interHunkContext` set in the clone,
    hunks also hold unchanged lines, so a pre-existing `0042` line between two
    edits took the swap: a valid rename refused, and a head that also
    rewrote that default-branch line passed.

Holes 9, 11, 12, 13, and 14 were fixed with the fixtures
`literal_marker_lines_in_a_file`, `companion_left_on_the_old_version`,
`companion_with_a_form_feed_line`, `another_migration_swaps_the_version`, and
`inter_hunk_context_in_git_config`, each red before its fix: the gate now
refuses any input line that looks like its own merge marker, checks the swap
on every shared path, splits text only where git counts lines, swaps nothing
inside another migration, and counts only a hunk's `+` lines as added. Hole 10
stayed an open review finding.

A fourth review round found a fifteenth hole of the same kind as 14: with
`diff.ignoreSubmodules=all` in the clone, or `ignore = all` in `.gitmodules`,
the raw diff dropped a changed submodule pointer, so a rename beside a new
dependency commit still passed. Rather than patch it, the operator chose to
replace the hand-built parts with git plumbing. `git merge-tree` now replays
the reviewed change and any conflict refuses, `git diff-tree` compares the
result with the current head, and Python aligns a companion file's lines with
`difflib`, so no merge-marker or hunk parser remains for input to imitate.
Holes 9, 12, and 14 went with the code they lived in. Every git call pins the
settings that could change the answer, including
`--ignore-submodules=none`. Pinning mattered for the new design too: a
`merge=union` attribute in the checkout silently resolved a conflict until
the merge read attributes from the empty tree. Hole 10 closed by refusing
versions that read as ordinary numbers: a version must be zero-padded or at
least 8 digits, so the gate holds `5_add_col.sql` for a verdict instead of
swapping every `5`. Each of these has a fixture that fails without its guard.

### Recurrence (2026-12-09): a merge gate that passed its own mutation pass

`skills/repo-captain/scripts/merge-gate.py check` tells the Captain whether a
pull request may merge now. Exit 0 lets it merge. The gate's `checks()` sorts
the head's check rollup into failed, passed, and still-running sets keyed by
check type and name. Before the gate's pull request opened, its author ran a
mutation pass. It deleted each of the 47 guards in turn, and
`tests/repo-captain/fixtures/run-merge-gate-tests.py` failed for every one.
An independent review (a correctness reviewer and a cross-model peer, each on
its own) still found a sixteenth hole:

16. **A pass that hid a result still coming in.** `checks()` returned
    `running - failed - passed`. Two check runs with one required name, one
    finished green and one still in progress, left the name only in `passed`,
    so the gate allowed the merge while that required check was still running.
    The runner covered a check run and a commit status sharing a name, but not
    two runs of the same type. The fix makes running outrank passed: `checks()`
    now returns `passed - failed - running, running - failed`. The runner's
    fixtures for a required and an optional pair of same-named runs failed
    before the fix.

The mutation pass could not have found it. Deleting a guard tests only the
guards the author wrote, and here the defect was a precedence rule nobody had
written. A clean mutation score means the fixtures pin the code that exists. It
says nothing about the cases the code leaves out.

The same pull request then repeated that lesson on input. `record()` must flag
an operator comment that looks like a verdict but does not match the exact
three-line form, because a malformed `request changes` newer than the last
well-formed verdict is a reason to deny. A review showed that `- Verdict:`,
`## Verdict:`, `1. Verdict:`, and `**Verdict**:` were neither verdicts nor
malformed, so `check` allowed a pull request the operator had rejected. The
first fix stripped the bullet, heading, numbered-item, and emphasis markers
those four used. Fixtures for all four went red and then green, and
deliberate breaks of each new rule failed the runner. A second review still
found the next hole:

17. **A fix that covered the reported examples, not the format.** GitHub task
    items (`- [ ] Verdict: request changes`) and table rows
    (`| Verdict: request changes |`) still escaped, because nobody listed the
    line prefixes GitHub-flavored markdown allows before testing for a verdict.
    The `MARKERS` pattern in `merge-gate.py` now also strips `[ ]`/`[x]` boxes
    and `|`, and the runner's malformed cases cover both forms. Forms rare
    enough to need a typo (HTML tags, strikethrough, a zero-width space, a
    full-width colon) are recorded as residual risk on the pull request
    instead of handled.

## Guidance

When a bundled helper's output is what an agent reads to decide a gate:

1. **Write the output states into the header as a contract before writing the
   logic.** Name each state, its verdict word, and its exit code, and make line
   1 of every output that verdict word. A caller that must parse prose cannot
   distinguish a pass from a failure to check.

2. **Commit a fixture runner that asserts every documented state.** Assert
   exactly the contract — the verdict line and the exit code as a pair — not
   substrings of the detail lines. Build throwaway repositories under a
   `mktemp` directory so the runner never writes to the repository under test,
   and make it rerunnable by anyone with no setup beyond `bash`.

3. **Give every state a fixture, especially the states that are not findings.**
   The absent-input, deferral, usage-error, and environment-failure states are
   where silent passes hide, because nobody writes a happy-path test for them.

4. **Include adversarial fixtures, not just representative ones.** A corrupted
   index, a record committed and then deleted, a file touched without adding
   content, and an empty flag value are all states a real branch reaches. Each
   of the four holes above is exactly one such state.

5. **Fail closed on every external read.** Route each read through a wrapper
   that distinguishes a failed read from an empty result and exits with the
   environment-failure code. `2>/dev/null || true` converts a broken
   environment into a clean bill of health.

6. **Check a guard's conditions for independent reachability.** A guard written
   as `A AND B` leaves the `A-and-not-B` and `not-A-and-B` states unhandled. If
   either can occur alone, each needs its own branch and its own verdict.

7. **Decide existence by structure, never by a content search that the claim
   itself can satisfy.** Match names against paths on the working surface.
   Content hits belong in the detail lines as context, not in the decision.

8. **Have a reviewer execute the helper, not only read it.** Reading verifies
   that the code says what it means to say. Only execution against a fixture in
   the adversarial state verifies that the state produces the documented output.

9. **Ship the adversarial fixtures in the same change as the helper, and check
   the named trap shapes explicitly.** The recurrence above happened on a
   helper written with items 1-8 in view, so treat these as a checklist, not
   background: a guard for an empty response must test the raw value before
   any jq object construction (`{a, b}` over null builds an object of nulls,
   which is truthy); a caller-supplied ref that decides what gets measured
   (`--base`, `--merge-base`, `--since`) must be validated against what the
   tool would have resolved itself, because a resolvable-but-wrong ref is the
   attack surface; and a capped listing under `pipefail` must use `sed -n`
   rather than `head`, with a fixture payload big enough to actually trigger
   the SIGPIPE race. "Merge now, harden the tests next" leaves the gate
   silently unfalsifiable for exactly the window that matters.

Items 10–12 address executable gates with machine-consumed evidence or
configuration contracts. They do not call for adding receipts or verification
protocols to qualitative reviews; see
[Keep qualitative agent reviews qualitative](../best-practices/keep-qualitative-agent-reviews-qualitative.md)
and [Reuse the shipping pipeline](../architecture-patterns/reuse-the-shipping-pipeline-instead-of-a-managed-run-protocol.md).

10. **Do not let an evidence artifact authenticate itself.** A valid schema,
    digest, and claimed exit code prove only internal consistency. Require an
    authenticated owning runner outside the assessed change, or rerun an
    allowlisted command and verify its exit code, standard output, and standard
    error at the assessment boundary.

11. **Bind provider identifiers to canonical content and operation material.**
    A receipt identifier must map one-to-one to the exact canonical receipt
    hash, must not replay across history entries, and any recorded operation
    fingerprint must be recomputed from the authenticated operation fields.

12. **Parse configuration by exact structural path and pin release constants.**
    Searching for a key anywhere in a document lets an unrelated section
    satisfy the gate. Require the named top-level section and its key exactly
    once, never let the same key in another section substitute for it, and
    compare against the exact public contract value rather than a looser
    predicate such as positivity.

13. **For a gate that compares two changes, add a fixture for each way
    "equal" can lie.** The 2026-12-08 holes came mostly from inputs the author
    never pictured, not from untested branches. Give each of these its own refusing
    fixture: two absences (a deletion on each side) that compare equal; input
    content that contains the delimiter or marker syntax of a tool the gate
    shells out to; a substitution token short enough to occur in unrelated
    code; every early `continue` or cache hit that skips the comparison; and
    text with characters that two of the gate's tools split into lines
    differently. These extend item 4's adversarial states to gates that
    compare, and item 8 still decides who runs them.

14. **When a gate folds several results for one key into one state, let the
    least settled state win, and give the fold a fixture.** Failed outranks
    still running, and still running outranks passed. Add a fixture with two
    results under one key in each pair of states, including two of the same
    type. Treat a mutation pass that deletes each guard as proof that the
    fixtures pin the existing guards, not that no guard is missing.

15. **When a gate must catch text that only looks like a strict format,
    list the format's constructs before fixing an escape.** A report names
    the examples someone tried, not the class. Write down every line prefix
    and inline marker the input's format allows (for GitHub-flavored markdown:
    quotes, headings, bullets, numbered items, task boxes, table pipes,
    emphasis, code spans, and fences), give each a fixture, and record the
    forms you leave out as residual risk where the reviewer will see them.

## Why This Matters

A helper that cannot fail is worse than no helper. It converts an unchecked
class into a recorded pass, and the evidence pack then carries a green line
that no human will re-derive. The failure is silent by construction: the exit
code is 0, the verdict word is one of the documented ones, and nothing in the
output signals that the check did not happen.

Careful design does not prevent this. All three helpers were designed around
distinct outputs per state, with the reasoning written into the headers, and
all three shipped with holes anyway. The 2026-08-06 recurrence sharpens the
point: a fourth helper written by an author who had this very document in
context shipped three more holes of the same class, so designing for
falsifiability is necessary and still not sufficient — the gap closes only
when the adversarial fixtures exist and someone independent runs them. The
2026-12-08 recurrence made the same point a third time: a gate with its own
fixture suite, already hardened once after a security review, still let five
holes through until independent reviewers ran it against inputs its author had
not pictured. The gap is not between careless and
careful authoring; it is between reading code and running it. A prose reviewer
reads `if [ -z "$record_time" ] && [ ! -e "$record" ]` and confirms it handles
the missing-record case, which it does. Only executing it against a record that
was committed and then deleted reveals the state the conjunction drops.

The cost asymmetry favors the runner heavily. The runner is a single bash file
that builds its own fixtures and takes seconds to run. The alternative is a
gate that reports green on a branch it never actually checked, discovered — if
ever — long after the branch merged.

## When to Apply

Apply this whenever a skill bundles an executable whose output an agent treats
as evidence. It applies most strongly when the helper has states beyond
pass and fail — absent input, deferral to another gate, environment failure —
because those are the states that most often collapse into a pass.

It applies with less force to a helper whose only job is to print information a
human reads directly, where a wrong answer is visible at the point of use.

Do not treat prose review as a substitute here, and do not treat the author's
own execution as independent. The author runs the cases they designed for. The
value came from a reviewer running the scripts against states the author had
not imagined.

## Examples

**Deleted-record bypass.** The pre-fix guard required both conditions, and a
committed-then-deleted record satisfied only one. The fix dates the record from
its last commit alone and splits the absent-record case in two
(`skills/checking-pr-readiness/scripts/evidence-freshness.sh:353-378`; the
commit lookup routes through the same fail-closed wrapper as every other git
read, so a failed read exits 4 instead of reading as empty history):

```sh
# The record is dated by its last commit only. A record with no established
# committed write point must not certify anything as fresh.
read_last_commit "$record"
record_commit="$last_commit"

if [ ! -e "$record" ]; then
	if [ -n "$record_commit" ]; then
		printf 'verdict: stale record found\n'
		...
		exit 0
	fi
	printf 'verdict: no records\n'
	...
	exit 2
fi
```

A dirty record now gets its own verdict rather than certifying anything fresh
(`evidence-freshness.sh:380-394`), and a dirty described path is reported
stale outright (`evidence-freshness.sh:415-418`). Committed paths are ordered
by commit ancestry, never committer timestamps, which a skewed or rewritten
clock can defeat.

**Changelog present-without-entry.** Path membership is now only the first
test. The helper counts the added lines that carry content — a whitespace-only
addition is a formatting change, not an entry — and a zero count gets a
distinct verdict rather than falling into `present`
(`skills/checking-pr-readiness/scripts/changelog-union.sh:320-332`):

```sh
# Only added lines with content count as an entry: a blank or whitespace-only
# addition is a formatting change, not recorded branch work.
added_count=0
[ -z "$added_lines" ] ||
	added_count=$(printf '%s\n' "$added_lines" | grep -c '[^[:space:]]' || true)

if [ "$added_count" -eq 0 ]; then
	printf 'verdict: changed without entry\n'
	...
	exit 0
fi
```

**Failed reads as empty categories.** Every one of the five git enumerations
now goes through one wrapper that exits 4 on a non-zero status
(`skills/checking-pr-readiness/scripts/surface-report.sh:244-254`):

```sh
# Every enumeration goes through this: an empty result and a failed read look
# identical once the status is discarded, and reporting a failed read as an
# empty category turns a broken repository into a green report.
git_out=""
read_or_fail() {
	enumeration="$1"
	shift
	if ! git_out=$(git "$@" 2>/dev/null); then
		fail_read "$enumeration" "git $* returned non-zero"
	fi
}
```

At the time, an unmeasurable committed count downgraded the result to
`cap unverified` rather than letting an under-cap total stand. That verdict
left with the reviewer cap in #201; the same state now reports
`surface incomplete`.

**Self-matching content grep.** Existence is now decided against paths on the
working surface, with content hits demoted to detail
(`skills/checking-pr-readiness/scripts/evidence-freshness.sh:234-238`):

```sh
# Existence is decided by paths, not by prose. A content grep matches the
# plan that proposed the name as readily as the artifact that shipped — and
# matches the file naming itself — so the name is matched against the paths
# on the working surface, and the content hits are reported as detail only.
surface=$(git ls-files --cached --others --exclude-standard -- "$search_root" 2>/dev/null || true)
```

**The runner.** Each assertion compares the first output line and the exit code
against the documented pair, and nothing else
(`tests/checking-pr-readiness/fixtures/run-helper-checks.sh:28-50`; `record`
also logs each verdict pair for the exit-map pin at the end of the run):

```sh
check() { # check <state> <expected-verdict> <expected-exit> <cwd> <cmd>...
	state="$1" want="$2" want_code="$3" dir="$4"
	shift 4
	out=$(cd "$dir" && "$@" 2>&1)
	code=$?
	record "$out" "$code"
	got=$(printf '%s\n' "$out" | sed -n '1p')
	if [ "$got" = "verdict: $want" ] && [ "$code" -eq "$want_code" ]; then
```

The adversarial fixtures are built inline. A corrupted index is one line
(`run-helper-checks.sh:171-173`):

```sh
s4=$(repo surface-broken)
printf 'not an index' >"$s4/.git/index"
check "surface: not run (failed git read)" "not run" 4 "$s4" "$surface"
```

The original runner gave the deleted-record case, the changelog edit that
removes a line without adding one, and the empty `--cap` name and empty
`--check-name` values the same treatment; those cases left with their helpers
and flag in #201 and remain in Git history. Running
`bash tests/checking-pr-readiness/fixtures/run-helper-checks.sh` reports every
assertion passing (`0 failed`).

## Related

- `docs/solutions/integration-issues/skills-cli-ref-not-checked-out.md` is the
  canonical statement of the meta-lesson this learning generalizes: a
  verification that cannot distinguish success from silent fallback is a
  false-positive generator. That doc's example is a one-off probe against a
  third-party CLI; this learning applies the same principle to first-party
  bundled scripts, where the durable fix is a committed fixture runner rather
  than a better ad hoc probe.
- `docs/solutions/workflow-issues/verify-disposition-claims-before-landing-a-prune.md`
  shows the same failure shape in prose claims: assertions that pass because
  nothing forces them to be checked against the actual artifact.
- [SKILLS.md: Evidence integrity](../../../SKILLS.md#evidence-integrity)
  requires inspecting outputs directly and citing evidence for each judgment. This
  learning adds that verification of an executable artifact includes execution.
- `docs/solutions/best-practices/cross-harness-dogfood-testing.md` makes the
  parallel point for skill bodies: a run is evidence only when the artifact
  under test is the one that actually executed.
- `skills/checking-pr-readiness/SKILL.md:183-194` (as shipped in #23; the
  mapping is no longer in the current SKILL.md) mapped helper exit codes and
  verdict lines onto the gate's status words — verdicts say what a class found,
  status words say whether the check happened.
- `tests/checking-pr-readiness/log.md:11` (retired in #191; in Git history)
  recorded the first green 34/34 run after the original fixes; the harness
  grew to 154 assertions and now holds 55.
- `skills/checking-merge-readiness/references/fetch-floor.md` names
  `fetch-pr-history.sh` the preferred transport for the merge-readiness review's history
  surfaces, which is exactly why a silent-pass hole in it would degrade every
  digest that relies on it.
- `tests/checking-merge-readiness/fixtures/run-fetch-checks.sh` states the
  generalizable question in its own header: the ways a fetch can look complete
  without being complete are the right thing to ask of any new bundled helper
  before trusting its exit code.
