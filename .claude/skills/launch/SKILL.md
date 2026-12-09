---
name: launch
model: inherit
effort: high
description: Runs one project through the evaluation pipeline (validate, lean canvas, GTM, competitive analysis, pre-mortem, spec, user stories) with a Go/No-Go gate after Stages 1, 2, 3 and 5, moving its status from idea to active. Use for `/launch <project-name>`, "run the pipeline on X" or "is X worth building". Resumes at the first stage not yet passed unless `--from <stage>` is given.
allowed-tools: Read Write Edit Glob Bash mcp__manager-ai__* mcp__plugin_slack_slack__*
argument-hint: "<project-name> [--from <stage>]"
---

# Launch Pipeline

Chain the full evaluation pipeline for a project. Each stage produces an artifact, and each gated stage (1, 2, 3 and 5) ends at a Go/No-Go before the run goes on.

## Step 1: Parse arguments

- Required: `<project-name>` — the folder name under `projects/`.
- Optional: `--from <stage>` — start from a specific stage (skip earlier ones).

Valid stages, the tokens for Stages 1 to 7 in order: `validate`, `lean-canvas`, `gtm`, `competitive`, `pre-mortem`, `spec`, `user-stories`.

## Step 2: Check current state

Call `mcp__manager-ai__get_project_artifacts` for the project (ignore its `next_skill` and `pipeline_complete`: they know neither gates nor Stage 6, so `pipeline_complete: true` means only that the artifact files exist, never that a stage passed), read `projects/<project-name>/idea.md` (frontmatter and Progress Log), and check for `spec.md`, which that tool does not report.

If `idea.md` carries a `kill_check:` date that is today or earlier, ask that check (Stage 5) before anything else.

If `--from` is specified, start there: the owner is skipping on purpose, and that is taken as given. Otherwise start at the first stage, in order, that has not passed:

- **Gated stages (1 Validate, 2 Lean Canvas, 3 GTM, 5 Pre-mortem)** pass only on a recorded Go: a Progress Log line `launch gate <stage>: Go` (`<stage>` is the Step 1 token), a recorded Go for a later gated stage (it covers every gate before it), or `project_status` (`evaluating` covers Validate; `ready` or `active` covers all four). An artifact on disk without a recorded Go shows that its stage started, not that it passed (a batch, a standalone run or an interrupted run leaves one): present its findings and ask its Go/No-Go instead of rerunning the stage.
- **Stage 6 Spec** has no gate and passes when `spec.md` exists.
- **Stage 7 User Stories** has no gate but passes only when `project_status` is `active` or the Progress Log carries `launch gate user-stories: done`. A `user-stories.md` without either does not count: a standalone `/user-stories` (with or without `--tasks`) or an interrupted run can leave task files missing, and none of them runs the door gate or moves the project to `active`. Resume there; Stage 7 keeps the stories and adds only the missing tasks.
- Stage 4 (Competitive Analysis) is optional: a resume never starts there, and the run offers it only on the way from Stage 3 to Stage 5.

Present: "Project **[name]** has: idea ✓, prd ✓, validation ✗. Starting from validation." with the stage the rules above chose.

## Step 3: Run pipeline stages

Execute each stage in order. After each, present the key findings; after each gated stage (1, 2, 3 and 5) ask **Go / No-Go**. Only Stage 4 can be skipped.

**Stage 1: Validate**
- Invoke `/validate-project <project-name>`.
- Present: Market exists? Competitors? Opportunity strength?
- Go/No-Go: "Does this market opportunity justify further evaluation?"

**Stage 2: Lean Canvas**
- Invoke `/lean-canvas <project-name>`.
- Present: Business model strength? Revenue model? Key risk?
- Go/No-Go: "Is this business model viable enough to plan a launch?"

**Stage 3: GTM Plan**
- Invoke `/gtm-plan <project-name>`.
- Present: Beachhead segment? Top channels? Pricing?
- Go/No-Go: "Is the go-to-market plan realistic for your resources?"

**Stage 4: Competitive Analysis** (optional — skip if the market is clearly uncontested)
- Invoke `/competitive-analysis <project-name>`.
- Present: Top threats? Key gaps? Differentiation opportunity?
- No blocking Go/No-Go. Present findings and continue.

