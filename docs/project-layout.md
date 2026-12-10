# Project layout

Where everything lives in a PM OS clone, which hooks run, and what you can change.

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
|   |   +-- ...                  (26 more)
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
|   |   |-- init-workspace.sh      SessionStart bootstrap (wired in settings.json)
|   |   |-- pre-compact-reflect.sh PreCompact nudge to offer /session-review (wired in settings.json)
|   |   |-- report-only-guard.sh   PreToolUse backstop for scheduled watcher runs (wired by hand, local only)
|   |   +-- report-only-guard.md   How to wire the guard
|   |
|   |-- settings.json            Hook wiring (committed)
|   +-- settings.local.json      Per-user permissions + plugin enablement (gitignored)
|
|-- .agents/skills/              Generated Agent Skills tree for other hosts (committed)
|-- .codex/agents/               Generated Codex subagents (committed)
|-- .cursor/agents/              Generated Cursor subagents (committed)
|
|-- core/
|   |-- mcp/                     manager-ai MCP server (11 tools + dedup)
|   |-- scripts/                 Validator, adapter build, install_for.py, tests
|   |-- watchers/                Seed registry for /repo-watch
|   |-- templates/               .gitignore template setup.sh copies
|   +-- CODING_STANDARDS.md      Review criteria for core/ (validator-check contract, guard floors, tests must be able to fail)
|
|-- library/                     Reusable artifact catalog
|-- examples/                    Tutorials (session evals, voice training)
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
|-- README.md                    Start here
|-- CONTRIBUTING.md              The three PR gates + the docs/ PR rule
|-- SECURITY.md                  Reporting a vulnerability, the checks that run
|-- LICENSE
|-- docs/                        GitHub Pages site and these documentation pages
+-- setup.sh                     Interactive workspace and goals setup
```

`knowledge/`, `tasks/` and `projects/` keep a tracked README each, and `knowledge/people/_template.md` and `knowledge/reference/okr-history.md` ship with the repository; everything you write into those folders stays gitignored. What may be stored there, and for how long, is in [Data handling](data-handling.md).

## Hooks

| Hook | Event | Wired | What it does |
|---|---|---|---|
| `init-workspace.sh` | SessionStart | `.claude/settings.json` | Creates the workspace directories, plus `BACKLOG.md`, `GOALS.md` and the layout READMEs when they are missing. It runs only where `AGENTS.md`, an `.mcp.json` naming manager-ai and `core/mcp/server.py` sit together, and never blocks the session |
| `pre-compact-reflect.sh` | PreCompact | `.claude/settings.json` | Before a long conversation is compacted, reminds the assistant to offer `/session-review`; stays silent when today already has a session review |
| `report-only-guard.sh` | PreToolUse | Not wired by default; you add it to `.claude/settings.local.json` | Fail-closed guard for scheduled report-only watcher runs ([Hardened automation path](staying-current.md#hardened-automation-path)). Wiring steps: `.claude/hooks/report-only-guard.md` |

## Customization

| What | How |
|------|-----|
| Add a skill | Create `.claude/skills/<name>/SKILL.md` with frontmatter (`name`, `description`). Descriptions should list explicit trigger phrases so Claude invokes the skill reliably. Then run `uv run core/scripts/build_adapters.py` and commit the regenerated `.agents/` tree and `.agents/skills.lock.json` together with the source. |
| Add an agent | Create `.claude/agents/<name>.md` with frontmatter (`name`, `description`, `model`, `tools`) |
| Change behavior | Edit `AGENTS.md` to modify prioritization rules, categories, or interaction style |
| Add MCP server | Edit `.mcp.json` at the repo root |

A new skill, command or agent also needs a line in the registry in `CLAUDE.md`; the validator fails until the two match ([Framework Self-Audit](self-audit.md)). Before a pull request, follow [CONTRIBUTING.md](../CONTRIBUTING.md).
