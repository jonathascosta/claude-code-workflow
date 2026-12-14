---
name: status
description: Say where everything stands and what is waiting for the user - tasks in flight and the stage of each, the user's open pull requests and their reviews, teammates' pull requests waiting for the user's review, deploys and approvals in progress, approvals the user still owes, and what to do next. Use at the start of a working day, after a break, or when the user asks what is pending, where things stand, what is needed from them, or for a summary of the day.
argument-hint: "[morning | now | day-summary]"
---

# Status

One short report that answers three questions: where is each piece of work, what is waiting for the user, and what happens next. Everything is read fresh from the board, the repository host and the pipelines; nothing is answered from memory of the conversation. Project specifics come from `.claude/project.md`.

This skill publishes nothing and changes nothing in the repository, the board or the pull requests. The only things it writes are local: the worklog, and the watcher it may start.

## 1. Collect

Run these in parallel where possible:

| What | Where from |
|---|---|
| The stage each task is in, and since when, including parked tasks and anything in `waiting_user` | `worklog.py open` |
| The user's stories and tasks in the current iteration, with state and board column | the board recipes |
| The user's open pull requests: review decision, who reviewed, unanswered comments, failing checks, mergeable | the repository host |
| News on those pull requests that was not yet acknowledged | `pr_watch.py <owner/repo> --once` |
| Teammates' pull requests where the user's review is requested, or where a reply to the user's comment is waiting | the repository host, and `post_review.py --status` for proposed comments not yet posted |
| Release runs in progress: stage, gate waiting for approval, since when | the pipelines, for each merged pull request whose task is not closed |
| Uncommitted work and unpushed commits on the current branch | `git status`; `git log origin/<branch>..` if the branch was pushed, otherwise `git log origin/<base>..` |
| Work put aside for another task | `git stash list` |
| Reminders the user asked to be given | the project memory |

If one source cannot be read (a login expired), say which, give the command to sign in again, and report the rest.

## 2. Report

In the user's language, short enough to read in a minute. In this order:

**Waiting for you** comes first, because it is what unblocks the rest. Each item: what it is, since when, and what happens when the user says yes. Include:
- commits, pushes and pull request publications that were shown and not yet approved (tasks in the `waiting_user` stage of the worklog carry a note saying what);
- pull requests that are approved and can be merged;
- review comments proposed and not yet posted;
- a teammate's pull request waiting for the user's review;
- decisions asked and not answered;
- approvals the user must request from someone else, with the message ready.

**In progress.** One line per task: the task, its stage, since when, and the next step. Group by story.

**Waiting on others.** Reviews, approvals and deploys: who or what, since when, counted in the reviewers' working hours for reviews.

**Next.** The one or two things worth doing now, in the order `CLAUDE.md` gives for work in flight (approvals owed by the user, reviewers' comments, release steps, teammates' pull requests, development, new work). If everything in flight is in a long wait, propose the next task or story. If the reviewers' cut-off is near and something is close to ready for review, say so first.

Then, only if relevant: failing checks and what they mean; anything that could not be read.

Leave out everything that is done and needs nothing.

## 3. Start what should be running

- If the watcher's single check reported news, treat it as the watcher would: a review goes to `pr-answer`, an approval to `release`. Acknowledge the news (`pr_watch.py <owner/repo> --ack`) once the user has been told and it is being handled.
- Then, if a pull request is waiting for review and the watching window in `project.md` is open, start `pr-watch`. Started before the news is acknowledged, it fires at once with the same news.
- Ask before anything else.

## Variants

- **Morning** (`morning`, or the first status of a working day): do the single watcher check first, since reviews may have arrived overnight, and record anything it found with its own time (`--at`) **before** restarting any stage; then restart the stage of the task being resumed (`worklog.py start`).
- **Day summary** (`day-summary`): what was finished today, what moved, what is blocked and on whom, in four or five plain lines suitable for a stand-up. No details of how; in the language for artifacts if it will be pasted for the team. If the day is over, park the tasks whose open stage is our own work (`worklog.py end`); leave waiting stages (`team_review`, `waiting_user`, `approval_*`, `waiting_merge`, `blocked`) running, because the people we wait on may act while we are away.
