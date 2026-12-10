# Skills, commands, agents and MCP tools

Everything PM OS gives the assistant: 32 skills, 7 slash commands, 3 agents and the 11 tools of the manager-ai MCP server.

## At a glance

| Category | What You Get |
|---|---|
| **Skills** | 32 skills covering ideation, validation, technical spec, planning, execution, communication and recurring workflows |
| **Commands** | 7 slash commands: 6 workflow skills plus `/analyze`, the one standalone command |
| **Agents** | 3 autonomous agents for deep research, batch evaluation and system diagnostics |
| **MCP Server** | 11 tools with fuzzy deduplication for tasks and projects |
| **Prioritization** | Goal-driven P0 to P3 levels tied to your strategic objectives |
| **Pipeline** | Project evaluation with Go/No-Go gates after stages 1, 2, 3 and 5 |
| **Knowledge** | Compounding loops from daily journals to quarterly OKR scoring |
| **Integrations** | Optional: Granola (meetings), Slack (messaging), Perplexity (research), Google Workspace (`gws`) |
| **Portability** | Runs in Codex CLI, Cursor, Antigravity and other Agent Skills tools, with a manifest-guarded generated `.agents/skills/` tree, native subagents and a one-command MCP install |

The registry that names every skill, command and agent is `CLAUDE.md`; the validator checks that it matches what is on disk ([Framework Self-Audit](self-audit.md)).

## Skills Reference

