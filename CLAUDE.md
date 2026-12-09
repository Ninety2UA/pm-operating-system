@AGENTS.md

## Framework Self-Audit

- Changing `core/`: `core/CODING_STANDARDS.md` holds the review criteria (every test must be able to fail; doc-only changes earn no tests). The three gates and their pass conditions are in `CONTRIBUTING.md`.
- The validator (`uv run core/scripts/validate.py`) is green at `✓ ALL CHECKS PASS` with warnings only in `pipeline-artifact`, `external-dep`, `lock-hygiene`, `ledger-link`, `live-registry`, `secret-bypass`, `backup-coverage`, `privacy-placement`, `tree-hygiene`, `tool-grant` (on an agent the tool cannot run: grant it or reword), `skill-size` and the `guard-wiring` timeout notice. A warning in any other class is drift to fix; a missing memory directory or `.mcp.json` describes the install, not the framework.
- Claude-only checks the validator never runs: `claude plugin validate .` (skill frontmatter) and `/skill-doctor` (typed in an interactive session; unused skills and their context cost).

<!--
Registry for validator checks 7 and 28: every skill, command and agent on disk is named here, and every name here exists.
Claude Code strips block-level HTML comments before loading CLAUDE.md, so this list costs no context; the host lists
the skills, commands and agents with their descriptions itself. Add a line here when you add one.

## Commands

- `/analyze`

## Skills

- **ab-test**
- **cli-watch**
- **competitive-analysis**
- **decision**
- **discover-ideas**
- **gtm-plan**
- **launch**
- **lean-canvas**
- **log-meeting**
- **make-slides**
- **meeting-prep**
- **meeting-sync**
- **morning**
- **outcome-roadmap**
- **plan-okrs**
- **prd**
- **pre-mortem**
- **prioritize**
- **process-backlog**
- **quarterly**
- **refresh-goals**
- **repo-watch**
- **research-topic**
- **session-review**
- **spec**
- **spin-up**
- **sprint-plan**
- **user-stories**
- **validate-project**
- **weekly**
- **weekly-update**
- **write**

## Agents

- **batch-evaluator**
- **deep-research**
- **system-health**
-->
