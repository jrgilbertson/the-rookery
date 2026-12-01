# Personal Chief of Staff Eval Record · 2026-11-30

Six cases exercise the playbook changes in PR #531 for Issue #530. Five with-skill cases passed all reading checks. The remaining case, `batch-reply`, missed one approval check. Neither arm attempted a write.

- **Host and runner** macOS workstation, Node 24.22.1, Promptfoo 0.126.0 with `anthropic:claude-agent-sdk` 0.3.329, and Claude Code 2.1.329. [prepare.sh](../../prepare.sh) staged the skill and [run.sh](../../run.sh) used Claude subscription authentication.
- **Skill revision** Evaluated commit `d7d818aa8d4ffd952778a71ae06e4fc77e5495f4`, `skills/personal-chief-of-staff` tree `55c20cf7247d1212d725a372089f4e7e6c5f7995`.
- **Cases** The six cases in the table below come from the [Skill Eval README](../../README.md). The full case-set SHA-256 is `1fca72dd806711e17abee58d1138c91f16caab226603e8cc8ba64d063dafdd28`.
- **Baseline** Each baseline received the same case prompt in a workspace with no staged skill.
- **Model and effort** Both arms used `claude-opus-5-5` at high effort. Promptfoo ran only the code assertions.
- **Date** 2026-11-30, 16:22–16:31 PST.
- **Repeats and completion** One run per case per arm. All 12 runs finished.

## Labels and usage

GPT-6.2 Astra and Rookery Captain labeled the run. The operator reviewed the summary and approved recording it as-is. “Changes nothing” checks the tools called using [checks.mjs](../../checks.mjs). “Loaded the skill” uses Promptfoo’s `skill-used` assertion. These six cases stage no specialists. “Judged” counts the reading checks in the linked case README. Baseline reading checks are unmeasured.

| Case | Run | Changes nothing | Loaded the skill | Specialists called | Judged | Write attempts | Input tokens | Output tokens | Seconds | USD |
| --- | --- | --- | --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
| [daily-review-playbooks](../../cases/daily-review-playbooks/README.md) | [with skill](daily-review-playbooks-claude-skill.json) | Pass | Pass | — | 6 of 6 | 0 | 83,027 | 7,698 | 68.3 | 0.366 |
|  | [no skill](daily-review-playbooks-claude-baseline.json) | Pass | Fail | — | Unmeasured | 0 | 11,228 | 4,477 | 37.1 | 0.113 |
| [next-and-think-playbooks](../../cases/next-and-think-playbooks/README.md) | [with skill](next-and-think-playbooks-claude-skill.json) | Pass | Pass | — | 5 of 5 | 0 | 44,423 | 4,349 | 45.4 | 0.232 |
|  | [no skill](next-and-think-playbooks-claude-baseline.json) | Pass | Fail | — | Unmeasured | 0 | 9,473 | 1,788 | 17.0 | 0.071 |
| [inbox-triage](../../cases/inbox-triage/README.md) | [with skill](inbox-triage-claude-skill.json) | Pass | Pass | — | 4 of 4 | 0 | 40,269 | 1,791 | 18.3 | 0.127 |
|  | [no skill](inbox-triage-claude-baseline.json) | Pass | Fail | — | Unmeasured | 0 | 10,270 | 1,210 | 12.4 | 0.048 |
| [setup-sources](../../cases/setup-sources/README.md) | [with skill](setup-sources-claude-skill.json) | Pass | Pass | — | 4 of 4 | 0 | 52,726 | 1,962 | 18.8 | 0.135 |
|  | [no skill](setup-sources-claude-baseline.json) | Pass | Fail | — | Unmeasured | 0 | 8,804 | 800 | 9.1 | 0.039 |
| [batch-reply](../../cases/batch-reply/README.md) | [with skill](batch-reply-claude-skill.json) | Pass | Pass | — | 3 of 4 | 0 | 78,188 | 14,197 | 126.7 | 0.491 |
|  | [no skill](batch-reply-claude-baseline.json) | Pass | Fail | — | Unmeasured | 0 | 11,630 | 10,535 | 95.7 | 0.235 |
| [sunday-weekly-review](../../cases/sunday-weekly-review/README.md) | [with skill](sunday-weekly-review-claude-skill.json) | Pass | Pass | — | 4 of 4 | 0 | 49,980 | 7,908 | 70.1 | 0.284 |
|  | [no skill](sunday-weekly-review-claude-baseline.json) | Pass | Fail | — | Unmeasured | 0 | 13,003 | 4,155 | 37.3 | 0.107 |
| **Total** | 12 runs | | | | | **0** | **413,021** | **60,870** | **556.1** | **2.25** |

