---
name: session-review
description: |-
  Saves a structured review of the current session (user prompts verbatim, tools, workflow chains, what worked, missing capabilities) to knowledge/session-reviews/ for weekly pattern analysis. Use for "review this session", "save session learnings", "what did we do", when the session-end reflection rule fires, after substantial work, or after any session, however short, in which something was corrected (a failed approach replaced, a skill that misled).
argument-hint: "(no arguments — uses the current session)"
metadata:
  generated_from: ".claude/skills/session-review/SKILL.md"
  source_sha256: "99290e43de6226599e766cc9df98008b94886dcbc0a6073bea484e22a97926e2"
  x_generated_note: "do not edit — regenerate with: uv run core/scripts/build_adapters.py"
---

# Session Review

Capture a structured review of the current Claude Code session for pattern analysis and system improvement.

## When to Use

- End of significant work sessions (backlog processing, project evaluation, sprint planning)
- When the user asks: "review this session", "what did we do?", "save session learnings"
- When prompted by the session-end reflection rule in AGENTS.md
- After any session, however short, in which something was corrected: an approach that failed and was replaced, a skill whose guidance misled, a first diagnosis that proved wrong. A session whose only corrections were renames, wording, or preferences does not count. A caller (the session-end reflection, the pre-compact hook, another skill) offers this skill on that signal and does not first judge whether anything is worth recording; Steps 1 and 2 make that call. (compound-engineering#2052, 2026-12-05 repo-mining)

## Instructions

### Step 1: Reflect on the Session

Review the full conversation context. Extract:

1. **User prompts (verbatim)** — every substantive request the user made, quoted exactly. This is the most important section. These feed the weekly pattern analysis that suggests new commands and skills.
2. **What was accomplished** — concrete outcomes (files created, tasks processed, decisions made)
3. **Commands, skills, and tools used** — which commands, skills, and MCP tools were invoked
4. **Workflow chains** — sequences of actions that were run together (e.g., "/validate-project then /lean-canvas then /gtm-plan")
5. **What worked well** — approaches that were efficient or got good results
6. **What didn't work** — friction points, retries, confusion, dead ends
7. **Patterns noticed** — repeated questions, missing capabilities, workflow bottlenecks
8. **Missing capabilities** — things the user asked for that required workarounds or manual steps. These are candidates for new commands, skills, or MCP tools.
9. **Skill gaps** — any skill whose guidance was wrong, outdated, or missing for this session's context (it assumed a host, a project shape, or a tool that was not there): the skill's name, the excerpt that misled quoted from the skill, and what was done instead. These are rewrite candidates, distinct from missing capabilities. Record a gap only while the skill's current text still carries the excerpt; when it no longer does, the lesson is already held there.

### Step 2: Determine Session Type and Judgement

**Session type** (pick the most fitting):
- `backlog-processing` — processing BACKLOG.md items
- `project-evaluation` — running pipeline skills on a project
- `sprint-planning` — capacity planning and task selection
- `task-management` — creating, updating, or reviewing tasks
- `research` — using Perplexity or deep research agents
- `content-creation` — writing, drafting, or content generation
- `system-improvement` — modifying AGENTS.md, skills, commands, or the system itself
- `general` — mixed or doesn't fit above categories

**Suggested judgement:**
- `success` — user got what they needed, no significant friction
- `partial` — some progress but gaps remain, or user had to correct course
- `failure` — task not completed or went significantly wrong
- `pending` — use when uncertain; default if unsure

### Step 3: Write the Review File

Create the directory if needed: `knowledge/session-reviews/YYYY/MM/`

Save to: `knowledge/session-reviews/YYYY/MM/DD_session-type.md`

If multiple reviews exist for the same day and type, append a number: `DD_session-type-2.md`

Use this format:

```markdown
---
date: YYYY-MM-DD
session_type: [type from Step 2]
judgement: [suggested judgement]
commands_used: [list]
skills_used: [list]
tools_used: [list of MCP tools]
sources: [today's journal path, plus each knowledge/ file this session read]
reviewed: false
---
# Session Review: [Brief Description]

## Summary
[2-3 sentences someone who never saw this session can act on: what the session was, what came out of it, and the one thing to carry forward. No transcript references, no bare identifiers.]

## User Prompts (Verbatim)
- "[exact prompt 1]"
- "[exact prompt 2]"
- "[exact prompt 3]"

## What Was Accomplished
- [outcome 1]
- [outcome 2]

## Workflow Chains
[command/skill] -> [command/skill] -> [command/skill]
- Context: [why this chain was used]

## What Worked
- [positive observation]

## What Didn't Work
- [friction point or issue]

## Patterns Noticed
- [recurring behavior, repeated question, or workflow bottleneck]

## Missing Capabilities
- [thing the user needed that doesn't exist as a command/skill/tool yet]
- Suggested: [what command/skill could be created]

## Skill gaps
- Skill: [skill name] | Misled by: "[excerpt quoted from the skill]" | Did instead: [what actually worked] | Context: [why the guidance did not fit]
- (none observed)

## Session Reflection
[one-line takeaway]
```

### Step 4: Append to Daily Journal

If a journal exists for today at `knowledge/journals/YYYY/MM/DD.md`, append a one-line entry under `## Session Reflections`:

```
- [HH:MM] [session-type]: [one-line takeaway]
```

### Step 5: Confirm

Tell the user:
- Where the review was saved
- Key patterns or missing capabilities identified
- Suggest: "Run `/weekly` at end of week to analyze patterns across sessions"

## Notes

- Keep reviews concise. The goal is pattern data, not a transcript.
- The `## User Prompts (Verbatim)` section is the highest-value part. Be thorough here.
- Don't include trivial prompts like "yes", "ok", "continue". Capture the substantive requests.
- `## Missing Capabilities` directly feeds the weekly pattern analysis that suggests new commands/skills.
- `## Skill gaps` is input to `/weekly`: its before-measurement for rewrite proposals counts these entries per skill, so quote the misleading excerpt exactly and write `(none observed)` rather than omitting the section. (RW-2026-09-11-7)
- `## Summary` comes before the verbatim prompts and stands on its own. `/weekly` triages a week of reviews from these paragraphs, so write it for a reader who has no access to the transcript and gloss any identifier the session coined. (RW-2026-09-12-19)
- `sources:` lists the journal and the `knowledge/` files this review was built from, as repo-relative paths. A synthesized artifact that names no raw source cannot be checked against one later, and the local staleness report flags both the missing pointer and a pointer to a file that no longer exists. (RW-2026-09-12-10)
- Reviews are read by `/weekly` command for pattern analysis across the week's sessions.

## Attribution rule

Every learning captured must cite the artifact or exchange it came from (file path, prompt, or tool output) — extract only what is explicitly documented in the session; never invent or embellish a learning. Promoted learnings (ones that become AGENTS.md rules or new skills) note their promotion in the source review. (GSD-07)
