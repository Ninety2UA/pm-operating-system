---
name: user-stories
description: |-
  Writes user stories with acceptance criteria and INVEST checks from a project's PRD; `--tasks` also creates task files. Use for "create user stories", "break this into stories", "decompose this PRD", "what should I build first" or "let's start building X" on a project with a PRD, or when such a project moves to active.
argument-hint: "<project-name> [--tasks]"
metadata:
  generated_from: ".claude/skills/user-stories/SKILL.md"
  source_sha256: "6b334336b0663cf358f2a8b4974322ec404af3b76ddf3dd7892e298107614ac6"
  x_generated_note: "do not edit — regenerate with: uv run core/scripts/build_adapters.py"
---

# User Stories

Generate structured user stories with acceptance criteria from a project's PRD, ready for sprint planning or task decomposition.

## Quick Start

User: `/user-stories ad-spend-anomaly-detector`
Result: Reads the PRD, generates prioritized user stories with acceptance criteria, saves to `projects/ad-spend-anomaly-detector/user-stories.md`.

User: `/user-stories ad-spend-anomaly-detector --tasks`
Result: Same as above, plus creates individual task files in `tasks/` for each P0/P1 story.

## Instructions

### Step 1: Parse Arguments

Check the arguments provided when you were invoked for:
- A required `<project-name>`
- An optional `--tasks` flag (if present, also create task files from stories)

If no project name is provided, ask the user which project to decompose.

### Step 2: Validate Project Name

**Security check:** Reject any project name containing `..`, `/`, or non-alphanumeric characters besides hyphens.

Check if `projects/<project-name>/` exists. If not, list available projects.

### Step 3: Read Project Context

Read in order:
1. `projects/<project-name>/prd.md` (required — this is the primary input)
2. `projects/<project-name>/idea.md` (for context and goals alignment)
3. `projects/<project-name>/spec.md` (if exists — **the build task graph lives here**: §20 Work Breakdown Structure owns the stable `T-IDs`, and §2.1 maps each FR → module → tasks → tests. Consume these as the source of truth; do not re-derive a parallel decomposition.)
4. `projects/<project-name>/lean-canvas.md` (if exists — for customer segment context)

If no prd.md exists, stop and tell the user: "No PRD found. Run `/prd <project-name>` first to generate a product spec."

### Step 4: Check for Existing Stories

Check if `projects/<project-name>/user-stories.md` already exists.

If it does, ask the user: Overwrite or Skip. Skip keeps the file: with `--tasks`, go straight to Step 8 and build the tasks from the stories in it; without, stop.

### Step 5: Generate User Stories

From the PRD, extract every functional requirement, user flow, and feature. Convert each into a user story following this format:

PRD functional requirements use the format `FR-N [P-tier]: <behavior>` — preserve the P-tier from each FR as the corresponding user story's priority. Do not treat the `[P-tier]` tag as part of the behavior text.

For each story, assign:
- **Priority:** P0 (MVP-critical), P1 (important for v1), P2 (nice-to-have), P3 (future)
- **Size:** S (< 2 hrs), M (2-4 hrs), L (4-8 hrs), XL (> 8 hrs, should be split)
- **Acceptance criteria:** 2-5 testable conditions using Given/When/Then or checklist format

Tag every acceptance criterion `[auto]` or `[manual]` — whether a machine or a person decides it has passed. (RW-2026-09-12-16) An `[auto]` criterion that names a command or a test also names what failure looks like, as `— fails when: <observable signal>`: a non-zero exit, a string in the output, a line that goes missing. Apply the authoring test to every `[auto]` criterion, including plain Given/When/Then ones: if the check were silently doing nothing, what would tell me? With no answer, the criterion is not yet testable — rewrite it rather than invent a signal. A `[manual]` criterion names who looks and what they look at, and carries no failure signal.

Group stories by epic (major feature area from the PRD).

When `spec.md` has a §20 Work Breakdown Structure, give each story a `**Spec tasks:**` line naming the T-IDs that implement it, or `none in spec`; Step 8 makes one task per T-ID named there.

### Step 6: Write the Stories Document

Read the template at `references/user-stories-template.md` and fill each section from the stories generated in Step 5 — it defines the full document structure (frontmatter, summary table, MVP/v1/Future scope sections grouped by epic, and the story map).

