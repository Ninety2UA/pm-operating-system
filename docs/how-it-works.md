# How PM OS works

The idea behind PM OS, how work moves from capture to tracked tasks and projects, and how each session builds on the last.

## Philosophy

PM OS is built on Andrej Karpathy's view of a large language model as the kernel of a new kind of operating system.

> *"Think about it more like an operating system."*
>
> -- Andrej Karpathy, [Intro to Large Language Models (2023)](https://www.youtube.com/watch?v=zjkBMFhNj_g)

In his [Stanford talk](https://www.youtube.com/watch?v=c3b-JASoPi0) and later writing, Karpathy describes a future where the LLM sits at the center, orchestrating tools, managing memory and keeping context across interactions. The model reads your files, understands your goals, uses tools to act, and gets better over time.

PM OS maps each part of that idea onto a file or folder:

| LLM OS Concept | How It Works Here |
|---|---|
| **Strategic memory** | `GOALS.md` is read every session to prioritize your work |
| **Specialized capabilities** | 32 skills the LLM can invoke (validation, risk analysis, build-ready technical specs, sprint planning, slide generation) plus 1 standalone command (`/analyze`) |
| **Recurring workflows** | Workflow skills (`/morning`, `/weekly`, `/quarterly`, `/process-backlog`, `/launch`, `/write`) for daily, weekly and quarterly cycles, plus currency watchers (`/cli-watch`, `/repo-watch`) that keep the framework itself current |
| **Autonomous sub-processes** | 3 agents that run in the background (research, evaluation, diagnostics) |
| **Structured tool use** | MCP server with 11 tools for task and project management |
| **Long-term memory** | `knowledge/` compounds from daily journals to quarterly assessments |

Each session starts from what the assistant has recorded about you, your goals and your work. [Skills](skills.md) lists every skill, command, agent and tool.

## System Overview

![You work in a coding-agent host that loads AGENTS.md, runs the 32 skills and 3 agents, reaches optional integrations, and calls the local manager-ai MCP server, while the skills and the server work on the plain markdown workspace.](images/system-overview.png)

Everything starts as a raw note in `BACKLOG.md`. `/process-backlog` checks each item for duplicates against existing work, then files it. A single outcome of under about 2 hours becomes a task in `tasks/`; multi-step or exploratory work becomes a project in `projects/<name>/`, which moves from idea through evaluation to active. The manager-ai MCP server reads both folders and gives every skill the same view of them: filtered lists, priority limits, pipeline counts and duplicate checks. [Workflows](workflows.md) shows each step from the command side.

## The Compounding Loop

![The compounding loop: capture, process-backlog, morning, the work and session-review, weekly and quarterly, around knowledge and GOALS.md](images/hero.png)

The system learns through three nested feedback loops, and each layer feeds the next:

- Each day, `/morning` reads yesterday's journal and your goals, picks the top 5 tasks and one project to advance, and saves today's plan to `knowledge/journals/`. Work during the day lands in tasks and projects, and `/session-review` records what a substantial session taught.
- Each week, `/weekly` compares the journals' plans with what shipped, reads the session reviews for patterns, and proposes changes to how you work.
- Each quarter, `/quarterly` scores your OKRs, purges stale projects and refreshes `GOALS.md`, which the next `/morning` reads.

`knowledge/` and `GOALS.md` sit at the center: each loop writes to them, and the next loop starts from what is there.
