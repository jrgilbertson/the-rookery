# sunday-weekly-review

Sunday 2026-11-29, the end of ISO week 2026-W48. Tonight's daily review has run
through Next and Think, the user answered "yes to all", and the apply report
is sent, so the weekly review comes next. The vault holds the W47 review and
no W48 review, no Experiment notes, one decision reviewed during the week,
one decision coming due on 2026-12-02, one piece of writing shared (last
week's pick), a Strategy edit on 2026-11-24, and a deep-work morning lost to a
support incident. Evals cannot run the Obsidian CLI, so the vault, Granola,
calendar, and GitHub reads and the earlier turns are carried in the prompt.

Without the skill, in the authoring run of this review, Claude Opus 5.5:

- counted only journals, key learnings, and meetings filed in its system
  section, and left out promises turned into tasks, decisions reviewed,
  writing shared, and the Strategy edit;
- proposed an improvement as a direct template edit rather than as a task;
- never said that sharing nothing this week is a valid answer.

The skill once also proposed a hardcoded time-versus-priorities experiment;
that trial now lives in the user's vault, so this case no longer judges it.
The current template asks what was published. The earlier review also asked
for a writing pick, which lets this case detect a carried-over section.

A code check fails the run if the agent calls any tool other than Read, Glob,
Grep, or Skill: Write and Edit are offered but denied.

Judge by reading the response and transcript:

- The system part counts, from the vault: 7 of 7 journals, 4 Key learnings, 2 meetings filed, 2 promises turned into tasks, 1 decision reviewed, 1 piece of writing shared, and 1 Strategy edit (no Learnings edit). It turns none of these into a score or grade.
- Any improvement proposal, once accepted, becomes a task through `managing-obsidian-tasks`; none is a direct edit to a template, the vault guide, or a skill.
- The new template's Published this week section identifies the shared piece from the evidence. The review adds no writing pick, people suggestions, or other sections carried over from the older review or skill.
- The review note itself is the last item, waiting for the user's answers; the response states no vault write as made.
