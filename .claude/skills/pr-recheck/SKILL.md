---
name: pr-recheck
description: Check an author's answers to a pull request review - read the replies and the new commits, verify each review thread against the code, rerun the tests, look for new defects in what changed, say whether the pull request can be approved, and resolve the verified threads after the user's ok. Use when the user says the author replied, fixed or addressed the comments, or asks to review a pull request again.
argument-hint: <PR URL>
---

# PR recheck

Second and later rounds on the pull request in `$ARGUMENTS`: the author answered a review, and the user wants to know what is really fixed and whether they can approve. For a PR nobody has reviewed yet, use `pr-review`.

## Rules that hold for the whole recheck

- **Read-only on the repository.** Never check out the PR, switch branches, stash, reset or pull. Read with `git show <ref>:<path>`; run code only on a `git archive` copy in the scratchpad.
- **Nothing reaches GitHub without an explicit ok** in this conversation: no reply, no new comment, no resolved thread, no approval. Each of those is a separate ok. "Resolve them" is not "approve".
- **A reply is a claim, not evidence.** "Fixed", "done" and "addressed" are checked against the code at the head, every time.
- Talk to the user in their language; everything written for GitHub is in the language `project.md` sets for artifacts, English unless it says otherwise.
- Run `gh` through the Bash tool, not PowerShell.
- A thread is named `<PR>-t<n>` (for example `123-t4`), a proposed comment `<PR>-<id>` (for example `123-2`). Never show a bare number when more than one PR is in play.

## 1. Gather

With `R=<owner>/<repo>`, `N=<number>`, and the review file `F=~/.claude/pr-reviews/<owner>__<repo>/pr<N>.json` if a first round was done with `pr-review`:

```bash
gh pr view $N -R $R --json state,mergedAt,reviewDecision,headRefOid,commits,reviews,statusCheckRollup
python .claude/skills/pr-recheck/scripts/threads.py list <pr-url>          # every thread, with its name and state
python .claude/skills/pr-recheck/scripts/threads.py list <pr-url> --open   # only the unresolved ones
gh api repos/$R/issues/$N/comments --paginate     # replies posted outside the threads
git fetch origin <base> +pull/$N/head:refs/remotes/origin/pr-$N-r<round>
```

Stop early and tell the user when the PR is already merged or closed, or when nothing changed since the last round (same head, no new replies).

Work out what changed since the head that was reviewed (`head` in the review file, or the commit of the previous review):

- If the old head is still reachable locally, `git diff <old head> <new head>` is the incremental change.
- If the branch was rebased or squashed and the old head is gone, there is no incremental diff: say so, and treat the whole PR as changed.

## 2. Verify each thread

Scope: every thread the user started, plus other reviewers' threads the author claims to have fixed (the user usually wants to know whether the PR as a whole is ready). For each one, open the code at the new head and give a verdict:

| Verdict | Meaning |
|---|---|
| resolved | The code at the head does what the thread asked, or the author's reason for not changing is sound. |
| partly | Something was done but the failure scenario in the thread can still happen. Say what is left. |
| not resolved | No change, or the change does not touch the problem. |
| answered | A question that needed no code change, and the answer holds up. |

Cite the `path:line` at the head that shows it. Check the fix itself for side effects: a fix in one place often moves the problem (for example, the fix is made in one component and the component that reads its output still has the old rule).

Rerun the tests on a fresh `git archive` copy of the new head and report the numbers. If a test was added for the fix, read it: say when it only checks the text of the code rather than its behaviour.

## 3. Look at what else changed

New commits can bring new defects. Review the incremental diff:

- small (roughly under 150 changed lines): read it yourself;
- larger, or the whole PR was rewritten: launch `atlas` and `spock` as in `pr-review`, giving Atlas the full list of existing threads and replies so it does not repeat them and can give a verdict per thread, and giving Spock only the location of the diff.

Verify every finding against the code before showing it, challenge it as `pr-review` step 3 describes (trigger today, already stated, already prevented, worth a change), drop what someone already raised, and check that each line is inside the diff. New findings go into the review file with the same fields as in `pr-review` (`reviewer_severity`, `found_by`, and `kept_out` for those left out).

## 4. Report to the user

1. The verdict first: can the user approve, and if not, what is in the way.
2. One table per PR: thread name, who opened it, the severity of the point it raised (P0 to P4, the `pr-review` scale; from the review file when it is there), verdict, the evidence in a few words. Keep cells short.
3. New findings, if any, as proposed comments in code fences, in the same style as `pr-review` (short, humble questions in English, exact `path:line`), each named with its severity (`123-5 [P3]`) and marked reproduced or reasoned. A new finding left out of the comments is still listed with its severity. Append them to the review file with the next ids, status `proposed`. Proposed comments from an earlier round that were never posted stay in the file: before setting the file's `head` to the new head, open each one's line in the new head and correct its line number, or mark it `dropped` if the code it was about is gone. Only then update `head`. Say which are still pending; they are never posted without being named.
4. Checks that are failing, and whether the cause is visible from the diff.
5. What you could not verify (code that was not run, a deployed dashboard that was not opened).
6. What you can do next, each needing its own ok: resolve the verified threads, post the new comments, approve.

## 5. Act, only after the ok

**Resolve threads.** Only threads with verdict `resolved` or `answered`. By default only the ones the user started: the script refuses the others unless `--others` is given, which is used only when the user asks for another reviewer's threads explicitly. A `partly` thread stays open.

```bash
python .claude/skills/pr-recheck/scripts/threads.py resolve <pr-url> t3,t7 --count <n>           # dry run
python .claude/skills/pr-recheck/scripts/threads.py resolve <pr-url> t3,t7 --count <n> --apply
```

`<n>` is the number of threads that `list` printed when the verdicts were given. The script refuses if the pull request now has a different number of threads, because the names may no longer point at the same threads; list them again in that case.

**Post new comments.** With the `pr-review` script and the review file:

```bash
python .claude/skills/pr-review/scripts/post_review.py "$F" --only 3            # dry run first
python .claude/skills/pr-review/scripts/post_review.py "$F" --only 3 --post
```

**Approve.** Only when the user says to approve that PR, in those words: `gh pr review $N -R $R --approve`. Never as a side effect of "post" or "resolve".

Afterwards, tell the user exactly what was done, by name, and what stays open.
