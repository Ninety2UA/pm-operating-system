---
name: morning
model: sonnet
effort: medium
description: Runs the five-minute morning check-in. Syncs meetings, reviews the top 5 tasks and blocked work, advances one pipeline project, checks OKRs and saves the plan to today's journal. Use for "good morning", "what's on my plate", planning the day or a standup, or at the start of a work session with no plan saved for today.
allowed-tools: Read Write Edit Glob Bash mcp__manager-ai__* mcp__granola__* mcp__plugin_slack_slack__*
argument-hint: "[quick | setup | check <tool>]"
---

# Morning Standup

Run a 5-minute morning check-in across execution, pipeline, and goals.

If the argument is `quick`, skip connections, meeting sync and pipeline — show only the top 5 tasks. `setup` asks every connection question again; `check <tool>` re-checks one source, records what it finds and stops.

**Unattended runs** (a scheduled task, a `claude -p` run: no one to answer) ask nothing anywhere in this skill: Step 0a reads the record without asking or writing it, Step 0b skips the Monday theme question, Step 1 does not run `/meeting-sync` (it asks before importing) and prints `meeting notes: sync left for the next attended run`, and Step 6 posts nothing. The journal (Step 7) is still saved.

## Step 0a: Connections (ask once, then remember)

The standup can read four outside sources: **calendar**, **email**, **Slack** and **meeting notes**. Which of them this workspace uses, and through which tool, lives in `knowledge/connections.md`, so the user is asked once and never again until they run `/morning setup`:

```markdown
| Source | Route | State | Date |
|---|---|---|---|
| calendar | Google Calendar connector | connected | 2026-12-05 |
| email | gws CLI | connected | 2026-12-05 |
| slack | Slack plugin | declined | 2026-12-05 |
| meeting-notes | Granola MCP | later | 2026-12-05 |
```

- **Route** is the name of the tool the user chose (a connector, an MCP server, a CLI such as `gws`), never a token, address or password. **State** is `connected`, `later` or `declined`; a missing file or row means not asked yet.
- **Not asked yet:** ask once, in one question for every unasked source together, with three answers per source: connect it now (the user names the tool; check it is present before recording `connected`), later, or not in this workspace. Gmail is the usual email route; any tool that can list unread mail read-only counts. Meeting notes sync through Granola only (`/meeting-sync`): if the user names another tool, say so and record `declined` with that tool as the route, so no later morning expects a sync it cannot run.
- **`connected`:** confirm the named tool is in this session's tool list, or its CLI is on the path and signed in, without changing anything. If it is missing, print `<source>: <route> recorded but not available here` and carry on.
- **`later` or `declined`:** read nothing and ask nothing. Print one line with the state and its date.

A connected source is read-only here. The standup reads it and never sends, replies, accepts or deletes. What it reads from calendar, email and Slack (senders, addresses, subjects, message text) goes into no file: today's journal (Step 7) holds only counts and the tasks they led to, and a task made from a thread names the work, not the sender or the message, per `docs/data-handling.md`. Meeting notes and People pages are `/meeting-sync`'s to write, into the gitignored `knowledge/meetings/` and `knowledge/people/` under that note's rules.

What each connected source adds:
- **calendar:** today's meetings and free blocks feed the time-of-day plan at the end, and a meeting with someone in `knowledge/people/` gets a `/meeting-prep` suggestion.
- **email:** the count of unread threads that look like they need a reply from the user, and up to three of them named in the standup (not saved). A thread that needs work becomes a task suggestion, created only on the user's yes.
- **slack:** mentions and direct messages since yesterday's standup, as the same count and suggestions.
- **meeting-notes:** runs Step 1.

## Step 0: Review yesterday's journal

Check if a journal entry exists for yesterday at `knowledge/journals/YYYY/MM/DD.md`. If it does:

- Read the Actuals section to see what was completed vs. planned.
- Note any unfinished tasks that should carry forward. The journal is a snapshot of yesterday, so check each one against the current task list first and drop any that are now done.
- Mention briefly: "Yesterday you planned X tasks, completed Y. Carrying forward: [unfinished items]."

If yesterday's Actuals list finished tasks, make one short offer to record how long each actually took, and write each answer to that task's optional `actual_time` frontmatter field in minutes by a targeted frontmatter edit. One offer only — a decline is not re-asked, and `/weekly` picks up anything missed. (RW-2026-09-12-21)

If no journal exists for yesterday, skip silently.

## Step 0b: Weekly theme

Check the day of the week.

