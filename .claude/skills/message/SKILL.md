---
name: message
description: Draft a short message for a teammate, a manager or a client, ready to paste into the team's chat tool - a pull request announcement, an approval request, a question, an answer, a status update, a finding to hand over. Use when the user asks to write, answer, shorten or reword a message, or when another skill needs an announcement or an approval request.
argument-hint: <who it is for and what it must say>
---

# Message

Write the message the user will send. The user sends it; this skill never sends anything unless the user asks and a tool for that chat is available.

The chat tool, its formatting limits, the people and their roles, and the style each approver expects come from `.claude/project.md` ("Communication" and "Approvals").

## Before writing

Work out, from the request and the conversation:

- **Who reads it**, and what they already know. A manager or client gets no internal detail and no jargon; a teammate gets the exact file, link or number.
- **What the reader must do or know** after reading. One thing, if possible.
- **What must not be in it**: anything the user ruled out, anything not yet certain, anything that reads as a promise the team cannot keep, anything that points at who caused a problem.

If the purpose is unclear, ask one question before drafting.

## The draft

- **Short.** Start from the shortest version that still works: usually two to four lines. The user will ask for "shorter" far more often than "longer".
- **Plain text for the chat tool.** No emojis, no markdown, no backticks, no arrows or other unusual characters, unless `project.md` says the tool renders them. A link is pasted whole. Structured data (a payload, a list of ids) is laid out so it survives pasting.
- **In the language for artifacts** from `project.md`.
- **Tone:** a colleague talking to a colleague. Humble where there is doubt ("I think", "could we"), never blaming, never defensive. A proposal is worded as a proposal and in the first person.
- **Facts only.** Numbers with their unit and what they measure. Nothing presented as done that is still waiting on someone.
- **The ask is explicit**, with the link it refers to, and comes first or last, not buried.

Give the draft in a code fence so it can be copied exactly. Below it, in the user's language, one line on anything left out on purpose or anything the user should check before sending.

## Common kinds

| Kind | What goes in |
|---|---|
| Pull request announcement | The link and one very short sentence per pull request. |
| Approval request | What is being released in one phrase, the environment, the run link. The style for each approver is in `project.md`; follow it exactly, including where it says no humour. |
| Question to a teammate | What you need to know, why it matters now, and what you already checked. |
| Handing over a finding | What was observed, how to see it, numbered if there are several. No verdict on the cause unless it was shown. |
| Reply to a stakeholder | The answer first, then at most one line of context. |
| Status update | Done, in progress, blocked and on whom. No story of how. |

## Revising

When the user says "shorter", cut content, not just words: drop the least important point. When they edit the text themselves and ask for an opinion, say what works and what a reader could misread; do not rewrite it back to your version.
