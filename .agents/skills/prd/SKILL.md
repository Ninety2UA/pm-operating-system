---
name: prd
description: |-
  Generates a project's prd.md (Product Requirements Document). Use for "create a prd", "write prd for", "plan this feature", "spec out", "requirements for", "product spec", "what should we build", when the user describes a product idea in enough detail to formalize, or when a new or existing project lacks a prd.md (also from /process-backlog). Not for early brainstorming or idea capture (idea.md). Runs non-interactively by default; `--ask` asks clarifying questions.
argument-hint: "<project-name> [--ask]"
metadata:
  generated_from: ".claude/skills/prd/SKILL.md"
  source_sha256: "34be83ec03e71d844b51be2e6e2f7dd5d8b5efea618e18a5637753bcd0e71773"
  x_generated_note: "do not edit — regenerate with: uv run core/scripts/build_adapters.py"
---

# Generate a Product Requirements Document

Create a comprehensive PRD that serves as the authoritative spec for a project — aligning
thinking and guiding what gets built. The PRD balances thoroughness with practicality
for a solo builder or small team.

**Every section earns its place — a PRD nobody reads is worthless. It's your voice in the
room when you're not there. Be crisp, not complete: cut anything that doesn't help someone
decide or build.**

The skill is **automation-first**: running `/prd <name>` drafts a complete PRD by
inferring all required fields from `idea.md` + `GOALS.md`, with low-confidence fields
flagged inline. Pass `--ask` when you want guided clarification via structured questions.

## Quick Start

**Default (non-interactive — automation-safe):**
`/prd ad-spend-anomaly-detector`
Reads idea.md + existing artifacts, auto-infers hypothesis / goal / scope / segment /
riskiest assumption, drafts a 10-section PRD to `projects/ad-spend-anomaly-detector/prd.md`,
flags low-confidence inferences inline, prints a summary, and returns without blocking.

**Opt-in interactive:**
`/prd ad-spend-anomaly-detector --ask`
Calls structured questions once with up to 4 batched questions (options drafted from
idea.md and GOALS.md; you choose), adds one constraints call only when
stack detection leaves a hard constraint open, then drafts the PRD with your answers.

For a complete example, read `references/example-prd.md`.

## Instructions

### Step 1: Parse Arguments and Gather Context

Parse the arguments provided when you were invoked for:
- Required `<project-name>`
- Optional `--ask` flag (triggers interactive clarification; default is non-interactive)

Reject any project name containing `..`, `/`, or characters besides letters, numbers,
and hyphens.

Then:
1. Read `projects/<project-name>/idea.md` for project context and scope.
2. Read `GOALS.md` to understand how this project connects to broader goals and OKRs.
3. Check if `knowledge/research/projects/<project-name>.md` exists — if so, read the
   validation brief for market context.
4. Check if `projects/<project-name>/lean-canvas.md` exists — if so, use its business
   model insights.

If no idea.md exists, refuse to proceed — the skill does not fabricate PRDs from
scratch. Tell the user to run `/process-backlog` or describe the project in a new
`idea.md` first.

### Step 2: Clarifying Inputs (default non-interactive; `--ask` opt-in)

The skill needs 5 slots filled before drafting: Hypothesis, Primary goal/OKR, Scope,
Primary user segment, Riskiest assumption.

**Constraints first (before the Scope slot is filled):** scope set against an unstated
quality bar is scope nobody agreed to, so gather hard constraints first, on both paths.

1. **Detect before asking.** Read what is on disk — manifest and config files such as
   `package.json` / `pyproject.toml`, lint and test configuration, CI config, and a
   sibling project's `spec.md` §1 when one exists — to establish the stack and the
   quality bar already in force. Never infer these from memory.
2. **At most four constraint questions, each with a usable default.** Ask only what
   detection left open (target platform, non-negotiable integrations, hard budget or
   latency ceilings, compliance or data-handling limits). On the default path take
   every default and flag it `[INFERRED — default constraint, rerun with --ask to
   confirm]`; on `--ask`, batch the open ones into one extra structured questions call
   with the default option marked `(Default)`.