### Step 7: Save the Stories

Save to `projects/<project-name>/user-stories.md`.

### Step 8: Create Task Files (if --tasks flag)

If `--tasks` was passed, create task files in `tasks/` for each P0 and P1 story: one per spec `T-ID` the story cites when `spec.md` has a §20 Work Breakdown Structure (a story citing three T-IDs gives three tasks), otherwise one per story.

Check each task before creating it, so a rerun after an interrupted or partial run creates only what is missing, T-ID by T-ID:

- **Exists:** a file in `tasks/` or `tasks/archive/`, finished or not, whose `resource_refs` lists this project's `user-stories.md` and whose `spec_task:` equals the T-ID (for a task with no T-ID: whose `title` matches the story's). A file written before `spec_task:` existed names its T-ID only in its Context: read the Context of each file whose `resource_refs` lists this `user-stories.md`, and add `spec_task:` to the one that matches. A file whose `resource_refs` does not list this project's `user-stories.md` is never this task, whatever its name, title or `spec_task:`: see **New**. Leave a complete existing file as it is and list it as existing.
- **Half-written:** an existing file (by the matches above) missing any of `title`, `category`, `priority`, `status` or `created_date`, or any of the template's four body sections, was cut off by an interrupted run. Complete it from the story and list it as completed; never count it as existing.
- **New:** name it `tasks/<project-name>-<t-id>.md` (the T-ID lowercased), or `tasks/<project-name>-<story-slug>.md` for a story with no WBS task. If that name is already taken by a file that is not this task by the evidence above, it is a collision: add `-2`, `-3` and name the occupied file in the Step 10 summary. Write the whole file in one write, with `title`, `spec_task:` and `resource_refs` first as the template orders them, so a file cut off by an interrupted run still carries what identifies it.

Read the template at `references/task-from-story-template.md` and fill each section from the corresponding story — it defines the per-task frontmatter and the Context / User Story / Acceptance Criteria / Progress Log body.

Carry each criterion's `[auto]`/`[manual]` tag and its failure signal into the task file unchanged. Copy the template's `actual_time` line as the comment it is: the field is minutes actually spent, on the same scale as `estimated_time`, and it is written only once the task is finished — `/weekly` asks for it and `/morning` offers it. (RW-2026-09-12-21) Never emit it as an empty or placeholder value.

**If `spec.md` has a §20 Work Breakdown Structure, materialize tasks FROM its `T-IDs`** rather than inventing a parallel decomposition: carry the spec's `T-ID` (in `spec_task:` and the Context; title the task `<story title>: <WBS task name>`), exact file path, FR back-ref, and paired test into each task's Context, and respect the WBS dependency order. Only invent a task for a story with no matching WBS task — and flag those as candidates to add to the spec (suggest `/spec <name> --deepen`). The spec owns the dependency-ordered build graph; this skill adds the role/benefit + acceptance layer.

### Step 9: Update Project Resource Refs

Add `projects/<project-name>/user-stories.md` to the idea.md `resource_refs` array, unless it is already there.

### Step 10: Present Summary

Present:
- Total story count by priority
- MVP scope: number of P0 stories and estimated hours
- Story map overview
- If `--tasks`: list of created task files, of half-written ones completed, of the tasks that already existed, and of any name collision
- Suggested next step

## Notes

- **Spec owns the build task graph.** When `projects/<name>/spec.md` exists, its §20 Work Breakdown Structure is the source of truth for build tasks (stable `T-IDs`, dependency-ordered, test-paired). `--tasks` materializes those T-IDs into `tasks/` — it does not re-derive a parallel decomposition. User stories add the role/benefit + acceptance layer on top and trace to the spec's FRs/tasks. Run `/spec` before `/user-stories` so stories cite concrete tasks; stories with no matching WBS task get flagged to add to the spec.
- **No external calls:** This skill works entirely from local project files. No Perplexity needed.
- **XL stories:** Any story sized XL (> 8 hrs) should be flagged for splitting. Suggest how to break it down.
- **INVEST criteria:** Each story should be Independent, Negotiable, Valuable, Estimable, Small, Testable. Flag stories that violate these.
- **MVP discipline:** P0 should be the absolute minimum to validate the core value proposition. Be ruthless about scope.
