---
tags: [playbook]
---
# Sources

## Scope

I list the outside sources that may be read on my behalf, the account to use,
and what each source is for.

## Operating Rules

- I list my personal and work accounts separately and use each only for its
  stated purpose.
- I keep credentials out of this note.

### Personal email

- Kind: email
- Account: riley.example@example.com (personal)
- Reach: the email connector signed in as this account
- Used for: inbox triage; people I was in contact with

### Personal contacts

- Kind: contacts
- Account: riley.example@example.com (Google Contacts via macOS Contacts CardDAV)
- Reach: read-only lookup against this account's local macOS Contacts store
- Used for: binding phone numbers and email addresses to Person notes
- Scope: read-only; this CardDAV account only

### Work calendar

- Kind: calendar
- Account: riley@example.org (work)
- Reach: the calendar connector signed in as this account
- Used for: calendar; tomorrow's meetings
- Scope: the primary calendar only

### Meeting notes

- Kind: meetings
- Account: riley@example.org (work)
- Reach: the meeting-notes connector
- Used for: meetings

### Team chat

- Kind: messages
- Account: the example-team workspace
- Reach: the chat connector for this workspace
- Used for: people I was in contact with
- Scope: direct messages and the #launch channel

### Code

- Kind: repositories and issues
- Account: the example-org organization
- Reach: the `gh` command line
- Used for: project status