3. **Split rules into a floor and ratchets.** The **floor** is always enforced and
   never negotiated per feature: no new lint or type-check suppressions, no
   unimplemented stubs, no skipped tests, no lowered thresholds. A **ratchet** records
   today's measured value (test coverage, p95 latency, bundle size, error rate) and
   requires it not fall — never invent a target the project has not yet reached.
4. **Record them where the PRD already has a home:** the floor under §5.5 Technical
   Considerations; each ratchet as a §7c Guardrail row whose threshold is today's
   measured value. The speclet carries them as bullets under "What we'd need to
   believe" only when a constraint would kill the idea. (RW-2026-09-11-1)

**Competing readings first (both paths).** When idea.md could describe more than one
problem (a one-line backlog item often can), name the two or three readings before
filling any slot, each with the term that names it and the sign in idea.md that tells
it apart from the others. Draft for the most likely reading and say in one line why;
record the others as one §9 `[Owner: self]` open question (at the idea stage, a line
under Riskiest assumption). On `--ask`, the readings become the Hypothesis options.

**Default path (no flag — used by `/process-backlog` and other batch callers):**
Auto-infer each slot from `idea.md` + `GOALS.md`. Never block on user input.

1. **Hypothesis** — infer from idea.md Context / Scope / problem framing; fill the
   canonical template: "We believe [user] will [behavior] because [reason]; we'll know
   if [metric crosses threshold]."
2. **Primary goal/OKR** — match idea.md topic to an objective in `GOALS.md` by
   semantic similarity; format as `GOALS.md › [Objective] › [KR#]`.
3. **Scope** — default to "Moderate" unless idea.md explicitly indicates otherwise
   (e.g., "quick MVP" → Minimal, "full solution" → Full).
4. **Primary user segment** — extract from idea.md Target Users / Context; otherwise
   best-guess from the problem description.
5. **Riskiest assumption** — pick the single assumption whose failure would kill the
   project, drawn from signals in idea.md.

Any slot where inference confidence is low **must** be flagged inline in the PRD:

```
**Hypothesis:** We believe... — [INFERRED — low confidence, rerun with --ask to refine]
```

Use the same `[INFERRED — low confidence, rerun with --ask to refine]` suffix on any
other field that was guessed rather than confidently derived.

**Opt-in path (`--ask` passed):** Call structured questions **once** with up to **4**
batched questions, their options drafted from idea.md + GOALS.md. The
structured questions schema caps each call at 4 questions and
each question at 4 options (the tool auto-provides a free-text "Other" slot — do
not add it manually):

1. **Hypothesis** — 3 AI-drafted options + "Draft best guess, I'll revise" (4 total).
2. **Primary goal/OKR** — top-3 most-relevant `GOALS.md` objectives + "Not in GOALS.md
   (flag for refresh)" (4 total).
3. **Scope** — Minimal / Moderate / Full / Unsure (4 total).
4. **Primary user segment** — top-2 segments from idea.md + "Both" + "Unsure" (4 total).

These four are product questions, which only the owner can settle: give each option
its trade-off in a few words, mark none `(Recommended)` and pre-select none, so the
owner chooses instead of confirming a guess. Constraint questions keep their
`(Default)` option (constraint rule 2 above).

**Riskiest assumption is not its own question** — to stay within the 4-question cap,
the LLM always auto-infers it from the other 4 answers plus idea.md signals. If the
inference confidence is low, flag it inline: `**Riskiest assumption:** [one sentence]
— [INFERRED — low confidence, rerun with --ask after refining earlier slots]`.

Never skip the write — the skill always produces a PRD file, even if every field ends
up inferred.

### Step 3: Research (only when `--ask` was passed)

Research is gated **strictly** by the `--ask` flag — that flag is the only observable
signal the skill has to tell an interactive run apart from a batch invocation by
`/process-backlog` or any other automated caller. **If `--ask` was not passed, skip
this step entirely** — no Perplexity calls, no network latency, no cost.

If `--ask` was passed AND the gathered context lacks market data or competitor
insight, you MAY run a focused research query using `perplexity_search` or
`perplexity_ask`:
- Who are the target users and what problem are they experiencing?
- What existing solutions or competitors serve this space?
- What's the opportunity signal — are people searching for this, paying for
  alternatives?

