---
name: pr-review
description: Review a GitHub pull request end to end - read what others already commented, run the Atlas (with context) and Spock (without context) reviewers, verify their findings against the diff, propose short review comments, and post them as one review only after the user's ok. Use when the user gives a pull request URL or number and asks to review it.
argument-hint: <PR URL or number> [extra context]
---

# PR review

Review the pull request in `$ARGUMENTS`. The user is a reviewer of someone else's change, on the same team as the author.

## Rules that hold for the whole review

- **Read-only.** Never check out the PR, switch branches, stash, reset or pull. Read the PR's files with `git show <ref>:<path>`. To run code, export a copy with `git archive` into the scratchpad and run it there.
- **Nothing reaches GitHub without an explicit ok** for this PR, in this conversation. An ok to post the comments is not an ok to approve or to request changes.
- **Never repeat a point someone already raised**, even if worded differently.
- Talk to the user in their language. Everything written for GitHub is in the language `project.md` sets for artifacts, English unless it says otherwise.
- Run `gh` through the Bash tool, not PowerShell (PowerShell breaks `--jq` quoting). Files written by Windows Python have CRLF: pipe lists through `tr -d '\r'` before using them in a shell loop.
- Project context (what the system is, how to run its tests, team conventions) comes from `.claude/project.md`, the project's memory and CLAUDE.md, not from this skill.
- The repository host is assumed to be GitHub.com, through the `gh` CLI.

## Several reviews at once

Each PR has its own **review file**, and it is the only source of truth for that PR's comment numbers:

```
~/.claude/pr-reviews/<owner>__<repo>/pr<number>.json
```

- A comment is always named `<PR number>-<id>`, for example `123-2`. Show it that way to the user every time, never as a bare "2". If two open reviews share a PR number in different repos, add the repo's short name: `web#4-2`.
- An id is permanent inside its file. It is never renumbered or reused: a dropped comment keeps its number, and a second round of review on the same PR continues the numbering.
- When the user gives bare numbers ("post 1, 2 and 4") and more than one review has proposed comments, ask which PR. Never guess from the order of the conversation. `post_review.py --status` lists the open reviews and their pending ids.
- Read the ids from the file, not from memory of the conversation; the conversation may have been summarized since.
- The file lives outside the scratchpad on purpose, so it survives the session and can be used from another chat. Diffs, probes and other throwaway files stay in the scratchpad, in a folder per PR (`<scratchpad>/<repo>-pr<number>/`), with reviewer probe folders named per PR as well.

## 1. Gather

Work in `<scratchpad>/<repo>-pr<number>/`. With `R=<owner>/<repo>` and `N=<number>`:

```bash
gh pr view $N -R $R --json title,author,body,baseRefName,headRefName,headRefOid,additions,deletions,changedFiles,reviewDecision,files,statusCheckRollup
gh api repos/$R/pulls/$N/comments --paginate --jq '.[]|"\(.id) re:\(.in_reply_to_id) \(.user.login) \(.path):\(.line) \(.body|gsub("\n";" "))"'
gh api repos/$R/pulls/$N/reviews --paginate --jq '.[]|"\(.user.login) \(.state) \(.body|gsub("\n";" "))"'
gh api repos/$R/issues/$N/comments --paginate --jq '.[]|"\(.user.login) \(.body|gsub("\n";" "))"'
```

If the current directory is a clone of that repo (`git remote get-url origin`), fetch without touching the working tree and save the diff:

```bash
git fetch origin <base> +pull/$N/head:refs/remotes/origin/pr-$N      # the + lets it follow a force-push
mkdir -p <scratchpad>/<repo>-pr$N
git diff origin/<base>...origin/pr-$N > <scratchpad>/<repo>-pr$N/diff
```

Otherwise use `gh pr diff $N -R $R` and read files through `gh api repos/$R/contents/<path>?ref=<head sha>`.

Keep the list of points already raised by others; it is used in steps 2 and 4.

## 2. Review

**Small change** (roughly under 150 changed lines, or documentation only): review it yourself, reading the surrounding code.

**Anything larger:** launch `atlas` and `spock` in parallel, in the background, in one message. Keep the asymmetry between them:

