---
name: smoke-test
description: Test a change in a deployed environment and report the result as a table - what was tried, what was expected, what happened, pass or fail, and timings. Use after a deploy to a development, pre-production or production environment, when the user asks to test in an environment or to run a set of questions or cases, to prepare steps for a demo, or to show how to reproduce a bug or see a feature working.
argument-hint: <environment> [what to test]
---

# Smoke test in an environment

Check, in a real environment, that what was deployed does what it should and broke nothing nearby. How each environment is reached and tested (commands, profiles, the application's entry point, what data it holds) comes from `.claude/project.md`.

## Rules

- **Confirm what is deployed first.** Check that the environment is running the version under test (the served version, the run's source commit) before testing anything. A pass on the old version means nothing.
- **Test against what the environment can answer.** Choose cases whose expected result is known for that environment's data. Validate the expected answer before judging the actual one; a wrong expectation produces a wrong verdict.
- **More than once when results vary.** Anything involving a model, a cache or a cold start is run several times; report the spread, not one sample. Do a warm-up call first and report it apart from the timings.
- **Read-only unless the test needs a write.** Say before writing anything to a shared environment, and remove test data afterwards. Say what was left behind if any.
- **Ask before anything that costs money or runs in production**, and say what it will cost.
- **A failure is evidence, not a diagnosis.** Say what failed and show it; name a cause only as far as it was shown, and say which layer it points to (interface, application, model, data, platform) when that is known.
- Stop probes, background runs and local servers when done.

## 1. Plan the cases

From the change under test, list:

1. **The change itself:** the cases that prove the new behaviour, including the edge the change was made for.
2. **What it could have broken:** the nearest existing behaviours that share code or data with it.
3. **The basics:** one or two cases that show the environment is alive at all.

For each case: the input, the expected result, and the check that decides pass or fail. Keep it to what can be judged; a case with no clear check is a demonstration, not a test.

When the cases come from the user, or are for a demo, give them as a list the user can run themselves, with what to look for in each.

## 2. Run

Run the cases as the environment's users would, through the way of testing that the environments table in `project.md` gives for that environment, not through a local shortcut that skips part of the path. Keep the raw outputs in the scratchpad so a verdict can be checked afterwards.

## 3. Report

A table, narrow enough to paste into the team's chat:

| # | Case | Expected | Result | Pass | Time |
|---|---|---|---|---|---|

Then:
- the totals (passed of total), and the warm-up apart;
- each failure in one or two lines: what happened, the evidence, what it points to;
- what was not tested and why;
- numbers stated without ambiguity: say what is being counted and out of what.

Record the time in the worklog: `tests_<env>` for a test after a merge (the deployment phase); for a test in a development environment before the pull request or during a review, the task stays in `pre_pr_checks` or `fixes`.

If everything passed, say so plainly and name the next step (the next environment's approval, or closing the task). If something failed, do not promote: propose what to do.

## For a client-facing report

Facts only, in the language for artifacts, written as the first and only version: no account of how the test was run, no mention of earlier attempts, no internal names.
