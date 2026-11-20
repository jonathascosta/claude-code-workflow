# Project configuration

Everything the skills need to know about this project and this client. The skills are generic; this file is what makes them fit. Fill in every `<...>`; write `none` where something does not exist here. No secrets, tokens or passwords in this file.

A skill that needs a value still marked `<...>` stops and asks for it instead of guessing.

## System

- **What it is:** <one paragraph: what the system does and for whom>
- **Languages:** chat with the user in <language, e.g. Portuguese (Brazil)>; everything written for others (code, comments, commits, pull requests, review comments, messages, stories, documentation) in <language, e.g. English>

## Components

One row per part of the system that has its own task, branch and pull request.

| Component | Path in the repo | Run the tests | Owner (role) | Task title prefix |
|---|---|---|---|---|
| <name> | <path> | <command, and the environment it needs> | <role> | <e.g. [APP]> |

Known test failures that come from the machine, not the code: <list or none>. These do not block a review or a pull request; they are named in the report.

## Work tracking

- **Tool:** <e.g. Azure DevOps Boards>
- **Command recipes:** <path to the recipes file for this tool, e.g. `.claude/reference/board-azure-devops.md`, or `~/.claude/reference/board-azure-devops.md` after a user-level install; for another tool, write one from `.claude/reference/board-operations.md`>
- **How it is reached:** <command line, REST API, connector, browser or manual; see `board-operations.md`>
- **Location:** <organisation / project / team>
- **Current iteration:** <how to find it, e.g. the iteration whose dates include today; or its name pattern>
- **Which story is next:** the first story assigned to the user, in board order, that is not closed and still has work for the user (a story whose only open tasks belong to teammates is waiting on them, not next). Replace this line only if the project picks differently.
- **Finished states:** <the states that mean closed or removed, e.g. Closed, Removed>
- **Rank field:** <the field the board orders by, e.g. Microsoft.VSTS.Common.StackRank>
- **Work item types:** story = <type name>, task = <type name>

How each moment of the workflow shows on the board. For each, say whether it is a state or a board column, and its exact name.

| Moment | Task | Story |
|---|---|---|
| Work starts | <e.g. state Active> | <e.g. state Active> |
| Pull request opened | <e.g. column "In review"> | <no change> |
| Pull request merged | <e.g. column "Resolved"> | <no change> |
| Verified in production | <e.g. state Closed> | <closed when every task under it is closed> |

- **Task titles:** <convention, e.g. component prefix plus a few words; no description needed>
- **Stories with other people's tasks:** a story is closed only when every task under it is closed, including teammates' tasks.

## Working in parallel

- **Long-wait threshold:** <minutes after which a wait counts as long and the next work is proposed, e.g. 30>
- **Tasks in flight at once:** <how many tasks may be open between "work starts" and "verified in production" at the same time, e.g. 3>

## Repository

- **Host and repository:** <GitHub.com, owner/repo>. The pull request skills and scripts work through the `gh` CLI; another host needs its own commands written here.
- **Commit messages:** <convention, e.g. one short line in English, no body>
- **Base branch:** <main>
- **Branch names:** <pattern, e.g. features/<team>/<component>-<topic>>
- **Merge method:** <e.g. squash>, with the commit written as <e.g. the pull request title plus its number, empty body>
- **Merge order when several pull requests are approved:** <rule, e.g. the older release first; or none>
- **Branches never deleted:** <release branches, shared integration branches>
- **Shared integration branches:** <name per component, and what they are for; or none>

## Pull requests

- **Template:** <path in the repo; say if it is outdated and what to do instead>
- **Title pattern:** <e.g. <Area> - <Component> - <summary> (<version>)>
- **Labels:** <fixed labels, and any label that depends on the release>
- **Reviewers:** <handles>
- **Checks that block a merge:** <required reviews, unresolved threads, named checks>
- **Checks known to fail without blocking:** <list or none>

## Environments and deploys

- **Command recipes:** <path to the recipes file for the deploy tool, e.g. `.claude/reference/pipelines-azure-devops.md`, or `~/.claude/reference/pipelines-azure-devops.md` after a user-level install; for another tool, write one from `.claude/reference/pipeline-operations.md`; or `manual`>

| Environment | When | How a deploy starts | Pipeline or job | Usual duration | How to test there |
|---|---|---|---|---|---|
| <dev> | before the pull request | <manual run from which branch> | <name> | <minutes> | <the entry point to use, the command or the page, and the credentials profile> |
| <preprod> | after the merge, first | <automatic after merge, from which ref> | <name> | <minutes> | <...> |
| <prod> | after the merge, second | <promotion of the same run, or a new run> | <name> | <minutes> | <...> |

The `release` skill goes through the environments marked "after the merge", in the order given.

- **If the automatic deploy does not start:** wait <minutes, e.g. 5>, then <how to start it by hand, with the exact ref format>.
- **Where pipelines live:** <organisation / project, if different from the board>

## Approvals

Who approves each gate, and how they are asked. The assistant never approves a gate itself.

| Component | Environment | Approver (role) | How to ask |
|---|---|---|---|
| <any> | <preprod> | <role> | <channel and style, e.g. a short message with the link> |
| <component> | <prod> | <role> | <...> |

## Communication

- **Chat tool:** <e.g. Microsoft Teams>, and its formatting limits: <plain text, no emojis, no markdown>
- **New pull request:** announce to <who or which channel>: the link and one short sentence.
- **Reviewers' working hours:** <start-end in the user's local time, Monday to Friday, e.g. 08:00-15:00>. Review time is measured inside this window only.
- **Review cut-off:** <local time after which a review request is expected back only on the next working day, e.g. 13:00; leave time to fix and ask again before the reviewers stop>
- **Watching window:** <local hours in which open pull requests are checked every 15 minutes, e.g. 08:00-17:00; outside it, work continues on the next working day>

## Extra steps for this project

Steps this client or project needs that the generic workflow does not have. Each skill runs the steps listed under its moment, in order, and asks before any that writes somewhere shared, updates a shared branch or starts a pipeline. Write `none` under a moment with no extra steps.

Mark each step `once` (done once per pull request, for example reserving a number) or `every change` (repeated whenever the code changes again, for example deploying and testing).

### When starting a story
none

### Before the commit
Steps whose result goes into the commit, or that must happen before it.
<e.g. (once) reserve the release number in the release tracker; (once) add the release configuration files>

### After the push, before the pull request
Steps that need the code already pushed. Each one that updates a shared branch or starts a pipeline is asked about on its own.
<e.g. (every change) update the shared integration branch; (every change) deploy to the development environment and test there>

### After opening a pull request
<e.g. add the pull request link to the release tracker row>

### After a merge
none

### Before each promotion
none

### When closing a task or a story
none