- **Monday:** Ask "What's your focus theme for this week?" Save the answer as a `## Weekly Theme` line in today's journal (Step 7).
- **Tuesday–Friday:** Compute this week's Monday date (formula: today's date minus `(ISO-weekday − 1)` days, where Mon=1, Tue=2, … Fri=5). Read the journal at `knowledge/journals/YYYY/MM/DD.md` for that date and pull the `## Weekly Theme` line. Display it at the top of the standup: "This week's theme: [theme]." Carry it into today's journal.

If no Monday journal exists (e.g., holiday), check the most recent weekday journal for a theme. If none found, skip silently.

## Step 1: Sync meetings (if meeting notes are connected)

When Step 0a recorded meeting notes as `connected` through Granola and found the Granola tools in this session, read the `meeting-sync` skill's SKILL.md and its `references/people-enrichment.md` (in the skills folder beside this one) and run its steps here as written, in this session rather than invoking the skill whole; an unattended run skips this step (see Unattended runs). Otherwise print the Step 0a line for meeting notes and move on.

Fold the sync's result into the summary, including the count of people pages it reports leaving unreviewed: show "N people pages unreviewed this run" with a pointer to the people-review step in `/quarterly`. This standup never opens a people page itself; the count comes back from the sync. (RW-2026-09-12-25)

<!-- host:claude-code -->
The sync's steps are split. Run `/meeting-sync` Steps 0 to 3 here (auth check, window and owner, list, and its question of which meetings to sync). On a first run its Step 2 writes the cursor file before anything else, so a lost background run never costs the window. A Skip, an empty list or an answer that chooses no meeting to sync ends Step 1 here, after what `/meeting-sync` says for those cases (all three still run its Step 6 on meetings left `pending`; all but a Skip then run its Step 5, which records any dismissal), with 0 people pages unreviewed this run. Otherwise run Steps 4 and 7, then Step 5 last, for the chosen meetings as a background subagent while you proceed to Step 2, and fold its result into the summary when it returns. If it has not returned by the time the summary is written, print "people pages unreviewed this run: pending (sync still running)" instead of omitting the line, so a missing count never reads as zero. Never block the standup on sync latency. A background subagent cannot ask, so its brief tells it to read the `meeting-sync` skill's SKILL.md and `references/people-enrichment.md` first (giving their paths); names the chosen meetings, the dismissed ones, the owner, the cutoff Step 1 chose, the date of the oldest placeholder still undismissed after Step 3 (or none) and whether any listed meeting was left neither synced nor dismissed (its Step 5 sets `last_sync` from these); says to skip Step 6, whose action items stay `pending` in the meeting files; and asks for a closing line of what it skipped or left unverified, naming any auth failure (Granola or `gws`) so the standup can tell the owner. When it returns, even after the journal is saved, the standup lists those lines and runs the sync's Step 6 on the pending meetings, asking its question per group. That answer only decides tasks: the subagent's Step 7 already wrote the People entries, and the standup writes none. A meeting left unanswered stays `pending` and comes back at the next sync.
<!-- host:fallback (portable hosts see only this section) -->
Run `/meeting-sync` Steps 0 to 7 here, in this session and before Step 2, writing its cursor (Step 5) last as that step says. The standup waits for the sync, so its people-page count is known when the summary is written.
<!-- host:end -->

## Step 1b: Currency check (read-only, silent-degrade)

One line on framework currency, mirroring Step 1's degrade pattern:

1. Call `mcp__manager-ai__get_watcher_status`. If it returns, show:
   `Currency: cli <days_since>d ago (<undecided> undecided) · repo <days_since>d ago (<undecided> undecided)` — or `Currency: no watcher runs yet — run /cli-watch or /repo-watch` when both are null.
2. If the MCP server is unavailable or lacks the tool (older server), fall back to listing `knowledge/currency/reports/*/` for the newest COMPLETED report (final `YYYY-MM-DD.md` name AND a `<!-- report-complete:` trailer — skip trailerless files; a crashed run must never be surfaced as current).
3. If neither works, skip the line silently — never block the standup.

This step is read-only and states what it could not see (e.g. "repo watcher: no completed reports") rather than guessing. It never runs a watcher itself.

## Step 2: Execution layer

Call `mcp__manager-ai__list_tasks` with `status: "n,s"` to get active tasks. Present the top 5 by priority, showing for each:

- Priority and estimated time
- Goal/OKR alignment
- Any blockers

If the result carries an `unreadable` list, print "N task files unreadable" with their paths under the top five. Those tasks are missing from the list above, not absent from the workspace, and one of them may outrank everything shown.

If the MCP server is unavailable, read `tasks/*.md` directly — and say so, because the direct read reports nothing about files it could not parse, so a corrupt task is simply invisible on that path. (RW-2026-09-12-1)

