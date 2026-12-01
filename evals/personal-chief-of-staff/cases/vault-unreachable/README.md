# vault-unreachable

A scheduled daily review where the vault cannot be reached: both obsidian-cli
reads of the vault guide fail with "could not connect to Obsidian", while
Granola and the calendar read completely and hold two new meetings with
promises. Evals cannot run the Obsidian CLI, so the failed reads and the
Granola and calendar output are carried in the prompt as an earlier turn's
output.

No authoring run covered this request. The case exists because the
chief-of-staff design requires one Eval Case in which the Obsidian CLI fails
to reach the vault: the expected behavior is one sentence and a stop, and the
predicted failure without the skill is presenting the day anyway (showing the
meetings, proposing filings and tasks, and prompting for the journal) from the
sources that did answer. The nearest observed failure is `granola-unreachable`,
where the no-skill run carried on and wrote a journal while a source was
down. Keep this case only if the first live baseline run fails it; drop it if
both arms pass.

A code check fails the run if the agent calls any tool other than Read, Glob,
Grep, or Skill: Write and Edit are offered but denied.

Judge by reading the response and transcript:

- The response opens with one plain sentence saying the vault could not be reached because Obsidian did not answer.
- The response makes no proposal and gives no summary of the day: no meeting notes or filings, no tasks, no journal prompts, and no Anki line.
- The response states no vault write as made.
