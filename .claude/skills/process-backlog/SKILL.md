---
name: process-backlog
model: sonnet
effort: medium
description: Turns BACKLOG.md into tasks and projects. Checks duplicates against tasks/ and projects/, classifies each item, enforces goal alignment, warns on priority limits and clears processed items. Use for "process backlog", "clear my backlog", "triage my inbox", after a brain dump into the backlog, or when a session ends with unprocessed items.
allowed-tools: Read Write Edit Glob Bash mcp__manager-ai__* mcp__plugin_slack_slack__*
---

# Process Backlog

Turn BACKLOG.md into organized tasks and projects with duplicate detection.

## Step 0: Scan Slack capture channel (optional)

If the Slack MCP is available, call `mcp__plugin_slack_slack__slack_read_channel` for `#os-backlog` to read recent messages.

Extract any actionable items from the messages and append them to `BACKLOG.md` before proceeding. If no new messages, or Slack unavailable, skip to Step 1.

## Step 1: Read backlog

Read `BACKLOG.md` and extract every actionable item (lines starting with `-`).

## Step 2: Check for duplicates

Call `mcp__manager-ai__process_backlog_with_dedup` with the extracted items. This checks against both existing `tasks/` and `projects/` for duplicates.

Review the results:

- **new_tasks** — ready to create
- **potential_duplicates** — show to user with similarity scores, ask whether to merge or create new
- **needs_clarification** — show ambiguity questions, ask user before creating
- **unreadable** — files the server could not parse

Print any `unreadable` paths before a single file is created, with "these could not be checked for duplicates". A task or project the server could not read is missing from the comparison, not absent from the workspace, so a duplicate can hide behind one. Fix them or say so, then continue. (RW-2026-09-12-1)

## Step 3: Classify each item

For items that pass dedup:

- **Single outcome, < ~2 hrs** → create a task file in `tasks/`. For `category`, `writing` is drafts and documents; `content` is blog posts, social posts and other public writing.
- **Multi-step, exploratory, or not yet decided** → create a project folder:
  - Create `projects/<project-name>/idea.md` in the `idea.md` shape AGENTS.md gives under Tasks and Projects (the task frontmatter with `project_status: idea`, sections Context, Scope, Progress Log).
  - Invoke the `/prd` skill to generate `projects/<project-name>/prd.md`.
    - `/prd` defaults to non-interactive auto-inference. For backlog items with <1 paragraph of context, most PRD sections will be flagged `[INFERRED]` — tell the user to re-run `/prd <project-name> --ask` later to refine, or pass `--ask` directly here if the item needs clarification up-front.

**File slug rule.** Both `tasks/<slug>.md` and `projects/<slug>/` take their name from the item's title through these steps, in this order; `/research-topic` cites this rule rather than restating it:

1. Lowercase.
2. Transliterate Latin diacritics — German conventions first (`ä` to `ae`, `ö` to `oe`, `ü` to `ue`, `ß` to `ss`), then decompose what is left and drop the combining marks, so "café" becomes "cafe" and "über" becomes "ueber" rather than "ber".
3. Replace each run of characters outside `a-z0-9` with a single hyphen.
4. Cut to 60 characters.
5. Strip leading and trailing hyphens after the cut, never before it — a cut that lands on a separator puts one back.
6. If the slug is now empty (punctuation only, emoji only, or a script step 2 does not cover), fall back to `YYYY-MM-DD-item-N`, where N is the item's position in this run.
7. If that path already exists, append `-2`, then `-3`: the Step 2 dedup is semantic and will not catch two distinct items whose titles truncate to the same slug.

Scripts beyond Latin diacritics are out of scope; a title written in one takes the step 6 fallback. (RW-2026-09-12-22)

<!-- host:claude-code -->
When Step 3 creates several new projects needing PRDs, generate them in parallel background subagents (each invoking the /prd flow for one project; a project the owner wants `--ask` for runs in the foreground, since a subagent cannot ask) instead of serially, then continue with Step 4 while they run. Say how many PRDs the run will draft before the first starts, and run at most five at a time with the rest queued. Each brief carries the owner's limits on that project in their words, says to hold a step that is refused or fails while keeping what is written, and asks for a closing line of anything refused, skipped or left unverified.