- **Atlas** gets: where the diff is, the goal of the change (from the PR description), the decisions and evidence the author states, what you know about the system from the project memory, the points other reviewers already raised (to skip), the specific risks you want checked, and the repo conventions.
- **Spock** gets only: where the diff is. No goal, no description, no claims.
- **Both** get: the read-only rule, how to run code on a `git archive` copy (and the project's test command, if known), their own probe folder (`<scratchpad>/probes/atlas<N>` and `<scratchpad>/probes/spock<N>`; create and delete files only there), "do not post anything to GitHub", and the report format: findings by severity, each with the path, the line number in the PR head version, a concrete failure scenario, and whether it was reproduced or only reasoned.

If `atlas`/`spock` are not registered as agent types in the session, launch `general-purpose` agents with the body of `.claude/agents/atlas.md` / `spock.md` inlined.

While they run, do not duplicate their read. Tell the user the review is running and what the PR is about. Never predict their results.

## 3. Verify and consolidate

The reviewers' reports are leads, not conclusions. For each finding:

1. Open the cited line in the head version (`git show origin/pr-$N:<path> | sed -n '<a>,<b>p'`) and confirm the code says what the finding claims. Correct the line number if it is off.
2. Reproduce it when that is cheap (a probe on the archive copy, a unit test). Mark what stays "plausible".
3. Drop it if someone already raised it; tell the user "already raised by X" instead.
4. Drop style nits and anything without a concrete failure scenario.
5. Challenge it before it reaches the user. The reviewers' severity is a proposal; you set the final one. For each finding:
   - **Does the trigger hold today?** Check it when a query, a grep or a look at the configuration is cheap. If it stays unchecked, the finding is at most P3, and the report says what would raise it.
   - **Did the author already state it**, as a known limitation or a decision, in the description or a comment? Then drop it, or keep only what is worse than stated.
   - **Does something already prevent it** (an atomic statement, a validation upstream, a constraint)? Then drop it.
   - **Would the author reasonably change the code because of it?** If not, keep it out of the comments, in the report only.

   When the final severity differs from the reviewers', show both (`P2 → P3`) with the reason in a few words.
6. Check that the line can carry a comment: it must be inside a diff hunk (`git diff origin/<base>...origin/pr-$N -- <path> | grep '^@@'`). If it is not, anchor on the nearest changed line about the same thing, name the real `path:line` in the text, and tell the user it was moved.

Note where Atlas and Spock agree: a finding both reached independently is stronger.

Give every confirmed finding a severity, on the same scale as `self-review`:

| Severity | Meaning |
|---|---|
| P0 | Data loss, a security hole, or the change cannot be deployed |
| P1 | Wrong result or a crash in a case that will happen with today's data, users or environments |
| P2 | Wrong result or a crash in a case that can realistically happen, or a broken contract for an existing caller |
| P3 | A real weakness with low impact or an unlikely trigger: an edge case, a missing test, a misleading name or comment |
| P4 | Polish |

## 4. Report to the user

Every finding and every proposed comment shown to the user carries its severity and whether it was reproduced or only reasoned, so the user can decide what to post without asking. This holds for points left out of the comments too.

In this order:

1. The verdict in one or two sentences: can it be approved as is, and what is the most serious point (with its severity).
2. The findings worth a comment, most serious first: severity, what goes wrong, in which situation, and how sure you are (reproduced or reasoned).
3. The proposed comments, each under its name and severity (`123-1 [P2]`, `123-2 [P4]`, ...) with the `path:line`, and each in its own code fence so it can be copied raw. Style: English, short, a humble question rather than a verdict ("Question: could X happen when Y? ..."), with the exact `path:line`, and a suggested fix in one line when there is one. No ticket numbers, no people's names beyond the thread itself.
4. Points kept out of the comments, each with its severity; what was checked and found sound, briefly; and points left out because someone already raised them.
5. Offer to post the comments, naming the PR. Wait for the answer.

**Before showing the report, write the review file** (`~/.claude/pr-reviews/<owner>__<repo>/pr<N>.json`) with exactly the comments shown, in the same order, so the numbers on screen and in the file are the same thing:

```json
{
  "pr_url": "https://github.com/<owner>/<repo>/pull/<N>",
  "head": "<head sha reviewed>",
  "comments": [
    {"id": 1, "severity": "P2", "reviewer_severity": "P1", "found_by": ["atlas", "spock"], "path": "src/module/file.py", "line": 42, "body": "Question: ...", "status": "proposed"}
  ],
  "kept_out": [
    {"severity": "P4", "reviewer_severity": "P3", "found_by": ["spock"], "summary": "one line", "reason": "trigger not checked"}
  ]
}
```

`severity` is the final one; `reviewer_severity` is the highest a reviewer gave (or the same, when you agree); `found_by` says who found it (`atlas`, `spock`, `self`). `kept_out` records the findings shown to the user but left out of the comments, and why. These fields measure the reviewers' calibration over time: keep them up to date, including when the user changes a severity or drops a comment (add `"note"` with the reason in a few words).

If the file already exists (an earlier round on the same PR), keep its comments and append the new ones with the next ids. If the user edits a comment's wording, change the body in the file; if they reject one, set its status to `dropped`.

Usually three to five comments is the right size. Keep minor points in the report to the user and out of GitHub unless the user asks for them.

## 5. Post, only after the ok

From the Bash tool, with `F=~/.claude/pr-reviews/<owner>__<repo>/pr<N>.json`:

```bash
python .claude/skills/pr-review/scripts/post_review.py "$F" --only 1,2,4          # dry run
python .claude/skills/pr-review/scripts/post_review.py "$F" --only 1,2,4 --post   # send
python .claude/skills/pr-review/scripts/post_review.py --status                   # open reviews, pending ids
```

A dry run without `--only` shows every comment still `proposed`. With `--post`, the script requires `--only`, or `--all` to send every proposed comment, so a comment left over from an earlier round is never sent by accident. The script reads the PR from the file, so one PR's comments cannot be sent to another. It refuses to post when an id does not exist or was already posted or dropped, when the PR head moved since the review (re-check the lines first), or when a line is outside the diff. It sends the chosen comments as one review with event `COMMENT`, so the author gets a single notification, and then marks them `posted` in the file with the review link.

Run the dry run first; post only the comments the user approved, for the PR they named.

Afterwards, tell the user what was posted (by name) and give the review link.

## When the author answers

When the user says the author replied or fixed the points, or asks to review the PR again, use the `pr-recheck` skill: it verifies each thread against the new code, reruns the tests, looks for new defects in what changed, and resolves the verified threads after the user's ok. Do not reply in the threads unless asked.
