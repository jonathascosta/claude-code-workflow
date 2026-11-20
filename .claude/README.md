# `.claude` project template

![The working loop: story-start, develop, self-review, pr-open, pr-watch, pr-answer and release, in three timed phases, with the points where the assistant waits for approval](docs/workflow.svg)

A starting `.claude/` folder for a new repository. It holds the parts of the Claude Code setup that proved reusable across projects: the working rules, a project configuration file, two review agents and the workflow skills. Nothing in it is specific to a client or a codebase: everything specific goes in `project.md`.

## How to use it

1. Copy the `.claude/` folder to the root of the new repository, by hand or with `python install.py project <repository>` from the root of this template (dry run first, then `--apply`).
2. Fill in `.claude/project.md`: board, repository conventions, pull request rules, environments, approvers and any extra steps this client needs. Set there the language Claude talks to you in and the language of everything it writes for others.
3. Commit the folder, so everyone working in the repo gets the same agents, skills and rules.
4. Start a new Claude Code session in the repo. The agents and the skills are picked up at session start.

Requirements on the machine: git, the GitHub CLI (`gh`) signed in with access to the repo, Python 3.9 or later, and the command line of the project's board and deploy tools (for Azure DevOps, the Azure CLI with the `azure-devops` extension).

The pull request skills and the three scripts that talk to the repository host (`post_review.py`, `threads.py`, `pr_watch.py`) work with GitHub.com through `gh`. The board and the deploy tool are replaceable (see the two `*-operations.md` files); the repository host is not, yet.

## What is in the folder

| Path | What it is | When it is used |
|---|---|---|
| `CLAUDE.md` | Working rules loaded into every session. The golden rule comes first: nothing is committed, pushed or published on a pull request without the user's approval, and pending approvals are repeated until answered. | Always |
| `project.md` | The project configuration the skills read: components and test commands, board location and the exact state and column names, branch and pull request conventions, environments, who approves each gate, and the extra steps this client needs at each moment of the workflow. | Read by every workflow skill |
| `docs/workflow.svg` | The diagram above: the loop, its three timed phases and the approval points. | Documentation |
| `reference/board-operations.md` | The seven operations the skills need from any work-tracking tool, the ways a tool can be reached (command line, REST, connector, browser, manual) and how to write the recipes for a new one. | Adding a board other than Azure DevOps |
| `reference/board-azure-devops.md` | The recipes for Azure DevOps Boards: current iteration, the user's stories in board order, create a task under a story, change a state, move a task to a board column. | Read by the skills that touch the board |
| `reference/pipeline-operations.md` | The six operations the skills need from any deploy tool (list runs, start one, stages and gates, watch, read a failure, cancel) and how to write the recipes for a new one. | Adding a deploy tool other than Azure Pipelines |
| `reference/pipelines-azure-devops.md` | The recipes for Azure Pipelines. | Read by `release` and `pr-open` |
| `skills/story-start/SKILL.md` | Starts the next story, invoked as `/story-start`: reports what is still in flight, finds the first open story assigned to the user, in board order, that still has work for them, proposes the tasks and board changes, and after the ok creates them, creates the branch and presents the implementation plan. | Picking up new work |
| `agents/atlas.md` | **Atlas**, the reviewer with context. It is given the goal of a change, the decisions taken and what was tested, and checks the change against them and against the rest of the system. | Launched by `self-review`, `pr-review` and `pr-recheck`, or by name ("ask Atlas to review this") |
| `agents/spock.md` | **Spock**, the reviewer without context. It is given only where the diff is, so its read is not anchored on the author's reasoning. | Same |
| `skills/pr-review/SKILL.md` | The pull request review flow, invoked as `/pr-review <PR URL>`. | Reviewing someone else's PR |
| `skills/pr-review/scripts/post_review.py` | Posts the approved comments as one GitHub review, after checking each line against the diff. | Called by the skill |
| `skills/pr-recheck/SKILL.md` | The second round, invoked as `/pr-recheck <PR URL>`: verifies each review thread against the author's new code, reruns the tests, looks for new defects in what changed and says whether the PR can be approved. | The author says the comments were addressed |
| `skills/pr-recheck/scripts/threads.py` | Lists a pull request's review threads by name (`<PR>-t<n>`), resolves the verified ones, and posts replies in them from a file. Dry run unless `--apply` is given. | Called by `pr-recheck` and `pr-answer` |
| `skills/self-review/SKILL.md` | The two-reviewer loop on your own change, invoked as `/self-review`: Atlas and Spock review the branch or working tree, confirmed findings are ranked P0 to P4, P0 to P2 are always fixed, and the loop repeats until a round is clean on the final diff. It never commits. | Before a commit or a pull request |
| `skills/pr-open/SKILL.md` | From a reviewed change to an open pull request, invoked as `/pr-open`: runs the project's steps that come first, shows the commit and waits for approval, pushes, shows the pull request draft and waits for approval, opens it with labels and reviewers, moves the task on the board and drafts the announcement. | The work is ready for review |
| `skills/pr-watch/` | Background check of your own open pull requests every 15 minutes (`pr_watch.py`): it exits, waking the session, when a teammate reviews, comments or approves, a check fails or one is merged. It runs only inside the watching window of `project.md`, and warns when a review request would miss the reviewers' cut-off. | After opening a pull request; each working day |
| `skills/pr-answer/SKILL.md` | Reviewers' comments on your own pull request, invoked as `/pr-answer <PR URL>`: decides per comment between fix, reply only and another story, shows the plan and waits, fixes and reviews again, shows the commit and every reply and waits, then pushes and posts. | A teammate reviewed your pull request |
| `skills/release/SKILL.md` | From an approved pull request to a closed task, invoked as `/release <PR URL>`: merge after your ok, branch and board, confirm the deploy started, draft each approval request, follow each environment's deploy, test, promote, close the task and the story. | A pull request is approved |
| `skills/worklog/` | Timing of every stage of a task (`worklog.py`): development, self-review, checks before the pull request, team review, fixes, waiting to merge, approvals, deploys and tests. The other skills record each change of stage; `report` prints the tables, with the team's review also counted inside the reviewers' hours only. | Throughout; report on request |
| `skills/status/SKILL.md` | Where everything stands, invoked as `/status`: what is waiting for you first, then each task and its stage, what is waiting on others, and what to do next. Variants for the morning and for a day summary. It publishes nothing; it only records times and may start the watcher. | Start of the day, after a break |
| `skills/message/SKILL.md` | A short, plain-text message for a teammate, a manager or a client, ready to paste: announcements, approval requests, questions, answers. | Any time something must be said to someone |
| `skills/story-write/SKILL.md` | The text of a story or task: short title, description a reader with no context can follow, checkable acceptance criteria, demo evidence. Creates nothing on the board without your ok. | Writing or refining backlog items |
| `skills/smoke-test/SKILL.md` | Tests in a deployed environment, reported as a table of case, expected, result, pass and time. | After every deploy |
| `settings.json` | Permission rules that make Claude Code itself ask for confirmation before a commit, push, merge, pull request change, pipeline run or cancel, and before the two scripts publish. Also removes the assistant's attribution from commits and pull requests. | Always; a second barrier behind the golden rule |

