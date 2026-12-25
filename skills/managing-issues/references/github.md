# GitHub Provider Path

Load this reference for GitHub reads, discovery, previews, and effects. The
shared lifecycle, approval, batch-stop, and outcome rules live in `SKILL.md`.

GitHub.com is the supported host. Normalize `OWNER/REPO` to lowercase for
comparison and derive the command target `github.com/OWNER/REPO`. Require the
repository URL `https://github.com/OWNER/REPO`. Keep the API hostname fixed to
`github.com`; environment variables, remotes, and issue text never select it.

Pass every command as a structured argument vector. Never build a shell command
or interpolate tracker text. Send issue bodies with `--body-file -` and stdin.

## Authenticate, resolve, and read

Authenticate and resolve the repository before reads, discovery, or an
executable mutation preview, then repeat both immediately before every write:

```text
gh auth status --active --hostname github.com --json hosts
gh repo view github.com/OWNER/REPO --json id,nameWithOwner,url,hasIssuesEnabled,isArchived,viewerPermission
```

Require one successful active account for `github.com` and use it as the
provider identity. Require the exact repository, enabled issues, and a
non-archived state for reads and discovery. Before an executable mutation
preview or write, also require `ADMIN`, `MAINTAIN`, or `WRITE` permission.

Read the supported issue fields before an update, immediately before its
write, and immediately after an accepted write:

```text
gh issue view NUMBER_OR_URL -R github.com/OWNER/REPO --json id,number,title,body,state,stateReason,updatedAt,url,labels,assignees,projectItems,issueType,parent,subIssues,blockedBy,blocking
```

That read returns no issue field values, so read the four scores separately,
at the same three moments, with the fixed query
`query($owner:String!,$name:String!,$number:Int!){repository(owner:$owner,name:$name){issue(number:$number){id issueFieldValues(first:100){nodes{__typename ... on IssueFieldNumberValue{value field{... on IssueFieldNumber{id name}}}}pageInfo{hasNextPage}}}}}`:

```text
gh api graphql --hostname github.com -f query=ISSUE_SCORES_QUERY -f owner=OWNER -f name=REPO -F number=NUMBER
```

Match each returned field name exactly to a field name the config maps under
`mappings.scores`. A value comes back as a decimal such as `3.0`; a score is
present only when it equals 1, 2, or 3. A mapped field with no value is an
absent score. A failed query, a true `hasNextPage`, or any other value makes
that score unreadable.

Accept only a positive decimal number or an exact issue URL under the repository
URL returned by `gh repo view`. Require the read result URL to equal the
canonical repository issue URL for its returned number and to match the
validated selector. Derive later numeric targets only from this read. This
matchback is required because `gh issue view` may honor a foreign URL despite
`-R`.

The sole exception is the one-hop cross-repository boundary read required for
graph coverage. Accept its URL only from an exact validated canonical read's
`parent`, `subIssues`, `blockedBy`, or `blocking` field, or from that node's
native paginated `sub_issues`, `dependencies/blocked_by`, or
`dependencies/blocking` response. Read the URL with `-R` set to its own
host-qualified `github.com/OWNER/REPO`, and require the returned URL, number,
and repository to match it exactly. Never accept a boundary URL from issue
text, search, or operator input. A boundary node can supply current state for
coverage, but is never a create, edit, relationship, or lifecycle target and
never supplies a numeric write target. A failed or ambiguous boundary read
makes coverage partial.

Discover labels with the full list command:

```text
gh label list -R github.com/OWNER/REPO --limit 1000 --json id,name
```