**Stage 5: Pre-mortem**
- Invoke `/pre-mortem <project-name>`.
- Present: Critical risks? Top 3 actions? Go/No-Go recommendation?
- Go/No-Go: "Are the risks acceptable? Ready to build?"
- On Go, set a dated kill-or-continue check: take the pre-mortem kill condition that can be judged soonest, turn its timeframe into a calendar date (ask the owner for a date when no condition has one), and write `kill_check: YYYY-MM-DD` to the `idea.md` frontmatter and `kill-or-continue check due <date>: <condition>` to the Progress Log. When the date arrives (Step 2, `/morning`), the owner answers Kill, which runs the No-Go handling, or Continue, which logs the owner's reason and moves the check to the next pre-mortem kill condition not yet judged: a new `kill_check` and a new `kill-or-continue check due <date>: <condition>` line, or no `kill_check` when none remains. A `ready` or `active` project that never got a `kill_check` gets one only from a Stage 5 rerun (`--from pre-mortem`).

**Stage 6: Spec**
- Invoke `/spec <project-name>`.
- Present: System shape, chosen stack, P0 components, INFERRED count.
- No blocking Go/No-Go — spec is the build contract, not a kill-decision gate. Continue to Stage 7.

**Gate: one-way doors** (runs before Stage 7 on every run that reaches Stage 7: a full run, a resume, or a `--from` run at any stage)

A one-way door is a decision the project cannot take back cheaply. The gate is keyed on what is on disk, not on which stages this run happened to execute, so a resumed run never walks past a door an earlier run recorded. (RW-2026-09-12-15)

1. Read `projects/<project-name>/spec.md` §23 and collect every architecture decision whose `**Reversibility:**` reads `irreversible`. Also read the decision records the spec's `related_adrs` names under `knowledge/decisions/`, pairing each with the ADR whose title it matches, and follow each record's `amended_by:` to the end of its chain (an amending record need not be in `related_adrs`): the newest record in the chain is the decision in force. When it differs from the ADR's `**Decision:**` line, say the spec is behind its record and suggest `/spec <project-name> --deepen` alongside the door's question.
2. Read the `idea.md` Progress Log and subtract every door that already carries a line `one-way door confirmed: ADR-n (<title>): <decision>`. The title is matched, not only the number, because a spec rebuild renumbers ADRs. A confirmation expires when the decision changes: compare the line's `<decision>` with the decision in force (the `decision:` frontmatter of the newest record in the chain, or the ADR's `**Decision:**` line where no record exists), as text; when they differ, or the line records none, the door is asked again.
3. If nothing remains, say so in one line and continue to Stage 7.
4. For each remaining door, present three things and ask for an explicit confirm on that door alone: the decision, what undoing it would cost (the migration, contract, or dependent system the rationale names), and the alternatives the ADR rejected. Where the decision record carries `unverified:`, show `Unverified: <claim> (since <date>)` beside the decision. Do not batch several doors into one question.
   - **Confirmed:** append `one-way door confirmed: ADR-n (<title>): <decision>` to the `idea.md` Progress Log, where `<decision>` is the decision in force copied verbatim from where step 2 compares it, so the Step 4 re-run finds the door confirmed and never asks it twice, then move to the next door.
   - **Declined:** append `one-way door ADR-n (<title>) declined — revise spec` to the Progress Log, leave `project_status` at `ready`, stop the run before Stage 7, and suggest `/spec <project-name> --deepen` to revise the decision. A declined door is not a project No-Go: nothing is archived or paused, and the No-Go handling below does not apply.

**Stage 7: User Stories**
- Invoke `/user-stories <project-name> --tasks`. When `user-stories.md` already exists (a resume), answer its Step 4 with **Skip**: the stories are kept and its Step 8 creates only the task files not yet made. Except when they are stale: if `spec.md` has a §20 Work Breakdown Structure and the stories cite none of its T-IDs (they predate the spec), ask the owner first whether to regenerate them (answer **Overwrite**; task files made from the old stories stay: list them, and offer to move to `tasks/archive/` those no new story covers) or keep them (**Skip**). Never keep stale stories without asking.
- Present: MVP scope, story count, estimated hours.
- Note: `/user-stories` is explicitly a decomposer — it will NOT change `project_status`. That update is owned by `/launch` in Step 4 below (set to `active` only after `/user-stories` completes successfully).
- Once Step 4 has re-run the door gate and written `active` (not before), say: "Project is now active. Run `/sprint-plan` to plan your first sprint."

## Step 4: Update project status

After each gate's Go (Stages 1, 2, 3 and 5), append `launch gate <stage>: Go`, with the Step 1 token, to the `idea.md` Progress Log (Step 2 reads it on a resume), and update the frontmatter:

- After Stage 1 (Validate): `project_status: evaluating`
- After Stage 5 (Pre-mortem Go): `project_status: ready`
- After Stage 7 (User Stories): `project_status: active`, and `launch gate user-stories: done` in the Progress Log

