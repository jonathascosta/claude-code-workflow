# Pipeline operations: what the skills need from any deploy tool

The `release` and `pr-open` skills never name a deploy tool. They ask for the six operations below and for the environments table in `project.md`. A recipes file says how each operation is done on one tool. `pipelines-azure-devops.md` is the recipes file for Azure Pipelines; for another tool (GitHub Actions, GitLab CI, Jenkins, a deploy script), copy the headings of this file into a new `pipelines-<tool>.md`, fill in each operation, and point `project.md` at it.

## The six operations

| # | Operation | Input | Output the skill needs |
|---|---|---|---|
| 1 | List the runs for a ref | a branch, tag or release ref | Every run on it: id, pipeline name, status, result, when it was queued, its link. Used to see whether a deploy already started, so no duplicate is launched. |
| 2 | Start a run | a pipeline and a ref | The new run's id and link. **Always after the user's yes.** |
| 3 | Stages and gates of a run | run id | Each stage with its state, result, start and end time; and each approval gate with whether it is waiting, who can approve it, and since when. |
| 4 | Watch a run | run id | A bounded loop that checks at an interval suited to the stage's usual duration and stops when a gate is waiting, a stage fails, a named stage completes or the run ends. Run it in the background. |
| 5 | Read a failed stage's log | run id, stage | The error text, to say what failed before naming any cause. |
| 6 | Cancel a run | run id | **Only after the user's yes, and only after operation 3 showed what would be lost** (a stage already deployed, a gate already approved). |

Rules for every recipes file:

- **The assistant never approves a gate.** No recipe for approving is written.
- **Look before starting.** Operation 1 always runs before operation 2.
- **Exact names and refs.** Pipeline names, stage names and the format of the ref come from `project.md`; a run started on the wrong ref deploys the wrong code.
- **Times come from the tool.** Stage start and end times are read from operation 3 and recorded in the worklog with `--at`, not taken from when they were noticed.
- **Mark what was not run for real** as untested.

## When there is no pipeline tool

Write `manual` in `project.md`. The skill then tells the user exactly what to start or check (pipeline, ref, environment) and waits for them to report the result, as with the board's manual mode.
