# Installation

What PM OS needs on your machine, how to set it up with `setup.sh` or by hand, how the MCP server is wired, and how to update.

![A new user clones the repository and runs setup.sh, then opens Claude Code in the folder, runs /refresh-goals once and /morning every day; other hosts run install_for.py instead to wire the manager-ai MCP server.](images/install-routes.png)

## Quick Start

```bash
git clone https://github.com/Ninety2UA/pm-operating-system.git
cd pm-operating-system
./setup.sh
```

`setup.sh` creates your workspace directories (`tasks/`, `projects/`, `knowledge/`, `library/`) and a `BACKLOG.md`. It asks five questions about your role, vision and priorities, writes your `GOALS.md` from the answers, and offers to install Playwright for `/make-slides`. It ends with an explicit automation choice: run the currency watchers' report-only checks on a local schedule (launchd, cron or Desktop scheduled tasks), in the cloud (claude.ai routines, after a disclosure checklist), or skip. Skip is the default, and a non-interactive run selects it, so nothing runs unattended unless you choose it. See [Staying current](staying-current.md) for what each choice guarantees.

`setup.sh` does not install the MCP server's dependencies. They install the first time your host starts the server with `uv run`.

If you ask an agent such as Claude Code to set up PM OS, the instructions at the top of `setup.sh` tell it to walk you through the same steps in the conversation instead of running the script.

Next, fill in your goals through a guided conversation:

```
/refresh-goals
```

Then start your first standup:

```
/morning
```

[Workflows](workflows.md) describes what `/morning` and the other recurring commands do.

## Prerequisites

| Tool | Version | Required | Install |
|------|---------|----------|---------|
| Python | 3.11+ | Yes | `brew install python@3.13` |
| uv | latest | Yes | `curl -LsSf https://astral.sh/uv/install.sh \| sh` |
| git | any | Yes | `brew install git` |
| Claude Code | latest | Yes | [claude.ai/download](https://claude.ai/download) |
| Node.js / npm | 18+ | For `/make-slides` (Playwright slide rendering) | `brew install node` |
| [gh](https://cli.github.com) | latest | For `/analyze` on GitHub URLs | `brew install gh` |
| [gws](https://github.com/googleworkspace/cli) | latest | For Google Workspace | `brew install googleworkspace-cli` |

Claude Code is the authoring host. To run PM OS in Codex CLI, Cursor or Antigravity instead, see [Use with Other AI Tools](#use-with-other-ai-tools).

## Manual Setup

```bash
git clone https://github.com/Ninety2UA/pm-operating-system.git
cd pm-operating-system

# Install MCP server dependencies now (optional: the first `uv run` does it)
cd core/mcp && uv sync && cd ../..

# Create workspace
mkdir -p tasks/archive projects \
  knowledge/{research/projects,research/topics,meetings,journals,session-reviews,decisions,people,reference,voice-samples,updates,decks,currency/reports/cli,currency/reports/repo} \
  library/{prompts,systems,skills,agents,commands}

# Set your goals
./setup.sh
```

You can also skip the `mkdir`. When a Claude Code session starts in the repository, the SessionStart hook (`.claude/hooks/init-workspace.sh`) creates the same directories, plus `BACKLOG.md`, `GOALS.md` and short READMEs in `tasks/`, `projects/` and `knowledge/`, wherever they are missing. [Project layout](project-layout.md#hooks) lists the hooks.

## MCP Server

The manager-ai MCP server gives the assistant 11 tools for tasks and projects ([list of tools](skills.md#mcp-tools-reference)). The committed `.mcp.json` at the repository root registers it, along with the Granola server:

```json
{
  "mcpServers": {
    "manager-ai": {
      "command": "uv",
      "args": [
        "--directory",
        "./core/mcp",
        "run",
        "server.py"
      ]
    },
    "granola": {
      "type": "http",
      "url": "https://mcp.granola.ai/mcp"
    }
  }
}
```

In Claude Code there is nothing to edit. The server's dependencies install the first time `uv run` starts it.

The entry needs no `env` block. `server.py` sits at `core/mcp/server.py` and takes the folder two levels above it as the workspace, so `uv --directory` changing the working directory does not matter. To point the server at a different workspace, set `MANAGER_AI_BASE_DIR` to an absolute path; the server ignores the value `.`.

Granola is optional and needs its own sign-in. [Integrations](integrations.md) covers Granola, Perplexity, Slack and Google Workspace.

## Use with Other AI Tools

PM OS is authored for Claude Code and built on three open standards, so it runs in OpenAI Codex CLI, Cursor, Google Antigravity and other conformant tools without a rewrite:

- **Skills.** All 32 skills, plus the 3 agents and the `analyze` command, are generated into a committed `.agents/skills/` tree that these tools read natively.
- **Instructions.** `AGENTS.md` is the shared, tool-neutral operating manual; `CLAUDE.md` is a thin Claude-specific layer on top of it.
- **Tools.** The `manager-ai` MCP server works in every host.

The 3 agents are also generated as native subagents for Cursor (`.cursor/agents/`) and Codex (`.codex/agents/`). One command wires the MCP server into another tool. It previews by default and backs up the existing config before `--apply` writes:

```bash
uv run core/scripts/install_for.py --tool cursor --apply   # or codex / antigravity / all
```

`uv run core/scripts/build_adapters.py` regenerates the adapters. Every build writes `.agents/skills.lock.json`, a manifest of the generated paths and their content hashes, and refuses to overwrite or remove a file it cannot prove it generated (`--force` overrides). The validator's check 38 runs the same `--check`, which stays red on drift, an orphan or a stale manifest until the file is moved or the build is forced. Per-tool setup, config blocks and known limitations: [Using PM OS with other AI tools](portability.md).

## Update

Your copy is a clone of the repository's `main` branch, so you update it with a pull:

```bash
git pull
```

Your own files stay out of the pull. `GOALS.md`, `BACKLOG.md`, your tasks and projects, and the journals, meetings and other notes under `knowledge/` are gitignored, so git never commits or overwrites them.

The pull brings the regenerated `.agents/`, `.codex/` and `.cursor/` trees with it, because they are committed. The MCP server picks up new dependencies the next time `uv run` starts it, and a config written by `install_for.py` points at your clone's absolute path, so it keeps working. If you changed anything under `.claude/` yourself, run `uv run core/scripts/build_adapters.py` after the pull so the generated trees match your copy. To check the result, run `uv run core/scripts/validate.py` ([Framework Self-Audit](self-audit.md)).