Stage 6 (Spec) does not change `project_status` — the project remains `ready` until Stage 7 completes.

Before writing `active`, re-run the one-way door gate against what is on disk now. Stage 6 and Stage 7 can add or renumber ADRs, so a door recorded after the first pass would otherwise reach `active` unconfirmed. (RW-2026-09-12-15) An unconfirmed door leaves the project at `ready` and stops the run.

## No-Go handling

If the user says No-Go at any stage:

- Ask: "Archive this project, or pause for later?"
- Before either status change, write `projects/<project-name>/shelved.md`, a short page a later reader can act on without this session: what was tried and why; what each stage found, with its numbers and the artifact they came from; why it stopped (the gate and the finding that decided it); what would reopen it, as a signal someone could observe; and what was never run. A stopped project with no write-up loses everything its stages learned except one log line. `validate.py --staleness-report` lists archived and paused projects that have none.
- Archive: Set `project_status: archived` with `outcome_kind: dropped` and a one-line `outcome:`, note reason in Progress Log with a link to `shelved.md`.
- Pause: Set `project_status: paused`, note reason in Progress Log with a link to `shelved.md`.
- Either way, remove `kill_check` from the frontmatter.
- Suggest: "Run `/prioritize` to pick a stronger project to evaluate."

## Step 5: Post decision to Slack (optional)

At the end of a run that recorded a gate's Go, made the project `active` at Stage 7 (even when this run asked no gate), or ended in a No-Go that archived or paused it, ask: "Post this decision to #os-progress?" A run that did none of these (a declined door, a kill-or-continue Continue) offers nothing.

- Go: "[Project Name] — GO. Moving to [status]. [One-line MVP scope]."
- No-Go: "[Project Name] — NO-GO. [Archived/Paused]. Reason: [one line]."

Use `mcp__plugin_slack_slack__slack_send_message` to `#os-progress`. If Slack MCP is unavailable, skip silently.

## Batch evaluation

Batch evaluation runs Stages 1 to 5 only — it stops at the pre-mortem and never reaches the spec, the door gate, or user stories. A one-way door found during a batch is recorded in the artifacts and left for an owner-run `/launch` to confirm; nothing in a batch moves a project past `ready`. (RW-2026-09-12-15)

<!-- host:claude-code -->
When the user asks to run several projects through evaluation at once, do not loop this pipeline serially: dispatch the batch-evaluator flow as a Workflow fan-out (one agent per project running the per-project evaluation, then a merge/ranking stage). Workflows are owner-triggered — never start one from a scheduled run (adoption matrix: unattended-allowed no).
<!-- host:fallback (portable hosts see only this section) -->
When the user asks to run several projects through evaluation at once, run them sequentially with the batch-evaluator instructions, one project at a time, then present the comparative ranking.
<!-- host:end -->

## Rationalization guard

Every stage produces its artifact by invoking its skill, each gated stage (1, 2, 3 and 5) ends at its Go/No-Go, and project status moves only as Step 4 lists, with no exceptions. Common rationalizations, pre-answered:

- *"The validation looks strong — I'll run the next two stages before asking."* The gate after each gated stage is where the owner kills a weak project for the price of one stage. Stop and ask after every one.
- *"I know this market; I'll summarize instead of invoking the stage skill."* A stage without its artifact on disk did not run. Invoke the skill; a summary written here is not an artifact.
- *"The pre-mortem passed, so mark the project active now."* Only Stage 7 moves a project to `active`. Status edits follow Step 4 exactly.
- *"The owner skipped competitive analysis, so the pre-mortem can go too."* Only Stage 4 is optional. Every other stage runs, or the owner says No-Go and the project pauses or archives.
- *"The owner already picked this stack in the spec, so the door is settled."* Recording a decision is not confirming it. The gate exists because the author and the person who lives with the migration are the same person on different days; ask the door, one at a time.
- *"They declined one door — call the project No-Go and archive it."* A declined door revises the spec, not the project. Status stays `ready`, the decline goes in the Progress Log, and the run stops there.
- *"It's a batch, so the scheduled run can start it."* Batch evaluation is owner-triggered only; a scheduled run never starts it. Red flag: a `project_status` edit that matches no line in Step 4, or a stage reported done with no artifact under `projects/<name>/`. (RW-2026-09-11-16)

## Notes

- Each stage takes 5–15 minutes depending on depth.
- The full pipeline takes 30–60 minutes for one project.
- Resume where you left off with `/launch <name>`; `--from <stage>` skips ahead on purpose.
- Competitive analysis is optional — skip if the market is clearly uncontested.