32 skills: the 26 specialized skills below, plus the 6 workflow skills listed under [Slash Commands](#slash-commands).

### Ideation and Discovery

| Skill | Description |
|-------|-------------|
| `/discover-ideas` | Search the web for project ideas and trending opportunities |
| `/research-topic` | Deep research on any topic with web and social media signals |

### Project Evaluation Pipeline

| Skill | Description |
|-------|-------------|
| `/validate-project` | Research and validate a project idea against market reality |
| `/lean-canvas` | Create a Lean Canvas business model for a project idea |
| `/gtm-plan` | Go-to-market plan with ICP, beachhead segment, and channels |
| `/competitive-analysis` | Map competitor landscape with strengths, gaps, and positioning |
| `/pre-mortem` | Risk analysis that imagines the project has failed and works backward |

[Workflows](workflows.md#project-pipeline) shows how `/launch` runs these in order.

### Execution and Planning

| Skill | Description |
|-------|-------------|
| `/prd` | Generate a Product Requirements Document for a project |
| `/spec` | Synthesize the PRD and other artifacts into a 29-section build-ready technical spec (pinned tech stack and manifest, file tree, C4 architecture, data model, API, test-first Test List, task to sub-task WBS, AI build toolkit and design tooling). It references the PRD and never restates it |
| `/user-stories` | Decompose a PRD into structured user stories with acceptance criteria |
| `/sprint-plan` | Create a weekly sprint plan from current tasks and user stories |
| `/plan-okrs` | Create or refresh measurable OKRs aligned to your goals |
| `/outcome-roadmap` | Generate an outcome-focused roadmap from active projects |
| `/prioritize` | Rank projects or tasks using ICE/RICE frameworks |
| `/spin-up` | Scaffold a project's CLAUDE.md with artifact links, stage, and recommended next skills |

### Analysis and Review

| Skill | Description |
|-------|-------------|
| `/ab-test` | Analyze A/B test results with statistical rigor |
| `/decision` | Document a decision with structured context, options, and rationale |
| `/session-review` | Capture session learnings, prompts, and patterns for weekly analysis |
| `/refresh-goals` | Review and fill gaps in GOALS.md through conversation |

### Content and Output

| Skill | Description |
|-------|-------------|
| `/make-slides` | Build 1920x1080 HTML/CSS slide decks with a Playwright render loop (optional push to Google Slides) |
| `/weekly-update` | Draft an outbound stakeholder weekly memo (status, progress, blockers, asks) |

### Integrations

| Skill | Description |
|-------|-------------|
| `/meeting-sync` | Sync Granola meetings to local knowledge folder |
| `/meeting-prep` | Prepare context for an upcoming meeting from People, transcripts, and tasks |
| `/log-meeting` | Capture a meeting not synced by Granola (1-on-1, interview, one-off, standup) |

Setup for each integration: [Optional Integrations](integrations.md).

### Currency (framework self-maintenance)

| Skill | Description |
|-------|-------------|
| `/cli-watch` | Platform watcher: classifies Claude Code and Anthropic changes since the last baseline into a dated decision report (report-only runs can be scheduled; `full` is run by you) |
| `/repo-watch` | Ecosystem watcher: writes adopt, adapt or skip candidate lines per repository over the registered external repositories (seeded with the six from the ecosystem-mining pass) |

[Staying current](staying-current.md) explains how the two watchers work.

## Slash Commands

7 in total: 6 workflow skills and 1 standalone command.

| Command | Description | Usage |
|---------|-------------|-------|
| `/morning` | Daily standup with meeting sync, top tasks, pipeline, OKRs, and journal save | `/morning` or `/morning quick` |
| `/weekly` | Weekly review with plan-vs-actual analysis, session patterns, and learning extraction | `/weekly` or `/weekly quick` |
| `/quarterly` | Quarterly review: OKR scoring, project purge, done-task archive (previewed, applied on your confirmation), people-page review, goals refresh, system audit | `/quarterly` or `/quarterly quick` |
| `/process-backlog` | Process BACKLOG.md with duplicate detection against existing tasks and projects | `/process-backlog` |
| `/launch` | Full evaluation pipeline with Go/No-Go gates after stages 1, 2, 3 and 5 | `/launch my-project` or `/launch my-project --from gtm` |
| `/write` | Generate content (blog posts, emails, social) in your authentic voice | `/write blog-post AI trends` |
| `/analyze` | Deep compatibility analysis of an external repo/resource against our system | `/analyze https://github.com/owner/repo` or `/analyze ./local/path` |

[Workflows](workflows.md) walks through the daily, weekly and quarterly commands.

## Agents Reference

| Agent | Description | When to Use |
|-------|-------------|-------------|
| **deep-research** | Multi-source background research using Perplexity. Saves briefs to `knowledge/research/`. | When you need thorough investigation of a topic, market, or technology |
| **batch-evaluator** | Parallel project evaluation with comparative ranking across 5 criteria. | When you have multiple project ideas to evaluate at once |
| **system-health** | Diagnostic scan of tasks, projects, goals, and backlog for issues. | When things feel off and you want a system-wide health check |

In Cursor and Codex the agents also run as native subagents: [Native subagents](portability.md#native-subagents-cursor--codex).

## MCP Tools Reference

The manager-ai MCP server (`core/mcp/server.py`) provides these 11 tools. [Installation](installation.md#mcp-server) covers how it is wired.

| Tool | Description |
|------|-------------|
| `list_tasks` | Query tasks with filters (priority, status, category); flags clipped bodies and lists files it could not parse |
| `get_task_summary` | Priority/category/status counts with time estimates |
| `check_priority_limits` | Alerts if P0 > 3 or P1 > 7 |
| `prune_completed_tasks` | Preview the done tasks older than 30 days that would be archived; moves them only on an explicit `confirm: true` |
| `list_projects` | Query projects with filters (status, priority, category); flags clipped bodies and lists files it could not parse |
| `get_pipeline_status` | Count of projects at each pipeline stage |
| `get_project_artifacts` | Check which evaluation artifacts exist |
| `get_project_summary` | Aggregate project stats and artifact coverage |
| `get_system_status` | Full dashboard (tasks + projects + backlog) |
| `get_watcher_status` | Currency watcher status: last report, days since, undecided candidates |
| `process_backlog_with_dedup` | Deduplicate backlog items against existing work |
