# Azure DevOps Boards: command recipes

This is the recipes file for Azure DevOps Boards. The operations every recipes file must provide are listed in `board-operations.md`.

Commands for the board steps of the workflow, for projects whose work tracking is Azure DevOps Boards. The read recipes (operations 1, 2, 3 and 6) were run for real. The write recipes (operations 4, 5 and 7) come from commands that worked on one project but were not re-run when this file was written: treat them as untested until used once with the user's ok. Run the recipes from Bash: a multi-line query passed from PowerShell is cut at the first line break. A project on another tool replaces this file and points `project.md` at the new one. Values in `<...>` come from `.claude/project.md`.

Requirements: the Azure CLI with the `azure-devops` extension, signed in (`az account show` answers). Always pass `--org` explicitly, and `--project` on the commands that take it (`work-item show` and `update` do not): the board and the pipelines can live in different projects.

## Things that are easy to get wrong

- **A board column is not a state.** On many boards "In review" and "Resolved" are taskboard columns, while the states are only `New`, `Active`, `Closed`. Setting a column name as a state fails. Find out once with the two discovery commands below, and record the answer in `project.md`.
- **Closing is a state change, not a column move.** When "In review" and "Resolved" are columns mapped to the state `Active`, a task is closed with the "Change a state" recipe; moving it to a "Closed" column fails while its state is still `Active`.
- **The iteration id changes every sprint.** Look it up; do not reuse last sprint's.
- **Column names are exact**, including capitalisation.
- **JSON bodies go in a file.** `az devops invoke` only accepts `--in-file`; write the file without a byte-order mark, in the scratchpad.
- **Quoting.** Dotted field names in `--query` need escaped quotes (`fields.\"System.State\"`). In Bash, `$expand` in a URL is written `\$expand`. An iteration path is `'<project>\\<iteration>'` inside Bash double quotes.
- **`-o tsv` prints one value per line.** Join with `tr '\n' ' '` before comparing.

## Discover states and columns (once per project)

Needed before operation 5 can be configured.

```bash
az devops invoke --org <org-url> --area wit --resource workItemTypeStates \
  --route-parameters project="<board-project>" type="<story type>" --api-version 7.0 -o json
az devops invoke --org <org-url> --area work --resource taskboardColumns \
  --route-parameters project="<board-project>" team="<team>" --api-version 7.1-preview -o json
```

## Current iteration id (operation 1)

```bash
az boards iteration team list --org <org-url> --project "<board-project>" --team "<team>" \
  --timeframe current --query "[].{id:id,name:name,path:path}" -o json
```

## The user's stories, in board order (operation 2)

```bash
az boards query --org <org-url> --project "<board-project>" --wiql \
 "SELECT [System.Id],[System.Title],[System.State] FROM WorkItems
  WHERE [System.IterationPath] = '<iteration path>'
    AND [System.WorkItemType] = '<story type>'
    AND [System.AssignedTo] = @Me
    AND [System.State] NOT IN (<closed and removed states, e.g. 'Closed','Removed'>)
  ORDER BY [<rank field, e.g. Microsoft.VSTS.Common.StackRank>]" \
 --query "[].{id:fields.\"System.Id\",state:fields.\"System.State\",title:fields.\"System.Title\"}" -o table
```

`<iteration path>` is the `path` returned by the previous recipe. The names of the finished states and of the rank field depend on the process (Agile uses `Closed` and `StackRank`, Scrum uses `Done` and `BacklogPriority`): take them from `project.md`, never assume. In the query result the work item id is under `fields`, not at the top level. The next story is the first row that still has work for the user. If `@Me` returns nothing, check which account the CLI is signed in with before concluding there are no stories.

## A story's details and its tasks (operation 3)

```bash
az boards work-item show --org <org-url> --id <story-id> --expand relations -o json
az boards work-item relation show --org <org-url> --id <story-id> \
  --query "relations[?rel=='System.LinkTypes.Hierarchy-Forward'].url" -o tsv | sed 's#.*/##'
```

The second command prints the ids of the child work items; read each with `az boards work-item show --org <org-url> --id <id> --fields "System.Title,System.State,System.AssignedTo,System.WorkItemType"`.

## Create a task under a story (operation 4)

Copy the iteration, area and assignee from the story, then link it. Starting it is the "Change a state" recipe.

```bash
az boards work-item show --org <org-url> --id <story-id> \
  --fields "System.IterationPath,System.AreaPath,System.AssignedTo" -o json
az boards work-item create --org <org-url> --project "<board-project>" --type "<task type>" \
  --title "<title>" --iteration "<iteration path>" --area "<area path>" \
  --assigned-to "<assignee unique name>" --query id -o tsv
az boards work-item relation add --org <org-url> --id <task-id> --relation-type parent --target-id <story-id> -o none
```

Check the link afterwards: the story's child list must contain the new id.

## Change a state (operations 5 and 6)

```bash
az boards work-item update --org <org-url> --id <id> --state "<state name>" --query "fields.\"System.State\"" -o tsv
```

## Move a task to a board column (operations 5 and 6)

```bash
echo '{"newColumn":"<column name>"}' > <scratchpad>/col.json
az devops invoke --org <org-url> --area work --resource taskboardWorkItems \
  --route-parameters project="<board-project>" team="<team>" iterationId=<iteration-id> workItemId=<task-id> \
  --http-method PATCH --in-file <scratchpad>/col.json --api-version 7.1-preview -o none
```

Verify with a GET on the same resource without `workItemId`: items are under `.value[]` with `workItemId`, `column` and `state`.

## Write a note on a work item (operation 7)

```bash
az boards work-item update --org <org-url> --id <id> --discussion "<text>" -o none
```

## Other fields

```bash
az boards work-item update --org <org-url> --id <id> --description "<text or HTML>"
az boards work-item update --org <org-url> --id <id> --fields "Microsoft.VSTS.Common.AcceptanceCriteria=<html>"
az devops invoke --org <org-url> --area wit --resource comments \
  --route-parameters project="<board-project>" workItemId=<id> --api-version 7.0-preview -o json   # read comments
```