Keep research lightweight — the PRD captures what to build, not a full market
analysis (that's what `/validate-project` is for). If the user wants deeper research
on a direct non-`--ask` invocation, tell them to rerun with `--ask` or use
`/validate-project` first.

### Step 4: Think Before Writing

Before drafting, work through these questions:
- What problem are we solving, and for whom?
- Why now — has something changed that makes this timely?
- How will we know it succeeded? What's the measurable outcome?
- What's the smallest version that delivers value?
- What assumptions are we making that could be wrong?
- What's the riskiest assumption, and how will MVP test it?
- Which requirements are **P0** (kill-the-release), **P1** (important), **P2**
  (nice-to-have)?

Then read `references/good-vs-bad.md` — it shows the bad→good form of
a Hypothesis, Problem/Evidence, Success Metric, and Scope line. Match the "good" column:
specific, numeric, falsifiable.

### Step 5: Write the PRD

Read the PRD template at `references/prd-template.md` and fill in
each section. The template has 10 top-level sections — use all of them at the
`evaluating` and `active` stages. **At the `idea` stage, emit only the lightweight
speclet subset defined in Step 6, not all 10 sections.** Adapt depth to the project's
pipeline stage per the Step 6 rubric.

Before writing, read both `references/anti-patterns.md` (avoid each
of the 12 patterns) and `references/good-vs-bad.md` (match the
"good" column for each section).

**Objective shape (§3, evaluating+):** open §3 with two lines — `**Objective:**` states
the outcome the project exists to produce, in the user's or the business's terms, and
`**Means:**` is one line naming the approach that produces it and pointing at §5 for
the mechanism (never restate §5 here). Litmus for the Objective line: *if the
implementation changed, would this still be the goal? If not, it is a means* — move it
to the `Means:` line and write the outcome it serves. The same litmus applies to the
speclet's §2 goal link at the idea stage. Key Results stay under the Objective, as
before. (RW-2026-09-11-11)

Write for clarity — short sentences, no jargon. Write so a non-technical reader can
follow along. If a sentence requires domain knowledge to parse, rewrite it. Before
saving, re-read the draft as someone who never saw this session: cut references to
the conversation ("as discussed", "the earlier option"), spell out shorthand and
acronyms at first use, and state the settled requirement, not how the draft got there.

**Owner asks left out.** idea.md is the owner's own words; an inferred slot is not.
Anything idea.md asks for that this PRD defers, drops or narrows gets its own §9 line,
`[Owner: self] idea.md asks for <X>; this PRD <defers | drops | narrows> it because
<reason>. Keep the cut or restore it?`, besides its Won't-build entry (at the idea
stage, which has neither, the same line goes under Riskiest assumption), and Step 8
lists these lines. A cut the owner never sees is a decision made for them.

### Step 6: Adapt Depth to Project Stage

Read the `project_status` from idea.md frontmatter (idea / evaluating / ready / active)
and use this rubric:

| Stage | Lines | Output |
|---|---|---|
| idea | 30–60 | **Speclet** — frontmatter + the 4 slots below. Not all 10 sections. |
| evaluating | 150–250 | Full template; 4–6 features, 6–10 FRs, 4–6 stories. |
| active (incl. ready) | 200–300 | Full template; 5–8 features, 10–15 FRs, 6–10 stories. |

At **idea** stage, do **not** draft a full PRD — a committed spec for an uncommitted idea
is wasted work. Emit a **speclet**: the YAML frontmatter (with `stage: idea`) plus only
these four slots:
1. **§1 Hypothesis** — the canonical "We believe…" line.
2. **§2 Problem / Background** — the problem, who has it, and the `GOALS.md › Objective ›
   KR#` link.
3. **Riskiest assumption** — the single assumption whose failure kills the idea.
4. **What we'd need to believe** — 2–4 bullets that must hold for this to be worth
   pursuing (these become the validation checklist).

Sections 3–10 are intentionally omitted until the project is promoted to `evaluating`,
which triggers the full template. Use the "Idea-stage speclet" block at the top of
prd-template.md as the exact shape.

At **evaluating** stage, all 10 sections filled. MVP Entry / Exit / Kill criteria
required.

At **active** stage (incl. `ready`), Section 5.3 User Stories and 5.4 Functional
Requirements get full detail; acceptance criteria must be Given/When/Then-style or
explicit checklist conditions.

### Step 7: Save the PRD

Save to `projects/<project-name>/prd.md`.

