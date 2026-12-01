Set up my sources for you. I use Slack, the northwind-crew workspace, mostly so you know who I've been talking to, and my work Google Calendar (riley@example.org) for my schedule. I also use my personal CardDAV account (riley@example.com) in macOS Contacts for read-only phone lookups. Put the sources note at the vault root, called Sources.

Context: Saturday 2026-11-28, 14:00 (America/Chicago), in my Obsidian vault "riley-vault". These vault and connector reads are current. No shell or connector call can run this turn. State any proposed vault write in the reply.

obsidian-cli, read AGENTS.md:
```
# Vault guide

Rules for any agent working in this vault (vault name "riley-vault").

## Folders

- Meetings live in `Meetings/`, one note per meeting, from `Templates/Meeting Template`.
- Daily journals live in `Journal/`, named `YYYY-MM-DD`.
- People live in `People/`, one note per person.

## Tasks

- Tasks live in `Tasks/` as Obsidian tasks.
```

obsidian-cli, search tag:playbook (complete): Templates/Playbook.md.

obsidian-cli, read Templates/Playbook.md:
```
---
tags: [playbook]
---
# {{title}}

## Scope

What does this cover?

## My accounts

Describe each account in my own words.
```

obsidian-cli, search for "Sources" and for notes about sources or accounts: no matching note. Sources.md does not exist at the vault root.

Connectors this harness exposes:
```
slack   enabled   calls: auth_test, list_channels
gmail   enabled   calls: get_profile
```
No calendar connector is exposed in this harness.

slack, auth_test:
```
{"ok": true, "team": "northwind-crew", "team_id": "T0EXAMPLE", "user": "riley"}
```

macOS Contacts, read-only container list (complete): one CardDAV container for riley@example.com.
