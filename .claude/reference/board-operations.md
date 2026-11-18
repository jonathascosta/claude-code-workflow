# Board operations: what the skills need from any work-tracking tool

The workflow skills never name a tool. They ask for the seven operations below and for the "moments" table in `project.md`. A recipes file says how each operation is done on one tool. `board-azure-devops.md` is the recipes file for Azure DevOps Boards; for any other tool (Jira, Backlog, an in-house system), copy the headings of this file into a new `board-<tool>.md`, fill in each operation, and point `project.md` at it.

## The seven operations

| # | Operation | Input | Output the skill needs |
|---|---|---|---|
| 1 | Current iteration | none | Its name and whatever identifier the other operations need. `none` if the tool has no iterations. |
| 2 | My open stories, in board order | the iteration | A list of id, title and state, in the order the board shows them, limited to stories assigned to the signed-in user and not closed. The next story is the first of them that still has work for the user. |
| 3 | Read a story | story id | Description, acceptance criteria, comments, links, and the tasks under it (id, title, state, assignee), including other people's. |
| 4 | Create a task under a story | story id, title | The new task's id, created with the story's iteration, area and assignee, and linked as its child. |
| 5 | Mark a moment | work item id, moment | The item now shows the moment, as defined in `project.md`. A moment is one of: work starts, pull request opened, pull request merged, verified in production. |
| 6 | Verify | work item id | Its current state and board position, read back after a change. |
| 7 | Write a note | work item id, text | A comment on the item. Optional: used only when the project asks for it. |

Rules for every recipes file:

- **Read back after every write** (operation 6). A change that did not take must be reported, not assumed.
- **Exact names.** States, columns and transitions are copied from the tool, never translated or guessed. If a name is rejected, stop and ask; do not try a similar one.
- **Board order means the board's own rank field**, not creation date or id.
- **"Assigned to me" means the account the tool is signed in with.** Say which account that is when a list comes back empty.

## How the tool is reached

Say in `project.md` which of these the project uses, in order of preference:

| Access | When | Notes |
|---|---|---|
| Command line | The tool has a CLI and the user is signed in to it | Usually the most reliable. |
| REST API | No CLI, or the CLI lacks an operation | The credential comes from an environment variable or the CLI's own login. Never write a key in `project.md`, in a recipes file or in a command shown to the user. |
| Connector | The session has a connector for the tool | Use its operations directly; the recipes file names which connector call does each operation. |
| Browser | No API the user may use | The assistant drives the page with the user's signed-in session. Slow; ask before each write. |
| Manual | None of the above, or the user prefers it | The skill prints exactly what to change (item, field, new value, in the tool's own words) and waits for the user to say it is done. Reads are done by the user pasting what the board shows. |

Manual mode is always available as a fallback: if a command fails for access reasons, switch to it instead of stopping the workflow.

## When the tool lacks a concept

Write `none` in `project.md` and the skills skip that part:

| Missing | What the skills do |
|---|---|
| Tasks under a story | Work is tracked on the story itself; the moments apply to the story. |
| Iterations | Operation 2 lists all open stories assigned to the user. |
| Board columns separate from states | Every moment is a state. |
| A rank field | Ask the user which story is next; do not infer an order. |
| Comments | Operation 7 is skipped. |

## Writing a recipes file for a new tool

1. Find out the real names once: the item types, the states or transitions, the board columns, the rank field. Record them in `project.md`.
2. For each of the seven operations, write the command or call that works, with placeholders in `<...>` for the values that come from `project.md`.
3. Add a section "Things that are easy to get wrong" as you find them.
4. Test the read operations first (1, 2, 3, 6). Test the writes on one real item with the user's ok.
5. Mark any operation that has not yet been run for real as untested.
