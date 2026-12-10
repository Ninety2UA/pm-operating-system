<p align="center">
  <img src="docs/images/hero.png" alt="PM Operating System: the compounding loop. Notes captured in BACKLOG.md pass through /process-backlog, the daily /morning, the day's work and /session-review, then /weekly and /quarterly, all around knowledge/ and GOALS.md at the center." width="100%">
</p>

<p align="center">
  <strong>A personal operating system for product managers, built from Claude Code skills, agents and a local MCP server over plain markdown files.</strong>
</p>

<p align="center">
  <a href="https://opensource.org/licenses/MIT"><img src="https://img.shields.io/badge/License-MIT-green" alt="License: MIT"></a>&nbsp;
  <a href="https://github.com/Ninety2UA/pm-operating-system/stargazers"><img src="https://img.shields.io/github/stars/Ninety2UA/pm-operating-system?style=social" alt="GitHub Stars"></a>&nbsp;
  <img src="https://img.shields.io/badge/Python-3.11+-blue?logo=python&logoColor=white" alt="Python 3.11+">
</p>

<p align="center">
  <a href="https://ninety2ua.github.io/pm-operating-system/">Website</a> ·
  <a href="#whats-new">What's new</a> ·
  <a href="#install">Install</a> ·
  <a href="#getting-started">Getting started</a> ·
  <a href="#documentation">Documentation</a> ·
  <a href="#release-history">Release history</a> ·
  <a href="#faq">FAQ</a>
</p>

---

## Why PM Operating System

PM Operating System (PM OS) turns a git clone into a working system for one product manager. Your goals live in `GOALS.md`, raw notes in `BACKLOG.md`, and tasks, projects, journals and research in markdown files beside them. The assistant reads those files, so a session starts from your goals and open work instead of from nothing. It is written for Claude Code and also runs in OpenAI Codex CLI, Cursor and Google Antigravity through the Agent Skills standard.

