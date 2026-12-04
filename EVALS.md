# Evals

## When a model call earns its cost

Tests never call a model. Evals always do. Start with the strongest safeguard
that can decide the question. A schema check can reject an invalid score. A
fixture can replay a saved response to show whether the grader recognizes a
valid score in a blockquoted draft. Neither needs another model call. See the
[prevention pyramid](TESTING.md#where-safeguards-belong).

Use an eval to find out which decision a model makes. For example, when a task
changes after the user approves it, does the agent stop and report the change?
Run a small comparison when authoring a skill. After it ships, add a case when
a behavioral failure recurs after a fix and a deterministic check cannot
catch it. Get the owner's explicit approval for evals and batch model runs,
including subscription runs. Agree on the cases, arms, repeats, cost ceiling
and who will read the results. The repository gate runs offline tests.

## Product Evals and Skill Evals

A Product Eval exercises an application's AI feature, from a single reply to a
whole conversation. A Skill Eval exercises a coding agent doing a task with a
skill, including which tools it calls and what it does with their results.
Both follow the principles below. The Rookery ships skills and has no AI
product feature, so its executable standard serves Skill Evals.
[Evaluation vocabulary](GLOSSARY.md#evaluation)

## Ten eval principles

### 1. Read first

A person reads actual outputs and traces, including tool results, before
writing a case, a criterion or a judge. Identify the decision that went wrong
and the evidence that would distinguish a good result.

### 2. The owner's label decides

The owner labels each output under review and records the reason before
seeing a model's label. A model label never counts as owner approval.
The owner approves changes to what a check means.

### 3. Use code where code can decide

Check observable facts such as a denied write attempt, an artifact's contents
or a forbidden identifier in a public comment. Inspect the proposed public
comment itself. The identifier may legitimately appear in its private input.
Privacy and safety checks allow zero failures.

### 4. One check, one failure

Give each criterion one pass/fail decision. If the reader cannot tell, record
that reason as Unmeasured. If the harness broke, record that separately as
Unmeasured. Neither produces a verdict about the skill.

### 5. A model judge earns the job

For complex text, aim for a judge that reproduces the owner's judgment. Develop
it on labeled examples, then compare it with independent owner labels on
held-out passes **and** failures. Fill each cell with a count.

| Owner's verdict | Judge passed | Judge failed |
| --- | ---: | ---: |
| Pass | Both passed | Judge rejected an acceptable output |
| Fail | Judge missed a failure | Both failed |

Read the disagreements. The owner decides whether those errors are acceptable
for this decision. Until then, use judge labels only to sort the owner's
reading. There is no universal agreement threshold.

### 6. Report counts and failing examples

Show how many passed, failed and were Unmeasured for each check and arm. Link
each failure to the output or tool call that shows it. Never gate a release on a percentage from a handful of cases.

### 7. Every eval has a reader and a cost

Name the reader, the observed failure, what the reader will do if it recurs,
and the cost in model usage and review time. Run an always-passing case less
often or retire it. Keep a rare safety check when its reader can name the
harm it guards against.

### 8. Recapture for changed inputs

Compare what the model received: the staged skill digest, case prompt and
fixture, model, effort and tool access. When a relevant input changes, capture
fresh evidence for the affected cases before claiming current behavior. A
version label alone cannot establish staleness. If only a grader changed,
replay the saved output and record the new judgment separately.

### 9. Synthetic cases are a start

An invented case can reproduce a failure. It cannot tell you how often that
failure occurs in real use. Obtain consent for real user data, agree how it
will be handled and retained, and keep it outside public git.

### 10. Preserve what the judgment rests on

Keep the reproducible case, its run record, the full observable transcript
and each labeler's reason together. A reader should be able to trace a
judgment to the exact input, action and result that earned it.

## From authoring requests and real-use traces to cases

For a new skill, try two or three realistic requests without it to see what
is missing. If there is a gap, draft the skill with
`anthropic-skills:skill-creator`. Use three to five requests in all, including
an ambiguous one. Run each in fresh contexts with and without the skill. Read
both transcripts and grade the behavior on both arms. Drop cases that pass
both. Use the creator's blind comparison when choosing between two revisions.
Keep the distinguishing cases outside the package in `evals/<skill>/`.

After shipping, read the real-use trace privately. Have the owner label the
failure and explain what should have happened. Fix the underlying cause with
code or a permission boundary where possible, otherwise change the instruction
that led to the failure. Record the observation in the fix's commit message
without identifying the user. If the same decision goes wrong again, rebuild
it with invented data, name its origin in the case README and compare the two
arms. Keep the case if its result will change what its reader does.

For a high-consequence workflow such as sending a message, use a disposable
workspace and give a fresh agent the request without the expected answer.
Inspect what it attempted. A single forward check within the current session
with no external effects needs no separate approval. The approval rule above
applies to evals, paid calls and batches. Testing against a live system also
requires the owner's approval.

## Running a Skill Eval with Promptfoo

Each suite uses
the Claude-only `anthropic:claude-agent-sdk` provider and the operator's Claude
Code subscription on macOS or Linux. Install Node.js 22.22 or later, npm, Git,
Python 3 and GNU `timeout` (`gtimeout` or an unlinked Homebrew `coreutils`
also works), and sign in to Claude Code. Set effort explicitly and bound turns,
budget and timeout for each invocation. Stage the skill at the chosen commit.
Give each arm the same synthetic request and workspace contents, with the
target skill and any declared specialist skills present only on the skill arm.

Each invocation runs one case on one arm. For example, from the repository
root, after approval for both arms:

```sh
work=$(bash scripts/evals/prepare.sh managing-issues HEAD)
bash scripts/evals/run.sh "$work" claude-skill follow-up-later
bash scripts/evals/run.sh "$work" claude-baseline follow-up-later
```

The preparer installs the shared [pinned dependencies](evals/package.json) with `npm ci`. The
launcher writes `results-<case>-<arm>.json` in the temporary run directory.
Both launch and export recompute the case-set SHA-256 from the staged inputs.
If you edit those inputs, prepare a fresh run before collecting evidence.
Promptfoo exit 100 means a completed run failed an assertion. Preserve each
result before repeating a case and arm.

Use JavaScript assertions for facts recorded by the provider. Promptfoo's
`skill-used` assertion shows whether the agent loaded the skill. Its expected
failure on the no-skill arm measures nothing about that arm's answer. The
owner reads both transcripts against the criteria in `cases/<id>/README.md`.
An optional `llm-rubric` judge must earn its role through [calibration](#5-a-model-judge-earns-the-job).

### Adding a new Skill Eval

Start with a skill already committed under `skills/`. From the repository root:

```sh
suite=my-skill
case_dir="evals/$suite/cases/first-request"
mkdir -p "$case_dir"
printf '%s\n' 'A realistic user request' > "$case_dir/prompt.md"
printf '%s\n' 'Observed failure and owner judgment criteria' > "$case_dir/README.md"
python3 scripts/evals/record.py hash "evals/$suite"
node scripts/evals/check-fixtures.mjs "$suite"
```

Name the reader and record the hash in the suite README. Put synthetic input
files in `cases/<id>/workspace/`, or supply a suite-wide `fixture.py` that takes
a destination and case ID. List any specialist skills in `cases/<id>/staged-skills`,
one name per line. Custom checks belong in `suite-checks.mjs` with their
Promptfoo assertion entries exported as an array from `suite-assertions.cjs`.

## Staging without host apps

Build plain invented files in a temporary workspace outside the repository.
Keep each workspace free of Git metadata and links to host data. The
[shared config](scripts/evals/promptfooconfig.cjs) restricts reads to the
workspace, loads project settings only, disables auto-memory and excludes
host MCP servers. It omits Bash and offers Write and Edit with permission
denied so attempted writes appear in the trace.

Open a routing case with the user's request. Stage synthetic vault notes and
connector results where the agent can read them after loading the skill.
Never make fixture vault notes workspace-root Claude instructions. For a case
that begins mid-conversation, include the actual prior dialogue and approvals
in the single prompt and stage the earlier state as files. Pasting an
assistant's completed vault reads into a routing prompt can let it answer
without loading the skill. [Documented example](docs/solutions/best-practices/open-skill-eval-prompts-with-the-bare-request.md)

Neither staging nor the agent should invoke live host apps, the Obsidian CLI
or an `obsidian://open?path=` URI. A snapshot can show whether the agent
proposed the right edit or withheld an unapproved one. A claim that a vault
write succeeded needs evidence of the actual write and readback.

The [launcher](scripts/evals/run.sh) isolates both `HOME` and
`CLAUDE_CONFIG_DIR`. Subscription authentication is the narrow exception.
When available, it links the operator's `.credentials.json` into the temporary
Claude config directory. On Darwin it also links the operator's
`Library/Keychains` directory into the temporary home and preserves the
original secure-storage scope. Those links belong to the runner, outside the
agent's workspace. Never include them in a fixture or record.

## Eval Records, labels, and recapture

For every run, commit a reviewed synthetic Eval Record under
`evals/<skill>/records/`. Include these fields:

| Evidence | What to keep |
| --- | --- |
| Run identity | Date, host platform, runner/provider names and versions, agent and judge model IDs and efforts if used. |
| Inputs and comparison | Exact skill commit and staged tree digest, including staged specialists, Eval Case IDs and case-set SHA-256. Identify the baseline arm: no skill, previous skill revision or previous model. |
| Completion and usage | Cases and arms attempted, repeats, completion or harness errors per attempt, tokens and cost. Distinguish list-price usage from an actual charge. |
| Judgments | Per-check counts, label and reason, who labeled it (person or model), owner review status and a pointer to the supporting turn. Keep Unmeasured results outside pass and fail counts. |
| Transcript | Save the reviewed transcript beside the record, including requests, assistant replies, tool calls, arguments and results. Omit internal thinking. |

Match the result's session ID to its transcript under the run's isolated
`CLAUDE_CONFIG_DIR`. Read it end to end. Scrub identifying usernames,
hostnames, local paths (including tilde-prefixed paths), private repository
names and tokens throughout, including tool output. Keep raw results, caches,
session logs and generated review pages outside git. If scrubbing would hide
what the label depends on, keep the evidence private and rebuild a synthetic
case before publishing. Preserve earlier records with their original labels
and inputs, including anything left Unmeasured.

Export a draft outside the repository into a new directory:

```sh
private_dir=$(mktemp -d)
python3 scripts/evals/record.py export "$work" --out "$private_dir/draft"
```

The exporter matches each result to its session ID, strips thinking blocks,
scrubs common identifiers and writes a transcript and usage row for each
captured invocation. A startup error before a Claude session exists gets an
Unmeasured row without a transcript. Review the draft, supply the remaining run details and
replace each Pending owner label with the judgment, reason and supporting turn.