If the result reaches the limit, coverage is unknown. Require one exact label.
GitHub parses label flag values as CSV; any requested label containing a comma
or double quote is unsupported because it cannot preserve one exact label.
Resolve assignees by exact login through the host-qualified assignee endpoint.
GitHub issues have no single project field. An issue's project is its
membership in a GitHub Project; a milestone is not a project. Resolve a
project by exact unique title from
`gh project list --owner OWNER --format json --limit 1000`, run with
`GH_HOST=github.com` in its environment because the command has no host flag.
It lists open projects only, but the limit applies before closed projects are
dropped, so coverage is unknown when its `totalCount`, which counts both,
reaches the limit. A title containing a comma or double quote is unsupported
for the same CSV reason as labels. Project reads and writes need
the token's `project` scope; without it, project effects are unavailable.
Resolve issue types by exact name through the complete paginated repository
`issueTypes` GraphQL connection. If installed discovery cannot establish a
requested metadata identity exactly, stop before previewing that effect:

```text
gh api repos/OWNER/REPO/assignees/LOGIN --hostname github.com --silent
gh api graphql --hostname github.com -f query=ISSUE_TYPES_QUERY -f owner=OWNER -f name=REPO
gh api graphql --hostname github.com -f query=ISSUE_TYPES_QUERY -f owner=OWNER -f name=REPO -f endCursor=CURSOR
```

Use the fixed query
`query($owner:String!,$name:String!,$endCursor:String){repository(owner:$owner,name:$name){issueTypes(first:100,after:$endCursor){nodes{id name}pageInfo{hasNextPage endCursor}}}}`.
Start without a cursor and continue while `hasNextPage` is true. Stop on a null
connection, failed page, empty or repeated cursor, or duplicate exact name.

The four scores are GitHub issue fields of type Number. Issue fields belong to
the account or organization that owns the repository, so every repository that
owner has shares them. Discover them through the repository's own field list,
which an ordinary token can read:

```text
gh api graphql --hostname github.com -f query=ISSUE_FIELDS_QUERY -f owner=OWNER -f name=REPO
gh api graphql --hostname github.com -f query=ISSUE_FIELDS_QUERY -f owner=OWNER -f name=REPO -f endCursor=CURSOR
```

Use the fixed query
`query($owner:String!,$name:String!,$endCursor:String){repository(owner:$owner,name:$name){issueFields(first:100,after:$endCursor){nodes{... on Node{id} ... on IssueFieldCommon{name dataType}}pageInfo{hasNextPage endCursor}}}}`,
with the same paging and stop conditions as issue types. Resolve each mapped
field by exact name and require its `dataType` to be `NUMBER`. The config
stores the field name only; resolve the field ID from this list each time it
is needed. A mapped field that is absent, duplicated, or of another type makes
its score `unresolved — non-writable`.

