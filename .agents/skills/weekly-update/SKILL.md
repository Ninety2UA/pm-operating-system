---
name: weekly-update
description: |-
  Drafts an outbound weekly update memo for stakeholders (TL;DR, status, progress, blockers, asks, decisions needed), saved to knowledge/updates/YYYY-WXX[-audience].md. Unlike /weekly, the inward retro, it is written for someone else. Use for "draft my weekly update", "stakeholder update", "status memo", "exec update", "weekly status to leadership", "investor update", or a Friday with external stakeholders on active projects.
argument-hint: "[--audience <name>] [--project <name>] [--last-week]"
metadata:
  generated_from: ".claude/skills/weekly-update/SKILL.md"
  source_sha256: "90060ce062b7eb2f904ed99f5246760f2d5afbeaaa198a17e60313e143272962"
  x_generated_note: "do not edit — regenerate with: uv run core/scripts/build_adapters.py"
---

# Weekly Update — Outbound Stakeholder Memo

Generate a stakeholder-facing weekly status memo. This is **outbound communication** intended for someone other than the user — leadership, advisors, clients, partners, investors.

This is **different from `/weekly`** (the inward retro that scores OKRs and detects patterns). `/weekly` is for the user; `/weekly-update` is for someone else.

## Quick Start

- `/weekly-update` — All-up update across active projects, generic audience
- `/weekly-update --audience advisor` — Tuned for an advisor (strategic asks)
- `/weekly-update --audience client-acme` — Tuned for a specific client account
- `/weekly-update --project ad-spend-anomaly-detector` — Single-project update
- `/weekly-update --last-week` — Generate for the prior ISO week (e.g., Monday morning)

## Instructions

### Step 1: Parse Arguments & Compute Window

- Default window: current ISO week (Monday → today)
- `--last-week`: prior ISO week (Mon–Sun)
- Compute ISO week number `WXX` and date range
- Resolve `--audience` slug if provided
- Resolve `--project` to a specific project directory if provided

### Step 2: Gather This Week's Data

Run in parallel:

- the `list_tasks` tool (manager-ai MCP server) with `status: "d"` and `include_done: true`, plus every done task in `tasks/archive/`, whatever its file's modification time (pruning may already have moved a task finished in the window, most often on `--last-week`, and a restored or copied file can carry an older one). Neither source has a date filter, so keep only a task whose completion is dated inside Step 1's window, by a Progress Log entry recording it done (the log sits at the end of the body, so read the task file when its row has `body_truncated: true`) or by a journal in the window listing it under Completed; a done task with neither stays out of the memo
- the `list_tasks` tool (manager-ai MCP server) with `status: "b"` for current blockers
- the `list_tasks` tool (manager-ai MCP server) with `status: "s"` for in-progress
- the `get_pipeline_status` tool (manager-ai MCP server) for project pipeline movement
- the `get_project_summary` tool (manager-ai MCP server) for active project state
- Read `GOALS.md` for OKR context
- Read this week's daily journals from `knowledge/journals/YYYY/MM/` for color
- If `--project` set: read that project's `idea.md`, `prd.md` Progress Log, and any related `decisions/` files from this week

### Step 3: Filter for Audience Relevance

Not everything in your week is relevant to the recipient. Apply judgment:

- **Generic / leadership / advisor:** Strategic moves, ship events, blockers needing help, key decisions, OKR progress. Skip routine grind.
- **Client-specific:** Only items touching that client's work. Their deliverables, their timeline risks, asks specific to them.
- **Investor:** Headline metrics, key shipping events, pipeline movement, asks. Avoid week-by-week noise.
- **Project-scoped:** Only items inside that project. Skip everything else.

### Step 4: Determine Status Color

- **On Track** — milestones met, no blockers requiring outside help
- **At Risk** — slipping, but recoverable; flag the risk
- **Blocked** — needs decision, resource, or unblocking action from recipient

If status is anything other than On Track, lead with the reason directly under the status line.

### Step 5: Generate the Memo

Read template from `references/weekly-update-template.md` and fill in.

Style requirements:
- **TL;DR is mandatory** — 2–3 bullets max. If a busy reader only sees this, they get the picture.
- **Lead with status, then progress, then asks.** Recipients scan top-down.
- **Be specific in asks.** "I'd love your thoughts" is wasted text. "Can you intro me to [name] by [date]?" is an ask.
- **Numbers over adjectives.** "Shipped feature X" → "Shipped feature X to 12 beta users; 9 returned this week".
- **No filler.** Cut "Just wanted to share", "As you know", "I think". Recipients are busy.

### Step 6: Save File

Save to `knowledge/updates/YYYY-WXX[-<audience>][-<project>].md`. Create `knowledge/updates/` directory if missing.

Filename examples:
- `knowledge/updates/2026-W15.md` — generic update for week 15
- `knowledge/updates/2026-W15-advisor.md`
- `knowledge/updates/2026-W15-client-acme.md`
- `knowledge/updates/2026-W15-ad-spend-anomaly-detector.md`

### Step 7: Present & Offer Distribution

Show the memo to the user for review. Then offer (via structured questions):

| Option | Description |
|--------|-------------|
| Copy to clipboard | Output as plain text ready to paste into email |
| Post to Slack channel | Use the `slack_send_message` tool (Slack MCP server) (ask for channel) |
| Send as Slack DM | Use the `slack_send_message` tool (Slack MCP server) to a user |
| Save and edit | Just save the file; user will distribute manually |
| Cancel | Discard |

**Never auto-send.** Always confirm before posting/sending.

If the user picks Slack, format with Slack markdown (bold with `*asterisks*`, bullets with `•`).

The Slack rendering keeps the decision lines: the status with its reason, each blocker paired with the unblocking action and who owns it, and every ask with its date. Slack is shorter than the memo because the narrative goes, never because what the recipient has to decide goes. (RW-2026-09-12-18)

### Step 8: Cross-Link

If the memo references specific projects, append a one-line entry to each project's `idea.md` Progress Log:

```
- YYYY-MM-DD: Mentioned in W[XX] update to [audience]. Status: [On Track/At Risk/Blocked].
```

## Quality Standards

- Every memo must have a TL;DR
- Every memo must have a status (On Track / At Risk / Blocked)
- "Asks" section must be specific and actionable, not vague
- Metrics over adjectives wherever possible
- Total length: 250–500 words. If it's longer, you're probably including noise.
- If status is At Risk or Blocked, the reason is in the next line — never bury it

## Notes

- This skill is INBOX-DAY-FRIENDLY — the user might run this Friday afternoon to draft, then send Monday morning. `--last-week` supports that flow.
- For repeat audiences (e.g., a weekly investor update), look at the last 2–3 prior memos in `knowledge/updates/` to maintain consistent voice and section structure
- If `/weekly` already ran this week, read its output from `knowledge/journals/YYYY/weekly/WXX.md` and use it as a source — but rewrite for the audience, don't paste verbatim (the retro is for you, the memo is for them)
- For first-time audiences, ask the user for context: "Who is this for? What do they care about? Any prior updates I should match the style of?"