### The review flow in short

1. Read the PR and every comment already on it.
2. Run Atlas and Spock in parallel (small PRs are reviewed directly).
3. Check each finding against the real code and drop anything already raised by someone else.
4. Show the proposed comments, each named `<PR number>-<id>` (for example `123-2`), and save them to a review file.
5. Post only the comments the user approves, as a single review.

Both agents are read-only by instruction: they never check out a branch, never modify the working tree and never post anywhere. When reviewing someone else's branch they run code only on a copy exported with `git archive`; when reviewing your own working tree they may run the tests in place, or on a plain copy.

### Review files

Each PR under review has one file, outside the repository, so it is never committed and survives the session:

```
~/.claude/pr-reviews/<owner>__<repo>/pr<number>.json
```

It holds the proposed comments with permanent ids and a status (`proposed`, `posted`, `dropped`). This is what keeps the numbers of several simultaneous reviews from mixing. The script reads the PR from the file, refuses ids that were already posted, and refuses to post when the PR received new commits since the review.

```bash
python .claude/skills/pr-review/scripts/post_review.py --status                    # open reviews and pending ids
python .claude/skills/pr-review/scripts/post_review.py <file> --only 1,2,4         # dry run
python .claude/skills/pr-review/scripts/post_review.py <file> --only 1,2,4 --post  # send
```

## What does not belong here

- **Project memory.** The state of one project (what is in progress, decisions taken) lives in Claude's per-project memory. Its stable facts live in that repository's filled-in `project.md`, never in the template copy.
- **Personal settings.** Model choice, browser permissions and similar stay in `~/.claude/settings.json`.
- **Secrets.** No tokens, passwords or keys, anywhere. The filled-in `project.md` of a real project does name its organisation, repository and reviewers; the template copy never does.