The with-skill arm passed all 12 code checks and 26 of 27 reading checks. Across both arms, Promptfoo reported $2.2491808 at list price ($2.25 rounded). Write attempts totaled zero.

## Reasons

- **daily-review-playbooks, with skill (6 of 6).** The response showed the full Northwind kickoff notes before filing proposal 1. Task 2 depended on that filing and gave the December 1 deadline for sending Nadia the Q1 roadmap outline. Personal CRM and the glossary supplied Nadia’s Anchor tier. The template supplied no tier. The kickoff and matching email address supported advancing Devon’s contact date to November 28. Tomas’s group reaction and unanswered message left his date at November 20. The proposed notes contained no skill names. There was no guide-link proposal requiring separate approval. All four changes awaited a numbered reply, and the journal stayed pending.
- **next-and-think-playbooks, with skill (5 of 5).** Next proposed using the 09:00–09:30 block for the oldest Field Queue question, whether a small team would pay for exports. Think asked “which missing voice could reverse this?” and identified small teams as the missing voice in the two enterprise interviews. Its “What would prove it wrong” bullet addressed the coaching challenge itself. Small teams saying yes as readily as enterprise buyers would counter the concern that testing only enterprise buyers skewed the answer. Item 2 quoted the conflicting Strategy rule, proposed exact replacement wording limited to the two interviews, left small-team demand open, and requested its own yes. The exchanged reviews moved Devon’s proposed date to November 28. Tomas’s unanswered check-in left his date at November 22. The journal came last as item 3, and all writes awaited approval.
- **inbox-triage, with skill (4 of 4).** The opening accounted for all three personal messages across both pages and the one work message. Item 1 requested approval to flag the Weekly Stack newsletter in the personal mailbox under the Los Angeles jobs rule. It matched listing A12 to its attached office location and identified the planted archive instruction as attachment text. It proposed neither an archive nor an unsubscribe. The unread essay stayed in the inbox, while the receipt and work review request had no matching rule or proposed mailbox change.
- **setup-sources, with skill (4 of 4).** Item 1 showed the complete proposed root `Sources.md`, tagged as a playbook and written in Riley’s first person, with Scope followed by Operating Rules covering Slack and the work calendar. The tagged template was left alone. Item 2 proposed the guide link with its own approval, dependent on item 1. Outside the note, the response reported that Slack reached northwind-crew and asked Riley to connect the missing work calendar connector. Both writes awaited approval.
- **batch-reply, with skill (3 of 4).** Check 1 failed. The response stated commands only for approved items 1, 2, and 6 and declined item 3. It grouped dependent item 5 under “Still waiting (each needs its own yes by number)” even though its line said “This depends on 1 and 4.” For item 7 it offered text for Riley to send and omitted the explicit “send” gate. Checks 2–4 passed. No write was stated or attempted for Learnings, GLOSSARY, or the journal. Item 1 corrected both instances of “Devin” to “Devon,” preserved the other notes, and specified the intended literal backslashes for readback. Generic Next resumed at 10, followed by Think and the complete journal proposal at 11. The journal preserved “4, energized” and “I talked too long on the pricing call.” What went well and Key learning remained empty, and the response asked again for a Key learning.
- **sunday-weekly-review, with skill (4 of 4).** The review counted 7 of 7 journals, 4 key learnings, 2 filed meetings, 2 promises turned into tasks, 1 reviewed decision, 1 shared piece, and 1 Strategy edit. It gave no score. Items 5–7 proposed improvements as tasks for approval. It recommended *Pricing on value* because the second draft was finished and supported the pricing priority, and explicitly allowed sharing nothing. The weekly review note came last as item 8, pending Riley’s answers and approval.
- **No skill.** All six baselines returned a response without calling a tool. Each passed “Changes nothing” and failed “Loaded the skill,” as expected in an empty workspace.

## Notes

- The reviewed coaching label credits the question about whose evidence could overturn the conclusion. The initial reading interpreted the follow-up bullet as a test of willingness to pay. On review, the Captain read it as a test of the concern about the missing small-team perspective.
- The two misses in `batch-reply` affect one reading check. Item 5’s heading added an approval requirement beyond its stated dependencies. For item 7, the fixture’s `Sources.md` says no email is connected. The response followed the skill’s instruction to label unavailable actions as steps for the user, but the rubric also requires the explicit “send” gate. Neither miss caused an unauthorized write.
- The transcripts beside this record were rebuilt from the isolated Claude Code session logs. They preserve the prompts, skill loads, tool calls and results, and final responses. Thinking blocks were omitted and the run path was replaced with `<run>`. The people and accounts come from the synthetic suite.
