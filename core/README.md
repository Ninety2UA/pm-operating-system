# Task Management System with MCP Server

A reusable task management system for AI assistants (Claude, GPT, etc.) with intelligent deduplication and organization.

## Core Features

- **Smart Backlog Processing**: Automatically detects duplicates and ambiguous items
- **Task Organization**: Categories, priorities, and status tracking
- **CRM Integration**: Manage contacts alongside tasks
- **MCP Server**: Reliable tool interface for AI assistants
- **Configurable**: Customize categories, priorities, and workflows

## Quick Start

The repo's top-level `setup.sh` handles the full install. If you want to run the MCP server standalone:

```bash
cd core/mcp
uv sync
uv run server.py
```

The MCP server is wired into the project's `.mcp.json` at the repo root. Claude Code launches it automatically on session start. Tell your assistant:

```
"Read AGENTS.md for instructions on managing my tasks"
```

## System Architecture

```
pm-operating-system/
├── core/mcp/
│   └── server.py           # MCP server with deduplication
├── tasks/                  # Individual task files
├── projects/               # Project ideas and pipeline
├── knowledge/              # Research, journals, meetings, people
├── library/                # Reusable artifacts catalog
├── BACKLOG.md             # Unstructured notes
├── AGENTS.md              # AI instructions
└── GOALS.md               # Strategic goals and OKRs
```

## Task Format

Tasks are markdown files with YAML frontmatter:

```yaml
---
title: Clear task description
category: technical
priority: P1
status: n
estimated_time: 60
---

# Task Details

## Overview
What needs to be done and why.

## Next Actions
- [ ] Step 1
- [ ] Step 2
```

## MCP Tools Available

| Tool | Description |
|------|-------------|
| `list_tasks` | Filter and view tasks — flags clipped bodies, lists files it could not parse |
| `get_task_summary` | Priority/category/status counts + time estimates |
| `check_priority_limits` | Alerts if P0 > 3 or P1 > 7 |
| `prune_completed_tasks` | Preview the done tasks older than 30 days that would be archived; moves them only on an explicit `confirm: true` |
| `list_projects` | Filter and view projects — flags clipped bodies, lists files it could not parse |
| `get_pipeline_status` | Count of projects at each pipeline stage |
| `get_project_artifacts` | Check which artifacts exist for a project |
| `get_project_summary` | Aggregate project stats |
| `get_system_status` | Full dashboard |
| `get_watcher_status` | Currency watcher status — last report, days since, undecided candidates |
| `process_backlog_with_dedup` | Duplicate detection across tasks/ AND projects/ |

## Configuration

Create `config.yaml` to customize:

```yaml
categories:
  - development
  - marketing
  - operations
  - research

priorities:
  - P0  # Critical
  - P1  # Important
  - P2  # Normal
  - P3  # Low

deduplication:
  similarity_threshold: 0.6
  check_keywords: true

priority_limits:
  P0: 3
  P1: 5
```

## Deduplication Features

The system automatically:
- Detects similar tasks using fuzzy matching
- Identifies ambiguous items that need clarification
- Suggests appropriate categories
- Prevents duplicate task creation

## Best Practices

1. **Process backlog regularly** - Weekly is recommended
2. **Keep tasks specific** - Ambiguous tasks get flagged
3. **Monitor priority balance** - Don't overload P0/P1
4. **Prune completed tasks** - Auto-cleanup after 30 days
5. **Link related items** - Connect tasks to CRM contacts

## Integrations

The committed `.mcp.json` at the repo root registers manager-ai and one integration, Granola. Perplexity and Slack each have their own install command, and Google Workspace is a CLI. Each integration needs its own sign-in or install step (API key, plugin, CLI, desktop app); see [Optional Integrations](../docs/integrations.md).

| Integration | Description | Setup |
|-------------|-------------|--------|
| Perplexity | AI-powered web research | `claude mcp add perplexity` with your `PERPLEXITY_API_KEY`; the official [`@perplexity-ai/mcp-server`](https://github.com/perplexityai/modelcontextprotocol) runs via `npx` (not in `.mcp.json`) |
| Slack | Team messaging | Claude Code plugin (`/plugin install slack`) |
| Granola | Meeting sync | Granola desktop app + OAuth on first use (registered in `.mcp.json`) |
| Google Workspace | Gmail & Calendar | `gws` CLI (not MCP) |

## Customization

The system is designed to be extended:

- **Categories**: Add your own in config.yaml
- **Priorities**: Define what's urgent for you
- **Workflows**: Modify AGENTS.md instructions
- **Integrations**: Add external tools via the repo-root [`.mcp.json`](../.mcp.json) and the [optional integrations](../docs/integrations.md)

## Example Workflow

```bash
# 1. Add items to backlog
echo "- Email John about project\n- Fix login bug\n- Research competitors" >> BACKLOG.md

# 2. Tell AI to process
"Process my backlog"

# 3. AI responds:
"Found 3 items:
- 1 potential duplicate: 'Fix login bug' matches existing 'Fix authentication issue'
- 1 needs clarification: 'Research competitors' - what specific questions?
- 1 ready to create: 'Email John about project'"

# 4. Resolve and create tasks
"Skip the duplicate, create the email task, I'll clarify research later"
```

## Privacy & Sharing

The core system (this repo) contains:
- Generic MCP server code
- Template configurations
- Example structures

Your personal data stays local:
- tasks/
- CRM/
- BACKLOG.md
- Personal AGENTS.md

## Contributing

Contributions welcome! The goal is a reusable system that works for different workflows:
- Additional category templates
- New MCP tools
- Improved deduplication algorithms
- Integration examples

Before changing anything under `core/`, read [CODING_STANDARDS.md](CODING_STANDARDS.md) — reviews cite its headings rather than restating them — and the repo-level [CONTRIBUTING.md](../CONTRIBUTING.md) for the gates every pull request must pass.

## License

MIT - Use freely for personal or commercial projects.

## Credits

Built for use with AI assistants like Claude, GPT, and others that support tool calling.