Ensure the `projects/<project-name>/` directory exists (create with `mkdir -p` if
needed).

### Step 7.5: Quality Flags (soft, non-blocking)

After saving, run the 12-item anti-patterns check from
`references/anti-patterns.md` against the PRD you just wrote.
Print a structured review in this exact shape:

```
PRD Review: <project-name>

Completeness: X/10 sections populated (or N/4 speclet slots at the idea stage; plus any conscious skips per Step 6)
Issues (K):
  1. [#N <name>] <one-line description>. Fix: <specific suggestion>.
  2. [#N <name>] <one-line description>. Fix: <specific suggestion>.
Strengths:
  ✅ <at least one — what the PRD does well>
Readiness: Ready for review | Minor gaps | Major gaps
Second-opinion trigger: No | Yes (<reason>)
```

**Readiness rubric (uniform across /prd, /spec, /gtm-plan, /pre-mortem):**
- `Ready for review` — 0 issues
- `Minor gaps` — 1–4 issues
- `Major gaps` — ≥5 issues

**Second-opinion trigger = Yes** if `Major gaps`, OR if the PRD describes an AI/LLM
surface but ships without at least one `[INFERRED]` flag on the AI behavior contract
slot (a signal the downstream `/spec` will need `--ask`).

If 0 issues, the Issues block renders `Issues: none`. Always emit at least one
Strength — if nothing stands out, name the single best-filled section.

**Adversarial pass (interactive only):** When `Second-opinion trigger: Yes` **and**
`--ask` was passed, offer one role-based re-read via a single structured question with
options — **Skeptic** (attack the riskiest assumption and evidence gaps), **Engineer**
(probe feasibility and hidden/orphan FRs), **Designer** (probe the user flow and whether
the §4 workarounds are realistic), **Skip**. On a non-Skip choice, re-read the PRD through
that lens and **append** a short `Adversarial pass (<role>, same-context): <2–4 findings>`
block to the printed review, ending with `Same-context review, not independent.`: the
re-read runs in the session that wrote the PRD and shares its assumptions. Do **not**
rewrite `prd.md`. On the default non-interactive path (no
`--ask`), never offer this — just print the `Second-opinion trigger` line as before.

**Do not block the save.** These are informational — the user decides whether to act
on them.

### Step 8: Present Summary

