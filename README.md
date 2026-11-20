# Claude Code workflow

*An independent project. It is not an official Anthropic project and is not endorsed by Anthropic.*

A ready-made `.claude/` folder for [Claude Code](https://claude.com/claude-code) that turns one way of working into repeatable skills: pick the next story from the board, develop, review your own change with two independent reviewers, open the pull request, answer the team's review, release through your environments, and close the work. Every step is timed, and nothing is committed, pushed or published without your approval.

![The working loop: story-start, develop, self-review, pr-open, pr-watch, pr-answer and release, in three timed phases, with the points where the assistant waits for approval](.claude/docs/workflow.svg)

## What you get

| | |
|---|---|
| **13 skills** | One per step of the loop (`story-start`, `self-review`, `pr-open`, `pr-watch`, `pr-answer`, `release`), two for reviewing teammates' pull requests (`pr-review`, `pr-recheck`), and five that support the rest (`status`, `worklog`, `message`, `story-write`, `smoke-test`). |
| **2 reviewer agents** | **Atlas** reviews a change knowing its goal and the decisions behind it. **Spock** reviews the same change knowing nothing, so its read is not anchored on the author's. Findings are ranked P0 to P4, and the loop repeats until a round is clean. |
| **4 scripts** | Post review comments as one review, list and resolve review threads and reply in them, watch your open pull requests, and record how long each stage takes. The two that publish to GitHub only show what they would do until you pass an explicit flag; the other two write nothing but local files outside your repository. |
| **Working rules** | `CLAUDE.md`, loaded into every session. The first rule is the golden rule below. |
| **One configuration file** | `project.md` holds everything specific to your project. The skills are generic and read it. |
| **Permission rules** | `settings.json` makes Claude Code itself ask for confirmation before commits, pushes, merges, pull request changes and pipeline runs, as a second barrier. |
| **An installer** | `install.py` copies the folder into a repository, or the skills and agents into your user folder. It lists what it would change before writing anything, and never overwrites your project's own `CLAUDE.md`, `project.md`, `settings.json` or `.claude/README.md`. |

## The golden rule

**Nothing is committed, pushed, or published on a pull request without your approval.** An approval covers the action that was shown to you and nothing else. Whatever is still waiting for you is repeated at the end of every update until you answer, and is recorded so that a later session can remind you.

## Quick start

1. **Copy the folder.** From a clone of this repository, run `python install.py project <path to your repository>` to see what it would copy, then again with `--apply`. If your repository already has its own `.claude/CLAUDE.md`, `project.md`, `settings.json` or `README.md`, the script leaves them alone and lists them, so you can merge them by hand; it also warns about a `CLAUDE.md` at the root of your repository, which Claude Code loads too. Copying `.claude/` yourself works as well.
2. **Describe your project.** Open `.claude/project.md` and replace every `<...>`: your components and how to run their tests, where your board is and what its states are called, your branch and pull request conventions, your environments, who approves each release gate, and the language you want Claude to talk to you in. Write `none` where something does not exist in your project.
3. **Check the requirements.** You need git, Python 3.9 or later available as `python` (on systems that only have `python3`, add an alias), the [GitHub CLI](https://cli.github.com/) (`gh`) signed in, and the command line of your board and deploy tools, signed in too. On Windows you also need Git Bash, which comes with Git for Windows: several commands in the skills are written for Bash.
4. **Start a new Claude Code session** in your repository. Skills and agents are loaded when a session starts.
5. **Check the permission rules once.** Ask Claude to do something harmless that the rules should catch, such as pushing a throwaway branch, and confirm that Claude Code asks you first. See [the notes on the rules](.claude/README.md#the-permission-rules).
6. **Run the loop.** Type `/story-start` to pick up your next story, or `/status` to see where everything stands.

The full description of every file is in [`.claude/README.md`](.claude/README.md).

## The loop, step by step

| Step | Skill | What happens | Where it stops for you |
|---|---|---|---|
| 1 | `/story-start` | Finds your next story on the board, proposes the tasks and the board changes, creates the branch, and presents an implementation plan. Writes no code. | The plan |
| 2 | (develop) | Code and unit tests. | |
| 3 | `/self-review` | Atlas and Spock review the change. Confirmed findings from P0 to P2 are fixed, and the review repeats until a round is clean. | Decisions that change scope |
| 4 | `/pr-open` | Shows the commit, pushes it, runs your project's checks, drafts the pull request from your template, opens it, moves the task on the board and drafts the announcement for your team. | The commit; the pull request |
| 5 | `/pr-watch` | Checks your open pull requests every 15 minutes, inside the watching window you set, and tells you as soon as someone reviews. | |
| 6 | `/pr-answer` | Decides, for each comment, between fixing, only replying, and leaving it for another story. Fixes, reviews the fix, and drafts every reply. | The plan; the commit and the replies |
| 7 | `/release` | Merges, confirms the deploy started, drafts each approval request, follows each environment's deploy, tests there, promotes, and closes the task and the story. | The merge; any run started by hand |

You do not have to call each skill. When a step ends, Claude goes on to the next one by itself and stops only where the table says it stops for you. When a wait is going to be long (a review requested after your team's working hours, a release waiting for its approver, a slow deploy), it tells you how long and proposes the next story, with its plan, so the time is not lost.

`/status` tells you at any time what is in progress, what is waiting on other people, and what is waiting for you. `/worklog` reports how long each task and each story spent in development, review and deployment.

## Adapting it

- **Another board.** The skills ask for seven operations (find the next story, create a task, move it, and so on). [`reference/board-operations.md`](.claude/reference/board-operations.md) lists them; [`reference/board-azure-devops.md`](.claude/reference/board-azure-devops.md) implements them for Azure DevOps Boards. For Jira, Backlog or an in-house tool, write the same operations in a new file and point `project.md` at it. A board with no API works in manual mode: Claude tells you what to change and waits.
- **Another deploy tool.** The same idea, with six operations: [`reference/pipeline-operations.md`](.claude/reference/pipeline-operations.md), implemented for Azure Pipelines in [`reference/pipelines-azure-devops.md`](.claude/reference/pipelines-azure-devops.md).
- **Steps only your project has.** `project.md` has a section for extra steps at each moment of the loop, such as reserving a release number before a commit or deploying to a development environment before the pull request. The skills run whatever is listed there.
- **For you only, in every repository.** If you cannot commit a `.claude/` folder to a shared repository, `python install.py user` puts the skills, the agents and the recipes in `~/.claude/` instead. Three things are not installed at that level. **The permission rules**: merge the `permissions` and `attribution` parts of `.claude/settings.json` into `~/.claude/settings.json`, or into a repository's `.claude/settings.local.json`; until you do, Claude Code does not ask before a push, a merge or a `--post`. **A `.claude/project.md` in each repository**, which you can keep out of git with a line in `.git/info/exclude`; point its recipe paths at `~/.claude/reference/`. **The rules of `CLAUDE.md`**, next to it or merged into `~/.claude/CLAUDE.md`. Run the same command again after pulling a new version: it shows what changed and keeps a copy of every file it replaces.
- **Your language.** Set the chat language in `project.md`, for example Portuguese (Brazil). Everything Claude writes into the repository or for other people stays in the language you set for artifacts, English by default.

## Limits

- **GitHub.com only, for pull requests.** The pull request skills and three of the scripts work through `gh`. The board and the deploy tool are replaceable; the repository host is not, yet.
- **Not everything has been run end to end.** Reviewing teammates' pull requests (`pr-review`, `pr-recheck`) and the timing reports have been used for real. The rest of the loop has been reviewed and its scripts tested in dry run, but treat your first story with it as a trial and read what Claude proposes before approving.
- **The permission rules depend on your Claude Code version.** They match the text of commands and should be checked once after copying (step 5 above).
- **The Azure DevOps recipes that write to the board** come from commands that worked on one project and are marked as untested in the file.

## Licence

[MIT](LICENSE). Use it, change it and share it freely, in commercial projects or not.
