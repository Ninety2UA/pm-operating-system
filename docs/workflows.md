# Workflows

What the recurring commands do: the daily standup, backlog processing, the project pipeline, and the weekly and quarterly reviews.

## The workflow

1. Capture anything into `BACKLOG.md`. It needs no structure.
2. Process it with `/process-backlog`, which classifies each item and removes duplicates.
3. Evaluate project ideas through the multi-stage pipeline (`/launch`).
4. Execute with daily standups, sprint plans and weekly reviews.
5. Compound what you learn across sessions, weeks and quarters ([The Compounding Loop](how-it-works.md#the-compounding-loop)).

Every command below is a skill. [Skills](skills.md#slash-commands) lists their arguments.

## Morning Standup

```
/morning
```

Your assistant will:

1. Sync any new meetings from Granola (if configured)
2. Show your top 5 tasks sorted by priority
3. Flag blocked tasks and suggest unblocking actions
4. Recommend one project to advance through the pipeline today
5. Note which OKRs today's work advances
6. Save the daily plan to `knowledge/journals/YYYY/MM/DD.md`

`/morning quick` shows only the top 5 tasks. The first run asks which outside sources to read (calendar, email, Slack, meeting notes) and remembers the answers in `knowledge/connections.md`; `/morning setup` asks again.

## Processing Your Backlog

```
/process-backlog
```

The processor reads every item in `BACKLOG.md`, checks for duplicates against existing tasks and projects, classifies each item (task or project), and asks you about anything ambiguous.

## Project Pipeline

```
/launch my-project-name
```

When a project enters the pipeline through `/launch`, it passes through seven stages. Five are evaluation stages: four end at a Go/No-Go gate, and competitive analysis is optional. Then comes a non-blocking technical-spec stage, and a final story-decomposition stage that promotes the project to `active`.

![The /launch pipeline takes a project through seven stages from validate to user stories, with Go/No-Go gates after validate, lean canvas, GTM plan and pre-mortem, and moves its status from idea to evaluating, ready and active.](images/project-pipeline.png)

| Stage | Skill | Output | Gate |
|-------|-------|--------|------|
| 1 | `/validate-project` | Market research and validation brief | Go / No-Go |
| 2 | `/lean-canvas` | Business model viability | Go / No-Go |
| 3 | `/gtm-plan` | Go-to-market strategy | Go / No-Go |
| 4 | `/competitive-analysis` | Competitor landscape | Optional, no gate |
| 5 | `/pre-mortem` | Risk analysis | Go / No-Go |
| 6 | `/spec` | 29-section build-ready spec (WBS, test-first, build and design toolkit) | Build contract (non-blocking) |
| 7 | `/user-stories` | Decomposed buildable stories | Promote to `active` |

Each stage saves a markdown artifact to the project folder. Running `/launch my-project` again resumes at the first stage not yet passed. To skip ahead on purpose, name a stage: `/launch my-project --from gtm`. The valid stages, in order, are `validate`, `lean-canvas`, `gtm`, `competitive`, `pre-mortem`, `spec` and `user-stories`.

## Weekly Review

```
/weekly
```

Compiles a shipping summary, reads your journals for plan-versus-actual patterns, reviews session learnings, and proposes improvements to your workflow. `/weekly quick` condenses it to what finished, what is blocked and the top 3 for next week.

## Quarterly Review

```
/quarterly
```

Scores your OKRs, purges the project pipeline, archives done tasks (previewed first, applied only when you confirm), reviews People pages, refreshes your goals and audits the system. `/quarterly quick` condenses it to OKR scores, projects to archive and the top 3 priorities for next quarter.

## After a long session

Run `/session-review` after substantial work. It saves a structured review of the session (your prompts, the tools and workflows used, what worked, what was missing) to `knowledge/session-reviews/`, where `/weekly` looks for patterns. When a conversation is about to be compacted, the PreCompact hook reminds the assistant to offer one.