Andrej Karpathy describes a large language model as the kernel of a new kind of operating system ([Intro to Large Language Models](https://www.youtube.com/watch?v=zjkBMFhNj_g)). PM OS builds on that idea: `GOALS.md` is strategic memory, skills are the programs, the `manager-ai` MCP server is the tool layer and `knowledge/` is long-term memory.

- 32 skills cover ideation, validation, build-ready specs, sprint planning, writing in your own voice and slide decks.
- 7 slash commands: the six workflow skills (/morning, /weekly, /quarterly, /process-backlog, /launch and /write) and /analyze, which checks an outside repository against this one.
- 3 agents (`deep-research`, `batch-evaluator` and `system-health`) run research, batch evaluation and diagnostics in their own context.
- 11 MCP tools query tasks and projects, warn when you hold more than 3 P0 or 7 P1 tasks, archive done tasks and deduplicate the backlog.

The daily /morning writes a journal, /weekly reads a week of journals and session reviews, and /quarterly scores OKRs and refreshes the goals that the next /morning reads.

> *Each session should leave the next one better informed.*

<a name="whats-new"></a>
## What's new in v2.3.0

v2.3.0 is the first release since v2.2.1. It carries two December waves, the lean currency wave and the mining wave, and a rewritten README with its detail moved to [docs/](docs/). The install and the daily commands are unchanged.

- **Every session loads less standing text.** `AGENTS.md` and `CLAUDE.md` were cut down with every behavior rule kept, and the 32 skill descriptions now say only what each skill does, when it triggers and which gates it applies. With the MCP tool descriptions, the text loaded at every session start fell from about 49.0 KB to 22.8 KB. A skill's full body still loads only when it runs.
- **/morning asks once which tools you use.** It records calendar, email, Slack and meeting notes in `knowledge/connections.md` and does not ask again until you run `/morning setup`. An unattended run asks nothing. Items carried forward from an earlier plan are checked against the task list first.
- **/meeting-sync writes one file per meeting, and People pages keep work facts only.** The sync skips a meeting it already wrote and lets you dismiss one for good. A People page holds name, email, role and employer from an explicit statement, what the person raised about the work, and the meeting history. Enrichment no longer infers communication style, decision-making style or trust. The Owner Notes section is yours alone to write.
- **A /launch confirmation expires when its decision changes.** A one-way door confirmation records the decision it confirmed and is asked again once that decision changes. A No-Go writes `shelved.md` before a project is archived or paused, and a pre-mortem Go sets a dated kill-or-continue check that /morning lists first once it is due.
- **MCP results are strict JSON.** Non-finite numbers become null and dates are ISO text. Project rows gain `outcome_kind`, `outcome_ref` and `outcome`, and every key that existed before is still there.
- **The adapter build keeps files it did not write.** `build_adapters.py` overwrites a file only when its manifest or a generated-file marker proves the build wrote it; `--force` overrides. The validator now has 57 checks, rejects an unknown option with exit code 2, and reports the tool-grant check (check 57) as a warning only.

The two ledgers list every change with its source and proof: [lean currency wave ledger](docs/ledger/2026-12-05-lean-currency-wave.md) and [mining wave ledger](docs/ledger/2026-12-07-mining-wave.md).

---

## Install

<p align="center">
  <img src="docs/images/install-routes.png" alt="Install routes: clone the repository and run setup.sh, then start Claude Code in the clone; for Codex CLI, Cursor or Antigravity, wire the manager-ai MCP server with install_for.py." width="90%">
</p>

You need Python 3.11+, uv, git and Claude Code; Node.js 18+ is needed only for /make-slides ([Prerequisites](docs/installation.md#prerequisites)). Then clone the repository and run the setup script:

```bash
git clone https://github.com/Ninety2UA/pm-operating-system.git
cd pm-operating-system
./setup.sh
```

`setup.sh` creates the workspace folders, asks five questions and writes `GOALS.md` from your answers, offers to install Playwright for /make-slides, and asks whether to schedule the currency watchers (the default is to schedule nothing). It does not install the MCP server's Python dependencies: `uv` installs them the first time Claude Code starts the `manager-ai` server through `uv run`.

To run PM OS in Codex CLI, Cursor or Antigravity, `uv run core/scripts/install_for.py --tool <codex|cursor|antigravity|all>` previews the MCP config change, and `--apply` makes it (for Antigravity it prints a block to paste); [Using PM OS with other AI tools](docs/portability.md) covers each host. [Install and setup](docs/installation.md) covers manual setup without the script and the MCP server configuration.

## Getting started

From a fresh machine to your first morning check-in:

1. Install Python 3.11+, uv, git and Claude Code ([Prerequisites](docs/installation.md#prerequisites)).
2. Clone the repository and run `./setup.sh` as shown under [Install](#install). Answer the five goal questions; you can refine every answer later.
3. Start `claude` in the clone. The session-start hook creates any workspace folder that is missing, and `BACKLOG.md` and `GOALS.md` if they are absent. If Claude Code asks whether to use the servers in the project's `.mcp.json`, approve `manager-ai`.
4. Run /refresh-goals. It reads `GOALS.md` with you and fills the gaps: this quarter's focus, your top three priorities and what would make the next twelve months a success.
5. Run /morning. On the first run it asks which calendar, email, Slack and meeting-notes tools you use, then shows your top tasks and blocked work and saves the plan to today's journal.

### Typical session flow

Run /refresh-goals once after setup. After that, a day and a week look like this:

```bash
claude
> /refresh-goals                # once, after setup: fill the gaps in GOALS.md
> /morning                      # each day: top 5 tasks, blocked work, one project to advance
                                # during the day: drop raw notes into BACKLOG.md
> /process-backlog              # turn the notes into tasks and projects, deduplicated
> /launch my-project            # run an idea through the seven-stage pipeline
> /session-review               # after substantial work, or a session where you corrected something
> /weekly                       # end of the week: plan vs actual, shipping summary, next week
> /quarterly                    # end of the quarter: score OKRs, purge stale projects, refresh goals
```

/launch stops for a Go or No-Go after validation, the lean canvas, the go-to-market plan and the pre-mortem, and resumes at the first stage not yet passed. The stages and their outputs are in [Workflows](docs/workflows.md).

## Documentation

| Page | What it covers |
|---|---|
| [Install and setup](docs/installation.md) | Prerequisites, what `setup.sh` does, manual setup, the `manager-ai` MCP server configuration, updating a clone |
| [Workflows](docs/workflows.md) | The daily, weekly and quarterly cycle, backlog processing, and the /launch pipeline with its gates |
| [Skills reference](docs/skills.md) | The 32 skills, 7 slash commands, 3 agents and 11 MCP tools, with what each one does |
| [How it works](docs/how-it-works.md) | The LLM operating system mapping, the system overview and the compounding loop |
| [Project layout and customization](docs/project-layout.md) | The repository tree, the hooks, and how to add a skill, an agent or an MCP server |
| [Integrations](docs/integrations.md) | Granola, Slack, Perplexity and Google Workspace (`gws`): what each adds and how to set it up |
| [Framework self-audit](docs/self-audit.md) | The validator's 57 checks, exit codes, warning classes, the staleness report and the three gates |
| [Staying current](docs/staying-current.md) | Model and effort tiers, the two currency watchers, the automation homes and the hardened automation path |
| [Using PM OS with other AI tools](docs/portability.md) | Codex CLI, Cursor and Antigravity: the capability matrix, MCP wiring, native subagents, regenerating adapters, known limits |
| [Data handling](docs/data-handling.md) | The personal-data tiers, where personal data lands, and how long it stays |
| [Capability manifest](docs/capabilities.md) | The verified Claude Code capability baseline (models, effort, scheduling, hooks) the watchers compare against |
| [Ledgers](docs/ledger/) | One file per wave of adopted changes, each row with its source and proof |

## When not to use PM OS

| Situation | What to do instead |
|---|---|
| A team wants one shared workspace | PM OS is built for one person: one `GOALS.md`, one backlog, and personal files kept out of git. Give each person their own clone and keep shared plans in the team's tracker. |
| Your AI tool cannot run MCP servers | Task and project queries, priority limits, the prune and backlog deduplication all go through `manager-ai`. Use a host that runs it; [Using PM OS with other AI tools](docs/portability.md) lists the supported ones. |
| The work needs sensitive details about people (health, family, finances, performance judgements, anything said in confidence) | Keep those in a system built for them. [Data handling](docs/data-handling.md) says not to store them here; record only the decision or action they led to. |
| A one-off task with no goals or backlog behind it | Ask your assistant directly. The goals, journals and reviews pay off only after weeks of use. |

<a name="release-history"></a>
## Release history

Every publish to `main` gets a GitHub release. The notes of v2.1.0 to v2.2.1 describe a `/plugin` install the current tree no longer has; install by cloning as shown above. Between v2.2.1 and v2.3.0, changes reached `main` as dated waves without a version number; each wave's ledger in [docs/ledger/](docs/ledger/) lists its changes.

<details>
<summary>All releases</summary>

| Version | Date | Summary |
|---|---|---|
| [v2.3.0](https://github.com/Ninety2UA/pm-operating-system/releases/tag/v2.3.0) | 2026-12-10 | First release since v2.2.1: the lean currency and mining waves below, and the README rewritten with eight docs pages and redrawn diagrams |
| [unversioned](docs/ledger/2026-12-07-mining-wave.md) | 2026-12-07 (published 2026-12-09) | Mining wave: 46 candidates adopted, standing text cut from about 49.0 KB to 22.8 KB, strict JSON from the MCP server, one meeting file per meeting, People pages with work facts only |
| [unversioned](docs/ledger/2026-12-05-lean-currency-wave.md) | 2026-12-05 (published 2026-12-07) | Lean currency wave: Claude roster refresh, Codex tiers off retired models, ask-once connections for /morning, safer frontmatter writes |
| [unversioned](docs/ledger/2026-09-12-recovered-windows-wave.md) | 2026-09-12 | Recovered windows wave: the three repository windows the 2026-09-11 run could not see, 30 candidates landed and 2 documented |
| [unversioned](docs/ledger/2026-09-11-currency-wave.md) | 2026-09-11 | Currency wave: first full run of both watchers, over Claude Code 2.1.216 to 2.1.268 and six external repositories |
| [unversioned](docs/ledger/2026-07-20-ecosystem-mining.md) | 2026-07-20 | Ecosystem mining: adopt, adapt or skip verdicts for six agent frameworks, and the seeds for both watchers |
| [v2.2.1](https://github.com/Ninety2UA/pm-operating-system/releases/tag/v2.2.1) | 2026-04-14 | The session-start hook creates `BACKLOG.md`, `GOALS.md` and the layout READMEs on a fresh install |
| [v2.2.0](https://github.com/Ninety2UA/pm-operating-system/releases/tag/v2.2.0) | 2026-04-14 | Plugin restructure; the six commands became skills, and every skill description was rewritten |
| [v2.1.1](https://github.com/Ninety2UA/pm-operating-system/releases/tag/v2.1.1) | 2026-04-14 | Hotfix: marketplace manifest and HTTPS install |
| [v2.1.0](https://github.com/Ninety2UA/pm-operating-system/releases/tag/v2.1.0) | 2026-04-14 | Plugin install fix: `.mcp.json` committed so the MCP tools ship |

</details>

## FAQ

<details>
<summary><strong>What does setup.sh do, and what does it leave out?</strong></summary>

It creates the workspace folders (`tasks/`, `projects/`, `knowledge/` and `library/`), copies a `.gitignore` if you have none, creates `BACKLOG.md` if it is missing, asks five questions and writes `GOALS.md` from the answers, offers `npm install` for /make-slides, and asks whether to schedule the currency watchers. It does not install the MCP server's dependencies; `uv` does that on the first `uv run`. Running it again writes `GOALS.md` afresh from the new answers.
</details>

<details>
<summary><strong>Do I need every integration?</strong></summary>

No. The core runs on local markdown files and the `manager-ai` MCP server. Granola is already registered in `.mcp.json` for meeting notes; Slack, Perplexity and Google Workspace (`gws`) are optional and you set them up yourself. /morning asks once which of them you use. Setup steps are in [Integrations](docs/integrations.md).
</details>

<details>
<summary><strong>Which AI tools does it run in?</strong></summary>

Claude Code is the main host. Codex CLI, Cursor and Antigravity read the generated `.agents/skills/` tree and `AGENTS.md`, and Codex and Cursor also get the three agents as native subagents. `uv run core/scripts/install_for.py` previews the MCP config for each host; with `--apply` it writes the Codex and Cursor config and prints the block to paste for Antigravity. See [Using PM OS with other AI tools](docs/portability.md).
</details>

<details>
<summary><strong>How does the assistant decide what matters most?</strong></summary>

Every task and project names a goal from `GOALS.md` in its Context section, and /process-backlog asks you when no goal fits. /morning notes which OKR today's tasks advance and flags a day where nothing maps to one. Priorities run from P0 to P3, and the `check_priority_limits` tool warns when more than 3 P0 or 7 P1 tasks are open.
</details>

<details>
<summary><strong>Where is my data kept?</strong></summary>

In your clone, as markdown files with YAML frontmatter. The `.gitignore` keeps tasks, projects, `BACKLOG.md`, `GOALS.md`, journals, meetings, people pages and research out of git, so a commit carries the framework and not your work. What may be stored about other people, and when to delete it, is in [Data handling](docs/data-handling.md).
</details>

<details>
<summary><strong>Can I change the skills and agents?</strong></summary>

Yes. A skill is `.claude/skills/<name>/SKILL.md` and an agent is `.claude/agents/<name>.md`, each with YAML frontmatter. List a new one in the registry in `CLAUDE.md`, which the validator checks, and run `uv run core/scripts/build_adapters.py` to regenerate the copies other hosts read. The build keeps any file it cannot prove it generated unless you pass `--force`. See [Project layout and customization](docs/project-layout.md).
</details>

<details>
<summary><strong>How do I check that the framework is healthy?</strong></summary>

Run `uv run core/scripts/validate.py`. Its 57 checks cover frontmatter, links and anchors, registry parity, MCP wiring, workspace shape, model currency, the secret scan, the automation guard and adapter parity, among others. Exit code 0 means clean, 1 means findings, and 2 means a missing `pyyaml` or an option it does not know. Warnings print separately and never change the exit code. See [Framework self-audit](docs/self-audit.md).
</details>

<details>
<summary><strong>Is the scheduled automation safe to leave running?</strong></summary>

Nothing is scheduled unless you choose it in `setup.sh`, and a non-interactive run chooses to schedule nothing. The only runs you can schedule are report-only runs of /cli-watch and /repo-watch. Under the local wrapper they run with Bash and every tool off the allow list denied. The write fence (the run lock and today's report only) and the egress pin (allowed hosts only) come from a fail-closed `PreToolUse` guard, which `setup.sh` does not wire: you wire it by hand into `.claude/settings.local.json`, as `.claude/hooks/report-only-guard.md` shows. Fetched web text is defanged before it reaches a report. The Desktop and cloud homes enforce less, and `setup.sh` says what each one loses before you choose. See [Staying current](docs/staying-current.md).
</details>

<details>
<summary><strong>How do I update?</strong></summary>

Run `git pull` in your clone. Your tasks, projects, goals, journals and people pages are gitignored, so a pull leaves them alone. A framework file you edited yourself, such as `AGENTS.md` or a skill, can conflict and is merged like any other git change. See [Install and setup](docs/installation.md).
</details>

## Contributing

Pull requests are welcome. [CONTRIBUTING.md](CONTRIBUTING.md) lists what a pull request needs: the three gates below with their output quoted, the security and agent disclosure lines, proof, reversibility and blast radius. Changes under `core/` follow [core/CODING_STANDARDS.md](core/CODING_STANDARDS.md). After editing anything under `.claude/skills`, `.claude/agents` or `.claude/commands`, run `uv run core/scripts/build_adapters.py` and commit the regenerated trees in the same commit. Keep personal information out of commits; [Data handling](docs/data-handling.md) says what counts. Report a vulnerability privately as [SECURITY.md](SECURITY.md) describes, not in a public issue.

```bash
uv run core/scripts/validate.py                                   # must end with ✓ ALL CHECKS PASS
uv run core/scripts/build_adapters.py --check                     # must exit 0
uv run --with pytest --with pyyaml pytest core/scripts/tests/ -q  # must pass
```

## License

MIT. See [LICENSE](LICENSE).

## Acknowledgments

- **[Andrej Karpathy](https://karpathy.ai/)** for the "LLM OS" vision behind this project's architecture. His [Intro to Large Language Models](https://www.youtube.com/watch?v=zjkBMFhNj_g) talk and [Stanford CS229](https://www.youtube.com/watch?v=c3b-JASoPi0) lectures describe large language models as operating system kernels rather than chatbots.
- **[Aman Khan](https://github.com/amanaiproduct)** for the original personal-os framework that this project builds on.

---

<p align="center">
  <sub>Built for product managers who want each week of work to make the next one easier.</sub>
</p>

<p align="center">
  <a href="https://ninety2ua.github.io/pm-operating-system/">Website</a> ·
  <a href="AGENTS.md">Operating manual (AGENTS.md)</a> ·
  <a href="CONTRIBUTING.md">Contributing</a> ·
  <a href="https://github.com/Ninety2UA/pm-operating-system/issues">Issues</a>
</p>
