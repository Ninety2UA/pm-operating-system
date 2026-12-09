---
name: pre-mortem
description: |-
  Runs a pre-mortem on a project, imagining it failed six months out and working back to a ranked risk matrix with mitigations and a Go/No-Go recommendation. Use for "what could go wrong", "risk analysis", "stress test this project", "failure modes", or before a project moves from evaluating to active.
argument-hint: "<project-name>"
metadata:
  generated_from: ".claude/skills/pre-mortem/SKILL.md"
  source_sha256: "06dc7aa89e05e3fc29a9fa11481452dc933cb940b767b046118edd012d6d51e2"
  x_generated_note: "do not edit — regenerate with: uv run core/scripts/build_adapters.py"
---

# Pre-mortem

Imagine the project has failed 6 months from now. Work backward to identify why, then create a ranked risk matrix with concrete mitigations.

## Quick Start

User: `/pre-mortem campaign-optimizer-simulation`
Result: Reads all project artifacts, generates a pre-mortem analysis with ranked risks and mitigations, saves to `projects/campaign-optimizer-simulation/pre-mortem.md`.

## Instructions

### Step 1: Parse Arguments

Check the arguments provided when you were invoked for a required `<project-name>`.

If no project name is provided, ask the user which project to analyze.

### Step 2: Validate Project Name

**Security check:** Reject any project name containing `..`, `/`, or non-alphanumeric characters besides hyphens.

Check if `projects/<project-name>/` exists. If not, list available projects.

### Step 3: Read Project Context

Read all available project artifacts:
1. `projects/<project-name>/idea.md` (required)
2. `projects/<project-name>/prd.md` (if exists)
3. `projects/<project-name>/lean-canvas.md` (if exists — key source for business risks)
4. `projects/<project-name>/gtm-plan.md` (if exists — key source for market risks)
5. `projects/<project-name>/user-stories.md` (if exists — key source for execution risks)
6. `knowledge/research/projects/<project-name>.md` (if exists — competitor/market risks)
7. `projects/<project-name>/spec.md` (if exists — §23 Architecture Decisions carry the reversibility rating)
8. Glob `knowledge/decisions/*<project-name>*` (if any — decision records with their own reversibility assessment; a record carrying `unverified:` is still used, labelled `Unverified: <claim> (since <date>)` wherever it is cited)

The more artifacts available, the richer the pre-mortem. Minimum requirement is idea.md.

### Step 4: Check for Existing Pre-mortem

Check if `projects/<project-name>/pre-mortem.md` already exists.

If it does, ask the user: Overwrite or Skip.

### Step 5: Generate Pre-mortem

Imagine it is 6 months from now and the project has **completely failed**. Generate failure scenarios across these risk categories:

1. **Market risk** — Nobody wants this. The problem isn't real or painful enough.
2. **Competition risk** — A competitor launched something better, faster, or free.
3. **Execution risk** — Took too long to build. Scope crept. Never shipped.
4. **Technical risk** — Key technical assumption was wrong. Architecture doesn't scale.
5. **Business model risk** — Users came but nobody paid. Pricing was wrong.
6. **Distribution risk** — Couldn't reach the target audience. Channels didn't work.
7. **Team/resource risk** — Solo founder burnout. Not enough time alongside day job.
8. **Timing risk** — Market shifted. Platform changed APIs. Regulation changed.

For each **relevant** category, generate 1-3 specific failure scenarios grounded in the project's actual context (not generic risks). If a category clearly doesn't apply to this project (e.g., "Team/resource risk" for a throwaway internal tool), skip it rather than invent a risk to fill the slot.

### Step 6: Write the Pre-mortem

Read the template at `references/pre-mortem-template.md` and fill each section from the project context and failure scenarios generated in Step 5.

A mitigation that cuts, defers or restricts something the PRD asks for names the concrete harm it prevents: lost data, a send to a third party, an unplanned spend, an irreversible step, a missed kill date. Caution with no named harm, such as a policy nobody has confirmed, is an open question for the owner, not a cut.

The document opens with `## One-way doors`, above the Risk Matrix: every decision rated `irreversible` in the spec's §23 or in a decision record read at Step 3, with what the undo would cost and whether it has been confirmed yet. (RW-2026-09-12-15) Write "No one-way doors recorded." when there are none — silence reads as "none found" and "none looked for" alike. A door is not a risk row; it is a decision the project cannot take back, and it belongs where the reader meets it first.

### Step 7: Save the Pre-mortem

Save to `projects/<project-name>/pre-mortem.md`.

### Step 8: Update Project Resource Refs

Add `projects/<project-name>/pre-mortem.md` to the idea.md `resource_refs` array.

### Step 8.5: Quality Flags (soft, non-blocking)

After saving, run the 9-item anti-patterns check from
`references/anti-patterns.md` against the pre-mortem you
just wrote. Print a structured review in this exact shape:

```
Pre-mortem Review: <project-name>

Completeness: X/<N> risks with owner + trigger + score
One-way doors: K (ADR-n (title) → <undo cost>, …) | none recorded
Issues (K):
  1. [#N <name>] <what it costs if this stands — no bare identifier>. Fix: <one sentence of intent>. Basis: <at most two sentences>.
  2. [#N <name>] <what it costs if this stands — no bare identifier>. Fix: <one sentence of intent>. Basis: <at most two sentences>.
Strengths:
  ✅ <at least one — what the pre-mortem does well>
Readiness: Ready for review | Minor gaps | Major gaps
Second-opinion trigger: No | Yes (<reason>)
```

**Readiness rubric (uniform across /prd, /spec, /gtm-plan, /pre-mortem):**
- `Ready for review` — 0 issues
- `Minor gaps` — 1–4 issues
- `Major gaps` — ≥5 issues

**Second-opinion trigger = Yes** if `Major gaps`, OR if the pre-mortem ends with a
`Go` recommendation despite any critical-severity risk having no kill criterion
(anti-pattern #5).

Each Issues line is decision-first: the opening sentence is the cost of leaving the
finding as it stands and carries no bare identifier, the Fix is one sentence of
intent, and the Basis is at most two sentences with the full trace available on
request. (RW-2026-09-12-18) Gloss every identifier at its first mention in a line —
`Risk 3 (first false positive)`, `ADR-2 (single-tenant schema)` — and leave later
mentions in that line bare. (RW-2026-09-12-17)

If 0 issues, the Issues block renders `Issues: none`. Always emit at least one
Strength — if nothing stands out, name the single most credible risk identified.

**Do not block the save.** These are informational — the user decides whether to act on them.

### Step 9: Present Summary

Present:
- One-way doors recorded, each as `ADR-n (title)` with its undo cost, or "none recorded"
- Total risks identified and severity breakdown
- Top 3 critical/high risks with one-line descriptions
- Go / No-Go recommendation
- Top 3 actions before building
- **Readiness verdict from Step 8.5** (Ready for review / Minor gaps / Major gaps)
- Any quality flags from Step 8.5
- Suggested next step

## Notes

- **No external calls:** This skill works entirely from local project files. No Perplexity needed.
- **Honesty over encouragement:** A pre-mortem that finds no critical risks is useless. Push hard to find real failure modes.
- **Kill conditions:** Every critical risk should have a kill condition — a concrete signal that means "stop working on this." This prevents sunk-cost thinking.
- **Best timing:** Run after lean canvas and GTM plan are done (more data = better risks), but before user stories and sprint planning (no point planning execution for a doomed project).