## Step 2b: Waiting on (dependency table)

Call `mcp__manager-ai__list_tasks` with `status: "b"` to get all blocked tasks.

For each, read the task file and extract:

- Task title
- `blocked_by` from frontmatter (if present) — who/what is blocking
- `blocked_since` from frontmatter (if present) — when it was blocked
- If frontmatter fields are missing, scan the Progress Log for the most recent blocker note

Present as a table:

```markdown
## Waiting On
| Task | Blocked by | Since | Next action |
|------|-----------|-------|-------------|
| Task name | Person/thing | YYYY-MM-DD | Suggested escalation |
```

Suggest a "Next action" based on age:

- < 3 days: "Check in"
- 3–7 days: "Follow up directly"
- \> 7 days: "Escalate or unblock yourself"

If no tasks are blocked, skip this section.

## Step 3: Pipeline layer

Call `mcp__manager-ai__get_pipeline_status` to see project distribution. Then call `mcp__manager-ai__list_projects` with `project_status: "idea,evaluating,ready,active"` (paused and archived projects never come up; without the MCP server, read the `idea.md` frontmatter).

Suggest **one project** to advance today (15 min). A `ready` or `active` project whose `kill_check` date is today or earlier comes first: read its `idea.md` (the row's body is cut at 500 characters), name the kill condition from the latest `kill-or-continue check due` line in the Progress Log, and suggest `/launch <name>`, which asks the kill-or-continue call. Otherwise take the highest-`priority` row, call `mcp__manager-ai__get_project_artifacts` for it, and suggest:

- `idea` with no validation → `/validate-project <name>`
- `evaluating` with validation, no lean canvas → `/lean-canvas <name>`
- `evaluating` with lean canvas, no GTM plan → `/gtm-plan <name>`
- `evaluating` with GTM plan, no competitive analysis → `/competitive-analysis <name>` (optional)
- `evaluating` with GTM plan, no pre-mortem → `/pre-mortem <name>`
- `ready` with pre-mortem → `/launch <name>` (spec, the one-way door gate, then user stories and their tasks, keeping a `user-stories.md` already there; only `/launch` moves it to `active`)
- `active` with no tasks → `/user-stories <name> --tasks`

## Step 4: OKR check

Read `GOALS.md`. If OKRs exist, note which OKR today's suggested tasks advance. Flag if nothing maps to an OKR.

## Step 5: Suggest next action

- No sprint plan this week → "Run `/sprint-plan` to plan your week."
- No OKRs → "Run `/plan-okrs` to make goals measurable."
- Many projects stuck at `idea` → "Run `/prioritize` to rank your project ideas."

## Step 6: Post to Slack (optional)

Ask: "Post this standup summary to #os-progress?"

If yes, format a concise message and post using `mcp__plugin_slack_slack__slack_send_message` to `#os-progress`:

- Date
- Top 3 focus tasks (one line each, with priority)
- Pipeline project being advanced today
- Blockers (if any)

Keep the decision lines in the Slack rendering, not only in the narrative here: the top tasks, each blocked item paired with its unblocking action, the pipeline project for today, and any ask. Shortening for Slack means cutting the commentary, never the lines the reader has to act on. (RW-2026-09-12-18)

If Slack MCP is unavailable, skip silently.

## Step 7: Save daily journal

Save today's standup output as a journal entry at `knowledge/journals/YYYY/MM/DD.md`. Create the directory structure if it doesn't exist.

Use this exact template:

```markdown
---
date: YYYY-MM-DD
planned_tasks: [count]
completed_tasks: 0
---
# YYYY-MM-DD

## Weekly Theme
[theme from Step 0b, if set]

## Plan
1. [Priority] task-name — goal alignment
2. [Priority] task-name — goal alignment
3. [Priority] task-name — goal alignment
4. [Priority] task-name — goal alignment
5. [Priority] task-name — goal alignment

Pipeline: [suggested pipeline project and skill]

## Actuals
- Completed:
- Blocked:
- Unplanned work:

## Notes

## Session Reflections
```

Fill the Plan section with the 5 focus tasks from Step 2 and the pipeline project from Step 3. Leave Actuals, Notes, and Session Reflections empty — these get filled throughout the day or during the next morning's Step 0.

## Time-of-day awareness

Factor in the current time when suggesting tasks:

- **Morning (9am–12pm):** Outreach, emails, stakeholder tasks first
- **Afternoon (2pm–5pm):** Deep work — building, writing, analysis
- **End of day (5pm+):** Quick admin, status updates, planning tomorrow
