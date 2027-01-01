# Skill routing

- Model: claude-sonnet-5-6
- Claude Code: 2.1.358
- Measured: 2027-01-01 (UTC)
- Requests: 94, runs in this report: 283, runs spent in the log: 300
- Tokens: 10,606,844, cached input included

## Result

- Requests for a skill reached it in 245 of 246 runs (99.5%).
- Requests that need no skill started no PM OS skill in 36 of 36 runs (100%).
- Errors: 1. They count in no score.

## Reading the baseline

This section is written by hand; `report` produces the rest.

- The one miss is `user-stories-1`, which asks for small pieces a developer can pick up, "with how we'll test each one". One of its three runs went to spec, which also breaks a build into tested tasks. It looks like a hard request more than a skill problem. A second reader labelled all 94 requests without seeing the expected answers, agreed on every one, and was unsure only here.
- None of quarterly, refresh-goals, spin-up and make-slides missed a request or started unasked, so routing mistakes are no reason to make any of them typed-only. The room their descriptions take in the skill list is a separate question this test does not measure.
- The set is close to its ceiling. It can show that a change broke routing, but it cannot show that a change improved it, and it does not rank the skills.
- Skill names do much of the work. In a control of 12 requests, one run each, with the descriptions cut from the skill list, 10 still started the right skill. The other two read a skill's file without starting one.
- These sessions list only the PM OS skills and the bundled ones, and Claude Code logged no cut in the list. With many more skills installed, Claude Code drops some descriptions, and routing may then be weaker than it is here.
- An AI agent wrote the requests and another one was the second reader. Requests typed by real users may be harder.
- In 13 of the 36 runs that should start no skill, the session used all 4 turns it gets. None had called a skill by then; a longer session might have.
- Of the 300 runs, 282 are the baseline, 12 the control and 6 checked the setup. One of those six stopped before it asked anything; it is the error counted above. The runner's safeguards were tightened after the baseline. The files that decide routing did not change, and the last 3 runs confirmed the final version.

## The typed-only candidates

| Skill | Reached | Share | Started unasked | Went instead to |
|---|---|---|---|---|
| quarterly | 12 of 12 | 100% | 0 |  |
| refresh-goals | 12 of 12 | 100% | 0 |  |
| spin-up | 12 of 12 | 100% | 0 |  |
| make-slides | 12 of 12 | 100% | 0 |  |

## Every skill, worst first

| Skill | Reached | Share | Started unasked | Went instead to |
|---|---|---|---|---|
| user-stories | 8 of 9 | 88.8% | 0 | spec 1 |
| spec | 9 of 9 | 100% | 1 |  |
| ab-test | 6 of 6 | 100% | 0 |  |
| competitive-analysis | 6 of 6 | 100% | 0 |  |
| decision | 9 of 9 | 100% | 0 |  |
| discover-ideas | 9 of 9 | 100% | 0 |  |
| gtm-plan | 6 of 6 | 100% | 0 |  |
| launch | 6 of 6 | 100% | 0 |  |
| lean-canvas | 6 of 6 | 100% | 0 |  |
| log-meeting | 9 of 9 | 100% | 0 |  |
| make-slides | 12 of 12 | 100% | 0 |  |
| meeting-prep | 9 of 9 | 100% | 0 |  |
| meeting-sync | 6 of 6 | 100% | 0 |  |
| morning | 6 of 6 | 100% | 0 |  |
| outcome-roadmap | 6 of 6 | 100% | 0 |  |
| plan-okrs | 9 of 9 | 100% | 0 |  |
| prd | 6 of 6 | 100% | 0 |  |
| pre-mortem | 9 of 9 | 100% | 0 |  |
| prioritize | 9 of 9 | 100% | 0 |  |
| process-backlog | 6 of 6 | 100% | 0 |  |
| quarterly | 12 of 12 | 100% | 0 |  |
| refresh-goals | 12 of 12 | 100% | 0 |  |
| research-topic | 6 of 6 | 100% | 0 |  |
| session-review | 6 of 6 | 100% | 0 |  |
| spin-up | 12 of 12 | 100% | 0 |  |
| sprint-plan | 9 of 9 | 100% | 0 |  |
| validate-project | 9 of 9 | 100% | 0 |  |
| weekly | 9 of 9 | 100% | 0 |  |
| weekly-update | 9 of 9 | 100% | 0 |  |
| write | 9 of 9 | 100% | 0 |  |

"Started unasked" counts runs in which the skill started for a request that should have reached another skill or none.

## Confused pairs

No pair in two or more runs.

## Requests that missed at least once

| Request | Text | Outcomes |
|---|---|---|
| user-stories-1 | split the shift-swap prd into small pieces a developer can pick up, with how we'll test each one | user-stories 2, spec 1 |

## How to read this

- The requests avoid skill names and the trigger phrases quoted in the descriptions, by design. The scores cover indirect wording. A typed `/name` or a quoted phrase is not tested.
- A few runs per request are a small sample: read the counts, not the last percent. Scores from different models are not comparable.
- Each request is the first message of a fresh session in a made-up workspace. The first skill called within 4 turns counts; 13 runs used all 4 turns without a PM OS skill, and a longer session might still have called one. `agent:` means it started a subagent first, `opened:` that it read a skill's file without calling the skill, `other:` that it called a skill or command outside the PM OS skills.
- The Granola server is left out, because it needs a personal sign-in.
- Claude Code logged no cut in the skill list.
- Listed beside the PM OS skills: batch, claude-api, claude-approvals, code-review, dataviz, debug, deep-research, design-sync, doctor, eval-builder, fewer-permission-prompts, loop, plugin-authoring, run, run-skill-generator, schedule, simplify, update-config, verify, workflow-authoring.
