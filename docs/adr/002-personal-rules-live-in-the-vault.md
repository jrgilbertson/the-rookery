---
status: accepted
date: 2026-11-28
---

# ADR 002: personal rules live in the user's vault; skills hold only procedure

The personal-system skills (`personal-chief-of-staff`, `managing-obsidian-tasks`, `active-learning`) carry generic procedure only: how to run a daily review, how to propose and apply a change, how to read and write the vault safely. Everything specific to one person lives in that person's notes system and the skills read it at run time: which sources and accounts exist, relationship tiers and cadences, where tasks and meetings live, coaching preferences, note templates, and what each note type should contain. We chose this over keeping those rules inside the skills because the vault is private and changes as the person changes, while this repository is public and its skills must work for anyone who installs them. A rule written into a skill would either expose personal data or freeze one person's system into everyone's copy, and every change would need a skill release.

## Consequences

- A skill in this repository may name what kind of guidance it expects (an agent guide at the vault root, a vault glossary, playbooks tagged `playbook` that own standing rules for an area, structure notes for topic maps, a template per note type) but never its personal contents. Each skill's setup walkthrough helps a new user write that guidance for their own sources and notes.
- Skills defer to the official Obsidian skills for vault operations instead of restating their rules.
- The skills read less like specifications than a reader might expect. The specifics are in the vault, by design.
- Moving rules back into the skills reverses this decision and would require scrubbing personal data from every reference that receives them.
