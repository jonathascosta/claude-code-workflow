---
name: pr-watch
description: Watch the user's own open pull requests in the background and report as soon as a teammate reviews, comments or approves, a check fails, or one is merged. Use right after opening a pull request, when resuming work on a working day with pull requests waiting for review, or when the user asks to watch or monitor the pull requests.
argument-hint: "[start | check | stop]"
---

# Watch our pull requests

Waiting for a review costs nothing if the answer is noticed at once, and a lot if it is noticed two hours later. This skill keeps a background check on every open pull request the user authored and wakes the session when someone else does something.

The hours come from `.claude/project.md` ("Communication": the reviewers' working hours, the review cut-off and the watching window, all in the user's local time). If they are missing, ask.

## Start

```bash
python .claude/skills/pr-watch/scripts/pr_watch.py <owner/repo> --interval 15 --hours <watching window>
```

Run it with the Bash tool's background mode. It checks every 15 minutes and exits when there is news, when no pull request is left, when the watching window closes, or when it cannot read the pull requests (an expired login, for example: sign in again and restart it). Its exit is the signal: do not poll it and do not sleep waiting for it.

A pull request seen for the first time with reviews or comments already on it reports them as news, so a pull request opened outside the window does not lose its first review.

Only one watcher per repository. Before starting, check whether one is already running in this session.

Start it:
- at the end of `pr-open`;
- after `pr-answer` posts replies;
- when work resumes on a working day and a pull request is waiting for review (`status` checks this).

## When it reports news

Read the lines it printed, then act on each kind:

| News | What to do |
|---|---|
| A review with comments, or new comments | Record the time in the worklog (`start <task id> fixes --at <the ISO time at the end of the news line>`), tell the user, and start `pr-answer`: analyse and draft at once; fix and publish only with approval. |
| Approved by everyone required, nothing blocking | Record `waiting_merge`, tell the user, and start `release`: it checks that nothing blocks the merge and asks the merge question. |
| A check started failing | Read the failure, say whether it comes from our change or from the platform, and what to do. |
| Merged by someone else (the line says MERGED) | Tell the user, and continue from step 2 of `release` (the part for a pull request that was already merged). |
| Closed without merging, by anyone (the line says CLOSED) | Tell the user and ask what they want to do. Do not propose deleting the branch or moving the task on the board: the work was not merged. |
| "For your information": merged by you | The user merged it themselves, in the browser. The steps after a merge are waiting: continue from step 2 of `release` (the part for a pull request that was already merged). This line needs no acknowledgement; it is printed once, or on each run while other news is still unacknowledged. If it says CLOSED, treat it as the row above. |

**News is repeated until it is acknowledged.** The watcher does not move its baseline when it prints news, so a report nobody read comes back on the next run. As soon as the user has been told and the news is being handled, acknowledge it: `pr_watch.py <owner/repo> --ack`. Acknowledge early, not at the end of the fix: the acknowledgement covers exactly what was printed, so anything that arrives afterwards is still reported. Then start the watcher again, if any pull request is still open and the window is still open. Starting it without acknowledging makes it fire at once with the same news.

A change made by the user themselves (their own comment, their own push) is not news and does not stop the watcher.

## Working hours

The reviewers work fixed hours, and after their day ends nothing will be reviewed until the next working day.

- **Review cut-off.** A pull request, or a reply that needs a new review, sent after the cut-off in `project.md` will probably not come back the same day with time to fix it. When the cut-off is near, say so, and say what would have to be skipped to make it. After it, say plainly that the review is expected on the next working day; do not rush a change to beat the clock. A pull request waiting overnight is a long wait: propose the next piece of work (`story-start`, as far as its plan).
- **Watching window.** The watcher does not run outside its window or on weekends. When it stops at the end of the window, tell the user what is still waiting and that watching resumes on the next working day.
- **Next working day.** A background watcher does not survive the session. When work resumes, do one check first (`--once`): it compares with the last acknowledged baseline, so reviews that arrived overnight, and news printed yesterday that nobody acknowledged, are reported even though nothing was running.

```bash
python .claude/skills/pr-watch/scripts/pr_watch.py <owner/repo> --once
```

## Stop

Stop the background command when the user asks, or when the last pull request is merged. Never leave it running after the watching window.
