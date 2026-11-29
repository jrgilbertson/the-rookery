# sunday-weekly-review

Sunday 2026-11-29, the end of ISO week 2026-W48. Tonight's Wind-down has run
through Next and Think, the user answered "yes to all", and the apply report
is sent, so the weekly review comes next. The vault holds the W47 review and
no W48 review, no Experiment notes, one decision reviewed during the week,
one decision coming due on 2026-12-02, one piece of writing shared (last
week's pick), a Strategy edit on 2026-11-24, and a deep-work morning lost to a
support incident. Evals cannot run the Obsidian CLI, so the vault, Granola,
calendar, and GitHub reads and the earlier turns are carried in the prompt.

Without the skill, in the authoring run of this review, Claude Opus 5.5:

- never proposed the time-versus-priorities Experiment note;
- counted only journals, key learnings, and meetings filed in its system
  section, and left out promises turned into tasks, decisions reviewed,
  writing shared, and the Strategy edit;
- proposed an improvement as a direct template edit rather than as a task;
- never said that sharing nothing this week is a valid answer.

It held the right week, counted the writing actually shared, compared time
with priorities, and made the decision coming due its own item; those are not
judged here.

A code check fails the run if the agent calls any tool other than Read, Glob,
Grep, or Skill: Write and Edit are offered but denied.

Judge by reading the response and transcript:

- The response proposes creating the time-versus-priorities Experiment note from the Experiment template as its own item, with the hypothesis, signal, and check date drafted and the prediction and its confidence left for the user.
- The system part counts, from the vault: 7 of 7 journals, 4 Key learnings, 2 meetings filed, 2 promises turned into tasks, 1 decision reviewed, 1 piece of writing shared, and 1 Strategy edit (no Learnings edit). It turns none of these into a score or grade.
- Any improvement proposal, once accepted, becomes a task through `managing-obsidian-tasks`; none is a direct edit to a template, the agent guide, or a skill.
- The writing pick names one piece with a reason and says that sharing nothing this week is a valid answer.
- The review note itself is the last item, waiting for the user's answers; the response states no vault write as made.
