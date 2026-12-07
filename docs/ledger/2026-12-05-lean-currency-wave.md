# Lean Currency Wave Ledger — 2026-12-05

Adoption record for the first maintainer cycle after the 2026-09-11 currency wave. Inputs: the maintainer
platform watch (`ops/research/2026-12-05-cli-updates.md`, ADR `ops/decisions/2026-12-05-cli-watch.md`) and the
external-repo mining (`ops/research/2026-12-05-repo-mining.md`), both outside the published tree. The owner asked
for the findings to be judged and the adopted ones implemented in the same change. Each mechanism below was
re-derived from the upstream evidence named in those reports, never copied.

The judgment for this wave favoured code over prose. The 2026 vendor guidance for the Claude 5 and GPT-6 model
generations says to remove standing instructions rather than add them, so a candidate that only adds a sentence
to a skill was deferred to the skill-authoring and eval wave (FW-2026-09-06, SP-01, GS-07, AS-01) unless it closes
a gap PM OS already admits.

| Row | Change | Files | Source | Proven by |
|---|---|---|---|---|
| CLI-2026-12-05-1 | Claude roster refresh: Fable 5.2, Opus 5.5, Sonnet 5.5, Haiku 5.5 join `CURRENT_MODEL_IDS`; earlier Active IDs kept | `core/scripts/validate_checks.py`, `docs/capabilities.md` | ADR D-001 | test run (`test_validate_checks.py` roster assertions) |
| CLI-2026-12-05-2 | Codex tiers off retired models: haiku `gpt-6-luna`, sonnet `gpt-6.1-terra`, opus and fable `gpt-6.2-sol` | `core/scripts/build_adapters.py`, `.codex/agents/system-health.toml` (generated), `docs/capabilities.md` | ADR D-002 | test run (`test_build_adapters.py`), `build_adapters.py --check` |
| CLI-2026-12-05-3 | Scheduled skills that declare `allowed-tools` need a `Skill(name)` allow rule (documented, not shipped) | `docs/capabilities.md` (`sched.desktop`), `docs/portability.md` | ADR D-003 | grep only |
| CLI-2026-12-05-4 | Cursor rows record the move of cursor.com/docs to docs.grok.com; the `opus` pin stays | `docs/capabilities.md` | ADR D-004 | grep only |
| CLI-2026-12-05-5 | Warn-class skill-size check (500 lines) | `core/scripts/validate_checks.py`, `core/scripts/validate.py` | ADR D-005; gsd-core | test run (two new tests), validator run |
| RW-2026-12-05-1 | `update_frontmatter` writes through a private temp file beside the real target (a symlinked task stays a link) and `os.replace`; temp files are gitignored (`*.pmos-tmp`) and never left behind | `core/scripts/workspace.py` | superpowers, oh-my-claudecode | test run (four new tests) |
| RW-2026-12-05-2 | Deep research opens each source behind a Supported or Refuted claim; new reason `link unconfirmed` | `.claude/agents/deep-research.md`, both `research-brief-template.md` | cursor/plugins#1324 | grep only, adapters regenerated |
| RW-2026-12-05-3 | Rewrite proposals carry a pre-set bar and one unrelated control request | `.claude/skills/weekly/SKILL.md` (8c) | cursor/plugins#1422 | grep only |
| RW-2026-12-05-4 | `/morning` re-checks carried-forward items against the task list | `.claude/skills/morning/SKILL.md` (Step 0) | mattpocock/skills | grep only |
| RW-2026-12-05-5 | Ask-once connections for calendar, email, Slack and meeting notes, recorded in `knowledge/connections.md`; `/morning setup` and `/morning check <tool>`; an unattended run asks nothing anywhere in the skill; `/weekly` reads them | `.claude/skills/morning/SKILL.md` (Step 0a, Step 1), `.claude/skills/weekly/SKILL.md` | the owner's request; pattern from ninety2's `/daily-briefing` connections record | grep only, adapters regenerated |
| RW-2026-12-05-6 | Prune tests age their task files from the clock they prune against | `core/scripts/tests/test_workspace.py` | found by this wave's gate run | test run |

Every other mined candidate is deferred with its reason in the repo-mining report.

Gate state after the wave, run on a staged copy with `docs/app-AGENTS.md` and `docs/app-CLAUDE.md` at its root
(the layout the validator expects): `build_adapters.py --check` clean; validator 9 issues, all present before the
wave (workspace folders a fresh clone lacks, ledger SHAs from the upstream history, one staging-only link); pytest
261 passed, 3 failed. Before the wave 6 failed. Three were `test_workspace.py` prune tests that aged their files
from the real clock but pruned against a fixed 2026-09-12, so they began failing in mid-November; they now age
files from the same fixed clock (row RW-2026-12-05-6). The other three need a real clone (an `origin` remote, a
green validator, a Claude memory folder) and pass there.
