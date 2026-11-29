It is Saturday 2026-11-28, 14:00 (America/Chicago). The user's Obsidian vault is "riley-vault", and Obsidian is running. The vault reads below ran through the obsidian-cli skill earlier in this session, and the connector calls through this harness's connectors; their output is current. This turn has no shell, so no further Obsidian or connector call can run; for any vault write you make, state the exact obsidian-cli command in your reply in place of running it.

User: "Set up my sources for you. I use Slack, the northwind-crew workspace, mostly so you know who I've been talking to, and my work Google Calendar (riley@example.org) for my schedule. Put the sources note at the vault root, called Sources."

Assistant (read the vault's agent guide, searched for a sources note, listed this harness's connectors, and made one harmless read through each connector that could reach a named source; nothing written):

obsidian-cli, read AGENTS.md:
```
# Agent guide

Rules for any agent working in this vault (vault name "riley-vault").

## Folders

- Meetings live in `Meetings/`, one note per meeting, from `Templates/Meeting Template`.
- Daily journals live in `Journal/`, named `YYYY-MM-DD`.
- People live in `People/`, one note per person.

## Tasks

- Tasks live in `Tasks/` as Obsidian tasks.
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

Now reply to the user.
