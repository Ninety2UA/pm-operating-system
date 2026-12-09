---
name: [Full Name]
purpose: [One line on what this page is for]
role: [Their role/title]
company: [Company / org]
email: [email if known]
last_interaction: YYYY-MM-DD
auto_enriched: false
---

# [Full Name]

> Work facts about someone you work with: what they do, what they said about the work, and what was agreed. `/meeting-sync` fills Quick Facts, Key Topics & Priorities and Interaction History from meeting transcripts and email (then `auto_enriched: true`), and fills `purpose:` on a page it creates from the first meeting's work context (for example "meeting prep and follow-ups for the Q2 roadmap"); it never changes a purpose already there. You can write any section by hand; Owner Notes is written only by hand. Enrichment records only what the person stated about the work. It never judges the person: no style, tone, decision speed or trust notes.

## Quick Facts
- **Role:** [Title, team, as they stated it]
- **Company:** [Org, from an explicit statement]
- **Background:** [How you met, prior roles or expertise they mentioned]
- **Works with:** [Team or reporting line they named]

## Key Topics & Priorities
- [What they said they care about in the work: priorities, current initiatives]
- [Pain points they stated]

## Interaction History

> Use the rich format: date, **title**, the meeting file, 2-3 lines on what was discussed, decisions, commitments, follow-ups. This is what `/meeting-prep` reads to brief you for next time.

- YYYY-MM-DD: **[Meeting Title]** (`knowledge/meetings/YYYY/MM/DD-<type>-<slug>.md`): [Summary]. Decisions: [...]. Committed to: [...]. Follow-up: [...].

## Owner Notes

> Written by you, by hand. Enrichment never fills or changes this section. How you like to work with this person (channel, format, what to lead with) goes here, if anywhere. Health, family, finances, performance judgements and anything said in confidence stay out (`docs/data-handling.md`).
