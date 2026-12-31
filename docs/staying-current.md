# Staying current

How PM OS keeps up with new Claude Code releases, and what it records about the models and features it builds on.

The maintainer follows Claude Code and other agent frameworks and ships what is worth taking as a release. You get it by running `git pull` in your clone; [the latest release](https://github.com/Ninety2UA/pm-operating-system/releases/latest) says what changed, and [the ledgers](ledger/) list each larger wave item by item. PM OS schedules nothing on your machine.

## Model and effort tiers

Every skill, agent and command carries a deliberate `model:` assignment, and `effort:` where supported. Mechanical work runs on cheaper models; judgment work inherits the session model or pins a higher one. The adapter generator maps or omits these per host (Codex tiers, Cursor's verified model set), so the portable tree never leaks a raw model ID. Per-host details: [Using PM OS with other AI tools](portability.md#capability-matrix).

## Verified capability baseline

[docs/capabilities.md](capabilities.md) records the Claude Code capability surface the framework builds on (models, effort, workflows, scheduling, hooks), each row verified against live documentation. It was first verified on 2026-09-11 at Claude Code v2.1.268; the model roster and seven other rows were re-verified on 2026-12-05 at v2.1.334. If you schedule a skill yourself, its [scheduling table](capabilities.md#scheduling-and-automation-homes) says what each place to run it can and cannot enforce.

## Validator enforcement

Checks 39 to 55 keep the roster current and tiered, every framework file BOM-free, local hooks pointing at scripts that exist, the secret scan green, the degradation rules present, the catalog free of secret-bypass instructions, the tracked tree free of ignored files, symlinks and case collisions, and the remote a full backup. Every subprocess the validator spawns is time-bounded and reports its own timeout by name, so a hung binary never reads as a check that passed. [Framework Self-Audit](self-audit.md) covers the validator as a whole.