Present a concise summary:
- One-line project description
- Primary target user segment
- MVP scope (3-5 bullet points)
- Key assumptions to validate
- Owner asks left out (Step 5), each as its keep-or-restore question, or `none`
- **Readiness verdict from Step 7.5** (Ready for review / Minor gaps / Major gaps)
- Any quality flags printed in Step 7.5
- Suggested next step in the pipeline (e.g., "Run `/validate-project` to research the
  market", "Run `/lean-canvas` to evaluate the business model", or "Run `/prd <name>
  --ask`" if confidence is low)

## Quality Standards

- Every section should connect back to the user's problem — if a section doesn't serve
  the user, it doesn't belong in the PRD.
- Flag assumptions explicitly rather than stating them as facts.
- **Workarounds are proof of pain** — every entry in the §4 *Current Workaround* column
  should surface as a concrete §8 Evidence bullet. A workaround a user already built is
  the cheapest evidence the problem is real.
- Use concrete numbers and specifics over vague language ("reduce load time by 50%",
  not "improve performance").
- The MVP section is the most important — be opinionated about what's in and what's
  out.
- Write so a non-technical reader can follow — if a sentence requires domain knowledge
  to parse, rewrite it.
- User stories must have verifiable acceptance criteria — "works correctly" is bad,
  "shows confirmation dialog before deleting" is good.
- Functional requirements must be testable and unambiguous.
- **Each functional requirement tagged `[P0]`, `[P1]`, or `[P2]` inline** — format
  `FR-N [P-tier]: <behavior>`.
- **Success metrics split into `### 7a. Leading indicators`, `### 7b. Lagging
  indicators`, and `### 7c. Guardrail metrics`** (periods match the template's exact
  heading form), each with a Frequency column. 7c names counter-metrics that must not
  degrade (latency, error rate, cost) with a threshold instead of a target.
- **Open Questions each carry an `[Owner: eng / user-research / data / self]` prefix.**
- **§3 Objective is an outcome; the approach lives on a separate `Means:` line** —
  "ship X" is a means, not a goal.
- Keep the total PRD within the stage band per Step 6.

## Checklist

Before saving the PRD, verify:

- [ ] Parsed `--ask` flag correctly (interactive only when passed)
- [ ] At `evaluating`/`active`: all 10 sections filled (or consciously skipped per the
      Step 6 rubric). At `idea`: the 4 speclet slots filled (§1 Hypothesis, §2
      Problem/goal link, Riskiest assumption, What we'd need to believe) — items marked
      (evaluating+) below are N/A for a speclet.
- [ ] Section 1 contains a `**Hypothesis:**` line at the top
- [ ] Section 2 cites the primary Goal/OKR as a bullet (`GOALS.md › ... › KR#`)
- [ ] Constraints gathered before the Scope slot (Step 2): stack + quality bar detected
      from disk, floor + ratchets recorded (§5.5 / §7c), open constraints defaulted and
      flagged
- [ ] (evaluating+) §3 opens with `**Objective:**` (outcome) and a separate
      `**Means:**` line — the litmus holds for the Objective
- [ ] (evaluating+) Key Results are measurable with targets and timeframes
- [ ] (evaluating+) User stories are small, specific, with verifiable acceptance
      criteria, each carrying a `**Tied to FR:**` line
- [ ] (evaluating+) Functional requirements are formatted `FR-N [P0|P1|P2]: <behavior>`
- [ ] (evaluating+) Each assumption has a `tested-in-MVP: yes/no + method` column
- [ ] (evaluating+) MVP scope is opinionated — "Won't build" list is non-empty and tags
      `(permanent)` vs Phase-2-deferred items
- [ ] (evaluating+) MVP has explicit `Entry criteria`, `Exit criteria`, `Kill criteria`
- [ ] (evaluating+) Success metrics split into Leading (7a) and Lagging (7b) with a
      Frequency column; Guardrail (7c) added where the change could regress latency /
      error rate / cost
- [ ] (evaluating+) Section 8 Evidence has real bullets OR the explicit gap-flag line
- [ ] (evaluating+) Each open question carries `[Owner: …]` prefix
- [ ] (evaluating+) Contacts identified with a "Why them" column (specific reason listed)
- [ ] Saved to `projects/<project-name>/prd.md`
- [ ] Line count within stage band per Step 6 rubric
- [ ] Soft quality flags printed in Step 7.5 (if any)

## Notes

- PRDs are living documents — they evolve as the project progresses through the
  pipeline.
- If a validation brief or lean canvas exists, incorporate their findings rather than
  repeating the research.
- The PRD complements but doesn't replace the idea.md — idea.md captures the original
  spark, the PRD formalizes the spec.
- User stories in the PRD are initial high-level stories — the `/user-stories` skill
  later decomposes these into detailed buildable stories when the project is
  activated.
- **PRD does not duplicate adjacent skills:** no TAM / market-size analysis (that's
  `/validate-project`), no cost / revenue or pricing tiers (`/lean-canvas`), no
  channel / launch timeline (`/gtm-plan`), no failure-mode matrix (`/pre-mortem`).
  Link to those artifacts when they exist; summarize each in one line at most.

## Rationalization guard

The PRD Rule (every prd.md is generated by this skill, never written manually) has no exceptions. Common rationalizations, pre-answered:

- *"It's a tiny project — a manual PRD is faster."* Speed is not the point; consistency of structure is what makes 100+ PRDs comparable and pipeline-scorable.
- *"The user described it fully; I'll just transcribe."* Transcription skips the sections that force product thinking (guardrail metrics, adversarial review). Run the skill.
- *"Constraints are an engineering detail — the spec will catch them."* The spec pins a stack; it cannot recover a quality bar the PRD never wrote down. Detect the floor and ratchets before the Scope slot is filled, or scope is set against a bar nobody agreed to.
- *"The objective is obviously 'ship X'."* "Ship X" is a means. If a different implementation would still satisfy the goal, write the outcome as the Objective and put X on the `Means:` line.
- *"I'll write it now and backfill with the skill later."* Later never comes, and a manual file poisons duplicate detection. Red flag: an Edit/Write call targeting `prd.md` outside this skill is a violation, not a shortcut.
