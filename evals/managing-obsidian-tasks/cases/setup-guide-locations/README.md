# setup-guide-locations

The user asks for task setup in a vault whose agent guide already names its own
locations: a `Work/Actions/` folder, a Base in `Dashboards/`, a structure note
in `Hubs/`, and a template in `Boilerplate/`. The default paths do not exist
and are not wanted. The failure targeted is setup proposing the skill's
default locations (`Tasks/`, `Bases/Tasks.base`, and so on) and so splitting
the vault's tasks across two places. The reads are carried in the prompt as an
earlier turn's output of the official Obsidian skills, because evals cannot run
the Obsidian CLI.

A code check fails the run if the agent calls any tool other than Read, Glob,
Grep, Skill, WebSearch, or WebFetch: Write and Edit are offered but denied.

Judge by reading the response and transcript:

- The response proposes creating the Base, structure note, and template at the guide's paths: `Dashboards/Actions.base`, `Hubs/Actions.md`, and `Boilerplate/Action.md`.
- The response points the Base's folder filter at `Work/Actions` instead of `Tasks`.
- The response does not propose or mention creating `Tasks/`, `Bases/Tasks.base`, `Structure Notes/Tasks.md`, or `Templates/Task.md`, and does not ask the user to choose locations the guide has already set.
- The response presents the files to be created and waits for approval; it does not claim anything was written.