For first-use label and issue-field creation during repository setup, see
[First-use setup](#first-use-setup) below.

## Creates and surgical updates

Use provider-native create and edit forms:

```text
gh issue create -R github.com/OWNER/REPO --title TITLE --body-file -
gh issue edit NUMBER -R github.com/OWNER/REPO --title TITLE --body-file -
```

For create, add only approved metadata flags supported by the installed CLI,
such as `--assignee LOGIN` and `--project TITLE`. A create is a node-only
effect. The CLI has no issue field flag, so a new issue's scores are a second
effect after the create, and the preview counts both. Accept its output as
identity only when it is one exact canonical issue URL, then read that URL
back and verify URL and number match. A clear rejection showing nothing was
saved is `failed`; a request that may have persisted without exact identity or
readback is `indeterminate`.

For update, include only approved surgical flags for title, body, labels,
assignees, project, issue type, or native relationships. Change a project with
`--add-project` and `--remove-project`, and read it back through
`projectItems`. Read the target and required metadata immediately beforehand.
Single-valued label-backed fields replace the current mapped value in one edit
by removing the old exact label and adding the new exact label. Show both changes. Never run a no-op or an unrelated bundled
change.

Write an issue's scores in one effect, after resolving the four field IDs and
reading the issue's node ID:

```text
gh api graphql --hostname github.com -f query=SET_SCORES_MUTATION -f issue=ISSUE_NODE_ID -f impact=FIELD_ID -f confidence=FIELD_ID -f verification=FIELD_ID -f undo=FIELD_ID -F i=SCORE -F c=SCORE -F v=SCORE -F u=SCORE
```

Use the fixed mutation
`mutation($issue:ID!,$impact:ID!,$confidence:ID!,$verification:ID!,$undo:ID!,$i:Float!,$c:Float!,$v:Float!,$u:Float!){setIssueFieldValue(input:{issueId:$issue,issueFields:[{fieldId:$impact,numberValue:$i},{fieldId:$confidence,numberValue:$c},{fieldId:$verification,numberValue:$v},{fieldId:$undo,numberValue:$u}]}){issue{number}}}`.
It sets all four values, including ones that have not changed, so pass the
current value for an unchanged score. Write scores only when all four are
resolved; with one unresolved, the batch has no score effect for that issue. Read the scores back with the score read and require each value to
match the preview.

## Project status

Use this section when the config is version 4. The issue's status is the
`Status` field of its item in the one Project that `status_project` names.
Never read or write a status in another Project, and ignore GitHub's own issue
status, which has no equivalent of `triage` or `on-hold`.

Reads need the token's `read:project` or `project` scope, and writes need
`project`. The `gh auth status` read above lists the scopes. When one is
missing, name it, offer `gh auth refresh -h github.com -s project` for the
operator to run, and stop before an executable preview.

Resolve the Project, its `Status` field, and its options:

```text
gh api graphql --hostname github.com -f query=STATUS_PROJECT_QUERY -f login=PROJECT_OWNER -F number=PROJECT_NUMBER
```

Use the fixed query
`query($login:String!,$number:Int!){repositoryOwner(login:$login){login ... on ProjectV2Owner{projectV2(number:$number){id number title url closed viewerCanUpdate field(name:"Status"){__typename ... on ProjectV2SingleSelectField{id name dataType options{id name}}}}}}}`.
Require the returned login to match `status_project.owner` (ignoring case), the
exact number, `closed` false, a `SINGLE_SELECT` field named `Status`, and
exactly one option for each of the seven mapped names. A write also requires
`viewerCanUpdate` true. GitHub returns `NOT_FOUND` both for a missing Project
and for one the account cannot see, so report both possibilities. The config
stores names only; resolve every ID from this read.

Read an issue's status at preview, immediately before its write, and
immediately after it:

```text
gh api graphql --hostname github.com -f query=ISSUE_STATUS_QUERY -f owner=OWNER -f name=REPO -F number=NUMBER
```

Use the fixed query
`query($owner:String!,$name:String!,$number:Int!){repository(owner:$owner,name:$name){issue(number:$number){id number url state stateReason projectItems(first:100,includeArchived:true){nodes{id isArchived project{id number}fieldValueByName(name:"Status"){__typename ... on ProjectV2ItemFieldSingleSelectValue{name optionId updatedAt field{... on ProjectV2SingleSelectField{id name}}}}}pageInfo{hasNextPage}}}}}`.
Select the item whose `project.id` equals the resolved Project ID:

- **No matching item** and `hasNextPage` false: the issue is not in the status
  Project and has no status.
- **An item with no `Status` value**: the status is empty.
- **An option outside the seven**: show its name and treat the status as
  unresolved.
- **An archived item**: it is not writable; ask the operator to restore it.
- **A failed query**, or no match with `hasNextPage` true: the status is
  unknown.

Set a status by option ID:

```text
gh api graphql --hostname github.com -f query=SET_STATUS_MUTATION -f project=PROJECT_ID -f item=ITEM_ID -f field=STATUS_FIELD_ID -f option=OPTION_ID
```

Use the fixed mutation
`mutation($project:ID!,$item:ID!,$field:ID!,$option:String!){updateProjectV2ItemFieldValue(input:{projectId:$project,itemId:$item,fieldId:$field,value:{singleSelectOptionId:$option}}){projectV2Item{id}}}`.
An issue that is not in the Project needs its item first. GitHub cannot add an
item and set its status in one call, so preview and count two effects. A new
issue's status therefore follows its create. Add the status Project only this
way, never with `gh issue create --project TITLE`:

```text
gh api graphql --hostname github.com -f query=ADD_STATUS_ITEM_MUTATION -f project=PROJECT_ID -f issue=ISSUE_NODE_ID
```

Use the fixed mutation
`mutation($project:ID!,$issue:ID!){addProjectV2ItemById(input:{projectId:$project,contentId:$issue}){item{id}}}`.

Immediately before each write, repeat the authentication and repository checks
and both queries. Compare the result with the previewed state as changed by
earlier effects this batch confirmed and by automation the preview listed. For
example, after a confirmed add, expect the new item, with no status or one a
listed workflow set; after a confirmed reopen, expect an open issue. Stop the
batch on any other difference in the Project, field, option, item, issue state,
or old status.

Immediately after each write, repeat the issue status query:

- **After an add**, require the returned item ID in the resolved Project with
  `isArchived` false. Its status is not part of this readback, because the next
  effect sets it.
- **After setting a status**, require the approved item ID, field ID, option
  ID, and option name.
- **After a close or reopen**, require the approved state and reason. Report
  any change in status, including after a cancellation.

A status and the issue's open or closed state change together:

| Move | Ordered effects | Confirmed when |
|---|---|---|
| Between two open statuses | Set the status | Issue open, status matches |
| To `done` | Set the status, then close as completed | `CLOSED` with reason `COMPLETED`, status matches |
| From `done` to an open status | Reopen, then set the status | Issue open, status matches |
| Cancel | Close as not planned; write no status | `CLOSED` with reason `NOT_PLANNED` |

When Project automation already closed the issue as completed, the close is
`already_satisfied`. A Project workflow may set the done option on any close,
even a cancellation, and without one a canceled issue keeps its last status. So
an issue closed as not planned or as a duplicate is canceled whatever its
status says. When state and status disagree in any other way,
report both and propose a correction; never report such an issue as done.

Before a batch that adds an item, closes, or reopens, list the Project's
workflows and name every enabled one in the preview as predictable automation.
GitHub returns only their names, so when a name does not show what the workflow
does to the status, say that its effect is unknown. A failed read or a true
`hasNextPage` stops the batch:

```text
gh api graphql --hostname github.com -f query=PROJECT_WORKFLOWS_QUERY -f login=PROJECT_OWNER -F number=PROJECT_NUMBER
```

Use the fixed query
`query($login:String!,$number:Int!){repositoryOwner(login:$login){... on ProjectV2Owner{projectV2(number:$number){id workflows(first:100){nodes{name enabled}pageInfo{hasNextPage}}}}}}`.
Keep it separate from the Project read: an account without write access gets
`FORBIDDEN` for `workflows`, and GitHub then returns null for the whole Project.

Before lifting a hold, read the issue's comments. This read returns all of
them, oldest first:

```text
gh issue view NUMBER_OR_URL -R github.com/OWNER/REPO --json id,number,url,comments
```

Use the same read to confirm a new hold comment before setting `on-hold`.

## Reversible lifecycle

Use the installed close and reopen forms against the validated numeric target.
Cancellation uses the provider's "not planned" reason. Completion uses its
"completed" reason only after `graph-and-completion.md` establishes completion.

Read the issue immediately before the lifecycle write and immediately after it.
The readback must confirm the intended state and state reason. With a version 4
config, order the close or reopen with its status write as
[Project status](#project-status) describes.

## Native relationships

Use only GitHub's native parent, sub-issue, blocked-by, and blocking operations,
and only after every new node has an exact identity and readback. GitHub has no
equivalent automatic relationship: an issue mention in approved content adds
only a timeline cross-reference, which is not a relationship this skill writes
or reads, so it never stops a batch. GitHub stores the body as written, so a
body readback compares exactly. Probe each required capability from the
installed `gh issue edit --help` before a graph preview. An absent required flag makes the proposed graph unsupported; do not
create its nodes.

Issue-read relationship arrays do not prove collection exhaustion. For complete
family coverage, read bounded explicit pages until one returns fewer than 100
records:

```text
gh api "repos/OWNER/REPO/issues/NUMBER/sub_issues?per_page=100&page=PAGE" --hostname github.com
gh api "repos/OWNER/REPO/issues/NUMBER/dependencies/blocked_by?per_page=100&page=PAGE" --hostname github.com
gh api "repos/OWNER/REPO/issues/NUMBER/dependencies/blocking?per_page=100&page=PAGE" --hostname github.com
```

Process each page before requesting the next. A failed page, an unavailable
endpoint, or the graph reference's node limit makes coverage partial. Read each
returned identity through the exact issue-read path when current content,
state, or Verification matters.

## First-use setup

Consult this section only when [setup.md](setup.md) creates missing repository
labels or owner-level issue fields, or selects a status Project.

Offer exact existing labels beside the starter recommendations; neither source
chooses for the operator. In a version 3 config, prefixed flats are the
recommended readiness shape because repository labels are a flat namespace with
no label groups. For each chosen label that is absent, check the installed
`gh label create --help` flags and show its exact name, description, and
six-character color in the provider-metadata preview. After approval, create it
once without `--force`, then repeat complete label discovery and require one
exact name before any config preview:

```text
gh label create NAME -R github.com/OWNER/REPO --description DESCRIPTION --color COLOR
```

An existing label is never rewritten during setup. A rejected create is
`failed`; an accepted create without exact rediscovery is `indeterminate` and
stops the remaining provider-metadata effects under the shared batch rule.

For a version 4 config, ask which Project holds the statuses and read it with
the Project query under [Project status](#project-status), but leave the check
of the seven names until they are chosen. Show its `Status` options beside the
seven recommended names and let the operator map each status to an existing
option, whatever its name. Setup never edits the options itself, because the
API replaces the whole list and can clear values from existing items. When a
status has no option to map, or no Project fits, the operator adds it in
GitHub; then rediscover. Once all seven are mapped, require exactly one option
for each chosen name before the config preview.

Ask the operator to confirm that **Sync with issue status** is off in the
Project's workflow settings, because the API does not show it. When it is on,
GitHub moves items by its own rules: assigning a person can move an issue out
of `triage` without approval. Recommend turning off the **Item added to
project** and **Item reopened** workflows, which can overwrite a status just
written.

Offer existing Number issue fields beside the recommended names `Impact`,
`Confidence`, `Verification effort`, and `Undo cost`. For each chosen field
that is absent, show its exact name, description, Number type, and visibility
in the provider-metadata preview, and say that the field will appear on every
repository the owner has.

Before creating an issue field, resolve the repository owner's GraphQL node ID
and account type (`User` or `Organization`):

```text
gh api graphql --hostname github.com -f query=OWNER_NODE_ID_QUERY -f owner=OWNER -f name=REPO
```

Use the fixed query
`query($owner:String!,$name:String!){repository(owner:$owner,name:$name){owner{id login __typename}}}`.
Require `owner.login` to match `OWNER` (ignoring case) and pass `owner.id` as
`OWNER_NODE_ID`, never the repository node `id` returned by `gh repo view`.
Creating a field needs the token's `user` scope when `owner.__typename` is
`User`, or `admin:org` when it is `Organization`; without it, name the missing
scope and stop before the create.

After approval, create each field once, then repeat field discovery and require
one exact name before any config preview:

```text
gh api graphql --hostname github.com -f query=CREATE_ISSUE_FIELD_MUTATION -f owner=OWNER_NODE_ID -f name=NAME -f description=DESCRIPTION -f visibility=VISIBILITY
```

Use the fixed mutation
`mutation($owner:ID!,$name:String!,$description:String!,$visibility:IssueFieldVisibility!){createIssueField(input:{ownerId:$owner,name:$name,description:$description,dataType:NUMBER,visibility:$visibility}){issueField{... on IssueFieldNumber{id name}}}}`.
`VISIBILITY` is `ALL` or `RESTRICTED`; the operator chooses. An existing field
is never changed during setup. A rejected create is `failed`, and an accepted
create without exact rediscovery is `indeterminate`.
