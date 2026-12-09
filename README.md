<div align="center">

![PM Operating System](docs/images/hero-banner.svg)

</div>

<p align="center">
  <a href="https://opensource.org/licenses/MIT"><img src="https://img.shields.io/badge/License-MIT-green" alt="License: MIT"></a>&nbsp;
  <a href="https://github.com/Ninety2UA/pm-operating-system/stargazers"><img src="https://img.shields.io/github/stars/Ninety2UA/pm-operating-system?style=social" alt="GitHub Stars"></a>&nbsp;
  <img src="https://img.shields.io/badge/Python-3.11+-blue?logo=python&logoColor=white" alt="Python 3.11+">
</p>

<p align="center">
  <a href="#overview">Overview</a> &middot;
  <a href="#philosophy">Philosophy</a> &middot;
  <a href="#architecture">Architecture</a> &middot;
  <a href="#features">Features</a> &middot;
  <a href="#quick-start">Quick Start</a> &middot;
  <a href="#what-you-get">What You Get</a> &middot;
  <a href="#usage-examples">Usage</a> &middot;
  <a href="#configuration">Configuration</a>
</p>

---

## Overview

PM Operating System is a Claude Code configuration that gives your AI assistant a structured productivity layer. Instead of starting every session from scratch, your assistant knows your goals, tracks your tasks, evaluates your project ideas through a rigorous pipeline, and learns from each session to make the next one better. It's authored for Claude Code but runs in OpenAI Codex CLI, Cursor, and Google Antigravity via the open Agent Skills standard.

**The workflow is simple:**

1. **Brain dump** into `BACKLOG.md` (no structure needed)
2. **Process** with `/process-backlog` to classify and deduplicate
3. **Evaluate** project ideas through a multi-stage pipeline (`/launch`)
4. **Execute** with daily standups, sprint plans, and weekly reviews
5. **Compound** knowledge across sessions, weeks, and quarters

---

## Philosophy

This project is built on a core insight from Andrej Karpathy's thinking about LLMs: that large language models are best understood not as chatbots, but as the **kernel of a new kind of operating system**.