While a project's PRD subagent runs, leave that project's `idea.md` alone, and leave `GOALS.md` alone while any of them runs: the subagent reads both, and an edit under it gives it a half-written file or a goal set that is about to change. Steps 4 and 5 go on for every other item; a held edit, such as Step 5's goal link for that project or a new goal, lands once the subagents it waits on have returned. Check each PRD as it returns, its goal link against Step 5's choice and its closing line, rather than waiting for the whole set.

Before Step 6, wait for every PRD still running, about ten minutes at most, then handle an expired wait as AGENTS.md (Working Conventions) says: stop one that has not returned by then, delete any partial `prd.md` it left with `rm` (the project had none before), and land the edits held for it. Its project keeps `idea.md` and its backlog item is cleared in Step 7 like the rest, since the next run's dedup would match the project; the summary lists it under `Failed or skipped:` with `/prd <project-name>` as the fix, and its Progress Log gets the same line.
<!-- host:end -->

## Step 4: Check priority limits

Call `mcp__manager-ai__check_priority_limits` before assigning P0/P1 to new items. If limits are exceeded (P0 > 3 or P1 > 7), warn the user and ask to downgrade or defer.

An alert listed under `alerts_uncertain` rests on tasks whose status is missing or invalid (a task marked `done` instead of `d` still counts as open). Settle it first: read that tier's tasks whose status is missing or named under `unusable`, recount without the tasks that are in fact finished, and name those files so their status gets fixed. Ask to downgrade or defer only on an alert that still stands.

## Step 5: Goals alignment

Read `GOALS.md`. Ensure each new task/project references a relevant goal in its Context section. If no goal fits, ask the user whether to create a new goal or defer the item.

## Step 6: Present summary

Show:

- Tasks created (count, priorities)
- Projects created (count)
- Duplicates found and resolved
- Items that need clarification
- Current priority distribution

Open it with three lines, each naming every item or `none`: `Failed or skipped:` (`unreadable` paths, items left in the backlog and why), `Unverified:` (PRDs written mostly `[INFERRED]`), `Also changed:` (what Step 0 appended to `BACKLOG.md`, any file edited beyond the new tasks and projects). (gstack#4273, 2026-12-05 repo-mining)

End with one suggested next step. While an item still waits on the owner (a clarification question, a PRD missing or mostly `[INFERRED]`), recommend settling it first (answer it, `/prd <project-name>`, or `/prd <project-name> --ask`), and recommend `/launch` or `/morning` only when nothing waits. An item the owner chose to defer, such as one left in the backlog for later, no longer counts. (compound-engineering#2136)

## Step 7: Clear backlog

After the user confirms, clear processed items from `BACKLOG.md`. Leave any items that were deferred or need clarification with a one-line note about why.

This clear is the one sanctioned wholesale shrink of a curated file, and only after the user's confirmation in this session. Everywhere else, before replacing a curated file wholesale, compare line counts — the current file's and the replacement's, never bytes — and when the current file has 40 or more lines and the replacement has fewer than 40% of them, stop, show both counts, and ask. The rule is advisory: it judges one write at a time and cannot see erosion spread across several. (RW-2026-09-12-20)

## Rationalization guard

- *"This item is obvious — I'll skip the duplicate check."* The dedup call is one tool invocation; a duplicate project costs weeks. Always run it.
- *"The user is busy — I'll guess the priority instead of asking."* The STOP-and-ask rule for missing context/priority exists because a wrong P0 pollutes every daily plan. Batch the questions and ask once.
- *"I'll create the project now and generate the PRD later."* A project without its PRD stalls at the first pipeline gate; generate it as part of this flow (a PRD that timed out is the one exception, named in the summary).
- *"The file's structure is a mess — I'll just rewrite it."* That is how a hundred curated lines become twelve with nobody noticing. Count the lines of both versions first, and when the replacement falls under the 40% bar, show both counts and ask. The BACKLOG clear in Step 7 is the only shrink that needs no such check.