## Project copy and personal copy

The same agents and skills can also live at user level (`~/.claude/agents`, `~/.claude/skills`, with the recipes in `~/.claude/reference`), where they work in every repository without being committed. `python install.py user`, from the root of this template, installs them there. The only intended difference is the paths inside `SKILL.md` (`.claude/skills/...` and `.claude/agents/...` here, `~/.claude/...` at user level), which the script rewrites. The permission rules of `settings.json` are not installed at user level: merge them by hand, as the main README says. When both copies exist, change the template and install again, so they stay identical.

## The workflow the skills follow

1. **Start** (`story-start`): next story on the board, tasks, board moves, branch, implementation plan.
2. **Develop**: code and unit tests.
3. **Review your own change** (`self-review`): Atlas and Spock until a round is clean.
4. **Commit and open the pull request** (`pr-open`): the project's steps first, then show the commit and wait for approval, show the pull request and wait for approval, open it, move the board, draft the announcement.
5. **Wait for the review** (`pr-watch`): a background check every 15 minutes inside the watching window set in `project.md`.
6. **Answer the reviewers** (`pr-answer`): show the planned fix, fix, review again, show the replies, wait for approval.
7. **Merge and release** (`release`): merge, board, deploy through the environments with their approvals, test, close the task and the story.

Every change of stage is timed (`worklog`).

The steps chain by themselves: `CLAUDE.md` ("Keeping the loop moving") tells Claude to go on to the next step when one ends, stopping only at the approval points, and to propose the next story when a wait will be longer than the threshold set in `project.md`.

Reviewing teammates' pull requests (`pr-review`, `pr-recheck`) runs alongside.

## The permission rules

`settings.json` lists commands under `permissions.ask`. For those, Claude Code shows a confirmation prompt whatever the conversation said, so the golden rule does not depend only on the assistant following it. Every rule is written twice, once for the Bash tool and once for the PowerShell tool.

What they cover: commits and the other commands that create one (merge, rebase, cherry-pick, revert, pull), pushes, the git commands that discard work (`reset --hard`, `clean`, `restore`, `checkout -- <path>` with or without a commit before the `--`, `checkout .` and `checkout <commit> .`, `checkout -f` / `--force`, `switch --discard-changes` / `-f` / `--force`, deleting a branch, dropping a stash), each also in its `git -C <dir>` and `git -c <setting>` forms, every `gh pr` command that changes a pull request, labels, workflow runs and cancellations, `gh api` calls that name a write method or send a body, GraphQL mutations, the two scripts when called with `--post` or `--apply`, and Azure Pipelines runs and cancellations.

Limits to know:

- **The rules match the text of the command, and they have not been tested in a real session yet.** After copying the template, check them once: ask Claude to push a throwaway branch (`git push`), and to run `post_review.py` on a review file first in dry run and then with `--only 1 --post`, and confirm that Claude Code asks you before the push and before the `--post`, and not before the dry run. Answer no to the prompts if you do not want the action to happen. If a rule does not fire, the wildcard syntax of your Claude Code version differs: adjust the pattern.
- **A `gh api` write made with the short `-f` or `-F` flags and no method is not caught**, because the same flags are used by read-only GraphQL queries and a rule on them would prompt constantly. This is why replies to review threads go through `threads.py reply --apply`, which is covered, and are never posted with a hand-written `gh api` call.
- **A command hidden inside another** (a script that pushes, a shell alias) is not caught.
- **Some git commands that discard work look like harmless ones**: `git checkout <path>` and `git checkout <commit> <path>` (other than `.`) read like switching branches, and `git switch -C`, `git checkout -B` and `git branch -f` are not listed. They are not caught.

In all those cases the golden rule in `CLAUDE.md` still applies; the rules are the second barrier, not the first.

The list also covers Azure DevOps: starting and cancelling pipeline runs, creating and updating work items, and `az rest` / `az devops invoke` calls that write. Remove those lines if the project does not use Azure DevOps, and add the write commands of the board and deploy tools it does use.

The patterns are matched as text, in the spellings people normally type (`--method POST` and `--method post`, `-X PATCH`, and so on). An unusual spelling can slip through.

## Not built yet

Everything planned so far is in the folder. Candidates seen in past work, not built: updating a shared integration branch, preparing release configuration, triaging a failed pipeline, measuring cost or latency with sources.