> *"Think about it more like an operating system."*
>
> -- Andrej Karpathy, [Intro to Large Language Models (2023)](https://www.youtube.com/watch?v=zjkBMFhNj_g)

In his [Stanford talk](https://www.youtube.com/watch?v=c3b-JASoPi0) and subsequent writing, Karpathy describes a future where the LLM sits at the center, orchestrating tools, managing memory, and maintaining context across interactions. The model reads your files, understands your goals, uses tools to take action, and gets better over time.

**PM Operating System implements this vision literally:**

| LLM OS Concept | How It Works Here |
|---|---|
| **Strategic memory** | `GOALS.md` is read every session to prioritize your work |
| **Specialized capabilities** | 32 skills the LLM can invoke (validation, risk analysis, build-ready technical specs, sprint planning, slide generation) plus 1 standalone command (`/analyze`) |
| **Recurring workflows** | Workflow skills (`/morning`, `/weekly`, `/quarterly`, `/process-backlog`, `/launch`, `/write`) for daily, weekly, and quarterly cycles, plus currency watchers (`/cli-watch`, `/repo-watch`) that keep the framework itself current |
| **Autonomous sub-processes** | 3 agents that run in the background (research, evaluation, diagnostics) |
| **Structured tool use** | MCP server with 11 tools for task and project management |
| **Long-term memory** | `knowledge/` compounds from daily journals to quarterly assessments |

The result: each session makes the next one more effective. Your assistant does not start from zero; it starts from everything it has learned about you, your goals, and your work.

---

## Architecture

### System Overview

<div align="center">

![System Overview — BACKLOG.md flows through /process-backlog into Tasks and Projects, managed by the MCP server](docs/images/system-overview.svg)

</div>

### Project Pipeline

When a project enters the pipeline via `/launch`, it passes through seven stages — five evaluation stages (four end at a Go/No-Go gate; competitive analysis is optional), a non-blocking technical-spec stage, and a final story-decomposition stage that promotes the project to active:

<div align="center">

![Project Pipeline — Validate, Lean Canvas, GTM Plan, Competitive, Pre-Mortem, Spec, User Stories](docs/images/project-pipeline.svg)

</div>

> Each stage produces a markdown artifact saved to the project folder. Skip ahead with `/launch my-project --from gtm` (valid stages, in order: `validate`, `lean-canvas`, `gtm`, `competitive`, `pre-mortem`, `spec`, `user-stories`).

### The Compounding Loop

The system learns through three nested feedback loops. Each layer feeds the next.

<div align="center">

![The Compounding Loop — Daily feeds Weekly feeds Quarterly feeds back to Daily](docs/images/compounding-loop.svg)

</div>

---

## Features

| Category | What You Get |
|---|---|
| **Skills** | 32 skills covering ideation, validation, technical spec, planning, execution, communication, and recurring workflows |
| **Commands** | 1 standalone command (`/analyze`); workflow slash-invocations are skills |
| **Agents** | 3 autonomous agents for deep research, batch evaluation, and system diagnostics |
| **MCP Server** | 11 tools with fuzzy deduplication for tasks and projects |
| **Prioritization** | Goal-driven P0-P3 levels tied to your strategic objectives |
| **Pipeline** | Project evaluation with Go/No-Go gates after stages 1, 2, 3 and 5 |
| **Knowledge** | Compounding loops from daily journals to quarterly OKR scoring |
| **Integrations** | Optional: Granola (meetings), Slack (messaging), Perplexity (research) |
| **Portability** | Runs in Codex CLI, Cursor, Antigravity & other Agent-Skills tools — manifest-guarded generated `.agents/skills/`, native subagents, one-command MCP install |

---

## Quick Start

```bash
git clone https://github.com/Ninety2UA/pm-operating-system.git
cd pm-operating-system
./setup.sh
```

`setup.sh` creates your workspace directories (`tasks/`, `projects/`, `knowledge/`, `library/`), walks you through an interactive goals setup, optionally installs Playwright for `/make-slides`, and ends with an explicit automation choice — schedule the currency watchers' report-only runs locally (launchd/Desktop), in the cloud (claude.ai routines, with a disclosure checklist), or skip entirely (the default: nothing runs unattended unless you choose it). MCP server dependencies install automatically on first `uv run`.

Next, populate your goals through a guided conversation:

```
/refresh-goals
```

Then start your first standup:

```
/morning
```

### Manual Setup

```bash
git clone https://github.com/Ninety2UA/pm-operating-system.git
cd pm-operating-system

# Install MCP server dependencies
cd core/mcp && uv sync && cd ../..

# Create workspace
mkdir -p tasks projects knowledge/{research/projects,research/topics,meetings,journals,session-reviews,decisions,people,reference,updates,decks,voice-samples}

# Set your goals
./setup.sh
```

### Prerequisites

| Tool | Version | Required | Install |
|------|---------|----------|---------|
| Python | 3.11+ | Yes | `brew install python@3.13` |
| uv | latest | Yes | `curl -LsSf https://astral.sh/uv/install.sh \| sh` |
| git | any | Yes | `brew install git` |
| Claude Code | latest | Yes | [claude.ai/download](https://claude.ai/download) |
| Node.js / npm | 18+ | For `/make-slides` (Playwright slide rendering) | `brew install node` |
| [gh](https://cli.github.com) | latest | For `/analyze` on GitHub URLs | `brew install gh` |
| [gws](https://github.com/googleworkspace/cli) | latest | For Google Workspace | `brew install googleworkspace-cli` |

---

## What You Get

<details>
<summary><strong>Skills Reference (32 skills — 26 specialized below + 6 daily-workflow commands in the next section)</strong></summary>

<br>

**Ideation and Discovery**

| Skill | Description |
|-------|-------------|
| `/discover-ideas` | Search the web for project ideas and trending opportunities |
| `/research-topic` | Deep research on any topic with web and social media signals |

**Project Evaluation Pipeline**

| Skill | Description |
|-------|-------------|
| `/validate-project` | Research and validate a project idea against market reality |
| `/lean-canvas` | Create a Lean Canvas business model for a project idea |
| `/gtm-plan` | Go-to-market plan with ICP, beachhead segment, and channels |
| `/competitive-analysis` | Map competitor landscape with strengths, gaps, and positioning |
| `/pre-mortem` | Risk analysis that imagines the project has failed and works backward |

**Execution and Planning**

| Skill | Description |
|-------|-------------|
| `/prd` | Generate a Product Requirements Document for a project |
| `/spec` | Synthesize PRD + artifacts into a 29-section build-ready technical spec (pinned tech stack/manifest, file tree, C4 architecture, data model, API, test-first Test List, task→sub-task WBS, AI build-toolkit + design-tooling) — references the PRD, never restates it |
| `/user-stories` | Decompose a PRD into structured user stories with acceptance criteria |
| `/sprint-plan` | Create a weekly sprint plan from current tasks and user stories |
| `/plan-okrs` | Create or refresh measurable OKRs aligned to your goals |
| `/outcome-roadmap` | Generate an outcome-focused roadmap from active projects |
| `/prioritize` | Rank projects or tasks using ICE/RICE frameworks |
| `/spin-up` | Scaffold a project's CLAUDE.md with artifact links, stage, and recommended next skills |

**Analysis and Review**

| Skill | Description |
|-------|-------------|
| `/ab-test` | Analyze A/B test results with statistical rigor |
| `/decision` | Document a decision with structured context, options, and rationale |
| `/session-review` | Capture session learnings, prompts, and patterns for weekly analysis |
| `/refresh-goals` | Review and fill gaps in GOALS.md through conversation |

**Content and Output**

| Skill | Description |
|-------|-------------|
| `/make-slides` | Build 1920x1080 HTML/CSS slide decks with a Playwright render loop (optional push to Google Slides) |
| `/weekly-update` | Draft an outbound stakeholder weekly memo (status, progress, blockers, asks) |

**Integrations**

| Skill | Description |
|-------|-------------|
| `/meeting-sync` | Sync Granola meetings to local knowledge folder |
| `/meeting-prep` | Prepare context for an upcoming meeting from People, transcripts, and tasks |
| `/log-meeting` | Capture a meeting not synced by Granola (1-on-1, interview, one-off, standup) |

**Currency (framework self-maintenance)**

| Skill | Description |
|-------|-------------|
| `/cli-watch` | Platform watcher — classify Claude Code / Anthropic changes since the last baseline into a dated decision report (report-only is schedulable; `full` is owner-run) |
| `/repo-watch` | Ecosystem watcher — per-repo adopt/adapt/skip candidate lines over the registered external repos (seeded with the six from the ecosystem-mining pass) |

</details>

<details>
<summary><strong>Slash Commands (7 total — 6 skills + 1 standalone)</strong></summary>

<br>

| Command | Description | Usage |
|---------|-------------|-------|
| `/morning` | Daily standup with meeting sync, top tasks, pipeline, OKRs, and journal save | `/morning` or `/morning quick` |
| `/weekly` | Weekly review with plan-vs-actual analysis, session patterns, and learning extraction | `/weekly` or `/weekly quick` |
| `/quarterly` | Quarterly review: OKR scoring, project purge, done-task archive (previewed, applied on your confirmation), people-page review, goals refresh, system audit | `/quarterly` or `/quarterly quick` |
| `/process-backlog` | Process BACKLOG.md with duplicate detection against existing tasks and projects | `/process-backlog` |
| `/launch` | Full evaluation pipeline with Go/No-Go gates after stages 1, 2, 3 and 5 | `/launch my-project` or `/launch my-project --from gtm` |
| `/write` | Generate content (blog posts, emails, social) in your authentic voice | `/write blog-post AI trends` |
| `/analyze` | Deep compatibility analysis of an external repo/resource against our system | `/analyze https://github.com/owner/repo` or `/analyze ./local/path` |

</details>

<details>
<summary><strong>Agents Reference (3 agents)</strong></summary>

<br>

| Agent | Description | When to Use |
|-------|-------------|-------------|
| **deep-research** | Multi-source background research using Perplexity. Saves briefs to knowledge/research/. | When you need thorough investigation of a topic, market, or technology |
| **batch-evaluator** | Parallel project evaluation with comparative ranking across 5 criteria. | When you have multiple project ideas to evaluate at once |
| **system-health** | Diagnostic scan of tasks, projects, goals, and backlog for issues. | When things feel off and you want a system-wide health check |

</details>

---

## Project Structure

```
pm-operating-system/
|
|-- .claude/
|   |-- skills/                  32 skills
|   |   |-- morning/SKILL.md
|   |   |-- weekly/SKILL.md
|   |   |-- launch/SKILL.md
|   |   |-- prd/SKILL.md
|   |   |-- spec/SKILL.md
|   |   |-- validate-project/SKILL.md
|   |   +-- ...                  (24 more)
|   |
|   |-- commands/                1 standalone slash command
|   |   +-- analyze.md
|   |
|   |-- agents/                  3 autonomous agents
|   |   |-- deep-research.md
|   |   |-- batch-evaluator.md
|   |   +-- system-health.md
|   |
|   |-- hooks/
|   |   |-- init-workspace.sh    SessionStart bootstrap (wired in settings.json)
|   |   +-- report-only-guard.sh PreToolUse backstop for scheduled watcher runs (wired by hand, local only)
|   |
|   |-- settings.json            Hook wiring (committed)
|   +-- settings.local.json      Per-user permissions + plugin enablement (gitignored)
|
|-- core/
|   |-- mcp/                     manager-ai MCP server (11 tools + dedup)
|   +-- CODING_STANDARDS.md      Review criteria for core/ (validator-check contract, guard floors, tests must be able to fail)
|
|-- library/                     Reusable artifact catalog
|-- AGENTS.md                    AI assistant instructions
|-- CLAUDE.md                    Project context
|-- .mcp.json                    MCP server manifest
|
|-- knowledge/                   Long-term memory (per-user, gitignored)
|-- tasks/                       Active tasks (per-user, gitignored)
|-- projects/                    Project pipeline (per-user, gitignored)
|-- GOALS.md                     Your personal goals (per-user, gitignored)
|-- BACKLOG.md                   Raw capture inbox (per-user, gitignored)
|
|-- README.md                    This file
|-- CONTRIBUTING.md              The three PR gates + the docs/ PR rule
|-- LICENSE
|-- docs/                        GitHub Pages site + capabilities.md, data-handling.md, ledger/
+-- setup.sh                     Interactive goals setup
```

---

## Usage Examples

### Morning Standup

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

### Processing Your Backlog

```
/process-backlog
```

The processor reads every item in `BACKLOG.md`, checks for duplicates against existing tasks and projects, classifies each item (task vs. project), and asks for clarification on anything ambiguous.

### Launching a Project Through the Pipeline

```
/launch my-project-name
```

Runs the full pipeline with a Go/No-Go gate after each gated stage (1, 2, 3, 5), an optional competitive analysis (4), a non-blocking technical-spec stage (6), and a final decomposition stage that promotes the project to `active`:

| Stage | Skill | Output | Gate |
|-------|-------|--------|------|
| 1 | `/validate-project` | Market research and validation brief | Go / No-Go |
| 2 | `/lean-canvas` | Business model viability | Go / No-Go |
| 3 | `/gtm-plan` | Go-to-market strategy | Go / No-Go |
| 4 | `/competitive-analysis` | Competitor landscape | Optional, no gate |
| 5 | `/pre-mortem` | Risk analysis | Go / No-Go |
| 6 | `/spec` | 29-section build-ready spec (WBS + test-first + build/design toolkit) | Build contract (non-blocking) |
| 7 | `/user-stories` | Decomposed buildable stories | Promote to `active` |

Skip ahead: `/launch my-project --from spec`

### Weekly Review

```
/weekly
```

Compiles a shipping summary, reads journals for plan-vs-actual patterns, reviews session learnings, and proposes improvements to your workflow.

---

## Configuration

### MCP Server (Required)

The manager-ai MCP server provides 11 tools for task and project management. It is wired up in the committed `.mcp.json` at the repo root — `setup.sh` installs the dependencies and you are good to go:

```json
{
  "mcpServers": {
    "manager-ai": {
      "command": "uv",
      "args": ["--directory", "./core/mcp", "run", "server.py"],
      "env": {
        "MANAGER_AI_BASE_DIR": "."
      }
    }
  }
}
```

<details>
<summary><strong>MCP Tools Reference (11 tools)</strong></summary>

<br>

| Tool | Description |
|------|-------------|
| `list_tasks` | Query tasks with filters (priority, status, category) — flags clipped bodies, lists files it could not parse |
| `get_task_summary` | Priority/category/status counts with time estimates |
| `check_priority_limits` | Alerts if P0 > 3 or P1 > 7 |
| `prune_completed_tasks` | Preview the done tasks older than 30 days that would be archived; moves them only on an explicit `confirm: true` |
| `list_projects` | Query projects with filters (status, priority, category) — flags clipped bodies, lists files it could not parse |
| `get_pipeline_status` | Count of projects at each pipeline stage |
| `get_project_artifacts` | Check which evaluation artifacts exist |
| `get_project_summary` | Aggregate project stats and artifact coverage |
| `get_system_status` | Full dashboard (tasks + projects + backlog) |
| `get_watcher_status` | Currency watcher status — last report, days since, undecided candidates |
| `process_backlog_with_dedup` | Deduplicate backlog items against existing work |

</details>

### Use with Other AI Tools (Codex CLI, Cursor, Antigravity)

This system isn't Claude-only. It's built on three open standards, so it runs in **OpenAI Codex CLI**, **Cursor**, **Google Antigravity**, and other conformant tools with no rewrite:

- **Skills** — all 32 skills (plus the 3 agents and the `analyze` command) generate to a committed `.agents/skills/` tree these tools read natively.
- **Instructions** — `AGENTS.md` is the shared, tool-neutral operating manual; `CLAUDE.md` is just the thin Claude-specific overlay.
- **Tools** — the `manager-ai` MCP server works in every host.

The 3 agents also emit as **native subagents** for Cursor (`.cursor/agents/`) and Codex (`.codex/agents/`). Wire the MCP server into any tool with one command (dry-run by default, backs up first):

```bash
uv run core/scripts/install_for.py --tool cursor --apply   # or codex / antigravity / all
```

Adapters are regenerated with `uv run core/scripts/build_adapters.py`. Every build writes `.agents/skills.lock.json` — a manifest of generated paths and content hashes — and refuses to overwrite or remove any file it cannot prove it generated (`--force` overrides). The validator's check 38 runs the same `--check`, which stays red on drift, an orphan, or a stale manifest until the file is moved or the build is forced. Full per-tool setup: **[docs/portability.md](docs/portability.md)**.

### Optional Integrations

These integrations are optional but unlock powerful capabilities. Install whichever ones you need.

<details>
<summary><strong>Perplexity (AI-Powered Research)</strong></summary>

<br>

Powers the research capabilities of `/validate-project`, `/competitive-analysis`, `/research-topic`, `/discover-ideas`, and `/gtm-plan`. Without Perplexity, these skills will not have access to live web data.

Uses the [official Perplexity MCP server](https://github.com/perplexityai/modelcontextprotocol) (`@perplexity-ai/mcp-server`).

**1. Get your API key** from the [Perplexity API Portal](https://www.perplexity.ai/account/api/group).

**2. Install** using the official [Claude Code install command](https://github.com/perplexityai/modelcontextprotocol#claude-code):

```bash
claude mcp add perplexity --env PERPLEXITY_API_KEY="your_key_here" -- npx -y @perplexity-ai/mcp-server
```

Add `-s user` before `--env` to register at user scope (available in every Claude Code project, not just the directory where you ran the command).

**Available tools:**

| Tool | Purpose | Cost | Speed |
|------|---------|------|-------|
| `perplexity_search` | Finding URLs, facts, recent news | ~$0.04 | Fast |
| `perplexity_ask` | Quick AI-answered questions with citations | ~$0.03 | Fast |
| `perplexity_research` | In-depth multi-source investigation | ~$0.40 | 30s+ |
| `perplexity_reason` | Complex analysis with step-by-step logic | ~$0.40 | 30s+ |

</details>

<details>
<summary><strong>Slack (Team Messaging)</strong></summary>

<br>

Post standups to channels, read message history, search across workspaces, and draft announcements. Used by `/morning`, `/weekly`, and `/write` commands.

**Install** — use the Claude Code plugin (recommended):

```
/plugin install slack
```

This installs the Slack MCP server **and** high-level skills like `/slack:summarize-channel`, `/slack:find-discussions`, and `/slack:standup`.

You will be prompted to authenticate via OAuth on first use.

**Available tools:** `slack_send_message`, `slack_read_channel`, `slack_search_public`, `slack_search_channels`, `slack_read_thread`, and more.

</details>

<details>
<summary><strong>Granola (Meeting Sync)</strong></summary>

<br>

Syncs meeting notes and transcripts from [Granola](https://granola.ai) into `knowledge/meetings/`. Used by the `/meeting-sync` skill during your morning standup.

**Prerequisites:**
- Granola desktop app installed
- Granola paid plan (required for MCP access)

**Configure** — the Granola entry is already wired up in `.mcp.json` (HTTP MCP at `https://mcp.granola.ai/mcp`). You will be prompted to authenticate on first use. See [Granola MCP setup guide](https://www.granola.ai/blog/granola-mcp) for details.

**Usage:** Run `/meeting-sync` during your morning standup or anytime to pull in recent meetings.

**Available tools (post-authentication):** `list_meetings`, `get_meetings`, `get_meeting_transcript` (paid plans), `list_meeting_folders` (paid plans), `query_granola_meetings`. Auth tools (`authenticate`, `complete_authentication`) are exposed only until first successful auth.

</details>

<details>
<summary><strong>Google Workspace (gws CLI)</strong></summary>

<br>

Gmail and Calendar integration for enriching `/meeting-prep` with email history, checking your calendar in `/morning`, and searching past correspondence.

Source: [github.com/googleworkspace/cli](https://github.com/googleworkspace/cli) (official Google Workspace CLI).

**Install:**

```bash
# macOS (Homebrew)
brew install googleworkspace-cli

# npm
npm install -g @googleworkspace/cli

# From source (Cargo)
cargo install --git https://github.com/googleworkspace/cli --locked
```

**Authenticate:**

Requires the [`gcloud` CLI](https://cloud.google.com/sdk/docs/install) for the initial setup.

```bash
gws auth setup   # walks through Google Cloud project config (one-time)
gws auth login   # subsequent logins
```

Credentials are encrypted at rest (AES-256-GCM) and stored under `~/.config/gws/`.

**Example commands:**

```bash
# List recent emails
gws gmail users messages list --params '{"userId": "me", "maxResults": 10}'

# Check today's calendar
gws calendar events list --params '{"calendarId": "primary", "timeMin": "2026-04-06T00:00:00Z", "timeMax": "2026-04-06T23:59:59Z"}'
```

> **Note:** `gws` is a CLI tool, not an MCP server. The AI assistant calls it via shell commands.

</details>

### Customization

| What | How |
|------|-----|
| Add a skill | Create `.claude/skills/<name>/SKILL.md` with frontmatter (`name`, `description`). Descriptions should enumerate explicit trigger phrases so Claude auto-invokes reliably. Then run `uv run core/scripts/build_adapters.py` and commit the regenerated `.agents/` tree and `.agents/skills.lock.json` together with the source. |
| Add an agent | Create `.claude/agents/<name>.md` with frontmatter (`name`, `description`, `model`, `tools`) |
| Change behavior | Edit `AGENTS.md` to modify prioritization rules, categories, or interaction style |
| Add MCP server | Edit `.mcp.json` at the repo root |

---

## Framework Self-Audit

The framework validates itself. After any change to skills, agents, hooks, MCP tools, or the workspace contract, run:

```bash
uv run core/scripts/validate.py
```

Inline `# /// script` metadata auto-installs `pyyaml`, so no venv setup is needed.

**57 deterministic checks** span the entire framework:

| Category | What it catches |
|---|---|
| **Frontmatter** | Missing/malformed `name`, `description`, `tools`, `model`, `status`, `priority`, `category` on skills, agents, commands, projects, tasks, and memory files; a skill or command `description` over the Agent Skills cap of 1,024 characters; a skill named like a Claude Code command or bundled skill |
| **Cross-references** | Broken markdown links and `#heading` anchors that name no heading in their target, orphan `references/` files, skill references to missing skills, tool references to tools that don't exist, tools an agent or skill names but is not granted (a warning), and a template two skills share by copy that has drifted apart |
| **Ledger contract** | Every verdict in a ledger table is one the same ledger declares in its row contract |
| **Registry parity** | Bidirectional: every skill/command/agent on disk must appear in `CLAUDE.md`, and every entry in `CLAUDE.md` must exist on disk |
| **MCP integrity** | `.mcp.json` servers reachable, declared tools match `server.py` registrations, each tool has a dispatch branch wired up |
| **Workspace shape** | `AGENTS.md` workspace tree matches reality; `init-workspace.sh` scaffolds the documented paths |
| **Pipeline conformance** | Projects at `evaluating`/`ready`/`active` have the expected artifacts (validation brief, pre-mortem, PRD, user stories) — reported as warnings, not failures |
| **External deps** | Skills that need `npm`, `gh`, `gws`, etc. flag missing CLIs as warnings |
| **Hygiene** | Tracked `.DS_Store` / `node_modules`, `TODO`/`FIXME` markers in shipped docs, stale lock files outside `.gitignore`, a UTF-8 BOM at the top of any framework markdown or doc file (Claude Code silently ignores such files), hardcoded user paths in the validator itself |
| **Tracked-tree hygiene** | Files the repository's own ignore rules cover but git still tracks — an ignore rule has no effect on a file already in the index, so the rule reads as enforced while the file ships to every clone — plus tracked symlinks and pairs of tracked paths that collide under case folding. Both checks read the git index rather than the filesystem, and both evaluate only the repository's own rules, never the user's global exclude file, so the answer is the same on every machine |
| **Model currency** | No framework file references a retired model ID; every skill, agent, and command carries a deliberate `model:` assignment (a pin or explicit `inherit`) |
| **Degradation coverage** | Every adopted Claude-native capability that lands in a generated body ships a degradation rule (a fenced fallback or a renderer mapping), so the portable `.agents/skills/` tree stays free of Claude-only tokens |
| **Secret hygiene** | Blocking scan of tracked, portfolio-public artifacts (`docs/ledger/`, `docs/capabilities.md`, `core/watchers/`) for credential-shaped strings, plus a warn-class lint over the skill, agent, and command catalog for prose that tells an agent to read a credential-shaped path — a read the report-only guard would deny — both with an inline `# secret-scan: allow` escape |
| **Automation guard** | The committed-but-unwired report-only guard hook never trips the orphan-hook scan; local `settings.local.json` wiring is validated only when present, and a wired guard that declares a `timeout` below 600 s draws a warning — a timed-out `PreToolUse` hook is cancelled and the tool call proceeds, so the guard's own stall budget must be what denies |
| **Runtime** | `setup.sh` + hooks pass `bash -n`; MCP server imports cleanly and actually starts |
| **Backup coverage** | Warns when the framework cannot be recreated from its remote — no `origin`, or `main` ahead of its upstream — so a local-only copy never passes as backed up |
| **Adapter manifest** | Generated `.agents/skills/`, `.codex/agents/`, and `.cursor/agents/` trees match the `.claude/` source, and `.agents/skills.lock.json` matches the generated bytes, reported as `missing`, `orphan`, `stale`, `leftover`, `manifest`, `symlink` (a generated path that is or runs through a symlink, which the build never writes through), or `spec` (a generated skill the Agent Skills spec rejects; the one key kept on purpose is top-level `argument-hint`, VS Code's slash-command hint, which the reference validator does not list) verdicts |

**Exit codes:** `0` clean, `1` findings, `2` missing `pyyaml` (should not happen thanks to inline deps) or an option the validator does not know (a typo never runs as a clean pass). Warnings (non-blocking) are reported separately and never affect the exit code. The documented warn classes are listed once, in `CLAUDE.md` §Framework Self-Audit (`tool-grant`, for one, is a skill whose `allowed-tools` leaves out a tool its body uses, which costs a permission prompt; on an agent the tool cannot run at all, so grant it or reword the mention); green means zero failures with warnings only in those classes; a warning in any other class is drift to fix. Pass `--staleness-report` for a local-only, warn-only pass over gitignored data, in seven sections: project specs that name retired model IDs, watcher reports older than 14 days, projects whose Progress Log never records their status, archived or paused projects with no `shelved.md` write-up, decision records whose `amends:`/`amended_by:` pointer is one-way or dangling or whose revisit date has passed, unfilled template placeholders under `projects/` and `tasks/` (code spans and fenced blocks are masked first, so a template shown as an example is not a finding), and synthesized artifacts (session reviews, weekly and quarterly summaries) whose `sources:` pointer is missing or names a file that no longer exists.

Run it before any PR. The validator is also the canonical answer to "is my framework healthy?" — drift accumulates, and the earlier you catch it the cheaper it is to fix.

The validator is one of three deterministic gates. The other two are the pytest suite — `uv run --with pytest --with pyyaml pytest core/scripts/tests/ -q`, covering the validator checks, the adapter build, the currency helpers, and the guard drill — and `uv run core/scripts/build_adapters.py --check`. [CONTRIBUTING.md](CONTRIBUTING.md) lists all three with their pass conditions; [core/CODING_STANDARDS.md](core/CODING_STANDARDS.md) holds the criteria a review of `core/` cites, including the rule that every framework test must be able to fail. Claude Code's own `claude plugin validate .` is a complementary frontmatter check the validator does not run.

## Staying current

The framework keeps itself at the current Anthropic state of the art rather than drifting a generation behind between manual catch-ups.

<div align="center">

![Staying Current — releases and external repos flow through the watchers into a dated decision report, an owner adopt/adapt/skip decision, and a transactional baseline advance](docs/images/staying-current.svg)

</div>

- **Model and effort tiers.** Every skill, agent, and command carries a deliberate `model:` assignment (and `effort:` where supported) — mechanical work runs on cheaper models, judgment work inherits the session model or pins higher. The adapter generator maps or omits these per host (Codex tiers, Cursor's verified model set), so the portable tree never leaks a raw model ID.
- **Two currency watchers.** `/cli-watch` tracks Claude Code / Anthropic releases; `/repo-watch` tracks a registry of external agent frameworks (seeded with the six analyzed in [`docs/ledger/`](docs/ledger/)). Both read a baseline, fetch only the delta, and write a dated report classifying each change — adopting anything is always a separate, owner-gated step. Every report carries a self-attested egress-receipts table (one row per fetch: defanged URL, purpose, outcome, size) that reconciles against the guard's local log, and a recovery table that covers a wave whose PR closed unmerged. The baseline advances transactionally only after adopted work is committed.
- **Least-privilege automation.** Scheduled watcher runs are report-only by construction: a restricted tool profile (deny Bash and mutating MCP, fence writes to `knowledge/currency/`, pin fetch egress) plus a defense-in-depth `PreToolUse` guard that narrows writes further to the run lock and today's report. `setup.sh` offers automation as an explicit first-run choice — local, cloud, hybrid, or skip — with each home's true enforcement guarantee disclosed, including what the cloud home loses (a stateless clone, no local MCP servers, no guard unless wired there). A non-interactive run selects skip. Nothing runs unattended unless you choose it.
- **Currency visibility.** The `get_watcher_status` MCP tool and a step in `/morning` and `/weekly` surface how current the framework is — days since each watcher last ran, undecided candidates awaiting your decision.
- **Verified capability baseline.** [`docs/capabilities.md`](docs/capabilities.md) records the current Claude Code capability surface (models, effort, workflows, scheduling, hooks) verified against live documentation — last re-verified 2026-09-11 at Claude Code v2.1.268, with Opus 5 and Fable 5.1 on the roster — and is the platform watcher's baseline. Each full-mode wave re-verifies it.

### Hardened automation path

The unattended path is wrapped in five independent layers — a restricted tool profile, a write fence, an egress pin, a fail-closed `PreToolUse` guard, and defang on ingestion — so every fetched byte is neutralized before it can reach a report:

<div align="center">

![Defense in depth — restricted tool profile, write fence, egress pin, fail-closed PreToolUse guard, and a report-only watcher run at the center; defang, validator enforcement, and adversarial hardening alongside](docs/images/automation-guard.svg)

</div>

- **Fail-closed guard.** The `PreToolUse` guard parses tool calls with a real JSON parser and denies on any doubt — schemeless URLs, path traversal, credential-store reads (matched case-insensitively), a tool field carrying a line break, path-less or out-of-project `Read`/`Grep`/`Glob`, any write that is not the run lock or today's report, unexpected exits — rather than allowing on error. Every external step runs under a 10-second stall budget and `TERM`/`HUP`/`INT` are trapped into the same deny path, so a hung or killed guard blocks the call instead of being skipped. Allowed fetches are logged by full URL with secret-shaped query and fragment parameters redacted.
- **Defang on ingestion.** Web content fetched by the watchers is neutralized before it lands in a report: links, autolinks, code-fence info strings, reference definitions, and HTML blocks are all defused so a malicious changelog can't smuggle instructions to the next session that reads the report.
- **Adversarially reviewed.** The guard and defang layers went through nine rounds of adversarial review — each round attempting fresh bypasses (GFM tables, block interrupters, balanced-bracket links, control-character escapes) until a full round produced no new findings.
- **Validator-enforced.** Checks 39–57 keep the roster current and tiered, every framework file BOM-free, the guard wired without a fail-open timeout, the secret scan green, the degradation rules present, the catalog free of secret-bypass instructions, the tracked tree free of ignored files, symlinks and case collisions, and the remote a full backup — the hardening can't silently rot. Every subprocess the validator spawns is time-bounded and reports its own timeout by name, so a hung binary can never read as a check that passed.

---

## Contributing

Contributions are welcome. Please:

- Do not include personal information in commits — what counts, and where personal data may live, is in [docs/data-handling.md](docs/data-handling.md)
- Keep additions generic and configurable
- Follow the existing patterns for skills, commands, and agents; changes under `core/` follow [core/CODING_STANDARDS.md](core/CODING_STANDARDS.md)
- After editing anything under `.claude/skills`, `.claude/agents`, or `.claude/commands`, run `uv run core/scripts/build_adapters.py` and commit the regenerated `.agents/`, `.codex/`, `.cursor/` trees and `.agents/skills.lock.json` in the same commit
- Include documentation for new features
- Test that `setup.sh` still works after your changes
- Give every PR its two disclosure lines — whether the change touches a security-relevant surface, and whether an AI agent wrote any of it (named by its tool and any subagent, never by model). Report a vulnerability privately through the Security tab instead of a public issue; the reporting path, the checks that run, and the trust model behind installed skills are in [SECURITY.md](SECURITY.md)
- **Run all three gates before opening a PR:** `uv run core/scripts/validate.py` must end `✓ ALL CHECKS PASS`, `uv run core/scripts/build_adapters.py --check` must exit 0, and `uv run --with pytest --with pyyaml pytest core/scripts/tests/ -q` must pass — quote their output in the PR. The full gate list, and the intent-paragraph plus screenshot rule for `docs/`-facing PRs, is in [CONTRIBUTING.md](CONTRIBUTING.md)

---

## License

MIT — open source, free to use for any purpose. See [LICENSE](LICENSE) for details.

---

## Acknowledgments

- **[Andrej Karpathy](https://karpathy.ai/)** for the "LLM OS" vision that inspired this project's architecture. His [Intro to Large Language Models](https://www.youtube.com/watch?v=zjkBMFhNj_g) talk and [Stanford CS229](https://www.youtube.com/watch?v=c3b-JASoPi0) lectures articulate the idea that LLMs are best understood as operating system kernels, not chatbots.
- **[Aman Khan](https://github.com/amanaiproduct)** for the original personal-os framework that this project builds upon.
