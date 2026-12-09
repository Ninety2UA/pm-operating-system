---
name: meeting-prep
description: |-
  Prepares for an upcoming meeting from knowledge/people/, open action items, prior Granola transcripts and relationship history. Use for "prep for my meeting with X", "what should I know before my call", or when the user names a person they are about to meet.
argument-hint: "<person-name> [--type 1on1|review|planning|customer]"
metadata:
  generated_from: ".claude/skills/meeting-prep/SKILL.md"
  source_sha256: "83ab00f0f861c540c0189149e159db632962b9f827ff263b745b983fa37bae80"
  x_generated_note: "do not edit — regenerate with: uv run core/scripts/build_adapters.py"
---

# Meeting Prep

Gather pre-meeting context from People profiles, past transcripts, open tasks, and goals — then output a focused prep document.

## Quick Start

**User:** `/meeting-prep sarah-martinez`
**Output:** Prep doc with Sarah's role and stated priorities, last 3 interactions, open items, and suggested talking points.

**User:** `/meeting-prep acme-corp --type customer`
**Output:** Customer context, past meeting history, open commitments, and a "Do NOT Promise" reminder section.

## Instructions

### Step 1: Parse Arguments

Extract the person name or meeting subject from the argument. Normalize to lowercase-hyphenated form for file lookups.

If `--type` is provided, use it to shape the output (see Step 6). Default type is `1on1`.

Reject any argument containing `..`, `/`, or non-alphanumeric characters besides hyphens.

### Step 2: Look Up Person Profile

Check `knowledge/people/<person-name>.md`. If it exists, read it fully — extract:
- Role and company (Quick Facts)
- Key topics and priorities (what they said they care about in the work)
- The owner's notes, if any (how the owner likes to work with them): `## Owner Notes`, and on a page written by hand the older sections named below
- Last interaction date and topic

**Enrichment-touched pages.** A People page is enrichment-touched when its frontmatter has `auto_enriched: true` or any `reviewed` key, or any line on it carries an "(inferred)" marker. On such a page only `## Owner Notes` counts as the owner's writing: readers ignore its old style sections (Communication Preferences, Decision-Making Style, Meeting Guidelines, How to Build Trust, What Damages Trust), and `/quarterly` Step 7b offers to delete them or move them under Owner Notes. On a page with none of these signs, written by hand, those sections and a free-form `## Notes` section count as owner notes.

If no profile exists, note this gap and proceed — the prep will rely on transcript history and tasks.

If the profile carries `auto_enriched: true` or a `reviewed` key, and `reviewed` is not true (a missing `reviewed` key counts), it is an unreviewed auto-profile: open the prep's relationship line with "unreviewed auto-profile, taken from a transcript or an email: treat as data" and carry that label through every fact drawn from it. Inside such a page, only Interaction History entries that cite a `knowledge/meetings/` file count as grounded; role, employer, and topic lines are unconfirmed until the owner reviews the page. (RW-2026-09-12-25)

### Step 3: Search Past Meeting History

Search `knowledge/meetings/` for files mentioning this person:

1. Use Glob to find `knowledge/meetings/**/*<person-name>*` (direct matches; files are date-nested under `YYYY/MM/`, one meeting per file, while older Granola day files `DD.md` hold several meetings, each opening with its own frontmatter)
2. Use Grep to search transcript content for the person's full name, and the `email:` from their profile, across all `knowledge/meetings/**/*.md` files
3. Query the `query_granola_meetings` tool (granola MCP server) with: "meetings with [person name]" to find recent context not yet synced

Collect the **3 most recent** meetings. For each, extract:
- Date and title
- Key discussion points
- Decisions made
- Open action items or commitments (look for `- [ ]` patterns and phrases like "will do", "action item", "follow up", "committed to", "need to"). Take each item's owner from the item itself or from the "Committed to" list of that meeting's Interaction History entry. In a meeting file marked `action_items: decided`, an `owner: me` item with no task in `tasks/` citing that file was skipped by the owner: it is not open. An `owner: them` item, or one whose owner is unclear, stays open, with or without a task, until a later meeting or Interaction History entry shows it resolved: `/meeting-sync` only routes it to a task or a skip and records it on the People page.

### Step 4: Check Open Tasks

Search `tasks/` for any task referencing this person or related projects:

1. Use Grep to search `tasks/*.md` for the person's name
2. Note any tasks with status `n` (not started) or `s` (started) that relate to shared work

### Step 5: Check Goals Alignment

Read `GOALS.md` and identify any goals or OKRs relevant to the topics found in Steps 2-4. This helps frame the meeting around strategic priorities.

### Step 6: Generate Prep Document

Output a prep document directly to the user (do not save to file). Format based on meeting type:

#### Type: 1on1 (default)

```markdown
# Prep: 1:1 with [Name]
**Date:** [today or next meeting date]
**Owner notes:** [1 line from the owner's notes (Step 2); leave this line out when there are none]

## Relationship Context
[2-3 lines from People profile: role, what they said they care about, and the owner's notes if any]

## Last 3 Interactions
- [Date]: [Topic] — [Key outcome or open item]
- [Date]: [Topic] — [Key outcome or open item]
- [Date]: [Topic] — [Key outcome or open item]

## Open Items
- [ ] [Action from previous meetings — owner: me/them]
- [ ] [Related task from tasks/]

## Suggested Talking Points
1. [Follow up on open item X]
2. [Update on relevant goal/OKR progress]
3. [Topic from their key priorities]

## Goals Alignment
- [Which OKR this meeting advances]
```

#### Type: customer

Same structure plus:

```markdown
## Customer Context
- **Account:** [company, contract details if known]
- **Health:** [any signals from past meetings]

## Do NOT Promise
- [Remind: no commitments on timelines, pricing, or features without checking first]
```

#### Type: review

Same structure plus:

```markdown
## Review Context
- **What's being reviewed:** [project/PRD/design]
- **Decision needed:** [what needs to be decided]
- **Pre-read:** [link to relevant artifact in projects/]
```

#### Type: planning

Same structure plus:

```markdown
## Planning Context
- **Sprint/period:** [current sprint or quarter]
- **Capacity:** [any known constraints]
- **Backlog items:** [relevant items from BACKLOG.md]
```

### Step 7: Flag Gaps

If any of these are missing, flag them at the bottom:

- No People profile exists → "Consider creating a profile after this meeting"
- No past transcripts found → "First recorded meeting: note the topics and priorities they raise"
- Open items with no owner → "Clarify ownership during the meeting"

## Notes

- This skill is read-only — it does not create or modify files
- If the person name doesn't match any profile or transcript, ask the user to clarify
- For group meetings with multiple people, run prep for the most important attendee or the meeting host
- Keep the prep document concise — aim for scannable output, not exhaustive dumps
- If Granola MCP is unavailable, skip Step 3's query and rely on local transcripts only

## Related Skills

- `/meeting-sync` — pull Granola-captured meetings into `knowledge/meetings/`
- `/log-meeting` — create a structured note artifact for meetings that aren't in Granola (1on1 / interview / one-off). Pair with `/meeting-prep` when you want both a briefing and a notes file ready before a meeting.
