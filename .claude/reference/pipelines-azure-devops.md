# Azure Pipelines: command recipes

The recipes file for Azure Pipelines. The operations every recipes file must provide are listed in `pipeline-operations.md`. Values in `<...>` come from `.claude/project.md`.

Requirements: the Azure CLI with the `azure-devops` extension, signed in. Always pass `--org` and `--project`: pipelines can live in a different project from the board. `<ado-resource>` below is the fixed Azure DevOps resource id `499b84ac-1321-427f-aa17-267ca6975798`, the same for every organisation.

All of these were used for real on one project, except where marked untested. Run them from Bash; in a URL, `$` is written `\$`, and a space in a project name is `%20`.

## Things that are easy to get wrong

- **The full ref.** A run on a release branch is started and listed with `refs/heads/<branch>`, not the short name. A run started on the short name targets something else.
- **A push can start a run by itself.** List the runs before starting one, or there will be two.
- **`-o tsv` prints one value per line.** Join with `tr '\n' ' '` before comparing.
- **The cancel flag is `--build-id`**, not `--id`.
- **Automatic runs take a few minutes to appear** after a merge. Wait the time `project.md` gives before deciding none started.

## 1. List the runs for a ref

```bash
az pipelines runs list --org <org-url> --project "<pipeline-project>" \
  --branch refs/heads/<ref> --top 20 \
  --query "[?result!='canceled'].[id,definition.name,status,result,queueTime]" -o tsv
```

For a release ref created on merge, first confirm the ref exists and points at the merge commit: `git ls-remote origin "refs/heads/<ref>"`.

## 2. Start a run (after the user's yes)

```bash
az pipelines run --org <org-url> --project "<pipeline-project>" --name "<pipeline name>" \
  --branch refs/heads/<ref> \
  --query "{id:id,branch:sourceBranch,commit:sourceVersion,status:status,url:_links.web.href}" -o json
```

Check that `commit` is the commit meant to be deployed.

## 3. Stages and gates of a run

```bash
U="<org-url>/<pipeline-project-urlencoded>/_apis/build/builds/<run-id>"
az rest --method get --resource <ado-resource> --uri "$U/timeline?api-version=7.1" \
  --query "records[?type=='Stage' || type=='Checkpoint.Approval'].[type,name,state,result,startTime,finishTime]" -o tsv

az rest --method get --resource <ado-resource> \
  --uri "<org-url>/<pipeline-project-urlencoded>/_apis/pipelines/approvals?state=pending&\$expand=steps&api-version=7.1-preview.1" \
  --query "value[].{id:id,status:status,run:pipeline.owner.id,approvers:steps[].assignedApprover.displayName}" -o json
```

A gate is waiting when a `Checkpoint.Approval` record has `state` equal to `inProgress`. Its `startTime` is when the wait began; its `finishTime` is when it was approved.

## 4. Watch a run

```bash
ended=no
for i in $(seq 1 <minutes to wait, e.g. 70>); do
  s=$(az pipelines runs show --org <org-url> --project "<pipeline-project>" --id <run-id> \
        --query "[status,result]" -o tsv 2>/dev/null | tr '\n' ' ')
  if [ -z "$s" ]; then echo "$(date +%H:%M) could not read the run (expired login?)"; ended=error; break; fi
  case "$s" in completed*) echo "$(date +%H:%M) $s"; ended=yes; break;; esac
  sleep 60
done
if [ "$ended" = no ]; then echo "$(date +%H:%M) still running after the wait; last status: $s"; fi
```

The loop always ends with a line saying why: finished, could not be read (an expired login shows here), or still running.

Run it in the background. To stop at a gate or at a named stage instead of at the end of the run, poll the timeline of operation 3 in the same loop and break when a `Checkpoint.Approval` is `inProgress`, a record has `result` equal to `failed`, or the named stage is `completed`.

## 5. Read a failed stage's log

```bash
U="<org-url>/<pipeline-project-urlencoded>/_apis/build/builds/<run-id>"
az rest --method get --resource <ado-resource> --uri "$U/timeline?api-version=7.1" \
  --query "records[?result=='failed'].{name:name,type:type,issues:issues[].message,log:log.id}" -o json
az devops invoke --org <org-url> --area build --resource logs \
  --route-parameters project="<pipeline-project>" buildId=<run-id> logId=<log-id> --api-version 7.1 -o json
```

## 6. Cancel a run (only after the user's yes, and after operation 3)

```bash
az pipelines build cancel --org <org-url> --project "<pipeline-project>" --build-id <run-id> \
  --query "{id:id,status:status}" -o tsv
```
