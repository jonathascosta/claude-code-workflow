---
name: story-write
description: Write or refine a story or task for the board - a short title, a short description a reader with no context can follow, acceptance criteria that can be checked, and how it will be demonstrated - and deliver it as text for the user to approve before anything is created. Use when the user asks to write, rewrite, split or clean up a story, task, epic or backlog item, or to propose the next stories.
argument-hint: <what the story is about, or the id of one to refine>
---

# Write a story

Produce the text of a story or task. Nothing is created or changed on the board by this skill without the user's explicit ok; the default is to hand over the text and let the user decide what enters the backlog.

The board's item types and title conventions come from `.claude/project.md`.

## Rules

- **The reader has no context.** They did not see this conversation, the experiments or the private tests. Do not refer to any of it. If a finding matters, state the finding.
- **Short.** A title of a few words; a description of two to five sentences. Common words; the real technical terms where they are needed, never invented ones.
- **No ticket numbers of past work, no people's names, no "you".** Refer to roles and to parts of the system.
- **No effort or estimates, ever.** No days, hours, points or sizes in a story or task, in the description or anywhere else on the board.
- **One outcome per story.** If the text needs "and also", it is two stories. A story that touches several components stays one story and gets one task per component.
- **Do not present a proposal as decided.** Where a choice is still open, say it is open and who decides.
- In the language for artifacts from `project.md`.

## Shape

**Title:** what changes, from the user's or the system's point of view. With the component prefix when the project uses one.

**Description:** the problem or need in one or two sentences, then what will be different when it is done. Include a screenshot or an example when one exists and makes the point faster than words.

**Acceptance criteria:** a short list of statements that someone can check as true or false. Each one about observable behaviour, not about how it is built. If a criterion cannot be checked, rewrite it or remove it.

**Demo evidence:** one sentence on how it will be shown working (what is asked or done, and what is seen).

**Depends on / open questions:** only if there are any.

For a **task** under a story: a title only, following the project's convention, unless the project asks for more.

## When refining an existing item

Read it first, with its comments and children. Keep what is right; say what you changed and why in one line each. If it should be split or merged with another, propose that instead of rewriting around it.

## When proposing next stories

Base them on what was found and shipped recently (open findings, parked ideas in the project memory, limits hit during the last work), ranked by value, each in the shape above and short. Say what each one would make possible.

## Deliver

Give each item as raw markdown in a code fence, one fence per item, ready to paste. Then ask whether to create it on the board. Create only on a yes, using the board recipes, and report the id and link.
