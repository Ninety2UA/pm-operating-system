# Staying current

How PM OS keeps up with new Claude Code releases and the wider agent ecosystem, and how its unattended runs are fenced in.

The framework tracks the current Anthropic platform on purpose, so it does not fall a generation behind between manual catch-ups.

![Claude Code releases and a registry of external agent repositories feed /cli-watch and /repo-watch, which fetch only what changed since their baseline and write a dated report; the owner ticks what to adopt, the adopted work is checked and committed, and only then does the baseline advance for the next run.](images/staying-current.png)

## Model and effort tiers

Every skill, agent and command carries a deliberate `model:` assignment, and `effort:` where supported. Mechanical work runs on cheaper models; judgment work inherits the session model or pins a higher one. The adapter generator maps or omits these per host (Codex tiers, Cursor's verified model set), so the portable tree never leaks a raw model ID. Per-host details: [Using PM OS with other AI tools](portability.md#capability-matrix).

## Two currency watchers

`/cli-watch` tracks Claude Code and Anthropic releases. `/repo-watch` tracks a registry of external agent frameworks, seeded with the six analyzed in [the ledgers](ledger/). Both read a baseline, fetch only what changed since, and write a dated report that classifies each change. Adopting anything is always a separate step that you decide.

Every report carries a self-attested egress-receipts table, one row per fetch (defanged URL, purpose, outcome, size), which reconciles against the guard's local log, and a recovery table that covers a wave whose pull request closed unmerged. The baseline advances only after adopted work is committed, in one transaction.

The `get_watcher_status` MCP tool and a step in `/morning` and `/weekly` show how current the framework is: days since each watcher last ran, and candidates still waiting for your decision.

## Verified capability baseline

[docs/capabilities.md](capabilities.md) records the Claude Code capability surface the framework builds on (models, effort, workflows, scheduling, hooks), each row verified against live documentation. It was first verified on 2026-09-11 at Claude Code v2.1.268; the model roster and seven other rows were re-verified on 2026-12-05 at v2.1.334. It is the platform watcher's baseline, and each full-mode wave re-verifies it. The waves themselves are recorded in [the ledgers](ledger/).

## Least-privilege automation

Scheduled watcher runs are report-only by construction. A restricted tool profile denies Bash and every tool off its allow list. A fail-closed `PreToolUse` guard adds the write fence (the run lock and today's report only) and the egress pin (allowed hosts only). The guard ships unwired: `setup.sh` prints where to find the wiring and you add it by hand to `.claude/settings.local.json`, as `.claude/hooks/report-only-guard.md` shows.

`setup.sh` offers automation as an explicit first-run choice: a local schedule, Desktop scheduled tasks, the cloud, or skip. It discloses each home's actual enforcement guarantee before you choose, including what the cloud home loses (a stateless clone, no local MCP servers, no guard unless it is wired in that clone). A non-interactive run selects skip. Nothing runs unattended unless you choose it. The per-home enforcement table is in [docs/capabilities.md](capabilities.md#scheduling-and-automation-homes).

## Hardened automation path

An unattended watcher run passes six layers before anything reaches your repository: a restricted tool profile, the fail-closed `PreToolUse` guard, an egress pin and a write fence that the guard enforces, defang on ingestion, and your own adoption gate. The layers are shown as the local wrapper home wires them; the guard ships unwired and is wired by hand, so Desktop and cloud homes enforce less (see [docs/capabilities.md](capabilities.md#scheduling-and-automation-homes)).

![An unattended watcher run passes six layers before anything reaches your repository: a restricted tool profile, a fail-closed PreToolUse guard, an egress pin, a write fence, defang on ingestion and the owner's adoption gate, each shown with what it stops.](images/automation-guard.png)

### Fail-closed guard

The `PreToolUse` guard parses tool calls with a real JSON parser and denies on any doubt rather than allowing on error: schemeless URLs, path traversal, credential-store reads (matched case-insensitively), a tool field carrying a line break, a `Read`, `Grep` or `Glob` with no path or outside the project, any write that is not the run lock or today's report, and unexpected exits. Every external step runs under a 10-second stall budget, and `TERM`, `HUP` and `INT` are trapped into the same deny path, so a hung or killed guard blocks the call instead of being skipped. Allowed fetches are logged by full URL, with secret-shaped query and fragment parameters redacted. Wiring steps are in `.claude/hooks/report-only-guard.md`.

### Defang on ingestion

The watchers neutralize fetched web content before it lands in a report. Links, autolinks, code-fence info strings, reference definitions and HTML blocks are all defused, so a malicious changelog cannot smuggle instructions to the next session that reads the report.

### Adversarial review

The guard and defang layers went through nine rounds of adversarial review. Each round attempted fresh bypasses (GFM tables, block interrupters, balanced-bracket links, control-character escapes), until a full round produced no new findings.

### Validator enforcement

Checks 39 to 57 keep the roster current and tiered, every framework file BOM-free, the guard wired without a fail-open timeout, the secret scan green, the degradation rules present, the catalog free of secret-bypass instructions, the tracked tree free of ignored files, symlinks and case collisions, and the remote a full backup, so the hardening cannot silently rot. Every subprocess the validator spawns is time-bounded and reports its own timeout by name, so a hung binary never reads as a check that passed. [Framework Self-Audit](self-audit.md) covers the validator as a whole.
